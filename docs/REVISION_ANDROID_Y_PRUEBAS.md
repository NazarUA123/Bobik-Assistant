# Revisión de Android y pruebas del proyecto — 31/12/2026

## Cambios aplicados

Se ha compilado e instalado con `adb install -r` la aplicación `com.example.catface`, versión 2.5.1 (16), en el ZTE Blade A452 conectado, Android 5.1 / API 22. La instalación devolvió `Success` y conserva los datos. No se modificaron versiones históricas de APK, recursos audiovisuales, configuraciones de red, permisos de micrófono ni la geometría del gato. No se hicieron commits ni pushes.

Archivos de código modificados en esta revisión:

- `android/app/src/main/java/com/example/catface/CatFaceView.kt`: interpolación exponencial independiente del intervalo entre fotogramas; programación del próximo dibujo sincronizada con pantalla, descontando el coste del dibujo; frecuencias adaptadas a reposo y actividad; eliminación de callbacks al pausar, ocultar ventana o desacoplar la vista; actualización de la preferencia de animaciones al reanudar; movimiento decorativo detenido con animaciones desactivadas; ondas de escucha suaves.
- `android/app/src/main/java/com/example/catface/FaceOverlay.kt`: subtítulos sin animación cuando se solicita actualización instantánea; fundido de salida; cancelación y revisión de transiciones para evitar que un cierre antiguo oculte un subtítulo nuevo; reinicio explícito de retardos; respeto a movimiento reducido en el indicador de actividad; limpieza de animadores al desacoplar la vista.
- `server2/docs/INFORME_FINAL.md`: actualización de resultados DPAPI y suites, que habían quedado descritos con el resultado del entorno aislado inicial.

APK compilada: `android/app/build/outputs/apk/debug/app-debug.apk`. Copia previa y evidencias locales en `server2/data/android-review/` (excluido de Git).

## Pruebas ejecutadas

| Comprobación | Resultado |
|---|---|
| Android `gradlew.bat --offline assembleDebug lintDebug` con Java 17 | Aprobada; 0 errores, 8 avisos de lint |
| Instalación en ZTE por ADB, sin desinstalar | `Success` |
| Galería nativa | Recorrido mediante toques por las 11 expresiones; captura de escucha y retorno a la pantalla principal |
| Ciclo de vida | Salida a inicio de Android y regreso a BOBIK; actividad principal reanudada |
| Movimiento reducido real | Escala de animadores desactivada temporalmente; dos capturas de la galería separadas por 700 ms tienen el mismo SHA-256; se restauró el valor original ausente (`null`) |
| Registro AndroidRuntime revisado | Sin `FATAL EXCEPTION` observado en el registro recogido; las entradas de cierre de VM corresponden a comandos ADB |
| Backend Server 2, `pytest tests -q` | 26 aprobadas, incluidas pruebas reales DPAPI |
| Backend anterior, `pytest src/backend/tests -q` | 32 aprobadas; 10 avisos de obsolescencia |
| Web Server 2, `npm test` y `npm run build` | 3 aprobadas; TypeScript y Vite aprobados |
| Web anterior, `npm test` y `npm run build` | 3 aprobadas; Vite aprobado fuera del aislamiento |
| Voz anterior, intérprete de BOBIK_VOICE, unittest | 49 aprobadas; generación SAPI real en sus pruebas |
| `scripts/test_carlink.ps1` | Aprobada en JVM; no se enviaron órdenes al coche |
| `scripts/test_firmware_local.ps1` | Aprobada en simulación local, incluidas paradas, límites y desbordamiento de millis |
| `scripts/verificar_proyecto.py` | 15 APK históricas, dos HTML y 66 enlaces locales correctos |
| Servicios activos | HTTP 200 en `http://localhost:3000` y `http://127.0.0.1:8000/api/health` |
| Estado API consultado al backend | Gemini seleccionado, `has_key=true`, estado `valid`, DPAPI disponible; no se obtuvo ni imprimió la clave |

Las ejecuciones de Python/ADB/Gradle que necesitan el perfil Windows se realizaron fuera del aislamiento. El fallo inicial de esbuild de la web anterior desaparece al compilar en ese contexto; no precisó cambiar el código.

## Límites y pendientes

- No se afirma que el proyecto carezca de todos los errores: se han ejecutado sus suites y revisado los componentes afectados. Los avisos de Android y las obsolescencias del backend anterior siguen presentes.
- `gfxinfo` de Android 5.1 proporcionó jerarquía y memoria de renderizado, pero no muestras suficientes para comparar tiempos de fotograma. No hay porcentaje medido de mejora de FPS ni de batería. La corrección del planificador y la estabilidad visual no equivalen a esa medición.
- Los toques de galería usan niveles de voz simulados y no validan una conversación hablada real. Los fundidos de subtítulos se compilaron y revisaron; falta probar sus interrupciones con voz real.
- El servidor informa de una API válida; esta revisión no ha consumido una nueva inferencia externa ni demostrado conversación completa con ella. Las entradas anteriores `api_key_missing` del log son previas al estado configurado observado al final.
- Whisper/Piper del servidor tienen pruebas locales anteriores con modelos reales, descritas en el informe Server 2. Esta revisión no repitió una conversación con micrófono. openWakeWord dedicado, servicio Android de activación en segundo plano y conexión real a Home Assistant siguen pendientes.
- La app Android existente usa su servicio de voz previo en el puerto 8769. No se presenta como cliente ya integrado con las sesiones y el chat del nuevo Server 2. El acceso remoto del nuevo servidor permanece desactivado.

Arranque del servidor desde la raíz del espacio de trabajo: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`.
