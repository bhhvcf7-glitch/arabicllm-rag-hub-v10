# Threat model and production gates

The intended initial deployment is a single trusted local workspace; not a multi-tenant SaaS system. All authenticated users sharing a key can read and delete every document.

## Implemented controls

- Loopback quick-start and Docker port binding; optional constant-time shared API-key check for every document/query/export endpoint.
- No uploaded source binary is rendered or executed; only extracted text, displayed with textContent, is returned. Files are parsed in memory; names are reduced to a basename.
- Bounded uploads, page and corpus size; DOCX uncompressed-size check. No arbitrary URL ingestion, web search, remote tools or pickle deserialization.
- Parameterized SQL, foreign-key cascading deletion, SHA-256 deduplication.
- Security headers and no-store on data API responses. No cross-origin permissions configured.
- Retrieval-only default. Optional local LLM receives untrusted evidence as data and uses source-ID validation. This is not a complete prompt-injection defense.
- No original question text saved in telemetry; answers and documents can still exist in browser memory or exports.

## Before real organizational use

1. Implement individual identity, authorization and tenant-specific access checks on every document, index, export and query.
2. Isolate document parsers in sandboxed worker processes with hard resource/time limits, enforce upload limits at the reverse proxy before multipart parsing, and add content scanning.
3. Use TLS, secure secret storage, access logging, rate limits and retention/backup/restore policies. A shared key is insufficient for high-risk deployments. Avoid sending sensitive data to any unapproved model endpoint.
4. Complete privacy and data-governance assessment; encrypted transport/storage and secure deletion where required.
5. Evaluate Arabic text extraction on actual authorized documents, including tables, OCR, and right-to-left layouts. Calibrate refusal and run prompt injection/grounding red-team tests.
6. Conduct independent security and scalability review. This repository does not certify compliance with any law or security standard.
