# Llevar BOBIK en un USB

Esta migración privada copia **las claves API actuales, ajustes, conversaciones, recetas, compra y avisos web guardados en SQLite**, junto con todos los modelos presentes de Whisper/Piper y activación. Si existe `server2/models-lite/`, también lo incluye. No requiere volver a descargar esos modelos en el portátil. Las dependencias Python/Node se instalan en el equipo de destino; los entornos virtuales Windows no funcionan en Linux.

El usuario ha elegido expresamente una entrega USB **sin cifrar**, para que funcione sin contraseña en Windows y Linux. `credentials.json` contiene las claves API legibles y `bobik.db` los datos privados. Conserva esa carpeta fuera de repositorios y servicios públicos. Una persona con acceso al USB puede leerlos. Los comandos de exportación mantienen el cifrado como opción predeterminada para otras copias.

No se trasladan emparejamientos Android/web, sesiones, claves privadas de HTTPS, registros, grabaciones personales, cachés ni entornos. El portátil deberá emparejar sus clientes y preparar su propio HTTPS si necesita LAN. La agenda local del teléfono no está en la base de datos del servidor. Google solo se traslada si sus credenciales ya existían; copiar datos no conecta una cuenta nueva.

## Restaurar en Linux Mint, perfil Lite recomendado

Copia primero **la carpeta completa del proyecto** a tu carpeta personal; no trabajes directamente sobre el USB. El ejemplo supone que la carpeta privada del USB se llama `BOBIK-PORTATIL/copia-privada`. Sustituye su ruta por la que muestre tu gestor de archivos. La entrega preparada incluye `CONFIGURAR_LINUX_LITE.sh` y `CONFIGURAR_WINDOWS.bat`, que realizan los pasos de copia, instalación y restauración automáticamente.

Desde la raíz del proyecto:

```bash
bash install.sh --lite
server2/.venv-lite/bin/python scripts/import_usb.py /media/TU_USUARIO/TU_USB/BOBIK-PORTATIL/copia-privada --lite
server2/.venv-lite/bin/python scripts/start_usb.py --lite
```

Abre **http://localhost:8000/app** para el gato y **http://localhost:8000/** para Ajustes. El modo Lite sirve web y API en un único proceso. La importación crea `server2/data-usb-lite/`, conserva la configuración del proveedor/modelo y cambia **solo la selección de voces de la nueva copia** a español México Ald x_low y ucraniano Lada x_low. No modifica los ajustes del PC original. Whisper usa los modelos Lite. Consulta [LITE.md](LITE.md) para requisitos, límites y pruebas disponibles.

La copia privada permite usar las claves importadas en Linux mediante un almacén explícito del perfil USB, sin alterar el almacenamiento DPAPI del servidor normal. Si elegiste el modo sin cifrar, también se guardan sin cifrar en la carpeta privada del portátil. El servidor sigue limitado a localhost. Esto no habilita la pasarela HTTPS Android en Linux.

`install.sh --lite` descarga los modelos ligeros para una instalación nueva. Si ya tienes la carpeta de modelos del USB, puedes copiarlos a `server2/models-lite/` antes de instalar; el descargador reutiliza los archivos presentes. La restauración verifica hashes de los modelos y se niega a sustituir uno distinto.

## Restaurar en Windows

Desde la raíz de la copia del proyecto:

```powershell
.\install.bat -Full
.\server2\.venv\Scripts\python.exe scripts\import_usb.py F:\BOBIK-PORTATIL\copia-privada
.\server2\.venv\Scripts\python.exe scripts\start_usb.py
```

Abre **http://localhost:3000** o **http://localhost:3000/app**. La importación utiliza `server2/data-usb/`, sin reemplazar `server2/data/`. Para arrancar la copia migrada usa siempre `start_usb.py`; el arranque normal utiliza los datos normales. Si los puertos 8000 o 3000 ya están ocupados, el lanzador se detiene sin cerrar otros servicios.

La APK se instala aparte desde la carpeta de entrega o GitHub Releases. No desinstales una aplicación con datos para resolver una firma distinta.

## Crear otra copia privada

En el PC de origen, usando la sesión Windows propietaria de las claves DPAPI:

```powershell
.\server2\.venv\Scripts\python.exe scripts\export_usb.py F:\BOBIK-PORTATIL\copia-privada --plaintext
```

El destino debe ser una carpeta nueva fuera del repositorio. La herramienta crea un snapshot SQLite consistente, quita sesiones de acceso de la copia y copia los modelos con inventario SHA256. No muestra claves en la consola ni cambia la configuración original. Las carpetas de entrega de fuentes y APK se preparan aparte.

Si prefieres una copia cifrada AES-256-GCM:

```powershell
.\server2\.venv\Scripts\python.exe scripts\export_usb.py F:\BOBIK-USB-CIFRADO --recovery-file C:\ruta-privada\clave-recuperacion.txt
```

La clave se genera en un archivo separado **fuera de la carpeta USB** y nunca se imprime. Para restaurar, `import_usb.py` pide la clave de forma oculta; también admite `--key-file RUTA_LOCAL`. El arranque pide la clave de nuevo en cada ejecución y guarda los cambios de credenciales cifrados. Esta variante requiere `cryptography` en el entorno Python; no inventa cifrado propio ni modifica el cifrado DPAPI original.

## Comprobaciones realizadas

Siete pruebas automatizadas con datos sintéticos: copia/restauración cifrada y explícita sin cifrar, persistencia del almacén, clave equivocada, alteraciones de archivos, rechazo de rutas fuera del destino, conservación de datos/modelos existentes y voces Lite solo en la copia nueva. Sintaxis Python aprobada. Estas comprobaciones no equivalen a una instalación limpia de Linux Mint ni a una prueba de audio físico en el Chromebook. La entrega USB real y sus hashes se registran por separado al copiarla.
