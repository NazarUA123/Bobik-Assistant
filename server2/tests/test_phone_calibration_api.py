"""Phone-format upload contract; fixtures do not claim real microphone validation."""
import io
from pathlib import Path
import sys
import wave

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create_app


def phone_wav(seconds=4, rate=16000):
    out = io.BytesIO()
    with wave.open(out, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b'\x10\x00' * int(seconds * rate))
    return out.getvalue()


def test_phone_samples_persist_without_conversation_or_cloud(tmp_path):
    app = create_app(tmp_path)
    audio = phone_wav()
    with TestClient(app) as client:
        assert client.post('/api/voice/wakeword/samples?kind=positive', content=audio).status_code == 401
        client.get('/api/session')
        for kind in ('positive', 'negative'):
            response = client.post('/api/voice/wakeword/samples?kind=' + kind, content=audio,
                                   headers={'content-type': 'audio/wav'})
            assert response.status_code == 200, response.text
            assert response.json()[kind] == 1
            saved = list((tmp_path / 'wakeword/user' / kind).glob('*.wav'))
            assert len(saved) == 1 and saved[0].read_bytes() == audio
        assert client.get('/api/chat/history').json() == []
        assert client.post('/api/voice/wakeword/train', json={}).status_code == 422
        assert client.get('/api/voice/wakeword/calibration').json()['training']['state'] == 'idle'
    # Reopening the backend recovers samples; no trained-model claim.
    with TestClient(create_app(tmp_path)) as client:
        client.get('/api/session')
        status = client.get('/api/voice/wakeword/calibration').json()
        assert status['positive'] == status['negative'] == 1


def test_phone_samples_reject_invalid_audio_and_size(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        client.get('/api/session')
        for raw in (b'broken', phone_wav(seconds=1, rate=22050), phone_wav(seconds=.1)):
            assert client.post('/api/voice/wakeword/samples?kind=positive', content=raw).status_code == 422
        assert client.post('/api/voice/wakeword/samples?kind=negative', content=b'x' * 160101).status_code == 413
        status = client.get('/api/voice/wakeword/calibration').json()
        assert status['positive'] == status['negative'] == 0
