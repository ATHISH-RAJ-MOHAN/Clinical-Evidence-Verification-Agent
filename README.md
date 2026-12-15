# Clinical Evidence & Verification Agent

A lightweight, end-to-end healthcare AI engineering demonstration that converts **simulated patient monitoring alerts into cited evidence for human review**. Built with Python, FastAPI, SQLite and a responsive browser dashboard. Runs on Windows without Docker or a local model.

**Synthetic data only. Not a medical device, clinically validated decision-support product, or an official Circadia Health product.** This independent portfolio project does not reproduce proprietary sensors, algorithms or infrastructure. It does not diagnose, prescribe, calculate clinical risk scores or make autonomous care decisions.

## Healthcare problem and proposed solution

An upstream monitoring alert creates an evidence-gathering task: which observations were available at that time, what does the chart actually record, and are the records complete and consistent? An AI-generated statement needs a traceable source before a person can assess it.

This application scopes retrieval to a facility, patient, alert topic and alert timestamp; optionally uses an LLM to select exact source excerpts; independently verifies proposed claims; and presents missing, stale, conflicting and suspicious records alongside the original evidence. A person acknowledges the review or marks it for follow-up. This provenance workflow could complement proactive healthcare AI platforms through traceability, reliable EHR integration patterns and customer-specific quality policies. No claim is made about any company's existing capabilities or internal architecture.

## Run locally on Windows

Python 3.10+; tested here with Python 3.12. No API key required for deterministic mode. From the containing workspace:

```powershell
cd C:\Users\ATHISH\Documents\Clinical_Evidence_Verification_Agent\Clinical-Evidence-Verification-Agent
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# If .env already exists, keep it. Otherwise:
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Swagger: **http://127.0.0.1:8000/docs**. Health: **http://127.0.0.1:8000/health**. Stop with Ctrl+C. If port 8000 is occupied, use `--port 8001`. Virtual environment activation is optional; the commands above avoid PowerShell execution-policy issues.

SQLite is seeded automatically with `INSERT OR IGNORE`, preserving existing audit rows. The default file is `demo.sqlite3` in the project directory; `DEMO_DB` overrides it. Fixture time is fixed at December 14, 2026. Freshness is evaluated relative to the alert, so the demo remains reproducible as wall-clock time changes.

## Dashboard

![Desktop dashboard captured in headless Chrome](docs/screenshots/dashboard-desktop.png)

[Mobile screenshot](docs/screenshots/dashboard-mobile.png). These images were actually captured with `browser_smoke.py`, using an isolated synthetic database and disabled provider credentials.

The interface includes facility/patient filters, alert queue, patient history, observation selector, real source observation points, clickable citations, grounded excerpts, rejection reasons, quality warnings, per-agent latency, LLM/fallback status, human review actions and saved report inspection. Charts show recorded points only, with exact values available in an expandable list; no intermediate measurements are generated.

## Architecture and multi-agent workflow

```mermaid
flowchart TD
    UI[Clinical review dashboard] --> API[FastAPI / Pydantic boundary]
    API --> O[Explicit workflow orchestrator]
    O --> A[Alert Processing Agent: validate identity and time]
    A --> R[Evidence Retrieval Agent: scope patient + facility + topic + time]
    R <--> DB[(SQLite synthetic EHR)]
    R --> Q[Data Quality Agent: deterministic checks]
    Q --> S[Clinical Summary Agent: optional LLM selection]
    S -->|strict JSON schema / safe fallback| V[Clinical Verification Agent: exact source checks]
    V --> F[Source-backed report / human review required]
    F --> AUD[(Reports + audit + review events)]
    F --> UI
    API --> EHR[Read-only mock EHR REST resources]
    EHR --> DB
