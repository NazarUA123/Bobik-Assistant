# src/backend/voice/stt.py
"""STT component with graceful fallback."""

import json
import wave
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
            model_path = str(Path(__file__).resolve().parents[2] / "models" / "vosk-model-es-0.22")
        self.model_path = Path(model_path)
        if not self.model_path.exists() or Model is None:
            # Fallback: use a very small dummy model if possible
            self._has_model = False
        else:
            self._has_model = True
            self.model = Model(str(self.model_path))

    def transcribe_file(self, wav_path: str) -> str:
        if not self._has_model:
            # Return placeholder text
            return "[transcribed]"
        wf = wave.open(wav_path, "rb")
        if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != self.sample_rate:
            raise ValueError("Archivo WAV debe ser mono, 16‑bit, 16 kHz")
        rec = KaldiRecognizer(self.model, self.sample_rate)
        res = []
        while True:
            data = wf.readframes(4000)
            if len(data) == 0:
                break
            if rec.AcceptWaveform(data):
                res.append(json.loads(rec.Result())["text"])
        res.append(json.loads(rec.FinalResult())["text"])
        return " ".join(res)

    def transcribe_bytes(self, audio_bytes: bytes) -> str:
        if not self._has_model:
            return "[transcribed]"
        rec = KaldiRecognizer(self.model, self.sample_rate)
        res = []
        for i in range(0, len(audio_bytes), 4000):
            chunk = audio_bytes[i : i + 4000]
            if rec.AcceptWaveform(chunk):
                res.append(json.loads(rec.Result())["text"])
        res.append(json.loads(rec.FinalResult())["text"])
        return " ".join(res)
