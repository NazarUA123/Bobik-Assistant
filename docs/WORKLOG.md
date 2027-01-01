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


### Publicación completada y comprobada

Repositorio: https://github.com/NazarUA123/Bobik-Assistant . Árbol reemplazado por 340 archivos revisados del proyecto; se conserva el historial remoto, sin publicar historia local ni modificar el índice del checkout de desarrollo. El transporte Git detectó incompatibilidad de formato de objetos; se publicó mediante API Git de GitHub, con padre remoto comprobado y actualización sin forzar. Verificados nombres exactos del árbol remoto.

Release pública: https://github.com/NazarUA123/Bobik-Assistant/releases/tag/v2.10.4-bilingual . Incluye APK debug2.10.4-bilingual(26), fuentes ZIP e integridad SHA256. Los tres archivos se descargaron desde sus enlaces definitivos y sus hashes coincidieron. APK SHA256 `4A21BD8B5624349720C5527A1CBAC56A224879B8AD2D61F1119B3FC5A7DF468A`. No se recompiló ni reinstaló el móvil para esta publicación.

La revisión independiente confirmó 340 tamaños/hashes del snapshot y ausencia de firmas fuertes de secretos, rutas privadas excluidas y enlaces de sistema. Se preservaron fuentes Android/servidor/firmware y versiones anteriores presentes; modelos, datos y entornos deben prepararse en el portátil. La entrega termina con documentación de continuidad actualizada. Siguen pendientes instalación limpia, Linux real, pruebas físicas, OAuth Google, recetas ucranianas y firma Android estable; ver NEXT_STEPS.md.


## 2027-01-01 — Póster y capturas actuales para GitHub

Petición adicional: capturas recientes de mayor calidad y un póster con lema y gato. Pareja `poster_design`/root: póster original 2560×1440 PNG + SVG editable, gato reproducido desde el asset propio de la aplicación y lema «Tu compañero. A tu manera.». Inspección visual de composición, texto y exportación aprobada. Origen, formatos y regeneración en `docs/media/README.md`; script `scripts/render_poster.mjs`.

Pareja `screenshots_impl`/`screenshots_review`: cuatro capturas de la interfaz actual, estados de demostración explícitos, inicio/ayuda/No molestar/voces. Sin datos ni credenciales personales; las respuestas API se simulan solo durante la captura. Pantallas completas3840×2160 y recorte de voces a escala2; cero errores JavaScript registrados y ninguna escritura de preferencias. Procedencia y limitaciones en `docs/media/screenshots/README.md`; script `server2/frontend/tests/publication-screenshots.mjs`.

README incluye el póster y galería enlazada. Esta actualización es visual/documental y no recompila ni reinstala Android, no modifica voces guardadas ni activa micrófonos. Se incorpora también al ZIP de fuentes de Releases y sus sumas se regeneran; la APK permanece idéntica. Pruebas físicas e instalación limpia permanecen pendientes en NEXT_STEPS.md.

Revisión final independiente de las cuatro PNG aprobada, incluido recorte final de voces1608×1428. Los otros tres lienzos son3840×2160; póster2560×1440. El panel de Ayuda conserva la barra inferior de la interfaz actual; los atajos son legibles.

## 2027-01-01 — Organización, animación, Lite y traslado USB

Pareja `structure_impl`/`structure_review`: legado trasladado a `legacy/` y dos guías históricas a `docs/historico/`, sin eliminar contenido local. Conservados6769archivos;86/86fuentes movidas verificadas,79hashes idénticos y siete ajustes previstos. Sintaxis, instalador Windows -Full -Check,89enlaces y exportación355archivos revisados. Mapa en STRUCTURE.md e informe STRUCTURE_REVIEW.md. Índice e historia local conservados.

`poster_design`/root: GIF1280×720,48fotogramas,10fps,4,8s,bucle,3658048bytes. Gato original con parpadeo/respiración, texto fijo, estáticos PNG/SVG conservados. Decodificación48frames y hoja de contacto inspeccionadas. README y Release utilizan GIF compatible con GitHub.

Pareja `lite_impl`/`lite_review`: perfil aislado .venv-lite/data-lite/models-lite, Whisper tiny CPUint8 dos hilos/beam1, Piper oficial es_MX-ald-x_low y uk_UA-lada-x_low, una voz en memoria y un hilo. Catálogo comprobado: España no tiene low/x_low. install.sh --lite y start-lite.sh sirven web/API en un Python loopback; rutas web con sesión/origen y F2 sin sondeo de wakeword ausente.56pruebas backend,38frontend y build aprobados; Bash simulado con espacios/errores y HTTP independiente aprobados. Descargados y verificados119833134bytes de modelos Lite; síntesis/transcripción reales ES/UK completadas con pérdida de precisión documentada. No se probó instalación ni rendimiento en Mint/Celeron, ni escucha física.

Pareja `portable_impl`/root: scripts export_usb/import_usb/start_usb y guía USB_MIGRATION.md, siete pruebas de restauración, alteraciones, rutas, no sobrescritura, persistencia y separación Lite aprobadas. Usuario pidió expresamente copiar claves API sin cifrar a USB F:, tras elegir compatibilidad Windows y Linux. Exportación real en F:\BOBIK-PORTATIL\copia-privada:67archivos,957646985bytes,dos credenciales. Revisión independiente releyó todos los hashes, comparó claves en memoria con DPAPI, validó SQLite/configuración y ausencia de sesiones. La primera comparación DPAPI bajo aislamiento falló; se repitió con la sesión Windows normal y aprobó. No se imprimieron claves. Modelos normales y Lite incluidos; no sesiones/TLS/grabaciones/entornos. Almacén portable explícito para Linux, normal DPAPI intacto. Asistentes privados Windows/Linux copian a carpeta nueva del usuario, instalan dependencias, restauran y arrancan; requieren Internet/herramientas en destino. Fuentes públicas excluyen todos los datos/modelos/perfiles USB. No hay nueva instalación Android ni reinicio de servicios.

La actualización del árbol GitHub, ZIP y SHA256 se comprueba al terminar la entrega; los siguientes pasos de hardware y producto figuran en NEXT_STEPS.md.
