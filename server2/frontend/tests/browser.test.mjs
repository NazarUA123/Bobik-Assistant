import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {readFile} from 'node:fs/promises'
import {resolve, extname} from 'node:path'
import {chromium} from 'playwright-core'

const config = {selected_provider:'nvidia', selection:'manual', routes:{}, providers:[{id:'nvidia',enabled:true,base_url:'https://integrate.api.nvidia.com/v1',model:'test/model',temperature:null,max_tokens:100,timeout:30,reasoning:'none',has_key:true,status:{state:'pending'}}]}
const voice = {settings:{tts_enabled:true,voice:'test',volume:1},stt:{available:true},tts:{available:true,voices:[]},wakeword:{running:false}}
const rows = [{id:'u',role:'user',content:'Stored question',status:'complete'},{id:'a',role:'assistant',content:'Stored answer',status:'complete'}]
const gate = () => {let resolve; const promise=new Promise(r=>resolve=r); return {promise,resolve}}

test('browser regression: history ownership, voice readiness, playback disposal and NVIDIA status', async t => {
  // Serve only the built files. Every API response below is a synthetic fixture; no proxy exists.
  const server=createServer(async(req,res)=>{try {const path=resolve('dist','.'+(req.url==='/'?'/index.html':req.url));if(!path.startsWith(resolve('dist')))throw new Error('Path');const content=await readFile(path);res.setHeader('Content-Type',({'.js':'text/javascript','.css':'text/css','.html':'text/html'})[extname(path)] || 'application/octet-stream');res.end(content)}catch {res.statusCode=404;res.end()}})
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
  const browser=await chromium.launch({executablePath:process.env.BOBIK_TEST_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
  const origin=`http://127.0.0.1:${server.address().port}`
  try {
    async function setup(options={}) {
      const page=await browser.newPage(); let sends=0, historyReads=0, voiceSaves=[], sampleUploads=[], voicePreviews=[]
      let calibration={positive:0,negative:0,minimum_per_class:20,training:{state:'idle'},candidate_ready:false}
      let currentVoice=structuredClone(options.voice || voice)
      await page.addInitScript(() => {
        window.audioStats={created:0,revoked:0,played:0,fail:false}
        URL.createObjectURL=()=>{window.audioStats.created++;return 'blob:mock-'+window.audioStats.created}
        URL.revokeObjectURL=()=>window.audioStats.revoked++
        window.Audio=class {pause(){} async play(){window.audioStats.played++;if(window.audioStats.fail)throw new Error('Playback blocked')}}
      })
      await page.route('**/*', async route => {
        const url=new URL(route.request().url())
        if(url.origin!==origin)return route.abort()
        if(!url.pathname.startsWith('/api/'))return route.continue()
        const path=url.pathname.slice(4); const method=route.request().method()
        let body
        if(path==='/calendar/google/status') body={configured:false,connected:false,authorizing:false,last_sync:null,error:null,event_count:0}
        else if(path==='/settings') body=config
        else if(path==='/voice/status'){if(options.voiceGate)await options.voiceGate.promise;body=currentVoice}
        else if(path==='/voice/settings'){
          const settings=route.request().postDataJSON();voiceSaves.push(settings)
          if(options.voiceSaveGate)await options.voiceSaveGate.promise
          if(options.voiceSaveError?.active)return route.fulfill({status:503,json:{detail:'Disco no disponible'}})
          body=currentVoice={...currentVoice,settings:{...currentVoice.settings,...settings}}
        }
        else if(path==='/voice/wakeword/calibration')body=calibration
        else if(path==='/voice/wakeword/samples'){sampleUploads.push({kind:url.searchParams.get('kind'),wav:route.request().postDataBuffer()});calibration={...calibration,[url.searchParams.get('kind')]:calibration[url.searchParams.get('kind')]+1};body=calibration}
        else if(path==='/chat/history' && !url.search)body=[{id:'one',title:'Conversation one',updated:''},{id:'two',title:'Conversation two',updated:''}]
        else if(path==='/chat/history'){historyReads++;if(options.historyGate)await options.historyGate.promise;body=rows}
        else if(path==='/chat' && method==='POST'){
          sends++
          const events=[{type:'start',request_id:'r',conversation_id:'one',message_id:'a',model:'test',provider:'nvidia'},{type:'delta',request_id:'r',conversation_id:'one',message_id:'a',text:'Synthetic answer'},{type:'done',request_id:'r',conversation_id:'one',message_id:'a'}]
          return route.fulfill({contentType:'text/event-stream',body:events.map(e=>'data: '+JSON.stringify(e)+'\n\n').join('')})
        }
        else if(path==='/audio/tts'){if(options.ttsGate)await options.ttsGate.promise;return route.fulfill({contentType:'application/octet-stream',body:'synthetic fixture'})}
        else if(path==='/audio/tts/preview'){voicePreviews.push(route.request().postDataJSON());return route.fulfill({contentType:'application/octet-stream',body:'synthetic preview'})}
        else if(path==='/settings/provider/models')body={state:'pending',models:[{id:'test/model',available:true}]}
        else throw new Error('Unexpected mocked API '+path)
        return route.fulfill({json:body})
      })
      await page.goto(origin)
      await page.getByRole('textbox',{name:'Mensaje para BOBIK'}).waitFor()
      return {page,sends:()=>sends,historyReads:()=>historyReads,voiceSaves:()=>voiceSaves,sampleUploads:()=>sampleUploads,voicePreviews:()=>voicePreviews}
    }
    await t.test('voice controls wait for status, including settings',async()=>{
      const ready=gate();const {page}=await setup({voiceGate:ready})
      assert.equal(await page.getByRole('button',{name:'Activar voz',exact:true}).isDisabled(),true)
      assert.equal(await page.getByRole('button',{name:'Grabar voz',exact:true}).isDisabled(),true)
      await page.getByRole('button',{name:'Ajustes',exact:true}).click()
      assert.equal(await page.getByRole('button',{name:'Guardar voz',exact:true}).isDisabled(),true)
      ready.resolve();await page.getByRole('button',{name:'Guardar voz',exact:true}).isEnabled()
      await page.close()
    })
    await t.test('sending waits for selected history and end-of-stream recovery',async()=>{
      const history=gate();const x=await setup({historyGate:history});const {page}=x
      await page.getByRole('button',{name:'Conversation one',exact:true}).click()
      await page.getByRole('textbox',{name:'Mensaje para BOBIK'}).fill('Do not send during history load')
      await page.getByRole('textbox',{name:'Mensaje para BOBIK'}).press('Enter')
      assert.equal(x.sends(),0)
      history.resolve();await page.getByText('Stored answer',{exact:true}).waitFor()
      await page.close()
      const recovery=gate();const y=await setup({historyGate:recovery})
      await y.page.getByRole('textbox',{name:'Mensaje para BOBIK'}).fill('Synthetic question')
      await y.page.getByRole('button',{name:'Enviar mensaje',exact:true}).click()
      await y.page.getByText('Synthetic answer',{exact:true}).waitFor()
      assert.equal(await y.page.getByRole('button',{name:'Nueva conversación',exact:true}).isDisabled(),true)
      await y.page.getByRole('textbox',{name:'Mensaje para BOBIK'}).fill('Second attempt')
      await y.page.getByRole('textbox',{name:'Mensaje para BOBIK'}).press('Enter')
      assert.equal(y.sends(),1)
      recovery.resolve();await y.page.getByText('Stored answer',{exact:true}).waitFor()
      await y.page.getByRole('button',{name:'Enviar mensaje',exact:true}).waitFor()
      await y.page.close()
    })
    await t.test('disabled voice cancels pending speech; failed play releases its URL',async()=>{
      const audio=gate();const x=await setup({ttsGate:audio});const {page}=x
      await page.getByRole('button',{name:'Conversation one',exact:true}).click();await page.getByText('Stored answer',{exact:true}).waitFor()
      await page.getByRole('button',{name:'Leer respuesta',exact:true}).click()
      await page.getByRole('button',{name:'Desactivar voz',exact:true}).click()
      audio.resolve();await page.getByRole('button',{name:'Activar voz',exact:true}).waitFor()
      assert.equal(await page.evaluate(()=>window.audioStats.played),0)
      await page.getByRole('button',{name:'Activar voz',exact:true}).click()
      await page.getByRole('button',{name:'Desactivar voz',exact:true}).waitFor()
      await page.evaluate(()=>window.audioStats.fail=true)
      await page.getByRole('button',{name:'Leer respuesta',exact:true}).click()
      await page.getByRole('alert').waitFor()
      assert.deepEqual(await page.evaluate(()=>[window.audioStats.created,window.audioStats.revoked]),[1,1])
      await page.close()
    })
    await t.test('public NVIDIA discovery remains pending',async()=>{
      const {page}=await setup();await page.getByRole('button',{name:'Ajustes',exact:true}).click()
      await page.getByRole('button',{name:'Comprobar y listar',exact:true}).click()
      await page.getByText('Catálogo disponible. Clave pendiente de validar con una respuesta.',{exact:true}).waitFor()
      assert.equal(await page.getByText('Conexión válida',{exact:true}).count(),0)
      assert.equal(await page.getByRole('link',{name:'build.nvidia.com'}).getAttribute('href'),'https://build.nvidia.com')
      await page.close()
    })
    await t.test('wake calibration opens microphone only on request and uploads mono PCM16 at 16 kHz',async()=>{
      const x=await setup();const {page}=x
      await page.evaluate(()=>{
        window.captureStats={opened:0,stopped:0,closed:0}
        const node=()=>({connect(){},disconnect(){}})
        navigator.mediaDevices.getUserMedia=async()=>{window.captureStats.opened++;return {getTracks:()=>[{stop(){window.captureStats.stopped++}}]}}
        window.AudioContext=class {
          sampleRate=48000
          resume(){return Promise.resolve()}
          close(){window.captureStats.closed++;return Promise.resolve()}
          createMediaStreamSource(){return node()}
          createGain(){return {...node(),gain:{value:1}}}
          createScriptProcessor(){const processor={...node(),onaudioprocess:null};setTimeout(()=>processor.onaudioprocess?.({inputBuffer:{getChannelData:()=>new Float32Array(48000).fill(0.25)}}),10);return processor}
        }
      })
      await page.getByRole('button',{name:'Ajustes',exact:true}).click()
      const record=page.getByRole('button',{name:'Grabar muestra con BOBIK',exact:true})
      await record.waitFor()
      assert.equal(await page.evaluate(()=>window.captureStats.opened),0)
      assert.equal(await page.getByRole('button',{name:'Entrenar candidato local',exact:true}).isDisabled(),true)
      await record.click()
      await page.waitForFunction(()=>window.captureStats.opened===1)
      await page.getByRole('button',{name:'Detener y guardar BOBIK',exact:true}).click()
      await page.getByText('Muestra guardada en este PC. Puedes grabar la siguiente.',{exact:true}).waitFor()
      const sample=x.sampleUploads()[0]
      assert.equal(sample.kind,'positive')
      assert.equal(sample.wav.toString('ascii',0,4),'RIFF')
      assert.equal(sample.wav.readUInt16LE(20),1)
      assert.equal(sample.wav.readUInt16LE(22),1)
      assert.equal(sample.wav.readUInt32LE(24),16000)
      assert.equal(sample.wav.readUInt16LE(34),16)
      assert.equal(sample.wav.length,32044)
      assert.deepEqual(await page.evaluate(()=>window.captureStats),{opened:1,stopped:1,closed:1})
      await record.click()
      await page.getByRole('button',{name:'Cancelar grabación',exact:true}).click()
      assert.equal(x.sampleUploads().length,1)
      assert.deepEqual(await page.evaluate(()=>window.captureStats),{opened:2,stopped:2,closed:2})
      await record.click()
      await page.getByRole('button',{name:'Nueva conversación',exact:true}).click()
      assert.deepEqual(await page.evaluate(()=>window.captureStats),{opened:3,stopped:3,closed:3})
      assert.equal(x.sampleUploads().length,1)
      await page.close()
    })
    await t.test('installed voice selection shows quality and locale and saves only on request',async()=>{
      const fixture={...voice,settings:{...voice.settings,voice:'es_ES-sharvard-medium',speaker_id:1},tts:{available:true,voices:['es_ES-sharvard-medium','es_AR-daniela-high'],voice_speakers:{'es_ES-sharvard-medium':[{id:0,name:'M'},{id:1,name:'F'}]}}}
      const x=await setup({voice:fixture});const {page}=x
      await page.getByRole('button',{name:'Ajustes',exact:true}).click()
      const selector=page.getByRole('combobox',{name:'Voz española',exact:true})
      assert.equal(await selector.inputValue(),'es_ES-sharvard-medium')
      const options=await selector.locator('option').allTextContents()
      assert.match(options[1],/es_ES-sharvard-medium · es-ES · Calidad Media \(MEDIUM\)/)
      assert.match(options[2],/es_AR-daniela-high · es-AR · Calidad Alta \(HIGH\)/)
      assert.equal(await page.getByRole('combobox',{name:'Hablante español',exact:true}).inputValue(),'1')
      await selector.selectOption('es_AR-daniela-high')
      assert.equal(await page.getByRole('combobox',{name:'Hablante español',exact:true}).count(),0)
      assert.equal(x.voiceSaves().length,0)
      await page.getByRole('button',{name:'Guardar voz',exact:true}).click()
      await page.getByText('Preferencias de voz guardadas',{exact:true}).waitFor()
      assert.equal(x.voiceSaves()[0].voice,'es_AR-daniela-high')
      assert.equal(x.voiceSaves()[0].speaker_id,null)
      await selector.selectOption('es_ES-sharvard-medium')
      await page.getByRole('combobox',{name:'Hablante español',exact:true}).selectOption('1')
      await page.getByRole('button',{name:'Guardar voz',exact:true}).click()
      await page.waitForFunction(() => document.querySelector('[role="alert"]') === null)
      assert.equal(x.voiceSaves()[1].speaker_id,1)
      await page.close()
      const empty=await setup({voice:{...voice,settings:{...voice.settings,voice:''}}})
      await empty.page.getByRole('button',{name:'Ajustes',exact:true}).click()
      assert.equal(await empty.page.getByRole('combobox',{name:'Voz española',exact:true}).isDisabled(),true)
      assert.equal(await empty.page.getByRole('option',{name:'No hay voces españolas instaladas',exact:true}).count(),1)
      await empty.page.close()
    })
    await t.test('Ukrainian voice and speaker save independently with local pending, success and failure feedback',async()=>{
      const pending=gate(),failure={active:true}
      const fixture={...voice,settings:{...voice.settings,voice:'es_ES-sharvard-medium',speaker_id:1,language:'auto',ukrainian_voice:'uk_UA-ukrainian_tts-medium',ukrainian_speaker_id:2},tts:{available:true,voices:['es_ES-sharvard-medium','uk_UA-ukrainian_tts-medium','uk_UA-tetiana-high','uk_UA-mykyta-high','uk_UA-lada-medium'],voice_speakers:{'es_ES-sharvard-medium':[{id:0,name:'M'},{id:1,name:'F'}],'uk_UA-ukrainian_tts-medium':[{id:0,name:'lada'},{id:1,name:'mykyta'},{id:2,name:'tetiana'}]}}}
      const x=await setup({voice:fixture,voiceSaveGate:pending,voiceSaveError:failure});const {page}=x
      await page.getByRole('button',{name:'Ajustes',exact:true}).click()
      const ukrainian=page.getByRole('combobox',{name:'Voz ucraniana',exact:true})
      const speaker=page.getByRole('combobox',{name:'Hablante ucraniano',exact:true})
      const save=page.getByRole('button',{name:'Guardar voz',exact:true})
      const status=page.locator('#voice-save-status')
      assert.equal(await ukrainian.inputValue(),'uk_UA-ukrainian_tts-medium')
      assert.equal(await speaker.inputValue(),'2')
      assert.equal(await ukrainian.locator('option').count(),4)
      assert.ok((await ukrainian.locator('option').evaluateAll(options=>options.map(o=>o.value))).every(id=>id.startsWith('uk_UA-')))
      assert.match(await ukrainian.locator('option[value="uk_UA-tetiana-high"]').textContent(),/Tetiana · Calidad Alta/)
      await speaker.selectOption('1')
      await ukrainian.selectOption('uk_UA-tetiana-high')
      assert.equal(await speaker.inputValue(),'')
      assert.equal(await speaker.isDisabled(),true)
      assert.equal(await page.getByRole('combobox',{name:'Voz española',exact:true}).inputValue(),'es_ES-sharvard-medium')
      assert.equal(await page.getByRole('combobox',{name:'Hablante español',exact:true}).inputValue(),'1')
      assert.match(await status.textContent(),/Cambios sin guardar/)
      assert.equal(x.voiceSaves().length,0)
      assert.equal(await page.getByRole('button',{name:'Probar ucraniano guardado',exact:true}).isDisabled(),true)
      await save.click()
      await page.getByText('Guardando preferencias de voz…',{exact:true}).waitFor()
      assert.equal(await page.getByRole('button',{name:'Guardando voz…',exact:true}).first().isDisabled(),true)
      assert.equal(await ukrainian.isDisabled(),true)
      pending.resolve()
      await page.getByRole('alert').filter({hasText:'No se pudo guardar la voz'}).waitFor()
      assert.match(await status.textContent(),/cambios siguen sin guardar/)
      assert.equal(await page.getByText('Preferencias de voz guardadas',{exact:true}).count(),0)
      failure.active=false
      await save.click()
      await page.getByText('Preferencias de voz guardadas',{exact:true}).waitFor()
      assert.equal(x.voiceSaves().length,2)
      assert.equal(x.voiceSaves()[1].voice,'es_ES-sharvard-medium')
      assert.equal(x.voiceSaves()[1].speaker_id,1)
      assert.equal(x.voiceSaves()[1].ukrainian_voice,'uk_UA-tetiana-high')
      assert.equal(x.voiceSaves()[1].ukrainian_speaker_id,null)
      assert.equal(x.voiceSaves()[1].language,'auto')
      const previewed=page.waitForRequest(r=>r.url().endsWith('/api/audio/tts/preview'))
      await page.getByRole('button',{name:'Probar ucraniano guardado',exact:true}).click()
      await previewed
      assert.equal(x.voicePreviews()[0].language,'uk')
      assert.match(x.voicePreviews()[0].text,/Привіт/)
      const spanishPreviewed=page.waitForRequest(r=>r.url().endsWith('/api/audio/tts/preview'))
      await page.getByRole('button',{name:'Probar español guardado',exact:true}).click()
      await spanishPreviewed
      assert.equal(x.voicePreviews()[1].language,'es')
      assert.equal(x.voiceSaves().length,2,'preview does not save or change the language')
      await ukrainian.selectOption('uk_UA-ukrainian_tts-medium')
      await speaker.selectOption('0')
      await page.getByRole('button',{name:'Guardar voz y activación',exact:true}).click()
      await page.getByText('Preferencias de voz guardadas',{exact:true}).waitFor()
      assert.equal(x.voiceSaves()[2].ukrainian_speaker_id,0)
      await page.setViewportSize({width:390,height:844})
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
      await page.close()
    })
    await t.test('legacy Ukrainian voice and speaker survive changing the Spanish voice',async()=>{
      const fixture={...voice,settings:{...voice.settings,voice:'uk_UA-ukrainian_tts-medium',speaker_id:2,ukrainian_voice:null,ukrainian_speaker_id:null},tts:{available:true,voices:['es_ES-sharvard-medium','uk_UA-ukrainian_tts-medium'],voice_speakers:{'uk_UA-ukrainian_tts-medium':[{id:0,name:'lada'},{id:1,name:'mykyta'},{id:2,name:'tetiana'}]}}}
      const x=await setup({voice:fixture});const {page}=x
      await page.getByRole('button',{name:'Ajustes',exact:true}).click()
      assert.match(await page.locator('#voice-save-status').textContent(),/No hay cambios sin guardar/)
      await page.getByRole('combobox',{name:'Voz española',exact:true}).selectOption('es_ES-sharvard-medium')
      assert.equal(await page.getByRole('combobox',{name:'Hablante ucraniano',exact:true}).inputValue(),'2')
      await page.getByRole('button',{name:'Guardar voz',exact:true}).click()
      await page.getByText('Preferencias de voz guardadas',{exact:true}).waitFor()
      assert.equal(x.voiceSaves()[0].ukrainian_voice,'uk_UA-ukrainian_tts-medium')
      assert.equal(x.voiceSaves()[0].ukrainian_speaker_id,2)
      await page.close()
    })
  } finally {await browser.close();await new Promise(resolve=>server.close(resolve))}
})
