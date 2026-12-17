# ArabicLLM RAG Hub V10

**Arabic-first document intelligence · evidence-grounded search · local deployment**

منصة عربية للبحث داخل الوثائق والإجابة بمقتطفات موثّقة، مع واجهة RTL ولوحة متابعة وتصدير تقارير. صُممت كنسخة MVP مستقلة قابلة للعرض أمام لجنة التخرج، وليست منتجًا معتمدًا للاستخدام التنظيمي بعد.

## Capabilities

| Module | Implementation |
|---|---|
| Document ingestion | PDF, DOCX, UTF-8 TXT and Markdown; SHA-256 deduplication, bounded uploads |
| Arabic text processing | Unicode normalization, diacritic removal, Arabic/Persian digits, lightweight prefix variants |
| Retrieval | BM25 + reciprocal rank fusion (RRF); optional multilingual E5 sentence embeddings and FAISS inner-product index |
| Evidence | Original extracted quotes, real 1-based PDF page numbers; DOCX/TXT/MD section numbers, not invented pages |
| Answers | Extractive by default; optional local Ollama generation through LangChain with structural source-ID checks |
| Data | SQLite transactional document/chunk persistence, deletion, aggregate query telemetry |
| Interface | Responsive Arabic RTL search, document scope, source context, live analytics, JSON/CSV export |
| Integration | FastAPI OpenAPI, optional shared API key, health endpoint, Docker build |
| Quality | Automated test suite and reproducible synthetic evaluation |

## Quick start

Python 3.10–3.13 (3.11 or 3.12 recommended).

```bash
git clone https://github.com/bhhvcf7-glitch/arabicllm-rag-hub-v10.git
cd arabicllm-rag-hub-v10
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
pip install -e ".[test]"
uvicorn raghub.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. On the search screen click **تحميل وثائق تجريبية**, then ask «كم مدة الإجازة السنوية؟». The example is fictional and not Saudi labor-law guidance. Upload your own non-sensitive documents to replace the synthetic corpus.

API documentation: http://127.0.0.1:8000/docs.

### Neural semantic search (E5 + FAISS)

The default offline mode works without any model download or API key. Its vectors are hashed lexical/character features, **not neural semantic embeddings**. To use true multilingual embeddings:

```bash
pip install -e ".[semantic]"
# Linux/macOS:
export RAG_EMBEDDING=semantic
# Windows PowerShell instead: $env:RAG_EMBEDDING="semantic"
uvicorn raghub.main:app --host 127.0.0.1 --port 8000
```

The first semantic query downloads the configured E5 model if not cached. Internet and sufficient RAM are required. The model uses normalized query/passage embeddings; FAISS IndexFlatIP provides exact inner-product retrieval. No silent substitution for unavailable dependencies. Set RAG_MODEL to configure a compatible model; the default is intfloat/multilingual-e5-small.

### Optional local LLM

```bash
pip install -e ".[generation]"
# Install Ollama separately and pull an Arabic-capable model of your choice.
export RAG_OLLAMA_MODEL=your-installed-model
export RAG_OLLAMA_URL=http://127.0.0.1:11434
uvicorn raghub.main:app --host 127.0.0.1 --port 8000
```

PowerShell uses `$env:RAG_OLLAMA_MODEL="your-installed-model"`. Set the generation checkbox in the UI. Source-ID validation does **not** prove claim entailment; generated responses are explicitly labelled unverified. In the absence of a valid model reply, the system falls back to extractive evidence. By default no text is sent to an LLM. If you change the Ollama URL, you are responsible for the endpoint's data handling.

### Docker

```bash
docker compose up --build
```

The offline image binds host port 8000 to loopback only. The database persists in a named volume. This is not a multi-user public service.

## API examples

```bash
curl -X POST http://127.0.0.1:8000/api/demo
curl -X POST http://127.0.0.1:8000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"كم مدة الإجازة السنوية؟","top_k":3}'
curl http://127.0.0.1:8000/api/stats
```

If RAG_API_KEY is configured, add the X-API-Key header on every /api request. The UI prompts for the key and keeps it in session memory only.

## Architecture

```mermaid
flowchart LR
    U[Arabic RTL UI] --> A[FastAPI]
    A --> I[Bounded document parsing]
    I --> C[Page-aware chunking]
    C --> DB[(SQLite)]
    A --> R[Hybrid retrieval]
    DB --> R
    R --> BM[BM25]
    R --> V[Hashed vectors or E5 + FAISS]
    BM --> F[Reciprocal rank fusion]
    V --> F
    F --> G[Evidence gate]
    G --> E[Extractive answer]
    G --> L[Optional local LLM]
    L --> S[Source-ID validation]
    S --> E
    E --> U
    A --> M[Aggregate analytics]
```

## Test and evaluate

```bash
python -m unittest discover -s tests -v
python -m examples.evaluate --output docs/evaluation-local.json
# Optional browser E2E (also configured in GitHub Actions):
pip install playwright
python -m playwright install chromium
python tests/e2e_browser.py
# With installed neural model and FAISS:
python -m examples.evaluate --mode semantic
```

The included evaluation is a small, explicitly synthetic smoke test. Its scores measure retrieval and a simple expected-phrase check, not general Arabic statement accuracy or hallucination rates. See [assessment](docs/evaluation.md) and [actual local run](docs/evaluation-local.json).

## Engineering documentation

- [Architecture, ranking and limits](docs/architecture.md)
- [Assessment, metrics and research protocol](docs/evaluation.md)
- [Security model and production gates](docs/security.md)
- [Demo, roadmap and team division](docs/demo.md)

**Release status:** academic MVP. OCR, multi-tenant identity/isolation, external penetration testing, provider/semantic integration evaluation, PDF viewer with layout-level highlighting and production-scale load/restore testing remain future work.
