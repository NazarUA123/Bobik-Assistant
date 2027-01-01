from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
import pytest
from src.backend import voice_server as server
from src.backend.providers import create_provider_from_config


def test_voice(monkeypatch):
    monkeypatch.setattr(server, 'transcribe_pcm', lambda audio: 'Hola' if audio == b'\0\0' else '')
    monkeypatch.setattr(server, 'answer', lambda messages: messages[-1]['content'] + '!')
    with TestClient(server.app).websocket_connect('/ws/voice') as ws:
        ws.send_text(server.pair_code)
        assert ws.receive_json()['type'] == 'connected'
        ws.send_bytes(b'')
        assert ws.receive_json()['type'] == 'error'
        ws.send_bytes(b'\0\0')
        assert ws.receive_json()['type'] == 'transcription'
        assert ws.receive_json() == {'type': 'ai_response', 'text': 'Hola!'}


def test_pairing():
    with TestClient(server.app).websocket_connect('/ws/voice') as ws:
        ws.send_text('invalid')
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 1008


def test_partial_answer_is_not_a_success(monkeypatch):
    class Provider:
        def chat(self, messages, **kwargs):
            yield 'Parcial'
            yield 'Error: 404'

    monkeypatch.setattr(server, 'get_active_provider', Provider)
    with pytest.raises(ValueError, match='404'):
        server.answer([{'role': 'user', 'content': 'Hola'}])


@pytest.mark.parametrize('suffix', ['', '/v1', '/v1/'])
def test_nim_url(suffix):
    provider = create_provider_from_config({'provider_type': 'nvidia_nim', 'endpoint': 'https://example.org' + suffix})
    try:
        assert str(provider.client.build_request('POST', 'chat/completions').url) == 'https://example.org/v1/chat/completions'
    finally:
        provider.close()
