import asyncio
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create_app
from backend.schemas import initial_settings, Chat
from backend.security import DPAPIStore
from backend.providers import Ollama, OpenAICompatible, Gemini, ProviderError
from backend.conversation import Conversations
from backend.database import Database
from backend.audio import Audio
from backend.home_assistant import HomeAssistant


def respond(request):
    if request.url.path.endswith('tags'):
        return httpx.Response(200, json={'models': [{'name': 'test-local:1'}]})
    if request.url.path.endswith('models'):
        return httpx.Response(200, json={'data': [{'id': 'test-model'}]})
    if request.url.path.endswith('api/chat'):
        return httpx.Response(200, text='{"message":{"content":"¡Hola "}}\n{"message":{"content":"BOBIK!"},"done":true}\n')
    return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"Hola"},"finish_reason":null}]}\n\ndata: [DONE]\n\n')


@pytest.fixture
def runtime(tmp_path):
    app = create_app(tmp_path, transport=httpx.MockTransport(respond))
    with TestClient(app) as client:
        assert client.get('/api/session').status_code == 200
        yield client, app, tmp_path


def configured(client, provider='ollama'):
    cfg = initial_settings()
    cfg['selected_provider'] = provider
    for p in cfg['providers']:
        if p['id'] == provider:
            p['enabled'] = True
            p['model'] = 'test-local:1' if provider == 'ollama' else 'test-model'
            if provider != 'ollama':
                p['api_key'] = 'test-secret-for-dpapi-only'
    result = client.put('/api/settings', json=cfg)
    assert result.status_code == 200, result.text
    return cfg


def test_health_without_external_api(runtime):
    c, app, root = runtime
    assert c.get('/api/health').json()['database_ok']
    status = c.get('/api/setup/status').json()
    assert status['provider']['id'] == 'ollama'
    assert not status['provider']['has_key']
    assert not status['remote_enabled']
    assert c.post('/api/chat', json={'message':'Hola'}).status_code == 422


def test_missing_external_key_is_not_reported_as_saved(runtime):
    c, app, root = runtime
    cfg = initial_settings()
    cfg['selected_provider'] = 'gemini'
    cfg['providers'][1].update(enabled=True, model='gemini-test')
    result = c.put('/api/settings',json=cfg)
    assert result.status_code == 422
    assert 'API key' in result.json()['detail']
    assert c.get('/api/settings').json()['selected_provider'] == 'ollama'
    # Protect users whose incomplete configuration was saved by older versions.
    app.state.db.save_setting('settings',cfg)
    result = c.post('/api/chat',json={'message':'Hola'})
    assert result.status_code == 422
    assert result.json()['code'] == 'api_key_missing'
    assert 'Guardar configuración' in result.json()['detail']


def test_new_key_cannot_be_silently_deleted(runtime):
    c, app, root = runtime
    cfg = initial_settings()
    cfg['selected_provider'] = 'gemini'
    cfg['providers'][1].update(enabled=True, model='gemini-test', api_key='dummy-new-key', clear_key=True)
    result = c.put('/api/settings',json=cfg)
    assert result.status_code == 422
    assert 'mismo tiempo' in result.json()['detail']
    assert 'dummy-new-key' not in result.text


def test_gemini_accepts_native_model_prefix():
    calls = []
    def handle(request):
        if request.method == 'GET':
            return httpx.Response(200,json={'data':[{'id':'models/gemini-test'}]})
        calls.append(json.loads(request.content))
        return respond(request)
    cfg = initial_settings()['providers'][1]
    async def run():
        provider = Gemini(cfg,'dummy',httpx.MockTransport(handle))
        assert (await provider.models())[0]['id'] == 'gemini-test'
        assert await provider.generate([{'role':'user','content':'Hola'}],'models/gemini-test') == 'Hola'
    asyncio.run(run())
    assert calls[0]['model'] == 'gemini-test'


def test_session_origin_host_and_validation(runtime):
    c, app, root = runtime
    with TestClient(app) as other:
        assert other.get('/api/settings').status_code == 401
        assert other.get('/api/session', headers={'Origin':'https://evil.invalid'}).status_code == 403
        assert other.get('/api/health', headers={'Host':'evil.invalid'}).status_code == 400
    r = c.post('/api/settings/provider/test', json={'id':'bad','api_key':'DO-NOT-ECHO'})
    assert r.status_code == 422
    assert 'DO-NOT-ECHO' not in r.text
    assert c.post('/api/chat', content='{}', headers={'Content-Type':'text/plain'}).status_code == 415


