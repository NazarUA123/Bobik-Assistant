# Auditoría previa — 31 diciembre 2026

Inspeccionados inventario completo de fuentes, README principal y backend, documentación web, configuración, persistencia, proveedores, voz, cliente Home Assistant, pruebas y scripts. La documentación histórica no constituye evidencia de funcionamiento.

## Protección
El repositorio real es `bobik-compilar`, remoto origin NazarUA123/Bobik-Assistant. Tiene numerosos cambios previos, incluidos src, Android, voz, scripts y documentación. No se ha hecho checkout, limpieza, commit ni push. La reconstrucción se aisla en server2; no modifica recursos audiovisuales ni el backend anterior. No hay AGENTS.md encontrado en el árbol consultado.

## Hallazgos
- Backend anterior: FastAPI 0.110, archivo main monolítico, SSE con adaptadores HTTP síncronos en threadpool. Cancelar la conexión no garantiza cerrar una petición bloqueada. Sin catálogo de conversaciones ni renombrado.
- Configuración anterior: claves ofuscadas con XOR fijo en JSON, no cifradas. CORS comodín con credenciales. Hay endpoints de herramientas y Home Assistant sin una capa de autorización adecuada para exposición remota.
- SQLite anterior: src/bo_bik.db y data/database/bobik_voice.db detectados. Apertura global, cursor compartido entre hilos, sin migraciones versionadas. No se modifica ni migra destructivamente ninguna base.
- Proveedores implementados: Ollama, OpenAI compatible, NVIDIA NIM y Anthropic. Gemini y Groq no tienen adaptador propio. Pruebas reales de APIs externas requieren credenciales que no se han solicitado ni leído.
- Frontend anterior: React/Vite JavaScript, no TypeScript. Tres pruebas Node aprobadas. Build intentado: error Access is denied al resolver vite.config.js desde esbuild en esta sesión.
- Voz: STT existente Vosk, no Whisper. Piper usa argumentos y búsqueda de ejecutable sin validar instalación funcional. WakeWord llama un comando openWakeWord detect y busca un pickle; no demuestra detección BOBIK. No hay modelos onnx/tflite de voz en el repositorio inventariado.
- Modelo gpt-oss:20b no verificado: Ollama HTTP 127.0.0.1:11434 no responde. ollama list falla intentando escribir sus logs fuera del workspace. No se han descargado modelos.
- Python por PATH y .venv anterior no ejecutables en la sesión (alias Store / intérprete inaccesible). Python alternativo uv 3.12.11 ejecutable, sin FastAPI, pytest ni dependencias de audio. Node 24.14.1, npm.cmd 11.11.0. npm.ps1 bloqueado por ExecutionPolicy.
- netstat no muestra listeners en 3000, 8000, 8001, 11434 en el momento de la consulta. Debe repetirse al arrancar; no se terminarán procesos ajenos.

## Pruebas iniciales ejecutadas
- npm.cmd test en src/frontend: 3/3 pasan.
- npm.cmd run build en src/frontend: falla por permisos esbuild.
- .venv/Scripts/python.exe --version: falla al crear proceso Python Store.
- Python uv -m pytest src/backend/tests -q: no se puede ejecutar, falta pytest.
- Consulta HTTP Ollama: no disponible. Endpoints backend anterior no comprobables hasta disponer de runtime/dependencias.

## Decisión
Implementación aditiva en server2 con datos y dependencias propios, DPAPI por usuario, solo loopback, HTTP streaming SSE y cancelación asíncrona; voz local opcional con errores explícitos y sin descarga automática. Se reutiliza una copia exacta de la cara HTML original. La activación BOBIK no se declarará disponible sin un modelo entrenado real o una alternativa local comprobable. Android remoto permanece desactivado.
