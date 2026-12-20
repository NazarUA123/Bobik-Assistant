# src/backend/providers.py
"""Adaptadores de proveedores LLM."""

import httpx
from typing import Iterator

class OllamaProvider:
    def __init__(self, url: str, model: str):
        self.url = url
        self.model = model
        self.client = httpx.Client(base_url=self.url, timeout=30.0)

    def chat(self, messages, temperature: float = 0.7, max_tokens: int | None = None) -> Iterator[str]:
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
                for line in r.iter_lines():
                    if not line:
                        continue
                    try:
                        obj = r.json()
                    except Exception:
                        continue
                    content = obj.get("message", {}).get("content", "")
                    if content:
                        yield content
        except Exception as e:
            yield f"Error: {e}"
