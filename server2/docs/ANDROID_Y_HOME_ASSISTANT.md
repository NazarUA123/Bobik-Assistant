# Preparación Android y Home Assistant

## Android: trabajo pendiente real

Esta entrega no implementa escucha Android en segundo plano. La web móvil responsive funciona mientras está abierta; no se presenta como sustituto de un servicio Android.

El cliente nativo necesita:

1. Servicio de primer plano de tipo microphone, permiso RECORD_AUDIO y notificación persistente, respetando restricciones de inicio y batería de la versión Android. No se garantiza escucha permanente en todos los fabricantes.
2. Detector BOBIK local compatible con el dispositivo, entrenado y evaluado con hablantes españoles y ruido. Cuantificar falsas activaciones, latencia y consumo en el móvil real antes de habilitarlo por defecto.
3. Buffer circular efímero local; tras activación, capturar solo el comando. Desactivado implica liberar el micrófono. No transmitir audio continuo.
4. Emparejamiento desde el PC con código de un solo uso, dispositivo identificado y sesión revocable. La tabla devices registra revocación; sessions permite futuro control persistente. Las cookies locales actuales no autentican dispositivos remotos.
5. HTTPS/WSS mediante red privada o VPN y certificado confiable. Ningún cambio a 0.0.0.0 hasta implementar y comprobar autenticación, TLS, límites, permisos y revocación.
6. Cliente que envíe audio finito a /api/audio/stt y texto al contrato SSE de chat, reciba voz y recupere historial tras desconexión. Reintentos deben evitar duplicar mensajes y acciones.

La API de audio ya procesa audio local y el motor usa identificadores de conversación/mensaje/solicitud. Todavía falta el contrato remoto de emparejamiento y autorización: permanece bloqueado a nivel de middleware y binding.

## Home Assistant

backend/home_assistant.py es un adaptador separado sin endpoints públicos ni enlace de ejecución con el LLM. Puede consultar estados por HTTPS usando token recuperado del SecretStore.

Las acciones permitidas preparan un intento con identificador aleatorio de un solo uso y caducidad de sesenta segundos. Su confirmación ejecuta únicamente el intento preparado; no acepta un comando nuevo generado por el modelo. Solo se permiten light.turn_on/off, scene.turn_on y automation.trigger, con coincidencia de dominio y entidad. Todas requieren confirmación explícita del futuro controlador autorizado y quedan auditadas. Cerraduras, comandos del sistema y servicios arbitrarios están fuera de la lista.

Antes de conectar una instalación real faltan pantalla de configuración, emisión de confirmación desde sesión autorizada, permisos mínimos/allowlist por entidad y pruebas con el Home Assistant del usuario. Sus tokens deben guardarse con el mismo almacén DPAPI bajo home_assistant, nunca en SQLite.

No se ha conectado a ningún Home Assistant ni ejecutado acciones físicas. No se expone Home Assistant a Internet. Las tablas y el adaptador preparan la integración; no equivalen a una integración terminada.
