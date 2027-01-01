import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
from pathlib import Path
import secrets
import time
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
import httpx
from .audio import Audio
from .assistant_actions import interpret_command
from .calibration import Calibration
from .conversation import Conversations, sse
from .database import Database, now
from .phone_wake import PhoneWakeDetector
from .providers import adapter, ProviderError
from .recipes import interpret_recipe_command
from .schemas import Settings, Provider, VoiceSettings, Chat, Rename, Speech, SpeechPreview, AssistantCommand, AssistantContext, initial_settings
from .security import DPAPIStore
from .shopping_list import interpret_shopping_command
from .web_search import interpret_search_command
from .google_calendar import GoogleCalendar, install_google_calendar
from .runtime import lite_enabled, lite_voice_defaults

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((Path(__file__).parent / 'catalog.json').read_text(encoding='utf-8'))
ORIGINS = {'http://localhost:3000', 'http://127.0.0.1:3000', 'http://127.0.0.1:8000', 'http://localhost:8000'}
logger = logging.getLogger('bobik.configuration')
PROVIDER_MESSAGES = {
    'not_configured': 'El proveedor seleccionado no está habilitado. Revisa Ajustes y guarda la configuración.',
    'api_key_missing': 'No hay una API key guardada para este proveedor. Introdúcela en Ajustes y pulsa Guardar configuración.',
    'model_not_selected': 'Falta seleccionar un modelo en Ajustes.',
    'credential_unavailable': 'Windows no pudo recuperar la credencial. Inicia BOBIK con tu sesión habitual de Windows y vuelve a guardar la clave.',
    'unsupported_reasoning': 'NVIDIA NIM requiere omitir el parámetro de razonamiento en esta versión. Selecciona Omitir parámetro en Ajustes.',
    'unsupported_model': 'Este modelo requiere la API Live, que todavía no está integrada en el chat de BOBIK. Selecciona un modelo de texto en Ajustes.',
}


