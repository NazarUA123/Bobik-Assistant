import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import ts from 'typescript'

const source = (await readFile('src/services/browserVoice.ts','utf8')).replace("import {api, json, request} from './api'", 'const api=(...args)=>globalThis.voiceApi(...args); const request=(...args)=>globalThis.voiceRequest(...args); const json=(method,data)=>({method,body:JSON.stringify(data)})')
const code = ts.transpileModule(source, {compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ES2022}}).outputText
const {BrowserVoice, wav} = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'))
const deferred = () => {let resolve; const promise = new Promise(r=>resolve=r); return {promise,resolve}}
const make = () => {const states=[],texts=[],errors=[];const voice=new BrowserVoice(x=>states.push(x),async x=>texts.push(x),x=>errors.push(x),()=>{});return {voice,states,texts,errors}}

test('browser WAV is bounded mono PCM16 at 16 kHz with clipped samples', async()=>{
  const b=await wav(new Float32Array([-2,0,2])).arrayBuffer(),v=new DataView(b)
  assert.equal(v.getUint16(22,true),1);assert.equal(v.getUint32(24,true),16000)
  assert.equal(v.getInt16(44,true),-32767);assert.equal(v.getInt16(48,true),32767)
  assert.equal(v.getUint32(40,true),6)
})

test('late wake detection cannot restart a stopped microphone', async()=>{
  const pending=deferred();globalThis.voiceApi=()=>pending.promise
  const {voice}=make();voice.active=true;voice.mode='wake';voice.ring=Array(16000).fill(.01)
  const detection=voice.detect();voice.stop();pending.resolve({detected:true,wake_end_ms:500});await detection
  assert.equal(voice.active,false);assert.equal(voice.mode,'off');assert.equal(voice.recording,false)
})

test('wake preserves command audio from snapshot and network-flight tail',async()=>{
  const pending=deferred();globalThis.voiceApi=()=>pending.promise
  const {voice}=make();voice.active=true;voice.mode='wake';voice.samples=16000;voice.ring=Array(16000).fill(.1)
  const detection=voice.detect();voice.ring.push(...Array(800).fill(.2));voice.samples+=800
  pending.resolve({detected:true,wake_end_ms:900});await detection
  assert.equal(voice.mode,'command');assert.equal(voice.command.length,2400)
  assert.ok(voice.command.at(-1)>.19);assert.equal(voice.hasSpeech,true);voice.stop()
})

test('eight-second live silence returns to wake without STT',async()=>{
  let calls=0;globalThis.voiceApi=()=>{calls++;throw Error('Unexpected STT')}
  const {voice}=make();voice.active=true;voice.mode='follow';voice.live='follow_up';voice.started=performance.now()-8100
  voice.accept(new Float32Array(1600))
  assert.equal(voice.mode,'wake');assert.equal(calls,0);voice.stop()
})

test('Lite push-to-talk closes the mic on silence and never polls wakeword during playback',()=>{
  let calls=0,released=0;globalThis.voiceApi=()=>{calls++;throw Error('No wakeword in Lite')}
  const {voice}=make();voice.pushToTalk=true;voice.active=true;voice.mode='busy';voice.speaking=true
  voice.stream={getTracks:()=>[{stop(){released++}}]}
  voice.accept(new Float32Array(16000))
  assert.equal(calls,0)
  voice.speaking=false;voice.mode='command';voice.started=performance.now()-8100
  voice.accept(new Float32Array(1600))
  assert.equal(voice.active,false);assert.equal(voice.mode,'off');assert.equal(released,1);assert.equal(calls,0)
})

test('Auto keeps waiting for speech with a bounded pre-roll instead of timing out',()=>{
  let calls=0;globalThis.voiceApi=()=>{calls++;throw Error('Unexpected STT')}
  const {voice}=make();voice.active=true;voice.mode='follow';voice.live='auto';voice.started=performance.now()-70000
  for(let i=0;i<700;i++)voice.accept(new Float32Array(1600))
  assert.equal(voice.mode,'follow');assert.ok(voice.command.length<=16000);assert.equal(calls,0);voice.stop()
})

test('stop invalidates a pending TTS request before it can play',async()=>{
  const pending=deferred();let played=0
  globalThis.voiceRequest=()=>pending.promise
  const {voice}=make();voice.context={resume:async()=>{},decodeAudioData:async()=>({}),createBufferSource:()=>{played++;return {}}}
  const playback=voice.say('Texto de prueba');await new Promise(r=>setImmediate(r));voice.stop()
  pending.resolve(new Response(new Uint8Array([1,2])));await playback
  assert.equal(played,0);assert.equal(voice.speaking,false)
})

const smoothNoise=(length,seed)=>{
  let state=seed,last=0
  return Float32Array.from({length},()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;last=.96*last+.04*(state/2147483648-1);return last})
}
const rms=x=>Math.sqrt(x.reduce((sum,n)=>sum+n*n,0)/x.length)

