# BOBIK desde otro portátil

## Opción inmediata: usar el servidor que ya está encendido

No necesitas instalar el servidor en el portátil si puedes conectarte a la misma red local que el PC original.

1. Mantén BOBIK iniciado en el PC original y conecta el portátil a la misma LAN.
2. Abre **https://192.168.0.42:9443** en el navegador del portátil. Es una dirección privada; no funciona desde otra red sin una conexión adicional configurada.
3. El navegador necesita confiar en el certificado público del servidor, **BOBIK-LAN.cer**. Obtén ese certificado del PC original y verifica su huella antes de instalarlo como certificado de confianza en el portátil. No copies ninguna clave privada ni desactives la validación HTTPS. Si el certificado no corresponde a esa IP, ha caducado o un antivirus lo sustituye, corrige el problema antes de continuar.
4. En una consola del **PC original**, desde la carpeta del proyecto, genera un código local:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\server2\scripts\pair-browser.ps1
   ```

5. Introduce el código en la web del portátil. Es de un solo uso y dura diez minutos. Autoriza el micrófono del navegador solo cuando quieras usar voz.

El PC original sigue procesando la conversación y la voz; debe permanecer encendido. Sus ajustes y credenciales se administran localmente en ese PC. Un emparejamiento de navegador es independiente del emparejamiento Android. Si cambia la IP del servidor, hay que actualizar la dirección y el certificado. Consulta [la conexión móvil y HTTPS](MOBILE_CONNECTION.md) para el alcance de la pasarela.

## Instalar un servidor propio en Windows

Necesitas Internet, **Python 3.11–3.13**, **Node.js 20.19+ de la rama 20 o 22.12+** con npm y espacio para dependencias y modelos. El instalador no instala Python, Node ni Ollama globalmente.

Descarga el proyecto de una de estas formas:

- [Repositorio GitHub](https://github.com/NazarUA123/Bobik-Assistant): **Code → Download ZIP**, extrae la carpeta completa y abre PowerShell en ella.
- Con Git:

  ```powershell
  git clone https://github.com/NazarUA123/Bobik-Assistant.git
  cd Bobik-Assistant
  ```

Desde la raíz descargada, comprueba los requisitos y después instala:

```powershell
.\install.bat -Full -Check
.\install.bat -Full
```

`-Check` solo comprueba requisitos. `-Full` prepara Server 2, la interfaz y las dependencias de audio, activación y pasarela móvil; los modelos y los emparejamientos se preparan aparte. Si necesitas elegir un Python concreto, usa el parámetro `-Python` con la ruta completa de su ejecutable.

Descarga explícitamente Whisper y las voces desde `server2`:

```powershell
cd server2
.\.venv\Scripts\python.exe scripts\download_models.py --whisper --piper-spain-female --piper-ukrainian-voices
cd ..
```

Esto descarga Whisper, la voz española Sharvard y las voces ucranianas Tetiana, Mykyta y Lada. Para la voz española Davefx original, el descargador también acepta `--piper`. No se incluyen modelos en el repositorio. La activación personalizada «BOBIK» necesita además su modelo entrenado y los modelos de características; instalar dependencias no deja esa función calibrada.

Inicia desde la raíz:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

El panel local abre en **http://localhost:3000** y el backend escucha en **127.0.0.1:8000**. Mantén la consola abierta; **Ctrl+C** cierra los procesos iniciados por BOBIK. La opción de PowerShell se aplica solo a esa ejecución. Si un puerto ya está ocupado, comprueba qué aplicación lo usa antes de iniciar otra instancia.

En **Ajustes**, habilita tu proveedor, introduce tu propia clave si es una API externa, comprueba el catálogo y elige tu modelo. Si usas Ollama, instala y selecciona un modelo en tu propia instancia. En **Voz local**, selecciona las voces descargadas y pulsa **Guardar voz**.

Las claves, cuentas Google, conversaciones, certificados, grabaciones y preferencias del PC de desarrollo no se distribuyen. Las credenciales DPAPI pertenecen al usuario de Windows que las creó: configura tus propias claves en el portátil. No copies carpetas de datos ni credenciales cifradas para intentar trasladar la configuración. Un servidor nuevo tampoco hereda el HTTPS ni los emparejamientos del servidor original.

## APK Android y continuidad del trabajo

Para el Chromebook Linux Mint con4 GB, sigue [BOBIK Lite](LITE.md). Para restaurar la copia privada de un USB en Windows o Linux, sigue [USB_MIGRATION.md](USB_MIGRATION.md); esa copia se entrega por separado y contiene tus datos personales.

La entrega publicada es [v2.10.4-bilingual en GitHub Releases](https://github.com/NazarUA123/Bobik-Assistant/releases/tag/v2.10.4-bilingual). Descarga allí la **APK debug** y verifica el SHA256 publicado junto al archivo. Es un cliente Android; no instala el servidor en el portátil. Sigue [la guía de conexión Android](MOBILE_CONNECTION.md) para USB o Wi-Fi HTTPS y crea el emparejamiento de esa instalación.

Para continuar el desarrollo con un agente, abre la carpeta completa del proyecto y lee primero [AGENTS.md](../AGENTS.md), [el estado](PROJECT_STATE.md), [las últimas entradas del registro](WORKLOG.md) y [los próximos pasos](NEXT_STEPS.md). El producto actual vive en `server2/` y `android/`; las carpetas anteriores conservan referencias históricas.

**Límite de validación:** esta guía se contrastó con los comandos del proyecto; no representa una instalación limpia probada en este portátil. La descarga completa, el arranque, el certificado, el micrófono y el audio deben comprobarse en el equipo de destino.