@pytest.mark.skipif(os.name != 'nt', reason='DPAPI Windows only')
def test_dpapi_real_roundtrip_and_ciphertext(tmp_path):
    store = DPAPIStore(tmp_path)
    secret = 'prueba-sensible-ñ-123'
    try:
        store.put('openai', secret)
    except RuntimeError as exc:
        pytest.skip('DPAPI real no accesible en este contexto: '+str(exc))
    assert secret.encode() not in (tmp_path/'openai.dpapi').read_bytes()
    assert DPAPIStore(tmp_path).get('openai') == secret
    (tmp_path/'openai.dpapi').write_bytes(b'invalid encrypted blob')
    with pytest.raises(RuntimeError):
        store.get('openai')
    with pytest.raises(ValueError):
        store.get('../escape')


@pytest.mark.skipif(os.name != 'nt', reason='DPAPI Windows only')
def test_key_persistence_restart_and_no_exposure(runtime):
    c, app, root = runtime
    try:
        app.state.vault.put('probe','test')
        app.state.vault.delete('probe')
    except RuntimeError as exc:
        pytest.skip('Persistencia con DPAPI requiere el usuario Windows normal: '+str(exc))
    configured(c, 'openai')
    for path in ['/api/settings','/api/setup/status','/api/chat/history','/api/system/status']:
        assert 'test-secret' not in c.get(path).text
    assert app.state.vault.get('openai') == 'test-secret-for-dpapi-only'
    assert b'test-secret' not in (root/'bobik.db').read_bytes()
    app2 = create_app(root, transport=httpx.MockTransport(respond))
    with TestClient(app2) as restarted:
        restarted.get('/api/session')
        assert restarted.get('/api/setup/status').json()['provider']['has_key']
        safe = restarted.get('/api/settings').json()
        for p in safe['providers']:
            p.pop('has_key', None); p.pop('status', None)
        restarted.put('/api/settings', json=safe)
        assert app2.state.vault.get('openai') == 'test-secret-for-dpapi-only'


def test_model_discovery_and_stream_persistence(runtime):
    c, app, root = runtime
    cfg = configured(c)
    result = c.post('/api/settings/provider/models', json=cfg['providers'][0])
    assert result.json()['models'][0]['id'] == 'test-local:1'
    response = c.post('/api/chat', json={'message':'Hola Bobik'})
    assert response.status_code == 200
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ')]
    assert ''.join(e['text'] for e in events if e['type'] == 'delta') == '¡Hola BOBIK!'
    assert events[-1]['type'] == 'done'
    cid = events[0]['conversation_id']
    assert events[0]['model'] == 'test-local:1'
    history = c.get('/api/chat/history?conversation_id='+cid).json()
    assert [m['role'] for m in history] == ['user','assistant']
    assert history[-1]['status'] == 'complete'
    assert c.patch('/api/chat/'+cid, json={'title':'Mi conversación'}).status_code == 200
    assert c.get('/api/chat/history').json()[0]['title'] == 'Mi conversación'
    assert c.post('/api/chat',json={'message':'retry','conversation_id':cid,'retry':True}).status_code == 200
    assert len(c.get('/api/chat/history?conversation_id='+cid).json()) == 3
    assert c.delete('/api/chat/'+cid).status_code == 200
    assert c.get('/api/chat/history?conversation_id='+cid).status_code == 404


def test_auto_routes_explicit_no_fallback(runtime):
    c, app, root = runtime
    cfg = configured(c)
    cfg.update(selection='auto', routes={'coding':'code-model'})
    c.put('/api/settings',json=cfg)
    response = c.post('/api/chat',json={'message':'programa','task':'coding'})
    first = next(json.loads(l[6:]) for l in response.text.splitlines() if l.startswith('data: '))
    assert first['model'] == 'code-model' and first['provider'] == 'ollama'
    response = c.post('/api/chat',json={'message':'Escribe código Python'})
    first = next(json.loads(l[6:]) for l in response.text.splitlines() if l.startswith('data: '))
    assert first['model'] == 'code-model' and first['task'] == 'coding'
    response = c.post('/api/chat',json={'message':'retry','conversation_id':first['conversation_id'],'retry':True})
    retried = next(json.loads(l[6:]) for l in response.text.splitlines() if l.startswith('data: '))
    assert retried['model'] == 'code-model' and retried['task'] == 'coding'


