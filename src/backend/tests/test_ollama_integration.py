# src/backend/tests/test_ollama_integration.py
"""Pruebas de integración con Ollama usando mocks.

Verifica:
1. Construcción correcta de la URL (http://127.0.0.1:11434)
2. Envío correcto del modelo y mensajes
3. Respuesta válida del proveedor
4. Tratamiento de respuestas 404 (modelo no encontrado)
5. Tratamiento de Ollama desconectado
6. Compatibilidad con el formato de respuesta de Ollama
"""

import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from src.backend.providers import OllamaProvider


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def ollama_default():
    """Proveedor Ollama con valores por defecto corregidos."""
    return OllamaProvider(url="http://127.0.0.1:11434", model="gpt-oss:20b")


@pytest.fixture
def ollama_custom():
    """Proveedor Ollama con URL y modelo personalizados."""
    return OllamaProvider(url="http://127.0.0.1:11434", model="llama3.1:8b")


# ---------------------------------------------------------------------------
# Pruebas de construcción de URL y configuración
# ---------------------------------------------------------------------------

def test_ollama_default_url_and_model(ollama_default):
    """La URL por defecto debe ser http://127.0.0.1:11434 y el modelo gpt-oss:20b."""
    assert ollama_default.endpoint == "http://127.0.0.1:11434"
    assert ollama_default.model == "gpt-oss:20b"
    assert ollama_default.provider_type.value == "ollama"


def test_ollama_custom_url_and_model(ollama_custom):
    """Se deben aceptar URL y modelo personalizados."""
    assert ollama_custom.endpoint == "http://127.0.0.1:11434"
    assert ollama_custom.model == "llama3.1:8b"


# ---------------------------------------------------------------------------
# Pruebas de envío correcto de modelo y mensajes
# ---------------------------------------------------------------------------

@patch("src.backend.providers.httpx.Client")
def test_ollama_chat_sends_correct_payload(mock_client_class, ollama_default):
    """El payload enviado a Ollama debe incluir el modelo correcto y los mensajes."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    # Simular una respuesta de streaming de Ollama
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.iter_lines.return_value = [
        json.dumps({"message": {"content": "Hola"}, "done": False}),
        json.dumps({"message": {"content": " mundo"}, "done": True}),
    ]
    mock_client.stream.return_value.__enter__.return_value = mock_response

    messages = [{"role": "user", "content": "¿Cómo estás?"}]
    chunks = list(ollama_default.chat(messages, temperature=0.7))

    # Verificar que se llamó a stream con el método y path correctos
    mock_client.stream.assert_called_once()
    call_args = mock_client.stream.call_args
    assert call_args[0][0] == "POST"
    assert call_args[0][1] == "/api/chat"

    # Verificar el payload enviado
    payload = call_args[1]["json"]
    assert payload["model"] == "gpt-oss:20b"
    assert payload["messages"] == messages
    assert payload["stream"] is True
    assert payload["options"]["temperature"] == 0.7

    # Verificar los chunks recibidos
    assert chunks == ["Hola", " mundo"]


# ---------------------------------------------------------------------------
# Pruebas de respuesta válida del proveedor
# ---------------------------------------------------------------------------

@patch("src.backend.providers.httpx.Client")
def test_ollama_chat_returns_non_empty_chunks(mock_client_class, ollama_default):
    """Los chunks devueltos deben ser strings no vacíos."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.iter_lines.return_value = [
        json.dumps({"message": {"content": "Respuesta"}, "done": True}),
    ]
    mock_client.stream.return_value.__enter__.return_value = mock_response

    chunks = list(ollama_default.chat([{"role": "user", "content": "Hola"}]))

    assert len(chunks) >= 1
    assert all(isinstance(c, str) for c in chunks)
    assert all(len(c) > 0 for c in chunks)


# ---------------------------------------------------------------------------
# Pruebas de tratamiento de respuestas 404
# ---------------------------------------------------------------------------

@patch("src.backend.providers.httpx.Client")
def test_ollama_chat_404_model_not_found(mock_client_class, ollama_default):
    """Un 404 debe indicar que el modelo no fue encontrado."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.status_code = 404
    mock_response.text = "model not found"
    mock_client.stream.return_value.__enter__.return_value = mock_response

    chunks = list(ollama_default.chat([{"role": "user", "content": "Hola"}]))

    assert len(chunks) == 1
    assert "no encontrado" in chunks[0].lower() or "not found" in chunks[0].lower()
    assert "gpt-oss:20b" in chunks[0]


# ---------------------------------------------------------------------------
# Pruebas de tratamiento de Ollama desconectado
# ---------------------------------------------------------------------------

@patch("src.backend.providers.httpx.Client")
def test_ollama_chat_connection_error(mock_client_class, ollama_default):
    """Si Ollama no está disponible, debe reportar error de conexión claro."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_client.stream.side_effect = httpx.ConnectError("Connection refused")

    chunks = list(ollama_default.chat([{"role": "user", "content": "Hola"}]))

    assert len(chunks) == 1
    assert "conectar" in chunks[0].lower() or "connection" in chunks[0].lower()


