# BOBIK local wake word pilot

Status: **EXPERIMENTAL; disabled by default**. The synthetic pilot artifacts below demonstrate local CPU inference and are not a validated wake word product. Those pilots use no microphone captures, downloaded audio datasets, or music: their training speech is synthesized locally with the existing Piper voices. Generated white noise does not represent car, road, room, television, or human conversation backgrounds.

A separate user candidate has been trained from 20 positive and 20 negative local microphone recordings. Its four held-out positives were detected and none of its four held-out negatives triggered at thresholds 0.5–0.95; see the [original verification](VERIFICACION_CANDIDATO_USUARIO.md). The later [phone hands-free integration](../../docs/MANOS_LIBRES_MOVIL.md) uses this existing candidate when explicitly enabled in Android, with isolated-word alignment and a command boundary. PC microphone activation remains off. Independent field evaluation and physical Android validation are still pending. These results do not apply to the synthetic pilots.

## Reproduce

Run from `server2` with its existing Python environment:

```powershell
.venv/Scripts/python.exe scripts/wakeword/download_features.py
.venv/Scripts/python.exe scripts/wakeword/train_synthetic_pilot.py
.venv/Scripts/python.exe scripts/wakeword/train_synthetic_pilot_v2.py
```

The downloader fetches only `melspectrogram.onnx` and `embedding_model.onnx` from the official dscripka/openWakeWord v0.5.1 GitHub release. `models/wakeword/FEATURE_SOURCE.json` records HTTPS origins, sizes and SHA256 hashes. Hashes are recorded after download, not authenticated upstream signatures. No models are downloaded when the application starts.

The scripts use random seed 24031. V1 records hashes of both existing Piper voice models and feature models. V2 records package versions and references the feature and voice provenance files. Reproduction across different BLAS/library versions may produce slightly different classifier weights.

## Artifacts and evaluation

- `bobik_experimental.onnx`: first candidate; logistic regression over 16 x 96 openWakeWord embeddings. Training uses Spanish DaveFX; holdout uses Argentine Daniela. Both are synthetic. `PILOT_REPORT.json` preserves all clip scores and the first evaluation.
- `bobik_experimental_v2.onnx`: second candidate; standardized embeddings and a 64/32 MLP. Both synthetic voices occur in training. Its holdout uses distinct phrase templates and intermediate playback speed. This tests phrase variation, **not generalization to a new speaker**. `PILOT_REPORT_V2.json` records actual `Model.predict` evaluation using 1280-sample, 16kHz PCM chunks, model reset per clip, and maximum score over each entire clip.
- Feature ONNX models must be passed explicitly to openWakeWord, together with the classifier path. Classifier input is float32 `[batch,16,96]`; output is a sigmoid probability-shaped score `[batch,1]`, not a calibrated real-world probability.

V1's held-out female voice results are inadequate: at threshold 0.5, 27/30 positive clips were detected but 50/100 negative clips triggered; at 0.95, only 10/30 positives were detected and 11/100 negatives triggered. These figures use maximum score across overlapping offline embedding windows. Do not interpret these as false activations per hour. V2 has a different split and must not be compared as an improvement on unseen-speaker performance.

## User calibration and validation

Keep wake-word activation disabled until the intended user explicitly opts into a local trial. Start with a conservative threshold, test hands-free behavior while stationary, and retain a manual activation control.

With consent, collect separate training and untouched test recordings from the intended microphone and speakers: positive repetitions across distances, accents, levels and natural phrasing; and long negative sessions containing ordinary Spanish conversation, near-homophones, navigation, radio/TV speech, engine/road/ventilation noise, and silence. Do not include the same recording or derivative in both training and test sets. Store private recordings locally and set a deletion policy.

Measure miss rate per intended activation, false activations per hour of continuous negative audio, trigger latency, and repeated-trigger behavior. Evaluate streaming audio without resetting between every background clip. Choose a threshold on development recordings, freeze it, and then evaluate untouched test sessions. Repeat after microphone, gain, model or environment changes. A high synthetic score does not establish field readiness.

The pilot classifier alone does not implement voice authentication, speaker verification, or access control. Existing app settings remain OFF by default; explicit opt-in is required for experimental use.

## Calibration recorder data

### Grabar desde el micrófono Android nativo

El móvil puede aportar muestras reales para entrenar openWakeWord en el PC. Esta pantalla prepara un candidato experimental; por sí sola no inicia la escucha. El entrenamiento se realiza localmente en la CPU del PC, sin enviar las grabaciones a servicios en la nube. El modo separado [manos libres móvil](../../docs/MANOS_LIBRES_MOVIL.md) permite escuchar BOBIK en primer plano mediante snapshots enviados al PC. El 31/12/2026 se verificó el candidato con las40 grabaciones existentes, sin reentrenar; todavía falta validar su fiabilidad con sesiones independientes y el teléfono real.

