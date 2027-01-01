# BOBIK Lite para Linux Mint

Perfil opcional pensado para un Celeron con 4 GB de RAM y 64 GB de almacenamiento, Linux Mint de 64 bits. Usa el mismo BOBIK y sus funciones web; reduce el coste de voz. No es una medición de rendimiento ni una instalación verificada en ese Chromebook.

## Instalar y abrir

Necesitas Python 3.11–3.13 con venv/pip y Node 20.19+ o 22.12+ para construir la web. Consulta [la guía del portátil](LAPTOP_QUICKSTART.md) para requisitos del sistema. Desde la carpeta del proyecto:

```bash
bash install.sh --lite --check
bash install.sh --lite
bash scripts/start-lite.sh
```

Abre **http://127.0.0.1:8000/app** para el gato y **http://127.0.0.1:8000/** para ajustes. Ctrl+C detiene el proceso. El inicio utiliza una sola instancia Python, con la web ya compilada; Node no permanece ejecutándose. Si el puerto 8000 ya está ocupado, detén antes la instancia correspondiente. Este lanzador sirve solo al portátil local, sin abrir la administración a la red.

## Qué reduce

- Whisper **tiny multilingüe**, CPU int8, dos hilos y una tarea de inferencia; decodificación beam1. Español y ucraniano siguen disponibles. Es menos preciso que base, sobre todo con ruido o frases breves.
- Piper **es_MX-ald-x_low** (español de México, unos21 MB) y **uk_UA-lada-x_low** (ucraniano, unos21 MB), oficiales. España no dispone de voz low/x_low en este catálogo. No se rebautizan los modelos medium como low.
- Piper utiliza un hilo de inferencia y conserva una sola voz cargada, bajo demanda; no precarga al arrancar. Cambiar de idioma recarga la voz correspondiente.
- Micrófono mediante **Hablar/F2**; se cierra tras la respuesta o el tiempo de espera sin voz. No inicia Live ni sondea activación permanente en este perfil. No descarga openWakeWord, gateway móvil o un modelo de lenguaje grande.

Los tres modelos ocupan aproximadamente120 MB de descarga. El entorno Python, dependencias y herramientas de construcción ocupan espacio adicional: reserva varios GB libres, idealmente8 GB durante la instalación, y evita ejecutar otras aplicaciones pesadas. No se garantiza una latencia concreta en todos los Celeron; CTranslate2 también requiere una CPU/instrucciones compatibles con sus ruedas Linux. La instalación se detiene si una dependencia no es compatible.

## Separación de la instalación completa

Lite usa `server2/.venv-lite/`, `server2/data-lite/` y `server2/models-lite/`. No copia ni sobrescribe la voz, conversaciones, claves o entorno del perfil normal. La primera ejecución ofrece las dos voces x_low y detección bilingüe; las preferencias que guardes en Lite se conservan. `BOBIK2_PROFILE=lite` selecciona el perfil y `BOBIK2_LITE_DATA_DIR` permite cambiar exclusivamente sus datos; la variable normal `BOBIK2_DATA_DIR` no redirige Lite.

Para repetir solo la descarga, sin tocar preferencias:

```bash
cd server2
.venv-lite/bin/python scripts/download_models.py --lite
```

Las descargas consultan los repositorios oficiales `Systran/faster-whisper-tiny` y `rhasspy/piper-voices`, fijan la revisión consultada y verifican integridad. No se descargan modelos durante una conversación.

## IA y servicios conectados en Linux

Lite no instala Nemotron ni otro LLM. Puede usar un Ollama configurado expresamente, pero un LLM local adicional compite por los4 GB de RAM; no se recomienda en ese equipo. El servidor estándar guarda claves mediante Windows DPAPI: una instalación Linux nueva no puede guardar claves de proveedores ni conectar Google Calendar con ese almacén. La migración USB cifrada, si se utiliza, tiene su propia guía y alcance; Lite por sí solo no elimina esta limitación. No se habilita un fichero de claves en texto abierto.

El gateway HTTPS Android sigue perteneciendo a la instalación completa Windows. Para acceder desde el portátil al servidor existente sin ejecutar voz local, también puedes abrir la URL LAN de ese servidor.

## Comprobaciones

El perfil tiene pruebas de separación de datos/preferencias, parámetros de inferencia y controles de acceso al servir la web en un único proceso. La revisión independiente comprobó el catálogo y generó WAV reales con las dos voces x_low y ONNX limitado a un hilo. Eso no acredita escucha física, exactitud de Whisper con micrófono ni consumo/velocidad reales en Linux Mint. Estas comprobaciones en el Celeron quedan pendientes.
