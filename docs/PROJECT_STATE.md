# Estado del proyecto

Actualizado: 2027-01-01. Esta es la referencia portable del producto; las notas anteriores se conservan como contexto histórico.

## Componentes vigentes

- `server2/`: FastAPI, SQLite, administración React/TypeScript, web LAN para teclado/voz, Whisper y Piper locales, clientes Android, conversaciones y guía bilingüe de BOBIK.
- `android/`: aplicación del gato, voz mediante servidor, recetas, compra, agenda propia, indicadores y controles físicos. Versión de entrega **2.10.4-bilingual (26)**.
- `firmware/`: enlace del coche ESP32. Requiere hardware y configuración propia.
- `legacy/`: componentes anteriores conservados como referencia; no son el servidor actual. Consulta `STRUCTURE.md`.

## Funciones implementadas

Web con teclado y voz, No molestar (gato dormido morado), Live, tiempo, recetas, compra y avisos persistentes. Android incorpora No molestar con ambos botones de volumen, indicadores de sección y las funciones de voz del servidor.

La guía versionada `server2/skills/bobik-guide/SKILL.md` enseña al modelo a usar BOBIK sin modificar sus pesos. Respuestas español/ucraniano/automático, con validación del idioma antes de mostrarlas o sintetizarlas. No hay programación autónoma por chat ni integración de Nemotron Ultra.

Voces independientes de español y ucraniano, botón **Guardar voz**, confirmación de cambios y previews por idioma. Modelos ucranianos oficiales instalables: Tetiana HIGH, Mykyta HIGH, Lada MEDIUM y clásico. La selección se guarda en cada instalación, no se distribuyen preferencias personales.

Google Calendar permite lectura web del calendario principal mediante OAuth de escritorio; cada usuario debe aportar su cliente y autorizar su cuenta. La agenda local Android no sincroniza con Google ni con la base de avisos web.

## Instalación y datos

Windows es la plataforma validada para el servidor completo y su almacenamiento DPAPI. La instalación Linux tiene el alcance y las limitaciones de `INSTALLER_DELIVERY.md`. Las dependencias, modelos, claves, certificados y datos se preparan en la máquina de destino; no se incluyen configuraciones personales en GitHub.

Perfil **Lite** opcional para Linux Mint/Celeron4 GB: Whisper tiny multilingüe int8, dos hilos, Piper Ald español México y Lada ucraniano x_low, un hilo y carga bajo demanda. Modelos≈120 MB, datos/modelos/entorno separados, una instancia Python sirve web/API local. Uso de voz por F2, sin búsqueda permanente de wakeword. Guía: `LITE.md`; no se ha medido en ese hardware.

Migración privada Windows/Linux: `USB_MIGRATION.md`. Traslada claves API, ajustes, SQLite y modelos, eliminando sesiones y omitiendo claves TLS. El perfil USB utiliza un almacén explícito propio; admite cifrado AES-GCM o el modo sin cifrar elegido expresamente por el usuario. Permite usar las claves migradas en Linux sin modificar el almacén DPAPI normal. No habilita la pasarela HTTPS Linux. La copia personal no está en GitHub.

La APK de esta entrega es **debug**, SHA256 `4A21BD8B5624349720C5527A1CBAC56A224879B8AD2D61F1119B3FC5A7DF468A`. Su instalación se verificó en un ZTE durante el desarrollo; no significa que esté instalada en otro teléfono ni describe su estado actual.

## Validación y límites conocidos

- Frontend actual: 38 pruebas aprobadas y compilación correcta tras Lite y cierre de micro sin wakeword.
- Backend: 698 pruebas aprobadas; una prueba de gateway TLS falla en el PC de desarrollo porque Avast sustituye el certificado fijado. No se desactivó la validación para ocultarlo.
- Pruebas de guía tras actualizar instrucciones de voces: 35 aprobadas.
- Selección real de Tetiana, persistencia tras recarga/reinicio y generación de previews español/ucraniano comprobadas. Síntesis real de los tres modelos ucranianos comprobada; no equivale a escucha física en altavoces.
- Recetas en ucraniano con el modelo real utilizado: no aprobadas; puede devolver inglés o mezcla con ruso. El servidor las rechaza antes de guardarlas. La detección estadística puede rechazar fragmentos muy breves legítimos.
- Certificado, permisos de micrófono, audio/eco y teclas físicas requieren prueba en cada cliente. Un puerto LAN abierto no acredita validación HTTPS en otro ordenador.
- Google no se distribuye conectado; no hay cuentas ni conversaciones de desarrollo en el repositorio.
- Lite: 56 pruebas backend específicas aprobadas y revisión HTTP/Bash independiente; inferencia real con tiny y ambas Piper x_low ejecutada. Detección de idiomas correcta, transcripción imprecisa en los clips sintéticos; calidad/consumo/latencia con voz humana en Mint pendientes.
- Migración USB: siete pruebas aprobadas. Copia real en F: con67archivos privados,957646985bytes y dos credenciales comprobadas contra DPAPI sin mostrarlas; hashes completos y SQLite válidos, sesiones eliminadas. APK sin reinstalar.


## Publicación disponible

Fuentes actuales en https://github.com/NazarUA123/Bobik-Assistant ; APK debug, ZIP y SHA256 en https://github.com/NazarUA123/Bobik-Assistant/releases/tag/v2.10.4-bilingual . Árbol remoto y descargas comprobados. Inicio desde otro equipo: `LAPTOP_QUICKSTART.md`. La entrega no incorpora instalación limpia ni nuevos resultados físicos.

Portada GitHub con póster animado GIF1280×720 (48 fotogramas, 4,8s), PNG/SVG2560×1440 y cuatro capturas actuales de demostración en `docs/media/`; procedencia y resolución documentadas.
