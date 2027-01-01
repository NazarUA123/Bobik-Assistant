"""Pruebas sin llamadas a Google, sin micrófono y con DPAPI temporal."""
import asyncio
import base64
import io
import json
import os
import wave
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
import gemini
with tempfile.TemporaryDirectory() as _root, patch.dict(os.environ, LOCALAPPDATA=_root):
    import nightly as n


class Protocol(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        context = patch.multiple(n,STORE=Path(self.tmp.name)/'test.dpapi',engine=AsyncMock(),
                                 settings=dict(model=n.MODELS[0],voice=n.VOICES[0],pause=750,key='',device=''),
                                  mobile=None,enabled=False,writing=False,gemini='Sin clave')
        context.start()
        self.addCleanup(context.stop)
        self.m = n.mobile = n.Phone(AsyncMock(),'test')
        self.m.ws.client.host='127.0.0.1'

    async def test_private(self):
        value = n.uuid.uuid4().hex
        n.save(dict(n.settings,key=value))
        self.assertEqual(n.load()['key'],value)
        self.assertNotIn(value.encode(),n.STORE.read_bytes())
        self.assertNotIn(value,json.dumps(await n.status()))

    async def test_consent(self):
        req=dict(active=True,session=self.m.session)
        with self.assertRaises(n.HTTPException): await n.enable(req)
        await self.m.receive({'text':'allow'})
        await n.enable(req)
        await n.enable(req)
        self.m.ws.send_json.assert_awaited_once_with({'type':'start'})
        await self.m.receive({'text':'mic_error'})
        self.assertFalse(self.m.active)
        self.assertFalse(n.enabled)

    async def test_saved_after_restart(self):
        value = n.uuid.uuid4().hex
        with patch.object(n,'prompt_key',return_value=value):
            await n.key()
        await n.update(dict(voice=n.VOICES[1],model=n.MODELS[1],pause=540,key=''))
        await self.m.receive({'text':'allow'})
        await n.enable(dict(session=self.m.session,active=True))
        with patch.object(n,'prompt_key',return_value=None):
            await n.key()
        stored = n.load()
        self.assertTrue(stored['key']==value)
        self.assertEqual(stored['device'],'test')
        self.assertEqual(stored['voice'],n.VOICES[1])
        self.assertEqual(stored['pause'],540)
        before = n.STORE.read_bytes()
        with patch.object(n,'read_config',return_value={}):
            with self.assertRaises(n.HTTPException): n.save(dict(pause=1050))
        self.assertEqual(before,n.STORE.read_bytes())
        self.assertEqual(n.load(),stored)

    async def test_typed_without_phone_or_mic(self):
        n.mobile = n.engine = None
        n.settings['key']='dummy'
        pcm = bytes(960)
        with patch.object(n.Live,'turn',AsyncMock(return_value=(pcm,'¡Hola!'))) as turn:
            result = await n.write_message({'text':'  ¿Qué tal?  '})
            turn.assert_awaited_once_with(n.settings,text='¿Qué tal?')
        self.assertEqual(result['answer'],'¡Hola!')
        self.assertFalse(result['sent'])
        with wave.open(io.BytesIO(base64.b64decode(result['audio']))) as wav:
            self.assertEqual(wav.getframerate(),24000)
            self.assertEqual(wav.readframes(480),pcm)
        self.assertFalse(n.writing)
        self.assertFalse(n.STORE.exists())

    async def test_panel_speaker(self):
        n.settings['key']='dummy'
        m=self.m
        req=dict(text='Hola',speaker=True,session=m.session)
        with patch.object(n.Live,'turn',AsyncMock(return_value=(bytes(960),'¡Hola!'))) as turn:
            with self.assertRaises(n.HTTPException):await n.write_message(req)
            await m.receive({'text':'panel_audio'})
            with self.assertRaises(n.HTTPException):await n.write_message(dict(req,session='otro'))
            result=await n.write_message(req)
            self.assertTrue(result['sent'] and m.playing)
            self.assertFalse(m.active or m.allowed or n.enabled)
            m.ws.send_json.assert_awaited_once_with({'type':'panel_think'})
            m.ws.send_bytes.assert_awaited_once_with(bytes(960))
            with self.assertRaises(n.HTTPException):await n.write_message(req)
            await m.receive({'text':'panel_done'})
            self.assertFalse(m.active or m.playing)
            turn.assert_awaited_once()
            turn.side_effect=RuntimeError('429')
            with self.assertRaises(n.HTTPException):await n.write_message(req)
            m.ws.send_json.assert_awaited_with({'type':'stop'})
            self.assertFalse(n.writing or m.active or m.playing)

    async def test_panel_guards(self):
        with patch.object(n.Live,'turn',AsyncMock()) as turn:
            with self.assertRaises(n.HTTPException):await n.write_message({'text':'Hola'})
            n.settings['key']='dummy'
            for invalid in ['   ',None,123,'a'*1001]:
                with self.assertRaises(n.HTTPException):await n.write_message({'text':invalid})
            self.m.active=True
            with self.assertRaises(n.HTTPException):await n.write_message({'text':'Hola'})
            self.m.active=False
            n.writing=True
            with self.assertRaises(n.HTTPException):await n.write_message({'text':'Hola'})
            turn.assert_not_awaited()

    async def test_local_read(self):
        with patch.object(n.Live,'turn',AsyncMock()) as turn, patch.object(n,'speak_local',return_value=bytes(960)) as read:
            result=await n.write_message({'text':'Hola, ¿cómo estás?','mode':'read'})
            self.assertEqual(result['answer'],'Hola, ¿cómo estás?')
            self.assertFalse(result['sent'] or self.m.active)
            for msg in [dict(text='x'*321,mode='read'),dict(text='Hola',mode='incorrecto')]:
                with self.assertRaises(n.HTTPException):await n.write_message(msg)
            read.assert_called_once_with('Hola, ¿cómo estás?')
            turn.assert_not_awaited()

    async def test_text_wire(self):
        ws=AsyncMock()
        chunk={'mimeType':'audio/pcm;rate=24000','data':base64.b64encode(bytes(960)).decode()}
        ws.recv.side_effect=['{"setupComplete":{}}',
            json.dumps({'serverContent':{'outputTranscription':{'text':'Hola,'}}}),
            json.dumps({'serverContent':{'modelTurn':{'parts':[{'inlineData':chunk}]},'outputTranscription':{'text':' amigo.'},'turnComplete':True}})]
        with patch.object(gemini,'connect',AsyncMock(return_value=ws)):
            audio, answer=await gemini.Live().turn(dict(n.settings,key='dummy'),text='Hola')
        self.assertEqual((audio,answer),(bytes(960),'Hola, amigo.'))
        events=[json.loads(call.args[0]) for call in ws.send.await_args_list]
        self.assertIn('outputAudioTranscription',events[0]['setup'])
        self.assertEqual(events[1],{'realtimeInput':{'text':'Hola'}})
        ws.close.assert_awaited_once()

    async def test_local_gate(self):
        m=self.m
        m.active=True
        m.live.turn=AsyncMock(return_value=bytes(4800))
        n.engine.transcribe.side_effect=['Hola, buenos días','¡Ey, Bobic!']
        for _ in range(600):await m.receive({'bytes':bytes(960)})
        n.engine.transcribe.assert_not_called()
        self.assertLessEqual(len(m.gate.pre),8)
        await m.process(b'not sent')
        await m.process(b'activation')
        m.live.turn.assert_not_called()
        self.assertEqual(m.phase,'Escuchando')
        await m.process(b'question')
        self.assertTrue(m.waiting)
        m.live.turn.assert_awaited_once_with(n.settings,b'question')
        m.ws.send_bytes.assert_awaited_once_with(bytes(4800))
        await m.receive({'bytes':bytes(960)})
        self.assertEqual(m.frames,600)
        await m.receive({'text':'ready'})
        self.assertEqual(m.phase,'Esperando Hey Bobik')
        self.assertFalse(m.waiting)

    async def test_cancel(self):
        m=self.m
        m.active=True
        n.engine.transcribe.return_value='Hey Bobik, dime la hora'
        entered=asyncio.Event()
        async def waiting(*args):
            entered.set()
            await asyncio.Event().wait()
        m.live.turn=waiting
        m.task=asyncio.create_task(m.process(bytes(960)))
        await asyncio.wait_for(entered.wait(),2)
        await m.stop()
        m.ws.send_bytes.assert_not_called()
        self.assertFalse(m.active)

    async def test_missing_key(self):
        with self.assertRaises(n.HTTPException):await n.test(n.settings)
        with self.assertRaises(n.HTTPException):n.options(dict(n.settings,model='inventado'))
        self.assertIn('Cuota',gemini.explain(RuntimeError('429')))
        self.assertIn('denegado',gemini.explain(RuntimeError('403')))

    async def test_live_wire(self):
        fake=AsyncMock()
        fake.close_code=None
        chunk={'mimeType':'audio/pcm;rate=24000','data':base64.b64encode(bytes(960)).decode()}
        output=json.dumps({'serverContent':{'modelTurn':{'parts':[{'inlineData':chunk}]},'turnComplete':True}})
        fake.recv.side_effect=['{"setupComplete":{}}',output,output,output]
        client=gemini.Live()
        with patch.object(gemini,'connect',AsyncMock(return_value=fake)) as connect:
            for _ in range(3):
                audio=await client.turn(dict(n.settings,key='dummy'),bytes(960))
                self.assertEqual(len(audio),960)
            connect.assert_awaited_once()
            fake.close.assert_awaited_once()
            events=[json.loads(call.args[0]) for call in fake.send.await_args_list]
            self.assertIn('activityStart',events[1]['realtimeInput'])
            self.assertEqual(events[2]['realtimeInput']['audio']['mimeType'],'audio/pcm;rate=16000')
            self.assertIn('activityEnd',events[3]['realtimeInput'])


if __name__=='__main__':unittest.main()
