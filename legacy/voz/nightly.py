"""BOBIK Nightly: panel exclusivo de loopback y un móvil en la LAN."""
import asyncio, base64, io, json, logging, os, re, socket, sys, time, uuid, wave
from collections import deque
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.request import urlopen

import uvicorn, webrtcvad, win32crypt
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from gemini import Live, MODELS, VOICES, explain
from sapi_timing import synthesize as speak_local
from subtitulos import marks, preview_model, preview_text

HERE = Path(__file__).resolve().parent
VOICE = Path(os.getenv('BOBIK_VOICE_DIR', HERE.parents[3]/'BOBIK_VOICE/server'))
PORT = 8769
URL = f'http://127.0.0.1:{PORT}'
STORE = Path(os.environ['LOCALAPPDATA'])/'Bobik'/'nightly.dpapi'
log = logging.getLogger('bobik.nightly')
WAKE = re.compile(r'^\W*(?:hey|ey|ei|hei|oye|eh)[\W_]+bo[ bv]?bi(?:ck|que|k|c|g)?\b',re.I)


def read_config(path):
    raw = win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,1)[1]
    return json.loads(raw)


def save(cfg):
    # Una actualización de preferencias nunca debe borrar una clave guardada.
    cfg = dict(settings, **cfg)
    if not cfg.get('key') and settings.get('key'):
        cfg['key'] = settings['key']
    STORE.parent.mkdir(parents=True, exist_ok=True)
    temp = STORE.with_suffix(f'.{os.getpid()}.dpapi.tmp')
    try:
        if STORE.exists() and not cfg.get('key'):
            cfg['key'] = read_config(STORE).get('key','')
        temp.write_bytes(win32crypt.CryptProtectData(json.dumps(cfg).encode(),'Bobik Nightly',None,None,None,1))
        if read_config(temp) != cfg:
            raise ValueError('No se pudo verificar la configuración cifrada.')
        temp.replace(STORE)
    except Exception:
        raise HTTPException(500,'No se pudo guardar la configuración cifrada. Revisa los permisos de Windows.') from None
    finally:
        temp.unlink(missing_ok=True)
    settings.update(cfg)


def load():
    if not STORE.exists():
        return dict(key='',model=MODELS[0],voice=VOICES[0],device='',pause=750)
    return read_config(STORE)


def prompt_key():
    import tkinter as tk
    from tkinter.simpledialog import askstring
    window = tk.Tk()
    window.withdraw()
    try:
        return askstring('Bobik · Solo en Windows','Clave de Google AI Studio. Al aceptar se guardará cifrada en este PC:',show='*',parent=window)
    finally:
        window.destroy()


class Segment:
    def __init__(self):
        self.vad = webrtcvad.Vad(2)
        self.pre = deque(maxlen=8)
        self.frames = []
        self.quiet = self.voiced = 0

    def add(self, block, awake):
        speech = self.vad.is_speech(block,16000)
        if not speech and not self.frames:
            self.pre.append(block)
            return
        if not self.frames:
            self.frames.extend(self.pre)
            self.pre.clear()
        self.frames.append(block)
        self.quiet = 0 if speech else self.quiet+1
        self.voiced += int(speech)
        if self.quiet < (settings['pause']//30 if awake else 15) and len(self.frames)<(500 if awake else 180):
            return
        result = b''.join(self.frames) if self.voiced>=7 else None
        self.frames.clear()
        self.quiet = self.voiced = 0
        return result


settings = load()
mobile = engine = preview_engine = None
enabled = False
gemini = 'Sin probar' if settings['key'] else 'Sin clave'
prompting = False
writing = False
engine_state = 'Cargando'
viewers = set()


def notify():
    for event in viewers:
        event.set()


async def load_engine():
    global engine, engine_state, preview_engine
    os.environ['HF_HUB_OFFLINE']='1'
    sys.path.insert(0,str(VOICE))
    try:
        def build():
            from app.stt.engine import STTEngine
            stt = STTEngine()
            asyncio.run(stt.load())
            return stt
        engine = await asyncio.to_thread(build)
        engine_state = 'Whisper local listo'
        log.info(engine_state)
        try:
            preview_engine = await asyncio.to_thread(preview_model)
        except Exception:
            log.info('Parciales con el motor principal; modelo base local no disponible.')
    except Exception as exc:
        engine_state = 'Whisper no disponible'
        log.error('Whisper: %s. Revisa modelo local y entorno.',type(exc).__name__)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(load_engine())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)


