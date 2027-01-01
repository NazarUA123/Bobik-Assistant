# Estructura del repositorio

Para continuar en otro equipo, empieza por [LAPTOP_QUICKSTART.md](LAPTOP_QUICKSTART.md). El estado vigente y las tareas pendientes están en [PROJECT_STATE.md](PROJECT_STATE.md) y [NEXT_STEPS.md](NEXT_STEPS.md).

| Ruta | Uso |
|---|---|
| [server2/](../server2/README.md) | Servidor actual, web de administración y cliente web, voz y pruebas del producto. |
| [android/](../android/) | Aplicación Android actual y su proyecto Gradle. |
| [firmware/](../firmware/README.md) | Código del coche ESP32 e instrucciones de hardware. |
| [scripts/](../scripts/) | Herramientas de preparación, diagnóstico y pruebas; los `install.*` y `start.*` de esta carpeta pertenecen al legado, según se explica abajo. |
| [docs/](./) | Estado del proyecto, instalación, informes y documentación; [media/](media/) contiene la portada y capturas actuales. |
| [legacy/](../legacy/README.md) | Versiones anteriores, demos originales, voz Nightly y arranques antiguos. |
| [AGENTS.md](../AGENTS.md) | Instrucciones permanentes para agentes. |
| [README.md](../README.md) | Presentación y acceso principal en GitHub. |
| `install.bat`, `install.ps1`, `install.sh`, `start.ps1` | Instalación e inicio del Server 2 actual desde la raíz. |

## Qué cambió de sitio

`src/`, `versiones/`, `voz/`, los tres HTML originales, `dibujo-cara-gato.txt`, `BOBIK_LIVE.bat`, `BOBIK_SERVER.bat`, `start_all.bat`, `voz_pc.bat` y `desplegar_servidor.sh` se trasladaron juntos a `legacy/`. El [mapa del legado](../legacy/README.md) explica las rutas históricas y sus límites de ejecución.

`INICIO_RAPIDO_WINDOWS.md` y `NIGHTLY_REPORT.md` están ahora en [historico/](historico/). Conservan informes de versiones anteriores; la instalación actual se describe en [LAPTOP_QUICKSTART.md](LAPTOP_QUICKSTART.md).

Los scripts históricos `scripts/install.ps1`, `scripts/install.sh`, `scripts/start.ps1` y `scripts/start.sh` conservan su ubicación, pero trabajan con `legacy/src/` y un entorno separado `legacy/.venv/`. No sustituyen a los instaladores de la raíz. `scripts/verificar_proyecto.py` pertenece a la entrega Nightly antigua. El código actual de Android y Server 2 permanece en sus directorios originales.

Las carpetas de datos, entornos, modelos, cachés y compilaciones que pueda mostrar una copia local no forman parte del árbol de fuentes publicado. La reorganización no los elimina; se mantienen las exclusiones de publicación. No se ha validado una instalación limpia ni un arranque de servicios históricos con este cambio.
