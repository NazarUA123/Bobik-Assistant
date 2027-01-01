import {chromium} from 'playwright-core'
import {mkdir} from 'node:fs/promises'
import path from 'node:path'
const executablePath = process.env.BOBIK_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const browser = await chromium.launch({executablePath,headless:true})
const context = await browser.newContext({viewport:{width:1366,height:900}})
const page = await context.newPage()
const errors = []
page.on('pageerror', e => errors.push(e.message))
const dir = path.resolve('../data/browser-check')
await mkdir(dir,{recursive:true})
let originalConfig
let changedCredentials = false
function check(condition, message) {if(!condition)throw new Error(message)}
try {
 await page.goto('http://localhost:3000')
 await page.getByRole('heading',{name:'¿Qué hacemos hoy?'}).waitFor()
 originalConfig = await (await context.request.get('http://localhost:3000/api/settings')).json()
 check(await page.getByTitle('Gato original de BOBIK').count() >= 1,'Falta gato original')
 await page.getByRole('button',{name:'Ayúdame a organizar mi día'}).click()
 check((await page.getByLabel('Mensaje para BOBIK').inputValue()).includes('organizar'),'Sugerencia no rellena el mensaje')
 await page.screenshot({path:path.join(dir,'desktop.png'),fullPage:true})
 await page.getByRole('button',{name:'Ajustes',exact:true}).click()
 await page.getByRole('heading',{name:'Inteligencia artificial',exact:true}).waitFor()
 const provider = page.locator('.settings-page select').first()
 await provider.selectOption('gemini')
 if(originalConfig.providers.every(p => !p.has_key)) {
   await page.locator('.settings-page input[type=checkbox]').first().check()
   const key = page.locator('input[type=password]')
   await key.fill('test-ui-key-not-a-real-secret')
   const saved = page.waitForResponse(r => r.url().endsWith('/api/settings') && r.request().method()==='PUT')
   await page.getByRole('button',{name:'Guardar configuración',exact:true}).click()
   const response = await saved
   check([200,503].includes(response.status()),'Guardar debe proteger con DPAPI o rechazar el guardado: '+await response.text())
   check(!(await response.text()).includes('test-ui-key-not-a-real-secret'),'La respuesta no debe devolver la clave')
   changedCredentials = response.status()===200
 } else console.log('SKIP mutación de credenciales: hay una configuración real del usuario')
 check(await page.evaluate(() => localStorage.length === 0 && sessionStorage.length === 0),'No debe haber persistencia en el navegador')
 await page.reload()
 await page.getByRole('heading',{name:'¿Qué hacemos hoy?'}).waitFor()
 await page.setViewportSize({width:390,height:844})
 await page.getByRole('button',{name:'Abrir menú'}).click()
 await page.getByRole('button',{name:'Ajustes',exact:true}).click()
 await page.getByRole('heading',{name:'Voz local · Español'}).waitFor()
 await page.screenshot({path:path.join(dir,'mobile.png'),fullPage:true})
 check(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),'Desbordamiento horizontal en móvil')
 check(errors.length===0,'Errores JS: '+errors.join(';'))
 console.log('PASS Chrome: inicio, gato, sugerencia, Ajustes, credencial por backend, recarga, móvil, sin errores JS ni storage.')
} finally {
 if(changedCredentials && originalConfig) {
   const restore = {...originalConfig,providers:originalConfig.providers.map(({has_key,status,...p}) => ({...p,clear_key:p.id==='gemini'}))}
   await context.request.put('http://localhost:3000/api/settings',{data:restore})
 }
 await browser.close()
}
