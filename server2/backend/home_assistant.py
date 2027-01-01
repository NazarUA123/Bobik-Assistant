"""Dormant adapter: no LLM/tool endpoint can invoke it in this release."""
import secrets
import time
from urllib.parse import urlparse
import httpx
from .tls import verified_context


class HomeAssistant:
    ALLOWED = {('light', 'turn_on'), ('light', 'turn_off'), ('scene', 'turn_on'), ('automation', 'trigger')}

    def __init__(self, base_url, vault, db):
        p = urlparse(base_url)
        if p.scheme != 'https' or p.username or p.password or p.query or p.fragment:
            raise ValueError('Home Assistant requiere URL HTTPS sin credenciales')
        self.url, self.vault, self.db = base_url.rstrip('/'), vault, db
        self.pending = {}

    async def states(self):
        async with self.client() as client:
            response = await client.get(self.url + '/api/states')
            response.raise_for_status()
            return response.json()

    def client(self):
        token = self.vault.get('home_assistant')
        if not token:
            raise RuntimeError('Home Assistant no configurado')
        return httpx.AsyncClient(headers={'Authorization': 'Bearer ' + token}, timeout=10, follow_redirects=False, trust_env=False, verify=verified_context())

    def prepare(self, domain, service, entity_id):
        if (domain, service) not in self.ALLOWED or not entity_id.startswith(domain + '.'):
            raise PermissionError('Operación no autorizada')
        # Store a bounded pending intent; execution accepts only this opaque id.
        self.pending = {k: v for k, v in self.pending.items() if v['expires'] > time.monotonic()}
        if len(self.pending) >= 32:
            raise RuntimeError('Demasiadas confirmaciones pendientes')
        action = secrets.token_urlsafe(24)
        self.pending[action] = {'domain': domain, 'service': service, 'entity_id': entity_id, 'expires': time.monotonic()+60}
        self.db.audit('ha.prepare', {'domain': domain, 'service': service, 'entity_id': entity_id}, 'pending')
        return action

    async def confirm(self, action_id):
        intent = self.pending.pop(action_id, None)
        if not intent or intent.pop('expires') < time.monotonic():
            raise PermissionError('Confirmación ausente, usada o caducada')
        try:
            async with self.client() as client:
                response = await client.post(f"{self.url}/api/services/{intent['domain']}/{intent['service']}", json={'entity_id': intent['entity_id']})
                response.raise_for_status()
            self.db.audit('ha.execute', intent, 'complete')
            return response.json()
        except Exception:
            self.db.audit('ha.execute', intent, 'error')
            raise RuntimeError('Home Assistant no pudo ejecutar la operación') from None
