"""Pruebas offline de voz/gemini.py con WebSocket simulado.
No llama a Google, no usa micrófono y no expone claves."""
import asyncio
import base64
import json
import unittest
from unittest.mock import AsyncMock, patch
import gemini


def _chunk(data: bytes) -> dict:
    return {'mimeType': 'audio/pcm;rate=24000',
            'data': base64.b64encode(data).decode()}


def _setup_complete() -> str:
    return json.dumps({'setupComplete': {}})


def _audio_event(pcm: bytes, final: bool = False,
                 transcript: str | None = None,
                 interrupted: bool = False) -> str:
    content = {'modelTurn': {'parts': [{'inlineData': _chunk(pcm)}]}}
    if transcript is not None:
        content['outputTranscription'] = {'text': transcript}
    if interrupted:
        content['interrupted'] = True
    if final:
        content['turnComplete'] = True
        content['interactionStatus'] = 'COMPLETED'
    return json.dumps({'serverContent': content})


class LiveTexto(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.cfg = dict(key='dummy', model='gemini-live-1', voice='Kore')

    async def test_texto_normal(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm = bytes(960)
        ws.recv.side_effect = [
            _setup_complete(),
            json.dumps({'serverContent': {'outputTranscription': {'text': 'Hola,'}}}),
            _audio_event(pcm, final=True, transcript=' amigo.'),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            audio, answer = await gemini.Live().turn(self.cfg, text='Dime hola')
        self.assertEqual(audio, pcm)
        self.assertEqual(answer, 'Hola, amigo.')
        events = [json.loads(c.args[0]) for c in ws.send.await_args_list]
        self.assertIn('outputAudioTranscription', events[0]['setup'])
        self.assertEqual(events[1], {'realtimeInput': {'text': 'Dime hola'}})
        ws.close.assert_awaited_once()

    async def test_texto_fragmentado(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm = bytes(960)
        ws.recv.side_effect = [
            _setup_complete(),
            json.dumps({'serverContent': {'outputTranscription': {'text': 'Una'}}}),
            json.dumps({'serverContent': {'outputTranscription': {'text': ' frase'}}}),
            json.dumps({'serverContent': {'outputTranscription': {'text': ' corta.'}}}),
            _audio_event(pcm, final=True),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            audio, answer = await gemini.Live().turn(self.cfg, text='Di algo')
        self.assertEqual(audio, pcm)
        self.assertEqual(answer, 'Una frase corta.')

    async def test_audio_normal(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm_in = bytes(6400)
        pcm_out = bytes(960)
        ws.recv.side_effect = [
            _setup_complete(),
            json.dumps({'serverContent': {'inputTranscription': {'text': 'Pregunta'},
                                          'outputTranscription': {'text': ' Hola,'}}}),
            _audio_event(pcm_out, final=True, transcript=' amigo. '),
        ]
        client = gemini.Live()
        self.assertEqual(client.last_transcript, '')
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            audio = await client.turn(self.cfg, pcm_in)
        self.assertIs(type(audio), bytes)
        self.assertEqual(audio, pcm_out)
        self.assertEqual(client.last_transcript, 'Hola, amigo.')
        events = [json.loads(c.args[0]) for c in ws.send.await_args_list]
        self.assertEqual(events[0]['setup']['outputAudioTranscription'], {})
        self.assertIn('activityStart', events[1]['realtimeInput'])
        self.assertIn('activityEnd', events[-1]['realtimeInput'])
        await client.close()

    async def test_audio_reutiliza_sesion(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm_out = bytes(960)
        ws.recv.side_effect = [
            _setup_complete(),
            _audio_event(pcm_out, final=True, transcript='Primera'),
            _audio_event(pcm_out, final=True),
        ]
        client = gemini.Live()
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            for expected in ('Primera', ''):
                audio = await client.turn(self.cfg, bytes(6400))
                self.assertEqual(audio, pcm_out)
                self.assertEqual(client.last_transcript, expected)
        self.assertEqual(client.turns, 2)
        await client.close()

    async def test_audio_limite_acumulado_no_publica_parcial(self):
        ws = AsyncMock()
        ws.close_code = None
        limite = 'x' * gemini.MAX_TRANSCRIPT_CHARS
        ws.recv.side_effect = [
            _setup_complete(),
            _audio_event(bytes(2), final=True, transcript=limite),
            _audio_event(bytes(2), transcript=limite),
            _audio_event(bytes(2), final=True, transcript='y'),
        ]
        client = gemini.Live()
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            await client.turn(self.cfg, bytes(2))
            self.assertEqual(client.last_transcript, limite)
            with self.assertRaisesRegex(gemini.LiveError, 'Transcripción demasiado larga'):
                await client.turn(self.cfg, bytes(2))
        self.assertEqual(client.last_transcript, '')
        ws.close.assert_awaited_once()

    async def test_prueba_sigue_devolviendo_bytes(self):
        ws = AsyncMock()
        ws.recv.side_effect = [_setup_complete(), _audio_event(bytes(2), final=True)]
        client = gemini.Live()
        client.last_transcript = 'Anterior'
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            audio = await client.turn(self.cfg)
        self.assertIs(type(audio), bytes)
        self.assertEqual(client.last_transcript, '')
        events = [json.loads(c.args[0]) for c in ws.send.await_args_list]
        self.assertNotIn('outputAudioTranscription', events[0]['setup'])
        self.assertEqual(events[1], {'realtimeInput': {'text': 'Di solo Hola.'}})
        ws.close.assert_awaited_once()

    async def test_audio_fragmentado_varios_eventos(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm1 = bytes(960)
        pcm2 = bytes(960)
        ws.recv.side_effect = [
            _setup_complete(),
            _audio_event(pcm1),
            _audio_event(pcm2, final=True),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            audio = await gemini.Live().turn(self.cfg, bytes(6400))
        self.assertEqual(audio, pcm1 + pcm2)

    async def test_respuesta_interrumpida(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm = bytes(960)
        ws.recv.side_effect = [
            _setup_complete(),
            json.dumps({'serverContent': {'interrupted': True}}),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            with self.assertRaises(gemini.LiveError):
                await gemini.Live().turn(self.cfg, text='Hola')
        ws.close.assert_awaited_once()

    async def test_evento_con_error(self):
        ws = AsyncMock()
        ws.close_code = None
        ws.recv.side_effect = [
            _setup_complete(),
            json.dumps({'error': {'message': 'clave invalida', 'code': 401}}),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            with self.assertRaises(gemini.LiveError):
                await gemini.Live().turn(self.cfg, text='Hola')
        ws.close.assert_awaited_once()

    async def test_json_malformado_se_ignora(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm = bytes(960)
        ws.recv.side_effect = [
            _setup_complete(),
            'no es json',
            _audio_event(pcm, final=True),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            audio, answer = await gemini.Live().turn(self.cfg, text='Hola')
        self.assertEqual(audio, pcm)
        self.assertEqual(answer, '')

    async def test_recv_timeout(self):
        ws = AsyncMock()
        ws.close_code = None

        async def slow_recv():
            await asyncio.Event().wait()

        ws.recv = slow_recv
        with patch.object(gemini, 'RECV_TIMEOUT', .02), patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            with self.assertRaises(gemini.LiveError):
                await gemini.Live().turn(self.cfg, text='Hola')
        ws.close.assert_awaited_once()

    async def test_audio_muy_largo(self):
        ws = AsyncMock()
        ws.close_code = None
        ws.recv.side_effect = [
            _setup_complete(),
            _audio_event(bytes(2000000), final=True),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            with self.assertRaises(gemini.LiveError):
                await gemini.Live().turn(self.cfg, text='Hola')
        ws.close.assert_awaited_once()

    async def test_transcripcion_demasiado_larga(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm = bytes(960)
        largo = 'x' * 5000
        ws.recv.side_effect = [
            _setup_complete(),
            json.dumps({'serverContent': {'outputTranscription': {'text': largo}}}),
            _audio_event(pcm, final=True),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            with self.assertRaises(gemini.LiveError):
                await gemini.Live().turn(self.cfg, text='Hola')
        ws.close.assert_awaited_once()

    async def test_sin_clave(self):
        client = gemini.Live()
        client.last_transcript = 'Anterior'
        with self.assertRaises(gemini.LiveError):
            await client.turn(dict(self.cfg, key=''), text='Hola')
        self.assertEqual(client.last_transcript, '')

    async def test_setup_sin_completar(self):
        ws = AsyncMock()
        ws.close_code = None
        ws.recv.side_effect = [
            json.dumps({'error': {'message': 'bad setup'}}),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            with self.assertRaises(gemini.LiveError):
                await gemini.Live().turn(self.cfg, text='Hola')
        ws.close.assert_awaited_once()

    async def test_audio_rate_invalido(self):
        ws = AsyncMock()
        ws.close_code = None
        pcm = bytes(960)
        bad = {'mimeType': 'audio/pcm;rate=16000',
               'data': base64.b64encode(pcm).decode()}
        ws.recv.side_effect = [
            _setup_complete(),
            json.dumps({'serverContent': {'modelTurn': {'parts': [{'inlineData': bad}]},
                      'turnComplete': True, 'interactionStatus': 'COMPLETED'}}),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            with self.assertRaises(gemini.LiveError):
                await gemini.Live().turn(self.cfg, bytes(6400))
        ws.close.assert_awaited_once()

    async def test_turn_complete_sin_audio(self):
        ws = AsyncMock()
        ws.close_code = None
        ws.recv.side_effect = [
            _setup_complete(),
            json.dumps({'serverContent': {'turnComplete': True, 'interactionStatus': 'COMPLETED'}}),
        ]
        with patch.object(gemini, 'connect', AsyncMock(return_value=ws)):
            with self.assertRaises(gemini.LiveError):
                await gemini.Live().turn(self.cfg, text='Hola')
        ws.close.assert_awaited_once()

    async def test_explain_no_filtra_clave(self):
        clave = 'AIzaSyClaveMuySecreta1234567890'
        msg = gemini.explain(RuntimeError(f'failed with key {clave}'))
        self.assertNotIn(clave, msg)
        self.assertNotIn('AIzaSy', msg)

    async def test_explain_categorias(self):
        self.assertIn('Cuota', gemini.explain(RuntimeError('429')))
        self.assertIn('denegado', gemini.explain(RuntimeError('403')))
        self.assertIn('Tiempo', gemini.explain(TimeoutError()))
        self.assertIn('rechazada', gemini.explain(RuntimeError('400')))


if __name__ == '__main__':
    unittest.main()
