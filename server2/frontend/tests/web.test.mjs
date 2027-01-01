import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {readFile,mkdir} from 'node:fs/promises'
import {resolve,extname} from 'node:path'
import {chromium} from 'playwright-core'

test('LAN interface: pairing, keyboard, action execution, recipe steps, agenda and responsive focus',async()=>{
  const server=createServer(async(req,res)=>{try{const name=req.url==='/app'?'/index.html':req.url;const file=resolve('dist','.'+name);if(!file.startsWith(resolve('dist')))throw Error();res.setHeader('Content-Type',({'.js':'text/javascript','.css':'text/css','.html':'text/html'})[extname(file)]||'application/octet-stream');res.end(await readFile(file))}catch{res.statusCode=404;res.end()}})
  await new Promise(r=>server.listen(0,'127.0.0.1',r))
  const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
  const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[]
  const state={shopping:[],recipes:[{id:'r',title:'Receta de prueba',servings:2,ingredients:['Agua','Sal'],steps:['Primer paso','Segundo paso']}],agenda:[]}
  let authenticated=false,contexts=[],mutations=[],releaseHistory,historyStarted
  page.on('pageerror',e=>errors.push(e.message))
  try{
    await page.addInitScript(()=>{
      window.microphoneStops=0
      navigator.mediaDevices.getUserMedia=async()=>({getTracks:()=>[{stop(){window.microphoneStops++}}]})
      const Context=window.AudioContext
      window.AudioContext=class extends Context {
        createMediaStreamSource(){return {connect(){},disconnect(){}}}
        createScriptProcessor(){
          const processor={connect(node){return node},disconnect(){},onaudioprocess:null}
          window.feedVoice=()=>processor.onaudioprocess?.({inputBuffer:{sampleRate:48000,getChannelData:()=>new Float32Array(48000)}})
          return processor
        }
      }
    })
    await page.route('**/api/**',async route=>{
      const url=new URL(route.request().url()),path=url.pathname
      let result={}
      if(path==='/api/web/session'&&!authenticated)return route.fulfill({status:401,contentType:'application/json',body:'{}'})
      if(path==='/api/web/pair')authenticated=true
      else if(path==='/api/web/state')result=state
      else if(path==='/api/chat/history'){
        if(url.searchParams.has('conversation_id')){
          if(releaseHistory){historyStarted?.();await new Promise(r=>releaseHistory.resolve=r)}
          result=[{role:'assistant',content:'Respuesta guardada tardía'}]
        }else result=[{id:'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',title:'Otra conversación'}]
      }
      else if(path==='/api/assistant/command'){
        const {text}=route.request().postDataJSON()
        result=text.includes('paso')?{handled:true,reply:'',action:{type:'recipe_step',direction:'repeat',index:2}}:{handled:true,reply:'Panel cerrado.',action:{type:'navigate',destination:'home'}}
      }else if(path==='/api/assistant/context'){contexts.push(route.request().postDataJSON());result={conversation_id:'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'}}
      else if(path==='/api/web/action'){
        const a=route.request().postDataJSON();mutations.push(a)
        if(a.type==='shopping_add')state.shopping.push({id:'x',name:a.items[0],completed:false})
        if(a.type==='schedule_dismiss'){const item=state.agenda.find(x=>x.id===a.id);if(item)item.dismissed=true}
        result={state,reply:'Guardado'}
      }else if(path==='/api/voice/wakeword/detect')return route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Detector de prueba no disponible'})})
      else if(path==='/api/audio/tts')return route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Voz de prueba no disponible'})})
      return route.fulfill({contentType:'application/json',body:JSON.stringify(result)})
    })
    await page.goto(`http://127.0.0.1:${server.address().port}/app`)
    await page.getByLabel('Código de ocho cifras').fill('12345678');await page.getByRole('button',{name:'Conectar con BOBIK'}).click()
    await page.getByRole('heading',{name:'Tu compañero de cada día'}).waitFor()
    const handsFree=page.getByRole('button',{name:'Manos libres · F4',exact:true})
    await page.keyboard.press('F4');await page.waitForFunction(()=>document.querySelector('[aria-pressed="true"]'))
    await page.waitForFunction(()=>{window.feedVoice?.();return document.querySelector('[role="alert"]')?.textContent.includes('Activación BOBIK')})
    assert.equal(await handsFree.getAttribute('aria-pressed'),'false','internal detector failure must clear the hands-free toggle')
    assert.equal(await page.locator('.voice-status i.active').count(),0,'internal detector failure must clear the active microphone indicator')
    assert.equal(await page.evaluate(()=>window.microphoneStops),1)
    await handsFree.click();await page.waitForFunction(()=>document.querySelector('[aria-pressed="true"]'))
    await page.keyboard.press('F8');assert.equal(await handsFree.getAttribute('aria-pressed'),'false')
    await page.keyboard.press('F1');await page.getByRole('heading',{name:'Teclado y voz',exact:true}).waitFor()
    assert.equal(await page.evaluate(()=>document.activeElement?.tagName),'H1')
    await page.keyboard.press('Alt+7');await page.getByRole('heading',{name:'Ajustes',exact:true}).waitFor()
    await page.getByLabel('Leer respuestas en voz alta').uncheck()
    await page.keyboard.press('Alt+4');await page.getByRole('heading',{name:'Tu cocina'}).waitFor()
    await page.getByRole('button',{name:'Receta de prueba'}).click();await page.getByText(/Agua/).waitFor()
    await page.getByRole('button',{name:'Siguiente paso',exact:true}).click();await page.getByRole('heading',{name:'Segundo paso'}).waitFor()
    assert.equal(contexts.at(-1).reply,'Paso 2. Segundo paso')
    await page.keyboard.press('F9');await page.getByRole('heading',{name:'No molestar',exact:true}).waitFor();await page.keyboard.press('F2');assert.equal(await page.getByRole('heading',{name:'No molestar',exact:true}).count(),1);await page.keyboard.press('F9');await page.keyboard.press('Escape');await page.getByRole('heading',{name:'Tu compañero de cada día'}).waitFor()
    await page.keyboard.press('Alt+6');await page.getByLabel('Producto',{exact:true}).fill('Leche');await page.getByRole('button',{name:'Añadir producto',exact:true}).click()
    await page.getByText('Leche',{exact:true}).waitFor();assert.equal(mutations.at(-1).type,'shopping_add')
    await page.keyboard.press('F3');assert.equal(await page.getByLabel('Mensaje para BOBIK').evaluate(el=>el===document.activeElement),true)
    await page.getByLabel('Mensaje para BOBIK').fill('inicio');await page.getByRole('button',{name:'Enviar',exact:true}).click()
    await page.getByRole('heading',{name:'Tu compañero de cada día'}).waitFor();await page.getByRole('button',{name:'Enviar',exact:true}).isDisabled()
    await page.keyboard.press('Alt+2');await page.getByText('Conversaciones guardadas',{exact:true}).click()
    releaseHistory={};const started=new Promise(r=>historyStarted=r)
    await page.getByRole('button',{name:'Otra conversación',exact:true}).click();await started
    const count=contexts.length
    await page.getByLabel('Mensaje para BOBIK').fill('Esperar historial');await page.getByRole('button',{name:'Enviar',exact:true}).click()
    assert.equal(contexts.length,count,'cannot send into old conversation during history load')
    await page.keyboard.press('Escape');releaseHistory.resolve();releaseHistory=null
    await page.getByRole('heading',{name:'Tu compañero de cada día'}).waitFor()
    state.agenda.push({id:'notice',kind:'timer',title:'Aviso de prueba',due_at_ms:Date.now()-1000,dismissed:false})
    const alarm=page.getByRole('alertdialog',{name:'Avisos vencidos'});await alarm.waitFor({timeout:8000})
    assert.equal(await alarm.getByRole('button',{name:'Detener aviso'}).evaluate(el=>el===document.activeElement),true)
    await page.keyboard.press('Tab');assert.equal(await alarm.getByRole('button',{name:'Detener aviso'}).evaluate(el=>el===document.activeElement),true)
    await page.keyboard.press('Escape');await alarm.waitFor({state:'hidden'})
    assert.equal(mutations.at(-1).type,'schedule_dismiss')
    await page.keyboard.press('Tab');assert.ok(await page.evaluate(()=>getComputedStyle(document.activeElement).outlineStyle)!=='none')
    await mkdir('../data/browser-check',{recursive:true});await page.screenshot({path:'../data/browser-check/web-lan-desktop.png',fullPage:true})
    await page.setViewportSize({width:390,height:844});await page.screenshot({path:'../data/browser-check/web-lan-small.png',fullPage:true})
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
    assert.deepEqual(errors,[])
  }finally{await browser.close();await new Promise(r=>server.close(r))}
})
