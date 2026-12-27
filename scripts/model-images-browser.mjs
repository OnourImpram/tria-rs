// node scripts/model-images-browser.mjs [--chromium path] [--channel name] [--arg=--flag]
// Loads models with nine common and thirty odd kinds of PNG image twice in a real browser: decoded by the engine, and by the
// browser beside the main thread. Both scenes have to be written to the same GLB bytes, pixel for pixel.
// Counts the images that went each way, and compares what a broken file is said to be. JPEG images, which the browser gets
// with `jpeg: "browser"`, may differ a little. Large images are read by threads of their own, also where these fail.
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { extname, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { KINDS, pngModel } from '../packages/tria-web/test/png-model.mjs';
import { ODD } from './png-odd-kinds.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..'), args = process.argv.slice(2);
const value = name => { const i = args.indexOf('--' + name); return i < 0 ? undefined : args[i + 1]; };
const { chromium } = createRequire(resolve(root, 'benchmarks/rivals/run.mjs'))('playwright');
const broken = Buffer.from(KINDS.rgba);
broken.fill(0, 600, 5000);
const odd = Object.fromEntries(Object.entries(ODD).map(([name, { image }]) => [name, pngModel([image])]));
const models = { ...odd, ...Object.fromEntries(Object.entries(KINDS).map(([name, image]) => [name, pngModel([image])])), all: pngModel(), broken: pngModel([KINDS.rgb, broken]) };

