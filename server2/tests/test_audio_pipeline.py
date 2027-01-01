import io
import queue
import sys
import types
import wave
import threading
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.audio import Audio
from backend.schemas import VoiceSettings


def audio(tmp_path):
    return Audio(tmp_path, lambda: VoiceSettings().model_dump())


def frame(level=0):
    return np.full(1280, level, dtype=np.int16).tobytes()


def test_command_ends_on_silence_and_retains_preroll(tmp_path):
    engine = audio(tmp_path)
    chunks = queue.Queue()
    # 240 ms of pre-roll, 400 ms speech, 720 ms trailing silence.
    for raw in [frame()] * 3 + [frame(900)] * 5 + [frame()] * 9:
        chunks.put(raw)
    # This later speech must not be included in the completed command.
    chunks.put(frame(2000))
    result = engine._record_command(chunks, threshold=180)
    values = np.frombuffer(result, dtype=np.int16)
    assert len(values) == 17 * 1280
    assert not values[:3 * 1280].any()
    assert values[3 * 1280:8 * 1280].min() == 900
    assert chunks.qsize() == 1


def test_no_command_on_silence_or_stop(tmp_path):
    engine = audio(tmp_path)
    chunks = queue.Queue()
    for _ in range(50):
        chunks.put(frame())
    assert engine._record_command(chunks, threshold=180) == b''
    chunks.put(frame(1000))
    engine.wake_stop.set()
    assert engine._record_command(chunks, threshold=180) == b''


def test_command_duration_is_bounded_even_without_silence(tmp_path):
    engine = audio(tmp_path)
    chunks = queue.Queue()
    for _ in range(150):
        chunks.put(frame(1000))
    result = engine._record_command(chunks, threshold=180)
    assert 9 <= len(result) / 32000 < 9.2
    assert chunks.qsize() > 0


