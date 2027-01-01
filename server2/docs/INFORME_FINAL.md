# Entrega de BOBIK Server 2.0

## Resultado y límite de la entrega

Hay una aplicación ejecutable, con frontend compilado, backend modular, historial persistente, configuración, chat SSE y voz local con modelos reales. El arranque conjunto y la interfaz se han ejecutado. Actualización del 31/12/2026: DPAPI pasa las pruebas bajo el perfil habitual de Windows; el servidor en ejecución informa de una credencial Gemini almacenada y estado válido. Sigue pendiente la aceptación completa con micrófono e inferencia real. La revisión posterior de Android y las pruebas actualizadas están en [REVISION_ANDROID_Y_PRUEBAS.md](../../docs/REVISION_ANDROID_Y_PRUEBAS.md).

La reconstrucción está aislada en server2 para conservar el trabajo previo. No se han hecho commits, pushes, checkouts destructivos ni cambios de archivos audiovisuales. La copia del gato original coincide en SHA-256 con android/app/src/main/assets/cara_combinada.html.

## Arquitectura implementada

- React 18, TypeScript, Vite 6, Markdown/GFM, iconos Lucide y CSS responsive con reducción de movimiento.
- FastAPI con esquemas Pydantic, sesiones locales y comprobación de origen, host y dirección cliente.
- Adaptadores asíncronos independientes de la conversación: Ollama, OpenAI compatible y Gemini por su endpoint OpenAI compatible; Groq y NVIDIA NIM utilizan adaptadores compatibles registrados por separado.
- SQLite con esquema versionado, claves foráneas, WAL, conexiones por operación y tablas separadas para conversaciones, mensajes, configuración, preferencias, proveedores, memoria, dispositivos, sesiones, acciones y metadatos de audio.
- Credenciales fuera de SQLite mediante interfaz SecretStore y DPAPI CurrentUser. No hay cifrado casero, clave fija ni fallback a texto plano. La futura adaptación Linux está definida por la interfaz; no se ha implementado Secret Service.
- Conversación SSE con identificadores, cancelación de la conexión HTTP del proveedor, estados parciales y recuperación del historial tras desconexión. La reconexión no duplica ni reanuda automáticamente la inferencia.
- Whisper CPU int8 y Piper fuera del event loop, con exclusión por modelo. La activación PC tiene una ruta alternativa Whisper y una ruta opcional para detector BOBIK openWakeWord.
- Adaptador Home Assistant sin endpoints ejecutables ni conexión al LLM; acciones con lista permitida, intento pendiente, caducidad, confirmación de un solo uso y auditoría.

## Interfaz

Chat y Ajustes, historial, nueva conversación, renombrado, eliminación con confirmación, Markdown y código, copiar, reintentar, detener, grabar, transcribir, activar voz, seleccionar proveedor/modelo, cambiar parámetros y guardar preferencias. Indicadores de generación, grabación, error y reproducción. El gato original conserva su código y apariencia.

El modo automático detecta tareas por reglas locales sencillas y aplica modelos asignados por el usuario. No es un clasificador inteligente entrenado ni una optimización de precios en tiempo real. Permite corregir la tarea manualmente y nunca cambia de proveedor como fallback de error.

## Entorno verificado

Python ejecutable: 3.12.11 de uv. El alias python de Windows Store y el entorno virtual anterior no arrancaban en esta sesión. Node 24.14.1 y npm.cmd 11.11.0. Se creó un entorno propio en server2/.venv.

GPU confirmada por nvidia-smi: NVIDIA Quadro P1000, 4096 MiB, driver 582.41. Whisper y Piper usan CPU; no se ha supuesto compatibilidad CUDA. CPU Xeon y 32 GB proceden del contexto facilitado; la consulta CIM no devolvió datos verificables en esta sesión.

Las dos bases anteriores pasan PRAGMA quick_check: src/bo_bik.db y data/database/bobik_voice.db. No se han modificado ni importado sus historiales.

## Proveedores y modelos

