# Modelos Gemini y alcance de las cuotas

Verificación pública realizada el **31 de diciembre de 2026**. Los seis identificadores facilitados aparecen en la documentación oficial vigente de Google. Las páginas `ai.google.dev/gemini-api/docs/...` respondieron HTTP 200 tras redirigir a `aistudio.google.com/docs/...`. No se accedió a ninguna clave, proyecto ni cuenta del usuario, ni se efectuó inferencia.

## Identificadores comprobados

| ID exacto y ficha oficial | Estado publicado | Entrada / salida máxima | Free Tier publicado | Límite relevante para BOBIK |
| --- | --- | --- | --- | --- |
| [`gemini-3.5-flash-lite`](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) | Stable | 1.048.576 / 65.536 tokens | Sí, entrada y salida Standard | Modelo multimodal con salida de texto; no Live API |
| [`gemini-3.8-flash`](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash) | Stable | 1.048.576 / 65.536 tokens | Sí, entrada y salida Standard | La tarifa de pago cambia el 1 de enero de 2027 |
| [`gemini-3.1-flash-lite`](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) | Stable | 1.048.576 / 65.536 tokens | Sí, entrada y salida Standard | Entrada de audio cuesta distinto en pago; no Live API |
| [`gemini-2.5-flash-lite`](https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash-lite) | Stable; no retirado | 1.048.576 / 65.536 tokens | Sí, entrada y salida Standard | Google restringe el acceso a usuarios que ya lo utilizaron activamente |
| [`gemini-live-1`](https://ai.google.dev/gemini-api/docs/models/gemini-live-1) | Stable / GA | 131.072 / 65.536 tokens | Sí, con límites | Live Interactions por WebRTC/WebSocket o BidiGenerateContent por WebSocket |
| [`gemini-live-duplex-1`](https://ai.google.dev/gemini-api/docs/models/gemini-live-duplex-1) | Publicado en v1beta | Contexto gestionado mediante compactación; sin cifra fija verificada | Sí, con límites | Solo Live Interactions por WebRTC/WebSocket; optimizado para inglés; no destinado a aplicaciones siempre activas |

Evidencia adicional: [catálogo oficial](https://ai.google.dev/gemini-api/docs/models), [precios oficiales](https://ai.google.dev/gemini-api/docs/pricing) y [comparación de modelos Live](https://ai.google.dev/gemini-api/docs/live-api).

Las fichas de los seis modelos documentan function calling. Esto describe una capacidad del proveedor; BOBIK no obtiene por ello ejecución de herramientas o control de dispositivos. Los cuatro modelos de texto aceptan entradas multimodales según su ficha, pero el chat de BOBIK solo envía texto. Whisper y Piper continúan siendo los componentes locales de voz.

## Tarifas de pago observadas

Importes en USD por **un millón de tokens**, salvo donde se indique tiempo de sesión. Se describe Standard sin caché; la salida incluye tokens de razonamiento cuando así lo indica la tabla de Google. No incluye herramientas, búsquedas ni servicios adicionales.

| Modelo | Entrada | Salida |
| --- | --- | --- |
| 3.5 Flash-Lite | 0,30 (texto/imagen/vídeo/audio) | 2,50 |
| 3.8 Flash hasta 31-12-2026 | 0,75 | 3,75 |
| 3.8 Flash desde 01-01-2027 | 1,50 | 7,50 |
| 3.1 Flash-Lite | 0,25 texto/imagen/vídeo; 0,50 audio | 1,50 |
| 2.5 Flash-Lite | 0,10 texto/imagen/vídeo; 0,30 audio | 0,40 |
| Live 1 | 0,75 texto; 3,00 audio; 1,00 imagen/vídeo | 4,50 texto; 12,00 audio |

[Duplex 1](https://ai.google.dev/gemini-api/docs/models/gemini-live-duplex-1#pricing) usa dos medidores: sesión de audio **0,09 USD/minuto**, o audio con vídeo a 1 FPS **0,105 USD/minuto**, facturados por segundo; además razonamiento a **1,50 USD entrada / 7,50 USD salida por millón de tokens**. Una sesión abierta puede facturar incluso durante silencio. Existe standby de pago con sus propias condiciones. Consultar su ficha antes de diseñar una integración.

En el JSON, 3.8 Flash conserva sus dos tarifas en `price_schedule`, y deja `input_price`/`output_price` en null para evitar presentar indefinidamente una tarifa que cambia al día siguiente. Su texto de facturación muestra ambas fechas. Los Live dejan esos campos en null porque una pareja de números sin modalidad o duración sería engañosa.

## Qué significa «Free Tier»

Google publica «Free of charge» en las columnas Free Tier de estos modelos. Esto **no confirma** que el proyecto del usuario tenga acceso, cupo disponible, elegibilidad territorial o un límite concreto. Tampoco garantiza que un proyecto con facturación activa use automáticamente una cuota gratuita antes de cobrar. El precio Standard de pago y la disponibilidad de una capa gratuita son hechos distintos.

La [guía oficial de límites](https://ai.google.dev/gemini-api/docs/rate-limits) indica que los límites se aplican por proyecto, no por clave; pueden intervenir RPM, TPM, RPD, nivel de uso y otros límites. La propia guía remite al [panel de límites activos de AI Studio](https://aistudio.google.com/rate-limit?timeRange=last-28-days). No se consultó ese panel autenticado.

Para Live, a fecha de consulta la tabla pública muestra Free Tier de Live 1 con 5 RPM, 65.000 TPM, 20 RPD y hasta 5 sesiones concurrentes; Duplex 1 muestra 1 sesión concurrente, 5 RPM, 65.000 TPM y 5 RPD. Son cifras documentales orientativas, **no cuotas verificadas de esta cuenta**; la fuente advierte comprobar los límites activos del proyecto. No se incorporan estos números al catálogo como garantía.

La tabla de precios diferencia uso de datos: Free Tier puede utilizar entradas/salidas para mejorar productos, sujeto a los [términos de Google](https://ai.google.dev/gemini-api/terms). Revisar términos y región antes de enviar información sensible. Las herramientas de grounding tienen tarifas y condiciones separadas.

## Compatibilidad e incertidumbres conservadas

- El adaptador Gemini actual de BOBIK utiliza el endpoint de compatibilidad OpenAI `chat/completions`. Los IDs Live requieren su protocolo Live y **no se habilitan por escribir el nombre en el modelo del chat**. El catálogo los marca `bobik_chat_compatible: false`; esta revisión no implementa WebRTC, WebSocket ni transmisión de micrófono a Google.
- Todas las entradas conservan `available: false` y `account_access_verified: false` hasta un descubrimiento/autenticación del usuario. La existencia en una ficha pública no confirma disponibilidad para su cuenta. No se cambió el modelo seleccionado.
- El contexto de Duplex queda null porque su ficha describe compactación automática y no publica un límite fijo equivalente. No se inventan velocidades ni mediciones de latencia.
- Para modelos de texto `streaming` queda null: estas consultas verificaron su ficha y precios, sin probar streaming por el endpoint de compatibilidad de BOBIK. Para Live describe el protocolo de transmisión documentado, sin afirmar que esté integrado en BOBIK.
- Precios, elegibilidad y cuotas pueden cambiar. Las fechas y enlaces del catálogo permiten revalidarlos. La limitación de acceso de 2.5 Flash-Lite y el cambio de precio de 3.8 Flash requieren atención especial.

## Validación local

`server2/backend/catalog.json` se analizó como JSON y se comprobaron los seis IDs únicos, referencias HTTPS oficiales, tipos de los campos básicos, y la ausencia de disponibilidad/autenticación afirmada. Solo se modificaron ese catálogo y este documento en esta tarea. No se realizaron solicitudes al servidor del usuario ni operaciones de pago.