@pytest.mark.parametrize('status,code',[(401,'rejected'),(429,'quota'),(500,'provider_error')])
def test_provider_errors_redacted(tmp_path, status, code):
    def reject(request):
        return httpx.Response(status, text='Do not expose Authorization: Bearer secret')
    app = create_app(tmp_path, transport=httpx.MockTransport(reject))
    with TestClient(app) as c:
        c.get('/api/session'); configured(c)
        response = c.post('/api/chat', json={'message':'hola'})
        assert code in response.text
        assert 'Bearer' not in response.text
        row = c.get('/api/chat/history').json()[0]
        assert c.get('/api/chat/history?conversation_id='+row['id']).json()[-1]['status'] == 'error'


def test_audio_missing_models_honest(runtime):
    c, app, root = runtime
    # Point at an empty directory regardless of a developer's installed models.
    app.state.audio.root = root/'empty-models'
    assert not c.get('/api/voice/status').json()['stt']['available']
    assert c.post('/api/audio/stt', content=b'not audio', headers={'Content-Type':'audio/wav'}).status_code == 503
    assert c.post('/api/audio/tts', json={'text':'hola'}).status_code == 503
    assert c.post('/api/voice/wakeword/start', json={}).status_code == 503
    assert not c.post('/api/voice/wakeword/stop', json={}).json()['wakeword']['running']


def test_cancel_closes_upstream_and_reconnect_history(tmp_path):
    closed = []
    draft_received = asyncio.Event()
    class Slow:
        config = {'id':'ollama'}
        async def stream(self, messages, model):
            try:
                yield 'parcial'
                draft_received.set()
                await asyncio.sleep(30)
                yield 'never'
            finally:
                closed.append(True)
    async def run():
        db = Database(tmp_path/'test.db')
        service = Conversations(db,lambda task:(Slow(),'model'))
        prepared = service.prepare(Chat(message='hola'))
        source = service.events(prepared)
        assert (await anext(source))['type'] == 'start'
        waiter = asyncio.create_task(anext(source))
        await asyncio.wait_for(draft_received.wait(), 1)
        # The unverified draft must not reach SSE or history before language
        # validation, but cancelling must still close the pending upstream.
        assert db.history(prepared[1])[-1]['content'] == ''
        assert service.cancel(prepared[0])
        assert (await asyncio.wait_for(waiter,1))['type'] == 'cancelled'
        await source.aclose()
        assert closed
        assert db.history(prepared[1])[-1]['status'] == 'cancelled'
        assert Database(tmp_path/'test.db').history(prepared[1])[-1]['content'] == ''
    asyncio.run(run())


def test_sqlite_foreign_keys_and_interrupted_recovery(tmp_path):
    db = Database(tmp_path/'test.db')
    cid = db.new('original')
    db.message(cid,'assistant','partial','generating')
    restarted = Database(tmp_path/'test.db')
    restarted.recover_interrupted()
    assert restarted.history(cid)[0]['status'] == 'interrupted'
    with db.connect() as connection:
        assert connection.execute('PRAGMA quick_check').fetchone()[0] == 'ok'


def test_ha_authorization_and_no_public_tools(runtime):
    c, app, root = runtime
    ha = HomeAssistant('https://ha.invalid', app.state.vault, app.state.db)
    with pytest.raises(PermissionError):
        ha.prepare('lock','unlock','lock.front_door')
    with pytest.raises(PermissionError):
        asyncio.run(ha.confirm('unknown'))
    assert c.post('/api/tools/execute',json={}).status_code == 404


def test_voice_settings_persist(runtime):
    c, app, root = runtime
    cfg = c.get('/api/voice/status').json()['settings']
    cfg.update(speed=1.25, volume=0.4, language='es')
    assert c.put('/api/voice/settings', json=cfg).status_code == 200
    assert app.state.db.setting('voice',{})['speed'] == 1.25


