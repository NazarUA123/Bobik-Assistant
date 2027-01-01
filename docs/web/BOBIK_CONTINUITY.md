# BOBIK web · Continuidad de FastAPI y React

Este documento describe la aplicación web histórica independiente. Las rutas de código `src/` se interpretan desde `legacy/`; los scripts conservados están en `scripts/` de la raíz. Consulta el [mapa del legado](../../legacy/README.md). Para el teléfono y la voz antiguos, consulta la [guía Nightly](../historico/INICIO_RAPIDO_WINDOWS.md).

Este archivo resume el estado actual del proyecto para que cualquier persona (o asistente) pueda continuar el trabajo sin leer todo el repositorio.

## Estado actual

- **Backend FastAPI** funcional con endpoints REST y streaming SSE.
- **Frontend React/Vite** funcional en `http://localhost:3000`.
- **Proveedores de IA:** Ollama, OpenAI-compatible, NVIDIA NIM, Anthropic.
- **Persistencia:** SQLite (`bo_bik.db`) para historial y memoria clave-valor.
- **Tests:** Backend pasa pruebas unitarias básicas.

## Archivos principales

| Archivo | Propósito |
|---------|-----------|
| `src/backend/main.py` | FastAPI app con todos los endpoints |
| `src/backend/providers.py` | Adaptadores de proveedores (Ollama, OpenAI, Anthropic, NVIDIA NIM) |
| `src/backend/config.py` | Carga de variables de entorno |
| `src/backend/storage.py` | SQLite para historial y memoria |
| `src/backend/secure_config.py` | Almacenamiento de API keys ofuscadas |
| `src/backend/tools.py` | Herramientas del sistema (info, disco, ping, etc.) |
| `src/backend/home_assistant.py` | Cliente de Home Assistant |
| `src/backend/voice/` | STT, TTS, VAD, wake-word |
| `src/frontend/src/App.jsx` | Interfaz React principal |
| `src/frontend/src/services/api.js` | Cliente de API |
| `scripts/install.ps1` | Instalación Windows |
| `scripts/install.sh` | Instalación Linux |
| `scripts/start.ps1` | Inicio Windows |
| `scripts/start.sh` | Inicio Linux |

## Estado de funcionalidades

- ✅ Backend FastAPI con todos los endpoints
- ✅ Frontend React/Vite con chat, setup, diagnóstico, proveedores, memoria, sistema
- ✅ Proveedores: Ollama, OpenAI-compatible, NVIDIA NIM, Anthropic
- ✅ Memoria persistente (SQLite)
- ✅ Diagnóstico del sistema
- ✅ Herramientas de sistema (info, procesos, disco, red, ping)
- ✅ Home Assistant (backend)
- ✅ Instaladores para Windows y Linux
- ⚠️ Pruebas end-to-end con navegador real (pendiente)
- ⚠️ UI de Home Assistant en frontend (pendiente)

## Cómo ejecutar

```powershell
# Windows
.\scripts\install.ps1
.\scripts\start.ps1
# En otra consola
npm.cmd --prefix legacy/src/frontend run dev
```

Luego abre `http://127.0.0.1:3000`.

---

**End of file.**
