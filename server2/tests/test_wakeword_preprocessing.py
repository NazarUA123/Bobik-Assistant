"""Audio boundary validation without loading models or changing recordings."""
import hashlib
from pathlib import Path
import sys
import wave

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts' / 'wakeword'))
from train_recordings import read_wav


def recording(tmp_path, spans=(), clicks=(), rate=16000, channels=1):
    rng = np.random.default_rng(42)
    samples = rng.normal(0, 12, 4 * rate)
    for start, end in spans:
        samples[int(start * rate):int(end * rate)] += rng.normal(0, 1200, int(end * rate) - int(start * rate))
    for moment in clicks:
        samples[int(moment * rate)] = 16000
    raw = np.repeat(samples[:, None], channels, axis=1).astype(np.int16)
    path = tmp_path / 'example.wav'
    with wave.open(str(path), 'wb') as out:
        out.setnchannels(channels)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(raw.tobytes())
    return path


@pytest.mark.parametrize('rate,channels', [(16000, 1), (48000, 2)])
def test_one_word_in_phone_recording_ignores_distant_clicks(tmp_path, rate, channels):
    path = recording(tmp_path, [(1., 1.5)], [.1, 3.8], rate, channels)
    original = hashlib.sha256(path.read_bytes()).hexdigest()
    clip, info = read_wav(path, positive=True, return_info=True)
    assert clip.shape == (48000,)
    assert clip.dtype == np.int16
    assert .85 <= info['trim_start_seconds'] <= .95
    assert 1.55 <= info['trim_end_seconds'] <= 1.65
    assert info['ignored_transient_groups'] == 2
    assert not np.any(clip[:6400])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == original


@pytest.mark.parametrize('spans,message', [
    ([], 'no se detecta'),
    ([(.5, 1.), (2., 2.5)], 'segmentos de voz separados'),
    ([(.5, 3.)], 'máximo es 2 s'),
])
def test_rejects_unclear_multiple_or_long_speech_without_truncating(tmp_path, spans, message):
    path = recording(tmp_path, spans)
    with pytest.raises(ValueError, match=message) as error:
        read_wav(path, positive=True)
    assert path.name in str(error.value)


def test_negative_keeps_entire_phone_recording(tmp_path):
    path = recording(tmp_path, [(.5, 3.)], [3.8])
    clip, info = read_wav(path, return_info=True)
    with wave.open(str(path)) as source:
        original = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16)
    np.testing.assert_array_equal(clip, original)
    assert info['method'] == 'unchanged_negative'
