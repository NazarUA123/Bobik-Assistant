# Candidato BOBIK del usuario: verificación del 31/12/2026

Este documento conserva la comprobación anterior a la integración manos libres. La implementación posterior usa el candidato existente al habilitar el modo móvil, manteniendo detenida la escucha PC. Estado, nueva APK, pruebas HTTP y validación física pendiente: [manos libres móvil](../../docs/MANOS_LIBRES_MOVIL.md).

El entrenamiento iniciado en la sesión anterior terminó correctamente. Esta comprobación no inició otro entrenamiento, no modificó las grabaciones y no activó el candidato ni ningún micrófono.

## Artefactos e integridad

Rutas relativas a `server2`:

- Candidato: `models/wakeword/bobik_user_candidate.onnx`.
- Copia archivada: `models/wakeword/bobik_user_candidate_20261231_181327_869687.onnx`.
- Informe original: `models/wakeword/REPORT_USER.json`.
- Grabaciones: `data/wakeword/user/positive` y `data/wakeword/user/negative`.

Los dos ONNX tienen 6.379 bytes y SHA256 `f93aed43a8441135cc36d4501f279487cf9e9e01dd961996c38fa5b0c7eae32d`, coincidente con `classifier_sha256` del informe. Las 40 grabaciones originales existen, coinciden con las huellas del manifiesto y son WAV PCM16 mono a 16 kHz. No hay huellas de archivos compartidas entre entrenamiento y evaluación.

La división usa semilla 24031 y reserva el 20 % de los archivos de cada clase:

| Clase | Entrenamiento | Evaluación reservada |
| --- | ---: | ---: |
| BOBIK | 16 | 4 |
| SIN BOBIK | 16 | 4 |

## Evaluación del candidato existente

| Umbral | Positivos detectados | Negativos activados |
| --- | ---: | ---: |
| 0,50 | 4/4 | 0/4 |
| 0,65 | 4/4 | 0/4 |
| 0,80 | 4/4 | 0/4 |
| 0,90 | 4/4 | 0/4 |
| 0,95 | 4/4 | 0/4 |
| 0,99 | 3/4 | 0/4 |

Se repitió la inferencia real de openWakeWord sobre los ocho archivos reservados, usando el ONNX existente, el preprocesamiento del entrenador, bloques de 1.280 muestras y reinicio por archivo. Las ocho puntuaciones coinciden con el informe al reproducir la semilla y la posición del generador aleatorio del entrenamiento. Positivos: 0,99386984; 0,99852061; 0,98095512; 0,99676371. Negativos: 0,09519604; 0,02727768; 0,01729342; 0,01445171.

openWakeWord inicializa su historial de características con ruido aleatorio al construir o reiniciar el detector. Repetir solo la evaluación sin reproducir ese estado puede variar alguna puntuación inicial. Se comprobaron además diez reinicios con semillas 0–9: todos conservaron 4/4 positivos y 0/4 negativos al umbral 0,95. Estas repeticiones usan las mismas tomas, no añaden ejemplos independientes ni modifican el umbral guardado.

El conjunto es pequeño y puede compartir hablante y entorno con el entrenamiento. El máximo por archivo no mide falsas activaciones por hora ni demuestra detección fiable en uso diario. Quedan pendientes grabaciones nuevas y sesiones negativas largas, con evaluación continua sin reiniciar entre cada fondo. No volver a entrenar o ajustar repetidamente usando estas mismas ocho tomas como si fueran una prueba independiente.

## Comprobaciones de software

- Backend: `python -X utf8 -m pytest tests -q -rs -p no:cacheprovider` → **75 passed, 2 skipped**. Las dos omisiones correspondían a DPAPI, inaccesible desde el aislamiento.
- Las pruebas `test_dpapi_real_roundtrip_and_ciphertext` y `test_key_persistence_restart_and_no_exposure` se ejecutaron después con el perfil Windows normal → **2 passed**, usando credenciales ficticias y datos temporales.
- API local autenticada: salud HTTP 200, `status=ok`, `database_ok=true`; calibración con 20 positivas, 20 negativas, `training.state=complete` y `candidate_ready=true`.
- La activación PC permanece detenida: `running=false`, motor `whisper`, estado `idle`. El candidato del usuario no se seleccionó ni activó.

## Corrección Android incluida

En `android/app/src/main/java/com/example/catface/Server2Client.kt`, si el chat terminaba pero `/api/audio/tts` fallaba, la cara podía permanecer en «pensar». El bloque de error ahora publica reposo y conserva el aviso «Texto recibido · voz PC no disponible».

`gradlew.bat --offline assembleDebug lintDebug` pasó con JDK 17 y la caché existente del perfil Windows: **0 errores y 29 avisos de lint**. APK local: `android/app/build/outputs/apk/debug/app-debug.apk`, relativa al repositorio, SHA256 `5a8472715e2df309d5d680d33d2ae6067af26dce3511edc5e461a334b88eea11`.

Esta compilación no se instaló ni se probó físicamente. El recorrido de chat con TTS fallido se revisó en código y se compiló; no se ejecutó una simulación HTTP 503 ni una prueba de interfaz. La última instalación conocida conserva la huella anterior descrita en [controles Android](../../docs/CONTROLES_ANDROID.md).

## Continuación

El pendiente inmediato pasa a ser evaluar el candidato con grabaciones independientes antes de una prueba de activación explícita. El entrenamiento ya está terminado; no es necesario repetirlo para comprobar este resultado. La calibración móvil no implementa escucha permanente Android. Las instrucciones están en [wakeword local](WAKEWORD_LOCAL.md) y [calibración móvil](../../docs/CALIBRACION_MOVIL.md).
