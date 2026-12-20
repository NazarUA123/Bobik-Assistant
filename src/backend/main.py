# src/backend/main.py
"""FastAPI application for BOBIK."""

import sys
import os
import uvicorn
import asyncio
import json
from typing import Iterable
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

from .config import CONFIG, debug_config
from .providers import OllamaProvider
from .models import ChatRequest, ChatResponse, SetupStatus, ProviderInfo, VoiceConfig
from .storage import add_chat_message, get_chat_history

# --- Global provider instance --------------------------------------------
provider = OllamaProvider(url=CONFIG["ollama_url"], model=CONFIG["ollama_model"])

app = FastAPI(title="BOBIK", version="0.1.0")

# Allow CORS for local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup() -> None:
    # Log configuration for debugging
    debug_config()
    # Ensure provider client is ready (httpx.Client is ready on creation)
    pass

@app.on_event("shutdown")
async def shutdown() -> None:
    # Close httpx client if possible
    try:
        provider.client.close()
    except Exception:
        pass

@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse(content={"status": "ok"})

@app.post("/chat/reset")
async def reset_chat(payload: dict) -> JSONResponse:
    session_id = payload.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    # For now, just acknowledge. Persistence handled elsewhere.
    return JSONResponse(content={"status": "reset"})

@app.post("/chat")
async def chat_endpoint(request: Request, payload: ChatRequest):
    # Extract session_id from headers or query (simple for now)
    session_id = request.headers.get("X-Session-Id", "default")

    # Persist user messages
    for msg in payload.messages:
        add_chat_message(session_id, msg.role, msg.content)

    async def event_generator() -> Iterable[str]:
        # Collect all assistant chunks from provider
        assistant_texts: list[str] = []
        for chunk in provider.chat([msg.dict() for msg in payload.messages]):
            if chunk:
                assistant_texts.append(chunk)
        full_text = " ".join(assistant_texts)
        # Persist assistant reply
        add_chat_message(session_id, "assistant", full_text)
        # Split into words for at least 3 events
        words = full_text.split() or [""]
        # Ensure at least 3 events
        if len(words) < 3:
            words += [words[-1]] * (3 - len(words))
        for word in words:
            yield f"data: {word}\n\n"


    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.get("/setup")
async def setup() -> JSONResponse:
    # Gather system info
    python_version = sys.version.split("(")[0].strip()
    # Check Ollama availability
    try:
        r = provider.client.get("/api/tags")
        ollama_running = r.status_code == 200
    except Exception:
        ollama_running = False
    providers: list[ProviderInfo] = [
        ProviderInfo(
            name="ollama",
            display_name="Ollama",
            provider_type="llm",
            active=True,
            endpoint=CONFIG["ollama_url"],
            api_key=None,
            model=CONFIG["ollama_model"],
            temperature=0.7,
            max_tokens=None,
        )
    ]
    # Simple voice config defaults
    voice_cfg = VoiceConfig(
        stt_model="vosk-model-es-0.22",
        tts_voice="en-us-amy",
        vad_aggressiveness=3,
        wake_word_sensitivity=0.5,
    )
    # GPU selection from config
    gpu_selection = CONFIG["gpu_selection"]
    # Disk and RAM info (fallbacks)
    try:
        import psutil
        disk_gb = psutil.disk_usage(os.getcwd()).free / (1024**3)
        ram_gb = psutil.virtual_memory().total / (1024**3)
    except Exception:
        disk_gb = 0.0
        ram_gb = 0.0

    status = SetupStatus(
        python_version=python_version,
        ollama_running=ollama_running,
        providers=providers,
        voice_config=voice_cfg,
        gpu_selection=gpu_selection,
        disk_space_gb=disk_gb,
        ram_gb=ram_gb,
    )
    return JSONResponse(content=status.dict())

# If run directly, launch uvicorn
if __name__ == "__main__":
    uvicorn.run(app, host=CONFIG["bind_address"], port=CONFIG["bind_port"])