@patch("src.backend.providers.httpx.Client")
def test_ollama_chat_timeout(mock_client_class, ollama_default):
    """Un timeout debe reportarse claramente."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_client.stream.side_effect = httpx.TimeoutException("Read timeout")

    chunks = list(ollama_default.chat([{"role": "user", "content": "Hola"}]))

    assert len(chunks) == 1
    assert "tiempo de espera" in chunks[0].lower() or "timeout" in chunks[0].lower()


# ---------------------------------------------------------------------------
# Pruebas de compatibilidad con formato de respuesta de Ollama
# ---------------------------------------------------------------------------

@patch("src.backend.providers.httpx.Client")
def test_ollama_response_format_done_flag(mock_client_class, ollama_default):
    """El campo 'done' de Ollama debe detener el streaming correctamente."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.iter_lines.return_value = [
        json.dumps({"message": {"content": "Parte 1"}, "done": False}),
        json.dumps({"message": {"content": "Parte 2"}, "done": True}),
        json.dumps({"message": {"content": "Parte 3 ignorada"}, "done": False}),
    ]
    mock_client.stream.return_value.__enter__.return_value = mock_response

    chunks = list(ollama_default.chat([{"role": "user", "content": "Hola"}]))

    assert chunks == ["Parte 1", "Parte 2"]


@patch("src.backend.providers.httpx.Client")
def test_ollama_response_format_empty_lines(mock_client_class, ollama_default):
    """Las líneas vacías en el streaming deben ser ignoradas."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.iter_lines.return_value = [
        "",
        json.dumps({"message": {"content": "Solo"}, "done": False}),
        "",
        json.dumps({"message": {"content": " texto"}, "done": True}),
        "",
    ]
    mock_client.stream.return_value.__enter__.return_value = mock_response

    chunks = list(ollama_default.chat([{"role": "user", "content": "Hola"}]))

    assert chunks == ["Solo", " texto"]


@patch("src.backend.providers.httpx.Client")
def test_ollama_response_format_invalid_json(mock_client_class, ollama_default):
    """Las líneas con JSON inválido deben ser ignoradas sin romper el streaming."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.iter_lines.return_value = [
        "no es json",
        json.dumps({"message": {"content": "Válido"}, "done": True}),
    ]
    mock_client.stream.return_value.__enter__.return_value = mock_response

    chunks = list(ollama_default.chat([{"role": "user", "content": "Hola"}]))

    assert chunks == ["Válido"]


# ---------------------------------------------------------------------------
# Pruebas del método test()
# ---------------------------------------------------------------------------

@patch("src.backend.providers.httpx.Client")
def test_ollama_test_success(mock_client_class, ollama_default):
    """test() debe retornar success=True cuando Ollama responde 200."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "models": [{"name": "gpt-oss:20b"}, {"name": "llama3.1:8b"}]
    }
    mock_client.get.return_value = mock_response

    result = ollama_default.test()

    assert result.success is True
    assert result.model_available is True
    assert "gpt-oss:20b" in result.models


@patch("src.backend.providers.httpx.Client")
def test_ollama_test_connection_error(mock_client_class, ollama_default):
    """test() debe retornar success=False cuando Ollama no responde."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.get.side_effect = httpx.ConnectError("Connection refused")

    result = ollama_default.test()

    assert result.success is False
    assert "No se pudo conectar" in result.message


# ---------------------------------------------------------------------------
# Pruebas de create_provider_from_config para Ollama
# ---------------------------------------------------------------------------

def test_create_provider_from_config_ollama_defaults():
    """create_provider_from_config debe crear OllamaProvider con valores por defecto correctos."""
    from src.backend.providers import create_provider_from_config

    prov = create_provider_from_config({
        "name": "ollama",
        "provider_type": "ollama",
        "endpoint": None,
        "api_key": None,
        "model": None,
    })

    assert isinstance(prov, OllamaProvider)
    assert prov.endpoint == "http://127.0.0.1:11434"
    assert prov.model == "gpt-oss:20b"


def test_create_provider_from_config_ollama_custom():
    """create_provider_from_config debe respetar endpoint y modelo personalizados."""
    from src.backend.providers import create_provider_from_config

    prov = create_provider_from_config({
        "name": "mi-ollama",
        "provider_type": "ollama",
        "endpoint": "http://192.168.1.50:11434",
        "api_key": None,
        "model": "codellama:13b",
    })

    assert isinstance(prov, OllamaProvider)
    assert prov.endpoint == "http://192.168.1.50:11434"
    assert prov.model == "codellama:13b"
