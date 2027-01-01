# BOBIK Server 2.0

Aplicación independiente en este repositorio. No sustituye los servidores Nightly/Android/vehículo ni modifica el proyecto audiovisual. Frontend React + TypeScript + Vite, backend FastAPI, SQLite y voz local. No hay commits ni pushes de esta reconstrucción.

Actualización del 31/12/2026: [manos libres móvil](../docs/MANOS_LIBRES_MOVIL.md) integrado en Android 2.6.0-handsfree (17), con activación BOBIK y STT/TTS del PC. Prueba HTTP completa aprobada, 127 pruebas backend y APK compilada con lint sin errores. Instalación y validación física pendientes: ADB no detecta el ZTE. Usa la guía enlazada para el alcance, los resultados y las instrucciones vigentes; las notas de la reconstrucción inicial siguientes se han conservado como contexto.

## Arranque en este PC

Desde la carpeta **BOBIK CAR** o **bobik-compilar**:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1

Abre automáticamente http://localhost:3000. Backend: http://127.0.0.1:8000. Mantén la consola abierta; Ctrl+C cierra los procesos de BOBIK. Bypass solo se aplica a esa ejecución: no cambia la política de Windows.

Los entornos y los modelos de audio ya están preparados en este PC. El inicio no reinstala dependencias ni descarga modelos. Si un puerto está ocupado, se informa y no se cierra el proceso ajeno.

Para comprobar sin iniciar: start.ps1 -CheckOnly. Para iniciar, verificar y cerrar automáticamente: start.ps1 -SmokeTest -NoBrowser.

## Instalación nueva

Python 3.11–3.13 y Node 20.19+, 22.12+ o 24. Instala desde el directorio raíz:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Audio

También acepta -Python RUTA_COMPLETA_AL_PYTHON. Crea exclusivamente server2/.venv, instala versiones verificadas desde requirements-lock.txt y requirements-audio-lock.txt, y construye el frontend con npm ci. No instala Python, Node ni Ollama globalmente.

Modelos de voz, descargados explícitamente una vez desde server2:

    .\.venv\Scripts\python.exe scripts\download_models.py --whisper --piper

Voces ucranianas alternativas oficiales (Tetiana HIGH, Mykyta HIGH y Lada MEDIUM):

    .\.venv\Scripts\python.exe scripts\download_models.py --piper-ukrainian-voices

En Ajustes → Voz local elige las voces española y ucraniana por separado y pulsa **Guardar voz**. Los botones de prueba reproducen las selecciones guardadas sin cambiar el idioma.

Origen: Systran/faster-whisper-base y rhasspy/piper-voices/es/es_ES/davefx/medium. Los SOURCE.json de models registran revisión y SHA-256. No se carga código remoto de modelos. El descargador no sobrescribe un modelo existente con hash diferente.

## Primera conversación

1. Entra en Ajustes.
2. Elige proveedor y habilítalo.
3. Para API externa introduce la clave; para Ollama no hace falta.
4. Pulsa Comprobar y listar. Selecciona un modelo disponible o introduce su identificador.
5. Guarda y vuelve al chat.

La selección automática aplica los modelos que asignes a conversación, código y razonamiento. El detector de tarea usa reglas locales simples en español, corregibles con el selector del chat. No usa otra API para clasificar ni cambia de proveedor al fallar.

En esta sesión Ollama responde con catálogo vacío. No está verificado gpt-oss:20b ni se ha descargado un LLM nuevo. Para usarlo, instala un modelo en tu instancia normal de Ollama, vuelve a descubrir modelos y selecciónalo. La aplicación funciona sin proveedor externo, pero necesita un modelo local instalado para generar texto.

DPAPI no está accesible desde el contexto restringido (Windows 2); las dos pruebas reales pasaron después con el perfil normal de Windows. Ejecuta start.ps1 desde esa sesión habitual. Si DPAPI falla, la aplicación rechaza guardar la credencial; nunca usa texto plano ni XOR. El proveedor NVIDIA ya configurado respondió correctamente en la prueba HTTP de voz.

## Voz

