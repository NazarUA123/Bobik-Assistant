# BOBIK TEST STATUS

| Test File | Status | Notes |
|-----------|--------|-------|
| `tests/test_setup.py` | **Failed** (app missing) | Importing `app` from `main.py` raises `SyntaxError`. |
| `tests/test_reset.py` | **Failed** (app missing) | Same issue as above. |
| `tests/test_provider.py` | **Pass** | `OllamaProvider` exists and streams messages. |
| `tests/test_voice.py` | **Fail** (model missing) | `STT` initialization raises `FileNotFoundError` for Vosk model; `TTS` fails if Piper binary absent. |
| `tests/test_main.py` | **Fail** (syntax error) | Decorator spacing error; also depends on `app`. |
| `tests/sample.wav` | **Generated** | Created in test setup; OK. |

**Total**: 5 tests, 2 pass, 3 fail. |