@app.middleware('http')
async def local(request, next_handler):
    if (request.client.host != '127.0.0.1' or request.headers.get('host') not in (f'127.0.0.1:{PORT}',f'localhost:{PORT}')
        or (request.method!='GET' and request.headers.get('x-bobik')!='panel')):
        return PlainTextResponse('Solo panel local',403)
    response = await next_handler(request)
    response.headers.update({'Cache-Control':'no-store','X-Frame-Options':'SAMEORIGIN',
        'Content-Security-Policy':"default-src 'self'; media-src 'self' blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'self'; base-uri 'none'"})
    return response


@app.get('/')
async def panel():
    return FileResponse(HERE/'nightly.html')


@app.get('/cara')
async def face():
    return FileResponse(HERE.parents[1]/'android/app/src/main/assets/cara_combinada.html',media_type='text/html')


@app.get('/health')
async def health():
    return dict(service='bobik-nightly',stt=engine_state,connected=bool(mobile))


@app.get('/estado')
async def status():
    m = mobile
    return dict(model=settings['model'],models=MODELS,voice=settings['voice'],voices=VOICES,pause=settings['pause'],
        configured=bool(settings['key']),gemini=gemini,stt=engine_state,ready=bool(engine),phone=m.ws.client.host if m else '',
        session=m.session if m else '',listening=bool(m and m.active),phase=m.phase if m else 'Sin conexión',
        panelAudio=bool(m and m.panel_audio),writing=writing,playing=bool(m and m.playing),
        captions=True,heard=m.heard if m else '',speaking=m.spoken if m else '',word=m.word if m else -1,
        detail=m.detail if m else '',frames=m.frames if m else 0,allowed=bool(m and m.allowed),latency=m.latency if m else None)


@app.get('/subtitulos')
async def captions():
    # Solo loopback. El evento reúne cambios consecutivos sin acumular audio ni historial.
    async def events():
        event = asyncio.Event()
        viewers.add(event)
        event.set()
        previous = None
        try:
            while True:
                try:
                    await asyncio.wait_for(event.wait(),15)
                except TimeoutError:
                    yield ': pulso\n\n'
                    continue
                event.clear()
                m = mobile
                content = (m.heard,m.spoken) if m else ('','')
                data = dict(word=m.word if m else -1,level=m.level if m else 0)
                if previous != content:
                    data.update(heard=content[0],speaking=content[1])
                    previous = content
                yield 'data: '+json.dumps(data)+'\n\n'
        finally:
            viewers.discard(event)
    return StreamingResponse(events(),media_type='text/event-stream')


@app.post('/clave')
async def key():
    global prompting, gemini
    if prompting:
        raise HTTPException(409,'Ya hay una ventana abierta en Windows.')
    prompting = True
    try:
        try:
            value = await asyncio.to_thread(prompt_key)
        except Exception:
            raise HTTPException(500,'No se pudo abrir el diálogo de Windows. Comprueba la sesión del servidor.') from None
        if not value:
            return {'message':'Sin cambios.'}
        if not re.fullmatch('[a-zA-Z0-9_-]{16,256}',value.strip()):
            raise HTTPException(422,'Formato de clave no válido.')
        save(dict(settings,key=value.strip()))
        gemini = 'Sin probar'
        return {'message':'Clave guardada y verificada en Windows. Se cargará al reiniciar.'}
    finally:
        prompting = False


def options(data):
    if data.get('model') not in MODELS or data.get('voice') not in VOICES or data.get('pause') not in (540,750,1050):
        raise HTTPException(422,'Revisa modelo, voz y pausa.')
    return dict(settings,model=data['model'],voice=data['voice'],pause=data['pause'])


@app.post('/guardar')
async def update(data:dict):
    global gemini
    cfg = options(data)
    if cfg != settings:
        save(cfg)
        gemini = 'Sin probar' if cfg['key'] else 'Sin clave'
    return {'message':'Preferencias guardadas en este PC.'}


