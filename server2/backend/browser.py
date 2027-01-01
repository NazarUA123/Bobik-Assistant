"""Paired LAN browser access and shared web data. No provider settings or secrets.

The web agenda is persisted here; delivery belongs to an open browser. Native
Android keeps its own agenda and data, and its existing bearer protocol.
"""
import hashlib
import json
from pathlib import Path
import secrets
import time
import unicodedata
from uuid import uuid4

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

COOKIE = 'bobik_web'


async def bounded_body(request, limit):
    """Reject oversized streams before accumulating them in application memory."""
    length = request.headers.get('content-length')
    if length is not None:
        if not length.isascii() or not length.isdigit():
            raise HTTPException(422, 'Longitud de solicitud inválida')
        if len(length) > 9 or int(length) > limit:
            raise HTTPException(413, 'Solicitud demasiado grande')
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, 'Solicitud demasiado grande')
        body.extend(chunk)
    return bytes(body)


def valid_text(value, maximum):
    return (isinstance(value, str) and 1 <= len(value) <= maximum and bool(value.strip()) and
            not any(unicodedata.category(char) == 'Cc' for char in value))


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def prepare(db):
    with db.connect() as conn:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS web_pairing(hash TEXT PRIMARY KEY, expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS web_sessions(hash TEXT PRIMARY KEY, expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS web_data(id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL);
        ''')
        conn.execute('INSERT OR IGNORE INTO web_data VALUES(1,?)',
                     (json.dumps({'shopping': [], 'recipes': [], 'agenda': []}),))


def pairing_code(db):
    prepare(db)
    code = f'{secrets.randbelow(100000000):08d}'
    expires = time.time() + 600
    with db.connect() as conn:
        conn.execute('DELETE FROM web_pairing')
        conn.execute('INSERT INTO web_pairing VALUES(?,?)', (digest(code), expires))
    return {'code': code, 'expires': expires}


def browser_authenticated(db, request):
    token = request.cookies.get(COOKIE, '')
    if not 32 <= len(token) <= 128:
        return False
    with db.connect() as conn:
        return bool(conn.execute('SELECT 1 FROM web_sessions WHERE hash=? AND expires>?',
                                 (digest(token), time.time())).fetchone())


def same_origin(request):
    origin = request.headers.get('origin')
    return (not origin or origin == str(request.base_url).rstrip('/')) and request.headers.get('sec-fetch-site') not in ('cross-site', 'same-site')


def snapshot(db):
    with db.connect() as conn:
        return json.loads(conn.execute('SELECT value FROM web_data WHERE id=1').fetchone()[0])


def mutate(db, action):
    """Atomic mutations shared by paired browsers; never trust a model as code."""
    from .recipes import validate_recipe
    kind = action.get('type')
    with db.connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        state = json.loads(conn.execute('SELECT value FROM web_data WHERE id=1').fetchone()[0])
        reply = ''
        if kind in ('shopping_add', 'shopping_remove', 'shopping_check'):
            from .assistant_actions import _fold
            items = action.get('items')
            if not isinstance(items, list) or not 1 <= len(items) <= 20 or any(not valid_text(x, 120) for x in items):
                raise HTTPException(422, 'Productos inválidos')
            if kind == 'shopping_check' and type(action.get('completed')) is not bool:
                raise HTTPException(422, 'Indica comprado o pendiente')
            count = 0
            for name in items:
                key = _fold(name.strip())
                found = next((x for x in state['shopping'] if _fold(x['name']) == key), None)
                if kind == 'shopping_add' and not found:
                    if len(state['shopping']) >= 200:
                        raise HTTPException(409, 'La lista admite 200 productos')
                    state['shopping'].append({'id': str(uuid4()), 'name': name.strip(), 'completed': False}); count += 1
                elif kind == 'shopping_remove' and found:
                    state['shopping'].remove(found); count += 1
                elif kind == 'shopping_check' and found:
                    found['completed'] = action['completed']; count += 1
            reply = f'Lista guardada. {count} productos actualizados.'
        elif kind == 'shopping_clear':
            state['shopping'] = []; reply = 'Lista de la compra vaciada.'
        elif kind == 'recipe':
            try:
                recipe = validate_recipe(json.dumps(action.get('recipe'), ensure_ascii=False))
            except (ValueError, TypeError):
                raise HTTPException(422, 'Receta inválida') from None
            state['recipes'].insert(0, recipe)
            state['recipes'] = state['recipes'][:100]
            reply = f'Receta {recipe["title"]} guardada en el servidor.'
        elif kind == 'recipe_delete':
            found = next((x for x in state['recipes'] if x['id'] == action.get('id')), None)
            if not found:
                raise HTTPException(404, 'Receta no encontrada')
            state['recipes'].remove(found)
            reply = 'Receta eliminada.'
        elif kind == 'schedule':
            due = action.get('due_at_ms')
            title = action.get('title')
            if (action.get('kind') not in ('timer', 'alarm', 'reminder') or type(due) is not int or
                    not time.time() * 1000 < due <= (time.time() + 366 * 86400) * 1000 or
                    not valid_text(title, 240)):
                raise HTTPException(422, 'Aviso inválido o fecha pasada')
            if len(state['agenda']) >= 200:
                raise HTTPException(409, 'La agenda admite 200 avisos; elimina los antiguos')
            state['agenda'].append({'id': str(uuid4()), 'kind': action['kind'], 'title': title,
                                    'due_at_ms': due, 'dismissed': False})
            reply = 'Aviso guardado. Sonará con esta web abierta y el equipo despierto.'
        elif kind in ('schedule_dismiss', 'schedule_delete'):
            found = next((x for x in state['agenda'] if x['id'] == action.get('id')), None)
            if not found:
                raise HTTPException(404, 'Aviso no encontrado')
            if kind == 'schedule_delete':
                state['agenda'].remove(found)
            else:
                found['dismissed'] = True
            reply = 'Aviso detenido.'
        else:
            raise HTTPException(422, 'Acción web no permitida')
        conn.execute('UPDATE web_data SET value=? WHERE id=1', (json.dumps(state, ensure_ascii=False),))
    return {'state': state, 'reply': reply}


def install_local_browser(app, db, *, push_to_talk=False):
    """Desktop UI routes for create_app's loopback + session protected server.

    This is not installed on the LAN gateway. HTTPS browser pairing there stays
    unchanged; the local desktop already passes main.local_security checks.
    """
    prepare(db)

    @app.get('/api/web/session')
    async def local_session():
        return {'paired': True, 'local': True, 'push_to_talk': push_to_talk}

    @app.get('/api/web/state')
    async def local_state():
        return snapshot(db)

    @app.post('/api/web/action')
    async def local_action(request: Request):
        raw = await bounded_body(request, 24000)
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            raise HTTPException(422, 'Acción inválida') from None
        if not isinstance(data, dict):
            raise HTTPException(422, 'Acción inválida')
        return mutate(db, data)

    @app.post('/api/web/logout')
    async def local_logout():
        # Reopening the local desktop establishes a fresh main API session.
        return {'paired': False}


def install_browser(app, db, dist=None):
    prepare(db)
    failures = []  # Global bounded pairing throttle; cannot bypass by inventing IPs.
    dist = Path(dist or Path(__file__).resolve().parents[1] / 'frontend/dist')

    @app.middleware('http')
    async def web_security(request, call_next):
        path = request.url.path
        if path.startswith('/api/web/'):
            if request.url.scheme != 'https' or not same_origin(request):
                return JSONResponse({'detail': 'https_same_origin_required'}, 403)
            if path != '/api/web/pair' and not browser_authenticated(db, request):
                return JSONResponse({'detail': 'browser_pairing_required'}, 401)
            if request.url.query:
                return JSONResponse({'detail': 'unexpected_query'}, 422)
            content_type = request.headers.get('content-type', '').split(';', 1)[0].strip().lower()
            if request.method != 'GET' and (content_type != 'application/json' or request.headers.get('origin') != str(request.base_url).rstrip('/')):
                return JSONResponse({'detail': 'same_origin_json_required'}, 403)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; frame-src 'self'; frame-ancestors 'self'; object-src 'none'; base-uri 'self'; form-action 'self'"
        if path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.post('/api/web/pair')
    async def pair(request: Request):
        raw = await bounded_body(request, 256)
        now = time.time()
        failures[:] = [x for x in failures if now - x < 60]
        if len(failures) >= 8:
            raise HTTPException(429, 'Espera un minuto antes de probar otro código')
        failures.append(now)
        try:
            code = json.loads(raw).get('code', '')
        except (ValueError, AttributeError):
            raise HTTPException(422, 'Código inválido') from None
        if not isinstance(code, str) or len(code) != 8 or not code.isascii() or not code.isdigit():
            raise HTTPException(401, 'Código inválido o caducado')
        token = secrets.token_urlsafe(48)
        with db.connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            result = conn.execute('DELETE FROM web_pairing WHERE hash=? AND expires>?', (digest(code), now))
            if result.rowcount != 1:
                raise HTTPException(401, 'Código inválido o caducado')
            conn.execute('DELETE FROM web_sessions WHERE expires<?', (now,))
            conn.execute('INSERT INTO web_sessions VALUES(?,?)', (digest(token), now + 30 * 86400))
        response = JSONResponse({'paired': True})
        response.set_cookie(COOKIE, token, max_age=30 * 86400, secure=True, httponly=True, samesite='strict', path='/')
        return response

    @app.get('/api/web/session')
    async def session():
        return {'paired': True}

    @app.post('/api/web/logout')
    async def logout(request: Request):
        with db.connect() as conn:
            conn.execute('DELETE FROM web_sessions WHERE hash=?', (digest(request.cookies.get(COOKIE, '')),))
        response = JSONResponse({'paired': False}); response.delete_cookie(COOKIE, secure=True, httponly=True, samesite='strict')
        return response

    @app.get('/api/web/state')
    async def state():
        return snapshot(db)

    @app.post('/api/web/action')
    async def action(request: Request):
        raw = await bounded_body(request, 24000)
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            raise HTTPException(422, 'Acción inválida') from None
        if not isinstance(data, dict):
            raise HTTPException(422, 'Acción inválida')
        return mutate(db, data)

    # Only published assets. Never serve data/, source files or arbitrary paths.
    @app.get('/')
    @app.get('/app')
    async def index():
        return FileResponse(dist / 'index.html', headers={'Cache-Control': 'no-cache'})

    @app.get('/bobik-original.html')
    async def cat():
        return FileResponse(dist / 'bobik-original.html')

    @app.get('/assets/{name}')
    async def asset(name: str):
        path = dist / 'assets' / name
        if Path(name).name != name or not path.is_file() or path.suffix not in ('.js', '.css', '.svg', '.png', '.jpg', '.woff2'):
            raise HTTPException(404)
        return FileResponse(path)
