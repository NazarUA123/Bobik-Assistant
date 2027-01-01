"""Sesiones breves de audio. Nunca se registra el contenido del WebSocket."""
import asyncio
import base64
import json
import time
from websockets.asyncio.client import connect

MODELS = ['gemini-live-1', 'gemini-4-live', 'gemini-3.1-flash-live-preview']
VOICES = ['Kore', 'Aoede', 'Puck', 'Charon', 'Fenrir', 'Leda', 'Zephyr', 'Orus']
URL = 'wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent'

MAX_AUDIO_BYTES = 1440000   # 30 s de PCM mono 16 bits a 24 kHz
MAX_TRANSCRIPT_CHARS = 4000
MAX_RECV_EVENTS = 400
RECV_TIMEOUT = 35


class LiveError(Exception):
    pass


def explain(exc):
    """Mensaje de usuario seguro: nunca expone claves ni contenido de excepción."""
    if isinstance(exc, LiveError):
        return str(exc)
    if isinstance(exc, TimeoutError):
        return 'Tiempo agotado. Revisa Internet y vuelve a probar.'
    text = str(exc).lower()
    if any(k in text for k in ('429', 'quota', 'resource_exhausted', 'rate limit')):
        return 'Cuota agotada. Consulta los límites del proyecto en AI Studio.'
    if any(k in text for k in ('401', '403', 'api key', 'api_key', 'permission_denied', 'unauthenticated')):
        return 'Acceso denegado. Revisa clave, permisos y región de AI Studio.'
    if any(k in text for k in ('400', '404', '1008', 'invalid_argument', 'not_found')):
        return 'Configuración rechazada. Revisa modelo, voz y acceso del proyecto.'
    if isinstance(exc, RuntimeError):
        return 'Respuesta de Gemini no válida o sesión interrumpida.'
    return 'Conexión Live interrumpida. Revisa Internet, permisos y cuota.'


class Live:
    def __init__(self):
        self.ws = self.timer = None
        self.config = None
        self.turns = 0
        self.started = 0.0
        self.lock = asyncio.Lock()
        self.last_transcript: str = ''

    async def close(self):
        if self.timer:
            self.timer.cancel()
            self.timer = None
        ws, self.ws = self.ws, None
        if ws:
            await ws.close()

    async def turn(self, cfg, pcm=None, *, text=None):
        async with self.lock:
            self.last_transcript = ''
            if not cfg['key']:
                raise LiveError('Falta la clave de AI Studio.')
            try:
                async with asyncio.timeout(40):
                    audio, transcript = await self.exchange(cfg, pcm, text)
                if pcm is None or self.turns >= 3:
                    await self.close()
                else:
                    self.timer = asyncio.get_running_loop().call_later(45, lambda: asyncio.create_task(self.close()))
                if text is not None:
                    return audio, transcript
                if pcm is not None:
                    self.last_transcript = transcript
                return audio
            except BaseException:
                await self.close()
                raise

    async def _recv_json(self):
        try:
            raw = await asyncio.wait_for(self.ws.recv(), RECV_TIMEOUT)
        except TimeoutError:
            raise LiveError('Tiempo de espera agotado.') from None
        except Exception:
            raise LiveError('Conexión Live cerrada inesperadamente.') from None
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return {}

    async def exchange(self, cfg, pcm, text):
        if self.timer:
            self.timer.cancel()
        if self.ws and (pcm is None or self.ws.close_code is not None or self.config != cfg or time.monotonic()-self.started > 100):
            await self.close()
        if not self.ws:
            self.config = cfg.copy()
            self.started = time.monotonic()
            self.turns = 0
            self.ws = await connect(URL, additional_headers={'x-goog-api-key':cfg['key']},
                                    open_timeout=10, close_timeout=2, max_size=4000000)
            setup = {'model':'models/'+cfg['model'], 'generationConfig':{
                'responseModalities':['AUDIO'], 'speechConfig':{'voiceConfig':{
                    'prebuiltVoiceConfig':{'voiceName':cfg['voice']}}}},
                'systemInstruction':{'parts':[{'text':'Eres Bobik, un gato robot. Habla en español natural, con calidez. Responde en una o dos frases breves. No puedes controlar el coche.'}]},
                'realtimeInputConfig':{'automaticActivityDetection':{'disabled':True}}}
            if pcm is None:
                setup.pop('realtimeInputConfig')
            if pcm is not None or text is not None:
                setup['outputAudioTranscription'] = {}
            await self.ws.send(json.dumps({'setup':setup}))
            event = await self._recv_json()
            if not isinstance(event, dict) or 'setupComplete' not in event:
                raise LiveError('Configuración rechazada por el servicio Live.')
        ws = self.ws
        async def send(data):
            await ws.send(json.dumps({'realtimeInput':data}))
        if pcm is None:
            await send({'text':text if text is not None else 'Di solo Hola.'})
        else:
            await send({'activityStart':{}})
            for i in range(0,len(pcm),6400):
                await send({'audio':{'mimeType':'audio/pcm;rate=16000','data':base64.b64encode(pcm[i:i+6400]).decode()}})
            await send({'activityEnd':{}})
        out = bytearray()
        transcript = []
        transcript_len = 0
        events = 0
        while True:
            events += 1
            if events > MAX_RECV_EVENTS:
                raise LiveError('Demasiados eventos sin completar el turno.')
            event = await self._recv_json()
            if not isinstance(event, dict):
                continue
            if 'error' in event:
                raise LiveError('Error del servicio Live.')
            content = event.get('serverContent',{})
            if not content:
                continue
            if content.get('interrupted'):
                raise LiveError('Respuesta interrumpida. Vuelve a intentarlo.')
            piece = (content.get('outputTranscription') or {}).get('text')
            if isinstance(piece,str) and (pcm is not None or text is not None):
                transcript_len += len(piece)
                if transcript_len > MAX_TRANSCRIPT_CHARS:
                    raise LiveError('Transcripción demasiado larga.')
                transcript.append(piece)
            for part in content.get('modelTurn',{}).get('parts',[]):
                data = part.get('inlineData',{})
                mime = data.get('mimeType','')
                if mime.startswith('audio/pcm'):
                    if 'rate=' in mime and 'rate=24000' not in mime:
                        raise LiveError('Frecuencia de audio inesperada.')
                    out.extend(base64.b64decode(data['data'],validate=True))
                    if len(out)>MAX_AUDIO_BYTES:
                        raise LiveError('La respuesta supera los 30 segundos.')
            if content.get('turnComplete') and content.get('interactionStatus') != 'IN_PROGRESS':
                if not out or len(out)%2:
                    raise LiveError('Gemini no devolvió audio PCM válido.')
                self.turns += 1
                return bytes(out), ''.join(transcript).strip()