| Proveedor | Implementación | Verificación real de cuenta |
|---|---|---|
| Ollama | Catálogo y generación NDJSON asíncrona | HTTP responde; catálogo vacío. Sin inferencia real |
| Gemini | Catálogo y streaming por compatibilidad OpenAI | Protocolo probado con doble de prueba; falta credencial real |
| OpenAI compatible | Catálogo y chat completions SSE | Protocolo probado con doble de prueba; falta credencial real |
| Groq | Adaptador compatible independiente en registro | Sin acceso de cuenta, cuota ni inferencia verificadas |
| NVIDIA NIM | Adaptador compatible independiente en registro | Sin acceso de cuenta, créditos ni inferencia verificadas |

No está verificado gpt-oss:20b: no aparece en la respuesta de modelos de Ollama. No se ha descargado otro LLM ni elegido automáticamente un modelo de pago. El catálogo real se obtiene desde Ajustes. Los valores de contexto, herramientas, velocidad y precio permanecen desconocidos cuando no hay fuente fiable.

## Costes y cuotas

Consulta oficial realizada durante la sesión: https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite .

La tabla Standard publicada para gemini-3.5-flash-lite indica 0.30 USD por millón de tokens de entrada y 2.50 USD por millón de salida, incluyendo razonamiento. También tiene columna Free Tier gratuita para entrada/salida donde corresponda. Esto es **cuota gratuita limitada**, no gratuidad garantizada ni disponibilidad probada para esta cuenta. El catálogo local conserva fuente y fecha de consulta; la cuenta debe confirmar sus límites.

Ollama: sin tarifa de API por token; consume recursos y electricidad locales. OpenAI compatible depende de la tarifa del servicio configurado. Las páginas consultadas de límites Groq y documentación NIM no permitieron verificar cuotas actuales: no se inventan cifras ni se presentan créditos promocionales como servicio gratuito permanente.

No se han verificado RPM, TPM, solicitudes diarias, créditos promocionales ni elegibilidad gratuita de ninguna cuenta externa. La aplicación no utiliza automáticamente servicios caros cuando no hay configuración explícita.

## Whisper y Piper

Instalados y comprobados: faster-whisper 1.2.1, CTranslate2 4.9.5, Piper 1.9.3, sounddevice 0.5.6 y PyAV 15.1.0. Se detectó y corrigió incompatibilidad de faster-whisper con PyAV 19; quedó fijado un rango compatible y versiones exactas en el lock.

Modelos descargados explícitamente una vez:

- Systran/faster-whisper-base, revisión ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66.
- rhasspy/piper-voices, es_ES-davefx-medium, revisión 8d2c956a41f53fda9e69322732b123196795ab29.

Los archivos SOURCE.json incluyen hashes. La ficha oficial de davefx declara español de España, 22.050 Hz, un hablante, calidad medium, dataset CC0 y Piper 1.5+. No se han descargado voces de procedencia desconocida.

Prueba real, con conexiones de red bloqueadas y sin micrófono: Piper generó «Hola, soy BOBIK. Esta es una prueba de voz en español. Todo funciona en este ordenador.» y Whisper recuperó el texto en español. Dos ejecuciones individuales dieron aproximadamente 1.6–1.8 segundos de síntesis y 1.8–2.3 de transcripción para 5.6–5.8 segundos de audio. Son mediciones puntuales, no garantía bajo carga.

También se probaron los endpoints TTS → WAV → STT con modelos reales y red bloqueada. El silencio no produce comando. La implementación devuelve WAV completo; no se declara streaming de Piper.

## Wake word, Android y Home Assistant

BOBIK se reconoció correctamente en voz sintetizada y se probaron límites de palabra para rechazar coincidencias como Bobikazo. La ruta PC con Whisper está implementada, libera la entrada al detener y valida el dispositivo antes de iniciar. No se ha completado la prueba de escucha con micrófono y conversación LLM reales.

PortAudio expone cinco entradas, pero la entrada predeterminada es -1 y la comprobación de entrada predeterminada falla. Hay que seleccionar un dispositivo utilizable en Ajustes. No se ha dejado escucha activa.

openWakeWord y el modelo BOBIK entrenado no están instalados ni validados. La alternativa Whisper tiene mayor consumo y latencia; no equivale a un detector dedicado con tasas de falsas activaciones medidas.

Android dispone de arquitectura y requisitos documentados, no de servicio nativo de escucha implementado. Home Assistant dispone de adaptador y pruebas negativas de autorización, no de conexión real ni control físico probado. Acceso remoto bloqueado.

## Pruebas ejecutadas

