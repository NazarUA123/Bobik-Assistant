# BOBIK 2.10.4 — entrega completa y voces ucranianas

Fuentes completas del servidor actual, web y Android, con instaladores raíz Windows/Linux e instrucciones persistentes para agentes.

- APK Android **2.10.4-bilingual**, versionCode **26**, compilación **debug**.
- Indicadores de sección, soporte de voz ucraniana mediante servidor, No molestar con ambos volúmenes y mejoras previas de sonido/Tiempo.
- Servidor: voces ucranianas Tetiana HIGH, Mykyta HIGH y Lada MEDIUM; selección independiente y **Guardar voz** con previews por idioma.
- Web de teclado/voz, guía integrada de BOBIK y documentación de capacidades y límites.
- `AGENTS.md` exige registrar cambios, pruebas, bloqueos y próximos pasos en cada tarea.
- BOBIK Lite opcional para Linux Mint con4 GB: Whisper tiny int8, Piper español/ucraniano x_low y web local en un solo proceso; `docs/LITE.md`.
- Herramientas de migración privada USB para Windows/Linux; las claves y modelos personales se trasladan aparte, nunca en estas fuentes públicas.
- Póster animado GitHub, capturas de demostración y código histórico agrupado en `legacy/`.

## Archivos de entrega

- `BOBIK-2.10.4-INDICADORES-UCRANIANO-debug.apk`
- `SHA256SUMS.txt`
- `BOBIK-Assistant-source.zip`: fuentes de esta entrega con instaladores; sin configuraciones personales, conversaciones, claves, modelos ni dependencias generadas.

SHA256 APK: `4A21BD8B5624349720C5527A1CBAC56A224879B8AD2D61F1119B3FC5A7DF468A`.

## Instalar y continuar

Descarga las fuentes o clona el repositorio. Lee `docs/LAPTOP_QUICKSTART.md`. Windows: `install.bat -Full`, después `start.ps1`; Linux: `bash install.sh --full`, con límites DPAPI descritos en la documentación. Descarga los modelos de voz explícitamente con `server2/scripts/download_models.py`.

La APK utiliza el servidor configurado en Ajustes. No se incluyen claves, cuentas Google, emparejamientos ni preferencias de otro dispositivo. Los cambios de voces del servidor no requieren reinstalar la app.

## Verificación y límites

Frontend31/31 y build aprobados; backend698 aprobadas y un fallo ambiental de certificado sustituido por Avast. Selección/guardado/persistencia de voces y previews reales aprobados; síntesis de los tres modelos ucranianos aprobada. No equivale a una prueba física de altavoz. Instalación de esta APK verificada previamente en el ZTE de desarrollo, sin nueva instalación en esta entrega.

Google Calendar requiere OAuth propio y consentimiento, solo lectura web. Linux todavía no admite guardar secretos DPAPI, Google OAuth ni pasarela HTTPS. Recetas ucranianas reales pueden rechazarse por idioma. La APK es debug: futuras compilaciones de otra máquina pueden tener una firma distinta; no desinstales para resolverlo sin proteger primero tus datos. Firma estable de producción pendiente.
