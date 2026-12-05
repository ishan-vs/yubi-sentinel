from fastapi.testclient import TestClient
from src.backend.main import app

def test_health():
    r=TestClient(app).get('/api/health'); assert r.status_code==200 and r.json()['status']=='ok'

def test_idempotent_and_review():
    c=TestClient(app); h={'Idempotency-Key':'test-stable-key'}
    body={'call_id':'test-api','transcript':'Agent: Your returns are guaranteed.'}
    a=c.post('/api/audits',json=body,headers=h).json(); b=c.post('/api/audits',json=body,headers=h).json()
    assert a['id']==b['id']
    r=c.post('/api/audits/'+a['id']+'/review',json={'status':'reviewed','notes':'checked'})
    assert r.status_code==200 and r.json()['review_status']=='reviewed'

def test_metrics_and_list():
    c=TestClient(app); c.post('/api/audits',json={'transcript':'Agent: Hello.'})
    assert c.get('/api/audits').status_code==200
    assert c.get('/api/metrics').json()['total_calls']>=1

def test_batch_request_is_parsed_as_json_body():
    r=TestClient(app).post('/api/audits/batch',json=[{'call_id':'batch-test','transcript':'Agent: Hello.'}])
    assert r.status_code==200
    assert r.json()['count']==1 and r.json()['results'][0]['ok'] is True

def test_startup_seeds_labeled_demo_records_once():
    with TestClient(app) as c:
        rows=c.get('/api/audits?q=demo-').json()['items']
        assert len(rows)>=6
        before=c.get('/api/metrics').json()['total_calls']
        c.post('/api/audits/simulate')
        after=c.get('/api/metrics').json()['total_calls']
        assert before==after
