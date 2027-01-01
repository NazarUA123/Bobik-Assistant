/** Rebuild the GitHub poster using the project's existing browser tooling. */
import { chromium } from '../server2/frontend/node_modules/playwright-core/index.mjs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';
import fs from 'node:fs/promises';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const browser = await chromium.launch({
  executablePath: process.env.BOBIK_BROWSER_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  headless: true,
});
try {
  if (process.argv.includes('--gif')) {
    await renderAnimation(browser);
  } else {
  const page = await browser.newPage({ viewport: { width: 2560, height: 1440 }, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.join(root, 'docs/media/bobik-poster.svg')).href);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(root, 'docs/media/bobik-poster.png'), animations: 'disabled' });
  console.log('Poster rendered: 2560 × 1440 PNG');
  }
} finally {
  await browser.close();
}

async function renderAnimation(browser) {
  const width = 1280, height = 720, count = 48;
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.join(root, 'docs/media/bobik-poster.svg')).href);
  await page.evaluate(() => {
    const svg = document.documentElement;
    svg.setAttribute('width', '1280'); svg.setAttribute('height', '720');
    const ns = 'http://www.w3.org/2000/svg', cat = document.querySelector('#cat');
    const eyes = document.createElementNS(ns, 'g'); eyes.id = 'animated-eyes';
    [...cat.children].filter(n => n.tagName === 'g').slice(1, 4).forEach(n => eyes.append(n));
    cat.append(eyes);
    const closed = document.createElementNS(ns, 'path'); closed.id = 'animated-blink';
    closed.setAttribute('d', 'M-159-37Q-100-72-41-37M41-37Q100-72 159-37');
    closed.setAttribute('fill', 'none'); closed.setAttribute('stroke', '#000');
    closed.setAttribute('stroke-width', '10'); closed.setAttribute('stroke-linecap', 'round');
    closed.setAttribute('opacity', '0'); cat.append(closed);
  });
  const frames = [];
  for (let i = 0; i < count; i++) {
    const t = i / count;
    await page.evaluate(({t, i}) => {
      const phase = Math.sin(t * Math.PI * 2), cat = document.querySelector('#cat');
      cat.setAttribute('transform', `translate(0 ${-2.2 * phase}) scale(${1 + .004 * phase} ${1 + .007 * phase})`);
      const blink = i === 17 ? .32 : i === 18 ? 0 : i === 19 ? .45 : 1;
      const eyes = document.querySelector('#animated-eyes');
      eyes.setAttribute('opacity', blink === 0 ? '0' : '1');
      eyes.setAttribute('transform', `translate(0 -45) scale(1 ${blink}) translate(0 45)`);
      document.querySelector('#animated-blink').setAttribute('opacity', blink === 0 ? '1' : '0');
      document.querySelector('ellipse[fill="url(#aura)"]').setAttribute('opacity', String(.88 + .12 * phase));
    }, {t, i});
    const png = await page.screenshot({ animations: 'disabled' });
    const rgba = await page.evaluate(async b64 => {
      const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode();
      const c = document.createElementNS('http://www.w3.org/1999/xhtml', 'canvas'); c.width = 1280; c.height = 720;
      const x = c.getContext('2d'); x.drawImage(img, 0, 0);
      const data = x.getImageData(0, 0, 1280, 720).data;
      let s = ''; for (let p = 0; p < data.length; p += 32768) s += String.fromCharCode(...data.subarray(p, p + 32768));
      return btoa(s);
    }, png.toString('base64'));
    frames.push(Buffer.from(rgba, 'base64'));
  }
  const palette = makePalette(frames[0]), lookup = new Int16Array(262144).fill(-1);
  const dither = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
  const quantize = rgba => {
    const indexed = new Uint8Array(width * height);
    for (let p = 0; p < indexed.length; p++) {
      const offset = (dither[(Math.floor(p / width) & 3) * 4 + (p % width & 3)] - 7.5) * .5;
      const channel = c => Math.max(0, Math.min(63, (rgba[p * 4 + c] + offset) >> 2));
      const r = channel(0), g = channel(1), b = channel(2), key = r << 12 | g << 6 | b;
      if (lookup[key] < 0) {
        let best = 0, distance = Infinity;
        for (let c = 0; c < 256; c++) {
          const d = (palette[c][0] - (r * 4 + 2)) ** 2 + (palette[c][1] - (g * 4 + 2)) ** 2 + (palette[c][2] - (b * 4 + 2)) ** 2;
          if (d < distance) { distance = d; best = c; }
        }
        lookup[key] = best;
      }
      indexed[p] = lookup[key];
    }
    return indexed;
  };
  const bytes = [], byte = v => bytes.push(v & 255), word = v => { byte(v); byte(v >> 8); };
  for (const c of 'GIF89a') byte(c.charCodeAt(0));
  word(width); word(height); byte(0xf7); byte(0); byte(0);
  palette.flat().forEach(byte);
  [0x21, 0xff, 11, ...Buffer.from('NETSCAPE2.0'), 3, 1, 0, 0, 0].forEach(byte);
  let previous;
  for (const rgba of frames) {
    const current = quantize(rgba);
    let left = 0, top = 0, right = width - 1, bottom = height - 1;
    if (previous) {
      left = width; top = height; right = 0; bottom = 0;
      for (let p = 0; p < current.length; p++) if (current[p] !== previous[p]) {
        const x = p % width, y = Math.floor(p / width);
        left = Math.min(left, x); right = Math.max(right, x); top = Math.min(top, y); bottom = Math.max(bottom, y);
      }
      if (left === width) left = top = right = bottom = 0;
    }
    const fw = right - left + 1, fh = bottom - top + 1, pixels = new Uint8Array(fw * fh);
    for (let y = 0; y < fh; y++) pixels.set(current.subarray((top + y) * width + left, (top + y) * width + left + fw), y * fw);
    [0x21, 0xf9, 4, 4].forEach(byte); word(10); byte(0); byte(0);
    byte(0x2c); word(left); word(top); word(fw); word(fh); byte(0); byte(8);
    const compressed = lzw(pixels);
    for (let p = 0; p < compressed.length; p += 255) {
      const block = compressed.subarray(p, p + 255); byte(block.length); block.forEach(byte);
    }
    byte(0); previous = current;
  }
  byte(0x3b);
  const output = path.join(root, 'docs/media/bobik-poster.gif');
  await fs.writeFile(output, Buffer.from(bytes));
  // Decode every encoded frame in Chrome; the proof sheet comes from the GIF itself.
  const validation = await page.evaluate(async b64 => {
    const data = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
    const decoder = new ImageDecoder({ data, type: 'image/gif' });
    await decoder.tracks.ready;
    const track = decoder.tracks.selectedTrack, previews = [];
    for (let i = 0; i < track.frameCount; i++) {
      const { image } = await decoder.decode({ frameIndex: i });
      if ([0, 18, 24].includes(i)) {
        const canvas = document.createElementNS('http://www.w3.org/1999/xhtml', 'canvas');
        canvas.width = image.displayWidth; canvas.height = image.displayHeight;
        canvas.getContext('2d').drawImage(image, 0, 0);
        previews.push(canvas.toDataURL('image/png').split(',')[1]);
      }
      image.close();
    }
    const result = { count: track.frameCount, previews }; decoder.close(); return result;
  }, Buffer.from(bytes).toString('base64'));
  if (validation.count !== count) throw new Error(`Expected ${count} GIF frames, decoded ${validation.count}`);
  const proof = await browser.newPage({ viewport: { width: 1280, height: 768 } });
  await proof.setContent(`<body style="margin:0;background:#e8e8ee;font:18px sans-serif">${validation.previews.map((src, i) => `<div style="display:inline-block;width:33.33%;vertical-align:top"><img style="width:100%" src="data:image/png;base64,${src}"><p style="padding:0 15px">${['Reposo · 0,0 s','Parpadeo · 1,8 s','Respiración · 2,4 s'][i]}</p></div>`).join('')}</body>`);
  await proof.screenshot({ path: path.join(root, 'docs/media/bobik-poster-frames.png'), clip: { x: 0, y: 0, width: 1280, height: 300 } });
  console.log(`GIF rendered and all frames decoded: ${width} × ${height}; ${count} frames; 4.8 seconds; ${bytes.length} bytes`);
}

