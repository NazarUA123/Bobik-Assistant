"""Síntesis SAPI en memoria con marcas opcionales, sin reproducción."""
import re
from contextlib import suppress


class _PCM(bytes):
    starts: list[int]


class _WordEvents:
    # _ISpeechVoiceEvents: suscripción directa, sin generar módulos con makepy.
    CLSID = '{A372ACD1-3BEF-4BBD-8FFB-CB3E2B416AF8}'
    _public_methods_ = []
    _dispid_to_func_ = {2: 'EndStream', 5: 'Word'}

    def __init__(self):
        self.words = []
        self.ended = False

    def _query_interface_(self, iid):
        if str(iid) == self.CLSID:
            from win32com.server.util import wrap
            return wrap(self)

    def Word(self, stream, byte_offset, position, length):
        self.words.append((position, length, int(byte_offset)))

    def EndStream(self, stream, byte_offset):
        self.ended = True


def _starts(text, words, size):
    """Primer Word de cada token; nunca inventar un inicio si SAPI lo omitió."""
    starts = []
    index = previous = units = 0
    for token in re.finditer(r'\S+', text):
        # CharacterPosition y Length cuentan unidades UTF-16, no puntos de código.
        units += len(text[previous:token.start()].encode('utf-16-le')) // 2
        end = units + len(token.group().encode('utf-16-le')) // 2
        previous = token.end()
        if index == len(words) or words[index][0] >= end:
            return []
        first = index
        while index < len(words) and words[index][0] < end:
            pos, length, offset = words[index]
            if not (units <= pos < pos + length <= end and 0 <= offset < size):
                return []
            if index and offset < words[index - 1][2]:
                return []
            index += 1
        starts.append(words[first][2] // 48)  # 24 kHz, mono, 16 bits: 48 bytes/ms
        units = end
    return starts if index == len(words) else []


def synthesize(text: str) -> bytes:
    """Lee una sola vez el texto literal. El PCM lleva .starts en ms o []."""
    import pythoncom
    from win32com.client import Dispatch

    pythoncom.CoInitialize()
    connection = None
    try:
        voice = Dispatch('SAPI.SpVoice')
        stream = Dispatch('SAPI.SpMemoryStream')
        for token in voice.GetVoices():
            if int(token.GetAttribute('Language').split(';')[0], 16) & 0x3ff == 10:
                voice.Voice = token
                break
        else:
            raise RuntimeError('Falta una voz en español.')
        stream.Format.Type = 26  # SAFT24kHz16BitMono
        voice.AllowAudioOutputFormatChangesOnNextSet = False
        voice.AudioOutputStream = stream

        events = _WordEvents()
        try:
            from win32com.client.connect import SimpleConnection
            connection = SimpleConnection(voice, events)
            # Advise restablece la máscara: configurarla después de suscribir.
            voice.EventInterests = 32 | 4  # SVEWordBoundary | SVEEndInputStream
        except (ImportError, AttributeError, TypeError, pythoncom.com_error):
            if connection is not None:
                with suppress(pythoncom.com_error):
                    connection.Disconnect()
                connection = None

        voice.Speak(text, 16)  # SVSFIsNotXML, síncrono y siempre en memoria
        pcm = _PCM(stream.GetData())
        pcm.starts = []
        if connection is not None:
            # Speak ya terminó. Vaciar solo la cola pendiente, sin esperar eventos.
            with suppress(pythoncom.com_error):
                pythoncom.PumpWaitingMessages()
                if events.ended:
                    pcm.starts = _starts(text, events.words, len(pcm))
        return pcm
    finally:
        if connection is not None:
            with suppress(pythoncom.com_error):
                connection.Disconnect()
        pythoncom.CoUninitialize()