@app.post('/probar')
async def test(data:dict):
    global gemini
    cfg = options(data)
    if cfg != settings:
        raise HTTPException(409,'Guarda primero la selección.')
    if gemini=='Probando…' or writing:
        raise HTTPException(409,'Hay una consulta en curso.')
    gemini = 'Probando…'
    try:
        audio = await Live().turn(cfg)
    except Exception as exc:
        gemini = explain(exc)
        raise HTTPException(422,gemini) from None
    gemini = 'Audio verificado' if cfg==settings else 'Sin probar'
    return {'message':f'Recibidos {len(audio)/48000:.2f} s de audio a 24 kHz.'}


class Phone:
    def __init__(self,ws,uid):
        self.ws, self.uid, self.session = ws,uid,uuid.uuid4().hex
        self.live = Live()
        self.frames = 0
        self.allowed = self.active = self.waiting = False
        self.panel_audio = self.playing = False
        self.captions = False
        self.preview = None
        self.play_timeout = None
        self.phase, self.detail = 'Micrófono apagado',''
        self.latency = self.task = None
        self.reset()

    def reset(self):
        if self.preview:
            self.preview.cancel()
            self.preview = None
        self.next_preview = 26
        self.heard = ''
        self.spoken = ''
        self.word = -1
        self.level = 0
        notify()
        self.gate = Segment()
        self.deadline = 0
        self.waiting = False

    async def stop(self):
        self.active = False
        self.finish_panel()
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
            self.task = None
        await self.live.close()
        self.reset()
        self.phase = 'Micrófono apagado'

    def finish_panel(self):
        self.spoken = ''
        self.word = -1
        self.level = 0
        notify()
        if self.play_timeout:
            self.play_timeout.cancel()
            self.play_timeout = None
        self.playing = False
        self.phase = 'Micrófono apagado'

    async def start(self):
        if self.active or self.playing or writing or not self.allowed or not engine:
            return
        self.active = True
        self.detail = ''
        self.phase = 'Abriendo micrófono'
        await self.ws.send_json({'type':'start'})

    async def show_heard(self, text):
        text = ' '.join(text.split())[:1000]
        if self.active and text and text != self.heard:
            self.heard = text
            notify()
            if self.captions:
                await self.ws.send_json({'type':'heard','text':text})

    async def partial(self, pcm, gate):
        try:
            if preview_engine is not None:
                text = await asyncio.wait_for(asyncio.to_thread(preview_text,preview_engine,pcm), 3)
            else:
                text = await asyncio.wait_for(engine.transcribe(pcm), 4)
            if self.active and self.gate is gate and self.deadline and not self.waiting:
                await self.show_heard(text)
        except Exception:
            pass  # La transcripción del segmento cerrado tiene prioridad.

    async def play(self, audio, text, starts):
        self.spoken = text
        self.word = -1
        notify()
        if self.captions and text:
            await self.ws.send_json({'type':'words','text':text,'starts':starts})
        await self.ws.send_bytes(audio)

    async def process(self,pcm):
        global gemini
        try:
            if not self.deadline:
                text = await asyncio.wait_for(engine.transcribe(pcm),12)
                match = WAKE.match(text)
                if not match:
                    return
                self.detail = ''
                self.phase = 'Escuchando'
                await self.ws.send_json({'type':'listen'})
                if not text[match.end():].strip(' .,…?!;:¡¿'):
                    self.deadline = time.monotonic()+10
                    return
                await self.show_heard(text[match.end():].lstrip(' .,…;:'))
            elif self.captions:
                # Solo después de la activación. El audio original se mantiene para Live.
                self.deadline = 0
                try:
                    await self.show_heard(await asyncio.wait_for(engine.transcribe(pcm),4))
                except Exception:
                    pass
            self.deadline = 0
            self.waiting = True
            self.phase = 'Pensando'
            await self.ws.send_json({'type':'think'})
            start = time.monotonic()
            audio = await self.live.turn(settings.copy(),pcm)
            answer = getattr(self.live,'last_transcript','')
            self.live.last_transcript = ''
            if not isinstance(answer,str):
                answer = ''
            if self.captions:
                answer,starts = await marks(engine,answer,audio)
            else:
                starts = []
            self.latency = round(1000*(time.monotonic()-start))
            gemini = 'Audio verificado'
            self.phase = 'Hablando'
            await self.play(audio,answer,starts)
        except Exception as exc:
            self.detail = explain(exc) if self.waiting else 'No se pudo reconocer la voz localmente.'
            if self.waiting:
                gemini = self.detail
            self.waiting = True
            self.phase = 'Error de voz'
            # Dejar tiempo para leer la pregunta final, incluso sin una clave configurada.
            if self.heard:
                await asyncio.sleep(1.4)
            log.warning('Voz: %s',self.detail)
            try:
                await self.ws.send_json({'type':'resume','error':self.detail})
            except Exception:
                await self.ws.close()

    async def receive(self,msg):
        global enabled
        command = msg.get('text')
        if command == 'captions':
            self.captions = True
            return
        if self.captions and self.spoken and command and re.fullmatch(r'word:\d{1,4}',command):
            index = int(command[5:])
            if self.word < index < len(self.spoken.split()):
                self.word = index
                notify()
            return
        if self.captions and self.phase=='Hablando' and command and re.fullmatch(r'level:\d{1,3}',command):
            self.level = min(100,int(command[6:]))
            notify()
            return
        if command == 'panel_audio':
            self.panel_audio = True
            return
        if self.playing and command in ('panel_done','speaker_error'):
            if command == 'speaker_error':
                self.detail = 'No se pudo reproducir en el móvil. Usa el audio del panel.'
            self.finish_panel()
            return
        if command in ('allow','deny'):
            self.allowed = command=='allow'
            if not self.allowed:
                enabled = False
                await self.stop()
            elif enabled and self.uid==settings['device']:
                await self.start()
            return
        if not self.active:
            return
        if command=='mic_error':
            enabled = False
            await self.stop()
            self.detail = 'No se pudo abrir el micrófono. Revisa los permisos.'
        elif command=='speaker_error':
            self.detail = 'No se pudo reproducir en el móvil.'
        elif command=='ready' and self.waiting:
            self.reset()
            self.phase = 'Esperando Hey Bobik'
        elif command=='recording':
            self.phase = 'Esperando Hey Bobik'
        block = msg.get('bytes')
        if not block or len(block)!=960 or self.waiting:
            return
        self.frames += 1
        if self.task and not self.task.done():
            return
        if self.deadline and time.monotonic()>self.deadline and not self.gate.frames:
            self.reset()
            self.phase = 'Esperando Hey Bobik'
            await self.ws.send_json({'type':'idle'})
        pcm = self.gate.add(block,bool(self.deadline))
        if pcm:
            if self.preview:
                self.preview.cancel()
                self.preview = None
            self.task = asyncio.create_task(self.process(pcm))
        elif self.captions and self.deadline and len(self.gate.frames)>=self.next_preview and (
                self.preview is None or self.preview.done()):
            self.next_preview = len(self.gate.frames)+26
            self.preview = asyncio.create_task(self.partial(b''.join(self.gate.frames),self.gate))


