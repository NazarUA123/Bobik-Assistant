# BOBIK NEXT CHAT

This document serves as a quick reference for the next OpenCode session. Please read it carefully before making any changes.

## 1. Project Overview
BOBIK is a lightweight AI assistant built on FastAPI, using a local Ollama LLM (default `gpt-oss-20b`). It also contains optional voice modules that require external binaries (`piper`, `openWakeWord`) and a Vosk model.

## 2. Current State
- The core FastAPI entrypoint `src/backend/main.py` is **broken** and contains diff artifacts.
- No API routes (`/health`, `/chat`, `/setup`, `/chat/reset`, etc.) are defined.
- Configuration loading is present but missing validation for critical variables.
- Voice modules are present but depend on external resources not shipped.
- Tests fail due to missing app and missing external binaries/models.

## 3. First Priority Task
Implement a functional `src/backend/main.py` that:
1. Creates a FastAPI instance.
2. Registers the required routes (`/health`, `/chat`, `/chat/reset`, `/setup`).
3. Handles graceful shutdown (closing `httpx.Client` and DB connection).
4. Uses `config.py` for environment values and validates them.
5. Returns JSON responses as per the schemas in `models.py`.

Once this file is fixed, the tests should be re‑run. Expect `test_setup`, `test_reset`, and `test_main` to pass (assuming voice modules are stubbed or skipped).

## 4. How to Verify
1. Run `pytest -q` and ensure no `SyntaxError` in `main.py`.
2. Verify that `client.get("/health")` returns `200` and JSON `{"status": "ok"}`.
3. Verify that `client.post("/chat/reset", json={"session_id": "test"})` returns `200` and JSON `{"status": "reset"}`.
4. Verify that the `OllamaProvider` can be instantiated via the API (if you have Ollama running).

## 5. Decisions to Keep
- Do **not** modify the `OllamaProvider` logic unless necessary.
- Keep the SQLite schema in `storage.py` unchanged.
- Keep the `models.py` schemas as the contract for API payloads.
- Avoid adding new dependencies unless a feature explicitly requires them.

## 6. Documentation to Update
After completing the task, update:
- `BOBIK_PROJECT_STATE.md` (mark main.py as implemented).
- `BOBIK_TEST_STATUS.md` (adjust test results).
- `BOBIK_KNOWN_ISSUES.md` (remove EI-01, EI-05).
- `BOBIK_TASKS.md` (mark P0-01, P0-02, P0-03 as done).

## 7. General Guidance
- Read and understand the existing code before editing.
- Do not delete or rename existing files.
- Keep the repository in a clean state; no destructive commands.
- Document every change in the new files.
- If you need external binaries for voice, you can stub them for tests.

## 8. Before Making Changes
1. Open `BOBIK_PROJECT_STATE.md` and confirm the current status.
2. Open `BOBIK_TASKS.md` to see the priority list.
3. Ensure you are working in the same repository root (`C:\Users\ROMAN\Desktop\BOBIK`).
4. If you need to install dependencies, run:
   ```bash
   pip install -r src/backend/requirements.txt
   ```
5. No Git changes should be committed until you are confident.

---

**Before modifying any code**:

1. Read BOBIK_NEXT_CHAT.md.
2. Read BOBIK_PROJECT_STATE.md.
3. Read BOBIK_TASKS.md.
4. Read BOBIK_KNOWN_ISSUES.md.
5. Read BOBIK_DECISIONS.md.
6. Read BOBIK_TEST_STATUS.md.
7. Check current Git status (no uncommitted changes).
8. Inspect files directly related to the task.

**After completing the task**:
- Update the relevant documents.
- Commit the changes.
- Run tests to confirm.
