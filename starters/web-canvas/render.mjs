#!/usr/bin/env node
/**
 * Беззависимый рендерер HTML5 Canvas / Three.js через локальный Chrome + CDP -> ffmpeg.
 * Требуется Node 22+ (встроенный WebSocket) и установленный Chrome / Edge / Chromium.
 *
 * Использование:
 *   node render.mjs --still 24,72
 *   node render.mjs out/demo.mp4
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(ROOT, 'out');
fs.mkdirSync(OUT, { recursive: true });

function findChrome() {
  const env = process.env.CHROME_PATH;
  if (env && fs.existsSync(env)) return env;
  const list = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  ];
  return list.find(p => fs.existsSync(p)) || null;
}

function startServer() {
  const mime = { '.html': 'text/html; charset=utf-8', '.js': 'application/javascript', '.css': 'text/css', '.png': 'image/png' };
  const server = http.createServer((req, res) => {
    const clean = (req.url || '/').split('?')[0];
    const fp = path.join(ROOT, clean === '/' ? 'scene.html' : clean.slice(1));
    if (!fs.existsSync(fp)) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': mime[path.extname(fp)] || 'application/octet-stream' });
    fs.createReadStream(fp).pipe(res);
  });
  return new Promise(resolve => server.listen(0, '127.0.0.1', () => resolve({ server, port: server.address().port })));
}

async function connectCDP(port) {
  for (let i = 0; i < 40; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
      const page = list.find(t => t.type === 'page' && t.webSocketDebuggerUrl);
      if (page) return page.webSocketDebuggerUrl;
    } catch {}
    await new Promise(r => setTimeout(r, 150));
  }
  throw new Error('Не удалось подключиться к Chrome DevTools.');
}

async function main() {
  const chromeBin = findChrome();
  if (!chromeBin) {
    console.error('Не найден Chrome/Edge. Укажи путь в переменной CHROME_PATH.');
    process.exit(1);
  }

  const args = process.argv.slice(2);
  const stillMode = args[0] === '--still';
  const stillFrames = stillMode ? (args[1] || '0,48').split(',').map(Number) : [];
  const outMp4 = stillMode ? null : path.resolve(ROOT, args[0] || 'out/demo.mp4');

  const { server, port } = await startServer();
  const cdpPort = 19222 + Math.floor(Math.random() * 4000);
  const chrome = spawn(chromeBin, [
    '--headless=new',
    '--disable-gpu-sandbox',
    '--window-size=1280,720',
    `--remote-debugging-port=${cdpPort}`,
    `http://127.0.0.1:${port}/scene.html`,
  ], { stdio: 'ignore' });

  let ws;
  try {
    const wsUrl = await connectCDP(cdpPort);
    ws = new WebSocket(wsUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

    let seq = 1;
    const pending = new Map();
    ws.onmessage = ev => {
      const msg = JSON.parse(ev.data);
      if (msg.id && pending.has(msg.id)) {
        const { res, rej } = pending.get(msg.id);
        pending.delete(msg.id);
        msg.error ? rej(new Error(msg.error.message)) : res(msg.result);
      }
    };
    const send = (method, params = {}) => new Promise((res, rej) => {
      const id = seq++;
      pending.set(id, { res, rej });
      ws.send(JSON.stringify({ id, method, params }));
    });
    const evalJS = expr => send('Runtime.evaluate', { expression: expr, returnByValue: true }).then(r => r.result.value);

    await send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
    for (let i = 0; i < 40 && !(await evalJS('window.__READY === true')); i++) {
      await new Promise(r => setTimeout(r, 100));
    }
    const meta = await evalJS('window.__META');

    if (stillMode) {
      for (const f of stillFrames) {
        await evalJS(`window.__RENDER(${f})`);
        const { data } = await send('Page.captureScreenshot', { format: 'png' });
        const dst = path.join(OUT, `still_${f}.png`);
        fs.writeFileSync(dst, Buffer.from(data, 'base64'));
        console.log(`OK still: ${dst}`);
      }
    } else {
      fs.mkdirSync(path.dirname(outMp4), { recursive: true });
      const ff = spawn('ffmpeg', [
        '-v', 'error', '-y',
        '-f', 'image2pipe', '-vcodec', 'png', '-r', String(meta.fps), '-i', '-',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart', outMp4,
      ], { stdio: ['pipe', 'inherit', 'inherit'] });

      const t0 = Date.now();
      for (let f = 0; f < meta.total; f++) {
        await evalJS(`window.__RENDER(${f})`);
        const { data } = await send('Page.captureScreenshot', { format: 'png' });
        const buf = Buffer.from(data, 'base64');
        if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      }
      ff.stdin.end();
      await new Promise(r => ff.on('close', r));
      const sec = (Date.now() - t0) / 1000;
      console.log(`OK video: ${meta.total} frames in ${sec.toFixed(1)}s (${(sec / meta.total * 1000).toFixed(0)} ms/frame) -> ${outMp4}`);
    }
  } finally {
    if (ws) ws.close();
    chrome.kill('SIGTERM');
    server.close();
  }
}

main().catch(err => { console.error(err); process.exit(1); });