1. Inicia Server 2 en el PC y conecta la app Android por USB o por Wi-Fi privada con TLS y emparejamiento, siguiendo [la guía de conexión móvil](../../docs/MOBILE_CONNECTION.md). Usa el modo Server 2; el servidor antiguo no ofrece esta calibración.
2. En Ajustes Android pulsa «Calibrar BOBIK con este móvil» para abrir «Calibrar BOBIK · teléfono». Autoriza el permiso de micrófono cuando Android lo solicite. El micrófono nativo del teléfono solo se abre al pulsar «Grabar BOBIK» o «Grabar SIN BOBIK»; abrir Ajustes, consultar los contadores o entrenar no inicia una grabación.
3. Graba **20 o más muestras positivas**, diciendo «BOBIK» una sola vez por muestra y dejando una breve pausa alrededor. Habla con tu voz normal; alterna varias distancias razonables y orientaciones del teléfono, así como pequeñas variaciones naturales de intensidad y pronunciación. Evita gritar o encadenar repeticiones en un mismo archivo.
4. Graba **20 o más muestras negativas sin decir nunca «BOBIK»**. Alterna conversación propia habitual y palabras parecidas, por ejemplo «Bobi», «Bobby» o «móvil», sin pronunciar la palabra de activación completa. Incluye algunas muestras del ruido doméstico real que esperas encontrar: ventilador, pasos, agua o vajilla. Usa voces propias o de personas que hayan consentido; no uses música protegida ni descargues grabaciones ajenas para completar el conjunto.
5. Cada captura dura como máximo **4 segundos**. Pulsa «Terminar y guardar en PC» para guardar la toma; si alcanza el límite automático, confirma después su guardado. Se envía como **WAV PCM de 16 bits, mono, a 16.000 Hz**. Espera a que termine el envío y comprueba que aumenta el contador correspondiente. «Cancelar / descartar muestra» elimina la toma pendiente. Una captura o un envío fallidos no cuentan como muestra guardada; repite esa toma expresamente. Al cancelar o salir se cierra el micrófono.
6. Cuando ambos contadores lleguen al mínimo, pulsa «Entrenar candidato (mínimo 20 de cada clase)». Mantén el PC y Server 2 encendidos hasta que termine. El entrenamiento no necesita abrir ningún micrófono. Si falla, consulta `data/wakeword/training.log` en el PC antes de repetirlo.

Los archivos quedan en `server2/data/wakeword/user/positive` y `server2/data/wakeword/user/negative`; Android y la página del PC comparten estos contadores. Conserva las grabaciones solo durante el tiempo acordado y gestiona sus copias o eliminación localmente en el PC. El mínimo de 20 por clase es un requisito para iniciar el entrenamiento, **no una garantía de detección fiable**.

El entrenador reserva aproximadamente el 20 % de los archivos de cada clase para evaluación (cuatro por clase si hay veinte). Esa división puede compartir hablante y entorno con el entrenamiento, por lo que no demuestra generalización a otras personas ni al uso diario. No dupliques tomas entre conjuntos; para una comprobación independiente, graba después nuevas sesiones y fondos largos que no hayas usado para ajustar el candidato. Las falsas detecciones por clip no equivalen a falsas activaciones por hora.

Al terminar, revisa `server2/models/wakeword/REPORT_USER.json`: contiene el reparto de archivos, las puntuaciones y los resultados para distintos umbrales. También se generan `bobik_user_candidate.onnx` y una copia con fecha. **No hay activación automática**. Solo después de revisar el informe y evaluar muestras independientes, abre los ajustes de voz en la web del PC, selecciona «Mi candidato entrenado», el motor «openWakeWord», pulsa «Guardar voz» y activa explícitamente la prueba en el PC. Esa escucha utiliza el micrófono seleccionado en el PC; entrenar con el teléfono no convierte su micrófono en un detector Android permanente.

The calibration page can save local 16-bit PCM WAV files under `data/wakeword/user/positive` and `data/wakeword/user/negative`. Each positive should contain one clear BOBIK wake word, without another sentence. At least 20 positive and 20 negative files are required before running:

```powershell
.venv/Scripts/python.exe scripts/wakeword/train_from_recordings.py --data-dir data/wakeword/user --output-dir models/wakeword
```

This reads only provided local recordings, keeps 20% of files per class for testing, rejects identical audio across splits, and writes an inactive `bobik_user_candidate.onnx`, a timestamped archive, and `REPORT_USER.json`. It does not activate or replace the current model. Positive files are trimmed and placed in a three-second evaluation clip; negative files preserve their duration. A held-out recording may still share a speaker or environment with training, so this split is an initial calibration check. Review the report and record independent long background sessions before promotion. Repeatedly tuning against the same held-out set turns it into development data; record fresh tests for a final check.

For an explicitly separated dataset, use `train_recordings.py DATASET --output models/wakeword/NEW_NAME.onnx` with `train/positive`, `train/negative`, `test/positive`, and `test/negative` directories. This script refuses to overwrite its output. No microphone is accessed by either training script.

V2's actual streaming result also failed reliability: threshold 0.5 detected 59/60 positives and triggered on 87/140 negatives; threshold 0.95 detected 52/60 positives and triggered on 56/140 negatives. V3 therefore trains using actual stateful streaming feature buffers, including negative startup states, rather than offline-only clip embeddings. Every candidate remains experimental.
