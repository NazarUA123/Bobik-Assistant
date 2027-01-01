"""Subtítulos Nightly: HTTP ASGI y móvil simulado, sin red, micro ni modelos."""
import asyncio
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import httpx


PCM = b'\x12\x34' * 24000  # Un segundo, mono, 16 bits a 24 kHz.
PREGUNTA = b'\x21\x43' * 8000  # Entrada simulada a 16 kHz.


class Subtitulos(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, APPDATA=root, LOCALAPPDATA=root,
                                     BOBIK_VOICE_DIR=root))
        path = Path(__file__).with_name('nightly.py').resolve()
        spec = importlib.util.spec_from_file_location('nightly_subtitulos_test', path)
        n = self.n = importlib.util.module_from_spec(spec)
        with patch.object(sys, 'path', [str(path.parent), *sys.path]):
            spec.loader.exec_module(n)
        self.assertTrue(n.STORE.is_relative_to(Path(root)))
        n.save = Mock(side_effect=n.settings.update)
        n.speak_local = Mock(return_value=PCM)
        n.engine = AsyncMock()
        n.Live = Mock()
        n.Live.return_value.close = AsyncMock()
        self.turn = n.Live.return_value.turn = AsyncMock(return_value=PCM)
        self.http = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=n.app, client=('127.0.0.1', 50000)),
            base_url=n.URL, headers={'X-Bobik': 'panel'}))
        self.frames = []

    async def conectar(self, captions=True):
        # El bucle real de /ws/bobik consume los comandos antes del primer POST.
        ws = AsyncMock()
        ws.headers = {}
        ws.client.host = '127.0.0.1'
        ws.receive_text.return_value = '00000000-0000-4000-8000-000000000001'
        ws.send_json.side_effect = ws.send_bytes.side_effect = self.frames.append
        comandos = iter(['panel_audio', 'captions'] if captions else ['panel_audio'])
        listo, salir = asyncio.Event(), asyncio.Event()

        async def recibir():
            comando = next(comandos, None)
            if comando:
                return {'type': 'websocket.receive', 'text': comando}
            listo.set()
            await salir.wait()
            return {'type': 'websocket.disconnect'}

        ws.receive.side_effect = recibir
        tarea = asyncio.create_task(self.n.connect(ws))

        async def cerrar():
            salir.set()
            await asyncio.wait_for(tarea, 3)

        self.addAsyncCleanup(cerrar)
        await asyncio.wait_for(listo.wait(), 3)
        self.assertEqual(self.frames, [{'type': 'hello'}])
        self.frames.clear()
        self.m = self.n.mobile

    async def estado(self):
        respuesta = await self.http.get('/estado')
        respuesta.raise_for_status()
        return respuesta.json()

    async def leer(self, texto, status=200):
        datos = dict(mode='read', text=texto, speaker=True, session=self.m.session)
        respuesta = await self.http.post('/texto', json=datos)
        self.assertEqual(respuesta.status_code, status, respuesta.text[:120])
        self.turn.assert_not_called()
        return respuesta.json()

    async def escuchar(self):
        self.n.settings['key'] = 'simulada'
        await self.m.receive({'text': 'allow'})
        await self.activar(True)
        await self.m.receive({'text': 'recording'})

    async def activar(self, active):
        respuesta = await self.http.post('/escucha', json=dict(active=active, session=self.m.session))
        respuesta.raise_for_status()

    def oido(self):
        return [f for f in self.frames if isinstance(f, dict) and f.get('type') == 'heard']

    async def test_lectura_marcas_por_token_antes_del_pcm(self):
        await self.conectar()
        texto = '¡Hola,  Bobik!\nUno\tdos… tres.'
        resultado = await self.leer(texto)
        self.assertTrue(resultado['sent'])
        self.n.speak_local.assert_called_once_with(texto)
        starts = resultado['starts']
        self.assertEqual(len(starts), len(texto.split()))
        self.assertTrue(all(type(t) is int and 0 <= t < 1000 for t in starts))
        self.assertEqual(starts, sorted(set(starts)))
        self.assertEqual(self.frames, [{'type': 'panel_think'},
                                      {'type': 'words', 'text': texto, 'starts': starts}, PCM])
        await self.m.receive({'text': 'panel_done'})
        estado = await self.estado()
        self.assertFalse(estado['playing'] or estado['writing'] or estado['listening'])
        self.assertEqual(estado['heard'], '')

    async def test_movil_antiguo_sin_mensajes_nuevos(self):
        await self.conectar(captions=False)
        resultado = await self.leer('Buenos días')
        self.assertEqual(len(resultado['starts']), 2)
        self.assertEqual(self.frames, [{'type': 'panel_think'}, PCM])
        await self.m.receive({'text': 'panel_done'})
        self.frames.clear()
        await self.escuchar()
        self.n.engine.transcribe.return_value = 'Hey Bobik, dime la hora'
        await self.m.process(PREGUNTA)
        self.turn.assert_awaited_once()
        self.assertEqual(self.frames, [{'type': 'start'}, {'type': 'listen'},
                                      {'type': 'think'}, PCM])

    async def test_panel_sigue_cabezal_y_descarta_eventos_tardios(self):
        await self.conectar()
        stream = (await self.n.captions()).body_iterator
        self.addAsyncCleanup(stream.aclose)
        self.assertIn('"speaking": ""', await anext(stream))
        await self.leer('Uno dos tres')
        self.assertIn('Uno dos tres', await anext(stream))
        for cmd in ['word:1','word:0','word:99','level:70']:
            await self.m.receive({'text':cmd})
        data = await anext(stream)
        self.assertIn('"word": 1',data)
        self.assertIn('"level": 70',data)
        await self.m.receive({'text':'panel_done'})
        await self.m.receive({'text':'word:2'})
        self.assertIn('"speaking": ""',await anext(stream))
        self.assertEqual((await self.estado())['word'],-1)

    async def test_parcial_corregida_y_descartada_al_parar(self):
        await self.conectar()
        await self.escuchar()
        self.n.engine.transcribe.side_effect = ['Hey Bobik','qué hora','qué hora es','tarde']
        await self.m.process(PREGUNTA)
        gate=self.m.gate
        await self.m.partial(PREGUNTA,gate)
        self.assertEqual((await self.estado())['heard'],'qué hora')
        self.turn.assert_not_called()
        self.m.live.last_transcript='Son las dos.'
        await self.m.process(PREGUNTA)
        self.assertEqual((await self.estado())['heard'],'qué hora es')
        self.assertEqual(self.frames[-2]['text'],'Son las dos.')
        await self.activar(False)
        await self.m.partial(PREGUNTA,gate)
        self.assertEqual((await self.estado())['heard'],'')

    async def test_reconexion_no_activa_micro_durante_lectura(self):
        await self.conectar()
        self.n.enabled=True
        self.n.settings['device']=self.m.uid
        self.n.writing=True
        await self.m.receive({'text':'allow'})
        self.n.writing=False
        self.m.playing=True
        await self.m.receive({'text':'allow'})
        self.assertFalse(self.m.active)
        self.assertNotIn({'type':'start'},self.frames)

    async def test_motor_parcial_independiente(self):
        await self.conectar()
        await self.escuchar()
        self.n.engine.transcribe.return_value='Hey Bobik'
        await self.m.process(PREGUNTA)
        self.n.preview_engine=Mock()
        self.n.preview_engine.transcribe.return_value=([Mock(text=' Qué hora')],None)
        await self.m.partial(PREGUNTA,self.m.gate)
        self.assertEqual(self.m.heard,'Qué hora')
        self.n.engine.transcribe.assert_awaited_once()

    async def test_error_lectura_no_envia_palabras_ni_audio_y_permite_reintentar(self):
        await self.conectar()
        self.n.speak_local.side_effect = [RuntimeError('SAPI'), b'\x01', PCM]
        for status in (503, 422):
            error = await self.leer('No reproducir', status)
            self.assertNotIn('starts', error)
            self.assertEqual(self.frames, [{'type': 'panel_think'}, {'type': 'stop'}])
            self.frames.clear()
            estado = await self.estado()
            self.assertFalse(estado['writing'] or estado['playing'])
        self.assertTrue((await self.leer('Reintento'))['sent'])
        self.assertEqual(self.frames[1]['text'], 'Reintento')

    async def test_fondo_y_activacion_sola_no_se_publican_pregunta_separada_si(self):
        self.assertEqual((await self.estado())['heard'], '')
        await self.conectar()
        await self.escuchar()
        fondo = 'Conversación privada de fondo'
        pregunta = 'cuánto es dos más dos'
        self.n.engine.transcribe.side_effect = [fondo, '¡Hey Bobik!', pregunta]
        for segmento in (b'\x11\x00' * 8000, b'\x22\x00' * 8000):
            await self.m.process(segmento)
            estado = await self.estado()
            self.assertEqual(estado['heard'], '')
            self.assertNotIn(fondo, str(estado))
            self.assertNotIn(fondo, str(self.frames))
            self.assertEqual(self.oido(), [])
            self.turn.assert_not_called()
        await self.m.process(PREGUNTA)
        self.turn.assert_awaited_once_with(self.n.settings, PREGUNTA)
        self.assertEqual(self.oido(), [{'type': 'heard', 'text': pregunta}])
        self.assertIn(PCM, self.frames)
        self.assertEqual((await self.estado())['heard'], pregunta)
        await self.activar(False)
        self.assertEqual((await self.estado())['heard'], '')

    async def test_activacion_y_pregunta_juntas_sin_prefijo(self):
        await self.conectar()
        await self.escuchar()
        self.n.engine.transcribe.return_value = 'Hey Bobik, dime la hora'
        await self.m.process(PREGUNTA)
        self.assertEqual(self.oido(), [{'type': 'heard', 'text': 'dime la hora'}])
        self.assertEqual((await self.estado())['heard'], 'dime la hora')
        self.turn.assert_awaited_once_with(self.n.settings, PREGUNTA)
        await self.m.receive({'text': 'deny'})
        self.assertEqual((await self.estado())['heard'], '')

    async def test_stop_cancela_consulta_sin_pcm_tardio_y_borra_pregunta(self):
        await self.conectar()
        await self.escuchar()
        self.n.engine.transcribe.return_value = 'Hey Bobik, dime la hora'
        esperando = asyncio.Event()

        async def pendiente(*args, **kwargs):
            esperando.set()
            await asyncio.Event().wait()

        self.turn.side_effect = pendiente
        tarea = self.m.task = asyncio.create_task(self.m.process(PREGUNTA))
        await asyncio.wait_for(esperando.wait(), 3)
        await asyncio.wait_for(self.activar(False), 3)
        self.assertTrue(tarea.done())
        self.assertFalse(any(isinstance(f, bytes) for f in self.frames))
        self.assertEqual(self.frames[-1], {'type': 'stop'})
        estado = await self.estado()
        self.assertFalse(estado['listening'])
        self.assertEqual(estado['heard'], '')


if __name__ == '__main__':
    unittest.main()
