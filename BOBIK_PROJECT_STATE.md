# BOBIK PROJECT STATE

## 1. What is BOBIK
BOBIK is an experimental AI assistant that provides a simple chat interface backed by LLM providers (currently Ollama) and optional voice capabilities. The project is split into a **backend** FastAPI server and a **frontend** (not yet implemented in this repository). The goal is to provide a minimal installation that works on Windows 10 with a local Ollama model.

## 2. Project Objective
Create a lightweight, self‑contained chatbot that:
- can chat via a REST API
- optionally supports STT/TTs using Vosk, Piper and OpenWakeWord
- stores conversation history in a local SQLite database
- exposes a `/setup` endpoint that reports environment status
- is easy to install on Windows (scripts provided) and optionally on Linux.

## 3. Current Architecture
```
src/backend/
├─ main.py          ← FastAPI entrypoint (currently broken)
├─ config.py        ← Loads .env, provides CONFIG dict
├─ providers.py     ← OllamaProvider class only
├─ models.py        ← Pydantic schemas for requests & responses
├─ storage.py       ← SQLite persistence
├─ voice/
│  ├─ stt.py        ← Vosk wrapper (requires model dir)
│  ├─ tts.py        ← Piper wrapper (requires binary)
│  ├─ wake_word.py  ← openWakeWord wrapper (requires binary)
│  └─ vad.py        ← webrtcvad wrapper
└─ tests/           ← pytest tests
```
The frontend folder is missing; no UI code is present.

## 4. Technologies & Dependencies
- **Python 3.11** (tested on Windows 10, WSL, Ubuntu 22.04)
- **FastAPI 0.110** + **uvicorn 0.29** for the API
- **httpx** for HTTP requests to Ollama
- **python‑dotenv** for env loading
- **loguru** for structured logging
- **sqlite3** (built‑in) for persistence
- **Vosk** (optional, not declared in requirements)
- **webrtcvad** (optional, not declared)
- **Piper** binary (optional)
- **openWakeWord** binary (optional)

## 5. Implemented Functionalities
| Feature | Status | Notes |
|---|---|---|
| FastAPI app skeleton | **Not implemented** – `main.py` is a syntax error | The file contains diff markers (`@@`, `-`, `+`) and only 4 lines.
| `/health` endpoint | **Not implemented** | No endpoint defined.
| `/chat` endpoint | **Not implemented** | No endpoint defined.
| `/chat/reset` endpoint | **Not implemented** | Test imports app but would fail.
| `/setup` endpoint | **Not implemented** | Test imports app.
| `/providers` endpoints | **Not implemented** | Tests expect `/setup` only.
| Provider adaptor (Ollama) | **Implemented** | `OllamaProvider` class exists.
| SQLite persistence | **Implemented** | `storage.py` creates tables.
| STT via Vosk | **Implemented but incomplete** | Requires external model dir not present.
| TTS via Piper | **Implemented but incomplete** | Requires external binary not present.
| Wake‑word detection | **Implemented but incomplete** | Requires external binary not present.
| VAD via webrtcvad | **Implemented** | `webrtcvad` dependency missing.
| Tests | **Present but failing** | `test_setup`, `test_reset`, `test_main` import app – will crash.

## 6. Pending / Broken Functionalities
- FastAPI app definition and routing.
- Environment validation (missing `OLLAMA_URL`, `OLLAMA_MODEL`).
- GPU handling logic.
- Proper error handling for external services.
- Voice modules missing external binaries/models.
- No frontend UI.

## 7. Known Issues (from BOBIK_ERRORS.md)
1. Syntax errors in `main.py` due to diff markers.
2. Missing `ollama` import in setup block (uncommented but will raise if not installed).
3. Importing `psutil` and `sys` without fallback.
4. `/chat/reset` missing session_id validation.
5. `OllamaProvider` never closes httpx client.
6. `.env` validation missing for critical vars.
7. Voice endpoints use hard‑coded temp files.
8. No exception handling for Ollama requests.
9. `/setup` provider list duplicated and static.
10. SQLite creation may fail due to write permissions.

## 8. Windows Compatibility
- Backend requires `fastapi`, `uvicorn`, `httpx`, etc – all installable via pip.
- Voice modules require external binaries (piper, openWakeWord) and models – not present.
- SQLite file will be created in repo root; permission usually OK.

## 9. Linux Compatibility
- Same as Windows for backend.
- External binaries and models still missing.
- No specific WSL considerations.

## 10. Hardware
- CPU only required for Ollama. GPU usage is optional and not yet tested.
- No GPU acceleration logic is active.

## 11. Models & Providers
- **Ollama** (model `gpt-oss-20b` by default). No other provider.
- No provider configuration endpoint.

## 12. Technical Decisions
- Use FastAPI for REST API.
- Persist conversation history in SQLite.
- Load configuration from `.env` or environment variables.
- Keep voice modules optional – they rely on external binaries.
- No frontend – project is backend‑only for now.

## 13. Limitations
- No functional API – `main.py` broken.
- Voice support requires user‑installed binaries/models.
- No error handling or logging implemented.
- Tests fail due to missing app.
- No documentation on how to run the service.

## 14. Next Objectives
1. Fix `main.py` to provide FastAPI endpoints (`/health`, `/chat`, `/chat/reset`, `/setup`).
2. Add environment validation and optional GPU logic.
3. Implement provider management endpoints.
4. Wire voice endpoints with proper temp‑file handling.
5. Add graceful shutdown and httpx client cleanup.
6. Update tests accordingly.

## 15. Important Files
- `src/backend/main.py` – entrypoint (broken).
- `src/backend/config.py` – environment loader.
- `src/backend/providers.py` – Ollama adaptor.
- `src/backend/storage.py` – SQLite persistence.
- `src/backend/voice/*` – optional voice modules.
- `src/backend/tests/*` – tests.
- `BOBIK_ERRORS.md` – list of known issues.
- `requirements.txt` – core dependencies.
- `scripts/install.ps1` – Windows install script (minimal).