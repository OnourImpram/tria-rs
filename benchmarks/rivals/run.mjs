// node run.mjs [--backend webgl2,webgpu] [--engine a,b] [--scene a,b] [--count 1000,10000] [--rounds 3]
//   [--build old=dir] [--out dir] [--chromium path] [--channel chromium] [--offscreen] [--headed] [--arg=--flag] [--models dir]
// Every measurement gets its own browser, the engines take turns, and a second untimed run counts the calls.
// `--engine tria,tria@old --build old=../../../old/benchmarks/rivals/dist` lets another build take its turns too.
import { chromium } from 'playwright';
import http from 'node:http';
import os from 'node:os';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { extname, resolve, dirname } from 'node:path';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { SCENES, unsupported } from './src/scenes.mjs';
import { cardMiB, cardState, deviceName, settledCardMiB } from './card.mjs';

const here = dirname(fileURLToPath(import.meta.url)), args = process.argv.slice(2);
const flag = name => args.includes('--' + name);
const value = (name, fallback) => { const i = args.indexOf('--' + name); return i < 0 ? fallback : args[i + 1]; };
const list = (name, fallback) => value(name, fallback).split(',');
const engines = list('engine', 'tria,three,babylon,playcanvas'), backends = list('backend', 'webgl2,webgpu');
const scenes = list('scene', 'empty,still,frozen,moving,mixed,instanced-still,instanced-moving,orbit,dense,shadows,points,splats,model,skinned'), sizes = value('count') && list('count').map(Number);
const rounds = Number(value('rounds', 3)), warm = value('warm', '20'), frames = value('frames', '60');
const builds = Object.fromEntries(args.flatMap((a, i) => args[i - 1] === '--build' ? [a] : []).map(a => { const [name, ...dir] = a.split('='); return [name, resolve(dir.join('='))]; }));
for (const e of engines) if (e.includes('@') && !builds[e.split('@')[1]]) throw new Error(`no --build for ${e}`);
const out = resolve(value('out', 'results')), models = resolve(value('models', 'models'));
mkdirSync(resolve(out, 'pictures'), { recursive: true });

const types = { '.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary' };
// Only an isolated page gets a clock of 5 microseconds. Any other has to do with 100.
const isolated = { 'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Embedder-Policy': 'require-corp', 'Cross-Origin-Resource-Policy': 'same-origin' };
const server = http.createServer((request, response) => {
  const path = new URL(request.url, 'http://x').pathname;
  if (path === '/favicon.ico') return response.writeHead(204).end();
  // A browser with a window refuses to stay on a page that is not there.
  if (path === '/none') return response.writeHead(200, { 'Content-Type': 'text/html' }).end('<p>');
  try {
    const [, build, rest] = /^\/build\/([^/]+)(\/.*)$/.exec(path) ?? [, null, path];
    const body = readFileSync(path.startsWith('/models/') ? resolve(models, path.slice(8)) : resolve(build ? builds[build] : resolve(here, 'dist'), '.' + (rest === '/' ? '/index.html' : rest)));
    response.writeHead(200, { ...isolated, 'Content-Type': types[extname(path) || '.html'] ?? 'application/octet-stream' }).end(body);
  } catch { response.writeHead(404).end(); }
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const origin = `http://127.0.0.1:${server.address().port}`;

const options = {
  headless: !flag('headed'), ...(value('channel') ? { channel: value('channel') } : {}),
  ...(value('chromium') ? { executablePath: value('chromium') } : {}),
  args: ['--enable-precise-memory-info', '--disable-frame-rate-limit', '--disable-gpu-vsync', ...args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6))],
};
let machine = null;
async function measure(query) {
  const idle = await settledCardMiB(), startedAt = new Date().toISOString();
  const browser = await chromium.launch(options), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 820, height: 620 } });
    if (flag('offscreen')) await page.addInitScript(readFileSync(resolve(here, 'offscreen-webgpu.js'), 'utf8'));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 500)); });
    page.on('pageerror', e => errors.push(e.message.slice(0, 500)));
    if (!machine) {
      await page.goto(origin + '/none');
      machine = { browser: browser.version(), ...await page.evaluate(async () => {
        const gl = document.createElement('canvas').getContext('webgl2'), info = gl?.getExtension('WEBGL_debug_renderer_info');
        const adapter = await navigator.gpu?.requestAdapter(), a = adapter?.info;
        return { userAgent: navigator.userAgent, webgl2: gl ? gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER) : null, webgpu: a ? { vendor: a.vendor, architecture: a.architecture, device: a.device, description: a.description } : null };
      }) };
    }
    const [engine, build] = query.engine.split('@');
    await page.goto(`${origin}/${build ? `build/${build}/` : ''}?${new URLSearchParams({ ...query, engine })}`);
    await page.waitForFunction(() => window.result, null, { timeout: Number(value('timeout', 240000)), polling: 100 });
    const result = await page.evaluate(() => window.result);
    if (!result.error && !result.counts) {
      const session = await page.context().newCDPSession(page);
      await session.send('HeapProfiler.collectGarbage');
      result.memory = await page.evaluate(() => window.memory());
    }
    if (result.picture) result.colors = await page.evaluate(async url => {
      const image = await createImageBitmap(await (await fetch(url)).blob()), c = new OffscreenCanvas(image.width, image.height).getContext('2d');
      c.drawImage(image, 0, 0);
      return new Set(new Uint32Array(c.getImageData(0, 0, image.width, image.height).data.buffer)).size;
    }, result.picture);
    if (idle !== null) result.card = { idleMiB: idle, loadedMiB: cardMiB(), ...cardState() };
    result.startedAt = startedAt;
    result.engine = query.engine;
    if (errors.length) result.console = errors.slice(0, 5);
    return result;
  } catch (error) {
    return { ...query, error: String(error).slice(0, 500), console: errors.slice(0, 5) };
  } finally { await browser.close(); }
}