function makePalette(rgba) {
  const histogram = new Map();
  for (let p = 0; p < rgba.length; p += 16) {
    const key = (rgba[p] >> 2) << 12 | (rgba[p + 1] >> 2) << 6 | rgba[p + 2] >> 2;
    histogram.set(key, (histogram.get(key) || 0) + 1);
  }
  const colors = [...histogram].map(([k, n]) => ({ rgb: [(k >> 12) * 4 + 2, ((k >> 6) & 63) * 4 + 2, (k & 63) * 4 + 2], n }));
  const describe = items => ({ items, n: items.reduce((s, c) => s + c.n, 0), ranges: [0,1,2].map(c => Math.max(...items.map(v => v.rgb[c])) - Math.min(...items.map(v => v.rgb[c]))) });
  const boxes = [describe(colors)];
  while (boxes.length < 256) {
    boxes.sort((a, b) => Math.max(...b.ranges) * Math.sqrt(b.n) - Math.max(...a.ranges) * Math.sqrt(a.n));
    const box = boxes.shift(), axis = box.ranges.indexOf(Math.max(...box.ranges));
    box.items.sort((a, b) => a.rgb[axis] - b.rgb[axis]);
    let sum = 0, split = 1;
    for (; split < box.items.length - 1; split++) { sum += box.items[split - 1].n; if (sum >= box.n / 2) break; }
    boxes.push(describe(box.items.slice(0, split)), describe(box.items.slice(split)));
  }
  return boxes.map(box => [0,1,2].map(c => Math.round(box.items.reduce((s, v) => s + v.rgb[c] * v.n, 0) / box.n)));
}

function lzw(pixels) {
  const output = []; let bits = 0, buffer = 0, size = 9, next = 258, dict = new Map();
  const emit = code => {
    buffer |= code << bits; bits += size;
    while (bits >= 8) { output.push(buffer & 255); buffer >>>= 8; bits -= 8; }
    if (next > (1 << size) - 1 && size < 12) size++;
  };
  emit(256); let prefix = pixels[0];
  for (let p = 1; p < pixels.length; p++) {
    const value = pixels[p], key = prefix * 256 + value, found = dict.get(key);
    if (found !== undefined) { prefix = found; continue; }
    emit(prefix);
    if (next < 4096) dict.set(key, next++);
    else { emit(256); dict = new Map(); next = 258; size = 9; }
    prefix = value;
  }
  emit(prefix); emit(257); if (bits) output.push(buffer & 255);
  return Uint8Array.from(output);
}
