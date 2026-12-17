# Engineering architecture

## Lifecycle

1. Validate file extension and size, parse in memory, retain extracted text and source location. PDF locations are real page indices; DOCX paragraphs/table rows are sections because document pagination depends on rendering. Plain text form-feed boundaries are sections.
2. Normalize only the retrieval representation. Preserve human-readable source spelling in chunks. The window is 105 words with 20 words overlap and never crosses a location.
3. Insert metadata and chunks atomically in SQLite, deduplicate by SHA-256. The original binary is not retained; the source viewer shows extracted text, not the rendered original.
4. Build a derived index from a consistent chunk snapshot, cache it by ordered chunk IDs. Corpus changes invalidate the cache on the next query; deletion also clears the memory cache. The database is authoritative.
5. Retrieve by BM25 and normalized vector inner product. Optional E5 uses query/passage prefixes and FAISS IndexFlatIP; offline mode uses signed hashed word and character n-gram features.
6. Apply the evidence gate, order by RRF, keep at most one winning passage per document/location. Return extractive snippets and source metadata, or refuse.
7. Optionally request local LLM synthesis with a constrained JSON schema and verify that every claim provides source IDs which actually exist; fall back to the extractive answer on invalid model output.

## Ranking

BM25 uses k1=1.2, b=0.75 and smoothed IDF. Term variants cover common Arabic definite/article prefixes. RRF score = 1/(60 + lexical rank) + 1/(60 + vector rank), with missing ranks contributing zero. Results are stable within a snapshot using chunk ID tie-breaking.

The heuristic evidence gate requires coverage at least 0.34, at least two matched distinct question tokens (one for a one-token question), and cosine >= 0.08. Semantic mode may also admit a passage with cosine >= 0.87. Neither threshold is calibrated for a population, and cosine is NOT a probability of answer correctness. An unrelated or unsupported question with overlapping vocabulary can pass. Selective answering requires held-out calibration and answer-level entailment testing.

## Storage and scaling

SQLite WAL, foreign keys, multi-statement transactions and digest uniqueness. The service limits uploads to 20 MiB, PDF pages to 300, corpus to 15,000 chunks and single request sources to 10. The in-memory vector cache is local to each process, and SQLite contains extracted content. Use one app worker initially. Ranking scans candidate chunks; it is not a benchmark for million-document datasets. Concurrent requests that started before deletion can still return their prior snapshot; no guarantee of secure erasure.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Service and configured modes |
| GET/POST | /api/documents | List / upload multipart file |
| DELETE | /api/documents/{id} | Delete document and chunks |
| POST | /api/demo | Idempotent fictional evidence corpus |
| POST | /api/ask | Search with optional document scope and generation |
| GET | /api/stats | Aggregate activity and recommendations |
| GET | /api/export/analytics | CSV time series |
| POST | /api/export/answer | JSON snapshot supplied by client |

The export is a convenience report, not a signed or immutable audit event.
