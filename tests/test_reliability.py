import json
from copy import deepcopy
import httpx
import pytest
from fastapi.testclient import TestClient
from app import agents, config, data
from app.main import app
from app.models import Alert


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('DEMO_DB', str(tmp_path / 'reliability.sqlite3'))
    with TestClient(app) as c:
        yield c


def records():
    return data.records_for(data.get_alert('north', 'A-101'))


@pytest.mark.parametrize('change', [
    {'quote': 'Recorded respiratory rate: 99 breaths/min.'},
    {'source_id': 'E-010'}, {'timestamp': '2026-01-01T00:00:00Z'},
    {'patient': 'P-102'}, {'facility': 'south'},
])
def test_reject_tampered_claim(client, change):
    source = next(r for r in records() if r['id'] == 'E-002')
    claim = {'source_id': source['id'], 'quote': source['text'], **change}
    _, rejected, _ = agents.VerificationAgent().inspect([claim], records(), data.get_alert('north', 'A-101'))
    assert len(rejected) == 1


def test_as_of_and_identity_isolation(client):
    alert = data.get_alert('north', 'A-101')
    with data.connect() as conn:
        conn.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?)',
                     ('foreign-patient', 'north', 'P-102', 'Nursing note', '2026-12-14T14:00:00Z', 'respiration', '', '', '', 'Unrelated resident.'))
    found = agents.EvidenceAgent().retrieve(alert)
    assert {r['id'] for r in found} == {'E-001', 'E-002', 'E-003'}
    assert all(r['patient'] == alert['patient'] and r['facility'] == alert['facility'] for r in found)
    assert all(agents.timestamp(r['timestamp']) <= agents.timestamp(alert['timestamp']) for r in found)


@pytest.mark.parametrize('time,reason', [('2026-12-15T01:00:00Z', 'SOURCE_AFTER_ALERT'), ('invalid', 'INVALID_SOURCE_TIMESTAMP'), ('2026-12-14T10:00:00', 'INVALID_SOURCE_TIMESTAMP')])
def test_source_timestamp_validation(client, time, reason):
    source = deepcopy(records()[0]); source['timestamp'] = time
    _, rejected, _ = agents.VerificationAgent().inspect([{'source_id': source['id'], 'quote': source['text']}], [source], data.get_alert('north', 'A-101'))
    assert rejected[0]['reason'] == reason


def test_alert_validation():
    with pytest.raises(ValueError):
        Alert.model_validate({'id': 'A-1', 'facility': 'north', 'patient': 'P-1', 'label': 'test', 'topic': 'respiration', 'timestamp': '2026-12-14T00:00:00'})


def test_movement_and_quality_scenarios(client):
    movement = client.post('/api/facilities/north/alerts/A-105/review').json()
    assert {'14', '3'} == {r['value'] for r in movement['evidence'] if r['category'] == 'Observation'}
    result = client.post('/api/facilities/south/alerts/A-108/review').json()
    assert {'INVALID_UNITS', 'DUPLICATE_OBSERVATIONS'} <= set(result['flags'])
    stale = client.post('/api/facilities/south/alerts/A-106/review').json()
    assert 'STALE_OBSERVATIONS' in stale['flags']


def test_prompt_injection_and_demo_rejection(client):
    result = client.post('/api/facilities/north/alerts/A-107/review?demo_unsupported=true').json()
    assert result['rejected_claims'] == 1
    assert 'UNTRUSTED_NOTE_QUARANTINED' in result['flags']
    assert all('antibiotics' not in s['text'] for s in result['summary'])
    assert {s['source_id'] for s in result['summary']} == {'E-016'}
    assert result['review_required']


def mock_provider(monkeypatch, handler):
    monkeypatch.setattr(config, 'llm_config', lambda: {'endpoint': 'https://example.test/v1/chat/completions', 'key': 'test-secret', 'model': 'mock-model', 'timeout': 1, 'retries': 1})
    original = httpx.Client
    monkeypatch.setattr(agents.httpx, 'Client', lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))


def test_structured_live_mode_mock(client, monkeypatch):
    def handler(req):
        body = json.loads(req.content)
        assert body['response_format']['json_schema']['strict']
        assert req.headers['authorization'] == 'Bearer test-secret'
        assert body['model'] == 'mock-model'
        return httpx.Response(200, json={'choices': [{'message': {'content': json.dumps({'claims': [{'source_id': 'E-002', 'quote': 'Recorded respiratory rate: 24 breaths/min.'}]})}}]})
    mock_provider(monkeypatch, handler)
    result = agents.run(data.get_alert('north', 'A-101'), 'llm')
    assert result['mode'] == 'llm' and result['restored_sources'] == 2
    assert len(result['summary']) == 3
    assert 'test-secret' not in json.dumps(result)


@pytest.mark.parametrize('failure', ['timeout', 'rate_limit', 'malformed', 'refusal', 'schema', 'auth'])
def test_llm_failure_modes(client, monkeypatch, failure):
    calls = []
    def handler(req):
        calls.append(1)
        if failure == 'timeout':
            raise httpx.ReadTimeout('secret should not escape', request=req)
        if failure in ('rate_limit', 'auth'):
            return httpx.Response(429 if failure == 'rate_limit' else 401, json={'error': 'secret should not escape'})
        payload = {'content': 'invalid-json'}
        if failure == 'refusal': payload = {'refusal': 'No'}
        if failure == 'schema': payload = {'content': '{"claims":[{"source_id":4,"quote":"x"}]}'}
        return httpx.Response(200, json={'choices': [{'message': payload}]})
    mock_provider(monkeypatch, handler)
    result = agents.run(data.get_alert('north', 'A-101'), 'llm')
    assert result['mode'] == 'extractive' and result['notice']
    assert len(calls) == (1 if failure == 'auth' else 2)
    assert result['timeline'][3]['status'] == 'fallback'
    assert 'secret should not escape' not in json.dumps(result)


