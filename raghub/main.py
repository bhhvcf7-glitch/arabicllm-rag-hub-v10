"""FastAPI web/API service. Local-first, single shared workspace."""
from pathlib import Path
import csv
import io
import json
import os
import secrets
import time
from typing import Annotated, Literal
from fastapi import FastAPI, File, UploadFile, HTTPException, Header, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from .storage import Store
from .ingest import MAX_BYTES, DocumentError
from .retrieval import Retriever
from .answer import make_answer

class Ask(BaseModel):
    question: str = Field(min_length=2,max_length=1000)
    doc_ids: list[str] | None = Field(default=None,max_length=100)
    top_k: int = Field(default=5,ge=1,le=10)
    generate: bool = False

class Export(BaseModel):
    question: str = Field(max_length=1000)
    answer: str = Field(max_length=16000)
    sources: list[dict] = Field(max_length=10)

DEMO = {
    "دليل الموارد البشرية - نموذج.txt": "وثيقة تجريبية خيالية وليست سياسة حقيقية.\fيحق للموظف إجازة سنوية مدفوعة الأجر مقدارها 30 يومًا في هذا المثال. يقدم الموظف طلب الإجازة قبل موعدها بسبعة أيام عمل.\fيجب على الموظف الإبلاغ عن تعارض المصالح إلى إدارة الالتزام خلال خمسة أيام عمل.",
    "سياسة أمن المعلومات - نموذج.txt": "وثيقة تجريبية خيالية وليست سياسة حقيقية.\fيجب تفعيل المصادقة متعددة العوامل على جميع الحسابات الإدارية. تحفظ سجلات الدخول لمدة 90 يومًا لأغراض المراجعة.\fتبلغ حوادث أمن المعلومات إلى فريق الاستجابة للحوادث خلال ساعة من اكتشافها.",
    "إجراءات المشتريات - نموذج.txt": "وثيقة تجريبية خيالية وليست سياسة حقيقية.\fتتطلب طلبات الشراء التي تتجاوز 50 ألف ريال ثلاثة عروض أسعار مستقلة وموافقة مدير المشتريات.\fيتم توثيق استلام المنتجات وإرفاق فاتورة المورد في نظام المشتريات."
}

def create_app(data_dir=None, embedding=None, api_key=None):
    store = Store(Path(data_dir or os.getenv("RAG_DATA_DIR","data"))/"hub.sqlite3")
    retriever = Retriever(embedding)
    key = os.getenv("RAG_API_KEY","") if api_key is None else api_key
    app = FastAPI(title="ArabicLLM RAG Hub",version="10.0.0",
                  description="Evidence-grounded Arabic document search. Single workspace.")
    def authorize(x_api_key: Annotated[str | None, Header()] = None):
        if key and (not x_api_key or not secrets.compare_digest(key.encode(), x_api_key.encode())):
            raise HTTPException(401,"API key required")
    secured = [Depends(authorize)]
    @app.get("/health")
    def health():
        return {"status":"ok","version":"10.0.0","embedding":retriever.mode,
                "authentication":bool(key),"generation_configured":bool(os.getenv("RAG_OLLAMA_MODEL"))}
    @app.get("/api/documents",dependencies=secured)
    def documents():
        return store.documents()
    @app.post("/api/documents",dependencies=secured,status_code=201)
    def upload(file: UploadFile = File(...)):
        name = Path((file.filename or "document").replace("\\","/")).name[:180]
        raw = file.file.read(MAX_BYTES+1)
        try:
            return store.add(name,raw)
        except (DocumentError, ValueError) as e:
            raise HTTPException(422,str(e)) from e
        finally:
            file.file.close()
    @app.delete("/api/documents/{doc_id}",dependencies=secured)
    def delete(doc_id:str):
        if not store.delete(doc_id):
            raise HTTPException(404,"Document not found")
        # Evict the derived in-memory copy promptly after deletion.
        with retriever.lock:
            retriever.key = None
            retriever.matrix = None
            retriever.faiss_index = None
            retriever.counters = []
            retriever.df.clear()
        return {"deleted":True}
    @app.post("/api/demo",dependencies=secured)
    def demo():
        return [store.add(name,data.encode()) for name,data in DEMO.items()]
    @app.post("/api/ask",dependencies=secured)
    def ask(payload:Ask):
        start = time.perf_counter()
        question = payload.question.strip()
        if len(question)<2:
            raise HTTPException(422,"Question required")
        try:
            hits = retriever.search(store.all_chunks(), question, payload.top_k, payload.doc_ids)
        except (ImportError, RuntimeError, OSError) as exc:
            raise HTTPException(503,"Embedding backend unavailable. Check local model installation.") from exc
        result = make_answer(question,hits,payload.generate)
        elapsed = round((time.perf_counter()-start)*1000,2)
        store.record(result["status"]=="answered",elapsed,retriever.mode)
        return {**result,"question":question,"latency_ms":elapsed,"retrieval_mode":retriever.mode}
    @app.get("/api/stats",dependencies=secured)
    def stats():
        s = store.stats()
        s["recommendations"] = (
            ["أضف مستندات أكثر لتغطية الأسئلة غير المجابة."] if s["queries"] and s["answered"]/s["queries"]<.7 else []
        ) + (["ابدأ بتجربة الوثائق النموذجية أو ارفع ملفاتك."] if not s["documents"] else ["راجع المقتطفات الأصلية وقارن الأداء مع مجموعة تقييم موثقة."])
        return s
    @app.get("/api/export/analytics",dependencies=secured)
    def export_analytics():
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=["day","total","answered"])
        writer.writeheader()
        writer.writerows(store.stats()["history"])
        return Response("\ufeff"+output.getvalue(),media_type="text/csv;charset=utf-8",
                        headers={"Content-Disposition":"attachment; filename=analytics.csv"})
    @app.post("/api/export/answer",dependencies=secured)
    def export_answer(payload:Export):
        # Export is a user-supplied snapshot, not a signed audit artifact.
        report = json.dumps(payload.model_dump(),ensure_ascii=False,indent=2)
        return Response(report,media_type="application/json",
                        headers={"Content-Disposition":"attachment; filename=evidence-report.json"})
    static = Path(__file__).parent/"static"
    app.mount("/static",StaticFiles(directory=static),name="static")
    @app.get("/",include_in_schema=False)
    def home():
        return FileResponse(static/"index.html")
    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options","nosniff")
        response.headers.setdefault("Referrer-Policy","no-referrer")
        response.headers.setdefault("X-Frame-Options","DENY")
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response
    return app

app = create_app()
