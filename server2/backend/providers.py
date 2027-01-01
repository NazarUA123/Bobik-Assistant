"""Async provider adapters. Closing the iterator closes the upstream HTTP stream."""
import json
from abc import ABC, abstractmethod
import httpx
from .tls import verified_context


class ProviderError(Exception):
    def __init__(self, code='unavailable', status=503):
        self.code, self.status = code, status
        super().__init__(code)


class Adapter(ABC):
    def __init__(self, config, key=None, transport=None):
        self.config = config
        self.key = key
        self.transport = transport

    def client(self):
        return httpx.AsyncClient(base_url=self.config['base_url'].rstrip('/') + '/', verify=verified_context(),
            headers={'Authorization': 'Bearer ' + self.key} if self.key else {},
            timeout=httpx.Timeout(self.config['timeout'], connect=min(10, self.config['timeout'])),
            transport=self.transport, follow_redirects=False, trust_env=False)

    @staticmethod
    def check(response):
        if response.status_code >= 300:
            status = response.status_code
            raise ProviderError({401: 'rejected', 403: 'rejected', 429: 'quota', 404: 'model_unavailable'}.get(status, 'provider_error'), status if status >= 400 else 502)

    @abstractmethod
    async def models(self): ...

    @abstractmethod
    async def stream(self, messages, model):
        yield ''

    async def available(self):
        return await self.models()

    async def generate(self, messages, model):
        return ''.join([part async for part in self.stream(messages, model)])


class Ollama(Adapter):
    async def models(self):
        async with self.client() as client:
            r = await client.get('api/tags')
            self.check(r)
            return [{'id': m['name'], 'provider': 'ollama', 'available': True, 'streaming': True,
                     'tools': None, 'context': None, 'speed': None, 'input_price': 0, 'output_price': 0,
                     'billing': 'local; consumo eléctrico propio'} for m in r.json().get('models', [])]

    async def stream(self, messages, model):
        cfg = self.config
        options = {'num_predict': cfg['max_tokens']}
        if cfg['temperature'] is not None:
            options['temperature'] = cfg['temperature']
        body = {'model': model, 'messages': messages, 'stream': True, 'options': options}
        if cfg['reasoning'] != 'none':
            body['think'] = cfg['reasoning']
        async with self.client() as client:
            async with client.stream('POST', 'api/chat', json=body) as r:
                self.check(r)
                async for line in r.aiter_lines():
                    if not line:
                        continue
                    obj = json.loads(line)
                    if obj.get('error'):
                        raise ProviderError('provider_error', 502)
                    if text := obj.get('message', {}).get('content'):
                        yield text
                    if obj.get('done'):
                        return
                raise ProviderError('interrupted', 502)


class OpenAICompatible(Adapter):
    def completion_body(self, messages, model):
        cfg = self.config
        body = {'model': model, 'messages': messages, 'stream': True, 'max_tokens': cfg['max_tokens']}
        if cfg['temperature'] is not None:
            body['temperature'] = cfg['temperature']
        if cfg['reasoning'] != 'none':
            body['reasoning_effort'] = cfg['reasoning']
        return body

    async def models(self):
        async with self.client() as client:
            r = await client.get('models')
            self.check(r)
            return [{'id': m['id'], 'provider': self.config['id'], 'available': True, 'streaming': None,
                     'tools': None, 'context': m.get('context_window'), 'speed': None,
                     'input_price': None, 'output_price': None, 'billing': 'Consultar tarifa y cuota de la cuenta'}
                    for m in r.json().get('data', [])]

    async def stream(self, messages, model):
        body = self.completion_body(messages, model)
        async with self.client() as client:
            async with client.stream('POST', 'chat/completions', json=body) as r:
                self.check(r)
                async for line in r.aiter_lines():
                    if not line.startswith('data:'):
                        continue
                    data = line[5:].strip()
                    if data == '[DONE]':
                        return
                    obj = json.loads(data)
                    if obj.get('error'):
                        raise ProviderError('provider_error', 502)
                    for choice in obj.get('choices', []):
                        if text := (choice.get('delta') or {}).get('content'):
                            yield text
                        if choice.get('finish_reason'):
                            return
                raise ProviderError('interrupted', 502)


# Gemini uses its documented OpenAI compatibility endpoint; independent adapter
# remains a point for provider-specific capabilities, without SDK coupling.
class Gemini(OpenAICompatible):
    async def models(self):
        return [{**m, 'id': m['id'].removeprefix('models/')} for m in await super().models()]

    async def stream(self, messages, model):
        async for part in super().stream(messages, model.removeprefix('models/')):
            yield part


class NvidiaNIM(OpenAICompatible):
    """Hosted NIM chat API; the public catalogue does not validate credentials.

    Model-specific thinking extensions are deliberately not guessed. Non-chat
    families are excluded; remaining entries still require a real completion
    to establish access for the user's account.
    """
    async def models(self):
        excluded = ('embed', 'nvclip', 'video-detector', 'gliner', 'guard', 'decider')
        return [{**m, 'available': False, 'billing': 'Acceso, cuota y tarifa sujetos a la cuenta NVIDIA; sin gratuidad verificada',
                 'source': 'https://build.nvidia.com/models', 'chat_verified': False}
                for m in await super().models()
                if not any(family in m['id'].lower() for family in excluded)]

    def completion_body(self, messages, model):
        if self.config['reasoning'] != 'none':
            raise ProviderError('unsupported_reasoning', 422)
        body = super().completion_body(messages, model)
        if model in ('nvidia/nemotron-3.5-lightning-30b-a3b', 'nvidia/nemotron-3.5-bolt-e4b'):
            # Documented by these model cards; other NIM models retain their
            # own request format. Voice turns need visible answers promptly.
            body['chat_template_kwargs'] = {'enable_thinking': False}
        return body


ADAPTERS = {'ollama': Ollama, 'gemini': Gemini, 'openai': OpenAICompatible,
            'groq': OpenAICompatible, 'nvidia': NvidiaNIM}


def adapter(config, key=None, transport=None):
    return ADAPTERS[config['id']](config, key, transport)
