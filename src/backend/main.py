# src/backend/main.py
"""FastAPI application for BOBIK.

Endpoints principales (todos con prefijo /api):
- GET    /api/health                         -> estado del servicio
- POST   /api/chat                           -> streaming de respuesta del LLM (SSE)
- POST   /api/chat/reset                     -> reiniciar sesión de chat
- GET    /api/chat/history                   -> historial de una sesión
- GET    /api/setup                          -> estado inicial para asistente de configuración
- POST   /api/setup/save                     -> guardar configuración (API keys, proveedores, voz)
- GET    /api/providers                      -> listar proveedores configurados
- POST   /api/providers                      -> agregar/actualizar proveedor
- POST   /api/providers/test                 -> probar conectividad de un proveedor
- DELETE /api/providers/{name}               -> eliminar proveedor
- GET    /api/providers/{name}/models        -> listar modelos de un proveedor
- POST   /api/providers/{name}/pull          -> descargar modelo (Ollama)
- POST   /api/nim/models                     -> listar modelos de NVIDIA NIM
- POST   /api/nim/test                       -> probar inferencia de NVIDIA NIM
- POST   /api/voice/tts                      -> sintetizar texto a audio (WAV)
- POST   /api/voice/stt                      -> transcribir audio a texto
- GET/POST /api/voice/wake-word              -> configurar palabra de activación
- GET    /api/memory                         -> listar claves de memoria
- GET/POST/DELETE /api/memory/{key}          -> gestionar claves de memoria
- GET    /api/system/info                    -> información del sistema
- GET    /api/system/diagnostic              -> diagnóstico completo
- POST   /api/system/restart                 -> reiniciar servidor
- GET    /api/tools                          -> listar herramientas
- POST   /api/tools/{name}/execute           -> ejecutar herramienta
- POST   /api/tools/{name}/permission        -> establecer permiso
- GET/POST /api/home-assistant/*             -> integración Home Assistant
"""

from __future__ import annotations

import sys
import json
from starlette.concurrency import iterate_in_threadpool
import os
import base64
import io
import wave
import asyncio
import httpx
from typing import Iterable, Optional, List
from datetime import datetime, timezone

from fastapi import FastAPI, Request, Depends, HTTPException, Query, Body, APIRouter
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

from .config import CONFIG, debug_config
from .providers import (
    OllamaProvider,
    OpenAICompatibleProvider,
    AnthropicProvider,
    create_provider_from_config,
    ProviderType,
    AVAILABLE_PROVIDER_TYPES,
)
from .models import (
    ChatRequest, ChatResponse, SetupStatus, ProviderInfo, VoiceConfig,
    ProviderTestResult, ProviderConfigRequest, ChatHistoryRecord, MemoryRecord,
    SystemInfo, VoiceSynthesizeRequest, STTTranscribeRequest, WakeWordConfig,
    ConfigSaveRequest, HealthResponse, MemoryValue, NIMModelListRequest, NIMTestRequest,
)
from .storage import (
    add_chat_message, get_chat_history, reset_chat_history, set_memory, get_memory,
    list_memory_keys, delete_memory_key, close_db,
)
from .secure_config import load_config, save_config, get_config_path
from .tools import tool_registry, get_tool_schema, execute_tool, ToolPermission, PermissionLevel
from .home_assistant import get_ha_client, set_ha_client, HomeAssistantClient

# ---------------------------------------------------------------------------
# Router principal con prefijo /api
# ---------------------------------------------------------------------------
api_router = APIRouter(prefix="/api")

# ---------------------------------------------------------------------------
# Instancia global del proveedor activo (se carga desde config al iniciar)
# ---------------------------------------------------------------------------
_active_provider: Optional[object] = None
_providers_registry: dict[str, object] = {}  # name -> provider instance


