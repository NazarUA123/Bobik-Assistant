# Voz local femenina HIGH y respuestas breves

Nota de actualización: por preferencia del usuario se seleccionó después **Sharvard femenina de España medium**. Daniela se conserva como archivo existente y ya no es la voz activa. Consulta [VOCES_ESPANA.md](VOCES_ESPANA.md).

Instalada previamente `es_AR-daniela-high`: Daniela, español de Argentina, calidad high, un hablante, 22.050 Hz. El modelo ocupa 114.199.011 bytes frente a 63.221.984 de DaveFX medium, que se conserva. Fuente oficial: [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/main/es/es_AR/daniela/high), revisión `8d2c956a41f53fda9e69322732b123196795ab29`.

Su MODEL_CARD declara dataset [OpenSLR 61](https://www.openslr.org/61/) bajo Attribution-ShareAlike 4.0 International y entrenamiento de larcanio. Ficha y hashes se conservan en `server2/models/piper/metadata/es_AR-daniela-high/`. SHA256 del ONNX: `7ceb1fc0dab349418c5b54a639ae9ee595212d7c9ea422220d8419163d5cc985`.

Descarga explícita reproducible, desde `server2`:

```powershell
.\.venv\Scripts\python.exe scripts/download_models.py --piper-female-high
```

Prueba real CPU con `Audio.synthesize`: frase de unos 3,2 segundos; primera ejecución incluyendo carga 2,20 segundos; mediana de tres ejecuciones calientes 0,700 segundos. Son mediciones de esta frase y equipo. No se midió latencia completa del asistente ni calidad perceptiva. Se comprobó también TTS HTTP y transcripción Whisper del WAV generado: produce español, con errores de reconocimiento; no equivale a una conversación real con micrófono. Evidencias en `server2/data/voice-tests/`.

Piper sigue devolviendo WAV completo, sin streaming de síntesis. La web puede reproducirlo sin bloquear la generación de chat.

El sistema de conversación ahora solicita una o dos frases cortas por defecto, idealmente menos de 50 palabras, sin introducciones innecesarias. Amplía cuando el usuario lo pide. NVIDIA conserva el modelo elegido por el usuario y se ha ajustado su salida máxima a 256 tokens, configurable en Ajustes. Esto limita verbosidad; no garantiza una latencia de red ni un tiempo de inferencia concretos.

La selección NVIDIA y voz se guardaron en SQLite y en `server2/data/default-profile.local.json`, copia local sin claves excluida de Git. La API key continúa únicamente en DPAPI. El perfil anterior a HIGH se conserva en `default-profile-before-high.local.json`.
