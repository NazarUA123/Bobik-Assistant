"""Opt-in Lite must remain isolated and keep local API protections."""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from backend.audio import Audio
from backend.schemas import VoiceSettings


def test_lite_isolates_data_preserves_saved_voice_and_serves_local_web(tmp_path, monkeypatch):
    monkeypatch.setenv('BOBIK2_DATA_DIR', str(tmp_path / 'normal'))
    from backend import main
    monkeypatch.setattr(main, 'ROOT', tmp_path)
    standard = main.create_app()
    standard.state.db.save_setting('voice', {'voice': 'es_ES-sharvard-medium', 'speaker_id': 1})
    web = tmp_path / 'frontend' / 'dist'
    web.mkdir(parents=True)
    (web / 'index.html').write_text('<html>BOBIK Lite</html>', encoding='utf-8')
    monkeypatch.setenv('BOBIK2_PROFILE', 'lite')
    lite = main.create_app()
    assert lite.state.db.path == tmp_path / 'data-lite' / 'bobik.db'
    assert lite.state.audio.root == tmp_path / 'models-lite'
    assert lite.state.audio.settings()['voice'] == 'es_MX-ald-x_low'
    assert lite.state.audio.settings()['ukrainian_voice'] == 'uk_UA-lada-x_low'
    lite.state.db.save_setting('voice', {'voice': 'es_MX-ald-x_low', 'volume': .4})
    assert main.create_app().state.audio.settings()['volume'] == .4
    assert standard.state.audio.settings()['voice'] == 'es_ES-sharvard-medium'
    client = TestClient(lite)
    assert client.get('/app').status_code == 200
    assert 'BOBIK Lite' in client.get('/').text
    assert client.get('/api/system/status').status_code == 401
    assert client.get('/api/web/state').status_code == 401
    assert client.get('/app', headers={'Origin': 'https://untrusted.invalid'}).status_code == 403
    assert client.get('/app', headers={'Host': 'attacker.invalid'}).status_code == 400
    client.get('/api/session')
    assert client.get('/api/system/status').json()['profile'] == 'lite'
    assert client.get('/api/web/session').json() == {'paired': True, 'local': True, 'push_to_talk': True}
    result = client.post('/api/web/action', json={'type': 'shopping_add', 'items': ['Leche']})
    assert result.status_code == 200
    assert client.get('/api/web/state').json()['shopping'][0]['name'] == 'Leche'
    assert client.post('/api/web/action', json={'type': 'run_shell', 'command': 'invalid'}).status_code == 422
    assert client.post('/api/web/action', content='x' * 24001,
                       headers={'Content-Type': 'application/json'}).status_code == 413
    # Portable full mode can enable the same local UI without switching models
    # or forcing the Lite microphone behavior.
    monkeypatch.delenv('BOBIK2_PROFILE')
    monkeypatch.setenv('BOBIK2_LOCAL_WEB', '1')
    portable = main.create_app()
    assert portable.state.audio.root == tmp_path / 'models'
    local_client = TestClient(portable)
    assert local_client.get('/api/web/session').status_code == 401
    local_client.get('/api/session')
    assert local_client.get('/api/web/session').json()['push_to_talk'] is False


def test_lite_whisper_is_bounded_and_keeps_ukrainian(tmp_path, monkeypatch):
    loads, calls = [], []
    class Whisper:
        def __init__(self, path, **kwargs):
            loads.append(kwargs)
        def transcribe(self, raw, **kwargs):
            calls.append(kwargs)
            return iter([SimpleNamespace(text='Привіт', start=0, end=1)]), SimpleNamespace(language='uk')
    monkeypatch.setitem(sys.modules, 'faster_whisper', SimpleNamespace(WhisperModel=Whisper))
    engine = Audio(tmp_path, lambda: VoiceSettings(language='uk').model_dump(), lite=True)
    monkeypatch.setattr(engine, 'status', lambda: {'stt': {'available': True}})
    assert engine.transcribe(b'fake-audio')['language'] == 'uk'
    assert loads[0] == {'device': 'cpu', 'compute_type': 'int8', 'cpu_threads': 2, 'local_files_only': True, 'num_workers': 1}
    assert calls[0]['beam_size'] == 1
    assert calls[0]['language'] == 'uk'


def test_lite_download_only_targets_its_own_three_models(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[1] / 'scripts' / 'download_models.py'
    spec = importlib.util.spec_from_file_location('lite_downloader', script)
    downloader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(downloader)
    monkeypatch.setattr(downloader, 'ROOT', tmp_path)
    downloads = []
    monkeypatch.setattr(downloader, 'download', lambda *args: downloads.append(args))
    monkeypatch.setattr(sys, 'argv', [str(script), '--lite'])
    downloader.main()
    assert len(downloads) == 3
    assert downloads[0][0] == 'Systran/faster-whisper-tiny'
    assert {item[1] for item in downloads[1:]} == {'es/es_MX/ald/x_low/', 'uk/uk_UA/lada/x_low/'}
    assert all(item[3].is_relative_to(tmp_path / 'models-lite') for item in downloads)
    assert not (tmp_path / 'models').exists()
