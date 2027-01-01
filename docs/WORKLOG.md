# Registro de trabajo de agentes

Cada tarea debe añadir una entrada con resultado y pruebas reales. Conserva el historial; los cambios de estado deben quedar fechados.

## 2027-01-01 — Preparación de publicación completa

Petición: reemplazar el contenido de `NazarUA123/Bobik-Assistant` por el proyecto actual, entregar APK en Releases, instaladores Windows/Linux e instrucciones permanentes para agentes.

En curso: preparación en copia aislada para conservar el índice y los cambios locales; revisión de exclusiones de secretos/datos y pareja de implementación/revisión de instaladores. Se incorpora `AGENTS.md` y referencias portables `PROJECT_STATE.md`, `WORKLOG.md`, `NEXT_STEPS.md`.

La sustitución se hará mediante un commit sucesor del estado remoto, conservando su historia. La publicación y Release no deben marcarse terminadas hasta consultar el contenido remoto y verificar sus archivos y hashes.


### Preparación validada

Pareja `installers_impl`/`installers_review`: instaladores raíz `.bat`/`.sh` para Server2, `-Full`/`--full` para audio+wakeword+móvil y modo comprobación sin instalar. Corregido quoting PowerShell5.1 y marcadores Windows en los dos locks Python. Windows `install.bat -Full -Check` aprobado desde carpeta ajena, ruta Python inválida rechazada y base de datos intacta. Sintaxis y flujo Bash probado con herramientas simuladas y rutas con espacios; errores pip/npm detienen el proceso. `pip check` y build frontend existentes aprobados. No instalación limpia ni Linux real. Detalle en `INSTALLER_DELIVERY.md` y `INSTALLER_REVIEW.md`.

Pareja root/`publication_review`: fuente y APK revisadas sin identificar credenciales incrustadas; identificados y excluidos SQLite, DPAPI, clave TLS, grabaciones personales, modelos/cachés/compilaciones. Capturas históricas no revisadas íntegramente se excluyen del paquete, manteniendo documentación textual y assets de la aplicación. Exportador `scripts/prepare_publication.py` respeta ignores, comprueba rutas y rechaza firmas fuertes de secretos. `docs/LAPTOP_QUICKSTART.md` preparado por el revisor, con instalación y continuidad.

README principal actualizado; anterior preservado en `docs/historico/README_PRE_PUBLICACION.md`. Nuevos registros permanentes exigidos por AGENTS.md. La publicación remota y los hashes de descargas se verificarán al terminar la subida; no hay nueva instalación del móvil.
