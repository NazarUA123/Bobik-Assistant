# Android nativo: USB y Wi-Fi

El cliente nativo `Server2Client` usa los endpoints reales de Server 2: sesión local, chat SSE, Whisper y Piper. Mantiene el modo de servidor WebSocket anterior como opción separada. No usa una pestaña de navegador y no contiene claves de proveedores. La grabación solo empieza al pulsar su botón; no constituye todavía un servicio Android de wake word en segundo plano.

## USB

1. Arranca BOBIK con `start.ps1`.
2. Conecta el móvil con Depuración USB autorizada. `start.ps1` prepara la redirección y vigila la reconexión USB automáticamente.
3. En Ajustes Android desmarca Servidor antiguo y WiFi, guarda y abre Conversar con Server 2.

`adb reverse tcp:8000 tcp:8000` conecta localhost del móvil al PC; el backend continúa ligado a 127.0.0.1. El script no activa el micrófono ni envía órdenes al coche.

## Wi-Fi privada con HTTPS

Con PC y móvil en la misma red, desde `server2`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-mobile.txt
.\pair-mobile.ps1 -ListenAddress 192.168.0.42
.\start-remote.ps1 -ListenAddress 192.168.0.42
```

Usa la IPv4 real del PC si cambia; la dirección indicada fue detectada en Ethernet durante esta revisión. El certificado exige que coincida con la dirección configurada. La primera orden es solo para instalar la dependencia opcional, ya instalada en este equipo.

La ventana local de emparejamiento muestra URL, huella SHA256 y token de dispositivo. Copia esos tres campos en Ajustes Android, activa WiFi y guarda. No copies tu API key de NVIDIA: permanece protegida en el PC. El token se cifra en AndroidKeyStore compatible con API 22 y en el servidor solo se conserva su hash. Caduca en 90 días. El certificado dura un año y su clave privada está cifrada con contraseña protegida por DPAPI.

El cliente verifica la huella del certificado, su vigencia y el hostname con el verificador del sistema. La pasarela exige HTTPS y Bearer en cada petición; permite solo chat, audio, estados y las rutas concretas de consulta, muestras y entrenamiento de calibración de wake word. No expone ajustes, claves, automatización ni una sesión anónima remota. La pasarela se liga únicamente a la IP privada indicada, puerto 9443. El acceso remoto permanece apagado hasta configurarlo expresamente.

Para recordar WiFi en los siguientes arranques, desde `server2`:

```powershell
.\start-remote.ps1 -ListenAddress 192.168.0.42 -SaveForStartup -ConfigureOnly
```

Ya está configurado en este equipo por petición del usuario. Basta ejecutar `start.ps1`: inicia web, backend y pasarela HTTPS, y vigila USB. La preferencia local `data/mobile-startup.local.json` no contiene secretos y queda excluida de Git. Antes de iniciar valida IP local, certificado, clave DPAPI y un emparejamiento vigente. Una IP distinta necesita ajustar la dirección y renovar explícitamente el certificado. `start.ps1 -DisableWifi` desactiva la preferencia; para cerrar una pasarela existente hay que cerrar su lanzador. `-NoUsb` omite ADB y `-MobileSerial SERIAL` fija un dispositivo. Se conservan otras redirecciones. `scripts/connect-mobile-usb.ps1 -Watch` ofrece vigilancia USB por separado.

No hay apertura automática del firewall, UPnP ni reenvío de puertos del router. Si Windows bloquea el acceso, autoriza únicamente TCP 9443 desde la subred local y en perfil privado. No abras 8000 a la red. Esta configuración es para la red local; el acceso desde Internet requerirá VPN o una solución adicional.

Listar dispositivos o revocar uno, desde `server2`:

```powershell
.\.venv\Scripts\python.exe scripts/mobile_access.py --list
.\.venv\Scripts\python.exe scripts/mobile_access.py --revoke ID_DEL_DISPOSITIVO
```

La revocación impide nuevas peticiones; una respuesta ya en curso se detiene con el botón Detener o al cerrar su conexión. La app renueva la sesión USB cuando opera; el token WiFi no se renueva silenciosamente. La nueva APK comprueba el estado cada 15 segundos cuando está inactiva y reintenta fallos de conexión con esperas de 1 a 30 segundos. Conserva el transporte seleccionado; nunca reenvía mensajes o grabaciones fallidos ni abre el micrófono al reconectar. Estos reintentos pertenecen al cliente de la app activa y no equivalen a un servicio Android permanente.

## Muestras de voz para openWakeWord

La calibración de Ajustes Android permite grabar explícitamente muestras con el micrófono nativo y enviarlas al PC por USB o por la conexión Wi-Fi TLS emparejada. Necesita al menos 20 muestras con BOBIK y 20 sin BOBIK; cada captura dura como máximo 4 segundos. El PC entrena el candidato en CPU, sin nube ni activación automática. Consulta [las instrucciones de grabación, evaluación y selección del candidato](../server2/docs/WAKEWORD_LOCAL.md#grabar-desde-el-micrófono-android-nativo). Esto no habilita un detector Android de wake word en segundo plano.

## Verificación y límites

La pasarela tiene pruebas de autorización, rutas prohibidas, expiración, revocación, límite de cuerpo y propagación SSE con transporte HTTP aislado. También se ejecutó un handshake TLS real con comprobación de certificado y rechazo sin token. Después se confirmó el estado conectado del ZTE Blade A452 real por USB y por WiFi TLS.

La APK posterior con reintentos automáticos compila y pasa lint (0 errores, 12 avisos). El teléfono dejó de aparecer en ADB justo antes de instalar esta revisión; actualización y prueba física de pérdida/recuperación pendientes de reconectarlo. No se ha probado una conversación completa con micrófono en esta revisión. El servicio Android de wake word en segundo plano sigue pendiente.
