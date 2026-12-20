# README.md

# BOBIK

Proyecto asistente personal local‑first con soporte para Windows 10 y
Linux.  La API está basada en FastAPI y consume modelos Ollama.

## Estructura

```
BOBIK/
├─ src/
│  ├─ backend/          # API + adaptadores
│  │  ├─ voice/          # VAD, STT, TTS, wake‑word
│  │  └─ tests/          # Tests unitarios
├─ scripts/             # Instalación
├─ .opencode/skills/    # Skill de despliegue Linux
└─ docs/PORTABILITY/    # Documentación de portado
```

## Instalación

```powershell
python -m venv venv_bobik
.\venv_bobik\Scripts\Activate.ps1
pip install -r src\backend\requirements.txt
cp src\backend\.env.example .env
# Edita .env según necesites
uvicorn src.backend.main:app --reload
```

## Pruebas

```bash
pytest -q
```
