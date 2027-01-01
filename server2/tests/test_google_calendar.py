import asyncio
import base64
import hashlib
import json
from pathlib import Path
import sys
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
from backend.tls import verified_context
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.database import Database
from backend.google_calendar import AUTH, EVENTS, SCOPE, TOKEN, GoogleCalendar
from backend.main import create_app
from backend.browser import pairing_code
from test_mobile import TOKEN as DEVICE_TOKEN, runtime as mobile_runtime


CLIENT = {'client_id': 'desktop.apps.googleusercontent.com', 'client_secret': 'desktop-secret'}


class MemoryVault:
    def __init__(self):
        self.values = {}

    def get(self, key):
        return self.values.get(key)

    def put(self, key, value):
        self.values[key] = value

    def delete(self, key):
        self.values.pop(key, None)


@pytest.fixture
def calendar(tmp_path):
    def unexpected(request):
        raise AssertionError(f'Unexpected Google request: {request.method} {request.url.path}')

    instance = GoogleCalendar(Database(tmp_path / 'calendar.db'), MemoryVault(),
                              transport=httpx.MockTransport(unexpected))
    instance.save_secret('client', CLIENT)
    instance.save_secret('tokens', {'access_token': 'original-access', 'refresh_token': 'saved-refresh',
                                    'expires_at': time.time() + 3600})
    return instance


def event(identifier='event-1', **overrides):
    return {'id': identifier, 'summary': 'Consulta',
            'start': {'dateTime': '2026-12-31T10:00:00+01:00'},
            'end': {'dateTime': '2026-12-31T11:00:00+01:00'},
            'htmlLink': 'https://calendar.google.com/calendar/event?eid=test', **overrides}


@pytest.mark.parametrize('client_json', [
    'not JSON', 'null', '[]', '{}', json.dumps({'web': CLIENT}),
    json.dumps({'installed': {**CLIENT, 'client_id': 'attacker.example'}}),
    json.dumps({'installed': {**CLIENT, 'client_secret': ''}}),
    json.dumps({'installed': {**CLIENT, 'auth_uri': 'https://attacker.example/auth'}}),
    json.dumps({'installed': {**CLIENT, 'token_uri': 'https://attacker.example/token'}}),
])
def test_invalid_config_preserves_existing_connection(calendar, client_json):
    before = dict(calendar.vault.values)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(calendar.configure({'client_json': client_json}))
    assert exc.value.status_code == 422
    assert calendar.vault.values == before
    assert calendar.status()['connected']


def test_paginated_sync_replaces_cache_only_when_complete_and_persists(calendar):
    calls = []

    def respond(request):
        calls.append(request)
        assert request.method == 'GET'
        assert str(request.url).startswith(EVENTS + '?')
        assert request.headers['authorization'] == 'Bearer original-access'
        assert request.url.params['singleEvents'] == 'true'
        assert request.url.params['orderBy'] == 'startTime'
        if 'pageToken' not in request.url.params:
            return httpx.Response(200, json={'items': [event(), event('cancelled', status='cancelled')],
                                             'nextPageToken': 'second-page'})
        assert request.url.params['pageToken'] == 'second-page'
        assert calendar.events()['events'] == []
        return httpx.Response(200, json={'items': [event('all-day', start={'date': '2027-01-02'},
                                                         end={'date': '2027-01-03'})]})

    calendar.transport = httpx.MockTransport(respond)
    result = asyncio.run(calendar.sync())
    assert len(calls) == 2
    assert [item['id'] for item in result['events']] == ['event-1', 'all-day']
    assert [item['all_day'] for item in result['events']] == [False, True]
    assert result['last_sync'] > 0 and result['window_start'] < result['window_end']
    reopened = GoogleCalendar(Database(calendar.db.path), calendar.vault, calendar.transport)
    assert reopened.events() == result


def test_expired_access_refreshes_once_and_preserves_refresh_token(calendar):
    calendar.save_secret('tokens', {'access_token': 'expired', 'refresh_token': 'saved-refresh', 'expires_at': 0})
    calls = []

    def respond(request):
        calls.append(request)
        if str(request.url) == TOKEN:
            assert request.method == 'POST'
            assert parse_qs(request.content.decode()) == {
                'client_id': [CLIENT['client_id']], 'client_secret': [CLIENT['client_secret']],
                'refresh_token': ['saved-refresh'], 'grant_type': ['refresh_token']}
            return httpx.Response(200, json={'access_token': 'renewed', 'expires_in': 3600, 'scope': SCOPE})
        assert request.method == 'GET' and request.headers['authorization'] == 'Bearer renewed'
        return httpx.Response(200, json={'items': []})

    calendar.transport = httpx.MockTransport(respond)
    asyncio.run(calendar.sync())
    assert len(calls) == 2
    assert calendar.secret('tokens')['refresh_token'] == 'saved-refresh'
    assert calendar.secret('tokens')['access_token'] == 'renewed'
    assert calendar.secret('tokens')['expires_at'] > time.time() + 3500


