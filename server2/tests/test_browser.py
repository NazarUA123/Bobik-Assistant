import concurrent.futures
import json
import time

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.browser import bounded_body, mutate, pairing_code, prepare, snapshot
from backend.database import Database
from test_mobile import runtime, TOKEN

ORIGIN = 'https://192.168.1.10:9443'


def pair(client, db):
    code = pairing_code(db)['code']
    return client.post('/api/web/pair', json={'code': code}, headers={'origin': ORIGIN})


def test_pair_once_cookie_scope_revocation_and_native_preserved(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get('/api/web/state').status_code == 401
        code = pairing_code(db)['code']
        assert client.post('/api/web/pair', json={'code': code}, headers={'origin': 'https://evil.test'}).status_code == 403
        response = client.post('/api/web/pair', json={'code': code}, headers={'origin': ORIGIN})
        assert response.status_code == 200
        assert all(x in response.headers['set-cookie'].lower() for x in ['secure', 'httponly', 'samesite=strict'])
        assert client.post('/api/web/pair', json={'code': code}, headers={'origin': ORIGIN}).status_code == 401
        assert client.get('/api/web/state').json() == {'shopping': [], 'recipes': [], 'agenda': []}
        assert client.get('/api/settings').status_code == 403
        assert client.post('/api/voice/wakeword/train', json={}, headers={'origin': ORIGIN}).status_code == 403
        assert client.post('/api/assistant/command', json={'text': 'hola'}, headers={'origin': ORIGIN}).status_code == 200
        assert 'authorization' not in calls[-1].headers
        assert client.post('/api/chat', json={'message': 'hola'}, headers={'origin': ORIGIN}).status_code == 200
        assert client.post('/api/web/action', json={'type': 'shopping_clear'}).status_code == 403
        assert client.post('/api/web/logout', json={}, headers={'origin': ORIGIN}).status_code == 200
        assert client.get('/api/web/state').status_code == 401
        assert client.get('/api/health', headers={'authorization': 'Bearer ' + TOKEN}).status_code == 200


def test_browser_history_and_csrf_validation(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url=ORIGIN) as client:
        assert pair(client, db).status_code == 200
        assert client.get('/api/chat/history?conversation_id=' + 'a' * 36).status_code == 200
        assert calls[-1].url.query == b'conversation_id=' + b'a' * 36
        assert client.get('/api/chat/history?path=secrets').status_code == 422
        assert client.get('/api/web/state', headers={'sec-fetch-site': 'cross-site'}).status_code == 403
        assert client.post('/api/chat', json={}, headers={'origin': 'https://evil.test'}).status_code == 403
        assert client.post('/api/web/action', content='{}', headers={'origin': ORIGIN, 'content-type': 'text/plain'}).status_code == 403
        assert client.post('/api/web/action', content=b'x' * 24001, headers={'origin': ORIGIN, 'content-type': 'application/json'}).status_code == 413


def test_pairing_expiry_rate_limit_and_no_raw_session_in_db(tmp_path):
    app, db, _ = runtime(tmp_path)
    with TestClient(app, base_url=ORIGIN) as client:
        code = pairing_code(db)['code']
        with db.connect() as conn:
            conn.execute('UPDATE web_pairing SET expires=0')
        assert client.post('/api/web/pair', json={'code': code}, headers={'origin': ORIGIN}).status_code == 401
        for _ in range(7):
            assert client.post('/api/web/pair', json={'code': '00000000'}, headers={'origin': ORIGIN}).status_code == 401
        assert client.post('/api/web/pair', json={'code': code}, headers={'origin': ORIGIN}).status_code == 429
    app, db, _ = runtime(tmp_path / 'other')
    with TestClient(app, base_url=ORIGIN) as client:
        assert pair(client, db).status_code == 200
        token = client.cookies.get('bobik_web')
        assert token.encode() not in db.path.read_bytes()


def test_shared_data_atomic_and_persistent(tmp_path):
    db = Database(tmp_path / 'web.db'); prepare(db)
    def add(i):
        mutate(db, {'type': 'shopping_add', 'items': [f'producto {i}', 'Leche']})
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(add, range(15)))
    assert len(snapshot(Database(db.path))['shopping']) == 16
    mutate(db, {'type': 'shopping_check', 'items': ['leche'], 'completed': True})
    assert next(x for x in snapshot(db)['shopping'] if x['name'] == 'Leche')['completed']
    mutate(db, {'type': 'shopping_remove', 'items': ['LECHE']})
    assert len(snapshot(db)['shopping']) == 15
    result = mutate(db, {'type': 'recipe', 'recipe': {'title': 'Sopa', 'servings': 2, 'ingredients': ['agua', 'sal'], 'steps': ['Cocer.']}})
    assert result['state']['recipes'][0]['title'] == 'Sopa'
    result = mutate(db, {'type': 'schedule', 'kind': 'timer', 'title': 'Prueba', 'due_at_ms': int(time.time() * 1000) + 60000})
    item = result['state']['agenda'][0]
    mutate(db, {'type': 'schedule_dismiss', 'id': item['id']})
    assert snapshot(db)['agenda'][0]['dismissed']
    mutate(db, {'type': 'schedule_delete', 'id': item['id']})
    assert snapshot(db)['agenda'] == []


