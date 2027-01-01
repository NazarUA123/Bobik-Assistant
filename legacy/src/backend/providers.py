# src/backend/providers.py
"""Adaptadores de proveedores LLM modulares y extensibles.

Soporta:
- Ollama (local, sin API key)
- OpenAI y compatibles (OpenAI API, Azure OpenAI, LM Studio, etc.)
- Anthropic (Claude)

Cada proveedor expone:
- chat(messages, ...) -> Iterator[str] (streaming)
- test() -> ProviderTestResult (verificación de conectividad y modelo)
- list_models() -> list[str] (modelos disponibles, si aplica)
"""

from __future__ import annotations

import json
import httpx
from typing import Iterator, Optional
from dataclasses import dataclass
from enum import Enum


class ProviderType(str, Enum):
    NVIDIA_NIM = "nvidia_nim"
    OLLAMA = "ollama"
    OPENAI_COMPAT = "openai_compat"   # OpenAI, Azure, LM Studio, Together, etc.
    ANTHROPIC = "anthropic"


@dataclass
class ProviderTestResult:
    success: bool
    message: str
    model_available: Optional[bool] = None
    models: Optional[list[str]] = None


class BaseProvider:
    """Interfaz base para todos los proveedores."""

    def __init__(self, name: str, provider_type: ProviderType, endpoint: Optional[str] = None,
                 api_key: Optional[str] = None, model: Optional[str] = None):
        self.name = name
        self.provider_type = provider_type
        self.endpoint = endpoint
        self.api_key = api_key
        self.model = model
        self._client: Optional[httpx.Client] = None

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            self._client = httpx.Client(base_url=self.endpoint or "", timeout=120.0, headers=headers)
        return self._client

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    def chat(self, messages: list[dict], temperature: float = 0.7,
             max_tokens: Optional[int] = None) -> Iterator[str]:
        raise NotImplementedError

    def test(self) -> ProviderTestResult:
        raise NotImplementedError

    def list_models(self) -> list[str]:
        return []


class OllamaProvider(BaseProvider):
    """Proveedor Ollama (local, sin API key necesaria)."""

    def __init__(self, url: str = "http://127.0.0.1:11434", model: str = "gpt-oss:20b",
                 name: str = "ollama"):
        super().__init__(
            name=name,
            provider_type=ProviderType.OLLAMA,
            endpoint=url,
            api_key=None,
            model=model,
        )

    def chat(self, messages: list[dict], temperature: float = 0.7,
             max_tokens: Optional[int] = None) -> Iterator[str]:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if max_tokens:
            payload["options"]["num_predict"] = max_tokens
        try:
            with self.client.stream("POST", "/api/chat", json=payload) as r:
                if r.status_code == 404:
                    yield f"Error: Modelo '{self.model}' no encontrado en Ollama. Verifique que el modelo esté instalado (ollama pull {self.model})."
                    return
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    content = obj.get("message", {}).get("content", "")
                    if content:
                        yield content
                    if obj.get("done", False):
                        break
        except httpx.ConnectError as e:
            yield f"Error: No se pudo conectar a Ollama en {self.endpoint}. ¿Está Ollama ejecutándose?"
        except httpx.TimeoutException as e:
            yield f"Error: Tiempo de espera agotado al comunicarse con Ollama."
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                yield f"Error: Modelo '{self.model}' no encontrado en Ollama. Verifique que el modelo esté instalado (ollama pull {self.model})."
            else:
                yield f"Error: Ollama respondió con código {e.response.status_code}"
        except Exception as e:
            yield f"Error: {e}"

    def test(self) -> ProviderTestResult:
        try:
            r = self.client.get("/api/tags")
            if r.status_code == 200:
                models = [m.get("name", "") for m in r.json().get("models", [])]
                model_available = self.model in models if self.model else True
                return ProviderTestResult(
                    success=True,
                    message="Ollama responde correctamente",
                    model_available=model_available,
                    models=models,
                )
            return ProviderTestResult(
                success=False,
                message=f"Ollama respondió con código {r.status_code}",
            )
        except Exception as e:
            return ProviderTestResult(
                success=False,
                message=f"No se pudo conectar a Ollama: {e}",
            )

    def list_models(self) -> list[str]:
        try:
            r = self.client.get("/api/tags")
            if r.status_code == 200:
                return [m.get("name", "") for m in r.json().get("models", [])]
        except Exception:
            pass
        return []


