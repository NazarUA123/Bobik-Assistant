# Entrega de instaladores — 01/01/2027

Los puntos de entrada de la raíz instalan **Server 2**, el servicio actual del
proyecto Android 2.10.4-bilingual26. No instalan la aplicación web histórica `legacy/src/`.
La APK se instala por separado desde la publicación de GitHub.

## Windows 10/11

Requisitos previos: Python 3.11–3.13, Node.js 20.19+ de la rama 20 o >=22.12 y npm.
Usa una consola normal, sin administrador, desde la raíz del repositorio:

```powershell
# Comprobación previa, sin instalar ni inicializar la base de datos
.\install.bat -Full -Check
# Dependencias de Server 2, audio, detector BOBIK y pasarela móvil
.\install.bat -Full
# Inicio del servicio actual: backend 8000, panel 3000
.\start.ps1
```

Alternativa PowerShell: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File
.\install.ps1 -Full`. Bypass solo se aplica a ese proceso; no cambia la política
global. `-Python "C:\ruta con espacios\python.exe"` selecciona el intérprete al
crear un entorno nuevo. Una ruta explícita inválida produce error. El entorno
existente `server2/.venv` se reutiliza solo si contiene Python 3.11–3.13 y pip;
el instalador no lo borra ni lo sustituye automáticamente.

Sin opciones se instalan backend y frontend. `-Audio` añade Whisper, Piper y
sounddevice. `-Full` incluye `-Audio` más `requirements-wakeword.txt` y
`requirements-mobile.txt`; estas dependencias adicionales pueden ser grandes.
`-Help` muestra las opciones. La salida distinta de cero se conserva en `.bat`.
La instalación detiene el flujo ante un error y conserva la carpeta de trabajo
del usuario. Una instalación fallida puede dejar dependencias parciales; corrige
el problema y vuelve a ejecutar el instalador.

## Linux/macOS y WSL

Los requisitos de versión son los mismos. Instala Python con sus componentes
`venv`/`ensurepip` y pip mediante el procedimiento de tu distribución. Usa Python
y Node nativos del sistema Linux dentro de WSL, no los ejecutables de Windows.

```bash
bash install.sh --full --check
bash install.sh --full
# Opciones: --audio, --python "/ruta con espacios/python3", --help
```

El script usa `server2/.venv/bin/python`, instala las mismas listas de requisitos,
ejecuta `npm ci` y compila el frontend. Rechaza Git Bash/Cygwin: en Windows usa
`install.bat`. Un entorno virtual Windows no se puede reutilizar en Linux; prepara
un checkout distinto para cada sistema. No elimina entornos incompatibles.

Arranque del servicio actual desde la raíz del repositorio en **dos terminales**:

```bash
# Terminal 1
cd server2
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

```bash
# Terminal 2
cd server2/frontend
npm run preview -- --host 127.0.0.1 --port 3000 --strictPort
```

Abre <http://127.0.0.1:3000>; Ctrl+C detiene cada servicio en su terminal. El
frontend configurado dirige `/api` al backend 8000. No uses `scripts/start.sh`
para este flujo: pertenece a la aplicación histórica en `legacy/src/` (backend 8001), con entorno propio `legacy/.venv/`.

**Límite funcional:** Server 2 protege credenciales con Windows DPAPI. En
Linux/macOS no se pueden guardar/leer claves de proveedores, secretos de Google
Calendar ni usar la pasarela HTTPS móvil actual. Ollama puede usarse sin clave de
API si se configura y dispone de un modelo local. No se ha implementado un
adaptador Secret Service. Instalar `--full` no elimina este límite. La instalación
real en Linux/macOS y las bibliotecas nativas de audio quedan por validar; pueden
necesitar PortAudio u otros componentes instalados expresamente por el usuario.

## Modelos, móvil y datos

Ningún instalador descarga modelos, instala Python/Node/Ollama globalmente, inicia
micrófonos, abre puertos ni empareja el móvil. Durante una instalación real se
descargan paquetes, se construye la interfaz y se inicializa la configuración y
SQLite de Server 2. `-Check`/`--check` solo comprueban requisitos previos; no
certifican acceso a Internet, disponibilidad de todos los paquetes, espacio en
disco ni funcionamiento físico del dispositivo.

Descarga explícita opcional de Whisper y voces española/ucranianas desde
`server2`, después de instalar `-Audio` o `-Full`:

```powershell
.\.venv\Scripts\python.exe scripts\download_models.py --whisper --piper-spain-female --piper-ukrainian-voices
```

En Linux/macOS sustituye el ejecutable por `.venv/bin/python`. Es una descarga de
cientos de MB. Las voces se eligen después en Ajustes → Voz local. `--piper`
descarga la voz española DaveFX original, en lugar de la opción Sharvard del
ejemplo. El script verifica archivos descargados y no sobrescribe modelos
existentes cuyo hash difiere del esperado.

La activación BOBIK también requiere un modelo personalizado de palabra de
activación y los archivos `melspectrogram.onnx` y `embedding_model.onnx` en
`server2/models/wakeword/`. No los inventa ni descarga el instalador; instalar
openWakeWord no equivale a disponer de un detector preparado. Consulta la
[guía móvil](MANOS_LIBRES_MOVIL.md) y la [conexión móvil](MOBILE_CONNECTION.md)
para emparejamiento, permisos y validación física. Conserva datos, configuración,
grabaciones y modelos locales fuera de Git.

## Archivos y comprobaciones

- `install.bat`: entrada Windows, rutas con espacios, opciones y salida de error.
- `install.ps1`: delegación de opciones al instalador de Server 2.
- `server2/install.ps1`: requisitos previos, entorno existente, opciones `-Full`
  y `-Check`, restauración del directorio y fallos explícitos.
- `install.sh`: instalador Bash del Server 2 actual y ayuda de arranque Linux.
- `server2/requirements-lock.txt` y `requirements-audio-lock.txt`: marker de
  plataforma para `win32_setctime`; versiones restantes conservadas.
- `.gitattributes`: LF para `install.sh`, CRLF para `install.bat`.
- Este documento y [revisión de instaladores](INSTALLER_REVIEW.md).

Verificación realizada: análisis sintáctico de ambos scripts PowerShell y
`bash -n install.sh`, sin instalar dependencias. Comprobación real de
`install.bat -Full -Check` aprobada con Windows PowerShell 5.1: código 0, carpeta
de trabajo y base de datos conservadas. Python explícito inválido devuelve 1.
La revisión independiente comprobó el flujo Bash en una carpeta con espacios
con herramientas simuladas: `--check` sin mutaciones, `--full` completo y fallos
de pip/npm que detienen el flujo conservando los códigos 23/37. Los detalles y
límites constan en el documento enlazado. No se ejecutó una instalación limpia ni se
descargaron modelos como parte de esta entrega. La compilación frontend y las
dependencias existentes no demuestran una instalación nueva en otro portátil.

Próximos pasos: probar desde un checkout limpio en un segundo Windows y Linux,
instalar las dependencias elegidas, preparar modelos explícitamente y verificar
el recorrido móvil real. Para Linux/macOS, implementar y revisar el adaptador de
credenciales antes de ofrecer paridad con Windows.