def _load_providers_from_config() -> None:
    """Carga proveedores desde el archivo de configuración segura."""
    global _active_provider, _providers_registry
    cfg = load_config()
    providers_cfg = cfg.get("providers", [])
    _providers_registry = {}
    _active_provider = None

    for p in providers_cfg:
        try:
            prov = create_provider_from_config({
                "name": p.get("name", "default"),
                "provider_type": p.get("provider_type", "ollama"),
                "endpoint": p.get("endpoint"),
                "api_key": p.get("api_key"),
                "model": p.get("model"),
            })
            _providers_registry[p.get("name", "default")] = prov
            if p.get("active"):
                _active_provider = prov
        except Exception as e:
            print(f"[BOBIK] No se pudo cargar proveedor {p.get('name', '?')}: {e}")

    # Si no hay proveedor activo, no crear uno automático: el usuario debe configurar uno desde la UI
    if not _providers_registry:
        pass
    elif _active_provider is None:
        # Tomar el primero disponible
        _active_provider = next(iter(_providers_registry.values()))


def get_active_provider():
    if _active_provider is None and not _providers_registry:
        _load_providers_from_config()
    return _active_provider


def _ensure_providers_loaded():
    if not _providers_registry:
        _load_providers_from_config()


# ============================================================================
# ENDPOINTS PRINCIPALES (con prefijo /api)
# ============================================================================

def _get_health_data() -> HealthResponse:
    """Obtiene los datos de salud del sistema (usado por /health y /system/diagnostic)."""
    db_ok = True
    try:
        from .storage import conn
        conn.execute("SELECT 1")
    except Exception:
        db_ok = False
    return HealthResponse(
        status="ok",
        version="0.2.0",
        providers_active=len(_providers_registry),
        database_ok=db_ok,
    )


@api_router.get("/health", response_model=HealthResponse)
async def health():
    return _get_health_data()


@api_router.post("/chat")
async def chat_endpoint(request: Request, payload: ChatRequest):
    session_id = payload.session_id or "default"
    provider = get_active_provider()
    if provider is None:
        raise HTTPException(status_code=503, detail="No hay proveedor de IA configurado")

    if not payload.messages or payload.messages[-1].role != "user":
        raise HTTPException(422, "Se requiere un mensaje de usuario al final")
    # Los turnos anteriores solo sirven como contexto del modelo.
    add_chat_message(session_id, "user", payload.messages[-1].content)

    async def event_generator() -> Iterable[str]:
        assistant_texts: list[str] = []
        try:
            chunks = provider.chat(
                [{"role": m.role, "content": m.content} for m in payload.messages],
                temperature=payload.temperature if payload.temperature is not None else 0.7,
                max_tokens=payload.max_tokens,
            )
            async for chunk in iterate_in_threadpool(iter(chunks)):
                if chunk:
                    if chunk.startswith("Error: "):
                        yield f'data: {json.dumps({"error": chunk})}\n\n'
                        return
                    assistant_texts.append(chunk)
                    yield f'data: {json.dumps({"text": chunk}, ensure_ascii=False)}\n\n'
        except Exception:
            yield 'data: {"error":"Fallo del proveedor"}\n\n'
            return
        if not assistant_texts:
            yield 'data: {"error":"Respuesta vacía"}\n\n'
            return
        add_chat_message(session_id, "assistant", "".join(assistant_texts))

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@api_router.post("/chat/reset")
async def reset_chat(payload: dict):
    session_id = payload.get("session_id") or "default"
    reset_chat_history(session_id)
    return JSONResponse(content={"status": "reset", "session_id": session_id})


