import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {readFile} from 'node:fs/promises'
import {resolve, extname, sep} from 'node:path'
import {chromium} from 'playwright-core'

test('animation review: fixed hit areas, streamed Unicode, cancellation, scroll and reduced motion', async t => {
  const config = {selected_provider:'nvidia',selection:'manual',routes:{},providers:[{id:'nvidia',enabled:true,base_url:'https://example.invalid',model:'fixture',temperature:null,max_tokens:1000,timeout:30,reasoning:'none',has_key:true,status:{state:'pending'}}]}
  const voice = {settings:{tts_enabled:false,voice:'fixture'},stt:{available:false},tts:{available:false,voices:[]},wakeword:{running:false}}
  const prefix = 'Привіт! 👩🏽‍💻 Українська, español y cafe\u0301. '.repeat(10)
  let stream, stored = '', status = 'complete'
  const event = value => stream.write('data: '+JSON.stringify({request_id:'r',conversation_id:'one',message_id:'a',...value})+'\n\n')
  // This fixture serves static build files and synthetic APIs, with no real backend or provider.
  const server = createServer(async (req,res) => {
    try {
      const url = new URL(req.url,'http://fixture')
      if (url.pathname.startsWith('/api/')) {
        const json = value => {res.setHeader('Content-Type','application/json'); res.end(JSON.stringify(value))}
        if (url.pathname === '/api/settings') return json(config)
        if (url.pathname === '/api/voice/status') return json(voice)
        if (url.pathname === '/api/calendar/google/status') return json({configured:false,connected:false})
        if (url.pathname === '/api/voice/wakeword/calibration') return json({positive:0,negative:0,minimum_per_class:20,training:{state:'idle'}})
        if (url.pathname === '/api/chat/history') return json(url.search ? [{id:'u',role:'user',content:'Prueba local',status:'complete'},{id:'a',role:'assistant',content:stored,status}] : [])
        if (url.pathname === '/api/chat/requests/r/cancel') {
          status = 'cancelled'; event({type:'cancelled'}); stream.end(); return json({ok:true})
        }
        if (url.pathname === '/api/chat') {
          req.resume(); stored = prefix; status = 'generating'; stream = res
          res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-cache'})
          event({type:'start',provider:'nvidia',model:'fixture'}); event({type:'delta',text:prefix}); return
        }
        res.statusCode = 404; return json({detail:'Unknown fixture endpoint'})
      }
      const file = resolve('dist','.'+(url.pathname === '/' ? '/index.html' : url.pathname))
      if (!file.startsWith(resolve('dist')+sep)) throw Error('Path outside fixture')
      res.setHeader('Content-Type',({'.js':'text/javascript','.css':'text/css','.html':'text/html'})[extname(file)] || 'application/octet-stream')
      res.end(await readFile(file))
    } catch {res.statusCode = 404; res.end()}
  })
  await new Promise(r => server.listen(0,'127.0.0.1',r))
  const origin = `http://127.0.0.1:${server.address().port}`
  const browser = await chromium.launch({executablePath:process.env.BOBIK_TEST_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
  const errors = []
  async function page(reducedMotion = 'no-preference') {
    const page = await browser.newPage({viewport:{width:1280,height:850},reducedMotion})
    page.on('pageerror', e => errors.push(e.message))
    await page.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort())
    await page.goto(origin)
    await page.getByRole('textbox',{name:'Mensaje para BOBIK'}).waitFor()
    return page
  }
  async function start(page) {
    await page.getByRole('textbox',{name:'Mensaje para BOBIK'}).fill('Prueba local')
    await page.getByRole('textbox',{name:'Mensaje para BOBIK'}).press('Enter')
    await page.getByText('BOBIK está escribiendo…',{exact:true}).waitFor()
  }
  const finish = (suffix = '\n\n**Final completo.**') => {
    stored += suffix; status = 'complete'; event({type:'delta',text:suffix}); event({type:'done'}); stream.end()
  }
  try {
    await t.test('a bubble can stretch while its button, neighbour and native hit box stay fixed', async () => {
      const p = await page(), button = p.getByRole('button',{name:'Ayúdame a organizar mi día',exact:true})
      await button.scrollIntoViewIfNeeded()
      await p.locator('.welcome').evaluate(n=>Promise.all(n.getAnimations().map(a=>a.finished)))
      const before = await button.boundingBox()
      await button.hover()
      await p.waitForFunction(() => getComputedStyle(document.querySelector('.suggestions button'),'::before').transform !== 'matrix(1, 0, 0, 1, 0, 0)')
      const after = await button.boundingBox()
      for (const key of ['x','y','width','height']) assert.ok(Math.abs(before[key]-after[key]) < .1,`button hit area moved: ${key}`)
      assert.equal(await p.locator('.suggestions button').nth(1).evaluate(n => getComputedStyle(n,'::before').transform),'matrix(1, 0, 0, 1, 0, 0)')
      await button.click()
      assert.equal(await p.getByRole('textbox',{name:'Mensaje para BOBIK'}).inputValue(),'Ayúdame a organizar mi día')
      await p.close()
    })
    await t.test('typing reveals complete graphemes, flushes on completion and never replays history', async () => {
      const p = await page(); await start(p)
      const valid = new Set(['',...Array.from(new Intl.Segmenter(undefined,{granularity:'grapheme'}).segment(prefix),s=>prefix.slice(0,s.index+s.segment.length))])
      for (let i = 0; i < 8; i++) {
        const shown = await p.locator('.typing-markdown').innerText()
        assert.ok(valid.has(shown), 'a grapheme was split or source text changed')
        await p.waitForTimeout(25)
      }
      finish(); await p.getByText('Final completo.',{exact:true}).waitFor()
      await p.getByRole('button',{name:'Nueva conversación',exact:true}).isEnabled()
      await p.waitForFunction(() => !document.querySelector('.typing-indicator'))
      assert.equal(await p.locator('.typing-markdown').innerText(),prefix.trimEnd()+'\n\nFinal completo.')
      assert.equal(await p.locator('.typing-caret').count(),0)
      await p.close()
    })
    await t.test('cancel immediately exposes all received text and removes the writing indicator', async () => {
      const p = await page(); await start(p)
      await p.getByRole('button',{name:'Detener generación',exact:true}).click()
      await p.waitForFunction(() => !document.querySelector('.typing-indicator'))
      assert.equal(await p.locator('.typing-markdown').innerText(),prefix.trimEnd())
      await p.close()
    })
    await t.test('streaming follows the bottom until the reader scrolls up', async () => {
      const p = await page(); await start(p)
      const long = '\n\n'+Array.from({length:28},(_,i)=>`Párrafo de prueba ${i}. Texto local para comprobar el desplazamiento.`).join('\n\n')
      stored += long; event({type:'delta',text:long})
      await p.getByText('Párrafo de prueba 27. Texto local para comprobar el desplazamiento.',{exact:true}).waitFor()
      await p.waitForFunction(() => {const n=document.querySelector('.chat-scroll');return n.scrollHeight-n.clientHeight-n.scrollTop<15})
      await p.locator('.chat-scroll').evaluate(n=>{n.scrollTop=0})
      await p.waitForTimeout(40)
      finish('\n\nRespuesta añadida después de subir.')
      await p.getByText('Respuesta añadida después de subir.',{exact:true}).waitFor({state:'attached'})
      assert.equal(await p.locator('.chat-scroll').evaluate(n=>n.scrollTop),0)
      await p.close()
    })
    await t.test('reduced motion shows all received text and disables the visual spring', async () => {
      const p = await page('reduce'); await start(p)
      assert.equal(await p.locator('.typing-markdown').innerText(),prefix.trimEnd())
      assert.equal(await p.locator('.typing-caret').evaluate(n=>getComputedStyle(n).animationName),'none')
      const control = p.getByRole('button',{name:'Detener generación',exact:true})
      await control.hover()
      assert.equal(await control.evaluate(n=>getComputedStyle(n,'::before').transform),'none')
      finish(); await p.getByText('Final completo.',{exact:true}).waitFor(); await p.close()
    })
    assert.deepEqual(errors,[])
  } finally {stream?.end(); await browser.close(); await new Promise(r => server.close(r))}
})
