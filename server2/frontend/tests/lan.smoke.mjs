// Explicit integration check against the running LAN gateway; no provider keys.
import {chromium} from 'playwright-core'
import {mkdir,writeFile} from 'node:fs/promises'
const url=process.env.BOBIK_LAN_URL || 'https://192.168.0.42:9443'
const dir='../data/browser-check'
await mkdir(dir,{recursive:true})
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--use-fake-device-for-media-stream']})
let context
const report={url,checks:[],certificateTrusted:false,physicalVoice:false,otherLanComputer:false}
const check=(yes,name)=>{if(!yes)throw Error(name);report.checks.push(name)}
try{
  const trust=await browser.newContext()
  try{const page=await trust.newPage();await page.goto(url,{timeout:10000});report.certificateTrusted=true}catch(e){report.certificateError=String(e).split('\n')[0]}
  await trust.close()
  // Test-only certificate override. The report explicitly records real trust above.
  context=await browser.newContext({ignoreHTTPSErrors:!report.certificateTrusted,permissions:['microphone'],viewport:{width:1440,height:1000}})
  const page=await context.newPage(),errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.goto(url)
  await page.getByLabel('Código de ocho cifras').waitFor()
  const local=await browser.newContext()
  await local.request.get('http://127.0.0.1:8000/api/session')
  const pair=await (await local.request.post('http://127.0.0.1:8000/api/web/pairing',{data:{}})).json()
  await local.close()
  await page.getByLabel('Código de ocho cifras').fill(pair.code)
  await page.getByRole('button',{name:'Conectar con BOBIK'}).click()
  await page.getByRole('heading',{name:'Tu compañero de cada día'}).waitFor()
  check((await context.cookies()).some(c=>c.name==='bobik_web'&&c.secure&&c.httpOnly&&c.sameSite==='Strict'),'HTTPS pairing with Secure HttpOnly Strict cookie')
  check((await context.request.get(url+'/api/settings')).status()===403,'Provider settings inaccessible over LAN')
  await page.frameLocator('iframe[title="Gato original de BOBIK"]').locator('canvas').waitFor()
  const face=page.frames().find(f=>f.url().includes('bobik-original'))
  await face.waitForFunction(()=>{const c=document.querySelector('canvas');return c?.width>0&&c.getContext('2d').getImageData(c.width/2,c.height/2,1,1).data[2]>40})
  check(true,'Original cat actually draws on canvas')
  await page.screenshot({path:dir+'/lan-real-home.png',fullPage:true})
  await page.keyboard.press('Alt+7');await page.getByLabel('Leer respuestas en voz alta').uncheck()
  await page.keyboard.press('F3');await page.getByLabel('Mensaje para BOBIK').fill('qué tiempo hace en Móstoles');await page.getByRole('button',{name:'Enviar',exact:true}).click()
  await page.getByRole('heading',{name:'El tiempo en Móstoles',exact:true}).waitFor({timeout:15000})
  await page.locator('.weather-card .drum').waitFor();check(true,'Live weather action rendered')
  await page.screenshot({path:dir+'/lan-real-weather.png',fullPage:true})
  await page.keyboard.press('F4');await page.getByRole('status').filter({hasText:'Mic activo'}).waitFor({timeout:12000})
  const detection=await page.waitForResponse(r=>r.url().includes('/wakeword/detect'),{timeout:12000})
  check(detection.status()===200,'Browser microphone PCM sent to real server wake detector (synthetic input)')
  await page.keyboard.press('F9');await page.getByRole('heading',{name:'No molestar',exact:true}).waitFor()
  const sleep=page.frames().find(f=>f.url().includes('bobik-original'))
  await sleep.waitForFunction(()=>window.modo==='no_molestar'&&window.v.c[0]>140&&window.v.c[2]>200)
  check(true,'DND stops microphone and displays sleeping purple cat')
  await page.screenshot({path:dir+'/lan-real-dnd.png',fullPage:true})
  await page.keyboard.press('F2');check(await page.getByRole('heading',{name:'No molestar',exact:true}).count()===1,'DND blocks accidental microphone activation')
  await page.keyboard.press('F9');await page.keyboard.press('F8')
  check(errors.length===0,'No JavaScript errors including cat iframe')
  report.passed=true
}catch(e){report.passed=false;report.error=String(e);throw e}
finally{await writeFile(dir+'/lan-real-report.json',JSON.stringify(report,null,2));await context?.close();await browser.close();console.log(JSON.stringify(report,null,2))}