@api_router.get("/chat/history", response_model=List[ChatHistoryRecord])
async def chat_history(session_id: str = Query("default")):
    rows = get_chat_history(session_id)
    return [
        ChatHistoryRecord(id=r[0], session_id=r[1], role=r[2], content=r[3], timestamp=r[4])
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Setup y configuración
# ---------------------------------------------------------------------------
@api_router.get("/setup", response_model=SetupStatus)
async def setup():
    python_version = sys.version.split("(")[0].strip()

    # Verificar Ollama
    ollama_running = False
    try:
        r = await asyncio.to_thread(_active_provider.client.get, "/api/tags", timeout=3) if isinstance(_active_provider, OllamaProvider) else None
        if r is not None:
            ollama_running = r.status_code == 200
    except Exception:
        ollama_running = False

    providers_out: list[ProviderInfo] = []
    for name, prov in _providers_registry.items():
        providers_out.append(ProviderInfo(
            name=prov.name,
            display_name=prov.name,
            provider_type=prov.provider_type.value,
            active=(prov is _active_provider),
            endpoint=prov.endpoint,
            api_key=None,  # Nunca devolver API keys en respuesta pública
            model=prov.model,
            temperature=0.7,
        ))

    voice_cfg = VoiceConfig()

    try:
        import psutil
        disk_gb = psutil.disk_usage(os.getcwd()).free / (1024 ** 3)
        ram_gb = psutil.virtual_memory().total / (1024 ** 3)
    except Exception:
        disk_gb = 0.0
        ram_gb = 0.0

    return SetupStatus(
        python_version=python_version,
        ollama_running=ollama_running,
        providers=providers_out,
        voice_config=voice_cfg,
        gpu_selection=CONFIG["gpu_selection"],
        disk_space_gb=disk_gb,
        ram_gb=ram_gb,
    )


@api_router.post("/setup/save")
async def setup_save(config: ConfigSaveRequest):
    """Guarda la configuración completa (proveedores, voz, Ollama, etc.)."""
    providers_list = []
    if config.providers:
        for p in config.providers:
            providers_list.append({
                "name": p.name,
                "display_name": p.display_name,
                "provider_type": p.provider_type,
                "endpoint": p.endpoint,
                "api_key": p.api_key,
                "model": p.model,
                "temperature": p.temperature,
                "max_tokens": p.max_tokens,
                "active": p.active,
            })

    save_config({
        "ollama_url": config.ollama_url or CONFIG["ollama_url"],
        "ollama_model": config.ollama_model or CONFIG["ollama_model"],
        "gpu_selection": config.gpu_selection if config.gpu_selection is not None else CONFIG["gpu_selection"],
        "bind_address": config.bind_address or CONFIG["bind_address"],
        "bind_port": config.bind_port if config.bind_port is not None else CONFIG["bind_port"],
        "voice_config": config.voice_config.dict() if config.voice_config else VoiceConfig().dict(),
        "providers": providers_list,
    })

    # Recargar proveedores
    _load_providers_from_config()
    return {"status": "saved", "config_path": str(get_config_path())}


# ---------------------------------------------------------------------------
# Gestión de proveedores
# ---------------------------------------------------------------------------
@api_router.get("/providers", response_model=List[ProviderInfo])
async def list_providers():
    out = []
    for name, prov in _providers_registry.items():
        out.append(ProviderInfo(
            name=prov.name,
            display_name=prov.name,
            provider_type=prov.provider_type.value,
            active=(prov is _active_provider),
            endpoint=prov.endpoint,
            api_key=None,  # Nunca devolver API keys en respuesta pública
            model=prov.model,
            temperature=0.7,
        ))
    return out


@api_router.post("/providers", response_model=ProviderInfo)
async def add_provider(config: ProviderConfigRequest):
    try:
        prov = create_provider_from_config({
            "name": config.name,
            "provider_type": config.provider_type,
            "endpoint": config.endpoint,
            "api_key": config.api_key,
            "model": config.model,
        })
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Persistir
    cfg = load_config()
    providers = cfg.get("providers", [])
    # Eliminar si ya existe
    providers = [p for p in providers if p.get("name") != config.name]
    if config.active:
        for p in providers:
            p["active"] = False
    providers.append({
        "name": config.name,
        "display_name": config.display_name,
        "provider_type": config.provider_type,
        "endpoint": config.endpoint,
        "api_key": config.api_key,
        "model": config.model,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "active": config.active,
    })
    cfg["providers"] = providers
    save_config(cfg)
    _load_providers_from_config()

    return ProviderInfo(
        name=prov.name,
        display_name=config.display_name,
        provider_type=prov.provider_type.value,
        active=_providers_registry.get(config.name) is _active_provider,
        endpoint=prov.endpoint,
        api_key=None,
        model=prov.model,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
    )


@api_router.post("/providers/test", response_model=ProviderTestResult)
async def test_provider(config: ProviderConfigRequest):
    try:
        prov = create_provider_from_config({
            "name": config.name,
            "provider_type": config.provider_type,
            "endpoint": config.endpoint,
            "api_key": config.api_key,
            "model": config.model,
        })
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    result = await asyncio.to_thread(prov.test)
    try:
        prov.close()
    except Exception:
        pass
    return ProviderTestResult(
        success=result.success,
        message=result.message,
        model_available=result.model_available,
        models=result.models,
    )


@api_router.delete("/providers/{name}")
async def delete_provider(name: str):
    if name not in _providers_registry:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    prov = _providers_registry.pop(name)
    try:
        prov.close()
    except Exception:
        pass
    # Persistir eliminación
    cfg = load_config()
    cfg["providers"] = [p for p in cfg.get("providers", []) if p.get("name") != name]
    save_config(cfg)
    _load_providers_from_config()
    return {"status": "deleted", "name": name}


@api_router.get("/providers/{name}/models")
async def list_provider_models(name: str):
    if name not in _providers_registry:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    prov = _providers_registry[name]
    try:
        models = prov.list_models()
        return {"provider": name, "models": models}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@api_router.post("/providers/{name}/pull")
async def pull_model(name: str, model: str):
    """Descarga un modelo en Ollama (solo proveedores Ollama)."""
    if name not in _providers_registry:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    prov = _providers_registry[name]
    if not isinstance(prov, OllamaProvider):
        raise HTTPException(status_code=400, detail="Solo disponible para proveedores Ollama")
    try:
        # Usar httpx directamente para hacer pull
        with prov.client.stream("POST", "/api/pull", json={"name": model, "stream": False}) as r:
            r.raise_for_status()
            for _ in r.iter_lines():
                pass
        return {"status": "ok", "message": f"Modelo {model} descargado en {name}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error descargando modelo: {e}")


# ---------------------------------------------------------------------------
# Voz: TTS y STT
# ---------------------------------------------------------------------------
@api_router.post("/voice/tts")
async def voice_tts(request: VoiceSynthesizeRequest):
    """Sintetiza texto a audio WAV usando Piper si está disponible."""
    from .voice.tts import TTS
    try:
        tts = TTS(voice=request.voice or "en-us-amy", sample_rate=request.sample_rate or 22050)
        audio_bytes = await asyncio.to_thread(tts.synthesize_bytes, request.text)
        return StreamingResponse(
            io.BytesIO(audio_bytes),
            media_type="audio/wav",
            headers={"Content-Disposition": "attachment; filename=output.wav"},
        )
    except FileNotFoundError as exc:
        raise HTTPException(503, detail=str(exc))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error TTS: {e}")


@api_router.post("/voice/stt")
async def voice_stt(request: STTTranscribeRequest):
    """Transcribe audio base64 (WAV 16kHz mono) a texto usando Vosk."""
    from .voice.stt import transcribe_pcm
    try:
        audio_bytes = base64.b64decode(request.audio_base64, validate=True)
        if audio_bytes.startswith(b'RIFF'):
            with wave.open(io.BytesIO(audio_bytes)) as wav:
                if wav.getparams()[:3] != (1, 2, 16000):
                    raise ValueError('Se requiere WAV mono de 16 bits a 16 kHz')
                audio_bytes = wav.readframes(wav.getnframes())
        text = await asyncio.to_thread(transcribe_pcm, audio_bytes)
        return {"text": text, "language": request.language}
    except (ValueError, wave.Error, EOFError) as exc:
        raise HTTPException(422, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(503, detail=str(exc))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error STT: {e}")


@api_router.get("/voice/wake-word", response_model=WakeWordConfig)
async def get_wake_word():
    cfg = load_config()
    vw = cfg.get("wake_word", {"enabled": False, "sensitivity": 0.5, "model": None})
    return WakeWordConfig(**vw)


@api_router.post("/voice/wake-word")
async def set_wake_word(config: WakeWordConfig):
    cfg = load_config()
    cfg["wake_word"] = config.dict()
    save_config(cfg)
    return {"status": "saved", "wake_word": config.dict()}


# ---------------------------------------------------------------------------
# Memoria persistente
# ---------------------------------------------------------------------------
@api_router.get("/memory", response_model=List[MemoryRecord])
async def list_memory():
    keys = list_memory_keys()
    out = []
    for k in keys:
        val = get_memory(k)
        out.append(MemoryRecord(key=k, value=val or "", timestamp=""))
    return out


@api_router.get("/memory/{key}", response_model=MemoryRecord)
async def read_memory(key: str):
    val = get_memory(key)
    if val is None:
        raise HTTPException(status_code=404, detail="Clave no encontrada")
    return MemoryRecord(key=key, value=val, timestamp="")


@api_router.post("/memory/{key}")
async def write_memory(key: str, payload: MemoryValue):
    set_memory(key, payload.value)
    return {"status": "saved", "key": key, "value": payload.value}


@api_router.delete("/memory/{key}")
async def remove_memory(key: str):
    delete_memory_key(key)
    return {"status": "deleted", "key": key}


# ---------------------------------------------------------------------------
# Sistema
# ---------------------------------------------------------------------------
@api_router.get("/system/info", response_model=SystemInfo)
async def system_info():
    try:
        import psutil
        ram = psutil.virtual_memory().total / (1024 ** 3)
        disk = psutil.disk_usage(os.getcwd()).free / (1024 ** 3)
        cpu = psutil.cpu_count(logical=True)
    except Exception:
        ram = 0.0
        disk = 0.0
        cpu = 1
    return SystemInfo(
        platform=sys.platform,
        python_version=sys.version.split("(")[0].strip(),
        cpu_count=cpu,
        ram_gb=ram,
        disk_free_gb=disk,
        gpu_available=False,
    )


@api_router.get("/system/diagnostic")
async def system_diagnostic():
    """Diagnóstico completo del entorno BOBIK."""
    info = await system_info()
    health_data = _get_health_data()
    providers_status = []
    for name, prov in _providers_registry.items():
        try:
            test_result = await asyncio.to_thread(prov.test)
            providers_status.append({
                "name": prov.name,
                "type": prov.provider_type.value,
                "active": prov is _active_provider,
                "test_success": test_result.success,
                "message": test_result.message,
            })
        except Exception as e:
            providers_status.append({
                "name": prov.name,
                "type": getattr(prov, "provider_type", "unknown").value if hasattr(prov, "provider_type") else "unknown",
                "active": prov is _active_provider,
                "test_success": False,
                "message": str(e),
            })

    return {
        "system": info.dict(),
        "health": health_data.dict(),
        "providers": providers_status,
        "config_path": str(get_config_path()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@api_router.post("/system/restart")
async def restart_backend():
    """Reinicia el servidor backend (útil para aplicar cambios de configuración)."""
    import os
    import signal
    os.kill(os.getpid(), signal.SIGTERM)
    return {"status": "restarting"}


# ---------------------------------------------------------------------------
# Herramientas y permisos
# ---------------------------------------------------------------------------
@api_router.get("/tools")
async def list_tools():
    """Lista todas las herramientas disponibles con sus permisos."""
    return {"tools": get_tool_schema()}


@api_router.post("/tools/{name}/execute")
async def execute_tool_endpoint(name: str, params: dict):
    """Ejecuta una herramienta por nombre."""
    result = execute_tool(name, params or {})
    return result


@api_router.post("/tools/{name}/permission")
async def set_tool_permission(name: str, permission: dict):
    """Establece el permiso de una herramienta."""
    tool = tool_registry.get(name)
    if tool is None:
        raise HTTPException(status_code=404, detail="Herramienta no encontrada")

    level = permission.get("level", "none")
    allowed = permission.get("allowed", False)
    require_confirmation = permission.get("require_confirmation", False)

    try:
        perm_level = PermissionLevel(level)
    except ValueError:
        raise HTTPException(status_code=400, detail="Nivel de permiso inválido")

    tool_registry.set_permission(name, ToolPermission(
        level=perm_level,
        allowed=allowed,
        require_confirmation=require_confirmation,
    ))
    return {"status": "updated", "name": name, "permission": {
        "level": level,
        "allowed": allowed,
        "require_confirmation": require_confirmation,
    }}


# ---------------------------------------------------------------------------
# NVIDIA NIM - Listar modelos disponibles
# ---------------------------------------------------------------------------
@api_router.post("/nim/models")
async def nim_list_models(req: NIMModelListRequest = Body(...)):
    """Lista los modelos disponibles en NVIDIA NIM usando la API key proporcionada."""
    try:
        # Normalizar endpoint: asegurar que termine en /v1 antes de agregar /models
        base = req.endpoint.rstrip("/")
        if not base.endswith("/v1"):
            base = base + "/v1"
        models_url = base + "/models"

        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if req.api_key:
            headers["Authorization"] = f"Bearer {req.api_key}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(models_url, headers=headers)

        if r.status_code == 401:
            raise HTTPException(
                status_code=401,
                detail="API Key inválida o no proporcionada. Obtén una en build.nvidia.com/settings/api-keys",
            )
        if r.status_code != 200:
            raise HTTPException(
                status_code=r.status_code,
                detail=f"NVIDIA NIM respondió {r.status_code}: {r.text[:200]}",
            )

        data = r.json()
        models = []
        for m in data.get("data", []):
            model_id = m.get("id", "")
            if model_id:
                models.append({
                    "id": model_id,
                    "object": m.get("object", "model"),
                    "created": m.get("created", 0),
                    "owned_by": m.get("owned_by", "nvidia"),
                    "available": True,
                })
        return {
            "provider": "nvidia_nim",
            "models": models,
            "count": len(models),
            "endpoint": base,
            "source": "nim_api",
        }
    except HTTPException:
        raise
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=500,
            detail=f"No se pudo conectar a NVIDIA NIM ({models_url}): {str(e)}",
        )
    except Exception as e:
        import traceback
        raise HTTPException(
            status_code=500,
            detail=f"Error interno: {str(e)}\n{traceback.format_exc()}",
        )


@api_router.post("/nim/test")
async def nim_test_model(req: NIMTestRequest = Body(...)):
    """Prueba una inferencia real con el modelo seleccionado en NVIDIA NIM."""
    try:
        if not req.api_key:
            raise HTTPException(
                status_code=400,
                detail="API Key requerida. Obtén una en build.nvidia.com/settings/api-keys",
            )

        base = req.endpoint.rstrip("/")
        if not base.endswith("/v1"):
            base = base + "/v1"
        chat_url = base + "/chat/completions"

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {req.api_key}",
        }

        payload = {
            "model": req.model,
            "messages": [
                {
                    "role": "user",
                    "content": req.message or "Responde únicamente: BOBIK funciona.",
                }
            ],
            "stream": False,
            "max_tokens": 100,
        }

        import time

        start = time.time()
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(chat_url, headers=headers, json=payload)
        elapsed = time.time() - start

        if r.status_code == 401:
            raise HTTPException(
                status_code=401,
                detail="API Key inválida. Verifica tu clave en build.nvidia.com/settings/api-keys",
            )
        if r.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail=f"Modelo '{req.model}' no encontrado en NVIDIA NIM",
            )
        if r.status_code == 429:
            raise HTTPException(
                status_code=429,
                detail="Cuota agotada en NVIDIA NIM. Intenta nuevamente más tarde.",
            )
        if r.status_code != 200:
            raise HTTPException(
                status_code=r.status_code,
                detail=f"NVIDIA NIM respondió {r.status_code}: {r.text[:200]}",
            )

        data = r.json()
        response_text = ""
        if data.get("choices") and len(data["choices"]) > 0:
            choice = data["choices"][0]
            if choice.get("message"):
                response_text = choice["message"].get("content", "")
            elif choice.get("text"):
                response_text = choice["text"]

        return {
            "success": True,
            "model": req.model,
            "response": response_text,
            "elapsed_seconds": round(elapsed, 2),
            "tokens_used": data.get("usage", {}).get("total_tokens"),
            "endpoint": chat_url,
        }
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=500,
            detail=f"No se pudo conectar a NVIDIA NIM ({chat_url}): {str(e)}",
        )
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        raise HTTPException(
            status_code=500,
            detail=f"Error interno: {str(e)}\n{traceback.format_exc()}",
        )


