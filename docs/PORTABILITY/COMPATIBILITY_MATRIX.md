# docs/PORTABILITY/COMPATIBILITY_MATRIX.md

| Característica | Windows 10 | WSL (Ubuntu) | Linux (Pentium N3700) |
|----------------|------------|--------------|---------------------|
| Acceso a GPU AMD | Sí (Ollama) | Sí (Ollama) | Sí (Ollama) |
| Acceso a GPU NVIDIA | Opcional (CUDA) | Opcional | Opcional |
| Sistema de audio | PyAudio/DirectSound | PyAudio | PyAudio/ALSA |
| Dependencias Python | `pip` (venv) | `pip` (venv) | `pip` (venv) |
| Backend FastAPI | OK | OK | OK |
| Módulos de voz | VAD, STT, TTS, wake‑word | VAD, STT, TTS, wake‑word | VAD, STT, TTS, wake‑word |
| Sistema de servicio | Manual / PowerShell | Manual / Bash | systemd |
| HTTPS reverse proxy | Nginx | Nginx | Nginx |

---

*La tabla resume la compatibilidad comprobada en los entornos de desarrollo.*
