import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {readFile} from 'node:fs/promises'
import {resolve, extname} from 'node:path'
import {chromium} from 'playwright-core'

const disconnected = {configured:false, connected:false, authorizing:false, last_sync:null, error:null, event_count:0, events:[]}
const event = {id:'day', title:'Día completo', start:'2030-01-01', end:'2030-01-02', all_day:true, location:'Móstoles', html_link:'https://calendar.google.com/calendar/event?eid=fixture'}
const connected = {...disconnected, configured:true, connected:true, last_sync:1893456000, event_count:1, events:[event]}
const config = {selected_provider:'ollama', selection:'manual', routes:{}, providers:[{id:'ollama',enabled:true,base_url:'http://127.0.0.1:11434',model:'fixture',temperature:null,max_tokens:100,timeout:30,reasoning:'none'}]}
const voice = {settings:{tts_enabled:false,voice:'',volume:1},stt:{available:false},tts:{available:false,voices:[]},wakeword:{running:false}}

test('Google Calendar and unavailable weather use mocked APIs in the real browser', async t => {
  const server=createServer(async(req,res)=>{
    try {
      const pathname=new URL(req.url,'http://localhost').pathname
      const file=resolve('dist','.'+(['/', '/app'].includes(pathname)?'/index.html':pathname))
      if(!file.startsWith(resolve('dist')+'/') && !file.startsWith(resolve('dist')+'\\'))throw Error('Path')
      res.setHeader('Content-Type',({'.js':'text/javascript','.css':'text/css','.html':'text/html'})[extname(file)]||'application/octet-stream')
      res.end(await readFile(file))
    } catch {res.statusCode=404;res.end()}
  })
  await new Promise(r=>server.listen(0,'127.0.0.1',r))
  const browser=await chromium.launch({executablePath:process.env.BOBIK_TEST_CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
  const origin=`http://127.0.0.1:${server.address().port}`
  try {
    async function setup({admin=false, calendar=disconnected, clock=false, respond}={}) {
      const context=await browser.newContext({timezoneId:'America/Los_Angeles'})
      const page=await context.newPage(), requests=[], errors=[]
      let current=structuredClone(calendar)
      page.on('pageerror',error=>errors.push(error.message))
      if(clock)await page.clock.install()
      await page.route('**/*',async route=>{
        const url=new URL(route.request().url()), path=url.pathname
        if(url.origin!==origin)return route.abort()
        if(!path.startsWith('/api/'))return route.continue()
        const request={path,method:route.request().method(),body:route.request().postDataJSON()}
        requests.push(request)
        const custom=await respond?.(request,{get:()=>current,set:value=>current=value})
        if(custom)return route.fulfill(custom)
        let body
        if(['/api/calendar/google/status','/api/calendar/google/events'].includes(path))body=current
        else if(path==='/api/settings')body=config
        else if(path==='/api/voice/status')body=voice
        else if(path==='/api/voice/wakeword/calibration')body={positive:0,negative:0,minimum_per_class:20,training:{state:'idle'},candidate_ready:false}
        else if(path==='/api/web/session')body={}
        else if(path==='/api/web/state')body={recipes:[],shopping:[],agenda:[]}
        else if(path==='/api/chat/history')body=[]
        else if(path==='/api/assistant/context')body={conversation_id:'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'}
        else return route.fulfill({status:500,json:{detail:'Unexpected mocked API '+path}})
        return route.fulfill({json:body})
      })
      await page.goto(origin+(admin?'/':'/app'))
      await page.getByRole(admin?'textbox':'heading',{name:admin?'Mensaje para BOBIK':'Tu compañero de cada día',exact:true}).waitFor()
      const agenda=async()=>{await page.keyboard.press('Alt+5');await page.getByRole('heading',{name:'Tus avisos',exact:true}).waitFor();await page.getByRole('region',{name:'Google Calendar',exact:true}).waitFor()}
      const panel=page.getByRole('region',{name:'Google Calendar',exact:true})
      return {page,panel,agenda,requests,errors,setCalendar:value=>current=value,close:async()=>{assert.deepEqual(errors,[]);await context.close()}}
    }

    await t.test('unconfigured Calendar explains server setup and keeps local agenda available',async()=>{
      const x=await setup();await x.agenda()
      await x.panel.getByText('Google Calendar aún no está configurado.',{exact:true}).waitFor()
      assert.match(await x.panel.innerText(),/localhost:3000 → Ajustes → Google Calendar/)
      assert.equal(await x.panel.getByRole('button',{name:'Conectar cuenta de Google',exact:true}).count(),0)
      await x.page.getByText('No tienes avisos en la web.',{exact:true}).waitFor()
      assert.ok(x.requests.some(r=>r.path==='/api/calendar/google/events'))
      await x.close()
    })

    await t.test('admin imports desktop JSON, connects and polls until authorization is confirmed',async()=>{
      const oauth=JSON.stringify({installed:{client_id:'synthetic.apps.googleusercontent.com',client_secret:'synthetic-fixture',redirect_uris:['http://localhost']}})
      let authorized=false
      const x=await setup({admin:true,clock:true,respond:({path,body,method},state)=>{
        if(path==='/api/calendar/google/config') {assert.equal(method,'PUT');assert.deepEqual(body,{client_json:oauth});state.set({...disconnected,configured:true});return {json:state.get()}}
        if(path==='/api/calendar/google/connect') {assert.equal(method,'POST');state.set({...state.get(),authorizing:true});return {json:{authorization_url:'https://accounts.google.com/o/oauth2/v2/auth?state=fixture'}}}
        if(path==='/api/calendar/google/status'&&authorized)return {json:connected}
      }})
      await x.page.getByRole('button',{name:'Ajustes',exact:true}).click()
      await x.panel.getByText('Google Calendar aún no está configurado.',{exact:true}).waitFor()
      assert.equal(await x.panel.getByRole('button',{name:'Conectar cuenta de Google',exact:true}).isDisabled(),true)
      await x.panel.getByLabel('Archivo JSON OAuth de escritorio').setInputFiles({name:'desktop-client.json',mimeType:'application/json',buffer:Buffer.from(oauth)})
      await x.panel.getByRole('button',{name:'Guardar JSON de escritorio',exact:true}).click()
      await x.panel.getByText('JSON de escritorio guardado. Ahora conecta tu cuenta de Google.',{exact:true}).waitFor()
      await x.panel.getByRole('button',{name:'Conectar cuenta de Google',exact:true}).click()
      const link=x.panel.getByRole('link',{name:'Abrir Google para autorizar la lectura del calendario',exact:true})
      await link.waitFor()
      assert.equal(await link.getAttribute('href'),'https://accounts.google.com/o/oauth2/v2/auth?state=fixture')
      assert.equal(await link.getAttribute('rel'),'noopener noreferrer')
      await x.page.waitForFunction(()=>!document.querySelector('.calendar-heading button').disabled)
      authorized=true
      await x.page.clock.fastForward(2000)
      await x.panel.getByText('Cuenta autorizada con Google.',{exact:true}).waitFor()
      assert.equal(await link.count(),0)
      const reads=x.requests.filter(r=>r.path==='/api/calendar/google/status').length
      await x.page.clock.fastForward(4000)
      assert.equal(x.requests.filter(r=>r.path==='/api/calendar/google/status').length,reads,'authorization polling stops after connection')
      await x.close()
    })

    await t.test('all-day and timed events display correct local dates and only safe Google links',async()=>{
      const events=[event,{...event,id:'timed',title:'Cita con hora',start:'2030-01-02T16:30:00Z',end:'2030-01-02T17:30:00Z',all_day:false,html_link:'https://www.google.com/calendar/event?eid=timed'},
        ...['javascript:alert(1)','http://calendar.google.com/event','https://calendar.google.com.evil.test/event'].map((html_link,i)=>({...event,id:'unsafe-'+i,title:'Enlace rechazado '+i,html_link}))]
      const x=await setup({calendar:{...connected,event_count:events.length,events}});await x.agenda()
      const allDay=x.panel.getByRole('article').filter({has:x.page.getByRole('heading',{name:'Día completo',exact:true})})
      assert.match(await allDay.innerText(),/1 de enero · Todo el día/)
      const timed=x.panel.getByRole('article').filter({has:x.page.getByRole('heading',{name:'Cita con hora',exact:true})})
      assert.match(await timed.innerText(),/2 de enero.*08:30/)
      assert.equal(await x.panel.getByRole('link').count(),2)
      const link=allDay.getByRole('link')
      assert.equal(await link.getAttribute('href'),event.html_link)
      assert.equal(await link.getAttribute('target'),'_blank')
      assert.equal(await link.getAttribute('rel'),'noopener noreferrer')
      assert.equal(await x.panel.getByRole('heading',{name:/Enlace rechazado/}).count(),3)
      await x.close()
    })

    await t.test('failed manual sync preserves the last complete event cache and timestamp',async()=>{
      const x=await setup({calendar:connected,respond:({path},state)=>{
        if(path==='/api/calendar/google/sync'){state.set({...connected,error:'Google no responde; se conserva la copia completa.'});return {status:503,json:{detail:'Google no responde; se conserva la copia completa.'}}}
      }});await x.agenda()
      await x.panel.getByRole('heading',{name:'Día completo',exact:true}).waitFor()
      const timestamp=await x.panel.getByText(/^Última sincronización:/).innerText()
      await x.panel.getByRole('button',{name:'Sincronizar con Google',exact:true}).click()
      await x.panel.getByRole('alert').filter({hasText:'Google no responde'}).waitFor()
      await x.panel.getByRole('heading',{name:'Día completo',exact:true}).waitFor()
      assert.equal(await x.panel.getByText(/^Última sincronización:/).innerText(),timestamp)
      assert.equal(x.requests.filter(r=>r.path==='/api/calendar/google/sync').length,1)
      assert.ok(x.requests.filter(r=>r.path==='/api/calendar/google/events').length>=2)
      await x.close()
    })

    await t.test('connected Calendar refreshes at five minutes and stops when Agenda unmounts',async()=>{
      const x=await setup({calendar:connected,clock:true});await x.agenda()
      await x.panel.getByRole('heading',{name:'Día completo',exact:true}).waitFor()
      const reads=()=>x.requests.filter(r=>r.path==='/api/calendar/google/events').length
      const initial=reads()
      await x.page.clock.fastForward(299999)
      assert.equal(reads(),initial)
      x.setCalendar({...connected,events:[{...event,title:'Copia actualizada'}]})
      await x.page.clock.fastForward(1)
      await x.panel.getByRole('heading',{name:'Copia actualizada',exact:true}).waitFor()
      assert.equal(reads(),initial+1)
      await x.page.keyboard.press('Escape')
      await x.page.getByRole('heading',{name:'Tu compañero de cada día',exact:true}).waitFor()
      const unmounted=reads()
      await x.page.clock.fastForward(600000)
      assert.equal(reads(),unmounted)
      await x.close()
    })

    await t.test('a weather question opens Tiempo when unavailable and can retry successfully',async()=>{
      let queries=0
      const message='El tiempo no está disponible temporalmente.'
      const x=await setup({respond:({path})=>{
        if(path==='/api/assistant/command'){
          queries++
          return {json:{handled:true,reply:queries===1?message:'Hace 18 grados.',action:queries===1?{type:'weather',unavailable:true,message,location:'Móstoles'}:{type:'weather',current:{time:'2030-01-02T12:00:00',temperature:18,condition:'Despejado',humidity:40,wind_speed:5},hourly:[]}}}
        }
      }})
      await x.page.keyboard.press('Alt+7');await x.page.getByLabel('Leer respuestas en voz alta').uncheck()
      await x.page.getByLabel('Mensaje para BOBIK').fill('¿Qué tiempo hace en Móstoles?')
      await x.page.getByRole('button',{name:'Enviar',exact:true}).click()
      await x.page.getByRole('heading',{name:'El tiempo en Móstoles',exact:true}).waitFor()
      await x.page.getByRole('status').filter({hasText:message}).waitFor()
      assert.equal(await x.page.locator('.weather-card').count(),0)
      await x.page.getByRole('button',{name:'Reintentar consulta del tiempo',exact:true}).click()
      await x.page.getByRole('heading',{name:'Despejado',exact:true}).waitFor()
      assert.equal(queries,2)
      assert.equal(await x.page.getByLabel('18°',{exact:true}).count(),1)
      await x.close()
    })
  } finally {await browser.close();await new Promise(r=>server.close(r))}
})
