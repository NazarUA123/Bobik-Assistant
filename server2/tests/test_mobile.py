import hashlib
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.database import Database
from backend.mobile import create_mobile_app


TOKEN = 'device-test-token-with-more-than-thirty-two-characters'


def runtime(tmp_path, detection_status=200):
    db = Database(tmp_path / 'test.db')
    calls = []
    def handle(request):
        calls.append(request)
        if request.url.path == '/api/session':
            return httpx.Response(200, json={'authenticated': True}, headers={'set-cookie': 'bobik_session=local-only; Path=/; HttpOnly'})
        assert request.headers.get('cookie') == 'bobik_session=local-only'
        assert 'authorization' not in request.headers
        if request.url.path == '/api/chat':
            return httpx.Response(200, text='event: done\ndata: {"type":"done"}\n\n', headers={'content-type': 'text/event-stream'})
        if request.url.path == '/api/voice/wakeword/detect' and detection_status != 200:
            return httpx.Response(detection_status, json={'detail': 'detector_unavailable_or_invalid'})
        return httpx.Response(200, json={'status': 'ok'})
    app = create_mobile_app(db, transport=httpx.MockTransport(handle))
    with db.connect() as conn:
        conn.execute('INSERT INTO mobile_access VALUES(?,?,?,?,0)', ('test-device','Android',hashlib.sha256(TOKEN.encode()).hexdigest(),time.time()+60))
    return app, db, calls


def test_mobile_tls_auth_scope_and_revocation(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url='https://192.168.1.10:9443') as client:
        assert client.get('/api/health').status_code == 401
        client.headers['Authorization'] = 'Bearer ' + TOKEN
        assert client.get('/api/settings').status_code == 403
        assert client.get('/api/session').status_code == 403
        assert client.get('/api/health', headers={'origin':'https://evil.test'}).status_code == 403
        assert not calls
        response = client.post('/api/chat', json={'message':'Hola'})
        assert response.status_code == 200
        assert 'event: done' in response.text
        assert len(calls) == 2
        with db.connect() as conn:
            conn.execute('UPDATE mobile_access SET revoked=1')
        assert client.get('/api/health').status_code == 401
        assert len(calls) == 2
    assert TOKEN.encode() not in (tmp_path / 'test.db').read_bytes()


def test_mobile_rejects_http_and_oversized_body(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url='http://192.168.1.10:9443', headers={'authorization':'Bearer '+TOKEN}) as client:
        assert client.get('/api/health').status_code == 403
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization':'Bearer '+TOKEN}) as client:
        assert client.post('/api/chat', content=b'x'*150001).status_code == 413
        assert not calls


def test_mobile_expired_device_is_rejected(tmp_path):
    app, db, calls = runtime(tmp_path)
    with db.connect() as conn:
        conn.execute('UPDATE mobile_access SET expires=?', (time.time()-1,))
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization':'Bearer '+TOKEN}) as client:
        assert client.get('/api/health').status_code == 401
        assert not calls


def test_mobile_assistant_scope_body_and_query(tmp_path):
    app, db, calls = runtime(tmp_path)
    route = '/api/assistant/command'
    with TestClient(app, base_url='https://192.168.1.10:9443') as client:
        assert client.post(route, json={'text': 'sube el volumen'}).status_code == 401
        client.headers['authorization'] = 'Bearer ' + TOKEN
        assert client.post(route+'?execute=yes', json={'text': 'hola'}).status_code == 422
        assert client.post(route, content=b'x'*16385).status_code == 413
        assert client.get(route).status_code == 403
        assert not calls
        assert client.post(route, json={'text': 'sube el volumen'}).status_code == 200
        assert calls[-1].url.path == route
        assert calls[-1].url.query == b''
        assert calls[-1].content == b'{"text":"sube el volumen"}'
        with db.connect() as conn:
            conn.execute('UPDATE mobile_access SET revoked=1')
        assert client.post(route, json={'text': 'hola'}).status_code == 401
        assert len(calls) == 2


WAKE_ROUTES = [('GET', '/api/voice/wakeword/calibration'),
               ('POST', '/api/voice/wakeword/samples?kind=positive'),
               ('POST', '/api/voice/wakeword/train'),
               ('GET', '/api/voice/wakeword/phone'),
               ('POST', '/api/voice/wakeword/detect')]


@pytest.mark.parametrize('method,route', WAKE_ROUTES)
def test_mobile_wakeword_routes_require_live_device(tmp_path, method, route):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url='https://192.168.1.10:9443') as client:
        assert client.request(method, route).status_code == 401
        client.headers['Authorization'] = 'Bearer ' + TOKEN
        with db.connect() as conn:
            conn.execute('UPDATE mobile_access SET revoked=1')
        assert client.request(method, route).status_code == 401
        with db.connect() as conn:
            conn.execute('UPDATE mobile_access SET revoked=0, expires=?', (time.time()-1,))
        assert client.request(method, route).status_code == 401
        assert not calls


