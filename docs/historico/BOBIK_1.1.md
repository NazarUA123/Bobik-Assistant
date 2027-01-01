# BOBIK 1.1 · Guía de prueba

> Edición anterior. Rutas de código y BAT relativos ahora a `legacy/`. [Guía actual](../LAPTOP_QUICKSTART.md) y [mapa del legado](../../legacy/README.md).

El APK de depuración está en `../APK/BOBIK-1.1-debug.apk`. La app comparte identificador con CatFaceApp. Una actualización requiere la misma firma. El APK anterior se conserva.

## PC y móvil

1. En Windows ejecuta `start_all.bat`. Abre `http://127.0.0.1:3000` en el PC. Configura el proveedor y comprueba que responde en el chat. El backend usa `127.0.0.1:8001`. La interfaz incluye los estilos localmente.
2. Para conducir y hablar a la vez, conecta móvil y PC al Wi-Fi `BobikCar`. Si el proveedor necesita Internet, usa otra conexión en el PC, por ejemplo Ethernet, y comprueba que siga teniendo Internet. Para probar solo voz basta una red privada común.
3. Ejecuta `voz_pc.bat` **después de configurar el proveedor**. Introduce la IPv4 del PC en esa red. En BobikCar suele ser `192.168.4.x`; `192.168.4.1` es el ESP32. Si cambias de proveedor, reinicia el servicio de voz. Usa solo una red privada de confianza: `ws://` no cifra el código ni el audio. No abras el puerto 8765 a Internet.
4. En la app pulsa **PC** o **Start**. Introduce la IPv4 y el código de ocho cifras de la consola. Si el táctil falla puedes usar teclado y ratón. Solo la IP queda guardada. El código cambia al reiniciar el servicio.
5. Mantén **A** o el botón de voz para grabar. Tras conceder permiso, vuelve a pulsar. Suelta para enviar hasta 30 segundos. Vosk transcribe en el PC y el texto pasa al proveedor configurado. Android lee la respuesta con la voz española instalada; si falta, intenta mostrar el texto. Al perder el foco se cancela la captura. La conversación de voz dura hasta la desconexión.
6. Comprueba primero el mando con las ruedas levantadas. Verifica la parada al soltar el mando, perder el foco y desconectar el enlace. Los motores reciben órdenes directas por UDP al ESP32, puerto 4210. El servicio de voz no recibe telemetría ni controla los motores.

## Instalación y comprobaciones

Esta copia incluye `.venv` y `src/models/vosk-model-small-es-0.42` locales, excluidos de Git. En otro equipo instala Python 3.11 y Node.js 20 o superior, ejecuta `start_all.bat` y extrae el [modelo español oficial](https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip) en `src/models/`. El dictado web usa el micrófono del navegador y la lectura usa síntesis del sistema. La API independiente de Piper requiere su ejecutable.

En PowerShell desde `bobik-compilar`:

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest src/backend/tests -q
node --test src/frontend/tests/chat.test.js
npm.cmd --prefix src/frontend run build
.\android\gradlew.bat -p android assembleDebug lintDebug
```

El chat usa eventos SSE con JSON `{"text":"..."}` o `{"error":"..."}`. Actualiza cliente y servidor juntos. El borrado afecta a la sesión seleccionada. No se han modificado los historiales anteriores.
