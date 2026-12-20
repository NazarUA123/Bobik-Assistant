# BOBIK TASKS

## Prioritization
| ID | Priority | Description | Motivation | Affected Files | Dependencies | Acceptance | Status |
|----|----------|-------------|------------|----------------|--------------|------------|--------|
| P0-01 | P0 | Fix `src/backend/main.py` – create a valid FastAPI app with routes `/health`, `/chat`, `/chat/reset`, `/setup` and any auxiliary endpoints needed by tests. | Without a functioning app, all tests fail and the service cannot run. | `src/backend/main.py` | None | POST/GET endpoints respond with correct status codes and JSON payloads. | Not started |
| P0-02 | P0 | Implement proper environment validation in `config.py`: raise clear errors if required vars (`OLLAMA_URL`, `OLLAMA_MODEL`) are missing, handle optional GPU selection. | The project currently silently accepts missing config, leading to runtime failures. | `src/backend/config.py` | None | Validation errors raise `ValueError` with descriptive messages. | Not started |
| P0-03 | P0 | Close the `httpx.Client` used by `OllamaProvider` on application shutdown to prevent resource leaks. | Long‑running sessions may exhaust sockets. | `src/backend/providers.py`, `src/backend/main.py` | None | Client has `close()` method called during shutdown. | Not started |
| P1-01 | P1 | Add provider management endpoints (`GET /providers`, `POST /providers`) and persist provider configuration (JSON file or SQLite). | Tests currently only check static provider list; real‑world usage requires dynamic configuration. | `src/backend/main.py`, `src/backend/providers.py`, `src/backend/models.py` | None | Endpoints return current provider list and allow adding a new provider. | Not started |
| P1-02 | P1 | Wire the `/setup` endpoint to return actual environment status (Python version, Ollama running status, provider list, GPU selection, disk/ram usage). | Provides useful diagnostics for users. | `src/backend/main.py`, `src/backend/models.py`, `src/backend/storage.py` | None | JSON payload matches schema `SetupStatus`. | Not started |
| P2-01 | P2 | Implement voice endpoints `/audio/stt`, `/audio/tts`, `/audio/wake_word`, ensuring temporary files use `tempfile.NamedTemporaryFile` and cleanup. | Voice features are optional but part of the spec. | `src/backend/main.py`, `src/backend/voice/*` | External binaries may be missing; tests may be skipped. | Endpoints accept audio files and return transcription or TTS bytes. | Not started |
| P3-01 | P3 | Add graceful shutdown handling for the FastAPI app (event handlers). | Ensures resources are released on process termination. | `src/backend/main.py` | None | On shutdown, `httpx.Client` is closed, DB connection is closed. | Not started |
| P3-02 | P3 | Update `requirements.txt` to include optional dependencies (`vosk`, `webrtcvad`, `piper`, `openWakeWord`) and document how to install them. | Makes it easier for developers to get a working environment. | `requirements.txt` | None | File lists all required and optional packages. | Not started |

## Additional Suggested Tasks (low priority)
- Implement tests for voice modules with mock binaries.
- Add Dockerfile for containerized deployment.
- Create a minimal frontend (Vue/React) to consume the API.
- Add CI pipeline for linting and tests.
- Implement a command‑line interface to trigger a chat session.
