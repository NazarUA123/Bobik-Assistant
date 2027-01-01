# Contrato HTTP de BOBIK 2

La API real y los esquemas están también en http://127.0.0.1:8000/docs. Se utiliza SSE para texto y HTTP para fragmentos de audio: no hay WebSockets ficticios ni un segundo protocolo de streaming.

## Sesión local

GET /api/health es público y consulta SQLite. GET /api/session abre o renueva una sesión local; devuelve cookie bobik_session HttpOnly, SameSite Strict, máximo doce horas. DELETE /api/session revoca la sesión actual. Reiniciar revoca todas.

El resto de /api exige cookie. La web utiliza el proxy /api del puerto 3000, por lo que no necesita CORS. Host, origen y cliente se limitan al PC. Sesión ausente: 401 session_required; origen no autorizado o acceso remoto: 403. JSON inválido: 422 con ubicación de campos y sin reflejar el cuerpo sensible.

## Configuración

| Método | Ruta | Resultado |
|---|---|---|
| GET | /api/setup/status | Proveedor seleccionado, has_key, estado, voz y remoto desactivado |
| GET | /api/settings | Configuración sin claves ni blobs cifrados |
| PUT | /api/settings | Valida, protege credenciales, persiste y comprueba proveedores habilitados |
| POST | /api/settings/provider/test | Descubrimiento/autorización de catálogo; no gasta tokens de generación |
| POST | /api/settings/provider/models | Mismo contrato de descubrimiento; lista real o catálogo marcado sin disponibilidad |

Settings: selected_provider, selection (manual/auto), routes por tarea, providers. Proveedor: id (ollama/gemini/openai/groq/nvidia), enabled, base_url, model, temperature (null para omitir), max_tokens, reasoning (none/low/medium/high), timeout. api_key es opcional, solo escritura; vacía/ausente conserva la anterior. clear_key=true la elimina. El GET añade has_key y status; esos campos informativos se eliminan antes del PUT.

Errores de DPAPI al guardar devuelven 503, sin fallback. Validación remota fallida no borra la configuración guardada; actualiza su estado. Una comprobación válida del catálogo no garantiza inferencia autorizada para cualquier modelo.

Estados: pending, valid, rejected, not_configured, unavailable, model_unavailable, credential_unavailable, quota y provider_error. La interfaz los traduce a español. La recuperación de credenciales y la validación local se realizan al arrancar; la comprobación de red se ejecuta en segundo plano.

## Conversaciones y SSE

| Método | Ruta | Resultado |
|---|---|---|
| GET | /api/chat/history | Lista de conversaciones |
| GET | /api/chat/history?conversation_id=UUID | Mensajes persistidos |
| POST | /api/chat | Streaming SSE |
| PATCH | /api/chat/UUID | Renombrar con objeto title |
| DELETE | /api/chat/UUID | Elimina conversación y mensajes; UI pide confirmación |
| POST | /api/chat/requests/UUID/cancel | Señala cancelación y cierra petición HTTP del proveedor |

POST /api/chat recibe message, conversation_id opcional, task (auto/conversation/coding/reasoning/local), retry opcional. Auto detecta programación y razonamiento mediante reglas locales sencillas; se puede corregir desde el selector. La selección automática de modelos aplica la asignación elegida por el usuario dentro del proveedor; no estima el precio ni compra capacidad automáticamente. La tarea local selecciona explícitamente Ollama; el detector no cambia de proveedor.

Cada evento SSE contiene type, request_id, conversation_id, message_id y sequence. Tipos: start (modelo/proveedor), delta (texto), done, cancelled, error (código y mensaje saneado). El identificador SSE combina request_id y sequence.

Al cortar la conexión se cierra el iterador asíncrono y la conexión HTTP del proveedor. Los estados complete, cancelled, interrupted y error se guardan junto al texto parcial. Un cierre abrupto del proceso convierte generating a interrupted en el siguiente inicio. La reconexión recupera el historial; no repite automáticamente una generación ni implementa replay de Last-Event-ID.

Hasta cuatro generaciones simultáneas, una por conversación. La concurrencia duplicada y eliminar una conversación generando devuelven 409. Conversación inexistente: 404. Proveedor sin modelo: 422; no configurado/no disponible: 503. Tras iniciar SSE, los errores se transmiten mediante evento error.

## Audio y voz

| Método | Ruta | Resultado |
|---|---|---|
| POST | /api/audio/stt | Cuerpo binario WAV/WebM/Ogg, hasta 8 MB; texto, idioma y segmentos |
| POST | /api/audio/tts | JSON text, hasta 5000 caracteres; audio/wav completo |
| GET | /api/audio/devices | Entradas reales del PC y default_input |
| GET | /api/voice/status | Dependencias/modelos, estado, preferencias y activación PC |
| PUT | /api/voice/settings | Guarda preferencias; detener activación antes de cambiarlas |
| POST | /api/voice/wakeword/start | Prevalida entrada 16 kHz y activa escucha PC |
| POST | /api/voice/wakeword/stop | Detiene escucha y libera entrada |
| GET | /api/system/status | Versión, solicitudes activas, audio y remoto desactivado |

Piper y Whisper se ejecutan fuera del event loop, con locks independientes para modelos. No se declara streaming de Piper. Cancelar una subida del navegador cierra la solicitud; un cálculo STT ya enviado a CPU puede terminar en segundo plano y se descarta su resultado. El navegador limita cada grabación a treinta segundos.

Faltan modelo/dependencias/dispositivo: 503; audio vacío o inválido: 422; supera 8 MB: 413. Preferencias: tts_enabled, voice, speed, volume, language, input_device, wake_engine, sensitivity.

No hay endpoints ejecutables de Home Assistant o herramientas. Sus adaptadores no se conectan al modelo. Las tablas devices/sessions son preparación de esquema, no una implementación de emparejamiento Android.
