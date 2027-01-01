# Voces Piper de España

Se ha seleccionado `es_ES-sharvard-medium`, hablante **F = 1 (femenina)**. La selección y el hablante se guardan en SQLite y en el perfil local por defecto; NVIDIA NIM conserva su configuración y sus credenciales protegidas. La voz argentina anterior se conserva como recurso existente, pero deja de estar seleccionada.

Voces de España instaladas y probadas mediante síntesis real:

| Voz | Hablantes | Tiempo de síntesis observado | Duración del audio |
|---|---|---:|---:|
| Sharvard medium | Femenina 1, masculina 0 | 1,047 s | 3,158 s |
| CarlFM medium | Un hablante | 0,647 s | 3,750 s |
| DaveFX medium | Un hablante | 0,653 s | 3,657 s |

Una ejecución por voz, carga del modelo incluida, en este PC. Texto: «Hola, soy BOBIK. Esta es mi voz en español de España». Estos tiempos no son una garantía de latencia. No se ha realizado una evaluación humana de naturalidad.

Origen oficial: [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices), revisión `8d2c956a41f53fda9e69322732b123196795ab29`. El catálogo es_ES consultado contiene Sharvard, CarlFM y DaveFX en medium. No se encontró una versión high española en ese catálogo; no se utiliza otra región para sustituirla.

Sharvard: el MODEL_CARD identifica España y los hablantes F=1, M=0. Dataset [SHARVARD](https://datashare.ed.ac.uk/handle/10283/574), licencia CC BY 3.0 según su ficha; conservar atribución y procedencia al redistribuir. CarlFM: la ficha declara lecturas LibriVox de Tux, Episodios Nacionales de Galdós, dominio público; base rdh CC0. Las fichas y los hashes SHA256 de los archivos descargados están en `server2/models/piper/metadata/<voz>/`. Estas indicaciones transcriben las fichas oficiales y no añaden garantías legales.

Descarga inicial explícita desde `server2`:

```powershell
.\.venv\Scripts\python.exe scripts/download_models.py --piper-spain-female --piper-spain-carlfm
```

No descarga nada al arrancar. En Ajustes → Voz instalada elige la voz; para Sharvard elige Femenina, guarda y pulsa Probar voz guardada. Cambiar de modelo restablece el hablante para evitar aplicar un ID de otro modelo. Las voces de España aparecen primero en la lista.

Las muestras y mediciones locales están en `server2/data/voice-previews/REPORT.json` y sus WAV. La API `/api/audio/tts` también generó correctamente WAV con Sharvard F=1 después de reiniciar el servidor.
