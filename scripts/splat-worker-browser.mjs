// node scripts/splat-worker-browser.mjs [--chromium path] [--channel name] [--arg=--flag]
// Splats sorted by a worker in a real browser while the camera turns. Every answer of the worker is held back
// for a few frames, as with a large cloud. Orders have to keep coming, and at the end the picture has to be
// the one that a renderer draws which sorts within the frame. A worker that answers nonsense, or breaks,
// must not stop the pictures.
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { extname, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..'), args = process.argv.slice(2);
const value = name => { const i = args.indexOf('--' + name); return i < 0 ? undefined : args[i + 1]; };
const { chromium } = createRequire(resolve(root, 'benchmarks/rivals/run.mjs'))('playwright');

const page = `<!doctype html><script type=module>
import { initTria, TriaEngine, GpuRenderer } from '/packages/tria-web/dist/gpu.js';
const COUNT = 40000, HOLD = 3;
let held = [], spoil = null;
const listener = Object.getOwnPropertyDescriptor(Worker.prototype, 'onmessage');
Object.defineProperty(Worker.prototype, 'onmessage', { configurable: true, set(take) {
  listener.set.call(this, event => held.push({ wait: HOLD, give: () => take.call(this, spoil ? spoil(event) : event) }));
} });
const tick = () => { for (const item of held) item.wait -= 1; const ready = held.filter(i => i.wait <= 0); held = held.filter(i => i.wait > 0); for (const i of ready) i.give(); };
const turn = () => new Promise(done => setTimeout(done, 15));
function cloud(engine) {
  let seed = 7;
  const next = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const data = new Float32Array(14 * COUNT);
  for (let i = 0; i < COUNT; i += 1) {
    data.set([2 * next() - 1, 2 * next() - 1, 2 * next() - 1, 0.03, 0.03, 0.03, 0, 0, 0, 1, next(), next(), next(), 0.7], 14 * i);
  }
  engine.splats.loadPacked(data);
  engine.splats.show();
}
async function open(options) {
  const canvas = document.body.appendChild(Object.assign(document.createElement('canvas'), { width: 96, height: 96 }));
  const engine = new TriaEngine(96, 96);
  cloud(engine);
  let sorted = 0;
  const renderer = await GpuRenderer.create(canvas, { samples: 1, backend: 'webgl2', onSplatsSorted: () => { sorted += 1; }, ...options });
  const draw = angle => {
    engine.camera.lookAt({ eye: [4 * Math.sin(angle), 0, 4 * Math.cos(angle)], target: [0, 0, 0] });
    renderer.render(engine);
    const gl = canvas.getContext('webgl2'), pixels = new Uint8Array(4 * 96 * 96);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.readPixels(0, 0, 96, 96, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    return pixels;
  };
  return { draw, sorted: () => sorted, free: () => { renderer.free(); engine.dispose(); } };
}
const differ = (a, b) => a.reduce((n, v, i) => n + (Math.abs(v - b[i]) > 1), 0);
async function play() {
  held = [];
  const here = await open({}), away = await open({ splatSorting: 'worker' });
  let last;
  for (let i = 0; i <= 60; i += 1) {
    last = away.draw(0.01 * i);
    await turn();
    tick();
  }
  const during = away.sorted();
  for (let i = 0; i < 12; i += 1) { last = away.draw(0.6); await turn(); tick(); }
  const shown = pixels => pixels.reduce((n, v, i) => n + (i % 4 < 3 && v > 8), 0);
  const wrong = away.sorted(), healed = spoil !== null, kept = shown(last) > 1000;
  if (healed) {
    // The right orders that follow are taken again.
    spoil = null;
    for (let i = 0; i < 24; i += 1) { last = away.draw(0.6 + 0.05 * Math.min(i, 10)); await turn(); tick(); }
  }
  const right = here.draw(healed ? 1.1 : 0.6), lit = shown(last);
  const out = { during, wrong, kept, after: away.sorted(), lit, differ: differ(last, right) };
  here.free(); away.free();
  return out;
}
const run = async () => {
  await initTria();
  const failed = error => ({ error: String(error) });
  const out = { held: await play().catch(failed) };
  // The same number twice: right in length and range, but a splat is missing.
  spoil = event => { event.data.order[0] = event.data.order[1]; return event; };
  out.nonsense = await play().catch(failed);
  spoil = null;
  const { postMessage } = Worker.prototype;
  Worker.prototype.postMessage = () => { throw new DOMException('no', 'DataCloneError'); };
  out.refused = await play().catch(failed);
  Worker.prototype.postMessage = postMessage;
  return out;
};
run().then(r => window.result = r, e => window.result = { error: String(e?.stack ?? e) });
</script>`;
const types = { '.js': 'text/javascript', '.wasm': 'application/wasm' };
const server = createServer((request, response) => {
  const path = decodeURIComponent(new URL(request.url, 'http://x').pathname);
  if (path === '/') return response.writeHead(200, { 'Content-Type': 'text/html' }).end(page);
  let file;
  try { file = readFileSync(resolve(root, '.' + path)); } catch { return response.writeHead(404).end(); }
  response.writeHead(200, { 'Content-Type': types[extname(path)] ?? 'application/octet-stream' }).end(file);
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const browser = await chromium.launch({
  ...(value('channel') ? { channel: value('channel') } : {}), ...(value('chromium') ? { executablePath: value('chromium') } : {}),
  args: ['--no-sandbox', ...args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6))],
});
try {
  const tab = await browser.newPage();
  await tab.goto(`http://127.0.0.1:${server.address().port}/`);
  await tab.waitForFunction(() => window.result, null, { timeout: 600000 });
  const result = await tab.evaluate(() => window.result);
  console.log(JSON.stringify(result));
  if (result.error) throw new Error(result.error);
  const { held, nonsense, refused } = result, same = r => r.lit > 1000 && r.differ === 0;
  if (!(held.during >= 8 && held.after > held.during && same(held) && nonsense.wrong === 0 && nonsense.kept && nonsense.after > 0 && same(nonsense) && same(refused))) process.exitCode = 1;
} finally { await browser.close(); server.close(); }
