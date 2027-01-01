# src/backend/voice/wake_word.py
"""Wake‑word con openWakeWord."""

import subprocess
from pathlib import Path

class WakeWord:
    def __init__(self, model_path: str | Path = None, sensitivity: float = 0.5):
        if model_path is None:
            model_path = Path(__file__).resolve().parents[2] / "models" / "wake_word_model.pickle"
        if not Path(model_path).exists():
            raise FileNotFoundError(f"Modelo wake‑word no encontrado en {model_path}")
        self.model_path = str(model_path)
        self.sensitivity = sensitivity

    def detect(self, wav_path: str) -> bool:
        cmd = ["openWakeWord", "detect", "-m", self.model_path, "-s", str(self.sensitivity), wav_path]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return "Detected" in result.stdout
