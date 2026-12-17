import io
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from docx import Document
from raghub.main import create_app
from raghub.text import normalize, chunks
from raghub.retrieval import offline_vectors

class HubTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(self.tmp.name, "offline", ""))
    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()
    def upload(self, name, text):
        return self.client.post("/api/documents",files={"file":(name,text)})
    def ask(self,q,**kw):
        return self.client.post("/api/ask",json={"question":q,**kw}).json()
    def seed(self):
        return self.client.post("/api/demo").json()
    def test_normalization(self):
        self.assertEqual(normalize("إِجَــازَة ۱۲٣"),"اجازة 123")
    def test_chunk_bounds(self):
        data=list(chunks(" ".join(str(x) for x in range(240))))
        self.assertEqual(len(data[0].split()),105)
        self.assertEqual(data[1].split()[0],"85")
        self.assertTrue(data[-1].endswith("239"))
    def test_vectors_normalized(self):
        import numpy as np
        x=offline_vectors(["إجازة سنوية","إجازة سنوية","مصادقة"])
        self.assertAlmostEqual(float(x[0]@x[1]),1,places=5)
        self.assertEqual(x.shape,(3,1024))
    def test_health_ui(self):
        self.assertEqual(self.client.get("/health").json()["version"],"10.0.0")
        self.assertIn("ArabicLLM",self.client.get("/").text)
        self.assertEqual(self.client.get("/static/app.js").status_code,200)
    def test_deduplication(self):
        a=self.upload("a.txt","إجازة سنوية".encode()).json()
        b=self.upload("b.txt","إجازة سنوية".encode()).json()
        self.assertEqual(a["id"],b["id"])
        self.assertTrue(b["duplicate"])
        self.assertEqual(len(self.client.get("/api/documents").json()),1)
    def test_unknown_format(self):
        self.assertEqual(self.upload("malicious.exe",b"abc").status_code,422)
    def test_invalid_pdf(self):
        self.assertEqual(self.upload("bad.pdf",b"not pdf").status_code,422)
    def test_scanned_or_blank_pdf(self):
        writer=PdfWriter();writer.add_blank_page(width=100,height=100);buf=io.BytesIO();writer.write(buf)
        self.assertEqual(self.upload("blank.pdf",buf.getvalue()).status_code,422)
    def test_docx_sections(self):
        doc=Document();doc.add_paragraph("المصادقة متعددة العوامل مطلوبة.");buf=io.BytesIO();doc.save(buf)
        response=self.upload("a.docx",buf.getvalue())
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.json()["unit"],"section")
    def test_pdf_page_citation(self):
        # Programmatic minimal text PDF, two pages; preserve the actual second page.
        from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
        writer=PdfWriter();writer.add_blank_page(width=200,height=200)
        page=writer.add_blank_page(width=200,height=200)
        font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
        page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):writer._add_object(font)})})
        stream=DecodedStreamObject();stream.set_data(b"BT /F1 12 Tf 20 100 Td (Annual leave duration is 30 days.) Tj ET")
        page[NameObject("/Contents")]=writer._add_object(stream)
        out=io.BytesIO();writer.write(out)
        self.assertEqual(self.upload("policy.pdf",out.getvalue()).status_code,201)
        answer=self.ask("Annual leave duration")
        self.assertEqual(answer["sources"][0]["location"],2)
        self.assertEqual(answer["sources"][0]["unit"],"page")
    def test_answer_and_exact_evidence(self):
        self.seed()
        result=self.ask("كم مدة الإجازة السنوية؟")
        self.assertEqual(result["status"],"answered")
        self.assertIn("30",result["answer"])
        for s in result["sources"]:
            self.assertIn(s["quote"],s["context"])
        self.assertEqual(result["answer_mode"],"extractive")
    def test_refusal(self):
        self.seed()
        result=self.ask("ما عدد أقمار كوكب زحل؟")
        self.assertEqual(result["status"],"insufficient_evidence")
        self.assertEqual(result["sources"],[])
    def test_scope(self):
        docs=self.seed()
        result=self.ask("كم مدة الإجازة السنوية؟",doc_ids=[docs[1]["id"]])
        self.assertEqual(result["status"],"insufficient_evidence")
        self.assertEqual(self.ask("إجازة سنوية",doc_ids=[])["sources"],[])
    def test_delete_removes_evidence(self):
        did=self.seed()[0]["id"]
        self.assertEqual(self.ask("الإجازة السنوية")["status"],"answered")
        self.assertEqual(self.client.delete("/api/documents/"+did).status_code,200)
        self.assertEqual(self.ask("الإجازة السنوية")["status"],"insufficient_evidence")
    def test_persistence(self):
        self.seed()
        with TestClient(create_app(self.tmp.name,"offline","")) as second:
            self.assertEqual(len(second.get("/api/documents").json()),3)
    def test_analytics_and_exports(self):
        self.seed();self.ask("الإجازة السنوية");self.ask("زحل")
        stats=self.client.get("/api/stats").json()
        self.assertEqual(stats["queries"],2)
        self.assertEqual(stats["answered"],1)
        self.assertIn("day,total,answered",self.client.get("/api/export/analytics").text)
        snapshot=self.client.post("/api/export/answer",json={"question":"q","answer":"a","sources":[]})
        self.assertEqual(snapshot.json()["answer"],"a")
    def test_api_auth(self):
        with TestClient(create_app(self.tmp.name,"offline","test-secret")) as api:
            self.assertEqual(api.get("/api/documents").status_code,401)
            self.assertEqual(api.post("/api/demo").status_code,401)
            self.assertEqual(api.get("/api/documents",headers={"X-API-Key":"test-secret"}).status_code,200)
    def test_validation(self):
        self.assertEqual(self.client.post("/api/ask",json={"question":"a"}).status_code,422)
        self.assertEqual(self.client.post("/api/ask",json={"question":"ok","top_k":50}).status_code,422)

if __name__=="__main__":
    unittest.main()