class OpenAICompatibleProvider(BaseProvider):
    """Proveedor compatible con API de OpenAI (OpenAI, Azure, LM Studio, etc.)."""

    def __init__(self, name: str, endpoint: str, api_key: str, model: str,
                 provider_type: ProviderType = ProviderType.OPENAI_COMPAT):
        super().__init__(
            name=name,
            provider_type=provider_type,
            endpoint=endpoint,
            api_key=api_key,
            model=model,
        )

    def chat(self, messages: list[dict], temperature: float = 0.7,
             max_tokens: Optional[int] = None) -> Iterator[str]:
        # OpenAI chat completions streaming
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        try:
            with self.client.stream("POST", "chat/completions", json=payload) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data = line[6:]
                        if data.strip() == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except Exception:
                            continue
                        if not obj.get("choices"):
                            continue
                        delta = obj["choices"][0].get("delta") or {}
                        content = delta.get("content", "")
                        if content:
                            yield content
        except Exception as e:
            yield f"Error: {e}"

    def test(self) -> ProviderTestResult:
        try:
            r = self.client.get("models")
            if r.status_code == 200:
                models = [m.get("id", "") for m in r.json().get("data", [])]
                model_available = self.model in models if self.model else True
                return ProviderTestResult(
                    success=True,
                    message="Proveedor OpenAI-compatible responde correctamente",
                    model_available=model_available,
                    models=models,
                )
            return ProviderTestResult(
                success=False,
                message=f"El proveedor respondió con código {r.status_code}",
            )
        except Exception as e:
            return ProviderTestResult(
                success=False,
                message=f"No se pudo conectar al proveedor: {e}",
            )

    def list_models(self) -> list[str]:
        try:
            r = self.client.get("models")
            if r.status_code == 200:
                return [m.get("id", "") for m in r.json().get("data", [])]
        except Exception:
            pass
        return []


class AnthropicProvider(BaseProvider):
    """Proveedor Anthropic (Claude)."""

    def __init__(self, endpoint: str = "https://api.anthropic.com", api_key: Optional[str] = None,
                 model: str = "claude-3-haiku-20240307", name: str = "anthropic"):
        super().__init__(
            name=name,
            provider_type=ProviderType.ANTHROPIC,
            endpoint=endpoint,
            api_key=api_key,
            model=model,
        )

    def chat(self, messages: list[dict], temperature: float = 0.7,
             max_tokens: Optional[int] = None) -> Iterator[str]:
        # Anthropic usa un formato ligeramente diferente: system aparte, y roles user/assistant
        system = ""
        anthropic_messages = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role == "system":
                system = content
            else:
                anthropic_messages.append({"role": role, "content": content})

        payload = {
            "model": self.model,
            "max_tokens": max_tokens or 1024,
            "temperature": temperature,
            "messages": anthropic_messages,
            "stream": True,
        }
        if system:
            payload["system"] = system

        headers = {
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key

        try:
            with self.client.stream("POST", "/v1/messages", json=payload, headers=headers) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data = line[6:]
                        if data.strip() == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except Exception:
                            continue
                        delta = obj.get("delta", {})
                        content = delta.get("text", "")
                        if content:
                            yield content
        except Exception as e:
            yield f"Error: {e}"

    def test(self) -> ProviderTestResult:
        try:
            r = self.client.get("/v1/models")
            if r.status_code == 200:
                models = [m.get("id", "") for m in r.json().get("data", [])]
                return ProviderTestResult(
                    success=True,
                    message="Anthropic responde correctamente",
                    model_available=True,
                    models=models,
                )
            return ProviderTestResult(
                success=False,
                message=f"Anthropic respondió con código {r.status_code}",
            )
        except Exception as e:
            return ProviderTestResult(
                success=False,
                message=f"No se pudo conectar a Anthropic: {e}",
            )


# Registro de proveedores disponibles
AVAILABLE_PROVIDER_TYPES: dict[str, ProviderType] = {
    "nvidia_nim": ProviderType.NVIDIA_NIM,
    "ollama": ProviderType.OLLAMA,
    "openai": ProviderType.OPENAI_COMPAT,
    "azure_openai": ProviderType.OPENAI_COMPAT,
    "lm_studio": ProviderType.OPENAI_COMPAT,
    "anthropic": ProviderType.ANTHROPIC,
}


def create_provider_from_config(config: dict) -> BaseProvider:
    """Crea una instancia de proveedor a partir de un diccionario de configuración."""
    provider_type = ProviderType(config.get("provider_type", "ollama"))
    name = config.get("name", "default")
    endpoint = config.get("endpoint")
    api_key = config.get("api_key")
    model = config.get("model", "default")

    if provider_type == ProviderType.OLLAMA:
        return OllamaProvider(url=endpoint or "http://127.0.0.1:11434", model=model or "gpt-oss:20b",
                              name=config.get("name", "ollama"))
    if provider_type in (ProviderType.OPENAI_COMPAT, ProviderType.NVIDIA_NIM):
        nim = provider_type == ProviderType.NVIDIA_NIM
        base = (endpoint or ("https://integrate.api.nvidia.com" if nim else "https://api.openai.com")).rstrip("/")
        return OpenAICompatibleProvider(
            name=name,
            endpoint=base if base.endswith("/v1") else base + "/v1",
            provider_type=provider_type,
            api_key=api_key or "",
            model=model or "gpt-3.5-turbo",
        )
    if provider_type == ProviderType.ANTHROPIC:
        return AnthropicProvider(
            name=config.get("name", "anthropic"),
            endpoint=endpoint or "https://api.anthropic.com",
            api_key=api_key,
            model=model or "claude-3-haiku-20240307",
        )
    raise ValueError(f"Tipo de proveedor no soportado: {provider_type}")
