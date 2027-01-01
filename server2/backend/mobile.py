"""Opt-in TLS gateway. Only conversation/audio APIs, per-device revocation.

Run with scripts/start-remote.ps1, never on the default local server port.
The gateway does not expose settings, credentials or automation endpoints.
"""
from contextlib import asynccontextmanager
import hashlib
import re
import time

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

from .database import Database
from .phone_wake import PhoneWakeDetector
from .tls import verified_context
from .browser import install_browser, browser_authenticated, same_origin


def create_mobile_app(db, backend_url='http://127.0.0.1:8000', transport=None):
    with db.connect() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS mobile_access(id TEXT PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE, expires REAL NOT NULL, revoked INTEGER NOT NULL DEFAULT 0)')

    @asynccontextmanager
    async def lifespan(app):
        async with httpx.AsyncClient(base_url=backend_url, trust_env=False, verify=verified_context(),
                follow_redirects=False, timeout=httpx.Timeout(310, connect=5), transport=transport) as client:
            app.state.client = client
            yield

    app = FastAPI(title='BOBIK Mobile Gateway', docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=lifespan)
    install_browser(app, db)
    allowed = {('GET', '/api/health'), ('GET', '/api/setup/status'),
               ('GET', '/api/voice/status'), ('POST', '/api/chat'),
               ('POST', '/api/audio/stt'), ('POST', '/api/audio/tts'),
               ('POST', '/api/assistant/command'),
               ('POST', '/api/assistant/context'),
               ('GET', '/api/calendar/google/status'),
               ('GET', '/api/calendar/google/events'),
               ('POST', '/api/calendar/google/sync'),
               ('GET', '/api/voice/wakeword/phone'),
               ('POST', '/api/voice/wakeword/detect'),
               ('GET', '/api/voice/wakeword/calibration'),
               ('POST', '/api/voice/wakeword/samples'),
               ('POST', '/api/voice/wakeword/train')}

    @app.api_route('/{path:path}', methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'])
    async def proxy(path: str, request: Request):
        route = '/' + path
        device_id = None

        def reject(detail, status):
            # No credentials, query strings or audio payloads enter the audit.
            db.audit('mobile.request', {'device': device_id, 'route': route[:256]}, str(status))
            return JSONResponse({'detail': detail}, status)

        # Uvicorn TLS is configured by the opt-in launcher. Never honor a
        # forwarded-proto header from an untrusted network client.
        if request.url.scheme != 'https':
            return reject('https_required', 403)
        browser = browser_authenticated(db, request)
        if request.headers.get('origin') and (not browser or not same_origin(request)):
            return reject('native_client_only', 403)
        if browser and (not same_origin(request) or request.method != 'GET' and request.headers.get('origin') != str(request.base_url).rstrip('/')):
            return reject('same_origin_required', 403)
        cancellation = request.method == 'POST' and re.fullmatch(r'/api/chat/requests/[a-f0-9-]{36}/cancel', route)
        browser_history = browser and request.method == 'GET' and route == '/api/chat/history'
        # Browser calibration/training remains local to the PC administration.
        if browser and route in ('/api/voice/wakeword/calibration', '/api/voice/wakeword/samples', '/api/voice/wakeword/train'):
            return reject('mobile_route_forbidden', 403)
        if (request.method, route) not in allowed and not cancellation and not browser_history:
            return reject('mobile_route_forbidden', 403)
        auth = request.headers.get('authorization', '')
        token = auth[7:] if auth.startswith('Bearer ') else ''
        if not browser and not 32 <= len(token) <= 256:
            return reject('device_auth_required', 401)
        digest = hashlib.sha256(token.encode()).hexdigest()
        with db.connect() as conn:
            device = conn.execute('SELECT id FROM mobile_access WHERE token_hash=? AND revoked=0 AND expires>?', (digest, time.time())).fetchone()
        if not browser and not device:
            return reject('device_revoked_or_invalid', 401)
        device_id = 'web' if browser else device['id']
        params = None
        if browser_history:
            query = list(request.query_params.multi_items())
            if query and (len(query) != 1 or query[0][0] != 'conversation_id' or not re.fullmatch(r'[a-f0-9-]{36}', query[0][1])):
                return reject('invalid_history_query', 422)
            params = dict(query)
        elif route == '/api/voice/wakeword/samples':
            query = list(request.query_params.multi_items())
            if len(query) != 1 or query[0][0] != 'kind' or query[0][1] not in ('positive', 'negative'):
                return reject('invalid_sample_query', 422)
            # Rebuild from validated values; never proxy arbitrary query keys.
            params = {'kind': query[0][1]}
        elif request.url.query:
            return reject('unexpected_query', 422)
        limit = {'/api/assistant/command': 16_384,
                 '/api/assistant/context': 96_000,
                 '/api/audio/stt': 8_000_000,
                 '/api/voice/wakeword/samples': 160_100,
                 '/api/voice/wakeword/detect': PhoneWakeDetector.maximum_bytes,
                 '/api/voice/wakeword/train': 4_096}.get(route, 150_000)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > limit:
                return reject('request_too_large', 413)
            body.extend(chunk)
        client = app.state.client
        try:
            session = await client.get('/api/session')
            session.raise_for_status()
            upstream = await client.send(client.build_request(request.method, route, params=params,
                content=bytes(body), headers={'content-type': request.headers.get('content-type', 'application/json')}), stream=True)
        except httpx.HTTPError:
            return reject('local_backend_unavailable', 503)
        # A phone sends snapshots continuously while listening. Keep failures
        # visible without growing the database on every successful inference.
        if route != '/api/voice/wakeword/detect' or not 200 <= upstream.status_code < 300:
            db.audit('mobile.request', {'device': device_id, 'route': route}, str(upstream.status_code))
        async def stream():
            try:
                async for chunk in upstream.aiter_bytes():
                    yield chunk
            finally:
                await upstream.aclose()
        return StreamingResponse(stream(), status_code=upstream.status_code,
            headers={'content-type': upstream.headers.get('content-type', 'application/json'),
                     'cache-control': 'no-store', 'x-content-type-options': 'nosniff'})
    return app


def app_factory():
    import os
    from pathlib import Path
    root = Path(os.environ.get('BOBIK2_DATA_DIR', Path(__file__).resolve().parents[1] / 'data'))
    return create_mobile_app(Database(root / 'bobik.db'))
