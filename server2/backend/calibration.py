"""Explicit, local-only wake-word recordings and a bounded training job."""
import asyncio
import io
from pathlib import Path
import sys
import wave
from uuid import uuid4


class Calibration:
    minimum = 20

    def __init__(self, data_dir, models_dir, script):
        self.root = Path(data_dir) / 'wakeword' / 'user'
        self.models = Path(models_dir)
        self.script = Path(script)
        self.task = None
        self.process = None
        self.training = {'state': 'idle'}

    def status(self):
        return {'positive': len(list((self.root / 'positive').glob('*.wav'))),
                'negative': len(list((self.root / 'negative').glob('*.wav'))),
                'minimum_per_class': self.minimum, 'training': dict(self.training),
                'candidate_ready': (self.models / 'bobik_user_candidate.onnx').is_file()}

    def save(self, kind, raw):
        if kind not in ('positive', 'negative'):
            raise ValueError('Elige positive o negative')
        if self.training['state'] == 'running':
            raise ValueError('Espera a que termine el entrenamiento antes de añadir muestras')
        if len(raw) > 160_100:
            raise ValueError('La muestra debe durar como máximo 5 segundos')
        try:
            with wave.open(io.BytesIO(raw), 'rb') as sample:
                if (sample.getnchannels(), sample.getsampwidth(), sample.getframerate()) != (1, 2, 16000):
                    raise ValueError('Se requiere WAV PCM16 mono a 16000 Hz')
                frames = sample.getnframes()
                pcm = sample.readframes(frames)
                if not 6400 <= frames <= 80000 or len(pcm) != frames * 2:
                    raise ValueError('Graba entre 0,4 y 5 segundos de audio completo')
        except (wave.Error, EOFError):
            raise ValueError('Archivo WAV no válido') from None
        if self.status()[kind] >= 200:
            raise ValueError('Máximo 200 muestras por clase; conserva una copia antes de preparar otro conjunto')
        folder = self.root / kind
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (str(uuid4()) + '.wav')
        path.write_bytes(raw)
        return self.status()

    def start(self):
        status = self.status()
        if self.training['state'] == 'running':
            raise ValueError('Ya hay un entrenamiento en curso')
        if min(status['positive'], status['negative']) < self.minimum:
            raise ValueError('Graba al menos 20 ejemplos BOBIK y 20 ejemplos sin BOBIK')
        if not self.script.is_file():
            raise ValueError('Falta el script local de entrenamiento')
        self.training = {'state': 'running', 'detail': 'Entrenando en CPU; la activación permanece desactivada.'}
        self.task = asyncio.create_task(self._run())
        return self.status()

    async def _run(self):
        log_dir = self.root.parent
        log_dir.mkdir(parents=True, exist_ok=True)
        try:
            with (log_dir / 'training.log').open('ab') as log:
                log.write(b'\n--- BOBIK: inicio de entrenamiento local ---\n')
                log.flush()
                self.process = await asyncio.create_subprocess_exec(sys.executable, '-X', 'utf8', str(self.script),
                    '--data-dir', str(self.root), '--output-dir', str(self.models),
                    stdout=log, stderr=log, cwd=str(self.script.parents[2]))
                code = await asyncio.wait_for(self.process.wait(), timeout=900)
            if code != 0:
                detail = 'No se pudo completar el entrenamiento. Consulta data/wakeword/training.log.'
                # Expose only deliberate input-validation errors, never arbitrary
                # subprocess tracebacks or local filesystem paths to the phone.
                lines = (log_dir / 'training.log').read_text(encoding='utf8', errors='replace').splitlines()
                for line in reversed(lines[-40:]):
                    if line.startswith('ValueError: Muestra '):
                        detail = line.removeprefix('ValueError: ')[:400]
                        break
                self.training = {'state': 'error', 'detail': detail}
                return
            self.training = {'state': 'complete', 'detail': 'Candidato generado. Revisa su validación antes de activarlo; no se sustituye el modelo activo.'}
        except asyncio.CancelledError:
            self.training = {'state': 'error', 'detail': 'Entrenamiento detenido al cerrar el servidor; las muestras se conservan.'}
            raise
        except Exception:
            self.training = {'state': 'error', 'detail': 'No se pudo completar el entrenamiento. Consulta data/wakeword/training.log.'}
        finally:
            if self.process and self.process.returncode is None:
                self.process.terminate()
                await self.process.wait()
            self.process = None

    async def shutdown(self):
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
