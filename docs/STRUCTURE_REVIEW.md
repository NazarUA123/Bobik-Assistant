# Revisión de la reorganización

Fecha: 2027-01-01. Alcance: exclusivamente `bobik-compilar/`. No se modificó `bobik-android/`, el índice Git ni el repositorio remoto durante esta revisión.

## Resultado

La raíz conserva las entradas de instalación e inicio actuales. `server2/`, `android/` y `firmware/` mantienen sus ubicaciones. El código anterior, las copias de versiones y las demos se conservan en `legacy/`; las dos guías Nightly que estaban en la raíz están en `docs/historico/`. El mapa está en [STRUCTURE.md](STRUCTURE.md).

Se revisaron las referencias activas, los instaladores actuales e históricos, las rutas compartidas con Android, las exclusiones y el exportador de publicación. Las referencias de documentos de auditorías anteriores describen su momento histórico; no constituyen instrucciones actuales de instalación.

## Conservación de los archivos

- Se capturaron SHA256 antes de mover 86 archivos publicables. Después existen las 86 rutas de destino, sin ausencias: 79 conservan exactamente su hash y siete contienen únicamente los ajustes previstos de rutas o la nota de archivo histórico.
- Los siete archivos ajustados son `legacy/voz/live.py`, `legacy/voz/nightly.py`, `legacy/voz/vista_usb.py`, `legacy/BOBIK_SERVER.bat`, `legacy/desplegar_servidor.sh` y las dos guías Nightly de `docs/historico/`.
- El implementador inventarió antes del movimiento 6769 archivos en `src/`, `versiones/` y `voz/`, incluidos los ignorados. La revisión posterior encontró los mismos 6769 archivos en sus destinos; el total pasa de 139702286 a 139702290 bytes por las rutas de los tres módulos Python. No se calcularon hashes individuales de todos los archivos ignorados.
- Se compararon también 14 archivos críticos de instalación, inicio, Android y firmware: 13 conservan su SHA256; `install.sh` cambia únicamente el comentario que identifica al instalador histórico de `legacy/src/`.

Git ya tenía numerosos cambios locales, archivos nuevos y eliminaciones antes de esta tarea. No se usaron esos cambios anteriores como evidencia de modificaciones de la reorganización ni se descartaron.

## Comprobaciones ejecutadas

| Comprobación | Resultado real |
|---|---|
| `install.bat -Full -Check`, desde la carpeta superior con espacios | Salida 0; directorio de trabajo y SHA256 de `server2/data/bobik.db` sin cambios. No instaló dependencias. |
| Parser PowerShell: `install.ps1`, `start.ps1`, `server2/install.ps1`, `scripts/install.ps1`, `scripts/start.ps1` | Cinco archivos sin errores sintácticos. |
| Git Bash, `bash -n` ejecutado individualmente sobre `install.sh`, los dos shell de `scripts/` y los dos scripts históricos de despliegue | Cinco archivos aprobados. |
| `bash install.sh --help` | Salida 0; opciones y limitación de credenciales Linux visibles. |
| Análisis AST sin importar módulos: los tres Python de voz ajustados, `scripts/verificar_proyecto.py` y `server2/scripts/diagnostic.py` | Cinco archivos aprobados, sin iniciar servicios ni abrir datos. |
| Enlaces Markdown locales de 14 documentos de entrada, estructura, instalación, firmware y referencias afectadas | 89 enlaces comprobados; ninguno roto en el árbol local. |
| `git diff --check` de ignores, atributos y los cuatro instaladores/inicios históricos | Sin errores de espacios; Git advierte de normalización futura de finales de línea. |
| Exportación mediante `scripts/prepare_publication.py` a una carpeta temporal externa al checkout | Salida 0: 355 archivos, 11141359 bytes; 85 archivos dentro de `legacy/`. Las 86 rutas movidas publicables están incluidas y no aparecen los antiguos prefijos raíz `src/`, `voz/` ni `versiones/`. |
| Relectura independiente del paquete exportado y su manifiesto | 355 archivos presentes, todos los SHA256 coincidentes. Sin rutas de datos, modelos, secretos, entornos, dependencias ni extensiones privadas comprobadas. Las siete entradas críticas de entrega siguen presentes. |

La exportación es una comprobación local del árbol en ese momento; no se publicó ni se sustituyó una Release. Cambios documentales posteriores requieren regenerar el paquete y su manifiesto antes de una entrega.

## Límites

No se ejecutaron instalaciones reales, servicios históricos, despliegues SSH, compilación o instalación Android ni pruebas físicas. Tampoco una instalación limpia Windows/Linux. `scripts/verificar_proyecto.py` pertenece a una entrega Nightly anterior y no acredita el producto actual. Los entornos históricos que dependían de la antigua raíz deben prepararse explícitamente en `legacy/.venv/`; los entornos existentes se conservaron.

No quedan correcciones estructurales detectadas pendientes de esta revisión. Los límites de instalación y producto siguen registrados en [NEXT_STEPS.md](NEXT_STEPS.md).
