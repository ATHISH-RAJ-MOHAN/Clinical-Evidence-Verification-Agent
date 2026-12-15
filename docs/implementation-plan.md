# Implementation priorities and completion

The original MVP had four alert fixtures, scoped SQLite retrieval, exact-quote verification, a single HTML dashboard and ten tests. The existing API routes and response fields were retained.

1. **Reliability and secrets:** load local configuration without revealing keys; add strict JSON schema and Pydantic validation, bounded provider requests, visible fallback, independent source checks. Completed. The live provider check returned HTTP 401; successful live inference is not claimed.
2. **Workflow and traceability:** separate alert validation, retrieval, summary, verification and quality components; record state transitions, latency, safe errors, full reports and append-only review events. Completed. A verification failure prevents report publication.
3. **Synthetic scenarios and EHR:** preserve original fixtures, add movement reduction, stale evidence, injection and source-quality scenarios, contextual vital signs, history and scoped REST resources. Completed. FHIR-inspired shapes are illustrative, not a conformance claim.
4. **Dashboard:** facility and patient filters, source-only charts, citations, rejection demonstration, timeline, fallback and human review state, persisted audit inspection. Completed and exercised in headless Chrome on desktop and mobile.
5. **Evaluation and delivery:** extend deterministic tests with mocked provider output, separate live and browser smoke checks, measured benchmark, screenshots, local setup, CI and optional Docker. Completed. See README and evaluation results for the actual measurements.
6. **Optional MCP:** deferred to keep focus on the tested end-to-end core. No placeholder server or MCP support claim is included.

The explicit orchestrator avoids additional graph/vector infrastructure for a tiny fixed dataset and an 8 GB laptop. A future customer adapter should separate source ingestion validation, authenticated access, scoped tool authorization and clinical evaluation before introducing actual healthcare data.
