# Conocimiento de BOBIK e idiomas de respuesta

La guía integrada está en [skills/bobik-guide/SKILL.md](../skills/bobik-guide/SKILL.md), versión 1.0.0. El backend la carga al iniciar; cada conversación recibe sus instrucciones y las secciones aplicables al dispositivo mencionado. Una consulta sobre el gato morado recibe el procedimiento específico de No molestar, separado de volver al inicio. Las preguntas sobre Android y web no comparten por error controles físicos y teclas. Las conversaciones normales siguen disponibles.

Esto actualiza el contexto del modelo configurado, no sus pesos. Se conserva el proveedor, modelo, credenciales y voces existentes. La guía se aplica a todos los proveedores del chat, incluido Nemotron. No habilita herramientas para que el modelo cambie la aplicación o el servidor; esa función futura permanece pendiente.

La guía contiene controles, accesos, Live, No molestar, recetas, compra, avisos, Tiempo de Móstoles, búsquedas, Google Calendar de solo lectura y límites reales de sincronización. El servidor añade el identificador del proveedor/modelo seleccionado y únicamente los booleanos de configuración/conexión de Calendar; no añade claves, tokens ni eventos. Si no puede comprobar Calendar, el estado es desconocido. Los resultados históricos no se convierten en acciones nuevas ni en un estado actual inventado.

Las preguntas concretas sobre el identificador del modelo/proveedor, la conexión de Google Calendar y la sincronización Android/web reciben respuestas locales basadas en ese estado y en capacidades comprobadas. No consumen inferencia ni permiten al modelo inventar exportaciones, conexión de cuentas o creación de citas. También aclaran que el chat todavía no implementa cambios en la aplicación. Las conversaciones normales y preguntas generales sobre modelos, programación o calendarios siguen usando el proveedor seleccionado.

## Español y ucraniano

En administración local → Ajustes → Voz local → **Idioma de voz y respuesta**, guarda uno de estos modos:

- **Español**: Whisper y respuestas del modelo en español.
- **Ucraniano**: Whisper y respuestas del modelo en ucraniano; Piper utiliza la selección independiente de «Voz ucraniana».
- **Automático · español / ucraniano**: detección Whisper local, respuesta en español o ucraniano según el mensaje. Se permite pedir cambiar entre ambos. Otros idiomas escritos reciben respuesta en español; entrada cirílica recibe respuesta ucraniana, nunca una selección rusa. Un breve «ok» puede conservar el idioma del usuario anterior.

En automático conserva una voz española seleccionada: para respuestas ucranianas se usa la voz ucraniana elegida sin sobrescribir la preferencia española. Hay tres modelos oficiales nuevos instalados: **Tetiana HIGH**, **Mykyta HIGH** y **Lada MEDIUM**, además del clásico. Tetiana HIGH quedó guardada el 01/01/2027; es una selección modificable, no una constante del producto.

Elige las voces por separado y pulsa **Guardar voz**. El estado junto al botón indica cambios pendientes, guardado o error; un error no descarta el borrador. Después puedes usar **Probar español guardado** y **Probar ucraniano guardado**: generan muestras del idioma indicado sin cambiar el idioma ni las preferencias. El preview requiere administración local. Los clientes conectados, incluido Android, reciben las voces del servidor sin reinstalar la aplicación. Instalaciones antiguas sin selección ucraniana explícita conservan su voz/hablante anterior.

Comprobación real: `data/browser-check/ukrainian-voices/runtime-report.json` confirma guardado desde la pantalla, persistencia al recargar, voz española intacta y muestras WAV en ambos idiomas; no prueba el altavoz físico. `scripts/verify_ukrainian_voices.py` comprueba síntesis de los tres modelos. Para instalarlos en otro servidor: `.venv/Scripts/python.exe scripts/download_models.py --piper-ukrainian-voices`; se conservan procedencia y hashes en `models/piper/metadata`.

