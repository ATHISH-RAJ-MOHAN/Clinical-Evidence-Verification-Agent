from fastapi.testclient import TestClient
from app.main import app
from app import data, agents
import pytest

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('DEMO_DB',str(tmp_path/'test.sqlite3'))
    with TestClient(app) as c: yield c

def review(c,facility,alert,mode='extractive'):
    r=c.post(f'/api/facilities/{facility}/alerts/{alert}/review?mode={mode}')
    assert r.status_code==200
    return r.json()

def test_normal(client):
    r=review(client,'north','A-101')
    assert r['status']=='EVIDENCE_READY_FOR_REVIEW' and r['review_required']
    assert {e['id'] for e in r['evidence']}=={'E-001','E-002','E-003'}
    assert not r['flags']

def test_stale(client):
    assert 'STALE_OBSERVATIONS' in review(client,'north','A-102')['flags']

def test_conflict(client):
    r=review(client,'south','A-103')
    assert 'CONFLICTING_OBSERVATIONS' in r['flags']
    assert {'E-007','E-008'} <= {e['id'] for e in r['evidence']}

def test_missing(client):
    r=review(client,'south','A-104')
    assert 'MISSING_OBSERVATIONS' in r['flags'] and not r['evidence']

def test_facility_scope(client):
    assert client.post('/api/facilities/south/alerts/A-101/review').status_code==404
    assert all(x['facility']=='north' for x in client.get('/api/facilities/north/alerts').json())

def test_claim_verification_and_restoration(client):
    records=data.records_for(data.get_alert('north','A-101'))
    claims=[{'source_id':'E-002','quote':'invented result'},{'source_id':'E-010','quote':'Unrelated facility record; must never appear in north results.'},{'source_id':'E-003','quote':records[0]['text']}]
    verified,rejected,omitted=agents.VerificationAgent().verify(claims,records)
    assert rejected==2 and omitted==2 and {x['id'] for x in verified}=={'E-001','E-002','E-003'}

def test_llm_fallback(client,monkeypatch):
    monkeypatch.delenv('LLM_CHAT_URL',raising=False)
    r=review(client,'north','A-101','llm')
    assert r['mode']=='extractive' and r['notice']

def test_audit(client):
    r=review(client,'north','A-101')
    with data.connect() as c:
        row=c.execute('SELECT * FROM audit WHERE run_id=?',(r['run_id'],)).fetchone()
    assert row['facility']=='north' and row['alert_id']=='A-101'

def test_dashboard(client):
    assert 'Clinical Evidence Review' in client.get('/').text
    assert client.get('/health').json()['synthetic_demo']

def test_llm_malformed_claim(client,monkeypatch):
    monkeypatch.setattr(agents.EvidenceAgent,'propose',lambda self,records,mode: ([{'source_id':[]},None], 'llm', None))
    r=review(client,'north','A-101','llm')
    assert r['rejected_claims']==2 and r['restored_sources']==3
    assert 'UNSUPPORTED_CLAIMS_REJECTED' in r['flags']
