# BOBIK 2.9.0 · Asistente sin táctil

Entrega nueva: `../../APK/BOBIK-2.9.0-ASISTENTE-debug.apk`, versión **2.9.0-assistant (21)**. SHA256: `98f85a379344e92ab88261456eee581a02aa69dd645ce9dd93d90a19a7a1b57c`.

**Instalada y verificada en el ZTE**, conservando los datos: 26 bloques verificados, actualización `pm install -r`, huella del paquete instalado idéntica mediante `scripts/install_hands_free.ps1 -VerifyOnly`, versión 2.9.0-assistant (21) y MainActivity en primer plano. Tras un corte USB reapareció y se restauró reverse8000: pantalla real confirma **PC conectado** y **Mic activo · di BOBIK**. Informe `android/build/ui-validation/assistant-v29-zte-install.json`; pantalla `assistant-zte-installed-v29.xml`. El USB sigue intermitente; esta comprobación no equivale a una prueba nueva de voz humana. Servidor y web siguen saludables.

- **Vol +** escucha desde menús y paneles. **Vol −** detiene; mantenerlo unos instantes cierra menús y vuelve a la cara. Power conserva su función Android y el orden es **+ · − · Power**.
- Di «salir», «atrás», «vuelve al inicio» o «abre el menú». Incluye «ayuda», «repite tu última respuesta», hora/fecha y «nueva conversación» para empezar otro contexto sin borrar el historial.
- «Crea una receta de arroz con verduras para dos» genera, valida y guarda una receta en el móvil. «Crea una receta» pregunta por el plato o ingredientes. «Mis recetas», «abre la receta 1», «lee los ingredientes», «siguiente paso», «paso anterior» y «ve al paso 3» funcionan por voz. La selección y el paso se conservan al cerrar el panel; hasta 40 recetas guardadas. «Hazla sin huevo» adapta una receta reciente del contexto.
- La conversación conserva los **últimos diez mensajes completos** como contexto del modelo; el historial íntegro permanece en SQLite. El identificador se guarda en el móvil y se recupera tras reconectar. Las acciones entran en el contexto después de la confirmación real de Android.
- «Busca en internet…» consulta DuckDuckGo, con Bing como alternativa, sin clave adicional. Lee un fragmento atribuido y muestra hasta cinco fuentes. Los fragmentos son datos externos y no se presentan como páginas leídas completas.

Verificación 2.9.0: backend **316 pruebas aprobadas, 2 omitidas**; audio JVM **34 comprobaciones**; Android `assembleDebug lintDebug` aprobado con **0 errores, 37 avisos**. Tras ajustar el buscador se repitieron las **28 pruebas de contexto/búsqueda**; las variantes naturales «abre la receta de…» y «vuelve al menú» pasan junto a **157 pruebas focalizadas de recetas/acciones**. Búsqueda relevante real, receta NIM y continuidad de conversación NIM comprobadas contra el servidor activo: `android/build/ui-validation/assistant-v29-api.json`.

Emulador API30: huella de APK instalada idéntica; receta real guardada y panel comprobado visualmente, siguiente paso recuperado después de salir, CID y recetario conservados al reiniciar el proceso, contexto con receta confirmada y fuentes web. Vol + inicia escucha desde receta y menú; una pulsación de Vol − de 900 ms vuelve a inicio. Ninguna excepción fatal de BOBIK (el registro del emulador contiene una excepción de Google Fotos ajena a la app). Informe: `android/build/ui-validation/assistant-v29-ui.json`; captura: `assistant-recipe-v29.png`. La voz humana y los botones reales del ZTE requieren probarse en el teléfono.

Instalador por bloques verificados: `android/build/ui-validation/install-assistant-chunked.ps1`. Verificación posterior sin reinstalar: `scripts/install_hands_free.ps1 -VerifyOnly`. Conservar datos, nunca desinstalar para actualizar.