# ---------------------------------------------------------------------------
# Home Assistant
# ---------------------------------------------------------------------------
from pydantic import BaseModel


class HAConfig(BaseModel):
    base_url: str
    token: str


class HAEntityResponse(BaseModel):
    entity_id: str
    state: str
    attributes: dict
    last_changed: Optional[str] = None
    last_updated: Optional[str] = None


class HAServiceCall(BaseModel):
    domain: str
    service: str
    service_data: Optional[dict] = None


class HAEntityAction(BaseModel):
    entity_id: str


@api_router.post("/home-assistant/configure")
async def ha_configure(config: HAConfig):
    """Configura la conexión con Home Assistant."""
    try:
        client = set_ha_client(config.base_url, config.token)
        result = client.test_connection()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/home-assistant/test")
async def ha_test():
    """Prueba la conexión con Home Assistant."""
    client = get_ha_client()
    if client is None:
        raise HTTPException(status_code=400, detail="Home Assistant no configurado")
    return client.test_connection()


@api_router.get("/home-assistant/entities", response_model=List[HAEntityResponse])
async def ha_list_entities():
    """Lista todas las entidades de Home Assistant."""
    client = get_ha_client()
    if client is None:
        raise HTTPException(status_code=400, detail="Home Assistant no configurado")
    entities = client.list_entities()
    return [
        HAEntityResponse(
            entity_id=e.entity_id,
            state=e.state,
            attributes=e.attributes,
            last_changed=e.last_changed,
            last_updated=e.last_updated,
        )
        for e in entities
    ]


