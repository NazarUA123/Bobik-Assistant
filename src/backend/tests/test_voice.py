# src/backend/tests/test_voice.py
import pytest
import wave
from unittest.mock import Mock

from src.backend.voice import stt as speech
from src.backend.voice.tts import TTS

@pytest.fixture
def sample(tmp_path):
    path = str(tmp_path / 'silencio.wav')
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(bytes(32000))
    return path

@pytest.fixture
def stt(monkeypatch, tmp_path):
    recognizer = Mock()
    recognizer.AcceptWaveform.return_value = False
    recognizer.FinalResult.return_value = '{"text": ""}'
    monkeypatch.setattr(speech, 'Model', Mock())
    monkeypatch.setattr(speech, 'KaldiRecognizer', Mock(return_value=recognizer))
    return speech.STT(model_path=str(tmp_path))

@pytest.fixture
def tts(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    return TTS()

def test_stt_transcribe_file(stt, sample):
    assert stt.transcribe_file(sample).strip() == ''
    rec = speech.KaldiRecognizer.return_value
    assert b''.join(call.args[0] for call in rec.AcceptWaveform.call_args_list) == bytes(32000)

def test_tts_without_piper(tts):
    assert not tts._has_piper
    with pytest.raises(FileNotFoundError):
        tts.synthesize_bytes("Hola mundo")
