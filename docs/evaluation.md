# Evaluation and research protocol

Run `python -m examples.evaluate --output docs/evaluation-local.json` for the same fictional examples used by the demo. The runner measures Hit@1, Hit@5, MRR@5, expected phrase presence, refusal rate and in-process warm latency. Latency excludes model loading, HTTP, and ingestion. No production accuracy claim follows from this small, handcrafted test.

The local test suite covers normalization, windowing, vector norms, API validation, deduplication, genuine second-page PDF citation, DOCX location semantics, unsupported files, empty PDF, evidence quote inclusion, refusal, document scope, deletion, persistence, telemetry, exports and API key behavior.

For a defensible academic study: collect a licensed Arabic corpus with diverse document types, label questions with one or multiple gold source spans, include contradictory, near-match, numeric, dialectal, OCR and unsupported questions. Freeze train/calibration/test splits by document, not passage. Compare BM25, dense-only, hybrid and optional reranker under identical candidate budgets. Report retrieval metrics, answer entailment with human double annotation, selective risk/coverage curves, citation precision/recall, p50/p95 latency and uncertainty intervals. Calibrate thresholds only on development data and publish failures. Do not extrapolate the smoke results to real Saudi policies.
