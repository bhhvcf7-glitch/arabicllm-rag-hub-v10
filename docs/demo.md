# Graduation presentation and roadmap

## 15-minute demo

- **2 minutes:** A team searches across long policy documents; demonstrate the cost of locating an answer manually.
- **5 minutes:** Open the Arabic dashboard, load the three fictional examples, query the leave policy, inspect source context and section. Upload a text-based PDF with multiple pages and show its actual PDF page citation. Ask about an unrelated topic to demonstrate refusal. Export the JSON evidence report.
- **3 minutes:** Explain normalization, page-aware chunking, BM25, normalized embeddings, FAISS, RRF and the difference between extraction and LLM synthesis.
- **5 minutes:** Show the real test results and explain the limits of the synthetic benchmark, false positives, OCR and data isolation. Review future work and Q&A.

## Three-person development plan (10 weeks)

| Week | Analyst / UX | Technical lead | QA / documentation |
|---|---|---|---|
| 1–2 | Requirements, user flows | Baseline ingestion & schema | Test design, corpus license review |
| 3–4 | Arabic RTL accessibility | Embedding / retrieval tuning | Ground truth, parser regression |
| 5–6 | Source viewer and workflow | Neural integration, guardrails | Held-out retrieval and answer metrics |
| 7–8 | Analytics & user interviews | Authentication and deployment hardening | Security, multilingual failure analysis |
| 9–10 | Demo and architecture | Performance and defect fixes | Reproducible results, final report |

## Discussion questions

- Why RAG instead of fine-tuning? Documents can change without retraining; source evidence is retrievable. Accuracy still depends on the retrieval and answer pipeline.
- How are pages preserved? Chunking is constrained to the source location. DOCX uses sections rather than fictitious page claims.
- Does a citation guarantee truth? No. Extraction preserves text, while optional generation validates only source references. Relevance and entailment must be tested.
- How do you handle no evidence? Retrieval gate refuses weak matches. Calibration on hard negatives is necessary before deployment.
- Why hybrid retrieval? BM25 helps exact names/numbers; neural embeddings can capture semantic relatedness. RRF combines rankings without equating incompatible score scales.