Whisper base se ejecuta en CPU int8, cuatro hilos. Piper usa la voz guardada; la selección funcional actual es es_ES-sharvard-medium, hablante 1. El botón de micrófono de la web graba como máximo 30 segundos y añade la transcripción al campo de texto. El modo Android manos libres tiene su captura propia acotada a 15 segundos y envía el comando reconocido al chat.

En Ajustes activa las respuestas habladas, elige voz, volumen y velocidad y pulsa Guardar voz. Probar voz usa los ajustes guardados. Piper devuelve WAV completo; esta implementación no afirma streaming de audio.

La activación PC se enciende explícitamente en Ajustes. Primero detecta y selecciona un micrófono compatible con PCM mono de 16 kHz. En esta sesión PortAudio indica entrada predeterminada -1: no hay micrófono predeterminado utilizable.

El motor predeterminado de activación transcribe ventanas de tres segundos con Whisper, busca la palabra BOBIK y, si falta comando después de ella, captura hasta siete segundos más. Es una alternativa local de mayor latencia/consumo que un detector dedicado. Al detener, libera el micrófono incluso si termina una transcripción ya iniciada.

openWakeWord y sus características están instalados. Existe el candidato humano `models/wakeword/bobik_user_candidate.onnx`, entrenado previamente con 20 positivas y 20 negativas. La detección móvil utiliza ese archivo con umbral mínimo 0,95 y alineación compatible con el entrenamiento. El modo de micrófono PC tiene su selección separada y permanece detenido. Faltan pruebas independientes de fiabilidad.

Cuando el modo PC dispone de micrófono y proveedor configurados, ejecuta captura → Whisper → motor de conversación → Piper → salida de audio del PC. Puede operar sin pestaña abierta. La prueba con micrófono real y el recorrido completo con LLM quedan pendientes; el reconocimiento de BOBIK sobre voz sintetizada sí se ha comprobado.

## Seguridad y datos

- Credenciales en archivos DPAPI CurrentUser dentro de data/secrets; nunca en SQLite ni en almacenamiento del navegador. DPAPI protege por usuario de Windows: no aísla frente a otros procesos ya autorizados bajo ese mismo usuario.
- Historial, preferencias, configuración no secreta y auditoría en data/bobik.db. Las bases antiguas permanecen intactas; no se importa automáticamente su historial.
- Memoria separada en una tabla propia, sin inyección automática en prompts en esta versión.
- Sesiones locales HttpOnly, SameSite=Strict, doce horas; reiniciar revoca todas. Hay comprobaciones de origen, host y cliente loopback.
- Backend en 127.0.0.1 por defecto. La pasarela móvil autorizada ofrece HTTPS en una IP privada concreta, token revocable y lista acotada de rutas. No habilita ajustes remotos ni ejecución de herramientas del modelo.
- Las grabaciones se procesan en memoria, no se conservan como archivos de usuario. El texto transcrito solo se envía al proveedor elegido cuando lo envías o activas el recorrido PC. Una API externa recibe los mensajes de chat; Whisper y Piper no la utilizan.
- data, models, entornos virtuales y compilados están excluidos de Git. Para copia de seguridad conserva data y el mismo perfil Windows; DPAPI no es una exportación portable de credenciales.

## Arquitectura y pruebas

backend/security.py, database.py, schemas.py, providers.py, conversation.py, audio.py y home_assistant.py mantienen separadas las responsabilidades. main.py conecta servicios y contratos HTTP. frontend/src contiene cliente API, lector SSE, componentes y estilos.

Consulta [auditoría](docs/AUDITORIA.md), [API](docs/API.md), [Android y Home Assistant](docs/ANDROID_Y_HOME_ASSISTANT.md) e [informe de entrega](docs/INFORME_FINAL.md).

Desde server2:

    .\.venv\Scripts\python.exe -m pytest tests -q -rs
    .\.venv\Scripts\python.exe scripts\test_audio_local.py

Desde server2/frontend:

    npm.cmd test
    npm.cmd run build
    node tests/browser.smoke.mjs

La última prueba necesita BOBIK iniciado y Chrome instalado; BOBIK_CHROME permite indicar otro ejecutable compatible. No declares aprobadas las pruebas DPAPI que aparecen omitidas.