def wav_base64(pcm):
    stream = io.BytesIO()
    with wave.open(stream,'wb') as audio:
        audio.setparams((1,2,24000,0,'NONE','NONE'))
        audio.writeframes(pcm)
    return base64.b64encode(stream.getvalue()).decode('ascii')


@app.post('/texto')
async def write_message(data:dict):
    global writing, gemini
    text = data.get('text')
    if not isinstance(text,str) or not 1 <= len(text.strip()) <= 1000:
        raise HTTPException(422,'Escribe entre 1 y 1.000 caracteres.')
    mode = data.get('mode','ask')
    if mode not in ('ask','read'):
        raise HTTPException(422,'Elige preguntar o leer en voz alta.')
    text = text.strip()
    if mode == 'read' and len(text)>320:
        raise HTTPException(422,'Usa hasta 320 caracteres por lectura.')
    if mode == 'ask' and not settings['key']:
        raise HTTPException(409,'Falta guardar la clave de AI Studio en Windows.')
    if writing or gemini=='Probando…' or (mobile and (mobile.active or mobile.playing)):
        raise HTTPException(409,'Apaga el micrófono o espera a que termine la respuesta.')
    phone = mobile if data.get('speaker') is True else None
    if data.get('speaker') is True and (not phone or not phone.panel_audio or data.get('session') != phone.session):
        raise HTTPException(409,'Comprueba el móvil o desmarca el altavoz del móvil.')
    writing = True
    sent = False
    try:
        if phone:
            phone.phase, phone.detail = 'Pensando', ''
            try:
                await phone.ws.send_json({'type':'panel_think'})
            except (RuntimeError,WebSocketDisconnect,OSError):
                raise HTTPException(409,'El móvil se desconectó antes de enviar.') from None
        if mode == 'read':
            try:
                pcm = await asyncio.to_thread(speak_local,text)
            except Exception:
                raise HTTPException(503,'Comprueba que Windows tenga una voz en español instalada.') from None
            if not pcm or len(pcm) % 2:
                raise HTTPException(422,'La voz de Windows devolvió audio incompleto.')
            if len(pcm)>1440000:
                raise HTTPException(422,'Acorta el texto para que dure menos de 30 segundos.')
            transcript = text
        else:
            try:
                pcm, transcript = await Live().turn(settings.copy(),text=text)
            except Exception as exc:
                gemini = explain(exc)
                raise HTTPException(422,gemini) from None
            gemini = 'Audio verificado'
        transcript,starts = await marks(engine,transcript,pcm,local=mode=='read')
        if phone and mobile is phone:
            phone.playing = True
            phone.phase = 'Hablando'
            phone.play_timeout = asyncio.get_running_loop().call_later(len(pcm)/48000+4, phone.finish_panel)
            try:
                await phone.play(pcm,transcript,starts)
                sent = True
            except (RuntimeError,WebSocketDisconnect,OSError):
                phone.finish_panel()
        return dict(answer=transcript,audio=wav_base64(pcm),sent=sent,starts=starts)
    finally:
        writing = False
        if phone and not sent and mobile is phone:
            phone.finish_panel()
            try:
                await phone.ws.send_json({'type':'stop'})
            except (RuntimeError,WebSocketDisconnect,OSError):
                pass


