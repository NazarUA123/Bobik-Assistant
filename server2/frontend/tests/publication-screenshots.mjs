// Current UI, clean demonstration API fixtures. Never contacts the real backend.
// Run from server2/frontend while Vite is available on localhost:3000.
import assert from 'node:assert/strict'
import {mkdir, writeFile} from 'node:fs/promises'
import path from 'node:path'
import {chromium} from 'playwright-core'

const out = path.resolve('../../docs/media/screenshots')
await mkdir(out, {recursive:true})
const browser = await chromium.launch({executablePath:process.env.BOBIK_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
const context = await browser.newContext({viewport:{width:1920,height:1080},deviceScaleFactor:2,reducedMotion:'reduce'})
const errors = [], forbidden = [], requests = []
const voices = ['es_ES-davefx-medium','uk_UA-tetiana-high','uk_UA-mykyta-high','uk_UA-lada-medium','uk_UA-ukrainian_tts-medium']
const provider = {id:'ollama',enabled:true,base_url:'http://localhost:11434',model:'',temperature:null,max_tokens:2048,timeout:120,reasoning:'none',has_key:false,status:{state:'not_configured'}}
const voice = {settings:{tts_enabled:true,language:'auto',voice:'es_ES-davefx-medium',speaker_id:null,ukrainian_voice:'uk_UA-tetiana-high',ukrainian_speaker_id:null,speed:1,volume:.85,wake_engine:'whisper',wake_model:'auto',sensitivity:.65},stt:{available:true},tts:{available:true,voices,voice_speakers:{}},wakeword:{running:false,state:'idle',validation:'not_tested'}}
const fixtures = {
 '/api/settings':{selected_provider:'ollama',selection:'manual',routes:{},providers:[provider]},
 '/api/voice/status':voice,
 '/api/chat/history':[],
 '/api/web/session':{paired:true},
 '/api/web/state':{shopping:[],recipes:[],agenda:[]},
 '/api/calendar/google/status':{configured:false,connected:false,events:[]},
 '/api/calendar/google/events':{configured:false,connected:false,events:[]},
 '/api/voice/wakeword/calibration':{positive:0,negative:0,minimum_per_class:20,training:{state:'idle'},candidate_ready:false},
}
await context.route('**/api/**',async route => {
 const request=route.request(), key=new URL(request.url()).pathname
 requests.push({path:key,method:request.method()})
 if(request.method()!=='GET') {forbidden.push(key); return route.fulfill({status:405,json:{detail:'Demonstration capture is read-only'}})}
 await route.fulfill({json:fixtures[key] || {}})
})
await context.addInitScript(() => {
 HTMLMediaElement.prototype.play=async function(){throw Error('Audio disabled during publication capture')}
 if(navigator.mediaDevices) navigator.mediaDevices.getUserMedia=async () => {throw Error('Microphone disabled during publication capture')}
})
const page=await context.newPage()
page.on('pageerror',error=>errors.push(error.message))
const badge=async () => page.evaluate(() => {
 const label=document.createElement('div'); label.id='capture-demo-label'; label.textContent='DEMOSTRACIÓN · INTERFAZ ACTUAL';
 label.style.cssText='position:fixed;top:18px;left:50%;transform:translateX(-50%);z-index:9999;padding:7px 13px;border:1px solid #465b6b;border-radius:20px;background:#142331;color:#c3d6e4;font:11px system-ui;letter-spacing:1.4px;pointer-events:none';document.body.append(label)
})
try {
 await page.goto('http://localhost:3000/app')
 await page.getByRole('heading',{name:'Tu compañero de cada día',exact:true}).waitFor()
 await badge()
 await page.frameLocator('iframe[title="Gato original de BOBIK"]').locator('canvas').waitFor()
 await page.waitForTimeout(900)
 await page.screenshot({path:path.join(out,'01-web-inicio-demo.png')})
 await page.getByRole('button',{name:'Ayuda · F1',exact:true}).click()
 await page.getByRole('heading',{name:'Teclado y voz',exact:true}).waitFor()
 await page.screenshot({path:path.join(out,'02-web-ayuda-demo.png')})
 await page.keyboard.press('F9')
 await page.getByRole('heading',{name:'No molestar',exact:true}).waitFor()
 await page.waitForTimeout(900)
 await page.screenshot({path:path.join(out,'03-no-molestar-demo.png')})
 await page.goto('http://localhost:3000')
 await page.getByRole('heading',{name:'¿Qué hacemos hoy?',exact:true}).waitFor()
 await page.getByRole('button',{name:'Ajustes',exact:true}).click()
 const section=page.getByRole('heading',{name:'Voz local · Español y ucraniano',exact:true}).locator('..').locator('..')
 await section.waitFor()
 await page.setViewportSize({width:1920,height:1500})
 await section.scrollIntoViewIfNeeded()
 await page.evaluate(() => {
   const heading=[...document.querySelectorAll('h2')].find(x=>x.textContent==='Voz local · Español y ucraniano');
   const panel=heading.closest('section');
   const label=document.createElement('p');label.textContent='DEMOSTRACIÓN · INTERFAZ ACTUAL · PREFERENCIAS DE EJEMPLO';label.style.cssText='font:10px system-ui;letter-spacing:1.3px;color:#9bb7cd;margin:0 0 18px';heading.before(label);
 })
 await page.getByRole('combobox',{name:'Voz ucraniana',exact:true}).locator('option[value="uk_UA-tetiana-high"]').waitFor({state:'attached'})
 // Crop at the end of the voice save controls; excludes provider, pairing and calibration panels.
 await section.evaluate(element=>{element.scrollIntoView({block:'start'});element.parentElement.scrollTop-=12})
 const first=await section.boundingBox(), end=await page.locator('#voice-save-status').locator('..').boundingBox()
 assert(first&&end)
 await page.screenshot({path:path.join(out,'04-voces-bilingues-demo.png'),clip:{x:first.x,y:first.y,width:first.width,height:end.y+end.height+8-first.y}})
 assert.deepEqual(errors,[])
 assert.deepEqual(forbidden,[])
 const report={captured_at:new Date().toISOString(),source:'server2/frontend current source via localhost:3000',mode:'demonstration: every API response intercepted with clean fixtures',viewport:'1920x1080 CSS px; voices cropped from 1920x1500',device_scale_factor:2,real_backend_contacted:false,microphone_opened:false,audio_generated:false,settings_saved:false,errors,requests}
 await writeFile(path.join(out,'capture-report.json'),JSON.stringify(report,null,2)+'\n')
 console.log(JSON.stringify({passed:true,output:out,files:4,errors},null,2))
} finally {await browser.close()}
