"""Independent bilingual Piper selections survive saves and reject stale speakers."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.audio import Audio
from backend.main import create_app
from backend.schemas import VoiceSettings
from test_mobile import TOKEN, runtime as mobile_runtime


SPANISH = 'es_ES-sharvard-medium'
UKRAINIAN = 'uk_UA-ukrainian_tts-medium'
SPEAKERS = {
    SPANISH: {'M': 0, 'F': 1},
    UKRAINIAN: {'lada': 0, 'mykyta': 1, 'tetiana': 2},
}


def install_voice_fixtures(root):
    folder = root / 'piper'
    folder.mkdir(parents=True)
    for voice, speakers in SPEAKERS.items():
        (folder / f'{voice}.onnx').touch()
        (folder / f'{voice}.onnx.json').write_text(
            json.dumps({'speaker_id_map': speakers}), encoding='utf-8',
        )
    return folder


def test_old_settings_leave_the_separate_ukrainian_selection_unset():
    settings = VoiceSettings.model_validate({'voice': UKRAINIAN, 'speaker_id': 2})
    assert settings.ukrainian_voice is None
    assert settings.ukrainian_speaker_id is None
    assert settings.voice == UKRAINIAN
    assert settings.speaker_id == 2


def test_independent_voice_and_speaker_settings_round_trip():
    settings = VoiceSettings(
        voice=SPANISH, speaker_id=1, ukrainian_voice=UKRAINIAN,
        ukrainian_speaker_id=2, language='auto',
    )
    restored = VoiceSettings.model_validate_json(settings.model_dump_json())
    assert restored == settings
    assert restored.speaker_id == 1
    assert restored.ukrainian_speaker_id == 2


@pytest.mark.parametrize('voice', [SPANISH, '../uk_UA-voice', 'uk_UA-voice/other', ''])
def test_ukrainian_selection_rejects_other_language_and_path_values(voice):
    with pytest.raises(ValidationError):
        VoiceSettings(ukrainian_voice=voice)


@pytest.mark.parametrize('speaker', [-1, 10001])
def test_ukrainian_speaker_uses_the_same_valid_range_as_spanish(speaker):
    with pytest.raises(ValidationError):
        VoiceSettings(ukrainian_speaker_id=speaker)


@pytest.mark.parametrize(
    'language,text,spanish_voice,spanish_speaker,ukrainian_voice,ukrainian_speaker,expected_voice,expected_speaker',
    [
        ('auto', 'Привіт, Бобік.', SPANISH, 1, UKRAINIAN, 2, UKRAINIAN, 2),
        ('auto', 'Hola, BOBIK.', SPANISH, 1, UKRAINIAN, 2, SPANISH, 1),
        ('uk', 'Привіт, Бобік.', SPANISH, 1, UKRAINIAN, 0, UKRAINIAN, 0),
        ('uk', 'Привіт, Бобік.', UKRAINIAN, 1, UKRAINIAN, 2, UKRAINIAN, 2),
        ('uk', 'Привіт, Бобік.', UKRAINIAN, 2, None, None, UKRAINIAN, 2),
        ('auto', 'Привіт, Бобік.', SPANISH, 1, None, None, UKRAINIAN, None),
    ],
)
def test_synthesis_keeps_language_speakers_independent(
    tmp_path, monkeypatch, language, text, spanish_voice, spanish_speaker,
    ukrainian_voice, ukrainian_speaker, expected_voice, expected_speaker,
):
    folder = install_voice_fixtures(tmp_path)
    settings = VoiceSettings(
        tts_enabled=True, language=language, voice=spanish_voice,
        speaker_id=spanish_speaker, ukrainian_voice=ukrainian_voice,
        ukrainian_speaker_id=ukrainian_speaker,
    ).model_dump()
    original = settings.copy()
    audio = Audio(tmp_path, lambda: settings)
    loads, utterances = [], []

    class Voice:
        @staticmethod
        def load(path):
            loads.append(path)
            return Voice()

        def synthesize_wav(self, spoken, wav, syn_config):
            utterances.append((spoken, syn_config['speaker_id']))
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(22050)
            wav.writeframes(b'\0\0' * 10)

    monkeypatch.setattr('backend.audio.installed', lambda module: module == 'piper')
    monkeypatch.setattr(audio, '_piper_api', lambda: (Voice, lambda **kwargs: kwargs))
    assert audio.synthesize(text).startswith(b'RIFF')
    assert loads == [str(folder / f'{expected_voice}.onnx')]
    expected_text = text.lower() if expected_voice == UKRAINIAN else text
    assert utterances == [(expected_text, expected_speaker)]
    assert settings == original


@pytest.fixture
def runtime(tmp_path):
    app = create_app(tmp_path / 'data', transport=httpx.MockTransport(
        lambda _: httpx.Response(200, json={}),
    ))
    models = tmp_path / 'models'
    install_voice_fixtures(models)
    app.state.audio.root = models
    with TestClient(app) as client:
        client.get('/api/session').raise_for_status()
        yield client, app, models


def test_save_persists_both_speakers_and_invalid_ukrainian_speaker_preserves_them(runtime):
    client, app, _ = runtime
    settings = VoiceSettings(
        voice=SPANISH, speaker_id=1, ukrainian_voice=UKRAINIAN,
        ukrainian_speaker_id=2, language='auto',
    ).model_dump()
    response = client.put('/api/voice/settings', json=settings)
    assert response.status_code == 200, response.text
    assert response.json()['settings'] == settings
    assert app.state.db.setting('voice', {}) == settings
    invalid = {**settings, 'ukrainian_speaker_id': 9}
    assert client.put('/api/voice/settings', json=invalid).status_code == 422
    assert client.get('/api/voice/status').json()['settings'] == settings
    assert app.state.db.setting('voice', {}) == settings


@pytest.mark.parametrize('missing_file', ['.onnx', '.onnx.json'])
def test_explicit_ukrainian_selection_requires_complete_local_model(runtime, missing_file):
    client, app, models = runtime
    before = client.get('/api/voice/status').json()['settings']
    (models / 'piper' / f'{UKRAINIAN}{missing_file}').unlink()
    payload = {**before, 'ukrainian_voice': UKRAINIAN, 'ukrainian_speaker_id': None}
    assert client.put('/api/voice/settings', json=payload).status_code == 422
    assert client.get('/api/voice/status').json()['settings'] == before
    assert app.state.db.setting('voice', {}) == {}


def test_legacy_ukrainian_speaker_is_validated_against_the_legacy_model(runtime):
    client, _, _ = runtime
    settings = VoiceSettings(voice=UKRAINIAN, speaker_id=2).model_dump()
    assert client.put('/api/voice/settings', json=settings).status_code == 200
    settings['ukrainian_speaker_id'] = 9
    assert client.put('/api/voice/settings', json=settings).status_code == 422


@pytest.mark.parametrize(
    'saved_language,preview_language,text,expected_voice,expected_speaker',
    [
        ('es', 'uk', 'Привіт, Бобік.', UKRAINIAN, 2),
        ('uk', 'es', 'Hola, BOBIK.', SPANISH, 1),
    ],
)
def test_preview_overrides_language_for_one_sample_without_saving(
    runtime, monkeypatch, saved_language, preview_language, text,
    expected_voice, expected_speaker,
):
    client, app, models = runtime
    settings = VoiceSettings(
        tts_enabled=True, language=saved_language, voice=SPANISH, speaker_id=1,
        ukrainian_voice=UKRAINIAN, ukrainian_speaker_id=2,
    ).model_dump()
    assert client.put('/api/voice/settings', json=settings).status_code == 200
    loads, utterances = [], []

    class Voice:
        @staticmethod
        def load(path):
            loads.append(path)
            return Voice()

        def synthesize_wav(self, spoken, wav, syn_config):
            utterances.append((spoken, syn_config['speaker_id']))
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(22050)
            wav.writeframes(b'\0\0' * 10)

    monkeypatch.setattr('backend.audio.installed', lambda module: module == 'piper')
    monkeypatch.setattr(app.state.audio, '_piper_api', lambda: (Voice, lambda **kwargs: kwargs))
    response = client.post('/api/audio/tts/preview', json={
        'text': text, 'language': preview_language,
    })
    assert response.status_code == 200, response.text
    assert response.headers['content-type'] == 'audio/wav'
    assert response.content.startswith(b'RIFF')
    assert loads == [str(models / 'piper' / f'{expected_voice}.onnx')]
    assert utterances == [(text.lower() if expected_voice == UKRAINIAN else text, expected_speaker)]
    assert client.get('/api/voice/status').json()['settings'] == settings
    assert app.state.db.setting('voice', {}) == settings


@pytest.mark.parametrize('language', ['auto', 'ru', 'ua', None])
def test_preview_rejects_unsupported_language_without_synthesis(runtime, monkeypatch, language):
    client, app, _ = runtime

    def unexpected_synthesis(*args, **kwargs):
        raise AssertionError('An invalid preview must not reach Piper')

    monkeypatch.setattr(app.state.audio, 'synthesize', unexpected_synthesis)
    response = client.post('/api/audio/tts/preview', json={'text': 'Hola', 'language': language})
    assert response.status_code == 422
    assert app.state.db.setting('voice', {}) == {}


def test_preview_is_not_forwarded_by_the_lan_gateway(tmp_path):
    app, _, calls = mobile_runtime(tmp_path)
    with TestClient(app, base_url='https://192.168.1.10:9443') as client:
        response = client.post('/api/audio/tts/preview', json={
            'text': 'Привіт', 'language': 'uk',
        }, headers={'authorization': 'Bearer ' + TOKEN})
        assert response.status_code == 403
        assert response.json()['detail'] == 'mobile_route_forbidden'
        assert not calls
