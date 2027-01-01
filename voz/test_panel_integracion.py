"""Panel Nightly por HTTP y WebSocket en memoria, sin servicios externos."""
import base64
import importlib.util
import io
import os
import sys
import tempfile
import unittest
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient


class PanelIntegracion(unittest.TestCase):
    def setUp(self):
        # nightly.load() se ejecuta al importar. Cada caso necesita su propia app,
        # incluso si otro test ya importó nightly en este mismo proceso.
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, APPDATA=root, LOCALAPPDATA=root,
                                     BOBIK_VOICE_DIR=root))
        path = Path(__file__).with_name('nightly.py').resolve()
        spec = importlib.util.spec_from_file_location('nightly_panel_test', path)
        n = self.n = importlib.util.module_from_spec(spec)
        with patch.object(sys, 'path', [str(path.parent), *sys.path]):
            spec.loader.exec_module(n)

        self.assertTrue(n.STORE.is_relative_to(Path(root)))
        n.win32crypt = Mock()
        n.win32crypt.CryptProtectData.side_effect = lambda raw, *_: raw
        n.win32crypt.CryptUnprotectData.side_effect = lambda raw, *_: (None, raw)
        n.prompt_key = Mock(return_value='prueba_' + uuid4().hex)
        n.load_engine = AsyncMock(return_value=None)
        n.speak_local = Mock(return_value=bytes(960))
        n.Live = Mock()
        n.Live.return_value.close = AsyncMock()
        self.turn = n.Live.return_value.turn = AsyncMock()
        self.client = self.enterContext(TestClient(
            n.app, base_url=n.URL, client=('127.0.0.1', 50000)))

    def estado(self):
        response = self.client.get('/estado')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        return response.json()

    def post(self, path, data, status=200):
        response = self.client.post(path, headers={'X-Bobik': 'panel'}, json=data)
        self.assertEqual(response.status_code, status, response.text[:200])
        result = response.json()
        if status >= 400:
            self.assertTrue(result['detail'])
            self.assertNotIn('audio', result)
        return result

    def test_preferencias_del_panel_y_consulta(self):
        initial = self.estado()
        self.assertFalse(initial['configured'])
        self.assertEqual(initial['session'], '')
        prefs = dict(model=initial['models'][1], voice=initial['voices'][1], pause=540)
        self.assertEqual(self.client.post('/guardar', json=prefs).status_code, 403)
        self.post('/guardar', dict(prefs, pause=0), 422)
        self.assertFalse(self.n.STORE.exists())

        self.post('/clave', {})
        self.post('/guardar', prefs)
        saved = self.estado()
        self.assertTrue(saved['configured'])
        self.assertNotIn(self.n.prompt_key.return_value, str(saved))
        self.assertEqual({k: saved[k] for k in prefs}, prefs)
        self.assertTrue(self.n.STORE.is_file())

        self.turn.side_effect = [RuntimeError('429'), (bytes(4800), '¡Bien!')]
        query = dict(mode='ask', text='¿Qué tal?')
        error = self.post('/texto', query, 422)
        self.assertEqual(self.estado()['gemini'], error['detail'])
        self.assertEqual(self.post('/texto', query)['answer'], '¡Bien!')
        cfg = self.turn.await_args.args[0]
        self.assertEqual({k: cfg[k] for k in prefs}, prefs)
        self.assertFalse(self.estado()['writing'])
        self.n.speak_local.assert_not_called()

    def test_lectura_sin_clave_limite_wav_y_recuperacion(self):
        text = '¡Buenos días!'
        self.post('/texto', dict(text=text, mode='ask'), 409)
        read = dict(text=text, mode='read')
        pcm = b'\x12\x34' * (24000 * 30)
        self.n.speak_local.side_effect = [RuntimeError('SAPI'), b'', b'\0', pcm + b'\0\0', pcm]
        for status in (503, 422, 422, 422):
            self.post('/texto', read, status)
            self.assertFalse(self.estado()['writing'])

        result = self.post('/texto', read)
        self.assertEqual(result['answer'], text)
        self.assertFalse(result['sent'])
        raw = base64.b64decode(result['audio'], validate=True)
        self.assertEqual(len(raw), 44 + len(pcm))
        with wave.open(io.BytesIO(raw), 'rb') as wav:
            self.assertEqual((wav.getnchannels(), wav.getsampwidth()), (1, 2))
            self.assertEqual(wav.getframerate(), 24000)
            self.assertEqual(wav.getnframes() / wav.getframerate(), 30)
            self.assertEqual(wav.readframes(wav.getnframes()), pcm)
        self.turn.assert_not_awaited()
        self.assertFalse(self.n.STORE.exists())

    def test_desconexion_durante_lectura_concurrente(self):
        started, release = Event(), Event()

        def synthesize(text):
            started.set()
            if not release.wait(5):
                raise TimeoutError('No se liberó la lectura simulada')
            return bytes(4800)

        self.n.speak_local.side_effect = synthesize
        with ThreadPoolExecutor(max_workers=1) as pool:
            try:
                with self.client.websocket_connect('/ws/bobik') as ws:
                    ws.send_text(str(uuid4()))
                    self.assertEqual(ws.receive_json()['type'], 'hello')
                    ws.send_text('panel_audio')
                    connected = self.estado()
                    self.assertTrue(connected['panelAudio'])
                    read = dict(mode='read', text='Hola', speaker=True, session=connected['session'])
                    pending = pool.submit(self.post, '/texto', read)
                    self.assertTrue(started.wait(5))
                    self.assertEqual(ws.receive_json()['type'], 'panel_think')
                    self.assertTrue(self.estado()['writing'])
                    self.post('/texto', dict(read, speaker=False), 409)
                self.assertEqual(self.estado()['session'], '')
            finally:
                release.set()
            result = pending.result(timeout=5)

        self.assertFalse(result['sent'])
        self.assertEqual(result['answer'], 'Hola')
        self.assertEqual(len(base64.b64decode(result['audio'])), 44 + 4800)
        after = self.estado()
        self.assertFalse(after['playing'] or after['writing'] or after['panelAudio'])
        self.post('/texto', read, 409)
        self.n.speak_local.assert_called_once_with('Hola')
        self.turn.assert_not_awaited()


if __name__ == '__main__':
    unittest.main()
