# BOBIK Nightly · Inicio rápido

> Archivado el 2027-01-01. Este documento conserva versiones, pruebas y estado del teléfono de una entrega anterior; no describe su estado actual. Para instalar el producto actual consulta [la guía del portátil](../LAPTOP_QUICKSTART.md). Los BAT y el código antiguo están en [legacy/](../../legacy/README.md); los comandos que afectan a Android o scripts siguen partiendo de la raíz del repositorio.

Esta guía conserva el sistema Nightly anterior. Para el modo nuevo **móvil → BOBIK → STT y TTS del PC**, usa [manos libres con Server 2](../MANOS_LIBRES_MOVIL.md). La APK 2.6.0-handsfree está compilada pero pendiente de instalación y prueba física en el ZTE.

## 1. Abrir el panel en el PC

1. En el PC abre **[127.0.0.1:8769](http://127.0.0.1:8769/)**. Si no responde, haz doble clic en `legacy/BOBIK_SERVER.bat` dentro de la carpeta del proyecto. Mantén la consola abierta. Volver a ejecutar el BAT detecta la instancia existente.
2. Para escribir, deja el micrófono apagado. En **Escríbele a Bobik** elige **Leer en voz alta · Local** para que Windows lea literalmente tu mensaje en español, sin clave ni Google. Límite: 320 caracteres y 30 s de audio. Para pedir una respuesta de IA elige **Preguntar a Gemini** (hasta 1.000 caracteres); cada pregunta inicia una consulta nueva que consume cuota.
3. Marca **Reproducir en el móvil** si quieres que hable el ZTE. Pulsa **Enter** para enviar o **Mayús + Enter** para una línea nueva. También puedes escuchar la respuesta en el navegador aunque el móvil esté desconectado. El panel conserva solo la última respuesta en la página; **Borrar respuesta** libera el audio del navegador. Las preferencias de modo y altavoz se recuerdan en ese navegador.
4. Para Gemini comprueba si aparece **Clave guardada · Windows**. En caso contrario pulsa **Introducir clave**, usa la de [AI Studio](https://aistudio.google.com/apikey) en el diálogo de Windows y acepta. El servidor verifica la escritura cifrada con DPAPI en `%LOCALAPPDATA%\Bobik\nightly.dpapi` y la carga al iniciar bajo el mismo usuario. No pegues la clave en el chat, terminal o Android.
5. Elige modelo, voz y pausa y pulsa **Guardar ajustes**. El botón conserva la clave. **Probar audio** pide a Google que diga «Hola» y verifica la recepción de PCM; consume cuota y muestra su duración. Revisa [tus límites](https://aistudio.google.com/rate-limit). No se activa facturación desde Bobik.
6. Para hablar espera a **Whisper local listo**. [Salud](http://127.0.0.1:8769/health) y [estado](http://127.0.0.1:8769/estado) se consultan desde el PC. Los registros rotan en `%LOCALAPPDATA%\Bobik\nightly.log`.

### Probar los subtítulos

- **Lectura:** escribe una frase con una pausa, marca el altavoz del móvil y pulsa **Leer**. El gato se aparta para dejar espacio al texto. La palabra que pronuncia queda resaltada en verde menta. Para repetirla en el PC, usa el reproductor de la respuesta. Puedes adelantar y pausar.
- **Tu voz:** activa el micrófono, di «Hey Bobik», espera las orejas levantadas y habla. Whisper va corrigiendo la frase a medida que recibe fragmentos. Una pregunta corta o unida a la activación puede aparecer completa al final. El texto de voz desaparece al cerrar el turno. La transcripción local funciona sin clave; la respuesta de Gemini requiere una.
- **Demostración sin micrófono:** abre [las 15 vistas](http://127.0.0.1:8769/cara?vistas=1) o **☰ → Ver las 15 vistas** en el ZTE. Elige **Escucha** o **Respuesta**. El texto y la voz simulados siguen un ritmo de muestra. Pulsa **Salir** en el móvil para volver a conectar con el PC. La [galería de 11 expresiones](http://127.0.0.1:8769/cara?demo=1) permanece separada.

![Panel con una palabra resaltada](../nightly/panel-subtitulos.png)

### Qué usa el BAT

Nightly usa Python 3.11 de `%USERPROFILE%\Desktop\BOBIK_VOICE\server\.venv` y reutiliza `app/stt/engine.py` con su modelo Whisper local. Si el servidor original cambia de carpeta, define `BOBIK_VOICE_DIR` apuntando a su carpeta `server`. Se necesitan FastAPI, Uvicorn, websockets con API asyncio, webrtcvad, pywin32, faster-whisper, las dependencias del proyecto de voz y Tcl/Tk. No se descarga el modelo automáticamente. Si Whisper falla, revisa el registro y la caché del usuario.

Los servicios de los puertos 8765 (voz original), 8766 (Live anterior), 8767 (`BOBIK_SERVER` independiente), 8768 (Nightly anterior), 8000/8001 (backends) y 3000 (React) se conservan. Desde 2.5.0, el APK conecta al puerto **8769**. Configura la clave y las preferencias únicamente en este panel: el servidor anterior conserva su propia copia en memoria del mismo archivo cifrado. Para leer en voz alta se necesita una voz SAPI en español, por ejemplo Microsoft Helena Desktop.

## 2. ZTE instalado y futuras actualizaciones

**El ZTE Blade A452 ya tiene BOBIK 2.5.1 Nightly (código 16) como pantalla de inicio.** Pulsa Inicio para volver al gato. El gato se dibuja con Android Canvas. Las versiones que necesitan WebView no funcionarán mientras siga oculto en este teléfono.

![BOBIK en el ZTE](../nightly/zte25-read-1.png)

Los 16 paquetes de Google que seguían disponibles se ocultaron en el perfil de Android. La cuenta local dejó de figurar en el teléfono. Play Store, la sincronización de Google y «Encontrar mi dispositivo» quedan fuera de servicio. Algunas aplicaciones de Android que requieren WebView pueden fallar. Consulta [el informe y la recuperación](NIGHTLY_REPORT.md#google-en-el-zte) si necesitas reactivarlos. La función opcional de Gemini se ejecuta desde Windows.

Para reinstalar esta versión, conserva los datos con `-r`. Mantén los motores sin alimentación. Con depuración USB autorizada, desde PowerShell en `bobik-compilar`:

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb devices -l
& $adb -s TWZ9KJFYYSUWPFSG install -r '..\APK\BOBIK-2.5.1-NIGHTLY-debug.apk'
& $adb -s TWZ9KJFYYSUWPFSG shell dumpsys package com.example.catface | Select-String 'versionName|versionCode'
```

Comprueba `Success` y `2.5.1-nightly` (código 16). Si Windows detecta otro identificador, usa el del ZTE de la lista. Si hay conflicto de firma, detente antes de perder datos. En API 22 revisa los permisos de cámara y grabación al instalar. Si al pulsar Inicio aparece el selector tras actualizar, selecciona **Bobik → Siempre**. Alternativa para abrir la app por USB:

```powershell
& $adb -s TWZ9KJFYYSUWPFSG shell am start -W -n com.example.catface/.MainActivity
```

## 3. Conectar y hablar

1. PC y teléfono deben estar en la misma red privada. El PC puede estar por Ethernet. La IPv4 observada fue `192.168.0.42`; compruébala con `ipconfig`. Reserva esa IP en el router si puedes.
2. Pulsa con el ratón **☰** arriba a la derecha, o **Start** en el mando. Cambia la IPv4 del PC si es necesario. La IP de la ESP32 es independiente. Marca **Permitir micrófono al PC** y pulsa **Guardar**.
3. Comprueba en el panel la dirección del móvil (la observada en el ZTE fue `192.168.0.79`). Pulsa **Activar «Hey Bobik»**. Los segundos recibidos deben avanzar. Si no conecta, revisa que la WiFi permita comunicación entre dispositivos y que el firewall permita TCP 8769 para ese Python solo en la red privada. No abras el puerto en el router.
4. Di **«Hey Bobik»**, haz una pausa y espera las orejas levantadas. Formula una pregunta breve antes de diez segundos. Una frase corta con activación y pregunta juntas también puede funcionar. Al acabar volverá a esperar la activación. Para parar usa **Apagar micrófono** y, si quieres revocar el permiso local, desmarca la casilla en el móvil y guarda.

Mientras está activo, el móvil envía audio continuo al PC por `ws://` sin cifrar. VAD y Whisper procesan la activación en el PC. Solo los segmentos activados se envían a Google por WSS; una falsa activación también puede enviar sonido. El identificador persistente facilita reconectar, pero no autentica criptográficamente la LAN. Usa una red privada de confianza. Solo se admite un móvil a la vez. Si el PC reinicia el servicio, autoriza otra vez. Si Android se suspende, se cierra el micrófono y el mismo teléfono puede reanudarlo al volver mientras la autorización del servidor siga activa.

![Ajustes con ratón en el ZTE](../nightly/zte25-menu.png)

## 4. Convertirlo en pantalla de inicio y recuperar Android

- Prueba primero que puedes entrar en **☰ → Ajustes de Android**. Después elige **☰ → Pantalla de inicio → Bobik**. En ROM antiguas pulsa Inicio y elige Bobik y **Siempre**. Android inicia la actividad HOME elegida al arrancar. Sin esa selección seguirá iniciándose el launcher anterior.
- Para volver, elige el launcher de fábrica en esa misma pantalla. Si la ROM no tiene selector, ve a Ajustes → Aplicaciones → Bobik → Borrar valores predeterminados y pulsa Inicio. Conserva instalado el launcher original. Con ADB autorizado puedes abrir Ajustes: `& $adb -s TWZ9KJFYYSUWPFSG shell am start -a android.settings.SETTINGS`.
- Para regresar al gato desde otra aplicación pulsa Inicio. Si dejaste Ajustes abierto, Android puede mostrarlo al despertar. El botón de encendido conserva su función. Sin actividad, el gato duerme al minuto y permite el tiempo de apagado configurado en Android. **Pantalla siempre encendida** conserva la pantalla activa en primer plano incluso al dormir el gato. No hay servicio de escucha en segundo plano.
- Comprueba en Ajustes → Seguridad que el bloqueo sea **Ninguno**, si la ROM lo permite. Bobik no cambia un PIN, no elimina políticas del fabricante y no requiere root. El sistema puede exigir desbloqueo según la configuración del teléfono.

## 5. Coche y WiFi

En `firmware/esp32_puente/` copia `secrets.example.h` como `secrets.h` local, ignorado por Git. Configura una WiFi de 2,4 GHz y una contraseña del AP de respaldo de 8–63 caracteres. No compartas el archivo. El firmware existente intenta usar la red de casa y puede abrir `BobikCar` tras unos 12 s sin conexión. Configura una reserva DHCP para `bobik-car` y escribe esa IPv4 en el menú del móvil. En `192.168.4.x` CarLink selecciona `192.168.4.1`. Evita usar esa misma subred en casa. Al cambiar a la red de respaldo puede perderse la voz.

**Primera prueba: ruedas elevadas, espacio despejado y corte físico accesible.** Centra ambos sticks después de cada parada; si el mando no ha enviado un evento neutro, mueve y suelta los sticks con las ruedas levantadas. Verifica parada al soltar, desconectar mando, abrir ajustes, perder foco, suspender, cambiar red y perder paquetes. Comprueba el temporizador de la ESP32 (>400 ms sin órdenes válidas) y la parada al arrancar. Repite con la voz apagada. Si falla una sola parada, corta alimentación. UDP 4210 no autentica órdenes: úsalo solo en red aislada de confianza.

## 6. Compilar y diagnosticar

Desde `bobik-compilar`, entorno de esta máquina:

```powershell
$env:JAVA_HOME='C:\Program Files\Java\jdk-17\jdk-17.0.21.1+2'
Push-Location android
.\gradlew.bat --offline assembleDebug lintDebug
Pop-Location
& "$env:USERPROFILE\Desktop\BOBIK_VOICE\server\.venv\Scripts\python.exe" -X utf8 -m unittest discover -s legacy/voz -p 'test_*.py'
```

Resultado: `android\app\build\outputs\apk\debug\app-debug.apk`. Guarda futuras compilaciones con nombres nuevos. `android/local.properties` admite `bobik.pc` y `bobik.car` para los valores iniciales; los ajustes guardados en Android tienen prioridad.

**Energía de Windows:** se observó suspensión tras 4 h enchufado y 15 min con batería. Mientras Windows duerme el servidor no responde. Si necesitas disponibilidad continua, anota los valores y cambia temporalmente solo la suspensión con corriente en Configuración → Sistema → Inicio/apagado y suspensión. Restablece 4 h después. Puedes apagar la pantalla del PC sin suspenderlo.
