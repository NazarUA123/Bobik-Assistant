# Revisión de instaladores Windows y Linux

Fecha: 31/12/2026. Alcance: `bobik-compilar/`. No se modificó la copia `bobik-android/`.

## Alcance de la entrega

- El instalador de la raíz prepara **Server 2** (`server2/`, backend 8000 y panel 3000), que corresponde al flujo Android actual.
- Los instaladores de `scripts/` preparan la aplicación web histórica independiente de `legacy/src/` (backend 8001), con entorno propio `legacy/.venv/`. No son intercambiables con Server 2; esta revisión precede a la reorganización de carpetas.
- La APK es un artefacto Android independiente. Instalar el servidor de escritorio no instala ni compila automáticamente la APK.
- Se conservan los cambios de trabajo existentes. Esta revisión no realiza commits, pushes ni instalaciones globales.

## Observaciones comunicadas al implementador

1. Las rutas deben admitir espacios y funcionar desde otra carpeta; este proyecto está dentro de `BOBIK CAR`.
2. El modo de comprobación debe validar herramientas y archivos sin instalar paquetes, crear entornos, descargar modelos ni inicializar bases de datos.
3. Deben propagarse los errores de Python/npm hasta el `.bat` y los wrappers; un resumen de éxito no debe aparecer después de un fallo.
4. Un Python indicado explícitamente debe fallar con un mensaje útil si no es válido; también debe comprobarse la versión del entorno ya existente.
5. Los archivos shell necesitan finales LF y verificación de sintaxis Bash. Git Bash permite comprobar la sintaxis desde este PC, pero no demuestra compatibilidad con un Linux real.
6. Server 2 almacena claves con Windows DPAPI. En Linux todavía no existe adaptador Secret Service: Ollama local puede usarse sin API key, pero guardar/recuperar claves de proveedores externos y Google Calendar requiere trabajo adicional. No debe anunciarse paridad funcional completa.
7. Los locks originales incluyen `win32_setctime` sin marcador de plataforma. Se recomendó limitarlo a Windows para no arrastrar una dependencia específica del sistema en Linux. No se ha demostrado un fallo de instalación Linux de ese paquete; es una corrección de precisión de plataforma.
8. El lock del frontend Server 2 contiene Vite 6.4.6. Debe distinguirse la política de Node elegida por el instalador de los requisitos de versiones de otros frontends del repositorio.
9. El audio local necesita modelos descargados por separado. Linux también puede necesitar bibliotecas del sistema (por ejemplo PortAudio); no se deben instalar paquetes globales automáticamente.
10. `-Audio`/`--audio` prepara STT/TTS, pero los requisitos de activación BOBIK (`requirements-wakeword.txt`, `openwakeword` y modelos) y pasarela WiFi (`requirements-mobile.txt`, `cryptography` y credenciales DPAPI) son adicionales. No debe presentarse una instalación nueva como manos libres/WiFi Android completamente configurados. La dependencia DPAPI también limita la pasarela WiFi en Linux.

## Evidencia inicial

- Sistema de validación: Windows con PowerShell 7, Node 24.14.1, npm 11.11.0, Python local Server 2 3.12.11 y Git Bash 5.2.37.
- `bash -n scripts/install.sh scripts/start.sh`: aprobado antes de la nueva entrega; esto solo verifica sintaxis.
- `git ls-files --eol` detectó finales mezclados en los scripts shell anteriores y CRLF en `android/gradlew`; la normalización se coordina con el implementador y el responsable de publicación.
- `server2/.venv/Scripts/python.exe -m pip check`: aprobado, sin dependencias rotas en el entorno existente.
- `npm.cmd run build` desde `server2/frontend`: aprobado, TypeScript y Vite 6.4.6 construyen 1843 módulos. Se usaron las dependencias ya instaladas; no es evidencia de una instalación limpia.

## Validación de la entrega

Implementación revisada: `install.bat`, `install.ps1`, `server2/install.ps1` e `install.sh`. Se añadieron `-Full`/`--full` para instalar juntos audio, wake word y pasarela móvil; los modelos y el emparejamiento siguen siendo explícitos. Los dos locks limitan ahora `win32_setctime` a Windows. Los instaladores legacy de `scripts/` se conservan.

| Comprobación | Resultado y alcance |
|---|---|
| Parser PowerShell y `bash -n install.sh` | Aprobados. |
| `install.bat -Check -Full` con Windows PowerShell 5.1 desde la carpeta superior | Salida 0. Ruta con espacios correcta; carpeta actual y fecha de modificación de `server2/data/bobik.db` sin cambios. Usa el entorno Python existente. |
| `install.bat -Check -Python "C:/does not exist/python.exe"` | Salida 1 y mensaje útil. No se ignora el Python explícito aunque exista un entorno. |
| `bash install.sh --help` | Salida 0; muestra opciones y limitación DPAPI. |
| `bash install.sh --python`, `--unknown` | Salida 1 para argumento incompleto y opción desconocida. |
| `bash install.sh --check` bajo Git Bash | Salida 1 deliberada: remite a Windows `.bat` o Python/Node nativos de WSL. |
| Fixture temporal del shell, modo `--check --full` | Aprobado sin crear `.venv`/datos ni invocar instalaciones. |
| Fixture temporal del shell, instalación `--full` | Aprobado: crea entorno simulado, usa los requisitos base/audio/wakeword/móvil y ejecuta npm ci/build e inicialización en orden. Rutas del proyecto y Python con espacios. |
| Fixture temporal: fallo de pip | Conserva salida 23, no ejecuta npm después del fallo. |
| Fixture temporal: fallo de npm ci | Conserva salida 37, no construye frontend ni inicializa datos después del fallo. |

El fixture ejecutó el script real con Python, Node y npm simulados bajo Git Bash y `OSTYPE=linux-gnu`; verifica el flujo, las comillas y la propagación de errores. **No demuestra instalación de paquetes ni compatibilidad con Linux real.** No descargó modelos ni dependencias.

Se encontró un fallo real en la primera versión Windows: PowerShell 5.1 quitaba comillas de la expresión `node -e` y Node recibía `split(.)`. El implementador lo corrigió usando comillas simples dentro de una cadena PowerShell con comillas dobles. La comprobación completa Windows anterior aprobó después de esa corrección.

## Próximas verificaciones

1. Ejecutar una instalación limpia Windows con `install.bat -Full` y conexión a los repositorios de paquetes; el entorno existente no sustituye esa prueba.
2. Ejecutar en Linux real `bash install.sh --check`, `bash install.sh --full`, el arranque documentado en dos terminales y una conversación con Ollama local. Revisar paquetes del sistema necesarios para audio.
3. Preparar modelos y emparejamiento por separado, y verificar el recorrido APK → servidor → audio en un dispositivo real. La instalación de dependencias no demuestra esa integración.
4. Implementar y validar el adaptador de credenciales Linux antes de declarar disponibles API keys, Google Calendar y pasarela WiFi con paridad Windows.

No se realizó instalación limpia con descargas, ejecución en Linux real, commit, push ni instalación global durante esta revisión.
