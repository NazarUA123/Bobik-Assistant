# BOBIK manos libres: móvil con voz del PC

**Nueva APK 2.8.0-live (19):** añade Live de seguimiento (8 segundos después de responder), modo automático, tiempo real de Móstoles, avisos persistentes y volumen multimedia por voz. [Uso y estado de instalación de la revisión actual](ASISTENTE_LIVE.md). Las cifras de instalación y verificación de 2.7 que aparecen más abajo son históricas.

Desde Android **2.6.0-handsfree (17)** está integrado el recorrido: micrófono del móvil → activación BOBIK en el PC → Whisper local → proveedor de chat configurado → Piper local → altavoz del móvil → volver a escuchar. La versión actual **2.7.0-controls (18)** añade **Vol + para escuchar sin decir BOBIK** y **Vol − para cancelar**, con feedback visual y volumen Android bloqueado dentro de la app. Funciona con BOBIK abierto en primer plano, por USB o por la conexión WiFi HTTPS ya emparejada. [Controles y validación actual](CONTROLES_ANDROID.md).

## Usarlo

1. Inicia Server 2 en el PC. Conserva el proveedor y la voz seleccionados. En Android usa Server 2, con USB conectado o la configuración WiFi HTTPS existente.
2. Instala `android/app/build/outputs/apk/debug/app-debug.apk` conservando los datos. Desde la raíz del repositorio, `scripts/install_hands_free.ps1` instala y verifica esa APK en el ZTE conectado por USB. No desinstales la app.
3. Abre BOBIK. Pulsa **Atrás** para abrir el menú y elige **Activar manos libres · di BOBIK**. Esta acción habilita el micrófono y las respuestas habladas. Autoriza el micrófono si Android lo pide. También está en los ajustes ocultos: diez toques → Voz → Manos libres → Guardar.
4. Espera a **Mic activo · di BOBIK**. Di **BOBIK una vez**, espera a **Escuchando** y haz tu pregunta. Deja de hablar para terminar el turno. La cara pasa por escuchar, transcribir, pensar y hablar.
5. En 2.8, después de la respuesta Live espera ocho segundos para que inicies otra frase; si hay silencio, vuelve a escuchar la activación. Con Live apagado vuelve directamente a ella. Para detenerlo, abre el menú con Atrás y elige **Desactivar manos libres**. Al salir de la actividad o apagar la pantalla se cierra el micrófono. Al volver a BOBIK se recupera la preferencia guardada.

El modelo actual está preparado para una palabra aislada: deja una pausa después de BOBIK y espera el indicador. No se garantiza la activación dentro de una frase continua o entre otras voces. Los botones Grabar, Terminar, Detener y Enviar de Conversar siguen disponibles.

## Comportamiento

- Hay un único propietario del micrófono, compartido con la grabación manual y la calibración. Abrir la calibración suspende manos libres; cerrarla permite reanudarlo.
- Mientras espera BOBIK, envía ventanas WAV PCM16 mono de 3,2 s a 16 kHz al PC, aproximadamente cada 640 ms. Mantiene una sola detección en vuelo y descarta resultados de sesiones anteriores. Las ventanas no se guardan en disco ni se envían al proveedor de chat.
- El PC alinea la palabra con el preprocesamiento del entrenamiento, ignora silencio y transitorios, y puntúa las ventanas de características usadas al entrenar. Utiliza el candidato existente con umbral mínimo 0,95. No se entrenó de nuevo ni se activó el micrófono del PC.
- La detección devuelve el final de la palabra. Android conserva el audio posterior, incluido lo hablado durante la petición de detección. Whisper transcribe el comando sin exigir que repita el nombre BOBIK; su VAD puede omitir esa palabra aislada.
- Una activación sin comando reconocido no llama al chat. El comando reconocido sí se envía al proveedor configurado en el PC. La detección y STT/TTS son locales.
- La captura se limita a 15 s y termina después de un segundo de silencio. Tras la activación espera hasta cuatro segundos para iniciar una pregunta. Durante STT, chat y reproducción se pausa la activación. Se rearma después de terminar el audio y una pausa antieco de 900 ms.
- Cancelar invalida peticiones y callbacks anteriores. La reconexión recupera la escucha habilitada sin reenviar mensajes o grabaciones. Un fallo de síntesis, preparación o reproducción deja un estado visible y permite recuperarse.

