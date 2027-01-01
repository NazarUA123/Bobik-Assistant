# src/backend/home_assistant.py
"""Integración con Home Assistant.

Permite a BOBIK controlar dispositivos de Home Assistant a través de su API REST.
Requiere la URL del servidor Home Assistant y un token de larga duración (Long-Lived Access Token).
"""

from __future__ import annotations

import httpx
from typing import Optional, Dict, Any, List
from dataclasses import dataclass


@dataclass
class HAEntity:
    entity_id: str
    state: str
    attributes: Dict[str, Any]
    last_changed: Optional[str] = None
    last_updated: Optional[str] = None


class HomeAssistantClient:
    """Cliente para la API de Home Assistant."""

    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self._client: Optional[httpx.Client] = None

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.base_url,
                timeout=10.0,
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    def test_connection(self) -> Dict[str, Any]:
        """Prueba la conectividad con Home Assistant."""
        try:
            r = self.client.get("/api/")
            if r.status_code == 200:
                return {"success": True, "message": "Conectado a Home Assistant", "data": r.json()}
            return {"success": False, "message": f"Home Assistant respondió con código {r.status_code}"}
        except Exception as e:
            return {"success": False, "message": f"No se pudo conectar a Home Assistant: {e}"}

    def list_entities(self) -> List[HAEntity]:
        """Lista todas las entidades de Home Assistant."""
        try:
            r = self.client.get("/api/states")
            if r.status_code == 200:
                entities = []
                for item in r.json():
                    entities.append(HAEntity(
                        entity_id=item.get("entity_id", ""),
                        state=item.get("state", ""),
                        attributes=item.get("attributes", {}),
                        last_changed=item.get("last_changed"),
                        last_updated=item.get("last_updated"),
                    ))
                return entities
            return []
        except Exception:
            return []

    def get_entity(self, entity_id: str) -> Optional[HAEntity]:
        """Obtiene el estado de una entidad específica."""
        try:
            r = self.client.get(f"/api/states/{entity_id}")
            if r.status_code == 200:
                item = r.json()
                return HAEntity(
                    entity_id=item.get("entity_id", ""),
                    state=item.get("state", ""),
                    attributes=item.get("attributes", {}),
                    last_changed=item.get("last_changed"),
                    last_updated=item.get("last_updated"),
                )
            return None
        except Exception:
            return None

    def call_service(self, domain: str, service: str, service_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Ejecuta un servicio de Home Assistant."""
        try:
            payload = service_data or {}
            r = self.client.post(f"/api/services/{domain}/{service}", json=payload)
            if r.status_code in (200, 201):
                return {"success": True, "message": f"Servicio {domain}.{service} ejecutado", "data": r.json()}
            return {"success": False, "message": f"Home Assistant respondió con código {r.status_code}"}
        except Exception as e:
            return {"success": False, "message": f"Error ejecutando servicio: {e}"}

    def turn_on(self, entity_id: str) -> Dict[str, Any]:
        """Enciende una entidad."""
        domain = entity_id.split(".")[0]
        return self.call_service(domain, "turn_on", {"entity_id": entity_id})

    def turn_off(self, entity_id: str) -> Dict[str, Any]:
        """Apaga una entidad."""
        domain = entity_id.split(".")[0]
        return self.call_service(domain, "turn_off", {"entity_id": entity_id})

    def toggle(self, entity_id: str) -> Dict[str, Any]:
        """Cambia el estado de una entidad."""
        domain = entity_id.split(".")[0]
        return self.call_service(domain, "toggle", {"entity_id": entity_id})


# Instancia global (se configura desde el frontend)
_ha_client: Optional[HomeAssistantClient] = None


def get_ha_client() -> Optional[HomeAssistantClient]:
    return _ha_client


def set_ha_client(base_url: str, token: str) -> HomeAssistantClient:
    global _ha_client
    if _ha_client is not None:
        _ha_client.close()
    _ha_client = HomeAssistantClient(base_url=base_url, token=token)
    return _ha_client
