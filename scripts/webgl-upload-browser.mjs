// node scripts/webgl-upload-browser.mjs [--chromium path] [--channel name] [--arg=--flag]
// Large textures go to WebGL2 straight from the memory of the module, as `ImageData`. This reads every
// level of such textures back from the card, in a real browser, and compares each byte with those of the
// other way, which the engine takes when the page has no `ImageData`: noise with every kind of
// alpha, in both color spaces, with smaller levels, and in a size that no level divides evenly.
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { extname, resolve, dirname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..'), args = process.argv.slice(2);
const value = name => { const i = args.indexOf('--' + name); return i < 0 ? undefined : args[i + 1]; };
const { chromium } = createRequire(resolve(root, 'benchmarks/rivals/run.mjs'))('playwright');

const page = `<!doctype html><script type=module>
import { initTria, TriaEngine, GpuRenderer } from '/packages/tria-web/dist/gpu.js';
const { ImageData } = globalThis, GL = WebGL2RenderingContext.prototype;
const ALPHAS = [0, 1, 127, 128, 254, 255];
const noise = (width, height) => {
  let a = 7;
  return new Uint8Array(4 * width * height).map((_, i) => {
    a ^= a << 13; a ^= a >>> 17; a ^= a << 5;
    return i % 4 === 3 ? ALPHAS[(a >>> 0) % ALPHAS.length] : a;
  });
};
const SIZES = [[512, 512], [512, 256], [300, 301], [128, 64]];
const run = async (straight) => {
  globalThis.ImageData = straight ? ImageData : class { constructor() { throw new Error('none here'); } };
  // Which textures were filled, and how.
  const filled = new Map(), { texSubImage2D } = GL;
  GL.texSubImage2D = function (...a) {
    const texture = this.getParameter(this.TEXTURE_BINDING_2D), image = a.at(-1) instanceof ImageData;
    if (texture) filled.set(texture, { ...filled.get(texture), [a[1]]: { size: [a[4], a[5]], image } });
    return texSubImage2D.apply(this, a);
  };
  try {
    const canvas = Object.assign(document.createElement('canvas'), { width: 256, height: 256 });
    const renderer = await GpuRenderer.create(canvas, { backend: 'webgl2', samples: 1 }), engine = new TriaEngine(256, 256);
    engine.camera.lookAt({ eye: [0, 0, 3], target: [0, 0, 0], up: [0, 1, 0], fovY: 0.9 });
    engine.lights.setSun([0.2, 0.3, 1], [3, 3, 3]);
    engine.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1 });
    const sheet = engine.geometries.create({ positions: [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], normals: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], uvs: [0, 1, 1, 1, 1, 0, 0, 0], indices: [0, 1, 2, 0, 2, 3] });
    const made = [];
    for (const [width, height] of SIZES) for (const colorSpace of ['srgb', 'linear']) {
      const data = noise(width, height), texture = engine.textures.create({ width, height, data }, { colorSpace });
      const material = colorSpace === 'srgb' ? { texture, unlit: true, alphaCutoff: 0.5 } : { metallicRoughnessTexture: texture };
      engine.scene.addMesh('sheet', sheet, engine.materials.create({ baseColor: [1, 1, 1, 1], ...material }), { position: [(made.length % 4 - 1.5) * 0.7, made.length < 4 ? 0.5 : -0.5, 0], scale: [0.3, 0.3, 0.3] });
      made.push({ width, height, colorSpace, data });
    }
    const errors = [];
    const stats = renderer.render(engine), gl = canvas.getContext('webgl2');
    for (let error; (error = gl.getError()) !== 0;) errors.push(error);
    const shown = new Uint8Array(4 * 256 * 256);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, null);
    gl.readPixels(0, 0, 256, 256, gl.RGBA, gl.UNSIGNED_BYTE, shown);
    const reader = gl.createFramebuffer(), rows = [];
    for (const [texture, levels] of filled) {
      const [width, height] = levels[0]?.size ?? [], known = made.filter(m => m.width === width && m.height === height);
      if (!known.length) continue;
      const bytes = [];
      for (const [level, { size: [w, h] }] of Object.entries(levels)) {
        const out = new Uint8Array(4 * w * h);
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER, reader);
        gl.framebufferTexture2D(gl.READ_FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, Number(level));
        gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, out);
        bytes.push(out);
      }
      const source = known.some(m => m.data.every((v, i) => v === bytes[0][i]));
      rows.push({ width, height, source, levels: bytes.length, images: Object.values(levels).filter(l => l.image).length, bytes });
    }
    renderer.free();
    engine.dispose();
    return { rows, errors, shown, drawn: stats.instances };
  } finally { GL.texSubImage2D = texSubImage2D; globalThis.ImageData = ImageData; }
};
const main = async () => {
  await initTria();
  const [now, before] = [await run(true), await run(false)];
  const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
  return {
    errors: [...now.errors, ...before.errors], drawn: [now.drawn, before.drawn], picture: same(now.shown, before.shown), colors: new Set(new Uint32Array(now.shown.buffer)).size,
    rows: now.rows.map(({ bytes, ...row }, i) => ({ ...row, imagesBefore: before.rows[i].images, same: bytes.length === before.rows[i].bytes.length && bytes.every((level, k) => same(level, before.rows[i].bytes[k])) })),
  };
};
main().then(r => window.result = r, e => window.result = { error: String(e?.stack ?? e) });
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
  const tab = await browser.newPage();
  await tab.goto(`http://127.0.0.1:${server.address().port}/`);
  await tab.waitForFunction(() => window.result, null, { timeout: 60000 });
  const result = await tab.evaluate(() => window.result);
  if (result.error) throw new Error(result.error);
  for (const row of result.rows) console.log(JSON.stringify(row));
  const { rows, ...rest } = result;
  console.log(JSON.stringify(rest));
  // Levels of 256 KiB and more take the new way: one of the first two sizes and of the third, none of the last.
  const ways = rows.every(r => r.images === (r.width >= 300 ? (r.width * r.height === 512 * 512 ? 2 : 1) : 0) && r.imagesBefore === 0);
  if (rest.errors.length || rows.length !== 8 || !rows.every(r => r.source && r.same && r.levels === 1 + Math.floor(Math.log2(Math.max(r.width, r.height)))) || !ways || !rest.picture || rest.colors < 1000 || rest.drawn.join() !== '8,8') process.exitCode = 1;
} finally { await browser.close(); server.close(); }