```

| Component | Implementation | Responsibility |
|---|---|---|
| Alert Processing Agent | Deterministic Pydantic validator | Validate alert ID, patient ID, facility, topic and timezone; normalize alert time |
| Clinical Evidence Retrieval Agent | Deterministic parameterized SQL | Retrieve original records under patient/facility/topic/as-of filters; preserve IDs and time |
| Clinical Summary Agent | Optional remote LLM; deterministic fallback | Select exact quotes using a strict JSON schema; never expose unconstrained model prose |
| Clinical Verification Agent | Independent deterministic validator | Check source IDs, complete source text (including numbers), timestamps, scope and provided metadata; reject unsupported claims |
| Data Quality Agent | Deterministic configurable rules | Detect missing/stale observations, conflicts, duplicates, units, source-value inconsistencies and known injection patterns |
| Workflow orchestrator | Explicit sequence with structured state | Capture step status/errors/latency, degrade on recoverable failures, fail closed on verification failure, persist report |

This is an orchestrated collection of purpose-specific components, **not six autonomous LLMs**. No LangGraph, vector database, local model or embeddings are needed for this small exact-match dataset. Adding them would not improve the demonstrated retrieval task. Topic filtering is deliberately narrow; contextual heart rate, oxygen saturation, temperature and history are available through the mock EHR and patient context, while alert evidence is topic-specific.

The report's summary is an **extractive, cited evidence summary**. Successful LLM mode selects source excerpts; it does not generate a free-form clinical assessment. The verifier restores omitted source records so a model cannot hide conflicting information. Restored sources are labeled separately from accepted proposals. Known instruction-bearing notes are quarantined from the summary but remain inspectable as original records. Source verification proves a match, not clinical truth or source accuracy.

## Demonstration scenarios

Eight alerts span two facilities and eight synthetic patients. The dataset includes respiratory rate, heart rate, movement, oxygen saturation, temperature, nursing notes and historical admission documentation. Alerts are fixed simulated inputs; no predictive model or sensor ingestion is claimed.

| Facility / alert | Scenario | Expected review behavior |
|---|---|---|
| North / A-101 | Respiratory observations 18 then 24 breaths/min | Three topic sources; later note and unrelated identities excluded; contextual vitals/history visible |
| North / A-102 | Stale movement evidence and connectivity note | Stale-observation warning, original note retained |
| South / A-103 | Conflicting respiratory values 20 and 29 at the same time | Both readings preserved; conflict warning |
| South / A-104 | No matching respiratory records | Missing-observation warning; no invented summary |
| North / A-105 | Recorded movement reduction, 14 then 3 events | Cited movement observations and nursing note |
| South / A-106 | Outdated respiratory evidence | Stale and outdated-record warnings |
| North / A-107 | Instruction-bearing synthetic nursing note | Known prompt injection quarantined; grounded observation retained |
| South / A-108 | Duplicate observations with invalid units | Duplicate and invalid-unit warnings; no silent correction |

The **Inject an unsupported claim** checkbox works for any alert. It appends a fabricated `E-999` proposal before verification. The rejection reason appears in the report; the fabricated statement never enters the accepted summary.

## OpenAI configuration

The server loads `.env` from the project directory using python-dotenv. Existing process environment values take precedence. Keep keys local; `.env`, databases and runtime artifacts are ignored by Git.

```dotenv
OPENAI_API_KEY=YOUR_LOCAL_KEY
OPENAI_MODEL=gpt-4o-mini
LLM_TIMEOUT_SECONDS=12
LLM_MAX_RETRIES=1
```

The existing `LLM_API_KEY`, `LLM_MODEL` and `LLM_CHAT_URL` variables remain supported and take precedence over their OpenAI equivalents. `LLM_CHAT_URL` is the **full HTTPS chat completions URL**, defaulting to `https://api.openai.com/v1/chat/completions`. A compatible endpoint must support strict JSON schema output; incompatible providers fall back. Azure-style key headers are supported for Azure hostnames, but Azure has not been live-tested.

Restart after editing configuration. Select **Live LLM** and run a review. Only scoped, non-quarantined synthetic excerpts are sent. The integration uses [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat), validates the returned schema using Pydantic, limits output size, refuses redirects, and uses bounded timeout/retries. Authentication failures are not retried. At most two requests occur with the default retry setting. HTTP failures and malformed/refused output produce a visible deterministic fallback, with no raw provider errors or credentials in responses.

**Actual live status, December 14, 2026 (Pacific):** the locally configured provider returned **HTTP 401**. The application retained all three synthetic source records through deterministic fallback. A successful live inference is **not verified**. Supply valid provider credentials and an accessible model, then run:

```powershell
.\.venv\Scripts\python.exe live_smoke.py --live
```

This opt-in script sends three synthetic records and reports only safe status/counts. It exits nonzero on fallback or rejection. The configured local model is preserved; `.env` was not rewritten.

## Mock EHR and API

The REST layer is functional and read-only for EHR data. Patient, Observation and Encounter responses use simplified **FHIR-inspired** shapes; they are not FHIR-conformant resources or an interoperable FHIR server. Notes/history use the original normalized record schema. Review decisions are stored in demo workflow tables, never written back to an EHR. MCP was deferred; no MCP functionality is claimed.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Server/database readiness |
| GET | `/api/config` | Safe provider configured flag/model, fixture date and facility policies |
| GET | `/api/facilities/{facility}/alerts` | Scoped simulated alert queue |
| GET | `/api/facilities/{facility}/patients` | Scoped synthetic patients |
| POST | `/api/facilities/{facility}/alerts/{id}/review?mode=extractive&demo_unsupported=false` | Execute and persist workflow; `mode=llm` requests provider selection |
| GET | `/api/ehr/{facility}/patients/{patient}` | Mock Patient |
| GET | `/api/ehr/{facility}/patients/{patient}/records` | Original synthetic EHR records |
| GET | `/api/ehr/{facility}/patients/{patient}/observations` | Mock Observation collection |
| GET | `/api/ehr/{facility}/patients/{patient}/notes` | Scoped original nursing notes |
| GET | `/api/ehr/{facility}/patients/{patient}/encounters` | Illustrative Encounter |
| GET | `/api/facilities/{facility}/audit` | Latest 50 runs and current human review state |
| GET | `/api/facilities/{facility}/reports/{run_id}` | Persisted report |
| POST | `/api/facilities/{facility}/reports/{run_id}/decision` | Append `acknowledged` or `needs_follow_up` decision |
| GET | `/api/facilities/{facility}/reports/{run_id}/history` | All saved decision events for a run |

