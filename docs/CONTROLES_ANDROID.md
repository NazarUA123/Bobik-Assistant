# Controles y ajustes de Android

**Revisión nueva: 2.8.0-live (19).** Conserva estos controles y añade conversación Live, órdenes de tiempo real, avisos persistentes y volumen multimedia por voz. [Guía y estado actual de instalación](ASISTENTE_LIVE.md). Las verificaciones de 2.7 de este documento son el historial de la revisión anterior.

## Acceso y carpetas

En la pantalla principal del gato, toca diez veces seguidas (menos de dos segundos entre toques). Desde el quinto toque Android muestra cuántos faltan. Tras alcanzar diez, el menú espera **850 ms desde el último toque completado**: seguir tocando retrasa la apertura. Arrastrar, usar varios dedos, cancelar el gesto o pausar la actividad descarta la secuencia. Los toques dentro de los diálogos no cuentan.

Se ha retirado el botón visible de menú. El acceso por gesto reúne Conexión, Voz, Pantalla, Sistema, Botones físicos, Conversar y Vistas locales. Las carpetas conservan los campos mientras navegas; Guardar mantiene las validaciones y el almacenamiento protegido de credenciales anteriores.

En Botones físicos aparece una capa transparente sobre la pantalla de BOBIK. El orden de izquierda a derecha siempre es **Vol + · Vol − · Encendido**. Se puede ajustar la posición horizontal sin cruzar las marcas, o mover el conjunto al borde superior/inferior. Las posiciones antiguas se ordenan automáticamente al leerlas. El ✓ guarda; × o Atrás descartan el borrador. También puedes restablecer posiciones o activar/desactivar las indicaciones. Todas las pantallas usan las mismas posiciones. Esto configura su representación, no sus conexiones eléctricas.

## Volumen

En **2.7.0-controls (18)**, Vol + inicia inmediatamente la escucha manual desde la cara o Conversar, sin decir BOBIK; Vol − cancela el turno. Autorizar el micrófono continúa la petición después de reconectar. Si no existía una preferencia de voz, habilita TTS; conserva una desactivación explícita. En las vistas locales, la acción se ejecuta una vez al soltar, sin repetir al mantener:

| Contexto local | Vol + | Vol − |
| --- | --- | --- |
| Cara / Conversar | Escuchar con STT del PC | Cancelar turno |
| Receta de ejemplo | Siguiente paso | Paso anterior |
| Temporizador activo | Detener | Detener |
| Alarma local programada o sonando | Detener | Posponer cinco minutos |
| Otras vistas locales / expresiones | Volver a la cara y escuchar | Sin acción |
| Menús, ajustes y calibración | Sin acción | Sin acción |

BOBIK consume ambas teclas mientras está abierto, incluidos sus diálogos: no cambian el volumen ni muestran el panel de Android. Las pulsaciones muestran una píldora luminosa y una onda en la posición del botón, aunque las indicaciones estén ocultas. Respeta la opción del sistema para quitar animaciones y limpia el efecto al perder foco o salir. Las teclas siguen funcionando normalmente fuera de BOBIK.

La receta sigue siendo el ejemplo de tres pasos existente. El temporizador sigue siendo local y sin sonido. La alarma permite elegir hora o probarla en diez segundos, con sonido; **se cancela al pausar o salir de la actividad** y no es un servicio de alarmas en segundo plano. Una alarma sonando tiene prioridad sobre otras acciones de volumen.

## Encendido y volver

Atrás y MENU/START en la pantalla principal abren el menú básico de BOBIK, sin revelar los ajustes. Se detienen el turno de voz y el coche. Android reserva el botón físico de encendido: una aplicación normal no puede impedir que bloquee la pantalla. Después de recibir el apagado de pantalla, BOBIK prepara el regreso a su menú cuando su actividad se reanuda. No se ha añadido un administrador del dispositivo ni un servicio de accesibilidad para interceptar botones.

## Manos libres con el PC

