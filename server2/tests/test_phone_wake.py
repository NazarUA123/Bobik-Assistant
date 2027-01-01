"""Snapshot inference contract without accessing a microphone or a provider."""
import io
from pathlib import Path
import sys
import threading
import types
import wave

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.phone_wake import PhoneWakeDetector


def wav(seconds=0.64, rate=16000, channels=1, width=2, samples=None):
    out = io.BytesIO()
    with wave.open(out, 'wb') as audio:
        audio.setnchannels(channels)
        audio.setsampwidth(width)
        audio.setframerate(rate)
        audio.writeframes(samples if samples is not None else b'\0' * (int(seconds * rate) * channels * width))
    return out.getvalue()


def speech_samples(seconds=.64, spans=((.16, .32),), clicks=()):
    samples = np.zeros(round(seconds * 16000), dtype=np.int16)
    for start, end in spans:
        # Sustained energy without a DC offset; no random global state.
        count = round((end - start) * 16000)
        samples[round(start * 16000):round(start * 16000) + count] = np.resize(
            np.array([-1234, 1234], dtype=np.int16), count)
    for moment in clicks:
        samples[round(moment * 16000)] = 30000
    return samples


def speech_wav():
    return wav(samples=speech_samples().tobytes())


def detector(tmp_path, monkeypatch, model_type=None):
    folder = tmp_path / 'wakeword'
    folder.mkdir()
    for name in ('bobik_user_candidate.onnx', 'melspectrogram.onnx', 'embedding_model.onnx'):
        (folder / name).write_bytes(b'model')
    monkeypatch.setattr('backend.phone_wake.installed', lambda module: True)
    if model_type is not None:
        monkeypatch.setitem(sys.modules, 'openwakeword.model', types.SimpleNamespace(Model=model_type))
    return PhoneWakeDetector(tmp_path, lambda: {'sensitivity': 0.65})


@pytest.mark.parametrize('raw', [b'not-wav', wav(seconds=.3), wav(seconds=4.1),
                                      wav(rate=22050), wav(channels=2), wav(width=1),
                                      wav()[:-2], b'X' * 128101])
def test_rejects_invalid_or_incomplete_snapshot_before_loading(tmp_path, monkeypatch, raw):
    def forbidden(**kwargs):
        pytest.fail('Invalid audio must not load the wake-word model')
    engine = detector(tmp_path, monkeypatch, forbidden)
    with pytest.raises(ValueError):
        engine.detect(raw)
    assert engine._detector is None


def test_unavailable_model_is_reported_without_loading_or_side_effects(tmp_path):
    engine = PhoneWakeDetector(tmp_path, lambda: {})
    assert engine.status() == {'available': False, 'model': None, 'threshold': .95, 'experimental': True}
    with pytest.raises(RuntimeError, match='Falta el detector'):
        engine.detect(wav())
    assert not list(tmp_path.iterdir())


def test_aligned_frames_and_only_trained_windows_are_scored(tmp_path, monkeypatch):
    models = []
    frames = []

    class Model:
        def __init__(self, **kwargs):
            models.append(self)
            assert kwargs['inference_framework'] == 'onnx'
            assert Path(kwargs['wakeword_models'][0]).name == 'bobik_user_candidate.onnx'
            self.resets = 0

        def reset(self):
            self.resets += 1
            self.index = -1

        def predict(self, raw):
            assert raw.shape == (1280,) and raw.dtype == np.int16
            frames.append(raw.copy())
            self.index += 1
            # Startup values are deliberately higher than the valid score.
            return {'bobik': .999 if self.index < 16 else .97}

    engine = detector(tmp_path, monkeypatch, Model)
    samples = speech_samples()
    answer = engine.detect(wav(samples=samples.tobytes()))
    assert answer == {'detected': True, 'score': .97, 'threshold': .95,
                      'model': 'bobik_user_candidate', 'wake_end_ms': 420.}
    assert len(frames) == 26
    expected = engine._prepare_snapshot(samples)
    np.testing.assert_array_equal(np.concatenate(frames), expected[:26 * 1280])
    assert not np.any(expected[:6400])
    assert engine.detect(speech_wav()) == answer
    assert len(models) == 1 and models[0].resets == 2


@pytest.mark.parametrize('samples', [
    np.zeros(51200, dtype=np.int16),
    np.full(51200, 40, dtype=np.int16),
    speech_samples(3.2, spans=(), clicks=(.2, .22, .24, 2.8)),
    speech_samples(3.2, spans=((.4, .7), (1.5, 1.8))),
    speech_samples(3.2, spans=((.3, 2.5),)),
    speech_samples(3.2, spans=((0., .4),)),
    speech_samples(3.2, spans=((2.8, 3.2),)),
])
def test_silence_transients_separate_long_or_incomplete_segments_skip_model(tmp_path, monkeypatch, samples):
    def forbidden(**kwargs):
        pytest.fail('Audio without a complete isolated word must not load ONNX')

    engine = detector(tmp_path, monkeypatch, forbidden)
    assert engine.detect(wav(samples=samples.tobytes())) == {
        'detected': False, 'score': 0., 'threshold': .95, 'model': 'bobik_user_candidate'}
    assert engine._detector is None


