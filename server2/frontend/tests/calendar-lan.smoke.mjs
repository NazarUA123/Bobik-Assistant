// Explicit check of the running services. Does not authorize or alter Google accounts.
import {chromium} from 'playwright-core'
import {mkdir, writeFile} from 'node:fs/promises'

const url = 'https://192.168.0.42:9443', localUrl = 'http://127.0.0.1:8000'
const dir = '../data/browser-check', checks = [], cleanup = []
const report = {url, checks, googleAccountAuthorized:false, otherLanComputer:false, physicalVoice:false}
const browser = await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe', headless:true})
let context, local, page
const check = (condition, message) => {if (!condition) throw Error(message); checks.push(message)}
try {
  await mkdir(dir, {recursive:true})
  local = await browser.newContext()
  await local.request.get(localUrl + '/api/session')
  const health = await (await local.request.get(localUrl + '/api/health')).json()
  check(health.status === 'ok' && health.database_ok, 'Backend healthy and SQLite valid after restart')
  const calendar = await (await local.request.get(localUrl + '/api/calendar/google/status')).json()
  report.calendar = calendar
  report.googleAccountAuthorized = calendar.connected
  check(calendar.configured === false && calendar.connected === false, 'Actual Google account is unconfigured and not connected')
  const pair = await (await local.request.post(localUrl + '/api/web/pairing', {data:{}})).json()
  const trust = await browser.newContext()
  try {const probe = await trust.newPage(); await probe.goto(url, {timeout:10000}); report.certificateTrusted = true}
  catch {report.certificateTrusted = false}
  await trust.close()
  context = await browser.newContext({ignoreHTTPSErrors:!report.certificateTrusted, viewport:{width:1440,height:1000}})
  page = await context.newPage()
  const errors = []; page.on('pageerror', error => errors.push(error.message))
  await page.goto(url)
  await page.getByLabel('Código de ocho cifras').fill(pair.code)
  await page.getByRole('button', {name:'Conectar con BOBIK'}).click()
  await page.getByRole('heading', {name:'Tu compañero de cada día',exact:true}).waitFor()
  await page.keyboard.press('Alt+5')
  const panel = page.getByRole('region', {name:'Google Calendar',exact:true})
  await panel.getByText('Google Calendar aún no está configurado.', {exact:true}).waitFor()
  check(true, 'LAN Agenda renders actual unconfigured Google Calendar state')
  await panel.screenshot({path:dir + '/calendar-lan-unconfigured.png'})
  const remote = await context.request.get(url + '/api/calendar/google/events')
  check(remote.status() === 200 && (await remote.json()).events.length === 0, 'Paired LAN browser can read Calendar state without credentials')
  for (const path of ['config','connect','disconnect']) {
    const response = await context.request.fetch(url + '/api/calendar/google/' + path, {method:path === 'config' ? 'PUT':'POST',data:{},headers:{origin:url}})
    check(response.status() === 403, 'LAN account administration blocked: ' + path)
  }
  await page.keyboard.press('Alt+7')
  await page.getByLabel('Leer respuestas en voz alta').uncheck()
  async function send(text) {
    await page.keyboard.press('F3'); await page.getByLabel('Mensaje para BOBIK').fill(text)
    await page.getByRole('button', {name:'Enviar',exact:true}).click()
  }
  await send('qué tiempo hace en Madrid')
  await page.getByRole('heading', {name:'El tiempo en Móstoles',exact:true}).waitFor()
  await page.getByRole('button', {name:'Reintentar consulta del tiempo'}).waitFor()
  check(await page.locator('.weather-card').count() === 0, 'Unsupported weather opens Tiempo with honest message and no fabricated figures')
  await page.screenshot({path:dir + '/weather-lan-unavailable.png',fullPage:true})
  await page.waitForFunction(() => !!localStorage.getItem('bobik-web-cid'))
  // Wait for the first context write before the next command.
  await page.waitForFunction(() => !document.querySelector('.voice-status')?.textContent?.includes('pensando'))
  await page.keyboard.press('Escape')
  await send('necesito paraguas mañana')
  await page.getByRole('heading', {name:'El tiempo en Móstoles',exact:true}).waitFor()
  await page.locator('.weather-card .drum').waitFor({timeout:20000})
  check(true, 'Natural umbrella question opens Tiempo with real Open-Meteo data')
  await page.screenshot({path:dir + '/weather-lan-natural.png',fullPage:true})
  check(errors.length === 0, 'No JavaScript errors in running Calendar and Tiempo screens')
  const admin = await local.newPage()
  await admin.goto('http://localhost:3000')
  await admin.getByRole('button', {name:'Ajustes',exact:true}).click()
  await admin.getByLabel('Archivo JSON OAuth de escritorio').waitFor()
  check(true, 'Local administration exposes OAuth file import and account connection controls')
  await admin.getByRole('region', {name:'Google Calendar',exact:true}).screenshot({path:dir + '/calendar-admin-setup.png'})
  report.passed = true
} catch (error) {report.passed = false; report.error = String(error); process.exitCode = 1}
finally {
  const cid = await page?.evaluate(() => localStorage.getItem('bobik-web-cid')).catch(() => null)
  if (cid) {const response = await local.request.delete(localUrl + '/api/chat/' + cid); if (response.status() !== 200) cleanup.push('temporary conversation deletion failed')}
  if (context) await context.request.post(url + '/api/web/logout', {data:{},headers:{origin:url}}).catch(() => cleanup.push('logout failed'))
  report.cleanupFailures = cleanup
  await writeFile(dir + '/calendar-weather-lan-report.json', JSON.stringify(report,null,2))
  await context?.close(); await local?.close(); await browser.close()
  console.log(JSON.stringify(report,null,2))
}
