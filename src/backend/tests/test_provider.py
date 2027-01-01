# src/backend/tests/test_provider.py
import httpx
import pytest
from src.backend.providers import OllamaProvider

@pytest.fixture
def ollama():
    provider = OllamaProvider(url="http://ollama.invalid", model="gpt-oss:20b")
    yield provider
    provider.close()

def test_ollama_chat_stream(ollama):
    def respond(request):
        assert request.url.path == '/api/chat'
        return httpx.Response(200, json={'message': {'content': 'Hola'}, 'done': True})

    ollama._client = httpx.Client(base_url=ollama.endpoint, transport=httpx.MockTransport(respond))
    messages = [{"role": "user", "content": "Hola"}]
    assert list(ollama.chat(messages, temperature=0.7)) == ['Hola']


def test_ollama_stream_server_error(ollama):
    def respond(request):
        return httpx.Response(503, stream=httpx.ByteStream(b'busy'))

    ollama._client = httpx.Client(base_url=ollama.endpoint, transport=httpx.MockTransport(respond))
    error, = ollama.chat([{'role': 'user', 'content': 'Hola'}])
    assert error.startswith('Error:') and '503' in error