@api_router.get("/home-assistant/entities/{entity_id}", response_model=HAEntityResponse)
async def ha_get_entity(entity_id: str):
    """Obtiene el estado de una entidad específica."""
    client = get_ha_client()
    if client is None:
        raise HTTPException(status_code=400, detail="Home Assistant no configurado")
    entity = client.get_entity(entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail="Entidad no encontrada")
    return HAEntityResponse(
        entity_id=entity.entity_id,
        state=entity.state,
        attributes=entity.attributes,
        last_changed=entity.last_changed,
        last_updated=entity.last_updated,
    )


@api_router.post("/home-assistant/services/call")
async def ha_call_service(call: HAServiceCall):
    """Ejecuta un servicio de Home Assistant."""
    client = get_ha_client()
    if client is None:
        raise HTTPException(status_code=400, detail="Home Assistant no configurado")
    return client.call_service(call.domain, call.service, call.service_data)


@api_router.post("/home-assistant/entities/{entity_id}/turn_on")
async def ha_turn_on(entity_id: str):
    """Enciende una entidad."""
    client = get_ha_client()
    if client is None:
        raise HTTPException(status_code=400, detail="Home Assistant no configurado")
    return client.turn_on(entity_id)


@api_router.post("/home-assistant/entities/{entity_id}/turn_off")
async def ha_turn_off(entity_id: str):
    """Apaga una entidad."""
    client = get_ha_client()
    if client is None:
        raise HTTPException(status_code=400, detail="Home Assistant no configurado")
    return client.turn_off(entity_id)


@api_router.post("/home-assistant/entities/{entity_id}/toggle")
async def ha_toggle(entity_id: str):
    """Cambia el estado de una entidad."""
    client = get_ha_client()
    if client is None:
        raise HTTPException(status_code=400, detail="Home Assistant no configurado")
    return client.toggle(entity_id)


# ---------------------------------------------------------------------------
# Incluir el router con prefijo /api en la aplicación
# ---------------------------------------------------------------------------
app = FastAPI(title="BOBIK", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.on_event("startup")
async def startup() -> None:
    debug_config()
    _load_providers_from_config()


@app.on_event("shutdown")
async def shutdown() -> None:
    # Cerrar clientes HTTP de todos los proveedores
    for prov in _providers_registry.values():
        try:
            prov.close()
        except Exception:
            pass
    try:
        close_db()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Cargar proveedores al importar el módulo (útil en tests y en ejecución directa)
# ---------------------------------------------------------------------------
_load_providers_from_config()


# ---------------------------------------------------------------------------
# Ejecución directa
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=CONFIG["bind_address"], port=CONFIG["bind_port"])
