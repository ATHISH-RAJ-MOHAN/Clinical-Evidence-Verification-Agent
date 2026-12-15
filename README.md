# Clinical Evidence & Verification Agent

[![CI](https://github.com/ATHISH-RAJ-MOHAN/Clinical-Evidence-Verification-Agent/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ATHISH-RAJ-MOHAN/Clinical-Evidence-Verification-Agent/actions/workflows/tests.yml)

## Project overview

A healthcare AI engineering demonstration that turns simulated patient-monitoring alerts into cited evidence summaries for human review. It combines scoped record retrieval, optional OpenAI evidence selection, deterministic verification and an interactive dashboard.

**Synthetic data only.** This independent project is not affiliated with Circadia Health or intended for patient care.

## Healthcare problem and proposed solution

A monitoring alert creates an evidence-gathering task: what did the chart record before the alert, which sources support the summary, and is information missing or contradictory?

The application retrieves records for the correct patient, facility, topic and alert time. It verifies proposed statements against original sources and flags data-quality problems for human review. This demonstrates a traceability layer that could complement a proactive monitoring workflow.

## Dashboard screenshots

![Dashboard showing conflicting respiratory observations](docs/screenshots/dashboard-desktop.png)

[View the mobile dashboard](docs/screenshots/dashboard-mobile.png).

## System architecture and agent workflow

```mermaid
flowchart TD
    A[Simulated alert] --> B[Alert validation]
    B --> C[Scoped evidence retrieval]
    C <--> D[(SQLite synthetic EHR)]
    C --> E[Data-quality checks]
    E --> F[Optional OpenAI evidence selection]
    F -->|Structured JSON / deterministic fallback| G[Independent source verification]
    G --> H[Cited report and human review]
    H --> I[(Reports and audit history)]
```

**LLM-powered:** the Clinical Summary Agent selects exact source excerpts and citation IDs using structured JSON. It does not generate a free-form clinical assessment. The model and compatible HTTPS endpoint are configurable.

**Deterministic:** alert validation, SQL retrieval, quality rules, verification and orchestration. Verification checks citations, exact text including numbers, timestamps and identity scope. Omitted source records are restored so model selection cannot hide conflicts. These components are not separate autonomous LLMs.

## Key features

- Patient/facility/topic/as-of-time filtering and a read-only mock EHR API.
- Clickable citations, rejected-claim reasons and an unsupported-claim demonstration.
- Missing, stale, conflicting, duplicate and invalid-unit checks; facility-specific freshness rules.
- Schema validation, bounded provider requests and visible deterministic fallback.
- Recorded observation charts, agent timings, saved reports and human review history.
- Eight synthetic scenarios covering respiratory trends, movement reduction, evidence gaps and source-quality problems.

## Technology stack

Python 3.10+ · FastAPI · Pydantic · SQLite · OpenAI-compatible Chat Completions · python-dotenv · HTML/CSS/JavaScript · pytest · Playwright · GitHub Actions. Docker is optional; no local model or vector database is required.

## Actual evaluation and testing results

Previously recorded local validation:

| Check | Result |
|---|---|
| Automated tests | 40 passed |
| Browser smoke test | Nine checks passed; zero JavaScript errors |
| Retrieval exact-set match | 8/8 synthetic cases |
| Citation correctness | 15/15 excerpts and timestamps |
| Unsupported claim rejection | 8/8 injected unknown-source claims |
| Data-quality recall | 7/7 labeled issues |
| Deterministic workflow latency | Mean 1.433 ms; maximum 1.712 ms |

[Measured benchmark output](docs/evaluation-results.json). Timing excludes final validation, persistence, HTTP and rendering. These curated synthetic results **do not establish clinical accuracy**, generalization, production performance or patient benefit.

**Latest live OpenAI check:** `live_smoke.py --live` passed: three proposed claims, zero rejections and three retained records. Model lookup returned HTTP 200 for configured model `gpt-6-luna`; structured Chat Completions succeeded. The earlier HTTP 401 was not reproduced; its historical cause is unverified. No credentials were displayed or changed.

## Quick-start instructions

Windows PowerShell, with Git and Python installed:

```powershell
git clone https://github.com/ATHISH-RAJ-MOHAN/Clinical-Evidence-Verification-Agent.git
cd Clinical-Evidence-Verification-Agent
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Try North / A-101, enable **Inject an unsupported claim**, or inspect South / A-103 for conflicting observations. Stop with **Ctrl+C**. API documentation: **http://127.0.0.1:8000/docs**; health: **http://127.0.0.1:8000/health**.

No key is required for deterministic mode. For OpenAI, edit local `.env` and restart:

```dotenv
OPENAI_API_KEY=YOUR_LOCAL_KEY
OPENAI_MODEL=gpt-4o-mini
```

Legacy `LLM_API_KEY`, `LLM_MODEL` and `LLM_CHAT_URL` take precedence over OpenAI defaults. Process environment values override `.env`. The default endpoint is `https://api.openai.com/v1/chat/completions`; use a model supporting structured output. Never commit `.env`.

Reproduce the tests and benchmark:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe evaluate.py
```

Using the same interpreter, `live_smoke.py --live` performs an optional provider check with three synthetic records. `browser_smoke.py` additionally requires `requirements-browser.txt` and installed Chrome.

Optional Docker:

```powershell
docker build -t clinical-evidence-demo .
docker run --rm -p 127.0.0.1:8000:8000 clinical-evidence-demo
```

## Healthcare safety and limitations

Human review is always required. The application does not diagnose, prescribe, recommend treatment or calculate clinical risk. Source matching verifies provenance, not clinical truth; incorrect source data can still match exactly.

The EHR interface uses simplified FHIR-inspired resources, not a commercial integration or FHIR-conformant server. Facility filtering is not authentication. SQLite is unencrypted; review events are not tamper-evident and do not authenticate reviewer identity. Known-pattern note quarantine is not general prompt-injection protection.

This is not production-ready, clinically validated or certified as HIPAA compliant. Do not enter real patient data. See [deployment considerations](docs/deployment-playbook.md).