@pytest.mark.parametrize('action', [
    {'type': 'shopping_add', 'items': []}, {'type': 'shopping_add', 'items': ['x' * 121]},
    {'type': 'recipe', 'recipe': {}}, {'type': 'schedule', 'kind': 'timer', 'due_at_ms': 0, 'title': 'Pasado'},
    {'type': 'settings', 'api_key': 'forbidden'},
])
def test_invalid_mutations_never_commit(tmp_path, action):
    db = Database(tmp_path / 'web.db'); prepare(db)
    before = snapshot(db)
    with pytest.raises(HTTPException):
        mutate(db, action)
    assert snapshot(db) == before


def test_revoked_and_expired_browser_sessions_cannot_proxy(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url=ORIGIN) as client:
        assert pair(client, db).status_code == 200
        with db.connect() as conn:
            conn.execute('UPDATE web_sessions SET expires=0')
        assert client.get('/api/web/state').status_code == 401
        assert client.get('/api/chat/history').status_code == 403
        assert not calls
        assert pair(client, db).status_code == 200
        with db.connect() as conn:
            conn.execute('DELETE FROM web_sessions')
        assert client.get('/api/web/state').status_code == 401
        assert client.post('/api/assistant/command', json={'text': 'inicio'}, headers={'origin': ORIGIN}).status_code == 403
        assert not calls


@pytest.mark.parametrize('raw', [b'not json', b'[]', b'null', b'"action"', b'\xff', b'[' * 1100 + b']' * 1100])
def test_malformed_actions_return_validation_error_without_changes(tmp_path, raw):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url=ORIGIN) as client:
        assert pair(client, db).status_code == 200
        before = snapshot(db)
        response = client.post('/api/web/action', content=raw, headers={'origin': ORIGIN, 'content-type': 'application/json'})
        assert response.status_code == 422
        assert snapshot(db) == before
        assert not calls


@pytest.mark.parametrize('action', [
    {'type': 'shopping_add', 'items': ['leche\nsecreta']},
    {'type': 'shopping_add', 'items': ['\x00pan']},
    {'type': 'shopping_check', 'items': ['producto inexistente'], 'completed': 'false'},
    {'type': 'schedule', 'kind': 'timer', 'title': '  ', 'due_at_ms': int(time.time() * 1000) + 60000},
    {'type': 'recipe_delete', 'id': 'not-present'},
])
def test_invalid_action_values_are_atomic(tmp_path, action):
    db = Database(tmp_path / 'web.db'); prepare(db)
    before = snapshot(db)
    with pytest.raises(HTTPException):
        mutate(db, action)
    assert snapshot(db) == before


@pytest.mark.anyio
async def test_bounded_body_stops_before_reading_remaining_chunks():
    class RequestStream:
        headers = {}
        reads = 0
        async def stream(self):
            for chunk in (b'123', b'456', b'never consumed'):
                self.reads += 1
                yield chunk
    request = RequestStream()
    with pytest.raises(HTTPException) as exc:
        await bounded_body(request, 5)
    assert exc.value.status_code == 413
    assert request.reads == 2


def test_web_queries_and_static_source_paths_are_rejected(tmp_path):
    app, db, calls = runtime(tmp_path)
    with TestClient(app, base_url=ORIGIN) as client:
        assert pair(client, db).status_code == 200
        assert client.get('/api/web/state?secret=ignored').status_code == 422
        assert client.get('/api/health?secret=ignored').status_code == 422
        assert client.post('/api/web/action', json={'type': 'shopping_clear'}, headers={'origin': ORIGIN, 'content-type': 'application/jsonp'}).status_code == 403
        for path in ('/assets/../data/bobik.db', '/data/bobik.db', '/backend/main.py', '/assets/source.py', '/assets/%2e%2e%5cdata%5cbobik.db'):
            assert client.get(path).status_code in (403, 404)
        assert not calls