def test_unauthorized_events_refreshes_and_retries_read_once(calendar):
    methods = []

    def respond(request):
        methods.append(request.method)
        if str(request.url) == TOKEN:
            return httpx.Response(200, json={'access_token': 'renewed', 'scope': SCOPE})
        if request.headers['authorization'] == 'Bearer original-access':
            return httpx.Response(401)
        assert request.headers['authorization'] == 'Bearer renewed'
        return httpx.Response(200, json={'items': [event()]})

    calendar.transport = httpx.MockTransport(respond)
    assert asyncio.run(calendar.sync())['event_count'] == 1
    assert methods == ['GET', 'POST', 'GET']


@pytest.mark.parametrize('failure', ['server', 'network', 'invalid-event', 'repeated-page', 'forbidden'])
def test_failed_sync_keeps_last_complete_cache(calendar, failure):
    calendar.transport = httpx.MockTransport(lambda request: httpx.Response(200, json={'items': [event('cached')]}))
    before = asyncio.run(calendar.sync())

    def respond(request):
        if 'pageToken' not in request.url.params:
            return httpx.Response(200, json={'items': [event('partial')], 'nextPageToken': 'second'})
        if failure == 'network':
            raise httpx.ConnectError('offline', request=request)
        if failure == 'invalid-event':
            return httpx.Response(200, json={'items': [event(start={'dateTime': 'invalid'})]})
        if failure == 'repeated-page':
            return httpx.Response(200, json={'items': [], 'nextPageToken': 'second'})
        return httpx.Response(403 if failure == 'forbidden' else 503)

    calendar.transport = httpx.MockTransport(respond)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(calendar.sync())
    assert exc.value.status_code == (403 if failure == 'forbidden' else 502)
    after = calendar.events()
    for field in ('events', 'last_sync', 'window_start', 'window_end'):
        assert after[field] == before[field]
    assert after['error']


def test_token_response_requires_calendar_read_scope(calendar):
    calendar.transport = httpx.MockTransport(lambda request: httpx.Response(
        200, json={'access_token': 'wrong-permissions', 'scope': 'openid email'}))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(calendar.token_request({'grant_type': 'refresh_token'}))
    assert exc.value.status_code == 403
    assert calendar.secret('tokens')['access_token'] == 'original-access'


def test_revoked_refresh_disconnects_but_keeps_complete_cache(calendar):
    calendar.transport = httpx.MockTransport(lambda request: httpx.Response(200, json={'items': [event('cached')]}))
    before = asyncio.run(calendar.sync())
    calendar.save_secret('tokens', {'access_token': 'expired', 'refresh_token': 'revoked', 'expires_at': 0})
    calendar.transport = httpx.MockTransport(lambda request: httpx.Response(400, json={'error': 'invalid_grant'}))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(calendar.sync())
    assert exc.value.status_code == 401
    assert not calendar.status()['connected']
    assert calendar.events()['events'] == before['events']
    assert calendar.events()['last_sync'] == before['last_sync']