## Comprobación del 31/12/2026

- Backend: **127 passed, 2 skipped** por DPAPI inaccesible desde el aislamiento. Las dos pruebas DPAPI pasaron con el perfil normal de Windows.
- Android: `--offline assembleDebug lintDebug` aprobado; **0 errores y 30 avisos**. Pruebas JVM del audio: **26 comprobaciones aprobadas**.
- Corpus existente en ventanas de 3,2 s/640 ms: **20/20 positivas y 0/20 negativas**, tanto con fase de 0 como de 10 ms. En audio concatenado: **17/20 activaciones**, sin detecciones fuera de los intervalos positivos anotados; 74 s de negativos y 60 s de silencio sin activaciones. Incluye grabaciones de entrenamiento; no mide fiabilidad independiente ni falsas activaciones por hora en uso real.
- Inferencia caliente: mediana aproximada **101 ms**, p95 **108 ms**; silencio filtrado aproximadamente **0,7 ms**. Los artefactos del modelo conservaron sus huellas. Informe: `server2/data/validation/phone_snapshots_20261231.json`.
- Prueba HTTP real con una grabación BOBIK existente y comando hablado generado localmente: detección → Whisper → chat configurado → Piper **aprobada**. Transcripción: «Confirma con una frase corta que la voz esta lista.» Respuesta: «La voz está lista.» STT 1,05 s, chat 4,83 s, Piper 0,047 s; audio de respuesta 1,30 s. Informe y WAV: `server2/data/validation/mobile_voice_http.json` y `mobile_voice_reply.wav`.
- Servicios reiniciados y comprobados: backend saludable, web HTTP 200 y las rutas nuevas de la pasarela HTTPS exigen token.
- Las APK **17 y posteriormente 18 se instalaron en el ZTE** conservando datos. La revisión 18 se transfirió en bloques para superar cortes USB, se verificó el SHA256 instalado y se confirmó MainActivity en primer plano. También se verificó en emulador API 30. Sigue pendiente la voz física: micrófono, altavoz, permisos, cancelación, eco, reconexión y varias consultas consecutivas. La prueba HTTP y el emulador no sustituyen esas comprobaciones.

APK 17 archivada: SHA256 `174499129fa4fcc75025add23aea965ae82108dd2ff5760459080d01ab5466d1`. APK actual 18: SHA256 `00a92707d3915edf1f194a5349d6fa5c0f7745a37d07a6986ffa119006569e09`.

## Repetir las comprobaciones

Desde la raíz del repositorio:

```powershell
.\scripts\test_hands_free.ps1
cd server2
.\.venv\Scripts\python.exe -m pytest tests -q -rs -p no:cacheprovider
.\.venv\Scripts\python.exe scripts/wakeword/validate_phone_snapshots.py --report data/validation/phone_snapshots_20261231.json
.\.venv\Scripts\python.exe scripts/test_mobile_voice.py --wake-sample RUTA_A_UN_WAV_BOBIK_EXISTENTE --chat --output data/validation
```

`--chat` hace una consulta real al proveedor configurado. Sin esa opción se comprueban detección y STT sin llamar al proveedor. Ninguno de estos scripts abre micrófonos, reproduce audio, descarga modelos ni cambia los ajustes.

## Contrato móvil

`GET /api/voice/wakeword/phone` informa `available`, `model`, `threshold` y `experimental`. `POST /api/voice/wakeword/detect` admite `audio/wav`, PCM16 mono a 16 kHz, 0,4–4 s y hasta 128100 bytes. Devuelve `detected`, `score`, `threshold`, `model` y, cuando detecta, `wake_end_ms` referido al snapshot original, con 100 ms de contexto final. La pasarela conserva HTTPS, token revocable, límite de cuerpo y rechazo de parámetros extra. No genera auditoría por cada snapshot correcto; sí por denegaciones y fallos.
