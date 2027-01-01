"""Extensión para el servidor BOBIK_VOICE instalado en el PC."""
import asyncio
import base64
import ipaddress
import json
import os
import re
import sys
import time
from collections import deque
from pathlib import Path

import uvicorn
import webrtcvad
import win32crypt
from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse
from websockets.asyncio.client import connect

ROOT = Path(__file__).resolve().parents[1]
VOICE = Path(os.getenv('BOBIK_VOICE_DIR', ROOT.parent.parent / 'BOBIK_VOICE' / 'server'))
sys.path.insert(0, str(VOICE))
from app.main import app, state

STORE = Path(os.environ['LOCALAPPDATA']) / 'Bobik' / 'live.dpapi'
MODELS = ['gemini-live-1', 'gemini-3.1-flash-live-preview']
VOICES = ['Aoede', 'Kore', 'Puck', 'Charon', 'Fenrir', 'Leda', 'Zephyr', 'Orus']
URL = 'wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent'
FACE = ROOT / 'android/app/src/main/assets/cara_combinada.html'
DEFAULT = dict(model=MODELS[0], voice=VOICES[0], key='', car='192.168.4.1', device='')


def load():
    if not STORE.exists():
        return DEFAULT.copy()
    data = win32crypt.CryptUnprotectData(STORE.read_bytes(), None, None, None, 1)[1]
    return {**DEFAULT, **json.loads(data)}


def save(data):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix('.tmp')
    tmp.write_bytes(win32crypt.CryptProtectData(json.dumps(data).encode(), 'Bobik Live', None, None, None, 1))
    tmp.replace(STORE)
    settings.update(data)


settings = load()
mobile = None
device = ''
listening = False
phase = 'Sin conexión'
detail = ''


def options(data):
    model, voice = data.get('model'), data.get('voice')
    if model not in MODELS or voice not in VOICES:
        raise HTTPException(422, 'Modelo o voz no válidos')
    key = str(data.get('key') or '').strip() or settings['key']
    if key and not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', key):
        raise HTTPException(422, 'Revisa el formato de la clave de AI Studio')
    try:
        car = ipaddress.IPv4Address(data.get('car', ''))
        if not car.is_private or car.is_loopback or car.is_unspecified or car.is_reserved:
            raise ValueError()
    except ValueError:
        raise HTTPException(422, 'Indica la IPv4 privada del coche')
    return dict(settings, key=key, model=model, voice=voice, car=str(car))


async def gemini(config, pcm=None):
    """Una sesión corta por consulta. La prueba solo hace el saludo de configuración."""
    if not config['key']:
        raise ValueError('Falta la clave de Google AI Studio')
    setup = {'model': 'models/' + config['model'], 'generationConfig': {
        'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {
            'prebuiltVoiceConfig': {'voiceName': config['voice']}}}},
        'systemInstruction': {'parts': [{'text': 'Eres Bobik, un gato robot. Responde en español, con naturalidad y en dos frases cortas. No controlas los motores.'}]},
        'realtimeInputConfig': {'automaticActivityDetection': {'disabled': True}}}
    async with asyncio.timeout(45 if pcm else 15):
        async with connect(URL, additional_headers={'x-goog-api-key': config['key']},
                           max_size=4_000_000, close_timeout=2) as ws:
            await ws.send(json.dumps({'setup': setup}))
            if 'setupComplete' not in json.loads(await ws.recv()):
                raise ValueError('Gemini no aceptó la configuración')
            if pcm is None:
                return
            async def send(data):
                await ws.send(json.dumps({'realtimeInput': data}))
            await send({'activityStart': {}})
            for offset in range(0, len(pcm), 6400):
                await send({'audio': {'mimeType': 'audio/pcm;rate=16000',
                    'data': base64.b64encode(pcm[offset:offset+6400]).decode()}})
            await send({'activityEnd': {}})
            reply = bytearray()
            while True:
                event = json.loads(await ws.recv())
                if 'error' in event:
                    raise ValueError('Gemini rechazó el turno. Comprueba modelo y cuota.')
                content = event.get('serverContent', {})
                for part in content.get('modelTurn', {}).get('parts', []):
                    audio = part.get('inlineData', {})
                    if audio.get('mimeType', '').startswith('audio/pcm'):
                        reply.extend(base64.b64decode(audio['data']))
                        if len(reply) > 1_440_000:
                            raise ValueError('Respuesta de más de 30 segundos')
                if content.get('turnComplete'):
                    if not reply:
                        raise ValueError('Gemini no devolvió audio')
                    return bytes(reply)


def error_text(exc):
    if isinstance(exc, ValueError) and type(exc) is ValueError:
        return str(exc)
    if isinstance(exc, TimeoutError):
        return 'Tiempo de espera agotado. Comprueba Internet.'
    code = getattr(getattr(exc, 'rcvd', None), 'code', None)
    return 'Gemini no respondió. Revisa la clave, la cuota y el modelo.' + (f' Código {code}.' if code else '')


@app.get('/')
async def dashboard():
    return FileResponse(Path(__file__).with_name('panel.html'))


@app.get('/cara')
async def face():
    return FileResponse(FACE, media_type='text/html')


@app.get('/estado')
async def status():
    return {'model': settings['model'], 'models': MODELS, 'voice': settings['voice'], 'voices': VOICES,
            'configured': bool(settings['key']), 'car': settings['car'], 'phase': phase, 'detail': detail,
            'phone': mobile.client.host if mobile else '', 'listening': listening,
            'approved': bool(device and device == settings['device']), 'stt': state.stt_available()}


@app.post('/probar')
async def test(data: dict):
    config = options(data)
    try:
        await gemini(config)
    except Exception as exc:
        raise HTTPException(422, error_text(exc))
    return {'message': 'Gemini Live aceptó el modelo y la voz.'}


