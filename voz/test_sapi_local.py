"""Integración real con SAPI de Windows, sin reproducción ni servidor."""
import os
import sys
import tempfile
import unittest
from array import array
from unittest.mock import patch


@unittest.skipUnless(sys.platform == 'win32', 'Requiere Windows y una voz SAPI española')
class SapiLocal(unittest.TestCase):
    def test_dos_lecturas_en_memoria(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp):
            import nightly
            from win32com.client import Dispatch

            # Interponer la comprobación antes de Speak: ni siquiera una regresión
            # que omita AudioOutputStream debe reproducir sonido en esta prueba.
            class VozVigilada:
                def __init__(self, voice):
                    object.__setattr__(self, 'voice', voice)

                def __getattr__(self, name):
                    return getattr(self.voice, name)

                def __setattr__(self, name, value):
                    setattr(self.voice, name, value)

                def Speak(proxy, text, flags=0):
                    nonlocal actual
                    voice = proxy.voice
                    self.assertIsNotNone(stream)
                    self.assertEqual(voice.AudioOutputStream._oleobj_, stream._oleobj_)
                    token = voice.Voice
                    self.assertEqual(int(token.GetAttribute('Language').split(';')[0], 16) & 0x3ff, 10)
                    self.assertEqual(text, expected)
                    self.assertEqual(flags, 16)  # SVSFIsNotXML
                    result = voice.Speak(text, flags)
                    fmt = stream.Format.GetWaveFormatEx()
                    self.assertEqual((fmt.FormatTag, fmt.SamplesPerSec, fmt.Channels, fmt.BitsPerSample),
                                     (1, 24000, 1, 16))
                    actual = bytes(stream.GetData())
                    return result

            def dispatch(name, *args, **kwargs):
                nonlocal stream
                if not isinstance(name, str):  # Interfaces devueltas por el propio COM.
                    return Dispatch(name, *args, **kwargs)
                if name == 'SAPI.SpVoice':
                    return VozVigilada(Dispatch(name))
                self.assertEqual(name, 'SAPI.SpMemoryStream')
                stream = Dispatch(name)
                return stream

            with patch('win32com.client.Dispatch', dispatch):
                for expected in ('¡Qué alegría! ¿Dónde está el pingüino, Íñigo?',
                                 '<texto>España & Perú: dos < tres</texto>'):
                    with self.subTest(texto=expected):
                        stream = actual = None
                        pcm = nightly.speak_local(expected)
                        self.assertIsInstance(pcm, bytes)
                        self.assertTrue(pcm == actual, 'El PCM no coincide con la salida de SAPI')
                        self.assertEqual(len(pcm) % 2, 0)
                        samples = array('h', pcm)
                        duration = len(samples) / 24000
                        self.assertGreater(duration, 0.5)
                        self.assertLess(duration, 30)
                        self.assertGreater(max(samples) - min(samples), 200)
                        print(f'SAPI: {len(pcm)} bytes, {duration:.2f} s')


if __name__ == '__main__':
    unittest.main()
