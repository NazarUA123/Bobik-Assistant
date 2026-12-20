# src/backend/tests/test_provider.py
import pytest
from src.backend.providers import OllamaProvider

@pytest.fixture
def ollama():
    return OllamaProvider(url="http://localhost:11434", model="gpt-oss-20b")

def test_ollama_chat_stream(ollama):
    messages = [{"role": "user", "content": "Hola"}]
    stream = ollama.chat(messages, temperature=0.7)
    chunk = next(stream, None)
    assert chunk is not None
    assert isinstance(chunk, str)
    assert len(chunk) > 0