def test_playback_stop_does_not_use_global_sounddevice_player(tmp_path):
    engine = audio(tmp_path)
    out = io.BytesIO()
    with wave.open(out, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(22050)
        wav.writeframes(b'\0\0' * 22050)
    writes = []

    class Output:
        def __init__(self, **kwargs):
            assert kwargs == {'samplerate': 22050, 'channels': 1, 'dtype': 'int16'}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def write(self, raw):
            writes.append(raw)
            engine.wake_stop.set()

    engine._play(out.getvalue(), types.SimpleNamespace(RawOutputStream=Output))
    assert len(writes) == 1
    assert len(writes[0]) == 2205 * 2
    assert engine.output_stream is None


def test_stop_releases_owned_input_and_output(tmp_path):
    engine = audio(tmp_path)
    calls = []
    engine.input_stream = types.SimpleNamespace(abort=lambda: calls.append('input.abort'),
                                                close=lambda: calls.append('input.close'))
    engine.output_stream = types.SimpleNamespace(abort=lambda: calls.append('output.abort'),
                                                 close=lambda: calls.append('output.close'))
    engine.stop_wake()
    assert engine.wake_stop.is_set()
    assert calls == ['input.abort', 'input.close', 'output.abort', 'output.close']
    assert engine.input_stream is None
    assert engine.output_stream is None


def test_warm_tts_and_first_request_share_one_load(tmp_path, monkeypatch):
    model_dir = tmp_path / 'piper'
    model_dir.mkdir()
    (model_dir / 'es_ES-sharvard-medium.onnx').touch()
    (model_dir / 'es_ES-sharvard-medium.onnx.json').write_text('{}')
    monkeypatch.setattr('backend.audio.installed', lambda module: module == 'piper')
    settings = VoiceSettings(voice='es_ES-sharvard-medium', speaker_id=1,
                             speed=1.12, volume=.95, tts_enabled=True).model_dump()
    engine = Audio(tmp_path, lambda: settings)
    loading = threading.Event()
    release = threading.Event()
    loads, configs, audio_output, errors = [], [], [], []

    class Voice:
        @classmethod
        def load(cls, model):
            loads.append(model)
            loading.set()
            assert release.wait(2)
            return cls()

        def synthesize_wav(self, text, wav, syn_config):
            assert text == 'Hola.'
            configs.append(syn_config)
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(22050)
            wav.writeframes(b'\x01\x00' * 100)

    monkeypatch.setattr(engine, 'status', lambda: {'tts': {'available': True}})
    monkeypatch.setattr(engine, 'speakers', lambda voice: [{'id': 1, 'name': 'F'}])
    monkeypatch.setattr(engine, '_piper_api', lambda: (Voice, lambda **kw: kw))

    def guarded(fn):
        try:
            fn()
        except Exception as exc:
            errors.append(exc)

    warmer = threading.Thread(target=guarded, args=(engine.warm_tts,))
    first = threading.Thread(target=guarded, args=(lambda: audio_output.append(engine.synthesize('Hola.')),))
    warmer.start()
    assert loading.wait(2)
    first.start()
    release.set()
    warmer.join(2)
    first.join(2)
    assert not warmer.is_alive() and not first.is_alive() and not errors
    assert len(loads) == 1
    assert len(audio_output) == 1
    with wave.open(io.BytesIO(audio_output[0]), 'rb') as wav:
        assert wav.getnframes() == 100
    assert configs == [{'length_scale': 1 / 1.12, 'volume': .95, 'speaker_id': 1}]


def test_warm_tts_does_not_load_disabled_or_missing_voice(tmp_path, monkeypatch):
    settings = VoiceSettings(tts_enabled=False).model_dump()
    engine = Audio(tmp_path, lambda: settings)

    def unexpected_import():
        raise AssertionError('Disabled or missing Piper must not load any model')

    monkeypatch.setattr(engine, '_piper_api', unexpected_import)
    assert engine.warm_tts() is False
    settings['tts_enabled'] = True
    monkeypatch.setattr(engine, 'status', lambda: {'tts': {'available': False}})
    assert engine.warm_tts() is False


def test_voice_turn_recovers_after_provider_failure_and_rearms(tmp_path, monkeypatch):
    settings = VoiceSettings(wake_engine='openwakeword', tts_enabled=True).model_dump()
    engine = Audio(tmp_path, lambda: settings)
    resets = []
    calls = []
    played = []
    feeder_error = []

    def wait_for(state):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if engine.state == state:
                return
            time.sleep(0.005)
        raise AssertionError(f'Voice state did not reach {state}: {engine.state}')

    class Input:
        def __init__(self, **kwargs):
            self.callback = kwargs['callback']

        def __enter__(self):
            def feed():
                try:
                    for _ in range(2):
                        wait_for('wake_listening')
                        self.callback(frame(2000), 1280, None, None)
                        wait_for('listening')
                        for raw in [frame(900)] * 5 + [frame()] * 9:
                            self.callback(raw, 1280, None, None)
                            time.sleep(0.025)
                        # Wait for the turn to finish before another wake word.
                        wait_for('thinking')
                except Exception as exc:
                    feeder_error.append(exc)
                    engine.wake_stop.set()
            self.feeder = threading.Thread(target=feed, daemon=True)
            self.feeder.start()
            return self

        def __exit__(self, *args):
            pass

    class Detector:
        def __init__(self, **kwargs):
            pass

        def predict(self, samples):
            return {'bobik': 1.0 if samples[0] == 2000 else 0.0}

        def reset(self):
            resets.append(True)

    def answer(text):
        calls.append(text)
        # Give the capture thread a moment to observe this state.
        time.sleep(0.08)
        if len(calls) == 1:
            raise RuntimeError('temporary provider failure')
        return 'Hecho.', 'conversation-id'

    def play(raw, sd):
        played.append(raw)
        engine.wake_stop.set()

    monkeypatch.setitem(sys.modules, 'sounddevice', types.SimpleNamespace(RawInputStream=Input))
    monkeypatch.setitem(sys.modules, 'openwakeword.model', types.SimpleNamespace(Model=Detector))
    monkeypatch.setattr(engine, 'transcribe', lambda raw: {'text': '¿Qué hora es?'})
    monkeypatch.setattr(engine, 'synthesize', lambda text: b'local-piper-audio')
    monkeypatch.setattr(engine, '_play', play)
    worker = threading.Thread(target=engine._listen, args=(answer,), daemon=True)
    worker.start()
    worker.join(timeout=8)
    engine.wake_stop.set()
    assert not worker.is_alive()
    assert not feeder_error
    assert calls == ['¿Qué hora es?', '¿Qué hora es?']
    assert played == [b'local-piper-audio']
    assert engine.conversation_id == 'conversation-id'
    assert len(resets) == 2
    assert engine.last_error is None
    assert engine.state == 'idle'
