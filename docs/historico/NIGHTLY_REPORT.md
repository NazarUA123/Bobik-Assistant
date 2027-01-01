# BOBIK Nightly · Informe del 31 de diciembre de 2026

> Archivado el 2027-01-01. Este documento conserva versiones, pruebas y estado del teléfono de una entrega anterior; no describe su estado actual. Para instalar el producto actual consulta [la guía del portátil](../LAPTOP_QUICKSTART.md). Los BAT y el código antiguo están en [legacy/](../../legacy/README.md); los comandos que afectan a Android o scripts siguen partiendo de la raíz del repositorio.

**BOBIK 2.5.1 Nightly (código 16) instalado en el ZTE Blade A452 con Android 5.1, API 22.** HOME preferida: `com.example.catface/.MainActivity`. Conexión WiFi verificada en `192.168.0.42:8769` desde `192.168.0.79`. Micrófono apagado al terminar las comprobaciones. El panel indica que falta la clave de Gemini.

[Guía de uso y recuperación](INICIO_RAPIDO_WINDOWS.md) · [Panel local](http://127.0.0.1:8769/) · [APK nativo](../../../APK/BOBIK-2.5.1-NIGHTLY-debug.apk) · [Informe visual](../nightly/README.md)

![Lectura real de Windows en el ZTE](../nightly/zte25-read-2.png)

## Entrega y revisión de la versión 2.5

- **Android:** APK de depuración de 6.258.189 bytes. Firmas v1 y v2 verificadas para API 22. SHA-256 `73eb0d078c5ea6bc838cd1ceaeea7d7ba04fd7bc314009f3775a3d852f5b6fef`, idéntico al paquete extraído tras `install -r`. Android registró 842 ms al abrirlo. Gradle sin conexión: compilación y lint correctos, 0 errores y 8 avisos de recursos, compatibilidad y versiones de dependencias. La cámara cierra en su propia cola, se descartan resultados de sesiones anteriores y hay un límite de espera de 48 s para voz y texto.
- **Lectura:** Microsoft Helena generó marcas de inicio reales en memoria. `VoiceClient.kt` sigue el cabezal de `AudioTrack`; `FaceOverlay.kt` cambia el resaltado y acompaña los textos largos. Con 2.5.0 se recibieron las 21 palabras, en orden, en 8,5745 s; 0 bloques de micrófono y fin del resaltado. Edge comprobó audio local, pausa, salto, borrado y texto literal en el DOM. Si faltan marcas se estima la posición con el PCM y los silencios. No se verificó acústicamente la salida.
- **Escucha:** solo se muestra la pregunta después de activarse. Con una frase de Helena, Whisper corrigió los parciales hasta obtener la frase completa. La activación y pregunta juntas se reconocen al cerrar el segmento. La alineación de respuestas Live usa Whisper y admite aproximación. Se probó con audio sintético y WebSocket simulado; queda pendiente la conversación con voz humana y Gemini real.
- **Instancias:** 8769 mantiene el panel y la voz con subtítulos; Whisper listo. Se respetaron los servicios de 8765, 8766, 8767, 8768, 8000, 8001 y 3000. El proceso 8769 arrancó **antes** de dos ajustes de Python: el modelo opcional `base` para los parciales y la comprobación adicional para impedir abrir el micrófono al reconectar mientras hay lectura. Los cambios se cargarán en el próximo inicio del servidor. Hasta entonces, si hay desconexión mientras escuchaba, confirma que el micro está apagado al reconectar antes de enviar otra lectura. Evita configurar la clave en la instancia anterior 8768. Los cambios en el backend web también requieren una recarga de su proceso si no usa recarga automática.
- **Rendimiento de voz:** en el PC, inferencias parciales de unos 2,05–2,11 s con el motor principal. Con `base` en caché, 0,515–0,625 s en la prueba separada del código actualizado. Son tiempos de cálculo con una muestra, a los que hay que añadir la captura y la activación. La instalación funciona también sin ese modelo secundario.
- **Interfaz:** se recorrieron por ratón las 15 vistas físicas en 2.5.0 y la web en tres tamaños y como HTML local. En 2.5.1 se comprobó el temporizador: empezó en 12:00 y al volver desde la lista continuaba en 11:57. Se recuperó la conexión al salir. Las vistas usan datos de muestra y mantienen la conducción y la captura pausadas.
- **Regresión:** 49 pruebas de voz, 32 de FastAPI y 3 de React correctas. Diez avisos de obsolescencia en el backend. Vite compiló 1.471 módulos en una ruta temporal. Se corrigieron nombres de proveedores, fallos HTTP y de streaming, codificación de las URL y aislamiento de SQLite y red en pruebas. Se comprobaron la sintaxis de PowerShell y Bash; los instaladores y el despliegue remoto no se ejecutaron.
- **Coche:** simulaciones de `CarLink` y `Gamepad` en JVM y de los dos `.ino` con MSVC correctas. Incluyen rearme en neutro, cambio de destino, límites, AP, pérdida de red, tiempos de 400/401 ms y desbordamiento del reloj. Si el emisor sigue repitiendo una orden antigua, el temporizador del receptor no distingue la ausencia de eventos del mando. [Cableado y límites antes de alimentar](../../firmware/README.md).
- **Organización:** índice local `00-INICIO.html`, inventario [SHA256SUMS](../../../APK/SHA256SUMS.txt), [mapa del código](../../README.md) y comprobador `scripts/verificar_proyecto.py --pruebas`. Las cinco notas de FastAPI/React están en `docs/web/` y los tres documentos de prototipos en `docs/historico/`. Se conservaron instalaciones previas, respaldos, datos y cambios locales. Sin commit ni publicación.
- **Revisión por agentes:** `bobik-android` (gestos, paneles, ciclo de vida), `bobik-voz` (eventos SAPI, Live y parciales), `bobik-robotica` (simulación y documentación), `bobik-qa` (regresión, backend y consumo), `general` (panel y React) y `programador` (trabajo previo). Integración y validación conjunta en Windows y el ZTE.

Los apartados siguientes conservan el historial de recuperación y las medidas de las primeras versiones. Sus puertos y APK corresponden a esas versiones.

## Google en el ZTE

Se usó `pm hide --user 0` en los 16 paquetes de Google disponibles, incluidos Servicios de Google Play, Play Store, Chrome, sincronización, voz, configuración y WebView. Android informa `hidden=true` para los 16. Otros nueve, entre ellos Gmail, Maps y YouTube, ya figuraban como desinstalados para este usuario. En la comprobación final no apareció ningún paquete `com.google.*`, Chrome ni Play Store en la lista de aplicaciones disponibles ni en los procesos activos. Los archivos de los paquetes ocultos permanecen en disco. Se mantuvieron el teclado LatinIME, los escritorios de fábrica, Ajustes y los servicios básicos de Android. Sin root ni cambios de ROM.

Android pasó de una cuenta registrada a cero al ocultar el proveedor de acceso. La cuenta remota no se eliminó. No se verificó si quedaban datos locales sin sincronizar. «Encontrar mi dispositivo», las copias de Google, la sincronización, Play Store y los servicios de actualización de Google quedan inactivos. Otras apps que necesiten WebView, incluidos algunos portales de acceso WiFi, pueden fallar. El PC sigue ofreciendo la integración opcional con Gemini.

**Recuperación:** se guardaron los 16 APK, el inventario y las sumas SHA-256 en `%LOCALAPPDATA%\Bobik\ZTE-20261231-000723\Google`. Se comprobó el CRC de cada APK y se ensayó ocultar y recuperar Hangouts. Desde PowerShell en `bobik-compilar`, `./scripts/zte-google.ps1` consulta el estado. Para recuperar solo WebView o restaurar todos los paquetes, elige la opción correspondiente:

```powershell
# Solo WebView, por ejemplo para otra aplicación que lo requiera
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" -s TWZ9KJFYYSUWPFSG shell pm unhide --user 0 com.google.android.webview

# Restauración opcional de los 16 paquetes
.\scripts\zte-google.ps1 -Restaurar
```

La restauración completa no se ejecutó. Volver a mostrar los paquetes no recupera la sesión local ni garantiza restaurar los datos sin sincronizar; puede ser necesario iniciar sesión de nuevo y revisar los administradores de dispositivos.

## Instalación y espacio recuperado

- La actualización inicial falló con `INSTALL_FAILED_INSUFFICIENT_STORAGE`. Android indicaba unos 4,7 MiB utilizables y denegó `pm trim-caches`.
- Se guardaron en el PC los APK de BOBIK 1.2, WebView Kiosk e IP Webcam. Se verificaron la integridad ZIP y los hashes SHA-256 contra el móvil. Se desinstalaron solo WebView Kiosk e IP Webcam con `pm uninstall -k` para conservar sus datos y cachés. Las dos figuran en la lista con `-u` y ya no aparecen entre las aplicaciones instaladas.
- Se retiraron cuatro archivos temporales de compilación de las pruebas ADB en `/data/local/tmp/dalvik-cache/arm64/` (unos 86 MiB). Android puede regenerarlos. Se conservaron la caché del sistema, las descargas y los launchers originales.
- `adb install -r` devolvió `Success`. El paquete `com.example.catface` pasó del código 3 al 6 manteniendo la fecha de primera instalación. Después de la limpieza, el monitor de Android indicó **189 MiB** útiles, sin alertas de memoria baja ni llena. `df` incluye espacio reservado y da una cifra mayor.
- Después se actualizó al código 7 con `install -r` y resultado `Success`. Espacio final: **204 MiB** según Android, sin alertas. La vista previa temporal por USB se cerró. El cliente nativo conecta por WiFi al puerto 8767.

### Restaurar las aplicaciones opcionales

Los instaladores originales están en `%LOCALAPPDATA%\Bobik\ZTE-20261231-000723`. Los datos privados permanecen bajo gestión de Android; el respaldo del PC abarca solo los APK. Para recuperar una aplicación, comprueba primero el espacio y ejecuta únicamente su línea de instalación en PowerShell. La restauración no se ha ensayado.

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$dir = "$env:LOCALAPPDATA\Bobik\ZTE-20261231-000723"
& $adb -s TWZ9KJFYYSUWPFSG shell dumpsys diskstats
& $adb -s TWZ9KJFYYSUWPFSG install -r "$dir\uk.nktnet.webviewkiosk.apk"
& $adb -s TWZ9KJFYYSUWPFSG install -r "$dir\com.pas.webcam.apk"
```

El archivo `com.example.catface.apk` de esa carpeta es la versión 1.2 archivada. Android puede impedir la vuelta a un código inferior. Para volver al escritorio de fábrica basta con elegir **☰ → Pantalla de inicio → Launcher3** o **Escritorio de Mifavor**.

## Desarrollo y compilación de la versión 2.1

- Android: cara basada en la versión `385ee00`, animaciones de escucha, pensamiento y habla, nivel de voz, batería, sueño y seguimiento facial. Menú para ratón, accesos a Ajustes e Inicio, IP del PC y ESP32 independientes, opción de pantalla encendida y reconexión al volver al primer plano.
- Coche: control UDP independiente del asistente, actualización conjunta de las dos velocidades, parada al perder el foco o abrir el menú y rearme con mando en neutro. El firmware conserva el modo de red doméstica y el punto de acceso de respaldo.
- Windows: `BOBIK_SERVER.bat`, panel local, VAD y Whisper en el PC, clave guardada mediante DPAPI y cliente Gemini Live con sesiones de hasta tres turnos y cierre por inactividad. Las opciones de modelo y voz dependen de la disponibilidad de Google para la cuenta.
- `CatFaceView.kt` implementa las 11 expresiones con Canvas nativo. El HTML de referencia se conserva para el panel de Windows. Se guardó también el código Android anterior en `%LOCALAPPDATA%\Bobik\ZTE-20261231-000723\fuente-v6`.
- `assembleDebug` y `lintDebug`: compilación correcta, 0 errores y 10 advertencias sobre API, dependencias, recursos y textos. APK de depuración `2.1-nightly`, mínimo API 21, objetivo 34, firmas v1 y v2 verificadas. Cambios locales sin commit ni publicación.
- **Archivo 2.1:** `APK\BOBIK-2.1-NIGHTLY-nativo-debug.apk`, 5.805.328 bytes. SHA-256 verificado contra la instalación del ZTE: `01283C9957D8FBC801B0697F9407F22C202F278726CBA8998A2C58FE6E58D80E`.
- **Anterior, requiere WebView:** `APK\BOBIK-NIGHTLY-debug.apk` (2.0), 6.832.969 bytes. SHA-256: `6A4EF94E8DE620557501892B8FB593180C7B59FC5CDEFAACB1E30C898DEC9F4D`.

## Pruebas históricas de las versiones 2.0 y 2.1

| Entorno | Resultado observado |
| --- | --- |
| ZTE físico, 2.1 | Selección HOME confirmada por Android. Tras ocultar WebView, se detuvo y abrió la aplicación desde cero en 786 ms según `am start -W`. Gato visible en horizontal, una actividad. Menú abierto con un clic de ratón por ADB y cerrado sin guardar cambios. Se comprobó que Inicio regresa al gato. |
| Red física | El ZTE `192.168.0.79` se conectó al PC `192.168.0.42:8767`. Reconexión tras salir de Ajustes. `/` respondió 200, `/health` indicó Whisper listo y `/estado` mostró el teléfono. El móvil concedió permiso de audio; la escucha del PC permaneció apagada durante la prueba. |
| Windows | Seis pruebas automatizadas correctas: DPAPI temporal, consentimiento, activación, cancelación, gestión de errores y protocolo Live simulado. Panel probado también con ancho de 360 px. Puertos anteriores 8765, 8766, 8000, 8001 y 3000 en escucha. |
| Voz local | Whisper con voz sintética reconoció «Hey Bobik», «Hey Bobik, dime la hora» y «Ey Bobic»; ignoró «Hola, buenos días». «Oye Bobik» se transcribió como «Bobiq» y falló. Una prueba WebSocket con 191 bloques regresó a espera al faltar la clave. |
| Emulador API 34, versión 2.0 | Inicio en frío como HOME, una actividad y una WebView, suspensión, despertar y reconexión. Grabación a 16 kHz con 682 bloques recibidos. En una variante temporal con servidor simulado se procesaron 2,48 s de audio a 24 kHz y se reanudó la grabación. El APK entregado apunta a 8767. |

![Menú de BOBIK en el ZTE](../nightly/zte-nativo-menu.png)

## Pendientes y límites

- **Gemini:** sin clave al realizar las pruebas. No se validaron respuestas reales, cuota, modelos ni voces con Google. La clave se introduce solo en el diálogo de Windows desde el panel. No se activó facturación.
- **ZTE:** pendientes el arranque tras reiniciar el teléfono, la revisión visual de todas las expresiones nativas, la prueba acústica de micrófono y altavoz, la sincronización de la boca con voz real, la precisión del seguimiento facial y una prueba prolongada de consumo y temperatura. El estado «PC conectado» confirma el enlace de red.
- **Coche:** sin prueba de motores, mando Xbox, ESP32 ni Arduino. Antes de circular, seguir las comprobaciones de parada de la guía con las ruedas elevadas y un corte de alimentación accesible.
- **Red y energía:** WebSocket local sin cifrar y UDP sin autenticación; usar solo una red de confianza. Cuando la escucha está activa, el audio fluye al PC; una falsa activación puede enviar un segmento a Google. Windows conserva su política de suspensión, que interrumpe el servicio mientras duerme.