def test_mobile_wakeword_calibration_and_training(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization': 'Bearer '+TOKEN}) as client:
        assert client.get('/api/voice/wakeword/calibration').status_code == 200
        assert client.post('/api/voice/wakeword/train', json={}).status_code == 200
        assert [(req.method, req.url.path) for req in calls] == [
            ('GET', '/api/session'), ('GET', '/api/voice/wakeword/calibration'),
            ('GET', '/api/session'), ('POST', '/api/voice/wakeword/train')]
        assert calls[-1].content == b'{}'
        assert calls[-1].headers['content-type'] == 'application/json'
        for route in ('/api/settings', '/api/voice/wakeword/start', '/api/voice/wakeword/stop'):
            assert client.post(route, json={}).status_code == 403
        assert len(calls) == 4


@pytest.mark.parametrize('kind', ['positive', 'negative'])
def test_mobile_wakeword_sample_query_and_wav_limit(tmp_path, kind):
    app, db, calls = runtime(tmp_path)
    wav = b'RIFF' + b'x' * (160_100 - 4)
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization': 'Bearer '+TOKEN}) as client:
        assert client.post('/api/voice/wakeword/samples?kind='+kind, content=wav,
                           headers={'content-type': 'audio/wav'}).status_code == 200
        assert calls[-1].url.query == ('kind='+kind).encode()
        assert calls[-1].content == wav
        assert calls[-1].headers['content-type'] == 'audio/wav'
        assert client.post('/api/voice/wakeword/samples?kind='+kind, content=wav+b'x').status_code == 413
        assert len(calls) == 2


@pytest.mark.parametrize('query', ['', '?kind=other', '?kind=', '?kind=Positive',
                                  '?kind=positive&kind=negative', '?kind=positive&kind=positive',
                                  '?kind=positive&path=other', '?path=positive',
                                  '?kind=positive%26path%3Dother'])
def test_mobile_wakeword_rejects_invalid_sample_query(tmp_path, query):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization': 'Bearer '+TOKEN}) as client:
        assert client.post('/api/voice/wakeword/samples'+query, content=b'RIFF').status_code == 422
        assert not calls


def test_mobile_wakeword_rejects_extra_query_and_large_training_request(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization': 'Bearer '+TOKEN}) as client:
        assert client.get('/api/voice/wakeword/calibration?path=other').status_code == 422
        assert client.post('/api/voice/wakeword/train?kind=positive', json={}).status_code == 422
        assert client.post('/api/voice/wakeword/train', content=b' ' * 4097).status_code == 413
        assert not calls


def test_mobile_phone_detection_forwards_wav_without_success_audit(tmp_path):
    app, db, calls = runtime(tmp_path)
    raw = b'RIFF' + b'x' * (128_100 - 4)
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization': 'Bearer '+TOKEN}) as client:
        assert client.get('/api/voice/wakeword/phone').status_code == 200
        with db.connect() as conn:
            baseline = conn.execute('SELECT count(*) FROM actions').fetchone()[0]
        for _ in range(3):
            assert client.post('/api/voice/wakeword/detect', content=iter([raw[:64000], raw[64000:]]),
                               headers={'content-type': 'audio/wav'}).status_code == 200
        assert len(calls) == 8
        assert calls[-1].url.query == b''
        assert calls[-1].content == raw
        assert calls[-1].headers['content-type'] == 'audio/wav'
        with db.connect() as conn:
            assert conn.execute('SELECT count(*) FROM actions').fetchone()[0] == baseline


@pytest.mark.parametrize('method,route', [('GET', '/api/voice/wakeword/phone'),
                                         ('POST', '/api/voice/wakeword/detect')])
def test_mobile_phone_rejects_query_and_insecure_clients(tmp_path, method, route):
    app, db, calls = runtime(tmp_path)
    headers = {'authorization': 'Bearer '+TOKEN}
    with TestClient(app, base_url='http://192.168.1.10:9443', headers=headers) as client:
        assert client.request(method, route).status_code == 403
    with TestClient(app, base_url='https://192.168.1.10:9443', headers=headers) as client:
        assert client.request(method, route, headers={'origin': 'https://untrusted.test'}).status_code == 403
        assert client.request(method, route+'?path=arbitrary').status_code == 422
        assert client.request(method, route+'?kind=positive&kind=negative').status_code == 422
        assert client.request('PUT' if method == 'POST' else 'POST', route).status_code == 403
    assert not calls
    with db.connect() as conn:
        rows = list(conn.execute('SELECT detail,status FROM actions'))
    assert [row['status'] for row in rows] == ['403', '403', '422', '422', '403']
    assert all(TOKEN not in row['detail'] and 'arbitrary' not in row['detail'] for row in rows)


def test_mobile_phone_detection_limits_and_audits_denials(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization': 'Bearer '+TOKEN}) as client:
        assert client.post('/api/voice/wakeword/detect', content=iter([b'x' * 128100, b'x']),
                           headers={'content-type': 'audio/wav'}).status_code == 413
        client.headers.pop('authorization')
        assert client.post('/api/voice/wakeword/detect', content=b'RIFF').status_code == 401
    assert not calls
    with db.connect() as conn:
        rows = list(conn.execute('SELECT detail,status FROM actions'))
    assert [row['status'] for row in rows] == ['413', '401']
    assert all(TOKEN not in row['detail'] and 'RIFF' not in row['detail'] for row in rows)


@pytest.mark.parametrize('status', [422, 503])
def test_mobile_phone_detection_audits_backend_rejections(tmp_path, status):
    app, db, _ = runtime(tmp_path, detection_status=status)
    with TestClient(app, base_url='https://192.168.1.10:9443', headers={'authorization': 'Bearer '+TOKEN}) as client:
        assert client.post('/api/voice/wakeword/detect', content=b'RIFF',
                           headers={'content-type': 'audio/wav'}).status_code == status
    with db.connect() as conn:
        rows = list(conn.execute('SELECT status FROM actions'))
    assert [row['status'] for row in rows] == [str(status)]
