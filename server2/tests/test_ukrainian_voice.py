import io
import sys
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from backend.audio import Audio, bilingual_language_detection
from backend.schemas import VoiceSettings


@pytest.mark.parametrize(
    ('language', 'expected_language', 'expected_prompt'),
    [
        ('uk', 'uk', 'Розмова з Бобіком, особистим помічником.'),
        ('auto', None, None),
        ('es', 'es', 'Conversación con BOBIK, asistente personal.'),
    ],
)
def test_transcription_language_and_prompt_are_selected_together(
    tmp_path, monkeypatch, language, expected_language, expected_prompt
):
    settings = VoiceSettings(language=language).model_dump()
    audio = Audio(tmp_path, lambda: settings.copy())
    monkeypatch.setattr(audio, 'status', lambda: {'stt': {'available': True}})
    loads, calls = [], []
    text = 'Привіт, це українська мова.'

    class Whisper:
        def __init__(self, path, **kwargs):
            loads.append((path, kwargs))

        def transcribe(self, raw, **kwargs):
            assert isinstance(raw, io.BytesIO)
            assert raw.read() == b'provided-audio'
            calls.append(kwargs)
            segments = iter([SimpleNamespace(text=f'  {text}  ', start=0.2, end=2.4)])
            return segments, SimpleNamespace(language='uk')

    monkeypatch.setitem(sys.modules, 'faster_whisper', SimpleNamespace(WhisperModel=Whisper))
    result = audio.transcribe(b'provided-audio')

    assert result == {
        'text': text,
        'language': 'uk',
        'segments': [{'text': text, 'start': 0.2, 'end': 2.4}],
    }
    assert loads == [(str(tmp_path / 'whisper'), {
        'device': 'cpu', 'compute_type': 'int8', 'cpu_threads': 4, 'local_files_only': True,
    })]
    assert calls == [{
        'language': expected_language,
        'initial_prompt': expected_prompt,
        'vad_filter': True,
        'beam_size': 3,
        'condition_on_previous_text': False,
    }]
    if language in ('uk', 'auto'):
        assert 'Conversación' not in (calls[0]['initial_prompt'] or '')


@pytest.mark.parametrize('language', ['uk', 'auto', 'es'])
def test_voice_settings_language_round_trip(language):
    settings = VoiceSettings(
        language=language, voice='uk_UA-ukrainian_tts-medium', speaker_id=2,
    )
    restored = VoiceSettings.model_validate_json(settings.model_dump_json())
    assert restored.language == language
    assert restored.voice == 'uk_UA-ukrainian_tts-medium'
    assert restored.speaker_id == 2


@pytest.mark.parametrize('language', ['ua', 'uk_UA', 'ru', ''])
def test_voice_settings_reject_unsupported_language_identifiers(language):
    with pytest.raises(ValidationError):
        VoiceSettings(language=language)


def test_existing_voice_settings_keep_spanish_default():
    assert VoiceSettings.model_validate({'tts_enabled': True}).language == 'es'


@pytest.mark.parametrize('probabilities,expected', [
    ([('pl', .85), ('uk', .10), ('es', .05)], 'uk'),
    ([('pl', .85), ('es', .10), ('uk', .05)], 'es'),
    ([('ru', .8), ('en', .1), ('uk', .08), ('es', .02)], 'uk'),
    ([('es', .8), ('pl', .15), ('uk', .05)], 'es'),
])
def test_auto_detection_cannot_select_polish_or_other_languages(probabilities, expected):
    selected, confidence, allowed = bilingual_language_detection((probabilities[0][0], probabilities[0][1], probabilities))
    assert selected == expected
    assert confidence == dict(probabilities)[expected]
    assert {language for language, _ in allowed} <= {'es', 'uk'}


def test_bilingual_detection_rejects_a_model_without_allowed_languages():
    with pytest.raises(RuntimeError, match='multilingüe'):
        bilingual_language_detection(('en', 1.0, [('en', 1.0)]))


