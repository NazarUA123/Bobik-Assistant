# BOBIK DECISIONS

## Confirmed Decisions
| Topic | Decision | Rationale |
|-------|----------|-----------|
| Framework | Use **FastAPI** for the REST API. | Modern, async, high performance and easy to test. |
| Persistence | Store conversation history in **SQLite** in the repository root. | Lightweight, no external service, sufficient for local use. |
| Configuration | Load settings from a `.env` file via **python‑dotenv**; fall back to environment variables. | Keeps secrets out of code, easy to override. |
| Provider | Currently only **Ollama** is supported, default model `gpt-oss-20b`. | Ollama is the primary local LLM solution the team has. |
| Voice | Optional modules (`Vosk`, `Piper`, `openWakeWord`) are kept separate and not required for core operation. | Avoids bloating the base install; users can enable them if needed. |
| Logging | Use **loguru** for structured logs. | Easy to set up and configure. |
| Packaging | No formal package; scripts are provided for Windows (`install.ps1`) and Linux (`install.sh`). | Simpler for a hobby project. |
| Testing | Use **pytest** and **FastAPI TestClient**. | FastAPI provides a test client out of the box. |
| License | Not specified in repo; assume MIT or similar. | No explicit license file found. |

## Pending / Proposed Decisions
| Topic | Question | Notes |
|-------|----------|-------|
| GPU usage | Should Ollama automatically detect and use a GPU (AMD/NVIDIA)? | Current code references GPU_SELECTION but no logic to use it. |
| Voice binaries | Where to host `piper` and `openWakeWord` binaries? | Could ship them or instruct users to install separately. |
| Frontend | Is a web UI required? | No frontend currently; consider adding a simple SPA. |
| Deployment | Docker or systemd service? | Not yet defined. |
