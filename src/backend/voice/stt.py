# src/backend/voice/stt.py
"""STT component with graceful fallback."""

import json
import wave
from functools import lru_cache
from pathlib import Path
from typing import Optional

# Vosk optional dependency
try:
    from vosk import Model, KaldiRecognizer
except Exception:
    Model = None  # type: ignore
    KaldiRecognizer = None  # type: ignore

class STT:
    def __init__(self, model_path: Optional[str] = None, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        if model_path is None:
            root = Path(__file__).resolve().parents[2] / "models"
            full = root / "vosk-model-es-0.22"
            model_path = str(full if full.is_dir() else root / "vosk-model-small-es-0.42")
        self.model_path = Path(model_path)
        if not self.model_path.exists() or Model is None:
            self._has_model = False
        else:
            self._has_model = True
            self.model = Model(str(self.model_path))

    def transcribe_file(self, wav_path: str) -> str:
        with wave.open(wav_path, 'rb') as wf:
            if wf.getparams()[:3] != (1, 2, self.sample_rate):
                raise ValueError("Archivo WAV debe ser mono, 16‑bit, 16 kHz")
            return self.transcribe_bytes(wf.readframes(wf.getnframes()))

    def transcribe_bytes(self, audio_bytes: bytes) -> str:
        if not self._has_model:
            raise RuntimeError('Falta Vosk o su modelo español')
        rec = KaldiRecognizer(self.model, self.sample_rate)
        res = []
        for i in range(0, len(audio_bytes), 4000):
            chunk = audio_bytes[i : i + 4000]
            if rec.AcceptWaveform(chunk):
                res.append(json.loads(rec.Result())["text"])
        res.append(json.loads(rec.FinalResult())["text"])
        return " ".join(res)


@lru_cache(maxsize=1)
def recognizer():
    stt = STT()
    if not stt._has_model:
        raise RuntimeError("Falta Vosk o su modelo español en src/models")
    return stt


def transcribe_pcm(data: bytes) -> str:
    if not data or len(data) % 2 or len(data) > 960000:
        raise ValueError("Se requieren hasta 30 s de PCM mono de 16 bits a 16 kHz")
    return recognizer().transcribe_bytes(data).strip()