Las órdenes generales y la interfaz siguen en español; se pueden explicar en ucraniano conservando las etiquetas y órdenes reconocidas. La creación de recetas también admite «Створи рецепт…»; no se ha traducido todo el intérprete de órdenes a ucraniano.

## Comprobación antes de mostrar o hablar

Las instrucciones por sí solas no bastaron: una prueba real consiguió una respuesta inglesa. El chat ahora retiene la respuesta completa mientras comprueba el idioma localmente con `langid`, sin enviar texto a otro servicio. El evento de inicio y la cancelación siguen disponibles. El texto llega a pantalla, historial y Piper después de la validación; por eso puede aparecer completo al terminar de generar.

Si el modelo devuelve otro idioma, se permite **un solo intento de traducción con el mismo proveedor/modelo**. Si vuelve a fallar, se muestra una respuesta fija en español o ucraniano. No cambia de proveedor ni entra en un bucle de reintentos. Las recetas generadas también se validan antes de enviarlas al cliente; disponen de una traducción estructurada dentro del límite total de 45 segundos. Si el idioma sigue siendo incorrecto, se rechazan y no se ofrecen para guardar.

La detección de idiomas es estadística y tiene límites con nombres y frases muy cortas. Se preservan nombres propios, identificadores, URLs y citas de controles; las pruebas comprueban español/ucraniano y rechazo de otras lenguas, no una garantía matemática para todo texto posible.

**Limitación comprobada con el modelo real actual:** la conversación ucraniana y Piper/Whisper pasan; la receta ucraniana solicitada devolvió inglés o mezcla ucraniana/rusa incluso después del intento de traducción. Se rechaza sin enviarla para guardar. Además, ingredientes ucranianos legítimos muy breves pueden producir rechazos conservadores del detector. Los tests cubren traducción válida y estos fallos; no equivalen a una receta ucraniana aprobada con Nemotron real. Diagnósticos en `data/browser-check/recipe-language-{attempts,english-repair,final-repair}.json`. Se conserva el modelo solicitado y no se continúa reintentando indefinidamente.

## Mantener y comprobar

Edita la guía versionada y reinicia solo el launcher propietario de BOBIK para cargarla. No se cargan instrucciones desde rutas, URLs o archivos aportados en un mensaje del usuario. Falta de guía o formato inválido impiden arrancar sin ella. `GET /api/health` informa `assistant_guide.version` y `loaded`; no expone el contenido ni secretos.

Pruebas locales: `tests/test_bobik_knowledge.py`, `tests/test_reply_language.py`, `tests/test_recipe_languages.py`, `tests/test_factual_replies.py`, `tests/test_guide_review.py` y regresiones existentes. `scripts/verify_assistant_guide.py` comprueba el servidor y modelo reales; consume inferencia para las preguntas conversacionales y elimina sus conversaciones temporales. `scripts/verify_bilingual_runtime.py` comprueba Piper → Whisper → modelo → Piper con audio sintético. No equivalen a pruebas de micrófono, altavoz o botones humanos. `scripts/verify_guide_status.py` consulta salud, HTTPS y ZTE sin cambiar preferencias.

## Incidencia del entorno TLS

El cargador OpenSSL de archivos de certificados de este Python Windows podía terminar el proceso con `OPENSSL_Applink`. Los clientes salientes cargan las mismas raíces de certifi como datos PEM y conservan las raíces ya confiadas de Windows, comprobación del certificado y del nombre del servidor. No se instala ninguna raíz ni se desactiva TLS.

En la comprobación actual, Avast sustituye además los certificados autofirmados de conexiones HTTPS locales. La prueba de gateway con certificado fijado lo rechaza y conserva el fallo; no se considera aprobada. Las pruebas TLS en memoria comprueban el certificado esperado, transmisión cifrada y rechazo de nombre incorrecto. El informe de estado distingue un puerto accesible de una conexión HTTPS validada; el primer resultado no garantiza el segundo. No se ha cambiado la protección del antivirus ni instalado confianza en otros equipos.
