from typing import Literal
from urllib.parse import urlparse
from pydantic import BaseModel, Field, SecretStr, field_validator, ConfigDict


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Provider(Strict):
    id: Literal['ollama', 'gemini', 'openai', 'groq', 'nvidia']
    enabled: bool = True
    base_url: str = Field(max_length=500)
    model: str = Field(default='', max_length=180, pattern=r'^[a-zA-Z0-9_./:@-]*$')
    temperature: float | None = Field(default=0.6, ge=0, le=2)
    max_tokens: int = Field(default=256, ge=1, le=32768)
    reasoning: Literal['none', 'low', 'medium', 'high'] = 'none'
    timeout: float = Field(default=120, ge=3, le=300)
    api_key: SecretStr | None = None
    clear_key: bool = False

    @field_validator('base_url')
    @classmethod
    def safe_url(cls, value):
        p = urlparse(value)
        if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password or p.query or p.fragment:
            raise ValueError('URL inválida; no incluya credenciales, query ni fragmento')
        if p.scheme == 'http' and p.hostname not in ('localhost', '127.0.0.1', '::1'):
            raise ValueError('Los proveedores fuera del PC requieren HTTPS')
        return value.rstrip('/')


class Settings(Strict):
    selected_provider: Literal['ollama', 'gemini', 'openai', 'groq', 'nvidia'] = 'ollama'
    selection: Literal['manual', 'auto'] = 'manual'
    # Task routing changes models within the explicitly selected provider only.
    routes: dict[Literal['conversation', 'coding', 'reasoning', 'local'], str] = Field(default_factory=dict)
    providers: list[Provider] = Field(max_length=5)


class VoiceSettings(Strict):
    tts_enabled: bool = False
    voice: str = Field(default='es_ES-davefx-medium', pattern=r'^[a-zA-Z0-9_-]+$', max_length=100)
    speaker_id: int | None = Field(default=None, ge=0, le=10000)
    # None preserves legacy installations that selected Ukrainian in `voice`.
    ukrainian_voice: str | None = Field(default=None, pattern=r'^uk_UA-[a-zA-Z0-9_-]+$', max_length=100)
    ukrainian_speaker_id: int | None = Field(default=None, ge=0, le=10000)
    speed: float = Field(default=1, ge=0.5, le=2)
    volume: float = Field(default=0.85, ge=0, le=1)
    language: Literal['es', 'uk', 'auto'] = 'es'
    input_device: int | None = None
    wake_engine: Literal['whisper', 'openwakeword'] = 'whisper'
    wake_model: Literal['auto', 'user_candidate'] = 'auto'
    sensitivity: float = Field(default=0.65, ge=0.1, le=0.99)


class Chat(Strict):
    conversation_id: str | None = Field(default=None, pattern=r'^[a-f0-9-]{36}$')
    message: str = Field(min_length=1, max_length=32000)
    task: Literal['auto', 'conversation', 'coding', 'reasoning', 'local'] = 'auto'
    retry: bool = False


class Rename(Strict):
    title: str = Field(min_length=1, max_length=100)


class Speech(Strict):
    text: str = Field(min_length=1, max_length=5000)


class SpeechPreview(Speech):
    language: Literal['es', 'uk']


class AssistantCommand(Strict):
    text: str = Field(min_length=1, max_length=1500)
    conversation_id: str | None = Field(default=None, pattern=r'^[a-f0-9-]{36}$')

    @field_validator('text')
    @classmethod
    def nonblank_text(cls, value):
        if not value.strip():
            raise ValueError('Indica una orden')
        return value


class AssistantContext(Strict):
    conversation_id: str | None = Field(default=None, pattern=r'^[a-f0-9-]{36}$')
    text: str = Field(min_length=1, max_length=1500)
    reply: str = Field(min_length=1, max_length=16000)

    @field_validator('text', 'reply')
    @classmethod
    def nonblank_context(cls, value):
        if not value.strip():
            raise ValueError('Indica el mensaje y el resultado real')
        return value.strip()


DEFAULTS = {
    'ollama': ('http://127.0.0.1:11434', ''),
    'gemini': ('https://generativelanguage.googleapis.com/v1beta/openai', ''),
    'openai': ('https://api.openai.com/v1', ''),
    'groq': ('https://api.groq.com/openai/v1', ''),
    'nvidia': ('https://integrate.api.nvidia.com/v1', ''),
}


def initial_settings():
    return Settings(providers=[Provider(id=k, base_url=v[0], model=v[1], enabled=k == 'ollama') for k, v in DEFAULTS.items()]).model_dump(exclude={'providers': {'__all__': {'api_key', 'clear_key'}}})