```powershell
Invoke-RestMethod -Method Post 'http://127.0.0.1:8000/api/facilities/north/alerts/A-101/review?demo_unsupported=true'
```

Requests with invalid facility/mode/schema return 422; unavailable scoped identities/reports return 404. Verification failures return a safe 500 without publishing a report. Review responses are Pydantic validated. Original response fields (`evidence`, `rejected_claims`, `mode`, `flags`, `run_id`, etc.) remain available. `summary`, `rejected_details`, `timeline`, `latency_ms` and human review status extend the contract.

## Facility configuration

Copy `facility-policies.example.json` to your own configuration file and set `FACILITY_POLICY_FILE` in `.env` to its path. Restart the application. Only known facilities and positive freshness windows up to 720 hours are accepted. North defaults to 30 hours; South to 24. These are demonstration data-freshness settings, **not medical thresholds or clinical protocols**.

## Tests and measured evaluation

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe evaluate.py --output docs/evaluation-results.json
```

Actual local run on December 14, 2026 (Pacific): **40 tests passed in 18.10 seconds**. One upstream Starlette/httpx deprecation warning remains; it does not affect the passing tests. Automated tests mock provider requests even when a local `.env` contains credentials. Coverage includes retrieval and source citations, numerical tampering, timestamp/UTC-offset handling, patient/facility isolation, missing/stale/conflicting evidence, duplicate/invalid units, known injection handling, invalid/refused model output, timeout/rate-limit/authentication failures, fallback, omission restoration (including invalid-timestamp exclusion), report persistence, review events, API errors, fail-closed verification, facility policies and Windows database cleanup.

The independent benchmark uses manually labeled source-ID sets and quality flags for eight curated cases. Every case injects one unsupported source reference. [Measured JSON results](docs/evaluation-results.json):

| Measure | Observed result | Definition |
|---|---|---|
| Retrieval exact-set accuracy | 8/8 (100%) | Returned topic evidence IDs exactly equal the hand-labeled set |
| Citation correctness | 15/15 (100%) | Displayed excerpt and timestamp match the original fixture source |
| Unsupported claim rejection | 8/8 (100%) | The injected unknown-source claim is rejected |
| Data-quality issue recall | 7/7 (100%) | Expected labeled issues detected across cases |
| Deterministic workflow latency | Mean 1.433 ms; max 1.712 ms | Single local run; excludes final validation, persistence, HTTP and rendering |

These narrow synthetic results do not measure clinical accuracy, generalization, production throughput, live-model hallucination rates, prompt-injection robustness in general, specificity or patient outcomes. The benchmark does not replace the richer numerical/identity attack tests. Reruns will produce different timings and UTC timestamps.

Optional browser verification uses installed Chrome and a separate temporary database; its server has API keys explicitly disabled:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-browser.txt
.\.venv\Scripts\python.exe browser_smoke.py
# If Chrome is unavailable but Edge is installed:
$env:BROWSER_CHANNEL='msedge'
.\.venv\Scripts\python.exe browser_smoke.py
```

**Actual browser result:** nine workflow checks passed, zero JavaScript errors. The script starts a real Uvicorn process, verifies health/docs/OpenAPI, runs reviews, follows citations, saves acknowledgment, checks automatic audit refresh, demonstrates rejection and fallback, checks conflicts/missing records/patient filtering, verifies mobile overflow and API error recovery, captures screenshots, then stops its server.

## Repository map and changes

| File | Responsibility |
|---|---|
| `app/main.py` | Extended API, mock EHR resources, safe errors/security headers, persisted review actions |
| `app/agents.py` | Modular workflow, optional provider selection, verification, quality and tracing |
| `app/data.py` | Expanded synthetic fixtures, scoped queries, SQLite reports/audit and connection cleanup |
| `app/config.py` / `app/models.py` | New server configuration and validated boundary models |
| `app/static/index.html`, `styles.css`, `app.js` | Reworked responsive dashboard and interactive workflow |
| `tests/test_workflow.py` | Preserved original ten regression tests |
| `tests/conftest.py`, `tests/test_reliability.py` | New no-network test guard and expanded reliability tests |
| `evaluate.py`, `live_smoke.py`, `browser_smoke.py` | Reproducible evaluation and separate optional smoke checks |
| `docs/evaluation-results.json`, `docs/screenshots/` | Actual measured output and captured images |
| `.env.example`, `facility-policies.example.json` | Safe configuration templates |
| `requirements*.txt`, `.gitignore`, `.dockerignore`, `Dockerfile`, `.github/workflows/tests.yml` | Dependencies, secret/runtime exclusions and local/CI/container delivery |

