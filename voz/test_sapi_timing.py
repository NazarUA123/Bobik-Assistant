"""Marcas SAPI: datos sintéticos y, en Windows, integración solo en memoria."""
import os
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import sapi_timing as timing


class Marcas(unittest.TestCase):
    def test_utf16_puntuacion_y_varios_eventos_por_token(self):
        text = '  ¡Qué!\t🙂azul,\r\na-b\u00a0sí.'
        words = [(3, 3, 4800), (8, 2, 9600), (10, 4, 14400),
                 (17, 1, 19200), (19, 1, 21600), (21, 2, 24000)]
        self.assertEqual(timing._starts(text, words, 28800), [100, 200, 400, 500])

    def test_sin_inventar_marcas(self):
        for text, words in [
            ('uno', []),
            ('uno ... dos', [(0, 3, 0), (8, 3, 4800)]),
            ('uno dos', [(0, 3, 0)]),
            ('uno dos', [(0, 7, 0)]),
            ('uno dos', [(0, 3, 4800), (4, 3, 2400)]),
            ('uno', [(0, 3, 9600)]),
        ]:
            with self.subTest(text=text, words=words):
                self.assertEqual(timing._starts(text, words, 9600), [])

    def test_sin_eventos_no_repite_ni_modifica_la_lectura(self):
        text = '<texto>España & Perú: dos < tres</texto>'
        for available in (True, False):
            with self.subTest(connection=available):
                com = Mock(com_error=OSError)
                voice, stream = Mock(), Mock()
                voice.GetVoices.return_value = [Mock(GetAttribute=lambda _: 'C0A')]
                stream.GetData.return_value = b'\x01\x02' * 480
                client = Mock(Dispatch=Mock(side_effect=[voice, stream]))
                connect = Mock()
                if not available:
                    connect.SimpleConnection.side_effect = OSError
                with patch.dict(sys.modules, {'pythoncom': com, 'win32com.client': client,
                                              'win32com.client.connect': connect}):
                    pcm = timing.synthesize(text)
                self.assertIs(voice.AudioOutputStream, stream)
                voice.Speak.assert_called_once_with(text, 16)
                self.assertEqual(pcm, stream.GetData.return_value)
                self.assertEqual(pcm.starts, [])
                com.CoUninitialize.assert_called_once_with()
                if available:
                    com.PumpWaitingMessages.assert_called_once_with()
                    connect.SimpleConnection.return_value.Disconnect.assert_called_once_with()

    @unittest.skipUnless(sys.platform == 'win32', 'Requiere SAPI y voz española con eventos')
    def test_marcas_reales_en_el_mismo_pcm(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp):
            from win32com.client import Dispatch

            voice = Dispatch('SAPI.SpVoice')
            stream = Dispatch('SAPI.SpMemoryStream')
            text = '¡Qué alegría! ¿Dónde está el pingüino, Íñigo?'

            class Guard:
                def __getattr__(proxy, name):
                    return getattr(voice, name)

                def __setattr__(proxy, name, value):
                    setattr(voice, name, value)

                def Speak(proxy, literal, flags=0):
                    # Ante cualquier regresión, fallar ANTES de emitir audio.
                    self.assertEqual(voice.AudioOutputStream._oleobj_, stream._oleobj_)
                    self.assertEqual((literal, flags), (text, 16))
                    return voice.Speak(literal, flags)

            def dispatch(name, *args, **kwargs):
                if isinstance(name, str):
                    return {'SAPI.SpVoice': Guard(), 'SAPI.SpMemoryStream': stream}[name]
                return Dispatch(name, *args, **kwargs)

            with patch('win32com.client.Dispatch', dispatch), \
                    patch.object(timing, '_starts', wraps=timing._starts) as convert:
                pcm = timing.synthesize(text)
            self.assertTrue(pcm == bytes(stream.GetData()))
            convert.assert_called_once()
            events = convert.call_args.args[1]
            self.assertEqual(len(events), len(text.split()))
            self.assertEqual(pcm.starts, [offset // 48 for _, _, offset in events])
            self.assertLess(pcm.starts[0], pcm.starts[-1])
            self.assertLess(pcm.starts[-1] * 48, len(pcm))


if __name__ == '__main__':
    unittest.main()