## Revisión anterior instalada: 2.8.1

APK disponible: `../../APK/BOBIK-2.8.1-TIEMPO-debug.apk`, versionCode **20**. Se conserva la cara, el orden físico **+ · − · Power** y los datos al actualizar. **Instalada y verificada en el ZTE** conservando sus datos; versión 2.8.1-weather (20), huella idéntica a la entrega y MainActivity confirmada en primer plano. No desinstalar ni borrar datos.

SHA256 de la entrega: `4d04c65329f054f7b1389b445ecfcdd30caa59d51115e61ec47c0c2cc7ef7f1a`.

El tiempo real ahora usa el mismo `ShowcasePanels` que la demo: dibujo, distribución, iconos y animación de cifras compartidos. Muestra datos de Móstoles, máximas/mínimas por fecha, humedad, viento e iconos de día/noche. Las cifras se redondean a grados enteros en pantalla; la respuesta hablada conserva la precisión recibida. Toca una hora o desliza la fila para consultar más previsión. No usa valores ficticios si falta un dato.

Validación de 2.8.1: `assembleDebug lintDebug` aprobado (0 errores, 37 avisos), 94 pruebas focalizadas del backend aprobadas y consulta HTTP real con máximas/mínimas, humedad, viento y `is_day`. En emulador API30: huella instalada idéntica, comparación visual con demo, selección de 02:00 y 08:00, desplazamiento de horas, retorno a Ahora y sin excepciones fatales. Informe: `android/build/ui-validation/weather-design-validation.json`. Las verificaciones de Live siguientes corresponden a la revisión 2.8.0.

## Uso

1. Arranca Server 2. La web del PC es **http://localhost:3000**. La app mantiene la conexión USB o WiFi HTTPS ya emparejada.
2. Abre BOBIK. **Vol +** escucha y **Vol −** cancela. Para activación por nombre: Atrás → **Activar manos libres · di BOBIK**. Autoriza el micrófono cuando Android lo pida.
3. Di **BOBIK**, espera a **Escuchando** y habla. STT y TTS se ejecutan en el PC; el móvil capta y reproduce.
4. Tras terminar la respuesta, Live espera **8 segundos para que empieces a hablar**, después de una pausa antieco de 900 ms. Si hablas, continúa sin repetir BOBIK. Si hay silencio, vuelve a la activación por nombre cuando manos libres está habilitado.

Atrás → **Modo Live** permite elegir seguimiento, automático o apagado. También entiende «activa modo Live», «modo Live automático», «activa modo auto» y «desactiva Live». El modo automático reabre ventanas de escucha después del silencio. La voz solo escucha mientras BOBIK está abierto y el micrófono autorizado; salir, apagar pantalla, cancelar o calibrar detiene esa sesión. Cambiar el modo por escrito no inicia una grabación.

## Órdenes

| Di | Resultado en el móvil |
| --- | --- |
| «Muéstrame el tiempo» | Tiempo real de **Móstoles** y previsión por horas. Tocar otra hora anima las cifras como un contador mecánico. |
| «Pon un temporizador de dos minutos» | Temporizador persistente con aviso sonoro. |
| «Pon una alarma mañana a las ocho de la mañana» | Alarma con fecha de Madrid. También acepta «08:00». |
| «Recuérdame en diez minutos beber agua» | Recordatorio con título. También acepta «recuérdame beber agua en diez minutos». |
| «Muestra mis avisos» | Agenda para consultar, cancelar, detener o posponer cinco minutos. |
| «Sube el volumen» / «Baja el volumen» | Cambia un paso el volumen **multimedia del móvil** y confirma el porcentaje real. |
| «Cierra el tiempo» / «Vuelve a la cara» | Cierra el panel del asistente. |

Una hora ambigua, como «a las ocho», pide precisión y no crea nada. Hay que repetir la orden completa; no existe un diálogo de aclaración con estado. El servidor interpreta las órdenes y Android confirma su ejecución antes de afirmar que se han guardado. Consultarlas desde la web/API por sí solas no crea avisos en el móvil.

