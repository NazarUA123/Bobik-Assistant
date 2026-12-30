# BOBIK - Despliegue

## Windows 10/11

```powershell
# Clonar repositorio
git clone https://github.com/NazarUA123/Bobik-Assistant.git
cd Bobik-Assistant

# Instalar dependencias
scripts/install.ps1

# Ejecutar backend y frontend
scripts/start.ps1
```

Abre `http://localhost:3000`.

## Linux

```bash
# Clonar repositorio
git clone https://github.com/NazarUA123/Bobik-Assistant.git
cd Bobik-Assistant

# Instalar dependencias
scripts/install.sh

# Ejecutar
scripts/start.sh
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
