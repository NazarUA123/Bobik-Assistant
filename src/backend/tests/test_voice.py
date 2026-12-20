# src/backend/tests/test_voice.py
import pytest
from pathlib import Path

from src.backend.voice.stt import STT
from src.backend.voice.tts import TTS

SAMPLE_WAV = str(Path(__file__).parent / "sample.wav")
if not Path(SAMPLE_WAV).exists():
    import wave, struct
    with wave.open(SAMPLE_WAV, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(struct.pack("h", 0) * 16000)

@pytest.fixture
def stt():
    return STT()

@pytest.fixture
def tts():
    return TTS()

def test_stt_transcribe_file(stt):
    txt = stt.transcribe_file(str(SAMPLE_WAV))
    assert isinstance(txt, str)

def test_tts_generate(tts):
    out = tts.synthesize_bytes("Hola mundo")
    assert isinstance(out, bytes)
    assert len(out) > 0
