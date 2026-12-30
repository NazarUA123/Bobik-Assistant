# BOBIK

Asistente de IA local construido con FastAPI y React/Vite. Funciona en Windows 10 y Linux.

## Estructura

```
BOBIK/
├── src/backend/      # API FastAPI + proveedores de IA
├── src/frontend/     # React + Vite
├── scripts/          # Instalación y arranque
├── docs/PORTABILITY/ # Documentación de despliegue
└── .opencode/skills/ # Skills de OpenCode
```

## Instalación rápida (Windows 10)

```powershell
# Clonar
git clone https://github.com/NazarUA123/Bobik-Assistant.git
cd Bobik-Assistant

# Instalar dependencias
scripts/install.ps1

# Ejecutar
scripts/start.ps1
```

Luego abre `http://localhost:3000` en tu navegador.

## Endpoints principales

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/api/health` | GET | Estado del servicio |
| `/api/setup` | GET | Estado de configuración |
| `/api/setup/save` | POST | Guardar configuración |
| `/api/providers` | GET/POST | Listar/agregar proveedores de IA |
| `/api/chat` | POST | Conversación por streaming (SSE) |
| `/api/chat/reset` | POST | Reiniciar conversación |
| `/api/chat/history` | GET | Historial de una sesión |
| `/api/memory/{key}` | GET/POST/DELETE | Memoria persistente clave-valor |
| `/api/system/diagnostic` | GET | Diagnóstico del sistema |
| `/api/tools` | GET | Herramientas del sistema |
| `/api/tools/{name}/execute` | POST | Ejecutar herramienta |
| `/api/nim/models` | POST | Listar modelos de NVIDIA NIM |
| `/api/nim/test` | POST | Probar inferencia de NVIDIA NIM |

## Requisitos

- Python 3.11+
- Node.js 18+
- Ollama o una clave de API de NVIDIA NIM (opcional)

---

**Nota:** Este README es un resumen. Consulta `BOBIK_CONTINUITY.md` para información de desarrollo continuo.