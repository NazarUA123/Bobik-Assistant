# src/backend/models.py
"""Modelos de datos usados por la API de BOBIK."""

from pydantic import BaseModel, Field
from typing import List, Optional

class Message(BaseModel):
    role: str = Field(..., regex="^(user|assistant|system)$")
    content: str

class ChatRequest(BaseModel):
    messages: List[Message]

class ChatResponse(BaseModel):
    content: str

class ProviderInfo(BaseModel):
    name: str
    display_name: Optional[str] = None
    provider_type: str
    active: bool = False
    endpoint: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    description: Optional[str] = None

class ProviderTestResult(BaseModel):
    success: bool
    message: str
    model_available: Optional[bool] = None

class VoiceConfig(BaseModel):
    stt_model: str
    tts_voice: str
    vad_aggressiveness: int = 3
    wake_word_sensitivity: float = 0.5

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