const raw = [], rows = [], kept = new Map();
const median = values => { const v = values.filter(Number.isFinite).sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)] : null; };
for (const backend of backends) for (const scene of scenes) for (const count of sizes || SCENES[scene].counts || [1000, 10000]) {
  const runs = Object.fromEntries(engines.map(e => [e, []]));
  const base = engine => ({ engine, backend, scene, count, warm, frames, ...(flag('no-loop') ? { noloop: '1' } : {}), ...(SCENES[scene].model ? { model: '/models/' + SCENES[scene].model } : {}) });
  for (let r = 0; r < rounds; r += 1) for (let i = 0; i < engines.length; i += 1) {
    const engine = engines[(i + r) % engines.length];
    if (unsupported(engine, backend, scene)) continue;
    const result = await measure(base(engine));
    if (result.picture) keepPicture(result, `${backend}-${scene}-${count}-${engine}`, r);
    raw.push({ round: r, ...result });
    runs[engine].push(result);
  }
  for (const engine of engines) {
    const missing = unsupported(engine, backend, scene);
    if (missing) { rows.push({ backend, scene, count, engine, runs: 0, status: 'NOT_SUPPORTED', reason: missing }); console.log(JSON.stringify(rows.at(-1))); continue; }
    // As warm as the timed runs, so that it counts what these do.
    const counted = flag('no-counts') ? {} : await measure({ ...base(engine), frames: '3', counting: '1' });
    delete counted.picture;
    raw.push({ round: 'counts', ...counted });
    const good = runs[engine].filter(r => !r.error), pick = f => median(good.map(f));
    // The browser can fall back to software in one round. Such a row is no number of either device.
    const devices = [...new Set(good.map(r => deviceName(r.drawnBy)))];
    const row = { backend, scene, count, engine, runs: good.length, status: devices.length > 1 ? 'MIXED_DEVICES' : wrongPictures(scene, good) ?? (good.length === rounds ? 'OK' : good.length ? 'PARTLY_FAILED' : 'FAILED'), load: pick(r => r.load.total), cpuP50: pick(r => r.cpu.p50), cpuP95: pick(r => r.cpu.p95), completeP50: pick(r => r.complete.p50), completeP95: pick(r => r.complete.p95), heapMB: Math.round(pick(r => ((r.memory.jsHeap ?? 0) + r.memory.wasm) / 1e5)) / 10, jsHeapMB: Math.round(pick(r => (r.memory.jsHeap ?? 0) / 1e5)) / 10, wasmMB: Math.round(pick(r => r.memory.wasm / 1e5)) / 10, cardMiB: good.length && good.every(r => r.card) ? pick(r => r.card.loadedMiB - r.card.idleMiB) : null, drawnBy: devices.join(' | '), clockMHz: good.length && good.every(r => r.card?.clockMHz) ? [Math.min(...good.map(r => r.card.clockMHz)), Math.max(...good.map(r => r.card.clockMHz))] : null, draws: counted.counts?.draws ?? null, uploadKB: counted.counts ? Math.round(counted.counts.uploadBytes / 1000) : null, error: runs[engine].find(r => r.error)?.error?.slice(0, 200) };
    rows.push(row);
    console.log(JSON.stringify(row));
  }
  save();
}
server.close();