@pytest.mark.parametrize('winner', ['es', 'uk'])
def test_auto_whisper_uses_restricted_detector_before_text_decoding(tmp_path, monkeypatch, winner):
    settings = VoiceSettings(language='auto').model_dump()
    audio = Audio(tmp_path, lambda: settings.copy())
    monkeypatch.setattr(audio, 'status', lambda: {'stt': {'available': True}})
    calls = []

    class Whisper:
        def __init__(self, *args, **kwargs):
            pass

        def detect_language(self, **kwargs):
            calls.append(kwargs)
            other = 'uk' if winner == 'es' else 'es'
            return 'pl', .9, [('pl', .9), (winner, .08), (other, .02)]

        def transcribe(self, raw, **kwargs):
            assert kwargs['language'] is None
            selected, _, probabilities = self.detect_language(features='existing-features')
            assert selected == winner
            assert {language for language, _ in probabilities} == {'es', 'uk'}
            text = 'Hola, soy BOBIK.' if selected == 'es' else 'Привіт, я Бобік.'
            return iter([SimpleNamespace(text=text, start=0, end=1)]), SimpleNamespace(language=selected)

    monkeypatch.setitem(sys.modules, 'faster_whisper', SimpleNamespace(WhisperModel=Whisper))
    result = audio.transcribe(b'audio')
    assert result['language'] == winner
    assert len(calls) == 1  # Same acoustic inference; no second transcription.


@pytest.mark.parametrize(
    ('language', 'voice', 'speaker', 'text', 'expected_voice', 'expected_speaker', 'spoken_text'),
    [
        ('auto', 'es_ES-sharvard-medium', 1, 'Привіт, Дякую.',
         'uk_UA-ukrainian_tts-medium', None, 'привіт, дякую.'),
        ('auto', 'es_ES-sharvard-medium', 1, 'Hola, soy BOBIK.',
         'es_ES-sharvard-medium', 1, 'Hola, soy BOBIK.'),
        ('uk', 'uk_UA-ukrainian_tts-medium', 2, 'Привіт, Дякую.',
         'uk_UA-ukrainian_tts-medium', 2, 'привіт, дякую.'),
        ('uk', 'es_ES-sharvard-medium', 1, 'Привіт, Дякую.',
         'uk_UA-ukrainian_tts-medium', None, 'привіт, дякую.'),
    ],
)
def test_bilingual_synthesis_selects_voice_without_mutating_settings(
    tmp_path, monkeypatch, language, voice, speaker, text,
    expected_voice, expected_speaker, spoken_text,
):
    folder = tmp_path / 'piper'
    folder.mkdir()
    for model in ('es_ES-sharvard-medium', 'uk_UA-ukrainian_tts-medium'):
        (folder / f'{model}.onnx').touch()
        (folder / f'{model}.onnx.json').write_text('{}')
    settings = VoiceSettings(
        language=language, voice=voice, speaker_id=speaker, tts_enabled=True,
    ).model_dump()
    original_settings = settings.copy()
    audio = Audio(tmp_path, lambda: settings)
    loads, utterances = [], []

    class Voice:
        @staticmethod
        def load(path):
            loads.append(path)
            return Voice()

        def synthesize_wav(self, text, wav, syn_config):
            utterances.append((text, syn_config))
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(22050)
            wav.writeframes(b'\x01\x00' * 100)

    monkeypatch.setattr('backend.audio.installed', lambda module: module == 'piper')
    monkeypatch.setattr(audio, '_piper_api', lambda: (Voice, lambda **kwargs: kwargs))
    monkeypatch.setattr(audio, 'speakers', lambda model: [{'id': i} for i in range(3)])

    assert audio.synthesize(text).startswith(b'RIFF')
    assert loads == [str(folder / f'{expected_voice}.onnx')]
    assert utterances == [(spoken_text, {
        'length_scale': 1.0, 'volume': 0.85, 'speaker_id': expected_speaker,
    })]
    assert settings == original_settings