def test_session_revocation(runtime):
    c, app, root = runtime
    assert c.delete('/api/session').json()['revoked']
    assert c.get('/api/settings').status_code == 401
    assert c.get('/api/session').status_code == 200
    assert c.get('/api/settings').status_code == 200


def test_settings_secret_contract_with_explicit_test_double(tmp_path):
    # This tests the HTTP/persistence contract, not OS encryption. Production
    # never instantiates this in-memory test double or falls back to it.
    class TestVault:
        def __init__(self): self.items = {}
        def get(self, name): return self.items.get(name)
        def put(self, name, value): self.items[name] = value
        def delete(self, name): self.items.pop(name,None)
    vault = TestVault()
    app = create_app(tmp_path, secret_store=vault, transport=httpx.MockTransport(respond))
    with TestClient(app) as c:
        c.get('/api/session')
        cfg = configured(c,'openai')
        assert c.get('/api/setup/status').json()['provider']['has_key']
        assert 'test-secret' not in c.get('/api/settings').text
        cfg['providers'][2].pop('api_key')
        assert c.put('/api/settings',json=cfg).status_code == 200
        assert vault.get('openai') == 'test-secret-for-dpapi-only'
    with TestClient(create_app(tmp_path, secret_store=vault, transport=httpx.MockTransport(respond))) as c:
        c.get('/api/session')
        assert c.get('/api/setup/status').json()['provider']['has_key']
        cfg['providers'][2]['clear_key'] = True
        c.put('/api/settings',json=cfg)
        assert vault.get('openai') is None
        assert 'test-secret' not in (tmp_path/'bobik.db').read_bytes().decode(errors='ignore')


def test_wake_keyword_boundaries():
    assert Audio.wake_command('Hola BOBIK, enciende la luz') == (True,'enciende la luz')
    assert Audio.wake_command('Bóbik. Hola') == (True,'Hola')
    assert Audio.wake_command('Bobikazo')[0] is False
    assert Audio.wake_command('Hola, hace sol')[0] is False


def test_real_local_audio_endpoints(runtime):
    c, app, root = runtime
    status = app.state.audio.status()
    if not status['stt']['available'] or not status['tts']['available']:
        pytest.skip('Prueba de inferencia real requiere dependencias y modelos descargados explícitamente')
    cfg = status['settings']
    cfg['tts_enabled'] = True
    c.put('/api/voice/settings', json=cfg).raise_for_status()
    with patch('socket.socket.connect', side_effect=RuntimeError('Red bloqueada en inferencia')):
        tts = c.post('/api/audio/tts',json={'text':'Hola BOBIK. Esta es una prueba de voz en español.'})
        assert tts.status_code == 200,tts.text
        assert tts.content[:4] == b'RIFF'
        stt = c.post('/api/audio/stt',content=tts.content,headers={'Content-Type':'audio/wav'})
        assert stt.status_code == 200,stt.text
        assert stt.json()['language'] == 'es'
        assert 'español' in stt.json()['text'].lower()
        assert app.state.audio.wake_command(stt.json()['text'])[0]


@pytest.mark.parametrize('pid',['gemini','openai','groq','nvidia'])
def test_compatible_adapter_protocol(pid):
    cfg = next(p for p in initial_settings()['providers'] if p['id'] == pid)
    cfg['model'] = 'test-model'
    async def run():
        provider = OpenAICompatible(cfg,'key',httpx.MockTransport(respond))
        assert (await provider.models())[0]['id'] == 'test-model'
        assert await provider.generate([{'role':'user','content':'Hola'}],'test-model') == 'Hola'
    asyncio.run(run())


def test_voice_speaker_validation_preserves_saved_selection(runtime):
    client, app, root = runtime
    with patch.object(app.state.audio, 'speakers', return_value=[{'id': 0, 'name': 'M'}, {'id': 1, 'name': 'F'}]):
        settings = client.get('/api/voice/status').json()['settings']
        settings.update(voice='es_ES-sharvard-medium', speaker_id=1)
        assert client.put('/api/voice/settings', json=settings).status_code == 200
        settings['speaker_id'] = 9
        assert client.put('/api/voice/settings', json=settings).status_code == 422
        assert client.get('/api/voice/status').json()['settings']['speaker_id'] == 1
