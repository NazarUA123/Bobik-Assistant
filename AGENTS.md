# Instrucciones para agentes de BOBIK

Estas instrucciones se aplican a todo el repositorio y a todos los agentes que trabajen en él.

## Antes de cambiar código

1. Lee `docs/PROJECT_STATE.md`, `docs/NEXT_STEPS.md` y las últimas entradas de `docs/WORKLOG.md`.
2. Comprueba el estado de Git. Conserva todos los cambios locales ajenos; no uses reset, clean ni descartes sin autorización expresa.
3. El producto actual es `server2/` y `android/`. `legacy/` y las notas históricas contienen implementaciones anteriores; no las confundas con el servidor actual. Consulta `docs/STRUCTURE.md` para orientarte.
4. Cuando el usuario pida subagentes, organiza parejas de implementación y revisión, con archivos asignados para evitar sobrescrituras.

## Registro obligatorio en cada tarea

Antes de terminar una tarea, **actualiza siempre**:

- `docs/WORKLOG.md`: fecha, petición, resultado concreto, archivos relevantes, comprobaciones ejecutadas y su resultado real, errores y límites pendientes. Registra también cambios parciales, tareas bloqueadas y revisiones sin cambios.
- `docs/NEXT_STEPS.md`: trabajo terminado que deja de estar pendiente, siguientes acciones concretas, dependencias y bloqueos. Si no queda nada, escribe expresamente que no hay próximos pasos para esa tarea.
- `docs/PROJECT_STATE.md` cuando cambien capacidades, instalación, versión, requisitos o limitaciones del producto.

El resumen de chat no sustituye estos archivos. No declares una prueba, instalación móvil, publicación o sincronización aprobada sin evidencia. Distingue simulación, generación de audio, prueba física e instalación verificada. Si no puedes editar los registros, informa del bloqueo y entrega el texto pendiente.

## Seguridad y publicación

- Nunca publiques `.env`, credenciales, claves, tokens, certificados privados, bases de datos, conversaciones, grabaciones personales, registros, configuraciones locales ni almacenes DPAPI.
- No imprimas secretos en herramientas, documentación, commits ni mensajes. Usa ejemplos vacíos y variables de entorno.
- Los entornos virtuales, modelos descargados, `node_modules`, compilaciones y cachés se regeneran; no pertenecen al árbol de fuentes.
- Publica APK y archivos binarios de entrega en GitHub Releases con SHA256. Indica si una APK es debug y si su instalación se ha verificado realmente.
- La configuración DPAPI pertenece al usuario de Windows que ejecuta BOBIK. No debilites el cifrado ni TLS para aprobar una prueba.
- Cambia la rama remota o publica una Release solo dentro de la autorización del usuario. Conserva el trabajo local durante la preparación.

## Comprobaciones y entrega

Ejecuta las comprobaciones pertinentes al cambio y registra los comandos y resultados. No instales herramientas globales ni reinicies servicios ajenos. Para servicios locales, identifica primero el proceso propietario y evita lanzar instancias duplicadas.

La entrega debe indicar qué funciona, qué se comprobó y qué queda pendiente. El servidor procesa Whisper/Piper para clientes web y Android; modificar una voz del servidor no requiere reinstalar la APK. Google Calendar, Linux y las pruebas físicas tienen los límites descritos en `docs/PROJECT_STATE.md`.