@app.post('/guardar')
async def update(data: dict):
    save(options(data))
    if mobile and device == settings['device']:
        await mobile.send_json({'type': 'car', 'ip': settings['car']})
    return {'message': 'Configuración guardada en este PC.'}


@app.post('/escucha')
async def enable(data: dict):
    global listening, phase, detail
    if not mobile or data.get('phone') != mobile.client.host:
        raise HTTPException(409, 'Comprueba el móvil conectado')
    active = data.get('active') is True
    if active and not state.stt_available():
        raise HTTPException(503, 'Whisper no está disponible')
    if active:
        save(dict(settings, device=device))
    listening = active
    detail = ''
    phase = 'Esperando Hey Bobik' if active else 'Micrófono apagado'
    # Reiniciar la sesión descarta cualquier audio pendiente antes de reanudar.
    await mobile.send_json({'type': 'start' if active else 'stop', 'ip': settings['car']})
    if not active:
        await mobile.close()
    return {'message': phase}


WAKE = re.compile(r'^\W*(?:hey|ey|ei|hei|oye|eh)\W+b[oó]b[ií](?:k|c|ck|que|g)?\b', re.I)


class Speech:
    """PCM mono a 16 kHz. Incluso en silencio la memoria queda acotada."""
    def __init__(self):
        self.vad = webrtcvad.Vad(2)
        self.pre = deque(maxlen=8)
        self.frames = []
        self.silence = 0

    def add(self, block, awake):
        if len(block) != 960:
            return None
        voiced = self.vad.is_speech(block, 16000)
        if not self.frames and not voiced:
            self.pre.append(block)
            return None
        if not self.frames:
            self.frames.extend(self.pre)
            self.pre.clear()
        self.frames.append(block)
        self.silence = 0 if voiced else self.silence + 1
        if self.silence < (25 if awake else 15) and len(self.frames) < (500 if awake else 150):
            return None
        result = b''.join(self.frames) if len(self.frames) - self.silence >= 9 else None
        self.frames.clear()
        self.silence = 0
        return result


async def turns(ws):
    global phase, detail, listening
    gate = Speech()
    deadline = 0
    busy = False
    while True:
        msg = await ws.receive()
        if msg['type'] == 'websocket.disconnect':
            return
        if not listening:
            continue
        if msg.get('text') == 'mic_error':
            listening = False
            phase = 'Micrófono apagado'
            detail = 'Comprueba el permiso y el micrófono del teléfono.'
            continue
        if busy:
            if msg.get('text') != 'ready':
                continue
            gate = Speech()
            busy = False
            phase = 'Esperando Hey Bobik'
        if deadline and time.monotonic() > deadline:
            deadline = 0
            gate = Speech()
            phase = 'Esperando Hey Bobik'
            await ws.send_json({'type': 'idle'})
        pcm = gate.add(msg.get('bytes') or b'', bool(deadline))
        if not pcm:
            continue
        if not deadline:
            text = await state.stt_engine.transcribe(pcm)
            match = WAKE.match(text)
            if not match or not listening:
                continue
            detail = ''
            phase = 'Escuchando'
            await ws.send_json({'type': 'listen'})
            if not text[match.end():].strip(' .,¿?¡!;:'):
                deadline = time.monotonic() + 10
                continue
        deadline = 0
        busy = True
        phase = 'Pensando'
        await ws.send_json({'type': 'think'})
        try:
            response = await gemini(settings.copy(), pcm)
        except Exception as exc:
            detail = error_text(exc)
            if listening:
                await ws.send_json({'type': 'resume'})
            continue
        if listening:
            phase = 'Hablando'
            await ws.send_bytes(response)


@app.websocket('/ws/bobik')
async def bobik(ws: WebSocket):
    global mobile, device, phase, detail, listening
    if ws.headers.get('origin') or mobile:
        await ws.close()
        return
    await ws.accept()
    try:
        uid = await asyncio.wait_for(ws.receive_text(), 6)
        if not re.fullmatch('[a-f0-9-]{36}', uid) or mobile:
            await ws.close(1008)
            return
        device, mobile = uid, ws
        state.websocket_connections[uid] = ws
        listening = listening and settings['device'] == uid
        phase = 'Esperando Hey Bobik' if listening else 'Micrófono apagado'
        await ws.send_json({'type': 'start' if listening else 'stop', 'ip': settings['car']})
        await turns(ws)
    except (WebSocketDisconnect, asyncio.TimeoutError, KeyError):
        pass
    finally:
        if mobile is ws:
            state.websocket_connections.pop(device, None)
            mobile = None
            phase = 'Sin conexión'


async def gateway(scope, receive, send):
    # Los endpoints de administración solo se atienden en el propio PC.
    if scope['type'] == 'websocket' and scope['path'] != '/ws/bobik':
        return await send({'type': 'websocket.close', 'code': 1008})
    if scope['type'] == 'http':
        headers = dict(scope['headers'])
        allowed = (scope['client'][0] == '127.0.0.1' and headers.get(b'host') in
                   (b'127.0.0.1:8766', b'localhost:8766') and scope['path'] in
                   ('/', '/cara', '/estado', '/guardar', '/probar', '/escucha') and
                   (scope['method'] == 'GET' or headers.get(b'x-bobik') == b'panel'))
        if not allowed:
            return await PlainTextResponse('Solo panel local', 403)(scope, receive, send)
    await app(scope, receive, send)


if __name__ == '__main__':
    uvicorn.run(gateway, host='0.0.0.0', port=8766, proxy_headers=False, ws_max_size=4096, access_log=False)