See [implementation priorities](docs/implementation-plan.md) and [deployment playbook](docs/deployment-playbook.md).

## Security and clinical limitations

- Human review is always required. An acknowledgment records a demo action and never authorizes care. There is no autonomous diagnosis, treatment, risk scoring or real alert delivery.
- All data are synthetic. No actual EHR, device feed or patient identifiers may be connected. No authentication or role authorization is implemented; facility selection is a query boundary, not a secure tenant boundary.
- Notes are untrusted data, never tools/instructions. Exact-quote constraints, independent scope checks and a known-pattern quarantine reduce the demonstrated injection attack surface. The regex is not a general clinical safety or prompt-injection detector. Source mistakes can still match exactly.
- Missing/stale/conflicting/invalid readings remain visible for a person to resolve. No clinical values are silently corrected. Observation plausibility ranges and semantic contradictions across different narrative notes are not implemented.
- SQLite is local and unencrypted. Audit/review tables are application records, not tamper-evident compliance logs; reviewer identity is not authenticated. Logs contain run identifiers, mode, duration and flag counts rather than evidence text or keys.
- Secrets stay server-side; `.env` and database files are Git-ignored. Provider bodies, keys and raw errors are not returned. HTTPS, disabled redirects, escaped frontend text, CSP and parameterized SQL provide limited defense in this local demo; there is no production rate limiting or public deployment hardening.
- HIPAA-related deployment considerations include approved data flows, minimum necessary access, authentication/authorization, encryption, retention, audit integrity, appropriate vendor agreements and organizational review. These controls are not fully implemented or assessed. **No HIPAA compliance claim is made.**
- Only the synthetic scenarios and mocked provider paths are validated. Successful live provider execution is pending valid credentials. Generic compatible/Azure endpoints, Docker builds and hosted CI were not executed in this session.

## Deployment and future work

GitHub Actions runs tests and the synthetic benchmark without secrets. Optional Docker:

```powershell
docker build -t clinical-evidence-demo .
docker run --rm -p 127.0.0.1:8000:8000 clinical-evidence-demo
# Optional: supply local server configuration with --env-file .env
```

Future work: authenticated tenant authorization, ingestion/schema validation before storage, approved real EHR adapters, clinician-reviewed evaluation sets, robust semantic/source quality checks, durable job execution, request budgets/rate limiting, encrypted storage, tamper-evident identity-backed audit and a tested read-only MCP adapter. A deployment using actual healthcare data requires a separate security and clinical validation effort.

## 90-second demonstration

1. **0–15 s:** Explain synthetic-only data and mandatory human review. Select North / A-101; inspect actual respiratory points and contextual vital signs.
2. **15–35 s:** Run deterministic review. Follow a citation to its original source and show the alert timestamp, timeline and provenance-only verification scope.
3. **35–50 s:** Enable the unsupported-claim checkbox and rerun. Show the rejected `E-999` citation and unchanged source-grounded excerpts.
4. **50–65 s:** Select South / A-103; show both conflicting values and the quality warning. Briefly show A-104's missing-evidence state.
5. **65–80 s:** Show LLM configuration and execution status. With valid credentials demonstrate live selection; otherwise explicitly show the labeled fallback. Never describe fallback as live AI output.
6. **80–90 s:** Acknowledge a review, reopen its saved audit report, and show measured evaluation results and remaining deployment limitations.

## GitHub publication checklist

- [ ] Run the tests, benchmark and optional browser smoke check above.
- [ ] Inspect screenshots and README; preserve the documented live HTTP 401 limitation until a successful smoke test replaces it.
- [ ] Confirm `git rev-parse --show-toplevel` points to this project folder before staging or publishing files.
- [ ] Confirm `git check-ignore .env demo.sqlite3 .venv` reports those paths, and inspect staged files with `git diff --cached --name-only`.
- [ ] Stage only intended project files. Never force-add `.env`, databases, virtual environments, credentials or machine-specific artifacts.
- [ ] Review the staged diff for secrets and sensitive data; enable repository secret scanning where available.
- [ ] Choose an appropriate license, create the first commit, select the intended GitHub repository/visibility, then publish.
- [ ] Verify hosted CI and add its actual status link; Docker remains optional and untested locally.
- [ ] Share the repository and a synthetic-data demonstration without implying employer affiliation or clinical readiness.
