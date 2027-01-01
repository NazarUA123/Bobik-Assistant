# BOBIK web · Despliegue

Documento de la aplicación histórica; interpreta sus rutas de código desde `legacy/` y consulta el [mapa del legado](../../legacy/README.md). Para usar el ZTE con el antiguo panel de voz, sigue la [guía Nightly](../historico/INICIO_RAPIDO_WINDOWS.md). Para la instalación actual consulta [la guía del portátil](../LAPTOP_QUICKSTART.md).

## Windows 10/11

```powershell
# Instalar dependencias
scripts/install.ps1

# Backend 8001
scripts/start.ps1
# Interfaz 3000 desde una segunda consola
npm.cmd --prefix legacy/src/frontend run dev
```

Abre `http://127.0.0.1:3000`.

## Linux

```bash
# Instalar dependencias
bash scripts/install.sh

# Ejecutar
bash scripts/start.sh
# En otra terminal
npm --prefix legacy/src/frontend run dev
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
