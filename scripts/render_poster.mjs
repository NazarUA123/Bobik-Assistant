/** Rebuild the GitHub poster using the project's existing browser tooling. */
import { chromium } from '../server2/frontend/node_modules/playwright-core/index.mjs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const browser = await chromium.launch({
  executablePath: process.env.BOBIK_BROWSER_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  headless: true,
});
try {
  const page = await browser.newPage({ viewport: { width: 2560, height: 1440 }, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.join(root, 'docs/media/bobik-poster.svg')).href);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(root, 'docs/media/bobik-poster.png'), animations: 'disabled' });
  console.log('Poster rendered: 2560 × 1440 PNG');
} finally {
  await browser.close();
}
