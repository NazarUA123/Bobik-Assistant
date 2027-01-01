"""Read-only Google Calendar. Desktop OAuth stays on this Windows session.

Client credentials and OAuth tokens use the existing OS-bound secret store.
The temporary loopback callback deliberately has no access log (OAuth codes).
Only a completed paginated fetch replaces the separate calendar cache.
"""
import asyncio
import base64
from datetime import datetime, timedelta, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
from .tls import verified_context
from fastapi import HTTPException, Request

from .browser import bounded_body

SCOPE = 'https://www.googleapis.com/auth/calendar.events.readonly'
AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN = 'https://oauth2.googleapis.com/token'
EVENTS = 'https://www.googleapis.com/calendar/v3/calendars/primary/events'


class GoogleCalendar:
    def __init__(self, db, vault, transport=None):
        self.db, self.vault, self.transport = db, vault, transport
        self.pending = None
        self.error = None
        self.lock = asyncio.Lock()
        with db.connect() as conn:
            conn.execute('CREATE TABLE IF NOT EXISTS google_calendar_cache(id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)')

    def _cache(self):
        with self.db.connect() as conn:
            row = conn.execute('SELECT value FROM google_calendar_cache WHERE id=1').fetchone()
        return json.loads(row['value']) if row else {}

    def _save_cache(self, value):
        with self.db.connect() as conn:
            conn.execute('INSERT OR REPLACE INTO google_calendar_cache VALUES(1,?)', (json.dumps(value),))

    def secret(self, name):
        try:
            value = self.vault.get('google_calendar_' + name)
            return json.loads(value) if value else None
        except Exception:
            raise HTTPException(503, 'Windows no pudo recuperar Google Calendar. Inicia BOBIK en tu sesión habitual.') from None

    def save_secret(self, name, value):
        try:
            self.vault.put('google_calendar_' + name, json.dumps(value))
        except Exception:
            raise HTTPException(503, 'Windows no pudo proteger Google Calendar con DPAPI.') from None

    def status(self):
        cache = self._cache()
        return {'configured': bool(self.secret('client')), 'connected': bool(self.secret('tokens')),
                'authorizing': bool(self.pending and not self.pending.done()),
                'last_sync': cache.get('last_sync'), 'error': self.error,
                'event_count': len(cache.get('events', [])), 'scope': 'read_only', 'calendar': 'primary'}

    async def configure(self, payload):
        try:
            if not isinstance(payload, dict) or not isinstance(payload.get('client_json'), str):
                raise ValueError()
            parsed = json.loads(payload['client_json'])
            client = parsed['installed']
            cid, secret = client['client_id'], client['client_secret']
            if (not isinstance(cid, str) or not cid.endswith('.apps.googleusercontent.com') or
                    len(cid) > 300 or not isinstance(secret, str) or not 1 <= len(secret) <= 300 or
                    client.get('auth_uri', AUTH) != AUTH or client.get('token_uri', TOKEN) != TOKEN):
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            raise HTTPException(422, 'Importa el JSON de un cliente OAuth de Google de tipo Aplicación de escritorio.') from None
        async with self.lock:
            # Validate/protect first: a failed import never erases the old account.
            self.save_secret('client', {'client_id': cid, 'client_secret': secret})
            await self._disconnect()
        return self.status()

    async def _disconnect(self):
        if self.pending and not self.pending.done():
            self.pending.cancel()
            await asyncio.gather(self.pending, return_exceptions=True)
        self.pending = None
        try:
            self.vault.delete('google_calendar_tokens')
        except Exception:
            raise HTTPException(503, 'Windows no pudo eliminar la conexión local de Google.') from None
        self._save_cache({})
        self.error = None

    async def disconnect(self):
        async with self.lock:
            await self._disconnect()
        return self.status()

    async def close(self):
        if self.pending and not self.pending.done():
            self.pending.cancel()
            await asyncio.gather(self.pending, return_exceptions=True)

    async def connect(self):
        async with self.lock:
            return await self._connect()

    async def _connect(self):
        client = self.secret('client')
        if not client:
            raise HTTPException(409, 'Importa primero el JSON OAuth de escritorio en los ajustes de este PC.')
        if self.pending and not self.pending.done():
            raise HTTPException(409, 'Ya hay una autorización de Google abierta; termínala o desconecta para reiniciar.')
        loop = asyncio.get_running_loop()
        result = loop.create_future()
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')

        def deliver(value):
            if not result.done():
                result.set_result(value)

        class Callback(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(handler):
                query = parse_qs(urlsplit(handler.path).query)
                valid = (urlsplit(handler.path).path == '/callback' and
                         query.get('state') == [state] and
                         len(query.get('code', query.get('error', []))) == 1)
                if valid:
                    loop.call_soon_threadsafe(deliver, query)
                handler.send_response(200 if valid else 400)
                handler.send_header('Content-Type', 'text/plain; charset=utf-8')
                handler.send_header('Cache-Control', 'no-store')
                handler.send_header('Referrer-Policy', 'no-referrer')
                handler.send_header('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")
                handler.end_headers()
                try:
                    handler.wfile.write(('Autorización recibida. Vuelve a BOBIK para comprobar la conexión.' if valid else
                                         'Autorización inválida. Vuelve a iniciar la conexión desde BOBIK.').encode())
                except OSError:
                    pass

        server = HTTPServer(('127.0.0.1', 0), Callback)
        server.timeout = 2
        redirect = f'http://127.0.0.1:{server.server_port}/callback'
        threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .1}, daemon=True).start()
        self.error = None

        async def finish():
            try:
                query = await asyncio.wait_for(result, 600)
                if 'error' in query:
                    self.error = 'Autorización cancelada en Google. Puedes volver a conectar.'
                    return
                tokens = await self.token_request({**client, 'code': query['code'][0],
                    'redirect_uri': redirect, 'code_verifier': verifier, 'grant_type': 'authorization_code'})
                if not tokens.get('refresh_token'):
                    self.error = 'Google no entregó acceso sin conexión. Reintenta concediendo el permiso.'
                    return
                self.save_secret('tokens', tokens)
                await self.sync()
            except asyncio.TimeoutError:
                self.error = 'La autorización de Google ha caducado. Pulsa Conectar para reintentar.'
            except asyncio.CancelledError:
                raise
            except HTTPException as exc:
                self.error = exc.detail
            except Exception:
                self.error = 'No se pudo completar la conexión con Google.'
            finally:
                await asyncio.to_thread(server.shutdown)
                server.server_close()

        self.pending = asyncio.create_task(finish())
        return {'authorization_url': AUTH + '?' + urlencode({'client_id': client['client_id'],
            'redirect_uri': redirect, 'response_type': 'code', 'scope': SCOPE, 'state': state,
            'code_challenge': challenge, 'code_challenge_method': 'S256',
            'access_type': 'offline', 'prompt': 'consent'}), 'expires_in': 600}

    async def token_request(self, form):
        try:
            async with httpx.AsyncClient(transport=self.transport, trust_env=False, timeout=20, verify=verified_context()) as client:
                response = await client.post(TOKEN, data=form)
            if response.status_code == 400 and response.json().get('error') == 'invalid_grant':
                raise HTTPException(401, 'El permiso de Google caducó o fue revocado. Vuelve a conectar en Ajustes.')
            if response.status_code != 200:
                raise ValueError()
            data = response.json()
            if not isinstance(data.get('access_token'), str) or not data['access_token']:
                raise ValueError()
            if 'scope' in data and SCOPE not in data['scope'].split():
                raise HTTPException(403, 'Google no concedió permiso de lectura del calendario.')
            return {k: data[k] for k in ('access_token', 'refresh_token') if k in data} | {
                'expires_at': time.time() + max(0, min(int(data.get('expires_in', 3600)), 86400))}
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(502, 'Google no pudo autorizar el calendario. Comprueba conexión y cliente OAuth.') from None

    async def access_token(self, force=False):
        tokens = self.secret('tokens')
        client = self.secret('client')
        if not tokens or not client:
            raise HTTPException(409, 'Conecta tu cuenta de Google en Ajustes de este PC.')
        if force or tokens.get('expires_at', 0) < time.time() + 60:
            try:
                refreshed = await self.token_request({**client, 'refresh_token': tokens['refresh_token'],
                                                      'grant_type': 'refresh_token'})
            except HTTPException as exc:
                if exc.status_code == 401:
                    self.vault.delete('google_calendar_tokens')
                raise
            tokens.update(refreshed)
            self.save_secret('tokens', tokens)
        return tokens['access_token']

    @staticmethod
    def event(item):
        if item.get('status') == 'cancelled':
            return None
        start, end = item.get('start', {}), item.get('end', {})
        all_day = 'date' in start
        first, last = start.get('date' if all_day else 'dateTime'), end.get('date' if all_day else 'dateTime')
        try:
            datetime.fromisoformat(first.replace('Z', '+00:00'))
            datetime.fromisoformat(last.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            raise ValueError('Invalid calendar event date') from None
        link = item.get('htmlLink', '')
        if not isinstance(link, str) or urlsplit(link).scheme != 'https' or urlsplit(link).hostname not in ('calendar.google.com', 'www.google.com'):
            link = ''
        return {'id': str(item['id'])[:1024], 'title': str(item.get('summary', 'Sin título'))[:500],
                'start': first, 'end': last, 'all_day': all_day,
                'location': str(item.get('location', ''))[:500], 'html_link': link}

    async def sync(self):
        async with self.lock:
            try:
                token = await self.access_token()
                now = datetime.now(timezone.utc)
                first, last = (now - timedelta(days=1)).isoformat(), (now + timedelta(days=90)).isoformat()
                params = {'timeMin': first, 'timeMax': last, 'singleEvents': 'true',
                          'orderBy': 'startTime', 'maxResults': 2500}
                events, pages, retried = [], set(), False
                async with httpx.AsyncClient(transport=self.transport, trust_env=False, timeout=30, verify=verified_context()) as client:
                    for _ in range(20):
                        response = await client.get(EVENTS, params=params, headers={'Authorization': 'Bearer ' + token})
                        if response.status_code == 401 and not retried:
                            token, retried = await self.access_token(force=True), True
                            response = await client.get(EVENTS, params=params, headers={'Authorization': 'Bearer ' + token})
                        if response.status_code == 401:
                            self.vault.delete('google_calendar_tokens')
                            raise HTTPException(401, 'Google revocó la conexión. Vuelve a conectar en Ajustes.')
                        if response.status_code == 403:
                            raise HTTPException(403, 'Google rechazó el acceso: activa Calendar API y concede lectura del calendario.')
                        if response.status_code != 200:
                            raise ValueError()
                        data = response.json()
                        events.extend(event for item in data.get('items', []) if (event := self.event(item)))
                        page = data.get('nextPageToken')
                        if not page:
                            break
                        if not isinstance(page, str) or len(page) > 2048 or page in pages:
                            raise ValueError()
                        pages.add(page)
                        params['pageToken'] = page
                    else:
                        raise HTTPException(502, 'El calendario supera el límite de 50.000 eventos en 90 días; no se guardó una copia parcial.')
                self._save_cache({'events': events, 'last_sync': time.time(),
                                                               'window_start': first, 'window_end': last})
                self.error = None
            except HTTPException as exc:
                self.error = exc.detail
                raise
            except Exception:
                self.error = 'No se pudo sincronizar con Google. Se conserva la última copia completa.'
                raise HTTPException(502, self.error) from None
        return self.events()

    def events(self):
        cache = self._cache()
        return {**self.status(), 'events': cache.get('events', []),
                'window_start': cache.get('window_start'), 'window_end': cache.get('window_end')}


def install_google_calendar(app, calendar):
    prefix = '/api/calendar/google'

    @app.get(prefix + '/status')
    async def status():
        return calendar.status()

    @app.get(prefix + '/events')
    async def events():
        status = calendar.status()
        if status['connected'] and (status['last_sync'] or 0) < time.time() - 300:
            try:
                return await calendar.sync()
            except HTTPException:
                pass  # Offline still exposes the explicitly stale, complete cache.
        return calendar.events()

    @app.post(prefix + '/sync')
    async def sync():
        return await calendar.sync()

    @app.put(prefix + '/config')
    async def config(request: Request):
        try:
            payload = json.loads(await bounded_body(request, 16000))
        except (ValueError, RecursionError):
            raise HTTPException(422, 'JSON OAuth inválido') from None
        return await calendar.configure(payload)

    @app.post(prefix + '/connect')
    async def connect():
        return await calendar.connect()

    @app.post(prefix + '/disconnect')
    async def disconnect():
        return await calendar.disconnect()