| Prueba | Resultado |
|---|---|
| Backend anterior, src/backend/tests | 32 aprobadas, con avisos de obsolescencia del código previo |
| Frontend anterior, npm test | 3 aprobadas |
| Frontend anterior, build | Aprobado al ejecutar fuera del aislamiento que impedía acceder a esbuild |
| Backend nuevo, pytest tests | 26 aprobadas, incluidas DPAPI; ejecución bajo el perfil Windows habitual |
| Frontend nuevo, npm test | 3 aprobadas: errores de configuración, UTF-8 fragmentado y desconexión SSE |
| TypeScript + Vite build | Aprobado |
| Chrome real, PC y móvil | Inicio, gato, sugerencia, Ajustes, envío de credencial al backend, recarga, responsive, sin errores JS ni almacenamiento local de claves |
| Conexión HTTP real SSE → cancelación | Aprobada; se verifica cierre del upstream de prueba y persistencia parcial |
| Whisper/Piper reales y endpoints de audio | Aprobados sin red; sin usar micrófono |
| pip check | Sin dependencias rotas |
| install.ps1 -Audio sobre entorno preparado | Aprobado; no prueba un Windows limpio |
| start.ps1 -CheckOnly y -SmokeTest | Aprobados; ambos servicios HTTP 200 y cierre de procesos propios |
| Guardado/cifrado/recuperación DPAPI reales | Aprobados al ejecutar bajo el perfil Windows habitual |
| Contrato de credencial HTTP y persistencia con almacén de prueba | Aprobado, separado de la validación del cifrado real |
| Inferencia con API externa / Ollama real | Pendiente por credencial y modelo ausentes |
| Micrófono real / activación PC completa | Pendiente |
| Android en segundo plano / Home Assistant real | No implementado / no conectado |

El fallo DPAPI inicial se reprodujo dentro del entorno aislado. La ejecución posterior bajo el perfil Windows habitual supera las pruebas reales de cifrado y recuperación. El lanzador del servidor se ejecuta en ese contexto y mantiene el uso de DPAPI CurrentUser.

## Archivos creados

En BOBIK CAR: start.ps1 e install.ps1. En bobik-compilar: start.ps1 e install.ps1, que delegan a server2.

En server2:

- Raíz: .gitignore, .env.example, README.md, install.ps1, start.ps1, requirements.txt, requirements-lock.txt, requirements-audio.txt, requirements-audio-lock.txt.
- Backend: __init__.py, audio.py, catalog.json, conversation.py, database.py, home_assistant.py, main.py, providers.py, schemas.py, security.py.
- Frontend: package.json, package-lock.json, tsconfig.json, vite.config.mjs, index.html; src/App.tsx, src/main.tsx, src/styles.css, src/services/api.ts y src/services/stream.mjs; public/bobik-original.html, copia exacta del recurso original.
- Pruebas: tests/test_server.py, tests/test_network.py, frontend/tests/stream.test.mjs, frontend/tests/browser.smoke.mjs.
- Scripts: diagnostic.py, download_models.py, research.py, test_audio_local.py.
- Documentación: docs/AUDITORIA.md, docs/API.md, docs/ANDROID_Y_HOME_ASSISTANT.md, docs/INFORME_FINAL.md.

Además se generaron entornos, paquetes, compilados, modelos, SQLite y artefactos de prueba bajo directorios excluidos de Git. Las capturas están en data/browser-check; la muestra de voz y su medición, en data/audio-selftest.wav y data/audio-selftest.json.

## Próximos pasos necesarios

1. Mantener el arranque desde la sesión habitual de Windows; DPAPI ya está comprobado en ese contexto.
2. Probar una conversación con el proveedor configurado o instalar un modelo real en Ollama. La última comprobación de disponibilidad de API es positiva; esta revisión no ha enviado una nueva petición de inferencia de pago.
3. Seleccionar micrófono del PC, guardar preferencias, probar grabación y activar BOBIK con voz real. Medir falsas activaciones y latencia.
4. Completar servicio Android y emparejamiento/TLS antes de permitir red remota. Conectar Home Assistant solo después de implementar pantalla de autorización y límites por entidad.

Arranque habitual:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1

Instalación y detalles en ../README.md. El proyecto anterior permanece disponible con sus puntos de entrada previos.
