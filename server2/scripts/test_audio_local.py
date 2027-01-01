"""Real offline inference. No microphone access, no cloud, no mocks of models."""
import io
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch
import wave
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding='utf-8')
from backend.audio import Audio
from backend.schemas import VoiceSettings
root = Path(__file__).resolve().parents[1]
settings = VoiceSettings(tts_enabled=True).model_dump()
audio = Audio(root/'models',lambda:settings)
phrase = 'Hola, soy BOBIK. Esta es una prueba de voz en español. Todo funciona en este ordenador.'
start = time.perf_counter()
with patch('socket.socket.connect', side_effect=RuntimeError('Red bloqueada durante inferencia')):
    raw = audio.synthesize(phrase)
    synthesized = time.perf_counter()
    result = audio.transcribe(raw)
    transcribed = time.perf_counter()
assert 'prueba' in result['text'].lower(),result
assert 'español' in result['text'].lower(),result
assert audio.wake_command(result['text'])[0], 'BOBIK no reconocido en audio sintetizado'
assert not audio.wake_command('Hola, abre la ventana')[0]
with patch('socket.socket.connect', side_effect=RuntimeError('Red bloqueada durante inferencia')):
    assert audio.transcribe(Audio.wav(bytes(32000)))['text'] == '', 'El silencio no debe crear comandos'
with wave.open(io.BytesIO(raw),'rb') as wav:
    duration = wav.getnframes()/wav.getframerate()
(root/'data'/'audio-selftest.wav').write_bytes(raw)
report = {'phrase':phrase,'transcription':result,'duration_seconds':duration,
          'piper_seconds':round(synthesized-start,3),'whisper_seconds':round(transcribed-synthesized,3),
          'network_connections':'blocked','microphone_used':False,'wake_live_test':False,
          'wake_from_synthesized_speech': audio.wake_command(result['text'])[0]}
(root/'data'/'audio-selftest.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(report,indent=2,ensure_ascii=False))