En **2.6.0-handsfree (17)**, el menú básico permite **Activar/Desactivar manos libres**. También está en Ajustes → Voz. Habilitarlo permite el micrófono y la lectura de respuestas. Di **BOBIK**, espera a **Escuchando** y haz tu pregunta. Whisper y Piper se ejecutan en el PC; el móvil capta y reproduce. El pie de pantalla muestra **Mic activo · di BOBIK**, transcripción, pensamiento o voz. Al terminar la respuesta se rearma tras una pausa antieco. Calibrar suspende la escucha; salir o apagar la pantalla libera el micrófono. No funciona en segundo plano. [Guía y pruebas completas](MANOS_LIBRES_MOVIL.md).

APK actual **2.7.0-controls (18)**: `android/app/build/outputs/apk/debug/app-debug.apk`, copia de entrega `../../APK/BOBIK-2.7.0-CONTROLES-debug.apk`, SHA256 `00a92707d3915edf1f194a5349d6fa5c0f7745a37d07a6986ffa119006569e09`. Compilación y lint aprobados: **0 errores y 33 avisos**; **26 comprobaciones JVM de audio aprobadas**. Instalada en emulador API 30 y verificada por SHA256. Se comprobaron permiso → escuchar, cancelación, volumen del sistema intacto, receta sin repeticiones, orden de marcas, temperatura al entrar/cambiar, selecciones rápidas y animaciones desactivadas; sin registros de crash. Capturas e informes: `android/build/ui-validation/`. La última APK también se volvió a probar para escucha y feedback después de instalarla.

La versión **2.7.0-controls (18) está instalada en el ZTE**, con datos conservados mediante `pm install -r`. La transferencia directa se interrumpió: se completó en 25 bloques verificados, se comprobó el SHA256 de la APK completa y después se comparó el paquete instalado en `/data/app/com.example.catface-2/base.apk` con la entrega. MainActivity confirmada en primer plano; Server 2 responde HTTP 200 y se configuró `adb reverse tcp:8000 tcp:8000`. El USB sigue con cortes. Queda probar botones físicos y voz real en ese teléfono. `scripts/install_hands_free.ps1 -VerifyOnly` permite verificar sin reinstalar.

## Recetas y tiempo

Los ingredientes tienen un recuadro con radio de 18 dp y borde suave; los botones de la receta comparten forma, superficie y onda al tocar. La temperatura grande y las previsiones ruedan verticalmente al entrar en Tiempo. Seleccionar otra hora hace girar el contador desde su posición visible, hacia arriba o abajo; las decenas arrastran al cruzar 19/20. Cambios rápidos retoman la posición visible y salir fija el destino sin callbacks pendientes. Son datos locales de ejemplo.

## Verificaciones anteriores

- `assembleDebug lintDebug`: ejecutados correctamente con JDK 17 y las dependencias existentes. Lint sin errores; consultar los avisos en `android/app/build/reports/lint-results-debug.html`.
- Subagentes revisaron el manejo de eventos, menús, volumen y el alcance real de las vistas locales. Se corrigieron callbacks de cierre de diálogos que podían perder la referencia a un menú recién abierto.
- Se instaló la revisión con editor sobre la pantalla real conservando los datos. Se comprobó la transferencia antes de instalar y el APK instalado en `/data/app/com.example.catface-2/base.apk` coincide con el local (MD5 `f1fff8f97ab8613fb83f7696b28b1ad8`); se confirmó esa ruta como paquete activo y se lanzó MainActivity.
- SHA256 de la revisión instalada entonces: `4b180400595bb411b915f5a8ed0989c31ff0ac22d009a406f86ce58df600903a`. ADB perdía el transporte USB durante las comprobaciones de interfaz; aquella instalación está verificada, pero las pruebas físicas siguen pendientes.
- Los intentos de probar cuatro/diez toques por ADB fallaron por desconexión. No se consideran pruebas aprobadas. Tampoco se ha verificado con pulsaciones físicas el encendido, la voz o el volumen de esta revisión.

En la revisión intermedia del 31/12/2026 se corrigió el retorno a reposo cuando fallaba Piper después de recibir texto. Su APK `5a8472715e2df309d5d680d33d2ae6067af26dce3511edc5e461a334b88eea11` tampoco se instaló y ha sido sustituida localmente por la compilación manos libres indicada arriba. Las actualizaciones con `adb install -r` conservan los datos; comprobar la instalación antes de iniciar las pruebas.
