# Revisión independiente de BOBIK Lite

Fecha: 2027-01-01. Pareja de implementación/revisión: `lite_impl` y `lite_review`. Resultado: aprobado en las comprobaciones disponibles; pendiente instalación y medición física en Linux Mint/Celeron.

## Modelos oficiales comprobados

Se consultaron mediante HTTPS verificado el catálogo `voices.json` de `rhasspy/piper-voices`, las fichas de los dos modelos y el inventario de `Systran/faster-whisper-tiny`.

| Componente | Selección Lite | Tamaño del modelo |
| --- | --- | ---: |
| Whisper | tiny multilingüe, CPU int8 | 75.538.270 bytes (`model.bin`) |
| Piper español | `es_MX-ald-x_low`, acento de México | 20.986.952 bytes |
| Piper ucraniano | `uk_UA-lada-x_low` | 20.628.813 bytes |

El catálogo consultado no ofrece low/x_low para español de España; sus opciones mínimas son medium. Los archivos auxiliares aumentan el conjunto a aproximadamente120 MB. Whisper tiny contiene `config.json`, `tokenizer.json`, `vocabulary.txt` y README; no se le exigen los auxiliares distintos del modelo base.

Los tres modelos se descargaron a una carpeta privada externa al árbol publicable y se comprobaron contra los hashes del repositorio oficial. No se descargaron voces HIGH ni un modelo de lenguaje. Hashes SHA256 de los dos ONNX:

- Español: `d8aae54aee9eafb37fb85d6da676facafca31c2d84d11acdca1a5b6dd82b1df6`.
- Ucraniano: `f8d015d3fc19ea6bd8ac3ca1fd0c0fbac5054c609599ee73799235fd2cf5c786`.

## Comprobaciones ejecutadas

- `pytest tests/test_lite.py tests/test_ukrainian_voice.py tests/test_audio_pipeline.py tests/test_browser.py -q`: **56 aprobadas** después de incorporar las rutas web locales. Cubren separación de datos/modelos, conservación de la voz normal y preferencias Lite, límites Whisper, conjunto de descargas, sesión, origen/host y mutaciones de la compra. Acciones arbitrarias rechazadas422 y cuerpo excesivo413.
- Prueba HTTP independiente con TestClient y datos temporales: `/app`, administración y asset JS devuelven200; API sin sesión401; guardado de volumen persiste al recrear la aplicación; origen externo403 y host LAN400. No se levantaron servicios ni se modificaron preferencias personales.
- Se revisó la conexión entre `WebApp` y `/api/web/session`, `/state`, `/action`: Lite instala las rutas locales bajo las comprobaciones de sesión, loopback y origen del servidor principal. El cliente recupera `/api/session` ante401 antes de repetir. El emparejamiento HTTPS del gateway mantiene su implementación separada.
- Bash simulado con rutas que contienen espacios y herramientas sustituidas: `--lite --check` y flujo de instalación con entorno Lite existente aprobados; no se solicitan dependencias wakeword/móvil; usa `.venv-lite` y descarga `--lite`. Error pip17 propagado y combinación `--lite --full` rechazada. No fue una instalación real. La rama de creación de entorno no se acredita con esta simulación.
- Síntesis real mediante `Audio(..., lite=True)` de frases propias en ambos idiomas: WAV válidos, 22.050Hz español y16.000Hz ucraniano; una sola voz permanece en caché al cambiar de idioma. ONNX usa un hilo interno y uno entre operaciones. No se reprodujo audio por altavoces.
- Transcripción real de esos WAV con tiny multilingüe int8, dos hilos, un worker y beam1: ejecución correcta y detección `es`/`uk` correcta, **texto impreciso** en ambos ejemplos. Esto valida la ruta de inferencia, no la exactitud. Ucraniano produjo avisos por el fonema combinante U+032A ausente en su mapa; siguió generando WAV. No se oculta esta limitación de calidad.

## Aislamiento y límites

La revisión detectó que heredar `BOBIK2_DATA_DIR` podía dirigir Lite hacia datos normales; se corrigió usando exclusivamente `BOBIK2_LITE_DATA_DIR` para la alternativa Lite. Datos, modelos y entorno son separados; no se migra automáticamente ninguna preferencia. No hay descarga en inferencia ni precarga Piper al inicio Lite. El lanzador usa un proceso Python, sin Vite/Node residente, y escucha solo en127.0.0.1:8000.

La instalación Linux nueva sigue sin adaptador Secret Service para credenciales: DPAPI no se sustituye ni se debilita. Google Calendar y proveedores con clave conservan esa limitación; cualquier migración portable adicional tiene su propio alcance y revisión. No se instalaron dependencias globales ni se reiniciaron servicios.

Queda probar la instalación limpia, compatibilidad de CPU, micrófono y altavoces, exactitud de voz, latencia, RAM y almacenamiento reales en el Chromebook con Linux Mint. La recomendación4 GB/64 GB es un objetivo del perfil, no un resultado de benchmark. El registro central de esta tarea lo consolida el agente principal en WORKLOG/NEXT_STEPS/PROJECT_STATE.