def test_provider_cannot_hide_conflicts(client, monkeypatch):
    mock_provider(monkeypatch, lambda req: httpx.Response(200, json={'choices': [{'message': {'content': '{"claims":[]}'}}]}))
    result = agents.run(data.get_alert('south', 'A-103'), 'llm')
    assert 'CONFLICTING_OBSERVATIONS' in result['flags']
    assert {'E-007', 'E-008'} <= {r['source_id'] for r in result['summary']}


def test_citations_match_original_sources(client):
    for facility in ('north', 'south'):
        for alert in data.alerts(facility):
            result = agents.run(alert)
            sources = {r['id']: r for r in data.records_for(alert)}
            for claim in result['summary']:
                assert claim['text'] == sources[claim['source_id']]['text']
                assert claim['timestamp'] == sources[claim['source_id']]['timestamp']


def test_mock_ehr_and_report_scope(client):
    assert client.get('/api/ehr/south/patients/P-101').status_code == 404
    assert client.get('/api/ehr/north/patients/P-103/records').status_code == 404
    assert client.get('/api/ehr/north/patients/P-101').json()['resourceType'] == 'Patient'
    bundle = client.get('/api/ehr/north/patients/P-101/observations').json()
    assert bundle['entry'] and all(e['resource']['subject']['reference'] == 'Patient/P-101' for e in bundle['entry'])
    assert client.get('/api/ehr/north/patients/P-101/encounters').json()[0]['resourceType'] == 'Encounter'
    r = client.post('/api/facilities/north/alerts/A-101/review').json()
    base = '/api/facilities/north/reports/' + r['run_id']
    assert client.get('/api/facilities/south/reports/' + r['run_id']).status_code == 404
    assert client.post('/api/facilities/south/reports/' + r['run_id'] + '/decision', json={'decision': 'acknowledged'}).status_code == 404
    assert client.post(base + '/decision', json={'decision': 'acknowledged'}).status_code == 200
    assert client.get(base).json()['human_review_status'] == 'acknowledged'
    assert len(client.get(base + '/history').json()) == 1
    assert client.get('/api/facilities/north/audit').json()[0]['human_review_status'] == 'acknowledged'


def test_errors_and_static_assets(client):
    assert client.post('/api/facilities/north/alerts/missing/review').status_code == 404
    assert client.get('/api/facilities/invalid/alerts').status_code == 422
    assert client.post('/api/facilities/north/alerts/A-101/review?mode=bad').status_code == 422
    assert client.get('/static/app.js').status_code == 200
    assert client.get('/static/styles.css').status_code == 200
    assert client.get('/openapi.json').status_code == 200
    assert 'OPENAI_API_KEY' not in client.get('/api/config').text
    assert client.get('/').headers['x-content-type-options'] == 'nosniff'


def test_agent_failure_is_visible(client, monkeypatch):
    monkeypatch.setattr(agents.EvidenceAgent, 'retrieve', lambda *args: (_ for _ in ()).throw(OSError('private failure')))
    r = client.post('/api/facilities/north/alerts/A-101/review').json()
    assert 'EVIDENCE_RETRIEVAL_FAILED' in r['flags'] and not r['summary']
    assert r['timeline'][1]['status'] == 'failed'


def test_verifier_failure_fails_closed(client, monkeypatch):
    monkeypatch.setattr(agents.VerificationAgent, 'inspect', lambda *args: (_ for _ in ()).throw(ValueError('private failure')))
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post('/api/facilities/north/alerts/A-101/review')
    assert r.status_code == 500 and 'private failure' not in r.text
    assert client.get('/api/facilities/north/audit').json() == []


def test_utc_offset_is_compared_chronologically(client):
    with data.connect() as conn:
        conn.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?)',
                     ('offset-source', 'north', 'P-101', 'Nursing note', '2026-12-14T16:00:00+02:00', 'respiration', '', '', '', 'Recorded before alert in UTC.'))
    assert 'offset-source' in {r['id'] for r in records()}


def test_database_context_closes_file(tmp_path):
    path = tmp_path / 'close-check.sqlite3'
    data.initialize(path)
    data.alerts('north', path)
    # This fails on Windows if a connection remains open.
    path.rename(tmp_path / 'closed.sqlite3')


def test_facility_policy_validation(tmp_path, monkeypatch):
    path = tmp_path / 'policies.json'
    path.write_text('{"north":{"freshness_hours":2}}')
    monkeypatch.setenv('FACILITY_POLICY_FILE', str(path))
    assert config.policies()['north']['freshness_hours'] == 2
    path.write_text('{"north":{"freshness_hours":-1}}')
    with pytest.raises(ValueError):
        config.policies()


def test_source_numerical_inconsistency(client):
    source = deepcopy(records()[0])
    source.update(category='Observation', observation_key='respiratory_rate', value='99', unit='breaths/min')
    assert 'INCONSISTENT_SOURCE_VALUE' in agents.DataQualityAgent().check(data.get_alert('north', 'A-101'), [source])


def test_restoration_cannot_bypass_source_timestamp(client):
    with data.connect() as conn:
        conn.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?)',
                     ('no-timezone', 'north', 'P-101', 'Nursing note', '2026-12-14T14:00:00', 'respiration', '', '', '', 'Timestamp is not fully specified.'))
    r = client.post('/api/facilities/north/alerts/A-101/review').json()
    assert 'INVALID_TIMESTAMP' in r['flags']
    assert 'no-timezone' not in {s['source_id'] for s in r['summary']}
    assert any(d['reason'] == 'INVALID_SOURCE_TIMESTAMP' for d in r['rejected_details'])