/** A lost context draws nothing, does it fast and tells nobody: see it in the pictures. Only clouds sorted beside the frame may differ. */
function wrongPictures(scene, good) {
  if (scene !== 'empty' && good.some(r => r.colors < 3)) return 'EMPTY_PICTURE';
  return scene !== 'splats' && new Set(good.map(r => r.picture?.sha256)).size > 1 ? 'PICTURES_DIFFER' : null;
}

/** The first round's picture has the plain name. A later one is a file of its own only where it differs. */
function keepPicture(result, name, round) {
  const png = Buffer.from(result.picture.split(',')[1], 'base64'), sha = createHash('sha256').update(png).digest('hex');
  const same = kept.get(name + sha), file = same ?? `${name}${round ? '-round' + round : ''}.png`;
  if (!same) { writeFileSync(resolve(out, 'pictures', file), png); kept.set(name + sha, file); }
  result.picture = { file, sha256: sha };
}

function digest(file) { try { return createHash('sha256').update(readFileSync(file)).digest('hex'); } catch { return null; } }

function save() {
  const git = (...a) => { try { return execFileSync('git', a, { cwd: here, encoding: 'utf8' }).trim(); } catch { return null; } };
  const json = {
    schema: 2, commit: git('rev-parse', 'HEAD'), machine, host: { platform: os.platform(), release: os.release(), cpu: os.cpus()[0]?.model, cores: os.cpus().length, memoryGB: Math.round(os.totalmem() / 1e9) },
    versions: Object.fromEntries(['three', '@babylonjs/core', 'playcanvas'].map(name => [name, JSON.parse(readFileSync(resolve(here, 'node_modules', name, 'package.json'))).version])),
    // What was drawn: the scene code and the model files.
    code: { tree: git('rev-parse', 'HEAD^{tree}'), changed: git('status', '--porcelain', '--untracked-files=no'), lock: digest(resolve(here, 'package-lock.json')), wasm: digest(resolve(here, 'dist/tria_wasm_gpu_bg.wasm')), tria: digest(resolve(here, 'dist/tria.js')) },
    builds: Object.fromEntries(Object.entries(builds).map(([name, dir]) => [name, { commit: git('-C', dir, 'rev-parse', 'HEAD'), wasm: digest(resolve(dir, 'tria_wasm_gpu_bg.wasm')), tria: digest(resolve(dir, 'tria.js')) }])),
    data: { scenes: digest(resolve(here, 'src/scenes.mjs')), ...Object.fromEntries(scenes.map(s => SCENES[s].model).filter(Boolean).map(m => [m, digest(resolve(models, m))])) },
    options: { args: options.args, offscreen: flag('offscreen'), loop: !flag('no-loop'), rounds, warm, frames }, sizes: JSON.parse(readFileSync(resolve(here, 'dist/sizes.json'))), rows, raw,
  };
  writeFileSync(resolve(out, 'results.json'), JSON.stringify(json, null, 1) + '\n');
}
