"""Session-protected phone snapshots use bounded, isolated worker inference."""
import asyncio
import io
from pathlib import Path
import sys
from unittest.mock import Mock
import wave

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create_app
from backend.phone_wake import PhoneWakeDetector


STATUS = {'available': True, 'model': 'bobik_user_candidate',
          'threshold': .95, 'experimental': True}
RESULT = {'detected': True, 'score': .98, 'threshold': .95,
          'model': 'bobik_user_candidate'}
DETECT = '/api/voice/wakeword/detect'
PHONE = '/api/voice/wakeword/phone'


def wav(seconds=.4, rate=16000, channels=1, width=2):
    out = io.BytesIO()
    with wave.open(out, 'wb') as sample:
        sample.setnchannels(channels)
        sample.setsampwidth(width)
        sample.setframerate(rate)
        sample.writeframes(b'\0' * int(seconds * rate) * channels * width)
    return out.getvalue()


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    app = create_app(tmp_path, transport=httpx.MockTransport(lambda _: httpx.Response(200, json={})))
    detector = Mock()
    detector.status.return_value = STATUS

    def detect(raw):
        # The request's event loop must remain available during inference.
        with pytest.raises(RuntimeError, match='no running event loop'):
            asyncio.get_running_loop()
        PhoneWakeDetector._read_pcm(raw)
        return RESULT

    detector.detect.side_effect = detect
    app.state.phone_wake = detector
    monkeypatch.setattr(app.state.audio, 'start_wake', Mock(side_effect=AssertionError('PC microphone opened')))
    monkeypatch.setattr(app.state.audio, 'transcribe', Mock(side_effect=AssertionError('STT called')))
    monkeypatch.setattr(app.state.conversations, 'prepare', Mock(side_effect=AssertionError('Conversation created')))
    with TestClient(app) as client:
        yield client, app, detector
    detector.close.assert_called_once_with()


def test_phone_detection_requires_existing_session_and_origin(runtime):
    client, _, detector = runtime
    assert client.get(PHONE).status_code == 401
    assert client.post(DETECT, content=wav(), headers={'content-type': 'audio/wav'}).status_code == 401
    client.get('/api/session')
    assert client.post(DETECT, content=wav(), headers={
        'content-type': 'audio/wav', 'origin': 'https://untrusted.test'}).status_code == 403
    assert client.get(PHONE, headers={'sec-fetch-site': 'cross-site'}).status_code == 403
    detector.status.assert_not_called()
    detector.detect.assert_not_called()


@pytest.mark.parametrize('seconds', [.4, 4])
def test_phone_detection_contract_and_no_side_effects(runtime, seconds):
    client, app, detector = runtime
    client.get('/api/session')
    before = app.state.db.setting('voice', {})
    assert client.get(PHONE).json() == STATUS
    raw = wav(seconds)
    response = client.post(DETECT, content=raw, headers={'content-type': 'audio/wav; codecs=1'})
    assert response.status_code == 200, response.text
    assert response.json() == RESULT
    detector.detect.assert_called_once_with(raw)
    assert app.state.db.setting('voice', {}) == before
    assert app.state.db.conversations() == []
    with app.state.db.connect() as conn:
        assert conn.execute('SELECT count(*) FROM actions').fetchone()[0] == 0


@pytest.mark.parametrize('content_type', ['', 'application/json', 'audio/pcm', 'text/plain'])
def test_phone_detection_requires_wav_content_type(runtime, content_type):
    client, _, detector = runtime
    client.get('/api/session')
    response = client.post(DETECT, content=wav(), headers={'content-type': content_type})
    assert response.status_code == 415
    detector.detect.assert_not_called()


@pytest.mark.parametrize('raw', [b'', b'not WAV', wav(rate=22050), wav(channels=2),
                               wav(width=1), wav(.399), wav(4.001), wav()[:-2]])
def test_phone_detection_rejects_invalid_format_and_duration(runtime, raw):
    client, _, _ = runtime
    client.get('/api/session')
    assert client.post(DETECT, content=raw, headers={'content-type': 'audio/wav'}).status_code == 422


def test_phone_detection_bounds_streamed_body(runtime):
    client, _, detector = runtime
    client.get('/api/session')
    raw = wav(4)
    raw += b'\0' * (PhoneWakeDetector.maximum_bytes - len(raw))
    assert client.post(DETECT, content=iter([raw[:64000], raw[64000:]]),
                       headers={'content-type': 'audio/wav'}).status_code == 200
    detector.detect.reset_mock()
    assert client.post(DETECT, content=iter([raw, b'x']),
                       headers={'content-type': 'audio/wav'}).status_code == 413
    detector.detect.assert_not_called()


def test_phone_detector_unavailable_is_service_unavailable(runtime):
    client, _, detector = runtime
    client.get('/api/session')
    detector.status.return_value = {**STATUS, 'available': False, 'model': None}
    detector.detect.side_effect = RuntimeError('Modelo local no disponible')
    assert client.get(PHONE).json()['available'] is False
    response = client.post(DETECT, content=wav(), headers={'content-type': 'audio/wav'})
    assert response.status_code == 503
    assert response.json() == {'detail': 'Modelo local no disponible'}
