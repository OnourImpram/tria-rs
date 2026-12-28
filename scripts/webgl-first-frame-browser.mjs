// node scripts/webgl-first-frame-browser.mjs [--chromium path] [--channel name]
// A canvas counts its rows from the bottom, so frames are drawn upside down. The first one after a
// start, a change of size and a lost context takes another way to the canvas than those after it.
// This compares every byte of these frames with the picture of the engine's own way there, in a
// real browser, for sizes with odd sides and for each effect that ends a frame with a shader of its
// own, with one sample and with four. A processor in the place of a card draws both with one. It also
// starts renderers while the engine is still loading, with WebGPU that is not there.
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { extname, resolve, dirname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..'), args = process.argv.slice(2);
const value = name => { const i = args.indexOf('--' + name); return i < 0 ? undefined : args[i + 1]; };
const { chromium } = createRequire(resolve(root, 'benchmarks/rivals/run.mjs'))('playwright');

const page = `<!doctype html><script>
// The package keeps the engine of WebAssembly to itself, and drawing the other way needs it.
const engines = new Map(), { set } = WeakMap.prototype;
WeakMap.prototype.set = function (key, held) {
  if (held?.constructor?.name === 'Engine' || '__wbg_ptr' in Object(held)) engines.set(key, held);
  return set.call(this, key, held);
};
</script><script type=module>
import { initTria, TriaEngine, GpuRenderer } from '/packages/tria-web/dist/gpu.js';
import { GpuRenderer as Raw } from '/packages/tria-web/wasm/tria_wasm_gpu.js';
const nothing = { bloomEnabled: false, ssaoEnabled: false, fxaaEnabled: false, vignette: 0, filmGrain: 0, chromaticAberration: 0, outlineWidth: 0 };
let copies = 0;
const { blitFramebuffer } = WebGL2RenderingContext.prototype;
WebGL2RenderingContext.prototype.blitFramebuffer = function (...a) {
  if (this.getParameter(this.DRAW_FRAMEBUFFER_BINDING) === null) copies += 1;
  blitFramebuffer.apply(this, a);
};
const looks = {
  plain: {}, fxaa: { fxaaEnabled: true }, vignette: { vignette: 0.8 }, grain: { filmGrain: 0.3 },
  colors: { chromaticAberration: 0.02 }, bloom: { bloomEnabled: true, bloomThreshold: 0.2, bloomIntensity: 0.6 },
  occlusion: { ssaoEnabled: true, ssaoRadius: 0.5, ssaoIntensity: 1 }, aces: { toneMap: 'aces' }, clear: {},
  outline: { outlineWidth: 3, outlineColor: [1, 1, 0] },
};
const scene = (look) => {
  const engine = new TriaEngine(301, 203);
  engine.setClearColor(look === 'clear' ? [0, 0, 0, 0] : [0.05, 0.1, 0.2, 1]);
  engine.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1, ...nothing, ...looks[look] });
  engine.lights.setSun([0.3, 0.5, 1], [2, 2, 2]);
  engine.camera.lookAt({ eye: [0, 0, 5], target: [0, 0, 0], up: [0, 1, 0], fovY: 0.9 });
  const box = engine.geometries.create({
    positions: [-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0], normals: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1],
    indices: [0, 1, 2, 0, 2, 3],
  });
  // Nothing about it is alike on both sides of a middle.
  const parts = [[[-1.4, 1.1, 0], [1, 0.1, 0.1, 1]], [[-0.6, 0.7, -0.4], [0.1, 0.9, 0.2, 1]], [[1.2, -0.9, 0], [0.2, 0.3, 1, 0.5]]];
  const nodes = parts.map(([position, baseColor], i) => engine.scene.addMesh('part ' + i, box, engine.materials.create({ baseColor, roughness: 0.9, blend: baseColor[3] < 1 }), { position }));
  if (look === 'outline') engine.scene.setSelected(nodes[1], true);
  return engine;
};
const newCanvas = (width, height) => Object.assign(document.createElement('canvas'), { width, height });
const reader = newCanvas(1, 1), context = reader.getContext('2d', { willReadFrequently: true });
const read = canvas => {
  [reader.width, reader.height] = [canvas.width, canvas.height];
  context.drawImage(canvas, 0, 0);
  return context.getImageData(0, 0, canvas.width, canvas.height).data;
};
const compare = (a, b) => {
  let worst = 0, wrong = 0;
  for (let i = 0; i < a.length; i += 4) {
    const d = Math.max(...[0, 1, 2, 3].map(c => Math.abs(a[i + c] - b[i + c])));
    if (d > 0) wrong += 1;
    worst = Math.max(worst, d);
  }
  return { worst, wrong };
};
const until = async (what, test) => {
  for (let i = 0; i < 200; i += 1) { if (test()) return; await new Promise(done => setTimeout(done, 25)); }
  throw new Error('waited in vain for ' + what);
};
const early = async (name, gpu, backend) => {
  Object.defineProperty(navigator, 'gpu', { configurable: true, value: gpu });
  const canvas = newCanvas(301, 203);
  try { const renderer = await GpuRenderer.create(canvas, { backend, samples: 1 }); return [name, renderer.backend, renderer, canvas]; }
  catch (error) { return [name, error.code, null, canvas]; }
};
const run = async () => {
  // Asked for before the engine is there.
  const loading = initTria();
  const never = { requestAdapter: () => Promise.reject(new Error('no')), getPreferredCanvasFormat: () => 'bgra8unorm' };
  const none = { ...never, requestAdapter: () => Promise.resolve(null) };
  const starts = [early('webgl2', undefined, 'webgl2'), early('auto without WebGPU', undefined, 'auto')];
  await Promise.all(starts);
  await loading;
  const late = [await early('auto without a card', none, 'auto'), await early('auto with a card that fails', never, 'auto'), await early('webgpu without a card', none, 'webgpu')];
  const out = { starts: [], rows: [] };
  const first = scene('plain');
  let kept = null;
  for (const [name, backend, renderer, canvas] of [...await Promise.all(starts), ...late]) {
    let same = null;
    if (renderer) {
      renderer.render(first);
      const picture = read(canvas);
      kept ??= picture;
      same = compare(kept, picture);
      renderer.free();
      canvas.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext();
    }
    out.starts.push({ name, backend, same });
  }
  for (const samples of [1, 4]) for (const look of Object.keys(looks)) {
    const canvas = newCanvas(301, 203), renderer = await GpuRenderer.create(canvas, { backend: 'webgl2', samples });
    const engine = scene(look), gl = canvas.getContext('webgl2');
    const plain = newCanvas(301, 203), other = await Raw.create(plain, 'webgl2', 301, 203, samples, 0);
    const raw = engines.get(engine);
    const row = { look, samples, label: other.label() };
    // The time of a frame moves the grain, so both draw the same number of frames.
    const step = (name) => {
      copies = 0;
      const { drawCalls, instances } = renderer.render(engine), copied = copies;
      const mine = read(canvas), theirs = other.render(raw, false);
      row[name] = { ...compare(mine, read(plain)), copied, alike: instances === theirs[0] && drawCalls === theirs[2] && instances === 3 };
      let left = 0, right = 0;
      for (let y = 0; y < canvas.height; y += 1) for (let x = 0; x < canvas.width; x += 1) {
        const value = mine[4 * (y * canvas.width + x)];
        if (y < canvas.height / 2 && x < canvas.width / 2) left = Math.max(left, value);
        if (y > canvas.height / 2 && x > canvas.width / 2) right = Math.max(right, value);
      }
      row[name].upright = left > right + 40;
    };
    step('first'); step('second');
    renderer.resize(187, 251); other.resize(187, 251);
    step('resized'); step('after it');
    const loss = gl.getExtension('WEBGL_lose_context');
    loss.loseContext();
    await until('the loss', () => gl.isContextLost());
    renderer.render(engine);
    row.lost = renderer.state;
    await new Promise(done => setTimeout(done, 50));
    loss.restoreContext();
    await until('the restore', () => renderer.state === 'ready');
    step('restored'); step('and on');
    renderer.free(); other.free();
    // A browser keeps few contexts at a time.
    loss.loseContext(); plain.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext();
    out.rows.push(row);
  }
  return out;
};
run().then(r => window.result = r, e => window.result = { error: String(e?.stack ?? e) });
</script>`;
const types = { '.js': 'text/javascript', '.wasm': 'application/wasm' };
const server = createServer((request, response) => {
  const path = new URL(request.url, 'http://x').pathname;
  if (path === '/') return response.writeHead(200, { 'Content-Type': 'text/html' }).end(page);
  if (path === '/favicon.ico') return response.writeHead(204).end();
  const name = resolve(root, '.' + path);
  if (!['dist', 'wasm'].some(part => name.startsWith(resolve(root, 'packages/tria-web', part) + sep))) return response.writeHead(404).end();
  let file;
  try { file = readFileSync(name); } catch { return response.writeHead(404).end(); }
  response.writeHead(200, { 'Content-Type': types[extname(name)] ?? 'application/octet-stream' }).end(file);
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const browser = await chromium.launch({
  ...(value('channel') ? { channel: value('channel') } : {}), ...(value('chromium') ? { executablePath: value('chromium') } : {}),
  args: ['--no-sandbox', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', ...args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6))],
});
try {
  const tab = await browser.newPage(), errors = [];
  // The losses are asked for, and Chromium warns that this page waits for its own pictures.
  const expected = text => /GL Driver Message .*Performance.*ReadPixels|CONTEXT_LOST_WEBGL|context lost/is.test(text);
  tab.on('console', m => { if ((m.type() === 'error' || m.type() === 'warning') && !expected(m.text())) errors.push(m.text()); });
  await tab.goto(`http://127.0.0.1:${server.address().port}/`);
  await tab.waitForFunction(() => window.result, null, { timeout: 90000 });
  const result = await tab.evaluate(() => window.result);
  if (result.error) throw new Error(result.error);
  for (const row of [...result.starts, ...result.rows]) console.log(JSON.stringify(row));
  console.log(JSON.stringify({ errors }));
  const started = result.starts.every(s => s.name === 'webgpu without a card' ? s.backend === 'adapter_unavailable' && s.same === null : s.backend === 'webgl2' && s.same.wrong === 0);
  // Only a first frame needs the copy of the whole picture.
  const lost = result.rows.every(row => row.lost === 'lost'), copied = result.rows.map(row => ['first', 'second', 'resized', 'after it', 'restored', 'and on'].map(name => row[name].copied).join());
  // Upside down, a blur that reads between pixels may round one of them the other way.
  const steps = result.rows.flatMap(row => ['first', 'second', 'resized', 'after it', 'restored', 'and on'].map(name => row[name]));
  if (errors.length || !started || !steps.every(s => s.worst <= 1 && s.wrong <= 5 && s.upright && s.alike) || !lost || copied.some(c => c !== '1,0,1,0,1,0')) process.exitCode = 1;
} finally { await browser.close(); server.close(); }
