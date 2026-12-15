"""HTTP boundary and read-only mock EHR adapter; no real PHI or authentication."""
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from . import config, data, agents
from .models import Facility, Report, ReviewDecision


@asynccontextmanager
async def lifespan(app):
    data.initialize()
    yield


app = FastAPI(title='Clinical Evidence & Verification Agent', version='0.2.0', lifespan=lifespan,
              description='Synthetic engineering demo. Source verification is not clinical validation. Human review required.')
app.mount('/static', StaticFiles(directory=Path(__file__).parent / 'static'), name='static')


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Do not echo untrusted request bodies into logs or errors.
    return JSONResponse(status_code=422, content={'detail': 'Invalid request. Check facility, identifiers and request schema.'})


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    logging.getLogger(__name__).error(json.dumps({'event': 'request_failed', 'error_type': type(exc).__name__}))
    return JSONResponse(status_code=500, content={'detail': 'Request could not be completed. No review result was approved. Retry or inspect local configuration.'})


@app.middleware('http')
async def response_headers(request, call_next):
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'" if request.url.path != '/docs' else "default-src 'self' https://cdn.jsdelivr.net; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' https://fastapi.tiangolo.com data:"
    return response


@app.get('/', include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / 'static' / 'index.html')


@app.get('/health')
def health():
    with data.connect() as conn:
        conn.execute('SELECT 1 FROM alerts LIMIT 1')
    return {'status': 'ok', 'synthetic_demo': True}


@app.get('/api/config')
def public_config():
    settings = config.llm_config()
    return {'llm_configured': bool(settings['key']), 'model': settings['model'],
            'policies': agents.POLICIES, 'synthetic_as_of': data.AS_OF,
            'facilities': [{'id': 'north', 'name': 'North · Meadowbrook'}, {'id': 'south', 'name': 'South · Lakeview'}]}


@app.get('/api/facilities/{facility}/alerts')
def list_alerts(facility: Facility):
    return data.alerts(facility)


@app.post('/api/facilities/{facility}/alerts/{alert_id}/review', response_model=Report)
def review(facility: Facility, alert_id: str, mode: Literal['extractive', 'llm'] = 'extractive', demo_unsupported: bool = False):
    alert = data.get_alert(facility, alert_id)
    if not alert:
        raise HTTPException(404, 'Alert not found for this facility')
    return agents.run(alert, mode, inject_unsupported=demo_unsupported)


def require_patient(facility, patient):
    if not any(p['id'] == patient for p in data.patients(facility)):
        raise HTTPException(404, 'Synthetic patient not found for this facility')


@app.get('/api/facilities/{facility}/patients')
def list_patients(facility: Facility):
    return data.patients(facility)


@app.get('/api/ehr/{facility}/patients/{patient}')
def ehr_patient(facility: Facility, patient: str):
    require_patient(facility, patient)
    return next(p for p in data.patients(facility) if p['id'] == patient)


@app.get('/api/ehr/{facility}/patients/{patient}/records')
def ehr_records(facility: Facility, patient: str):
    require_patient(facility, patient)
    return {'synthetic': True, 'records': data.patient_records(facility, patient)}


@app.get('/api/ehr/{facility}/patients/{patient}/observations')
def ehr_vitals(facility: Facility, patient: str):
    require_patient(facility, patient)
    return {'resourceType': 'Bundle', 'type': 'collection', 'entry': [
        {'resource': {'resourceType': 'Observation', 'id': r['id'], 'subject': {'reference': 'Patient/' + patient},
                      'facility': facility, 'effectiveDateTime': r['timestamp'], 'code': {'text': r['observation_key']},
                      'valueQuantity': {'value': float(r['value']), 'unit': r['unit']}}}
        for r in data.patient_records(facility, patient) if r['category'] == 'Observation']}


@app.get('/api/ehr/{facility}/patients/{patient}/encounters')
def ehr_encounters(facility: Facility, patient: str):
    require_patient(facility, patient)
    return [{'resourceType': 'Encounter', 'id': facility + '-' + patient,
             'status': 'in-progress', 'subject': {'reference': 'Patient/' + patient},
             'serviceProvider': {'reference': 'Organization/' + facility}, 'synthetic': True}]


@app.get('/api/ehr/{facility}/patients/{patient}/notes')
def ehr_notes(facility: Facility, patient: str):
    require_patient(facility, patient)
    return [r for r in data.patient_records(facility, patient) if r['category'] == 'Nursing note']


@app.get('/api/facilities/{facility}/audit')
def audit(facility: Facility):
    return data.audit_history(facility)


@app.get('/api/facilities/{facility}/reports/{run_id}', response_model=Report)
def get_report(facility: Facility, run_id: str):
    with data.connect() as conn:
        row = conn.execute('SELECT report_json FROM reports WHERE run_id=? AND facility=?', (run_id, facility)).fetchone()
        if not row:
            raise HTTPException(404, 'Report not found for this facility')
        result = json.loads(row['report_json'])
        decision = conn.execute('SELECT decision FROM review_events WHERE run_id=? AND facility=? ORDER BY id DESC LIMIT 1', (run_id, facility)).fetchone()
    if decision:
        result['human_review_status'] = decision['decision']
    return result


@app.post('/api/facilities/{facility}/reports/{run_id}/decision')
def record_decision(facility: Facility, run_id: str, decision: ReviewDecision):
    get_report(facility, run_id)
    now = datetime.now(timezone.utc).isoformat()
    with data.connect() as conn:
        conn.execute('INSERT INTO review_events(run_id,facility,created_at,decision) VALUES (?,?,?,?)', (run_id, facility, now, decision.decision))
    return {'run_id': run_id, 'human_review_status': decision.decision, 'created_at': now, 'review_required': True}


@app.get('/api/facilities/{facility}/reports/{run_id}/history')
def review_history(facility: Facility, run_id: str):
    get_report(facility, run_id)
    with data.connect() as conn:
        return [dict(r) for r in conn.execute('SELECT created_at,decision FROM review_events WHERE run_id=? AND facility=? ORDER BY id', (run_id, facility))]