def create_app(data_dir=None, secret_store=None, transport=None):
    lite = lite_enabled()
    root = Path(data_dir or os.environ.get('BOBIK2_LITE_DATA_DIR' if lite else 'BOBIK2_DATA_DIR', ROOT / ('data-lite' if lite else 'data')))
    models_root = ROOT / ('models-lite' if lite else 'models')
    db = Database(root / 'bobik.db')
    vault = secret_store or DPAPIStore(root / 'secrets')
    statuses = {}
    sessions = {}
    credential_storage = {'kind': 'windows_dpapi' if isinstance(vault, DPAPIStore) else 'custom', 'available': None}
    config_lock = asyncio.Lock()
    google_calendar = GoogleCalendar(db, vault, transport)

    def settings():
        return Settings.model_validate(db.setting('settings', initial_settings())).model_dump(exclude={'providers': {'__all__': {'api_key', 'clear_key'}}})

    def voice_settings():
        return VoiceSettings.model_validate(db.setting('voice', lite_voice_defaults() if lite else {})).model_dump()

    def credential(pid):
        try:
            return vault.get(pid)
        except Exception:
            statuses[pid] = {'state': 'credential_unavailable', 'checked': now()}
            raise ProviderError('credential_unavailable') from None

    def public():
        cfg = settings()
        for p in cfg['providers']:
            try:
                p['has_key'] = bool(credential(p['id']))
            except ProviderError:
                p['has_key'] = False
            p['status'] = statuses.get(p['id'], {'state': 'pending' if p['has_key'] or p['id'] == 'ollama' else 'not_configured', 'checked': None})
        return cfg

    def choose(task):
        cfg = settings()
        pid = cfg['selected_provider']
        # Local is an explicit task selection, never an automatic failure fallback.
        if task == 'local':
            pid = 'ollama'
        p = next((p for p in cfg['providers'] if p['id'] == pid and p['enabled']), None)
        if not p:
            raise ProviderError('not_configured')
        model = cfg['routes'].get(task, p['model']) if cfg['selection'] == 'auto' else p['model']
        if not model:
            raise ProviderError('model_not_selected', 422)
        key = credential(pid)
        if pid != 'ollama' and not key:
            logger.warning('chat_configuration_missing provider=%s reason=api_key_missing', pid)
            raise ProviderError('api_key_missing', 422)
        if pid == 'gemini':
            model = model.removeprefix('models/')
        if any(m['provider'] == pid and m['id'] == model and m.get('bobik_chat_compatible') is False for m in CATALOG['models']):
            raise ProviderError('unsupported_model', 422)
        if pid == 'nvidia' and p['reasoning'] != 'none':
            raise ProviderError('unsupported_reasoning', 422)
        return adapter(p, key, transport), model

    async def probe(p, key=None):
        pid = p['id']
        try:
            key = key or credential(pid)
            if pid != 'ollama' and not key:
                state, models = 'not_configured', []
            else:
                test_config = {**p, 'timeout': min(p['timeout'], 8)}
                models = await adapter(test_config, key, transport).models()
                state = 'valid' if not p['model'] or any(m['id'] == p['model'] for m in models) else 'model_unavailable'
                # NVIDIA's catalogue is public: a successful GET /models does
                # not authenticate the submitted credential or infer quota.
                if pid == 'nvidia' and state == 'valid':
                    state = 'pending'
        except ProviderError as e:
            state, models = e.code, []
        except Exception:
            state, models = 'unavailable', []
        incompatible = {m['id'] for m in CATALOG['models'] if m['provider'] == pid and m.get('bobik_chat_compatible') is False}
        models = [m for m in models if m['id'] not in incompatible]
        known = [dict(m, checked_at=CATALOG['checked_at']) for m in CATALOG['models'] if m['provider'] == pid and m['id'] not in incompatible]
        if models:
            for model in models:
                entry = next((m for m in known if m['id'] == model['id']), None)
                if entry:
                    model.update({k: v for k, v in entry.items() if k not in ('available', 'streaming', 'tools', 'context')})
        else:
            models = known  # Known catalogue is visibly unavailable until discovery succeeds.
        statuses[pid] = {'state': state, 'checked': now()}
        if pid == 'nvidia':
            statuses[pid].update(credential_verified=False,
                catalog_available=state in ('pending', 'model_unavailable'))
        with db.connect() as conn:
            conn.execute('INSERT OR REPLACE INTO providers VALUES(?,?,?)', (pid, state, now()))
        return {**statuses[pid], 'models': models}

    async def refresh():
        await asyncio.gather(*(probe(p) for p in settings()['providers'] if p['enabled']))

    conversations = Conversations(db, choose, runtime_context=google_calendar.status)
    audio = Audio(models_root, voice_settings, lite=lite)
    phone_wake = PhoneWakeDetector(models_root, voice_settings)
    calibration = Calibration(root, models_root / 'wakeword', ROOT / 'scripts' / 'wakeword' / 'train_from_recordings.py')

    async def warm_voice():
        if lite:
            return  # First explicit speech request loads the voice on small PCs.
        try:
            await asyncio.to_thread(audio.warm_tts)
        except Exception:
            logger.warning('voice_warmup_failed')

    @asynccontextmanager
    async def lifespan(app):
        db.recover_interrupted()
        if isinstance(vault, DPAPIStore):
            try:
                sample = b'BOBIK nonsecret startup check'
                credential_storage['available'] = vault._convert(vault._convert(sample, True), False) == sample
            except Exception:
                credential_storage['available'] = False
                logger.warning('credential_storage_unavailable reason=windows_profile')
        settings()  # Validate stored settings and recover credentials at every startup.
        for p in settings()['providers']:
            try:
                credential(p['id'])
            except ProviderError:
                pass
        check = asyncio.create_task(refresh())
        voice_warmup = asyncio.create_task(warm_voice())
        yield
        await google_calendar.close()
        audio.stop_wake()
        await asyncio.to_thread(app.state.phone_wake.close)
        await calibration.shutdown()
        await conversations.shutdown()
        check.cancel()
        voice_warmup.cancel()
        await asyncio.gather(check, voice_warmup, return_exceptions=True)

    app = FastAPI(title='BOBIK Server', version='2.0.0', lifespan=lifespan)
    app.state.db, app.state.vault = db, vault
    app.state.conversations, app.state.audio = conversations, audio
    app.state.phone_wake = phone_wake
    app.state.google_calendar = google_calendar
    install_google_calendar(app, google_calendar)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost', '127.0.0.1', 'testserver'])

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Pydantic's default error input can contain the submitted API key.
        return JSONResponse({'detail': [{'loc': e['loc'], 'type': e['type'], 'msg': 'Valor inválido'} for e in exc.errors()]}, 422)

    @app.exception_handler(ProviderError)
    async def provider_error(request, exc):
        return JSONResponse({'detail': PROVIDER_MESSAGES.get(exc.code, exc.code), 'code': exc.code}, exc.status)

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse({'detail': 'Conversación no encontrada'}, 404)

    @app.middleware('http')
    async def local_security(request, call_next):
        if request.client and request.client.host not in ('127.0.0.1', '::1', 'testclient'):
            return JSONResponse({'detail': 'remote_disabled'}, 403)
        origin = request.headers.get('origin')
        if origin and origin not in ORIGINS:
            return JSONResponse({'detail': 'Origen no autorizado'}, 403)
        if request.headers.get('sec-fetch-site') == 'cross-site':
            return JSONResponse({'detail': 'Solicitud externa bloqueada'}, 403)
        if request.url.path.startswith('/api/') and request.url.path not in ('/api/health', '/api/session'):
            token = request.cookies.get('bobik_session', '')
            if sessions.get(token, 0) < time.monotonic():
                return JSONResponse({'detail': 'session_required'}, 401)
        if request.method in ('POST', 'PUT', 'PATCH'):
            if request.url.path not in ('/api/audio/stt', '/api/voice/wakeword/samples', '/api/voice/wakeword/detect') and 'application/json' not in request.headers.get('content-type', ''):
                return JSONResponse({'detail': 'Se requiere application/json'}, 415)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @app.get('/api/health')
    async def health():
        with db.connect() as conn:
            ok = conn.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
        return {'status': 'ok' if ok else 'error', 'database_ok': ok, 'version': '2.0.0',
                'assistant_guide': {'version': conversations.guide_version, 'loaded': bool(conversations.guide)}}

    @app.get('/api/session')
    async def session(request: Request):
        token = request.cookies.get('bobik_session', '')
        if sessions.get(token, 0) < time.monotonic():
            token = secrets.token_urlsafe(32)
        # Bound local sessions and expire after 12 hours; restart revokes all.
        expired = [t for t, exp in sessions.items() if exp < time.monotonic()]
        for t in expired:
            sessions.pop(t, None)
        if len(sessions) >= 128 and token not in sessions:
            raise HTTPException(429, 'Demasiadas sesiones locales')
        sessions[token] = time.monotonic() + 43200
        response = JSONResponse({'authenticated': True, 'remote_enabled': False})
        response.set_cookie('bobik_session', token, httponly=True, samesite='strict', max_age=43200)
        return response

    @app.get('/api/setup/status')
    async def setup():
        cfg = public()
        selected = next((p for p in cfg['providers'] if p['id'] == cfg['selected_provider']), None)
        return {'selected_provider': cfg['selected_provider'], 'provider': selected, 'remote_enabled': False, 'voice': audio.status(), 'credential_storage': credential_storage}

    @app.delete('/api/session')
    async def revoke_session(request: Request):
        sessions.pop(request.cookies.get('bobik_session', ''), None)
        response = JSONResponse({'revoked': True})
        response.delete_cookie('bobik_session')
        return response

    @app.get('/api/settings')
    async def get_settings():
        return public()

    @app.put('/api/settings')
    async def save_settings(payload: Settings):
        if len({p.id for p in payload.providers}) != len(payload.providers):
            raise HTTPException(422, 'Proveedores duplicados')
        if payload.selected_provider not in {p.id for p in payload.providers if p.enabled}:
            raise HTTPException(422, 'El proveedor seleccionado debe estar habilitado')
        async with config_lock:
            # Validate the entire request before changing any stored credential.
            for p in payload.providers:
                new_key = p.api_key.get_secret_value().strip() if p.api_key else ''
                if p.clear_key and new_key:
                    raise HTTPException(422, 'No puedes introducir una clave nueva y marcar Eliminar credencial al mismo tiempo.')
                if (p.id == payload.selected_provider and p.id != 'ollama'
                        and not p.clear_key and not new_key and not credential(p.id)):
                    raise HTTPException(422, PROVIDER_MESSAGES['api_key_missing'])
            for p in payload.providers:
                if p.clear_key:
                    vault.delete(p.id)
                elif p.api_key and p.api_key.get_secret_value().strip():
                    try:
                        vault.put(p.id, p.api_key.get_secret_value().strip())
                    except Exception:
                        logger.warning('credential_save_failed provider=%s reason=dpapi_unavailable', p.id)
                        raise HTTPException(503, 'Windows no pudo guardar la clave con DPAPI. Inicia BOBIK desde tu sesión habitual de Windows; la configuración no se ha confirmado.') from None
                statuses.pop(p.id, None)
            safe = payload.model_dump(exclude={'providers': {'__all__': {'api_key', 'clear_key'}}})
            db.save_setting('settings', safe)
            db.audit('settings.saved', {'provider': payload.selected_provider}, 'complete')
            await asyncio.gather(*(probe(p) for p in safe['providers'] if p['enabled']))
        return public()

    @app.post('/api/settings/provider/test')
    @app.post('/api/settings/provider/models')
    async def test_provider(payload: Provider):
        return await probe(payload.model_dump(exclude={'api_key', 'clear_key'}), payload.api_key.get_secret_value() if payload.api_key else None)

    @app.get('/api/chat/history')
    async def history(conversation_id: str | None = None):
        return db.history(conversation_id) if conversation_id else db.conversations()

    @app.patch('/api/chat/{cid}')
    async def rename(cid: str, payload: Rename):
        db.history(cid)
        with db.connect() as conn:
            conn.execute('UPDATE conversations SET title=?, updated=? WHERE id=?', (payload.title, now(), cid))
        return {'saved': True}

    @app.delete('/api/chat/{cid}')
    async def delete(cid: str):
        if cid in conversations.by_conversation:
            raise HTTPException(409, 'Detén la generación antes de eliminar')
        db.history(cid)
        with db.connect() as conn:
            conn.execute('DELETE FROM conversations WHERE id=?', (cid,))
        return {'deleted': True}

    @app.post('/api/assistant/command')
    async def assistant_command(payload: AssistantCommand, request: Request):
        if request.url.query:
            raise HTTPException(422, 'No se admiten parámetros de consulta')
        history = db.history(payload.conversation_id) if payload.conversation_id else []
        if payload.conversation_id in conversations.by_conversation:
            raise HTTPException(409, 'Esta conversación ya está generando una respuesta')
        # Read-only interpretation. Commands are committed to context only
        # after Android reports the actual local result through /context.
        result = await interpret_command(payload.text, timezone='Europe/Madrid', transport=transport)
        if result['handled']:
            return result
        result = interpret_shopping_command(payload.text)
        if result is not None:
            return result
        result = await interpret_recipe_command(payload.text, choose=choose, history=history,
                                               language=voice_settings()['language'])
        if result is not None:
            return result
        result = await interpret_search_command(payload.text, transport=transport)
        return result if result is not None else {'handled': False, 'reply': ''}

    @app.post('/api/web/pairing')
    async def web_pairing():
        from .browser import pairing_code
        return pairing_code(db)

    @app.post('/api/assistant/context')
    async def assistant_context(payload: AssistantContext, request: Request):
        if request.url.query:
            raise HTTPException(422, 'No se admiten parámetros de consulta')
        cid = payload.conversation_id or str(uuid4())
        if cid in conversations.by_conversation:
            raise HTTPException(409, 'Esta conversación ya está generando una respuesta')
        stamp = now()
        # One transaction: a device action can never leave a lone user message
        # or a premature success claim in the next conversational context.
        with db.connect() as conn:
            if payload.conversation_id:
                if not conn.execute('SELECT 1 FROM conversations WHERE id=?', (cid,)).fetchone():
                    raise KeyError(cid)
            else:
                conn.execute('INSERT INTO conversations VALUES(?,?,?,?)', (cid, payload.text[:70], stamp, stamp))
            conn.executemany('INSERT INTO messages VALUES(?,?,?,?,?,?,?)', [
                (str(uuid4()), cid, 'user', payload.text, stamp, 'complete', None),
                (str(uuid4()), cid, 'assistant', payload.reply, stamp, 'complete', None),
            ])
            conn.execute('UPDATE conversations SET updated=? WHERE id=?', (stamp, cid))
        return {'conversation_id': cid, 'saved': True}

    @app.post('/api/chat')
    async def chat(payload: Chat):
        if len(conversations.active) >= 4:
            raise HTTPException(429, 'Demasiadas generaciones activas')
        try:
            prepared = conversations.prepare(payload)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        async def stream():
            async for event in conversations.events(prepared):
                if event['type'] == 'done':
                    pid = prepared[3].config['id']
                    statuses[pid] = {'state': 'valid', 'checked': now(), 'credential_verified': pid != 'ollama'}
                yield sse(event)
        return StreamingResponse(stream(), media_type='text/event-stream', headers={'X-Accel-Buffering': 'no'})

    @app.post('/api/chat/requests/{rid}/cancel')
    async def cancel(rid: str):
        return {'cancelled': conversations.cancel(rid)}

    @app.get('/api/voice/status')
    async def voice_status():
        return audio.status()

    @app.get('/api/voice/wakeword/phone')
    async def phone_wake_status():
        return app.state.phone_wake.status()

    @app.post('/api/voice/wakeword/detect')
    async def phone_wake_detect(request: Request):
        if request.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'audio/wav':
            raise HTTPException(415, 'Se requiere audio/wav')
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > PhoneWakeDetector.maximum_bytes:
                raise HTTPException(413, 'La ventana de activación supera 4 segundos')
            raw.extend(chunk)
        try:
            return await asyncio.to_thread(app.state.phone_wake.detect, bytes(raw))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from None

    @app.put('/api/voice/settings')
    async def save_voice(payload: VoiceSettings):
        if audio.status()['wakeword']['running']:
            raise HTTPException(409, 'Detén la activación PC antes de cambiar ajustes')
        if payload.speaker_id is not None and payload.speaker_id not in {s['id'] for s in audio.speakers(payload.voice)}:
            raise HTTPException(422, 'El hablante no pertenece a la voz instalada seleccionada')
        if payload.ukrainian_voice:
            model = audio.root / 'piper' / (payload.ukrainian_voice + '.onnx')
            if not model.is_file() or not Path(str(model) + '.json').is_file():
                raise HTTPException(422, 'La voz ucraniana seleccionada no está instalada con su archivo JSON')
        ukrainian_voice = payload.ukrainian_voice or (payload.voice if payload.voice.startswith('uk_UA-') else 'uk_UA-ukrainian_tts-medium')
        if payload.ukrainian_speaker_id is not None and payload.ukrainian_speaker_id not in {s['id'] for s in audio.speakers(ukrainian_voice)}:
            raise HTTPException(422, 'El hablante ucraniano no pertenece a la voz ucraniana instalada seleccionada')
        db.save_setting('voice', payload.model_dump())
        return audio.status()

    @app.get('/api/audio/devices')
    async def devices():
        return await asyncio.to_thread(audio.devices)

    @app.post('/api/audio/stt')
    async def stt(request: Request):
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 8_000_000:
                raise HTTPException(413, 'Audio supera 8 MB; envía fragmentos de hasta 30 segundos')
        if not raw:
            raise HTTPException(422, 'Audio vacío')
        try:
            result = await asyncio.to_thread(audio.transcribe, bytes(raw))
            db.audit('audio.stt', {'bytes': len(raw)}, 'complete')
            return result
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from None
        except Exception:
            raise HTTPException(422, 'Audio no válido o imposible de decodificar') from None

    @app.post('/api/audio/tts')
    async def tts(payload: Speech):
        try:
            raw = await asyncio.to_thread(audio.synthesize, payload.text)
            return Response(raw, media_type='audio/wav')
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from None
        except Exception:
            raise HTTPException(503, 'Piper no pudo sintetizar con esta voz local') from None

    @app.post('/api/audio/tts/preview')
    async def preview_tts(payload: SpeechPreview):
        # Local administration only; the LAN gateway does not expose this route.
        # Override the language for this sample, never the persisted settings.
        try:
            raw = await asyncio.to_thread(audio.synthesize, payload.text, language=payload.language)
            return Response(raw, media_type='audio/wav')
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from None
        except Exception:
            raise HTTPException(503, 'Piper no pudo sintetizar con esta voz local') from None

    @app.post('/api/voice/wakeword/start')
    async def wake_start():
        loop = asyncio.get_running_loop()
        async def voice_answer(text):
            prepared = conversations.prepare(Chat(message=text, conversation_id=audio.conversation_id))
            answer = ''
            async for event in conversations.events(prepared):
                if event['type'] == 'delta':
                    answer += event['text']
                if event['type'] == 'error':
                    raise RuntimeError('Fallo del proveedor')
            return answer, prepared[1]
        def answer(text):
            future = asyncio.run_coroutine_threadsafe(voice_answer(text), loop)
            try:
                return future.result(timeout=310)
            except Exception:
                future.cancel()
                raise
        try:
            audio.start_wake(answer)
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from None
        return audio.status()

    @app.get('/api/voice/wakeword/calibration')
    async def calibration_status():
        return calibration.status()

    @app.post('/api/voice/wakeword/samples')
    async def calibration_sample(request: Request, kind: str):
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 160_100:
                raise HTTPException(413, 'La muestra supera 5 segundos')
        try:
            result = calibration.save(kind, bytes(raw))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        db.audit('wakeword.sample', {'kind': kind, 'bytes': len(raw)}, 'complete')
        return result

    @app.post('/api/voice/wakeword/train')
    async def calibration_train():
        if audio.status()['wakeword']['running']:
            raise HTTPException(409, 'Detén la activación antes de entrenar')
        try:
            return calibration.start()
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post('/api/voice/wakeword/stop')
    async def wake_stop():
        audio.stop_wake()
        return audio.status()

    @app.get('/api/system/status')
    async def system():
        return {'version': '2.0.0', 'profile': 'lite' if lite else 'standard', 'remote_enabled': False, 'protocol': 'SSE',
                'credential_storage': credential_storage,
                'active_requests': len(conversations.active), 'voice': audio.status(),
                'home_assistant': 'disabled; adapter available, no execution endpoint'}

    if lite or os.environ.get('BOBIK2_LOCAL_WEB') == '1':
        from .browser import install_local_browser
        install_local_browser(app, db, push_to_talk=lite)
    if lite:
        # One process serves the production build and API; no Node/Vite runtime.
        # Keep the same local-only security middleware and session checks.
        from fastapi.responses import FileResponse
        from fastapi.staticfiles import StaticFiles
        frontend = ROOT / 'frontend' / 'dist'
        if (frontend / 'index.html').is_file():
            @app.get('/app', include_in_schema=False)
            async def lite_web():
                return FileResponse(frontend / 'index.html')
            app.mount('/', StaticFiles(directory=frontend, html=True), name='lite_frontend')
    return app


app = create_app()
