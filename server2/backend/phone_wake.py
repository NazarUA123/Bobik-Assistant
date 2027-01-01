"""Bounded local wake-word inference on explicit Android microphone snapshots.

This adapter never opens an audio device, stores recordings, runs STT, or calls a
provider. A separate model and lock keep snapshot resets isolated from PC audio.
"""
import importlib.util
import io
import math
from pathlib import Path
import threading
import wave


def installed(module):
    return importlib.util.find_spec(module) is not None


class PhoneWakeDetector:
    maximum_bytes = 128_100
    minimum_frames = 6_400
    maximum_frames = 64_000
    frame_samples = 1_280
    activity_frame_samples = 320
    context_samples = 1_600
    word_offset_samples = 6_400
    prepared_samples = 48_000
    first_score_frame = 16
    last_score_frame = 25

    def __init__(self, root, settings):
        self.root = Path(root) / 'wakeword'
        self.settings = settings
        self._lock = threading.Lock()
        self._detector = None
        self._identity = None

    def _model_path(self):
        # Prefer the user's recordings without promoting/replacing the PC model.
        for name in ('bobik_user_candidate.onnx', 'bobik.onnx',
                     'bobik_experimental_v3.onnx', 'bobik_experimental_v2.onnx',
                     'bobik_experimental.onnx'):
            model = self.root / name
            if model.is_file():
                return model
        return self.root / 'bobik_user_candidate.onnx'

    def _threshold(self):
        # The PC's default 0.65 must not weaken a small phone-calibration model.
        try:
            configured = float(self.settings().get('sensitivity', 0.95))
        except (TypeError, ValueError):
            configured = 0.95
        return max(0.95, min(0.99, configured)) if math.isfinite(configured) else 0.95

    def status(self):
        model = self._model_path()
        features = all((self.root / name).is_file() for name in
                       ('melspectrogram.onnx', 'embedding_model.onnx'))
        available = model.is_file() and features and installed('openwakeword') and installed('numpy')
        return {'available': bool(available), 'model': model.stem if model.is_file() else None,
                'threshold': self._threshold(), 'experimental': True}

    @classmethod
    def _read_pcm(cls, raw):
        if not isinstance(raw, (bytes, bytearray)) or len(raw) > cls.maximum_bytes:
            raise ValueError('Envía un WAV PCM16 mono de entre 0,4 y 4 segundos a 16000 Hz.')
        try:
            with wave.open(io.BytesIO(raw), 'rb') as sample:
                if (sample.getnchannels(), sample.getsampwidth(), sample.getframerate()) != (1, 2, 16000):
                    raise ValueError('El detector requiere WAV PCM16 mono a 16000 Hz.')
                frames = sample.getnframes()
                if not cls.minimum_frames <= frames <= cls.maximum_frames:
                    raise ValueError('La ventana de activación debe durar entre 0,4 y 4 segundos.')
                pcm = sample.readframes(frames)
                if len(pcm) != frames * 2:
                    raise ValueError('El WAV de activación está incompleto; vuelve a intentar la captura.')
                return pcm
        except (wave.Error, EOFError):
            raise ValueError('Archivo WAV de activación no válido.') from None

    @classmethod
    def _prepare_snapshot(cls, values):
        """Return only the aligned model input for existing validation callers."""
        candidate = cls._prepare_candidate(values)
        return None if candidate is None else candidate[0]

    @classmethod
    def _prepare_candidate(cls, values):
        """Match train_recordings.read_wav's positive-word time alignment.

        The local classifier learned one isolated word, with 100 ms of context,
        placed at sample 6400 in a three-second clip. Scoring an untrimmed ring
        buffer changes that context on every request. Do not normalize gain:
        training preserves the recording's original PCM levels.

        Incomplete edge segments wait for a later overlapping snapshot. Quiet
        audio, clicks, multiple separated segments and long speech are outside
        this model's single-word input contract and produce no candidate.
        Return the clip and its crop end in the original snapshot, including
        the final 100 ms of context, so command audio can start after the wake.
        """
        import numpy as np

        frame = cls.activity_frame_samples
        audio = values.astype(np.float64)
        frames = np.pad(audio, (0, (-len(audio)) % frame)).reshape(-1, frame)
        rms = np.sqrt(np.mean(frames * frames, axis=1))
        threshold = max(80., float(np.percentile(rms, 20)) * 4., float(rms.max()) * .08)
        active = np.flatnonzero(rms >= threshold)
        groups = np.split(active, np.flatnonzero(np.diff(active) > 11) + 1)
        speech = [group for group in groups if len(group) >= 4]
        if len(speech) != 1:
            return None
        start = int(speech[0][0]) * frame - cls.context_samples
        end = (int(speech[0][-1]) + 1) * frame + cls.context_samples
        if start < 0 or end > len(values) or end - start > 32_000:
            return None
        clip = np.zeros(cls.prepared_samples, dtype=np.int16)
        clip[cls.word_offset_samples:cls.word_offset_samples + end - start] = values[start:end]
        return clip, end

    def detect(self, raw):
        # Validate before loading any model or acquiring the inference slot.
        pcm = self._read_pcm(raw)
        if not self._lock.acquire(blocking=False):
            raise RuntimeError('El detector de BOBIK está ocupado; vuelve a intentarlo.')
        try:
            state = self.status()
            if not state['available']:
                raise RuntimeError('Falta el detector BOBIK local o sus modelos de características en el PC.')
            model = self._model_path()
            import numpy as np
            values = np.frombuffer(pcm, dtype='<i2').astype(np.int16, copy=False)
            candidate = self._prepare_candidate(values)
            if candidate is None:
                # Silence must not inherit the classifier's high silent-tail
                # posterior or pay for loading/resetting ONNX sessions.
                return {'detected': False, 'score': 0.0,
                        'threshold': state['threshold'], 'model': model.stem}
            clip, wake_end_sample = candidate
            paths = (model, self.root / 'melspectrogram.onnx', self.root / 'embedding_model.onnx')
            identity = tuple((str(path), path.stat().st_size, path.stat().st_mtime_ns) for path in paths)
            try:
                if self._detector is None or self._identity != identity:
                    # Drop obsolete ONNX sessions before loading replacements.
                    self._detector = None
                    self._identity = None
                    from openwakeword.model import Model
                    self._detector = Model(wakeword_models=[str(model)], inference_framework='onnx',
                        melspec_model_path=str(paths[1]), embedding_model_path=str(paths[2]))
                    self._identity = identity
                self._detector.reset()
                score = 0.0
                for index in range(self.last_score_frame + 1):
                    offset = index * self.frame_samples
                    frame = clip[offset:offset + self.frame_samples]
                    predictions = self._detector.predict(frame)
                    for prediction in predictions.values():
                        current = float(prediction)
                        if not math.isfinite(current):
                            raise RuntimeError('Puntuación del detector no válida')
                        # These are exactly the positive training windows. By
                        # frame 16 all 16 embeddings come from this clip, so
                        # openWakeWord's random reset history cannot affect the
                        # result. Later silent-tail frames were not positives.
                        if index >= self.first_score_frame:
                            score = max(score, current)
            except Exception:
                # Do not retain a partially initialized/corrupted inference state.
                self._detector = None
                self._identity = None
                raise RuntimeError('No se pudo evaluar BOBIK con el modelo local del PC.') from None
            result = {'detected': score >= state['threshold'], 'score': score,
                      'threshold': state['threshold'], 'model': model.stem}
            if result['detected']:
                result['wake_end_ms'] = wake_end_sample / 16
            return result
        except OSError:
            self._detector = None
            self._identity = None
            raise RuntimeError('El modelo BOBIK local no está disponible; comprueba su instalación en el PC.') from None
        finally:
            self._lock.release()

    def close(self):
        """Release cached ONNX sessions after any bounded inference completes."""
        with self._lock:
            self._detector = None
            self._identity = None
