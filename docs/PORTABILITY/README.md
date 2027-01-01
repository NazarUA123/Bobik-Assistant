# BOBIK web · Despliegue

Ejecuta los comandos en una copia de trabajo preparada. Para usar el ZTE con el panel de voz, sigue la [guía Nightly](../../INICIO_RAPIDO_WINDOWS.md).

## Windows 10/11

```powershell
# Instalar dependencias
scripts/install.ps1

# Backend 8001
scripts/start.ps1
# Interfaz 3000 desde una segunda consola
npm.cmd --prefix src/frontend run dev
```

Abre `http://127.0.0.1:3000`.

## Linux

```bash
# Instalar dependencias
bash scripts/install.sh

# Ejecutar
bash scripts/start.sh
# En otra terminal
npm --prefix src/frontend run dev
```

## Requisitos

- Python 3.11+
- Node.js 18+
- Ollama o clave de API de NVIDIA NIM (opcional)

## Estructura de scripts

| Script | Descripción |
|--------|-------------|
| `scripts/install.ps1` | Instalación Windows |
| `scripts/install.sh` | Instalación Linux |
| `scripts/start.ps1` | Inicio Windows |
| `scripts/start.sh` | Inicio Linux |

## Características por sistema

| Característica | Windows | Linux |
|---------------|---------|-------|
| Backend FastAPI | ✅ | ✅ |
| Frontend React/Vite | ✅ | ✅ |
| Ollama | ✅ | ✅ |
| NVIDIA NIM | ✅ | ✅ |
| Voz (opcional) | ✅ | ✅ |
| Instalador automático | ✅ | ✅ |

---

**Nota:** Los módulos de voz (Vosk, Piper, openWakeWord) requieren binarios externos que no están incluidos en el repositorio.
