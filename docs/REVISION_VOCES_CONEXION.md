# Revisión: voces españolas y conexión móvil

## Aplicado en este PC

- Sharvard medium `es_ES`, hablante femenina F=1, seleccionada y persistida. CarlFM medium descargada como alternativa; DaveFX medium conservada. Recursos anteriores conservados.
- Perfil `server2/data/default-profile.local.json` actualizado sin credenciales. Copia anterior `default-profile-before-spain.local.json`. NVIDIA NIM conserva el modelo, la credencial protegida y sus parámetros actuales (máximo observado: 1024 tokens); esta revisión no cambia los parámetros del proveedor. El prompt de asistente de voz sigue pidiendo respuestas breves.
- Selección de hablante Piper en Ajustes. El backend consulta el mapa oficial del modelo, lo utiliza al sintetizar y rechaza un hablante inexistente antes de guardar.
- Inicio WiFi recordado para `https://192.168.0.42:9443`, certificado y emparejamiento existentes. Solo la pasarela móvil usa la IP privada; backend 127.0.0.1:8000 y web localhost:3000. Sin cambios de firewall ni router.
- `start.ps1` supervisa USB autorizado, restaura la redirección si falta y conserva conflictos. Fija un único móvil y no cambia a otro silenciosamente. El cierre del lanzador incluye los intérpretes Python hijos que Windows puede crear.
- Android: reintentos 1–30 segundos y comprobación de salud en reposo cada 15 segundos. Mantiene WiFi/USB seleccionado. No reenvía turnos fallidos ni inicia micrófono. Protecciones frente a trabajadores de conexiones antiguas.

## Archivos principales

`server2/backend/audio.py`, `schemas.py`, `main.py`; `server2/frontend/src/App.tsx`; `server2/scripts/download_models.py`, `mobile-startup.ps1`; `server2/start.ps1`, `start-remote.ps1`; ambos envoltorios `start.ps1`; `scripts/mobile-usb.ps1`, `connect-mobile-usb.ps1`; Android `Server2Client.kt`, `MainActivity.kt`, `strings.xml`; pruebas `test_piper_speakers.py`, `test_server.py`, `browser.test.mjs`; documentación de voces y móvil. Modelos, fichas, muestras y perfiles locales excluidos de Git. No se han hecho commits ni pushes.

## Ejecutado

- Backend: **46 pruebas aprobadas**, incluidas DPAPI, configuración, chat, pasarela, calibración y hablantes Piper.
- Frontend: compilación TypeScript/Vite correcta y **10 pruebas aprobadas** sobre la compilación actual; selección femenina y restablecimiento de hablante al cambiar de voz incluidos.
- Síntesis Piper real con Sharvard F=1, CarlFM y DaveFX; WAV API Sharvard correcto. Mediciones en `data/voice-previews/REPORT.json`.
- Android: `assembleDebug lintDebug` correctos; 0 errores, 12 avisos. APK `android/app/build/outputs/apk/debug/app-debug.apk`, SHA256 `77d516955442af6f86e17a5f01cd5bef38786c70eec68ab291186e05d4332b74`.
- Prueba de arranque `start.ps1 -SmokeTest -NoBrowser` correcta. Tras cerrar no quedaron listeners de la prueba en 3000, 8000, 9443. Posteriormente se dejó arrancado el servidor.
- HTTPS real: certificado verificado y respuesta 401 al faltar token. Configuración persistente de voz recuperada por una nueva instancia del backend.
- Antes de esta APK se confirmó conexión del ZTE Blade A452 real tanto por USB como por WiFi TLS.

## Pendiente físico

ADB dejó de detectar el teléfono justo antes de instalar la APK con reintentos. El intento de instalación devolvió dispositivo no encontrado. La APK previa conserva emparejamiento WiFi. Falta instalar la nueva sin borrar datos y probar interrupción/recuperación en el teléfono. No se atribuye esa prueba a la compilación ni a la conexión WiFi comprobada anteriormente.

No se ha probado en esta revisión una conversación completa con micrófono, ni calidad subjetiva de las voces. openWakeWord en PC sigue siendo experimental y requiere muestras humanas; Android todavía no tiene servicio de wake word en segundo plano. El cambio no añade control de Home Assistant ni ejecuta órdenes al coche.

## Uso

Ejecuta el `start.ps1` de la carpeta BOBIK CAR y abre `http://localhost:3000`. El móvil emparejado usa la dirección HTTPS recordada cuando WiFi está seleccionado. Para USB, desmarca WiFi y guarda en la app; el lanzador mantiene la redirección mientras funciona. Si cambia la IP privada del PC, actualiza explícitamente certificado, dirección y emparejamiento según [MOBILE_CONNECTION.md](MOBILE_CONNECTION.md).
