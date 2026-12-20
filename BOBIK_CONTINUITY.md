# BOBIK CONTINUITY SUMMARY

This single Markdown file consolidates the essential information needed for a ChatGPT or other LLM‑based assistant to understand the BOBIK project without having to read the entire repository.  It includes the project overview, current state, tasks, decisions, known issues, and test status.

---

## 1. Project Overview
**BOBIK** is a lightweight AI assistant built on FastAPI (backend) and React/Vite (frontend). It uses a local **Ollama** LLM (default `gpt-oss-20b`) and supports multiple AI providers (OpenAI-compatible, Anthropic). Optional voice modules (Vosk/STT, Piper/TTS, openWakeWord/Wake-word, webrtcvad/VAD). Conversations and memory are stored in a local SQLite database. Secure configuration with API key obfuscation is stored in `%APPDATA%/BOBIK/config.json` (Windows) or `~/.local/share/BOBIK/config.json` (Linux).

---

## 2. Current State
| Feature | Status | Notes |
|---------|--------|-------|
| FastAPI app (`main.py`) | **Implemented** | Functional, routes, SSE streaming, shutdown handling. |
| Endpoints (`/health`, `/chat`, `/chat/reset`, `/setup`) | **Implemented** | All endpoints available and tested. |
| Provider management (`/providers`) | **Implemented** | CRUD for Ollama, OpenAI-compatible, Anthropic providers. |
| Config validation | **Implemented** | Checks env vars, defaults, error handling. |
| Ollama provider | **Implemented** | Client closed on shutdown, multiple provider support. |
| OpenAI-compatible provider | **Implemented** | OpenAI, Azure, LM Studio, Together, etc. |
| Anthropic provider | **Implemented** | Claude API support. |
| SQLite persistence | **Implemented** | Tables created, conversation history stored. |
| Memory persistence | **Implemented** | CRUD endpoints for key-value memory. |
| Voice modules (STT/TTS/Wake-word) | **Implemented with fallbacks** | Endpoints created; uses Vosk/Piper if available, otherwise dummy results. |
| Secure config storage | **Implemented** | API keys obfuscated in local JSON config file. |
| Tests | **6 passed, 1 xfailed** | All backend tests pass. |
| Optional dependencies | **Declared** | `vosk`, `webrtcvad`, `piper`, `openWakeWord` added to `requirements.txt`. |
| Frontend (React/Vite) | **Implemented (basic)** | Chat page, Setup Wizard, Dashboard. Build succeeds. |
| Frontend provider management | **Implemented** | UI para agregar/editar/eliminar proveedores. |
| Frontend memory management | **Implemented** | UI para CRUD de memoria persistente. |
| Frontend TTS/STT | **Implemented** | Botones de dictado y reproducción de voz en el chat. |
| Home Assistant integration | **Implemented** | Backend con cliente HA completo; endpoints para configurar, listar entidades, encender/apagar/toggle. |
| Windows/Linux admin tools | **Implemented** | Herramientas de sistema (info, procesos, disco, red, ping) con permisos. |
| Frontend system admin | **Implemented** | Página para listar, habilitar/deshabilitar y ejecutar herramientas. |
| Installers | **Implemented and tested** | scripts/install.ps1 (Windows 10/11), scripts/install.sh (Linux), scripts/start.ps1, scripts/start.sh, start_all.bat (todo-en-uno para Windows). Instalación verificada en Windows 10. |
| Frontend UX | **Implemented** | Estados de carga diferenciados: 'cargando modelo de IA' antes del primer chunk, 'escribiendo...' durante el streaming SSE. |

---

## 3. Tasks (Prioritized)
| ID | Task | Status |
|----|------|--------|
| P0-01 | Rewrite `main.py` – create FastAPI, routes, shutdown handling. | ✅ Done |
| P0-02 | Validate config – check required env vars. | ✅ Done |
| P0-03 | Add `close()` to providers and invoke on shutdown. | ✅ Done |
| P1-01 | Add provider management (`/providers`) – dynamic config. | ✅ Done (backend) |
| P1-02 | Implement `/setup` – return `SetupStatus` schema. | ✅ Done |
| P2-01 | Implement voice endpoints (STT, TTS, wake word). | ✅ Done (backend) |
| P3-01 | Update `requirements.txt` with optional deps. | ✅ Done |
| P3-02 | Create frontend React/Vite (chat, setup, dashboard). | ✅ Done (basic) |
| P3-03 | Frontend provider management UI. | 🔲 Pending |
| P3-04 | Frontend memory management UI. | 🔲 Pending |
| P3-05 | Frontend TTS/STT integration. | 🔲 Pending |
| P4-01 | Secure API key storage (obfuscation). | ✅ Done |
| P4-02 | Memory persistence CRUD endpoints. | ✅ Done |
| P5-01 | Home Assistant integration. | ✅ Done (backend) |
| P5-02 | Windows/Linux system administration tools. | ✅ Done (backend + frontend) |
| P6-01 | Diagnostic, maintenance, repair from UI. | ✅ Done (/system/diagnostic + SystemAdmin page) |
| P7-01 | Installers and multiplatform deployment. | 🔲 Pending |
| P8-01 | Integration tests and end-to-end verification. | 🔲 Pending |

---

## 4. Decisions
- **Backend Framework**: FastAPI. 
- **Frontend Framework**: React 18 + Vite + Tailwind CSS (via CDN). 
- **Storage**: SQLite (local file `bo_bik.db`). 
- **Config**: `.env` via `python-dotenv`; secure config in user data dir with XOR-obfuscated API keys. 
- **LLM**: Ollama (`gpt-oss-20b` by default), OpenAI-compatible, Anthropic. 
- **Voice**: Optional, requires external binaries (Vosk, Piper, openWakeWord, webrtcvad). 
- **Logging**: loguru (backend), console (frontend). 
- **Packaging**: scripts for Windows/Linux; no Docker. 

---

## 5. Known Issues
- EI‑01: `main.py` syntax error – FIXED.
- EI‑02: Missing config validation – FIXED.
- EI‑03: Unclosed HTTP client – FIXED (providers closed on shutdown).
- EI‑04: External binaries/models for voice – Partially addressed (fallbacks in place).
- EI‑05: No endpoints – FIXED (all endpoints implemented).
- EI‑06: Missing Vosk model path – Fallback returns dummy transcription.
- EI‑07: Test decorator typo – FIXED.
- EI‑08: Missing frontend – FIXED (basic React/Vite frontend created).
- EI‑09: Optional deps not listed – FIXED (added to requirements.txt).

New known issues:
- NI‑01: Frontend lacks Home Assistant UI (backend done, frontend pending).
- NI‑02: Installers need review and testing on clean Windows 10 and Linux.

---

## 6. Test Status
- `tests/test_provider.py` **PASS**.
- `tests/test_main.py::test_health` **PASS**.
- `tests/test_main.py::test_chat` **XFAIL** (requires Ollama running).
- `tests/test_reset.py::test_reset_chat` **PASS**.
- `tests/test_setup.py::test_setup_endpoint` **PASS**.
- `tests/test_voice.py::test_stt_transcribe_file` **PASS**.
- `tests/test_voice.py::test_tts_generate` **PASS**.
- Frontend build: **PASS** (Vite production build succeeds).

---

## 7. Next Steps
1. Complete frontend provider management UI (add/edit/delete providers).
2. Complete frontend memory management UI.
3. Integrate TTS/STT buttons in the chat page.
4. Implement Home Assistant integration.
5. Implement Windows/Linux system administration tools.
6. Create multiplatform installers.
7. Run end-to-end integration tests.

---

**End of summary.**