def test_loopback_callback_validates_state_and_uses_pkce(calendar):
    exchanges = []

    def respond(request):
        if str(request.url) == TOKEN:
            exchanges.append(parse_qs(request.content.decode()))
            return httpx.Response(200, json={'access_token': 'authorized', 'refresh_token': 'offline-refresh',
                                             'expires_in': 3600, 'scope': SCOPE})
        assert request.method == 'GET' and request.headers['authorization'] == 'Bearer authorized'
        return httpx.Response(200, json={'items': [event()]})

    calendar.transport = httpx.MockTransport(respond)

    async def exercise():
        result = await calendar.connect()
        try:
            auth = urlsplit(result['authorization_url'])
            query = parse_qs(auth.query)
            assert auth.scheme + '://' + auth.netloc + auth.path == AUTH
            assert query['scope'] == [SCOPE]
            assert query['access_type'] == ['offline'] and query['prompt'] == ['consent']
            assert query['code_challenge_method'] == ['S256']
            redirect = query['redirect_uri'][0]
            assert urlsplit(redirect).hostname == '127.0.0.1'
            assert urlsplit(redirect).path == '/callback'
            assert calendar.status()['authorizing']
            async with httpx.AsyncClient(trust_env=False, timeout=5, verify=verified_context()) as client:
                for invalid in ({'state': 'wrong-state', 'code': 'code'},
                                {'state': query['state'][0]},
                                {'state': query['state'][0], 'code': ['one', 'two']}):
                    response = await client.get(redirect + '?' + urlencode(invalid, doseq=True))
                    assert response.status_code == 400
                    assert calendar.status()['authorizing'] and not exchanges
                response = await client.get(redirect + '?' + urlencode({'state': query['state'][0], 'code': 'valid-code'}))
                assert response.status_code == 200
                assert response.headers['cache-control'] == 'no-store'
                assert response.headers['referrer-policy'] == 'no-referrer'
            await asyncio.wait_for(asyncio.shield(calendar.pending), 5)
            assert len(exchanges) == 1
            form = exchanges[0]
            assert form['code'] == ['valid-code'] and form['redirect_uri'] == [redirect]
            assert form['grant_type'] == ['authorization_code']
            verifier = form['code_verifier'][0]
            challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
            assert challenge == query['code_challenge'][0]
            assert 43 <= len(verifier) <= 128
            assert calendar.secret('tokens')['refresh_token'] == 'offline-refresh'
            assert calendar.events()['event_count'] == 1 and not calendar.status()['authorizing']
        finally:
            await calendar.close()

    asyncio.run(exercise())


def test_desktop_account_routes_require_local_session(tmp_path, monkeypatch):
    vault = MemoryVault()
    app = create_app(tmp_path, secret_store=vault, transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json={'models': []})))
    connected = []

    async def connect():
        connected.append(True)
        return {'authorization_url': AUTH + '?test=true', 'expires_in': 600}

    monkeypatch.setattr(app.state.google_calendar, 'connect', connect)
    monkeypatch.setattr(app.state.audio, 'warm_tts', lambda: None)
    routes = [('PUT', '/api/calendar/google/config', {'client_json': json.dumps({'installed': CLIENT})}),
              ('POST', '/api/calendar/google/connect', {}),
              ('POST', '/api/calendar/google/disconnect', {})]
    with TestClient(app) as client:
        for method, route, body in routes:
            response = client.request(method, route, json=body)
            assert response.status_code == 401
            assert response.json()['detail'] == 'session_required'
        assert not vault.values and not connected
        assert client.get('/api/session').status_code == 200
        response = client.put(routes[0][1], json=routes[0][2])
        assert response.status_code == 200 and response.json()['configured']
        response = client.post(routes[1][1], json={})
        assert response.status_code == 200 and response.json()['authorization_url'].startswith(AUTH)
        assert connected == [True]
        response = client.post(routes[2][1], json={})
        assert response.status_code == 200 and not response.json()['connected']
        assert json.loads(vault.values['google_calendar_client']) == CLIENT


@pytest.mark.parametrize('authentication', ['bearer', 'browser'])
def test_lan_calendar_routes_allow_reads_sync_and_reject_account_changes(tmp_path, authentication):
    app, db, calls = mobile_runtime(tmp_path)
    origin = 'https://192.168.1.10:9443'
    allowed = [('GET', '/api/calendar/google/status'), ('GET', '/api/calendar/google/events'),
               ('POST', '/api/calendar/google/sync')]
    forbidden = [('PUT', '/api/calendar/google/config'), ('POST', '/api/calendar/google/connect'),
                 ('POST', '/api/calendar/google/disconnect')]
    with TestClient(app, base_url=origin) as client:
        for method, route in allowed:
            assert client.request(method, route, json={}).status_code == 401
        assert not calls
        if authentication == 'bearer':
            client.headers['authorization'] = 'Bearer ' + DEVICE_TOKEN
        else:
            code = pairing_code(db)['code']
            response = client.post('/api/web/pair', json={'code': code}, headers={'origin': origin})
            assert response.status_code == 200 and client.cookies.get('bobik_web')
            client.headers['origin'] = origin
        for method, route in allowed:
            response = client.request(method, route, json={})
            assert response.status_code == 200 and response.json() == {'status': 'ok'}
            assert calls[-1].method == method and calls[-1].url.path == route
            assert 'authorization' not in calls[-1].headers
            assert 'bobik_web' not in calls[-1].headers.get('cookie', '')
        before = len(calls)
        for method, route in forbidden:
            response = client.request(method, route, json={'client_json': json.dumps({'installed': CLIENT})})
            assert response.status_code == 403
            assert response.json()['detail'] == 'mobile_route_forbidden'
        assert len(calls) == before
