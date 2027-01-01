# src/backend/models.py
"""Modelos de datos usados por la API de BOBIK."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class Message(BaseModel):
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str


class ChatRequest(BaseModel):
    messages: List[Message]
    session_id: Optional[str] = "default"
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None


class ChatResponse(BaseModel):
    content: str


class ProviderInfo(BaseModel):
    name: str
    display_name: Optional[str] = None
    provider_type: str
    active: bool = False
    endpoint: Optional[str] = None
    api_key: Optional[str] = None  # Nunca se devuelve en producción, solo para setup interno
    model: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    description: Optional[str] = None


class ProviderTestResult(BaseModel):
    success: bool
    message: str
    model_available: Optional[bool] = None
    models: Optional[List[str]] = None


class ProviderConfigRequest(BaseModel):
    name: str
    display_name: Optional[str] = None
    provider_type: str
    endpoint: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    active: bool = False


class VoiceConfig(BaseModel):
    stt_model: str = "vosk-model-es-0.22"
    tts_voice: str = "en-us-amy"
    vad_aggressiveness: int = 3
    wake_word_sensitivity: float = 0.5
    stt_enabled: bool = False
    tts_enabled: bool = False
    vad_enabled: bool = False
    wake_word_enabled: bool = False


class SetupStatus(BaseModel):
    python_version: str
    ollama_running: bool
    providers: List[ProviderInfo]
    voice_config: VoiceConfig
    gpu_selection: int
    disk_space_gb: float
    ram_gb: float


class ChatHistoryRecord(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    timestamp: str


class MemoryRecord(BaseModel):
    key: str
    value: str
    timestamp: str


class SystemInfo(BaseModel):
    platform: str
    python_version: str
    cpu_count: int
    ram_gb: float
    disk_free_gb: float
    gpu_available: bool = False


class VoiceSynthesizeRequest(BaseModel):
    text: str
    voice: Optional[str] = None
    sample_rate: Optional[int] = 22050


class STTTranscribeRequest(BaseModel):
    audio_base64: str  # WAV mono 16-bit 16kHz en base64
    language: Optional[str] = "es"


class WakeWordConfig(BaseModel):
    enabled: bool = False
    sensitivity: float = 0.5
    model: Optional[str] = None


class ConfigSaveRequest(BaseModel):
    ollama_url: Optional[str] = None
    ollama_model: Optional[str] = None
    gpu_selection: Optional[int] = None
    bind_address: Optional[str] = None
    bind_port: Optional[int] = None
    voice_config: Optional[VoiceConfig] = None
    providers: Optional[List[ProviderConfigRequest]] = None


class HealthResponse(BaseModel):
    status: str
    version: str = "0.2.0"
    providers_active: int = 0
    database_ok: bool = True


class MemoryValue(BaseModel):
    value: str


class NIMModelListRequest(BaseModel):
    endpoint: str
    api_key: str


class NIMTestRequest(BaseModel):
    endpoint: str
    api_key: str
    model: str
    message: str = "Responde únicamente: BOBIK funciona."
