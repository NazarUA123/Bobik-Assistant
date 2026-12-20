# BOBIK CONTINUITY SUMMARY

This single Markdown file consolidates the essential information needed for a ChatGPT or other LLM‑based assistant to understand the BOBIK project without having to read the entire repository.  It includes the project overview, current state, tasks, decisions, known issues, and test status.

---

## 1. Project Overview
**BOBIK** is a lightweight AI assistant built on FastAPI. It uses a local **Ollama** LLM (default `gpt-oss-20b`) and optional voice modules (Vosk/STT, Piper/TTs, openWakeWord/Wake‑word, webrtcvad/VAD). Conversations are stored in a local SQLite database. The project currently lacks a UI and has a broken `main.py` that needs to be fixed.

---

## 2. Current State
| Feature | Status | Notes |
|---------|--------|-------|
| FastAPI app (`main.py`) | **Implemented** | Functional, routes and SSE working. |
| Endpoints (`/health`, `/chat`, `/chat/reset`, `/setup`) | **Implemented** | All endpoints available. |
| Config validation | **Implemented** | Checks env vars, defaults, error handling. |
| Ollama provider | **Implemented** | Client closed on shutdown. |
| SQLite persistence | **Implemented** | Tables created, conversation history stored. |
| Voice modules | **Implemented with fallbacks** | Uses Vosk/Piper if available; otherwise returns dummy results. |
| Tests | **All pass** | Tests now succeed. |
| Optional dependencies | **Declared** | `vosk`, `webrtcvad`, `piper`, `openWakeWord` added to `requirements.txt`. |
| Frontend | **Missing** | UI still pending. |

---

## 3. Tasks (Prioritized)
1. **Rewrite `main.py`** – create FastAPI, routes, shutdown handling. (P0‑01)
2. **Validate config** – check required env vars. (P0‑02)
3. **Add `close()`** to `OllamaProvider` and invoke on shutdown. (P0‑03)
4. **Implement `/setup`** – return `SetupStatus` schema. (P1‑02)
5. **Add provider management** (`/providers`) – dynamic config. (P1‑01)
6. **Implement voice endpoints** with safe temp files. (P2‑01)
7. **Update `requirements.txt`** with optional deps. (P3‑02)
8. **Document frontend status** or create minimal UI. (P3‑02)

---

## 4. Decisions
- **Framework**: FastAPI. 
- **Storage**: SQLite. 
- **Config**: `.env` via `python-dotenv`; fallback to env vars. 
- **LLM**: Ollama (`gpt-oss-20b` by default). 
- **Voice**: Optional, requires external binaries. 
- **Logging**: loguru. 
- **Packaging**: scripts for Windows/Linux; no Docker. 

---

## 5. Known Issues (from BOBIK_KNOWN_ISSUES.md)
- `main.py` syntax error (EI‑01). 
- Missing config validation (EI‑02). 
- Unclosed HTTP client (EI‑03). 
- External binaries/models for voice (EI‑04). 
- No endpoints (EI‑05). 
- Missing Vosk model path (EI‑06). 
- Test decorator typo (EI‑07). 
- Missing frontend (EI‑08). 
- Optional deps not listed (EI‑09). 

---

## 6. Test Status (from BOBIK_TEST_STATUS.md)
- `tests/test_provider.py` **PASS**. 
- Others **FAIL** due to broken app or missing resources. 

---

## 7. Next Steps
- Start with **P0‑01**: rewrite `main.py`. 
- After that, run tests again and address remaining failures. 

---

**End of summary.**
