# BOBIK KNOWN ISSUES

| ID | Severity | Description | Evidence | Affected File(s) | Current State | Suggested Fix |
|----|----------|-------------|----------|-------------------|---------------|---------------|
| EI-01 | Critical | `main.py` contains diff markers (`@@`, `-`, `+`) causing a `SyntaxError`. | `BOBIK_ERRORS.md` line 7; `main.py` shows 4 lines only. | `src/backend/main.py` | Unimplemented | Rewrite the file: remove diff markers, implement FastAPI app. |
| EI-02 | High | `config.py` does not validate presence of `OLLAMA_URL` or `OLLAMA_MODEL`; missing values lead to runtime errors. | `BOBIK_ERRORS.md` line 12. | `src/backend/config.py` | Not validated | Add explicit checks and raise `ValueError` if missing. |
| EI-03 | High | `OllamaProvider` never closes its `httpx.Client`, risking resource leaks. | `BOBIK_ERRORS.md` line 5. | `src/backend/providers.py` | Not closed | Add a `close()` method and call during app shutdown. |
| EI-04 | Medium | Voice modules (`stt`, `tts`, `wake_word`) rely on external binaries or model directories not present in repo. | `BOBIK_ERRORS.md` line 7. | `src/backend/voice/*` | Incomplete | Document optional dependency installation; provide stub fallback for tests. |
| EI-05 | Medium | No FastAPI endpoints (`/health`, `/chat`, `/setup`, etc.) are defined; tests that import `app` will crash. | `BOBIK_ERRORS.md` lines 4,8,9. | `src/backend/main.py` | Not defined | Implement required routes. |
| EI-06 | Low | `src/backend/.env` example refers to a Vosk model path that does not exist in the repo. | `.env.example` line 18. | `src/backend/.env.example` | Missing | Add model directory or adjust path. |
| EI-07 | Low | `src/backend/tests/test_main.py` has a syntax error (`@ pytest.mark.xfail`) with a space. | `src/backend/tests/test_main.py` line 34. | `src/backend/tests/test_main.py` | Syntax error | Fix the decorator spacing. |
| EI-08 | Low | No frontend code; project claims to be a full assistant but UI is missing. | Repository structure | Missing | Add minimal frontend or note its absence. |
| EI-09 | Low | `requirements.txt` lacks optional dependencies (`vosk`, `webrtcvad`, `piper`, `openWakeWord`). | `requirements.txt` line 11. | `requirements.txt` | Incomplete | Add optional deps or document them. |
