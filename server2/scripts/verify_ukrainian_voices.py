"""Offline synthesis checks for the installed Ukrainian voice choices.

Uses temporary in-memory voice settings. Never changes saved preferences,
opens a microphone, plays audio, or calls a conversation provider.
"""
import array
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
import wave

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.audio import Audio
from backend.schemas import VoiceSettings
from backend.tls import verified_context

OUT = ROOT / 'data/browser-check/ukrainian-voices'
OUT.mkdir(parents=True, exist_ok=True)
with httpx.Client(trust_env=False, verify=verified_context(), timeout=10) as client:
    client.get('http://127.0.0.1:8000/api/session').raise_for_status()
    before = client.get('http://127.0.0.1:8000/api/voice/status').json()['settings']
settings = VoiceSettings.model_validate(before).model_dump()
report = {'checked_at': datetime.now(timezone.utc).isoformat(), 'physical_speaker_tested': False,
          'settings_changed': False, 'voices': []}
text = 'Привіт, я Бобік. Сьогодні я розмовляю українською. Обери голос, який тобі подобається.'
for voice in ('uk_UA-tetiana-high', 'uk_UA-mykyta-high', 'uk_UA-lada-medium'):
    current = {**settings, 'ukrainian_voice': voice, 'ukrainian_speaker_id': None, 'tts_enabled': True}
    audio = Audio(ROOT / 'models', lambda: current)
    raw = audio.synthesize(text, language='uk')
    (OUT / (voice + '.wav')).write_bytes(raw)
    with wave.open(io.BytesIO(raw)) as wav:
        assert wav.getsampwidth() == 2
        samples = array.array('h', wav.readframes(wav.getnframes()))
        seconds = wav.getnframes() / wav.getframerate()
        peak = max(abs(value) for value in samples)
        assert seconds > 1 and peak > 100
        item = {'voice': voice, 'seconds': round(seconds, 3), 'peak_pcm16': peak,
                'model_sha256': hashlib.sha256((ROOT / 'models/piper' / (voice + '.onnx')).read_bytes()).hexdigest(),
                'wav_sha256': hashlib.sha256(raw).hexdigest()}
        report['voices'].append(item)
with httpx.Client(trust_env=False, verify=verified_context(), timeout=10) as client:
    client.get('http://127.0.0.1:8000/api/session').raise_for_status()
    after = client.get('http://127.0.0.1:8000/api/voice/status').json()['settings']
assert before == after
report['passed'] = True
(OUT / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(report, ensure_ascii=True, indent=2))