El tiempo procede de Open-Meteo (coordenadas 40.322, −3.865), con caché de dos minutos. Si falla la consulta, BOBIK lo dice. Las **Vistas locales** conservan las demostraciones anteriores; el tiempo y la agenda reales se abren mediante el asistente o el menú de avisos.

Los avisos se guardan en el móvil, se restauran tras reiniciar y pueden sonar fuera de la pantalla de BOBIK. Android moderno puede exigir permisos de notificaciones y alarmas exactas: si falta el primero, se pide y no se guarda todavía; si falta el segundo, se informa de que la hora será aproximada. Un cierre forzado desde Ajustes exige reabrir la app. El sonido usa el tono de alarma del dispositivo y se limita a diez minutos. Los recordatorios generan un aviso puntual.

## Modelo y voz seleccionados

Se compararon candidatos accesibles de NVIDIA NIM con consultas cortas autorizadas. **`nvidia/nemotron-3.5-lightning-30b-a3b`** fue el más rápido que respondió correctamente entre los probados: dos respuestas válidas en español, mediana de **0,385 s hasta el primer texto** y **0,533 s hasta completar la respuesta**. Bolt e4b agotó dos esperas de 25 s; Gemma 3 4b/12b devolvieron 404. Es una muestra pequeña, no una clasificación de todo el catálogo.

Lightning usa el parámetro documentado `chat_template_kwargs.enable_thinking=false` y un máximo de 256 tokens para conversación. Referencia: https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/modelcard.

Piper mantiene **es_ES-sharvard-medium, speaker 1**, velocidad **1,12** y volumen **0,95**. Se precarga el modelo al arrancar. La última comprobación HTTP completa dio **0,90 s de chat** y **0,23 s de síntesis**; la prueba TTS → STT anterior transcribió correctamente el audio en **1,67 s**. No son tiempos medidos con la voz humana y el altavoz del ZTE. La expresividad requiere escucha del usuario; Piper no ofrece control emocional.

## Verificación de esta revisión

- Backend: **190 pruebas aprobadas, 2 omitidas** por DPAPI en aislamiento.
- Audio JVM: **34 comprobaciones aprobadas**, incluidas las ventanas Live y el inicio tardío de voz.
- Android: `assembleDebug lintDebug` sin errores y con 39 avisos.
- PC real: web HTTP 200, backend saludable, gateway HTTPS sin token HTTP 401; órdenes de tiempo, volumen, Live y los tres tipos de aviso comprobadas. Ningún aviso real se crea por esas comprobaciones del servidor.
- Chat NIM y síntesis Piper reales comprobados. Informe: `server2/data/logs/live-final-validation.json`; audio de respuesta: `server2/data/logs/live-final-reply.wav`.
- Emulador API 30: APK instalada con SHA256 idéntico, conexión al PC, panel real de Móstoles, botones de Conversar accesibles en horizontal pequeño, volumen multimedia **5 → 6 → 5**, temporizadores disparados, posposición de cinco minutos, cancelación y Detener desde la notificación comprobados. Live de seguimiento aparece seleccionado por defecto. **Cero avisos de prueba pendientes y registro de crashes vacío**. Informe: `android/build/ui-validation/live-ui-validation.json`. El emulador no reproduce sonido físico.
- Pendiente: micrófono/altavoz físicos del ZTE, eco, botones y varias conversaciones consecutivas. Las pruebas del PC y del emulador no sustituyen esa validación.

Para actualizar por USB sin borrar datos: `scripts/install_hands_free.ps1`. Si el cable interrumpe la transferencia, la copia en bloques verificados para 2.8.1 está en `android/build/ui-validation/install-weather-chunked.ps1`. `-VerifyOnly` en el primer script compara el SHA256 del paquete instalado sin reinstalar.
