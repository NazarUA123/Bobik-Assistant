"""NIM wire contract with isolated HTTP transport; no external inference."""
import asyncio
import json
from pathlib import Path
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create_app
from backend.providers import adapter, NvidiaNIM, ProviderError
from backend.schemas import initial_settings


def config():
    return {**initial_settings()['providers'][4], 'enabled': True,
            'model': 'google/gemma-3-4b-it'}


def test_nim_stream_contract():
    def handle(request):
        assert str(request.url) == 'https://integrate.api.nvidia.com/v1/chat/completions'
        assert request.headers['authorization'] == 'Bearer isolated-test-key'
        body = json.loads(request.content)
        assert body['model'] == config()['model']
        assert body['stream'] is True
        assert 'reasoning_effort' not in body
        return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"Hola"}}]}\n\ndata: [DONE]\n\n')

    async def run():
        service = adapter(config(), 'isolated-test-key', httpx.MockTransport(handle))
        assert isinstance(service, NvidiaNIM)
        assert await service.generate([{'role': 'user', 'content': 'Hola'}], config()['model']) == 'Hola'
    asyncio.run(run())


@pytest.mark.parametrize('status,code', [(401, 'rejected'), (403, 'rejected'),
                                       (404, 'model_unavailable'), (429, 'quota'), (500, 'provider_error')])
def test_nim_errors_do_not_fallback(status, code):
    calls = []
    def handle(request):
        calls.append(str(request.url))
        return httpx.Response(status, json={'error': 'upstream-secret-must-not-escape'})
    async def run():
        with pytest.raises(ProviderError) as exc:
            await adapter(config(), 'test-key', httpx.MockTransport(handle)).generate([], config()['model'])
        assert exc.value.code == code
        assert 'secret' not in str(exc.value)
    asyncio.run(run())
    assert len(calls) == 1


def test_nim_catalog_is_not_authentication_and_survives_restart(tmp_path):
    class Vault:
        items = {}
        def get(self, name): return self.items.get(name)
        def put(self, name, value): self.items[name] = value
        def delete(self, name): self.items.pop(name, None)
    vault = Vault()
    def handle(request):
        if request.method == 'GET':
            return httpx.Response(200, json={'data': [{'id': config()['model']}, {'id': 'nvidia/nv-embedqa'}, {'id': 'nvidia/nvclip'}]})
        return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"Hola"}}]}\n\ndata: [DONE]\n\n')
    def app(): return create_app(tmp_path, secret_store=vault, transport=httpx.MockTransport(handle))
    with TestClient(app()) as client:
        client.get('/api/session')
        settings = initial_settings()
        settings['selected_provider'] = 'nvidia'
        settings['providers'][4] = {**config(), 'api_key': 'isolated-nim-secret'}
        response = client.put('/api/settings', json=settings)
        assert response.status_code == 200, response.text
        assert 'isolated-nim-secret' not in response.text
        result = client.post('/api/settings/provider/models', json=config()).json()
        assert result['state'] == 'pending'
        assert not result['credential_verified']
        assert result['catalog_available']
        assert [m['id'] for m in result['models']] == [config()['model']]
        assert not result['models'][0]['available']
        response = client.post('/api/chat', json={'message': 'Hola'})
        assert 'event: done' in response.text
        status = client.get('/api/setup/status').json()['provider']
        assert status['status']['state'] == 'valid'
    with TestClient(app()) as client:
        client.get('/api/session')
        status = client.get('/api/setup/status').json()['provider']
        assert status['id'] == 'nvidia'
        assert status['has_key']
        assert status['model'] == config()['model']
        assert 'isolated-nim-secret' not in client.get('/api/settings').text
        assert b'isolated-nim-secret' not in (tmp_path / 'bobik.db').read_bytes()


def test_nim_rejects_unsupported_reasoning():
    async def run():
        with pytest.raises(ProviderError, match='unsupported_reasoning'):
            await adapter({**config(), 'reasoning': 'high'}, 'test-key').generate([], config()['model'])
    asyncio.run(run())


@pytest.mark.parametrize('model', ['nvidia/nemotron-3.5-lightning-30b-a3b', 'nvidia/nemotron-3.5-bolt-e4b'])
def test_documented_nim_direct_answer_switch(model):
    body = adapter(config(), 'test-key').completion_body([], model)
    assert body['chat_template_kwargs'] == {'enable_thinking': False}
    assert 'reasoning_effort' not in body


def test_other_nim_models_keep_their_wire_format():
    body = adapter(config(), 'test-key').completion_body([], config()['model'])
    assert 'chat_template_kwargs' not in body