test('echo cancellation refines an off-grid delay without deleting nearby independent speech',()=>{
  const ref=smoothNoise(96000,17),near=smoothNoise(16000,91),lag=-509
  const {voice}=make();voice.context={currentTime:5};voice.playbackAt=0;voice.speaking=true
  voice.reference={sampleRate:16000,getChannelData:()=>ref}
  const echo=Float32Array.from({length:16000},(_,i)=>.55*ref[64000+i+lag])
  assert.ok(rms(voice.clean(echo))<rms(echo)*.02,'known playback must be removed at sub-grid delay')
  const mixed=echo.map((x,i)=>x+near[i]*.65),clean=voice.clean(mixed)
  assert.ok(rms(clean.map((x,i)=>x-near[i]*.65))<rms(near)*.10,'near speech must remain after subtracting playback')
  assert.equal(voice.clean(near),near,'unrelated speech must pass through untouched')
  voice.stop()
})

test('concurrent enable and stop during audio resume cannot open a late microphone',async()=>{
  const pending=deferred(),original=Object.getOwnPropertyDescriptor(globalThis,'navigator');let requests=0
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:{mediaDevices:{getUserMedia:async()=>{requests++;throw Error('must not open')}}}})
  const {voice}=make();voice.audio=()=>pending.promise
  try{
    const first=voice.enable(),second=voice.enable();voice.stop();pending.resolve();await Promise.all([first,second])
    assert.equal(requests,0);assert.equal(voice.active,false)
  }finally{if(original)Object.defineProperty(globalThis,'navigator',original);else delete globalThis.navigator}
})

test('stop while microphone permission is pending releases the late stream',async()=>{
  const pending=deferred(),original=Object.getOwnPropertyDescriptor(globalThis,'navigator');let releases=0,requests=0
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:{mediaDevices:{getUserMedia:()=>{requests++;return pending.promise}}}})
  const {voice}=make();voice.audio=async()=>{}
  try{
    const first=voice.enable();await new Promise(r=>setImmediate(r));const second=voice.enable()
    voice.stop();pending.resolve({getTracks:()=>[{stop(){releases++}}]});await Promise.all([first,second])
    assert.equal(requests,1);assert.equal(releases,1);assert.equal(voice.active,false)
  }finally{if(original)Object.defineProperty(globalThis,'navigator',original);else delete globalThis.navigator}
})

test('wake inference from a prior playback cannot interrupt the next playback',async()=>{
  const pending=deferred();globalThis.voiceApi=()=>pending.promise
  const {voice}=make();voice.active=true;voice.speaking=true;voice.ring=Array(16000).fill(.1)
  const detection=voice.detect();voice.playbackEpoch++;voice.mode='busy'
  pending.resolve({detected:true,wake_end_ms:500});await detection
  assert.equal(voice.mode,'busy');assert.equal(voice.speaking,true);voice.stop()
})

test('louder readiness cue respects mute, suppresses its VAD echo and stops immediately',()=>{
  const nodes=[],gains=[]
  const {voice}=make()
  voice.context={sampleRate:48000,currentTime:0,destination:{},
    createBuffer:(_,length)=>{const data=new Float32Array(length);return {getChannelData:()=>data}},
    createBufferSource:()=>{const node={stopped:0,disconnected:0,connect(next){return next},start(){},stop(){this.stopped++},disconnect(){this.disconnected++}};nodes.push(node);return node},
    createGain:()=>{const node={gain:{value:1,setValueAtTime(value){this.value=value}},connect(){},disconnect(){}};gains.push(node);return node}
  }
  voice.active=true;voice.listen()
  const rendered=nodes[0].buffer.getChannelData(0)
  assert.ok(Math.max(...rendered)>.25,'the new signal must be clearly stronger than the old 0.06 peak')
  assert.ok(rendered.every(x=>Math.abs(x)<=.5),'the signal must leave mixing headroom')
  assert.equal(rendered[0],0);assert.equal(rendered.at(-1),0)
  voice.accept(new Float32Array(1600).fill(.3));assert.equal(voice.hasSpeech,false,'the cue must not trigger speech endpointing')
  voice.cueUntil=0;voice.accept(new Float32Array(1600).fill(.03));assert.equal(voice.hasSpeech,true,'speech after the cue must still be captured')
  const oldEnded=nodes[0].onended
  voice.alarm();assert.equal(nodes[0].stopped,1);assert.equal(nodes[0].disconnected,1)
  oldEnded();assert.equal(nodes[1].stopped,0,'old completion must not stop the replacement cue')
  voice.setVolume(0);assert.equal(gains.at(-1).gain.value,0,'master mute must apply to readiness and reminder sounds')
  voice.stop();assert.equal(nodes[1].stopped,1);assert.equal(nodes[1].disconnected,1)
  assert.equal(voice.active,false)
})