@app.post('/escucha')
async def enable(data:dict):
    global enabled
    m = mobile
    if not m or data.get('session')!=m.session:
        raise HTTPException(409,'Comprueba el móvil conectado.')
    if data.get('active') is True:
        if writing or m.playing:
            raise HTTPException(409,'Espera a que Bobik termine de responder.')
        if not engine or not m.allowed:
            raise HTTPException(409,'Comprueba Whisper y el permiso en el móvil.')
        save(dict(settings,device=m.uid))
        enabled = True
        await m.start()
    else:
        enabled = False
        await m.stop()
        await m.ws.send_json({'type':'stop'})
    return {'message':m.phase}


@app.websocket('/ws/bobik')
async def connect(ws:WebSocket):
    global mobile
    if ws.headers.get('origin') or mobile:
        await ws.close()
        return
    await ws.accept()
    m = None
    try:
        uid = await asyncio.wait_for(ws.receive_text(),6)
        if mobile or not re.fullmatch('[a-f0-9-]{36}',uid):
            await ws.close(1008)
            return
        m = mobile = Phone(ws,uid)
        log.info('Móvil conectado')
        await ws.send_json({'type':'hello'})
        while True:
            msg = await ws.receive()
            if msg['type']=='websocket.disconnect':
                break
            await m.receive(msg)
    except (WebSocketDisconnect,TimeoutError,KeyError,RuntimeError):
        pass
    finally:
        if m and mobile is m:
            mobile = None
            await m.stop()
            log.info('Móvil desconectado')


if __name__=='__main__':
    print('BOBIK Nightly · '+URL,flush=True)
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(('127.0.0.1',PORT))==0:
            try:
                with urlopen(URL+'/health',timeout=3) as reply:
                    if json.load(reply)['service']=='bobik-nightly':
                        print('Ya está funcionando.')
                        sys.exit(0)
            except Exception:
                pass
            sys.exit('Puerto ocupado por otro servicio.')
    STORE.parent.mkdir(parents=True,exist_ok=True)
    log.setLevel(logging.INFO)
    handler = RotatingFileHandler(STORE.with_name('nightly.log'),maxBytes=250000,backupCount=2,encoding='utf8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    log.addHandler(handler)
    log.addHandler(logging.StreamHandler())
    log.info('Inicio en %s',URL)
    uvicorn.run(app,host='0.0.0.0',port=PORT,proxy_headers=False,access_log=False,ws_max_size=4096,ws_ping_interval=12,ws_ping_timeout=12)
