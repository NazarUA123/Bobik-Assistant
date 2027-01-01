# src/backend/voice/tts.py
"""TTS component with graceful fallback."""

import subprocess
from pathlib import Path

class TTS:
    def __init__(self, voice: str = "en-us-amy", sample_rate: int = 22050):
        self.voice = voice
        self.sample_rate = sample_rate
        # Check for piper binary, but allow fallback
        if not (Path("piper").exists() or Path("piper.exe").exists()):
            self._has_piper = False
        else:
            self._has_piper = True

    def speak(self, text: str, out_path: str | Path) -> Path:
        if not self._has_piper:
            raise FileNotFoundError("El ejecutable 'piper' no se encontró en el PATH.")
        cmd = ["piper", "-w", str(out_path), "-v", self.voice, "-r", str(self.sample_rate)]
        subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True, check=True)
        return Path(out_path)

    def synthesize_bytes(self, text: str) -> bytes:
        if not self._has_piper:
            raise FileNotFoundError('Piper no está instalado. Usa la voz del navegador o de Android.')
        cmd = ["piper", "-w", "-", "-v", self.voice, "-r", str(self.sample_rate)]
        result = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True, check=True)
        return result.stdout