const page = `<!doctype html><script type=module>
import { initTria, TriaEngine } from '/packages/tria-web/dist/gpu.js';
let images = 0;
const { copyTo } = VideoFrame.prototype;
VideoFrame.prototype.copyTo = function (...a) { if (this.codedWidth > 100) images += 1; return copyTo.apply(this, a); };
const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
const pixels = async glb => {
  const view = new DataView(glb.buffer, glb.byteOffset), length = view.getUint32(12, true);
  const json = JSON.parse(new TextDecoder().decode(glb.subarray(20, 20 + length)));
  const { byteOffset = 0, byteLength } = json.bufferViews[json.images[0].bufferView];
  const data = glb.slice(28 + length + byteOffset, 28 + length + byteOffset + byteLength);
  const { image } = await new ImageDecoder({ data, type: 'image/png' }).decode();
  const out = new Uint8Array(4 * image.displayWidth * image.displayHeight);
  await copyTo.call(image, out, { format: 'RGBA' });
  image.close();
  return out;
};
/** A picture with soft colors, sharp edges and strong ones, as this browser writes it. */
window.jpeg = async quality => {
  const canvas = new OffscreenCanvas(640, 416), g = canvas.getContext('2d'), sky = g.createLinearGradient(0, 0, 640, 416);
  ['#f33', '#fd4', '#2b6', '#08f', '#fff'].forEach((color, i) => sky.addColorStop(i / 4, color));
  g.fillStyle = sky;
  g.fillRect(0, 0, 640, 416);
  g.font = '40px sans-serif';
  for (let i = 0; i < 9; i += 1) { g.fillStyle = i % 2 ? '#000' : '#e0f'; g.fillText('Tria ' + i, 60 * i, 45 * i + 40); }
  return [...new Uint8Array(await (await canvas.convertToBlob({ type: 'image/jpeg', quality })).arrayBuffer())];
};
window.compare = async glb => {
  const load = async options => {
    const engine = new TriaEngine(32, 32);
    try { await engine.models.loadGlbAsync(new Uint8Array(glb), options); return await pixels(engine.exportGlb()); } finally { engine.dispose(); }
  };
  images = 0;
  const a = await load({}), before = images, b = await load({ jpeg: 'browser' });
  let most = 0, sum = 0;
  a.forEach((v, i) => { const d = Math.abs(v - b[i]); most = Math.max(most, d); sum += d; });
  return { before, images, most, mean: sum / a.length };
};
/** An image with enough pixels for the threads that read them, with those as they are and in the ways they fail. */
window.threads = async (make, type) => {
  const canvas = new OffscreenCanvas(1024, 768), g = canvas.getContext('2d'), Real = Worker;
  for (let i = 0; i < 900; i += 1) { g.fillStyle = 'hsl(' + i * 7 + ' 80% 50% / ' + (i % 10 + 1) / 10 + ')'; g.fillRect(i * 37 % 1000, i * 91 % 740, 90, 50); }
  const glb = new Uint8Array(await window[make]([...new Uint8Array(await (await canvas.convertToBlob({ type, quality: 0.9 })).arrayBuffer())]));
  let made = 0, answers = 0;
  const other = text => class extends Real { constructor() { made += 1; super(URL.createObjectURL(new Blob([text]))); } };
  const ways = {
    'as they are': class extends Real { constructor(url) { made += 1; super(url); this.addEventListener('message', ({ data }) => { answers += Number(data.pixels !== null); }); } },
    'not there': undefined,
    'forbidden at once': class { constructor() { throw new Error('no'); } },
    'forbidden later': other('throw new Error("no")'),
    'that say nothing': other('onmessage = () => {};'),
    'that take no image': class { constructor() { made += 1; } postMessage() { throw new Error('no'); } terminate() {} },
    'without an answer to give': other('onmessage = ({ data: { turn, frame } }) => { frame.close(); postMessage({ turn, pixels: null }); };'),
  };
  const engine = new TriaEngine(32, 32);
  engine.models.loadGlb(glb);
  const plain = engine.exportGlb(), out = {};
  engine.dispose();
  let first = null;
  for (const [name, way] of Object.entries(ways)) {
    globalThis.Worker = way;
    images = made = answers = 0;
    const wait = setTimeout;
    // Nobody waits ten seconds here.
    globalThis.setTimeout = (f, ms, ...a) => wait(f, ms > 5000 ? 300 : ms, ...a);
    const engine = new TriaEngine(32, 32);
    try { await engine.models.loadGlbAsync(glb, { jpeg: 'browser' }); first ??= engine.exportGlb(); out[name] = { plain: same(plain, engine.exportGlb()), first: same(first, engine.exportGlb()), made, answers, here: images }; } finally { engine.dispose(); globalThis.setTimeout = wait; }
  }
  globalThis.Worker = Real;
  return out;
};
const run = async () => {
  await initTria();
  const out = {};
  for (const name of ${JSON.stringify(Object.keys(models))}) {
    const bytes = new Uint8Array(await (await fetch('/model/' + name)).arrayBuffer());
    const load = async how => {
      const engine = new TriaEngine(32, 32);
      try { await how(engine); return engine.exportGlb(); } catch (error) { return 'refused: ' + error.message; } finally { engine.dispose(); }
    };
    const plain = await load(engine => engine.models.loadGlb(bytes));
    images = 0;
    const aside = await load(engine => engine.models.loadGlbAsync(bytes));
    const url = await load(engine => engine.models.load('/model/' + name, { name: 'model' }));
    out[name] = typeof plain === 'string' ? { plain, aside, url } : { bytes: plain.length, same: same(plain, aside) && same(plain, url), images: images / 2 };
  }
  return out;
};
run().then(r => window.result = r, e => window.result = { error: String(e?.stack ?? e) });
</script>`;
const types = { '.js': 'text/javascript', '.wasm': 'application/wasm' };
const server = createServer((request, response) => {
  const path = decodeURIComponent(new URL(request.url, 'http://x').pathname);
  if (path === '/') return response.writeHead(200, { 'Content-Type': 'text/html' }).end(page);
  if (path === '/favicon.ico') return response.writeHead(204).end();
  if (path.startsWith('/model/')) return response.writeHead(200, { 'Content-Type': 'model/gltf-binary' }).end(models[path.slice(7)]);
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
  console.log(JSON.stringify(result, null, 1));
  if (result.error) throw new Error(result.error);
  const expected = { 'sixteen bits': 0, small: 0, all: Object.keys(KINDS).length - 2 };
  for (const [name, row] of Object.entries(result)) {
    const images = expected[name] ?? ODD[name]?.browser ?? 1;
    const broken = name === 'broken' || ODD[name]?.opens === false;
    const right = broken ? row.plain && row.aside === row.plain && row.url === row.plain : row.same && row.images === images;
    if (right) continue;
    console.error(`${name} is not right`);
    process.exitCode = 1;
  }
  if (!result.broken.plain) process.exitCode = 1;
  // Below the best quality colors are stored at half size, and each decoder spreads them over an edge in its own way.
  for (const quality of [0.5, 0.92, 1]) {
    const image = Buffer.from(await tab.evaluate(q => window.jpeg(q), quality));
    const row = await tab.evaluate(glb => window.compare(glb), [...pngModel([image])]);
    console.log(`JPEG of quality ${quality}`, JSON.stringify(row));
    if (row.before !== 0 || row.images !== 1 || row.mean > 1.5 || (quality === 1 && row.most > 2)) process.exitCode = 1;
  }
  await tab.exposeFunction('model', image => [...pngModel([Buffer.from(image)])]);
  for (const type of ['image/png', 'image/jpeg']) {
    const rows = await tab.evaluate(type => window.threads('model', type), type);
    for (const [name, row] of Object.entries(rows)) {
      console.log(`${type}, threads ${name}`, JSON.stringify(row));
      const [made, answers, here] = { 'as they are': [1, 1, 0], 'forbidden later': [1, 0, 1], 'that say nothing': [1, 0, 1], 'that take no image': [1, 0, 1], 'without an answer to give': [1, 0, 0] }[name] ?? [0, 0, 1];
      // Where the threads have no answer the engine decodes, and a JPEG image then differs a little.
      const right = type === 'image/png' ? row.plain && row.first : row.first || name === 'without an answer to give' && row.plain;
      if (!right || row.made !== made || row.answers !== answers || row.here !== here) process.exitCode = 1;
    }
  }
} finally { await browser.close(); server.close(); }