def test_preprocessing_matches_training_and_is_invariant_to_snapshot_position(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts' / 'wakeword'))
    from train_recordings import read_wav

    # Two syllables separated by less than 200 ms form one word. Distant clicks
    # must not move the crop. A non-multiple of 1280 exercises the raw WAV tail.
    samples = speech_samples(3.17, spans=((1., 1.16), (1.3, 1.5)), clicks=(.2, 2.8))
    source = tmp_path / 'example.wav'
    source.write_bytes(wav(samples=samples.tobytes()))
    expected = read_wav(source, positive=True)
    prepared = PhoneWakeDetector._prepare_snapshot(samples)
    np.testing.assert_array_equal(prepared, expected)
    shifted = np.concatenate((np.zeros(10240, dtype=np.int16), samples))[:len(samples)]
    np.testing.assert_array_equal(PhoneWakeDetector._prepare_snapshot(shifted), expected)
    candidate, end = PhoneWakeDetector._prepare_candidate(samples)
    shifted_candidate, shifted_end = PhoneWakeDetector._prepare_candidate(shifted)
    np.testing.assert_array_equal(candidate, expected)
    np.testing.assert_array_equal(shifted_candidate, expected)
    assert end == 25600  # Speech ends at 1.5 s, plus 100 ms of crop context.
    assert shifted_end == end + 10240


@pytest.mark.parametrize('score', [.97, .2])
def test_wake_end_tracks_original_snapshot_timing_only_when_detected(tmp_path, monkeypatch, score):
    class Model:
        def __init__(self, **kwargs):
            pass

        def reset(self):
            pass

        def predict(self, raw):
            return {'bobik': score}

    engine = detector(tmp_path, monkeypatch, Model)
    for start, expected_end_ms in ((.4, 660.), (1.04, 1300.)):
        samples = speech_samples(2.4, spans=((start, start + .16),))
        answer = engine.detect(wav(samples=samples.tobytes()))
        assert answer['detected'] is (score >= .95)
        if answer['detected']:
            assert answer['wake_end_ms'] == expected_end_ms
        else:
            assert 'wake_end_ms' not in answer


def test_startup_scores_cannot_trigger_detection(tmp_path, monkeypatch):
    class Model:
        def __init__(self, **kwargs):
            pass

        def reset(self):
            self.index = -1

        def predict(self, raw):
            self.index += 1
            return {'bobik': 1. if self.index < 16 else .2}

    engine = detector(tmp_path, monkeypatch, Model)
    assert engine.detect(speech_wav())['score'] == .2
    assert engine.detect(speech_wav())['detected'] is False


def test_inference_state_is_not_shared_by_simultaneous_requests(tmp_path, monkeypatch):
    started = threading.Event()
    finish = threading.Event()
    failures = []

    class Model:
        def __init__(self, **kwargs):
            pass

        def reset(self):
            pass

        def predict(self, raw):
            started.set()
            assert finish.wait(timeout=3)
            return {'bobik': .1}

    engine = detector(tmp_path, monkeypatch, Model)

    def infer():
        try:
            engine.detect(speech_wav())
        except Exception as exc:
            failures.append(exc)

    worker = threading.Thread(target=infer, daemon=True)
    worker.start()
    assert started.wait(timeout=3)
    try:
        with pytest.raises(RuntimeError, match='ocupado'):
            engine.detect(speech_wav())
    finally:
        finish.set()
        worker.join(timeout=3)
    assert not worker.is_alive() and not failures


def test_model_reloads_when_artifact_changes_and_close_releases_cache(tmp_path, monkeypatch):
    constructions = []

    class Model:
        def __init__(self, **kwargs):
            constructions.append(kwargs)

        def reset(self):
            pass

        def predict(self, raw):
            return {'bobik': .3}

    engine = detector(tmp_path, monkeypatch, Model)
    engine.detect(speech_wav())
    (tmp_path / 'wakeword/bobik_user_candidate.onnx').write_bytes(b'replacement-model')
    engine.detect(speech_wav())
    assert len(constructions) == 2
    engine.close()
    assert engine._detector is None and engine._identity is None
    engine.detect(speech_wav())
    assert len(constructions) == 3


@pytest.mark.parametrize('failure', ['constructor', 'predict', 'nan'])
def test_model_failure_is_clean_and_does_not_poison_future_inference(tmp_path, monkeypatch, failure):
    class Model:
        def __init__(self, **kwargs):
            if failure == 'constructor':
                raise RuntimeError('private-local-path-and-implementation')

        def reset(self):
            pass

        def predict(self, raw):
            if failure == 'predict':
                raise RuntimeError('private-local-path-and-implementation')
            return {'bobik': float('nan')}

    engine = detector(tmp_path, monkeypatch, Model)
    with pytest.raises(RuntimeError, match='No se pudo evaluar') as error:
        engine.detect(speech_wav())
    assert 'private' not in str(error.value)
    assert engine._detector is None and engine._identity is None
    assert engine._lock.acquire(blocking=False)
    engine._lock.release()


def test_user_model_preference_and_conservative_threshold_are_explicit(tmp_path, monkeypatch):
    engine = detector(tmp_path, monkeypatch)
    (tmp_path / 'wakeword/bobik.onnx').write_bytes(b'configured-model')
    assert engine.status()['model'] == 'bobik_user_candidate'
    assert engine.status()['threshold'] == .95
    engine.settings = lambda: {'sensitivity': .99}
    assert engine.status()['threshold'] == .99
    (tmp_path / 'wakeword/bobik_user_candidate.onnx').unlink()
    assert engine.status()['model'] == 'bobik'
