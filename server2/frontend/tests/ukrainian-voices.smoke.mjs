// Explicit real-service smoke: select the user's requested Tetiana voice,
// persist through the visible button, reload, and generate both preview WAVs.
// It never edits provider credentials or opens a microphone.
import assert from 'node:assert/strict'
import {mkdir, writeFile} from 'node:fs/promises'
import path from 'node:path'
import {chromium} from 'playwright-core'

const out = path.resolve('../data/browser-check/ukrainian-voices')
await mkdir(out, {recursive: true})
const browser = await chromium.launch({executablePath: process.env.BOBIK_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true})
const context = await browser.newContext({viewport: {width: 1440, height: 1000}})
const page = await context.newPage()
const errors = []
page.on('pageerror', error => errors.push(error.message))
// Verify synthesis and UI payloads, without asserting physical playback.
await page.addInitScript(() => {HTMLMediaElement.prototype.play = async function() {}})
const report = {checked_at: new Date().toISOString(), checks: [], physical_speaker_tested: false}
try {
  await page.goto('http://localhost:3000')
  await page.getByRole('heading', {name: '¿Qué hacemos hoy?'}).waitFor()
  const voiceResponse = await context.request.get('http://localhost:3000/api/voice/status')
  assert.equal(voiceResponse.status(), 200)
  const before = (await voiceResponse.json()).settings
  await page.getByRole('button', {name: 'Ajustes', exact: true}).click()
  await page.getByRole('heading', {name: 'Voz local · Español y ucraniano', exact: true}).waitFor()
  const ukrainian = page.getByRole('combobox', {name: 'Voz ucraniana', exact: true})
  for (const voice of ['uk_UA-tetiana-high', 'uk_UA-mykyta-high', 'uk_UA-lada-medium']) {
    await ukrainian.locator(`option[value="${voice}"]`).waitFor({state: 'attached'})
    assert.equal(await ukrainian.locator(`option[value="${voice}"]`).count(), 1)
  }
  report.checks.push('Three newly installed voices appear in the actual settings page')
  await ukrainian.selectOption('uk_UA-tetiana-high')
  const saved = page.waitForResponse(response => response.url().endsWith('/api/voice/settings') && response.request().method() === 'PUT')
  await page.getByRole('button', {name: 'Guardar voz', exact: true}).click()
  const savedResponse = await saved
  assert.equal(savedResponse.status(), 200)
  await page.getByText('Preferencias de voz guardadas', {exact: true}).waitFor()
  const after = (await savedResponse.json()).settings
  assert.equal(after.ukrainian_voice, 'uk_UA-tetiana-high')
  assert.equal(after.ukrainian_speaker_id, null)
  for (const [key, value] of Object.entries(before)) {
    if (!key.startsWith('ukrainian_')) assert.deepEqual(after[key], value, `Unexpected setting change: ${key}`)
  }
  report.checks.push('Visible save button persists Tetiana while preserving Spanish voice, language, volume and other settings')
  await page.reload()
  await page.getByRole('button', {name: 'Ajustes', exact: true}).click()
  await page.getByRole('combobox', {name: 'Voz ucraniana', exact: true}).locator('option[value="uk_UA-tetiana-high"]').waitFor({state: 'attached'})
  assert.equal(await page.getByRole('combobox', {name: 'Voz ucraniana', exact: true}).inputValue(), 'uk_UA-tetiana-high')
  assert.equal(await page.getByRole('combobox', {name: 'Voz española', exact: true}).inputValue(), before.voice)
  report.checks.push('Selections survive a full page reload')
  for (const [language, label] of [['es', 'Probar español guardado'], ['uk', 'Probar ucraniano guardado']]) {
    const sample = page.waitForResponse(response => response.url().endsWith('/api/audio/tts/preview'))
    await page.getByRole('button', {name: label, exact: true}).click()
    const response = await sample
    assert.equal(response.status(), 200)
    assert.equal(response.request().postDataJSON().language, language)
    const raw = await response.body()
    assert.equal(raw.subarray(0, 4).toString(), 'RIFF')
    assert.ok(raw.length > 1000)
    await writeFile(path.join(out, `saved-preview-${language}.wav`), raw)
  }
  const final = (await (await context.request.get('http://localhost:3000/api/voice/status')).json()).settings
  assert.deepEqual(final, after)
  assert.deepEqual(errors, [])
  report.checks.push('Both real preview endpoints return WAV without changing preferences; no browser errors')
  await page.getByRole('heading', {name: 'Voz local · Español y ucraniano', exact: true}).locator('..').locator('..').screenshot({path: path.join(out, 'settings.png')})
  report.selection = {spanish: final.voice, spanish_speaker: final.speaker_id, ukrainian: final.ukrainian_voice, language: final.language}
  report.passed = true
} catch(error) {
  report.passed = false
  report.error = String(error)
  report.selects = await page.locator('select').evaluateAll(elements => elements.map(element => ({label: element.parentElement.textContent, disabled: element.disabled, value: element.value})))
  await page.screenshot({path: path.join(out, 'runtime-error.png'), fullPage: true})
  throw error
} finally {
  await writeFile(path.join(out, 'runtime-report.json'), JSON.stringify(report, null, 2))
  await browser.close()
  console.log(JSON.stringify(report, null, 2))
}
