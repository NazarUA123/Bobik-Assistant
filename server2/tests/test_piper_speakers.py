import io
import json
import sys
import types
import wave
from unittest.mock import patch

import pytest

from backend.audio import Audio
from backend.schemas import VoiceSettings


def test_official_speaker_map_and_synthesis(tmp_path):
    folder = tmp_path / 'piper'
    folder.mkdir()
    model = folder / 'es_ES-sharvard-medium.onnx'
    model.touch()
    model.with_suffix('.onnx.json').write_text(json.dumps({'speaker_id_map': {'M': 0, 'F': 1}}))
    settings = VoiceSettings(voice=model.stem, speaker_id=1, tts_enabled=True).model_dump()
    audio = Audio(tmp_path, lambda: settings)
    captured = {}

    class Voice:
        @staticmethod
        def load(path):
            return Voice()

        def synthesize_wav(self, text, wav, syn_config):
            captured.update(vars(syn_config))
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(22050)
            wav.writeframes(b'\0\0' * 100)

    fake = types.SimpleNamespace(PiperVoice=Voice, SynthesisConfig=lambda **kw: types.SimpleNamespace(**kw))
    with patch('backend.audio.installed', side_effect=lambda name: name == 'piper'), patch.dict(sys.modules, {'piper': fake}):
        assert audio.status()['tts']['speakers'] == [{'id': 0, 'name': 'M'}, {'id': 1, 'name': 'F'}]
        with wave.open(io.BytesIO(audio.synthesize('Hola')), 'rb') as result:
            assert result.getnframes() == 100
        assert captured['speaker_id'] == 1
        settings['speaker_id'] = 7
        with pytest.raises(RuntimeError, match='hablante'):
            audio.synthesize('Hola')


def test_older_settings_default_to_model_speaker():
    assert VoiceSettings.model_validate({'voice': 'es_ES-davefx-medium'}).speaker_id is None
