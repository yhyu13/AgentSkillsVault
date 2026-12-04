#!/usr/bin/env node
// Deterministic HTML -> MP4 renderer for the mg-code-to-video skill.
// The page must expose window.DEMO and window.renderAt(t), then set window.__ready.
//
//   node render.mjs <project> [--out out/video.mp4] [--audio out/audio.wav]
//                               [--stills 0.5,2,4.5] [--scale 0.5]
//                               [--fps 30] [--duration 10] [--crf 14] [--noaudio]
//
// Playwright is loaded through require() so a global install works with NODE_PATH.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
let chromium;
try {
  ({ chromium } = require('playwright'));
} catch (e) {
  console.error('playwright not found. Run: export NODE_PATH="$(npm root -g)"');
  process.exit(2);
}

function parseArgs(argv) {
  const a = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith('--')) { a._.push(k); continue; }
    const key = k.slice(2);
    const next = argv[i + 1];
    if (next === undefined || next.startsWith('--')) a[key] = true;
    else { a[key] = next; i++; }
  }
  return a;
}

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript',
  '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.svg': 'image/svg+xml', '.woff2': 'font/woff2',
  '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf',
  '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.mp4': 'video/mp4',
};

function serve(root) {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      try {
        const u = new URL(req.url, 'http://x');
        let p = path.join(root, decodeURIComponent(u.pathname));
        if (!p.startsWith(root)) { res.writeHead(403); return res.end(); }
        if (fs.existsSync(p) && fs.statSync(p).isDirectory()) p = path.join(p, 'index.html');
        if (!fs.existsSync(p)) { res.writeHead(404); return res.end('404'); }
        res.writeHead(200, {
          'Content-Type': MIME[path.extname(p).toLowerCase()] || 'application/octet-stream',
          'Cache-Control': 'no-store',
        });
        fs.createReadStream(p).pipe(res);
      } catch (e) { res.writeHead(500); res.end(String(e)); }
    });
    srv.listen(0, '127.0.0.1', () => resolve(srv));
  });
}

function ffmpeg(args) {
  return new Promise((res, rej) => {
    const p = spawn(process.env.FFMPEG || 'ffmpeg',
      ['-hide_banner', '-loglevel', 'error', '-y', ...args],
      { stdio: ['ignore', 'inherit', 'inherit'] });
    p.on('close', (c) => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c)));
  });
}

async function launch() {
  const gpu = process.env.MG_GPU_ARGS
    ? process.env.MG_GPU_ARGS.split(' ').filter(Boolean)
    : (process.platform === 'win32' ? ['--use-angle=d3d11']
      : ['--use-gl=angle', '--use-angle=gl-egl', '--no-sandbox']);
  const opts = {
    headless: true,
    args: ['--font-render-hinting=none', '--disable-lcd-text',
      '--force-color-profile=srgb', '--hide-scrollbars',
      '--ignore-gpu-blocklist', '--enable-unsafe-webgpu', ...gpu],
  };
  if (process.env.MG_CHROME) {
    opts.executablePath = process.env.MG_CHROME;
    return chromium.launch(opts);
  }
  try {
    return await chromium.launch({ ...opts, channel: 'chrome' });
  } catch (e) {
    // No system Chrome: fall back to Playwright's bundled Chromium.
    console.error('[render] system Chrome not found, using bundled Chromium');
    return chromium.launch(opts);
  }
}

const args = parseArgs(process.argv.slice(2));
const project = path.resolve(args._[0] || '.');
const index = path.join(project, 'index.html');
if (!fs.existsSync(index)) {
  console.error('no index.html in ' + project);
  process.exit(2);
}

const srv = await serve(project);
const port = srv.address().port;
const url = `http://127.0.0.1:${port}/index.html`;
const browser = await launch();

try {
  const probeCtx = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const probe = await probeCtx.newPage();
  await probe.goto(url, { waitUntil: 'load', timeout: 120000 });
  await probe.waitForFunction('window.__ready === true', { timeout: 300000, polling: 100 });
  const cfg = await probe.evaluate(() => window.DEMO || {});
  await probeCtx.close();

  const W = +(args.w || cfg.width || 1920);
  const H = +(args.h || cfg.height || 1080);
  const FPS = +(args.fps || cfg.fps || 30);
  const DUR = +(args.duration || cfg.duration || 10);
  const scale = +(args.scale || 1);

  const context = await browser.newContext({
    viewport: { width: W, height: H },
    deviceScaleFactor: scale,
  });
  const page = await context.newPage();
  await page.goto(url, { waitUntil: 'load', timeout: 120000 });
  await page.waitForFunction('window.__ready === true', { timeout: 300000, polling: 100 });

  const outDir = path.join(project, 'out');
  fs.mkdirSync(outDir, { recursive: true });

  if (args.stills) {
    const ts = String(args.stills).split(',').map(Number);
    const sd = path.join(outDir, 'stills');
    fs.mkdirSync(sd, { recursive: true });
    for (const t of ts) {
      await page.evaluate((x) => window.renderAt(x), t);
      const f = path.join(sd, `t${t.toFixed(2).padStart(5, '0')}.png`);
      await page.screenshot({ path: f, type: 'png' });
      console.log(f);
    }
    srv.close();
    await browser.close();
    process.exit(0);
  }

  const framesDir = path.join(project, '.frames');
  fs.rmSync(framesDir, { recursive: true, force: true });
  fs.mkdirSync(framesDir, { recursive: true });

  const total = Math.round(DUR * FPS);
  const t0 = Date.now();
  for (let f = 0; f < total; f++) {
    await page.evaluate((t) => window.renderAt(t), f / FPS);
    const file = path.join(framesDir, `f_${String(f).padStart(5, '0')}.png`);
    await page.screenshot({ path: file, type: 'png' });
    if ((f + 1) % 30 === 0 || f === total - 1) {
      const el = (Date.now() - t0) / 1000;
      console.log(`${f + 1}/${total} frames  ${el.toFixed(1)}s  (${(el / (f + 1)).toFixed(2)}s/frame)`);
    }
  }

  const out = path.resolve(args.out ||
    path.join(outDir, scale === 1 ? 'video.mp4' : 'preview.mp4'));
  const enc = ['-framerate', String(FPS), '-i', path.join(framesDir, 'f_%05d.png')];
  const audio = args.audio ? path.resolve(args.audio) : '';
  const useAudio = audio && !args.noaudio && fs.existsSync(audio);
  if (useAudio) enc.push('-i', audio);
  enc.push('-map', '0:v:0');
  if (useAudio) enc.push('-map', '1:a:0', '-af', 'apad', '-c:a', 'aac', '-b:a', '320k', '-ar', '48000');
  enc.push('-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=lanczos,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', String(args.crf || 14),
    '-profile:v', 'high', '-colorspace', 'bt709', '-color_primaries', 'bt709',
    '-color_trc', 'bt709', '-color_range', 'tv', '-r', String(FPS),
    '-movflags', '+faststart', '-t', String(DUR), out);
  await ffmpeg(enc);
  console.log(`done -> ${out} (${useAudio ? 'with audio' : 'no audio'})`);
} finally {
  srv.close();
  await browser.close();
}
