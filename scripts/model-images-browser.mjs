// node scripts/model-images-browser.mjs [--chromium path] [--channel name] [--arg=--flag]
// Loads models with nine common and thirty odd kinds of PNG image twice in a real browser: decoded by the engine, and by the
// browser beside the main thread. Both scenes have to be written to the same GLB bytes, pixel for pixel.
// Counts the images that went each way, and compares what a broken file is said to be.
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
} finally { await browser.close(); server.close(); }
