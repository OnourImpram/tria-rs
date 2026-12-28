// node scripts/webgl-materials-browser.mjs [--chromium path] [--channel name] [--out picture.png]
// Draws one sheet for each kind of material with WebGL2 in a real browser and compares the middle
// of every sheet with the CPU renderer, in one frame, before and after a change of size. The kinds use
// different variants of the lit shader, and a canvas counts its rows from the bottom, so a wrong
// program or a picture that stands on its head shows here and nowhere in the native tests.
// It also counts the copies of whole frames to the canvas, which only the first frame of a size may
// need, and looks whether the context does as it is told after `free()`: a new wgpu may change both.
import { createServer } from 'node:http';
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { extname, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..'), args = process.argv.slice(2);
const value = name => { const i = args.indexOf('--' + name); return i < 0 ? undefined : args[i + 1]; };
const { chromium } = createRequire(resolve(root, 'benchmarks/rivals/run.mjs'))('playwright');

const page = `<!doctype html><script type=module>
import { initTria, TriaEngine, GpuRenderer } from '/packages/tria-web/dist/gpu.js';
let copies = 0;
const { blitFramebuffer } = WebGL2RenderingContext.prototype;
WebGL2RenderingContext.prototype.blitFramebuffer = function (...a) {
  if (this.getParameter(this.DRAW_FRAMEBUFFER_BINDING) === null) copies += 1;
  blitFramebuffer.apply(this, a);
};
const run = async () => {
  await initTria();
  const canvas = document.createElement('canvas');
  document.body.append(canvas);
  [canvas.width, canvas.height] = [400, 300];
  const renderer = await GpuRenderer.create(canvas, { backend: 'webgl2', samples: 1 });
  const engine = new TriaEngine(400, 300);
  engine.setClearColor([0.05, 0.1, 0.2, 1]);
  engine.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1 });
  engine.lights.setSun([0, 0, 1], [2, 2, 2]);
  engine.lights.setAmbient([0.2, 0.2, 0.2]);
  engine.camera.lookAt({ eye: [0, 0, 5], target: [0, 0, 0], up: [0, 1, 0], fovY: 0.9 });
  const color = (r, g, b, a = 255, options = {}) => engine.textures.create({ width: 2, height: 2, data: new Uint8Array([r, g, b, a, r, g, b, a, r, g, b, a, r, g, b, a]) }, options);
  // This one goes to the card another way, straight from the memory of the module.
  const large = (...pixel) => engine.textures.create({ width: 512, height: 256, data: new Uint8Array(4 * 512 * 256).map((_, i) => pixel[i % 4]) });
  const kinds = [
    ['plain', { baseColor: [0.8, 0.1, 0.1, 1], roughness: 0.9 }],
    ['texture', { baseColor: [1, 1, 1, 1], roughness: 0.9, texture: large(30, 200, 60, 255) }],
    ['unlit', { baseColor: [0.1, 0.3, 0.9, 1], unlit: true }],
    ['unlit texture', { baseColor: [1, 1, 1, 1], unlit: true, texture: color(230, 180, 20) }],
    ['emissive texture', { baseColor: [0, 0, 0, 1], roughness: 1, emissive: [1, 1, 1], emissiveTexture: color(150, 20, 200) }],
    ['metal texture', { baseColor: [0.9, 0.6, 0.2, 1], roughness: 1, metallic: 1, metallicRoughnessTexture: color(0, 200, 120, 255, { colorSpace: 'linear' }) }],
    ['normal texture', { baseColor: [0.6, 0.6, 0.6, 1], roughness: 0.9, normalTexture: color(210, 128, 220, 255, { colorSpace: 'linear' }) }],
    ['cut out', { baseColor: [0.2, 0.9, 0.9, 1], alphaCutoff: 0.5, texture: color(255, 255, 255, 20) }],
    ['glass', { baseColor: [1, 1, 1, 1], blend: true, roughness: 0.9, texture: large(230, 170, 25, 128) }],
    ['adds light', { baseColor: [0.6, 0.2, 0.4, 0.5], unlit: true, blending: 'add' }],
    ['filters', { baseColor: [0.9, 0.2, 0.1, 0.8], unlit: true, blending: 'multiply' }],
  ];
  const sheet = engine.geometries.create({
    positions: [-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0], normals: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1],
    uvs: [0, 1, 1, 1, 1, 0, 0, 0], indices: [0, 1, 2, 0, 2, 3],
  });
  const places = kinds.map((_, i) => [(i % 4 - 1.5) * 1.2, 1.3 - Math.floor(i / 4) * 1.3, 0]);
  kinds.forEach(([name, options], i) => engine.scene.addMesh(name, sheet, engine.materials.create(options), { position: places[i] }));
  const copy = document.createElement('canvas'), out = [];
  for (const [width, height] of [[400, 300], [400, 300], [320, 260], [320, 260]]) {
    if (canvas.width !== width) renderer.resize(width, height);
    copies = 0;
    renderer.render(engine);
    const copied = copies;
    [copy.width, copy.height] = [width, height];
    const context = copy.getContext('2d', { willReadFrequently: true });
    context.drawImage(canvas, 0, 0);
    const gpu = context.getImageData(0, 0, width, height).data, pixels = engine.renderCpu();
    let worst = 0, at = -1, wrong = 0;
    for (let i = 0; i < width * height; i += 1) {
      const d = Math.max(...[0, 1, 2].map(c => Math.abs(gpu[4 * i + c] - pixels[4 * i + c])));
      if (d > 8) wrong += 1;
      if (d > worst) { worst = d; at = i; }
    }
    const colors = new Set();
    for (let i = 0; i < width * height; i += 7) colors.add((pixels[4 * i] >> 4) + ',' + (pixels[4 * i + 1] >> 4) + ',' + (pixels[4 * i + 2] >> 4));
    out.push({ width, height, copied, worst, at: [at % width, Math.floor(at / width)], wrong: wrong / (width * height), colors: colors.size, picture: copy.toDataURL() });
  }
  const gl = canvas.getContext('webgl2'), mine = gl.createFramebuffer(), texture = gl.createTexture();
  renderer.free();
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, 8, 8);
  gl.bindFramebuffer(gl.FRAMEBUFFER, mine);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
  gl.drawBuffers([gl.COLOR_ATTACHMENT0]);
  gl.disable(gl.SCISSOR_TEST);
  gl.colorMask(true, true, true, true);
  gl.clearColor(1, 0, 1, 1);
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null);
  gl.blitFramebuffer(0, 0, 8, 8, 0, 0, 8, 8, gl.COLOR_BUFFER_BIT, gl.NEAREST);
  const context = copy.getContext('2d');
  context.drawImage(canvas, 0, 0);
  return { rows: out, afterFree: [...context.getImageData(2, copy.height - 3, 1, 1).data] };
};
run().then(r => window.result = r, e => window.result = { error: String(e?.stack ?? e) });
</script>`;
const types = { '.js': 'text/javascript', '.wasm': 'application/wasm', '.mjs': 'text/javascript' };
const server = createServer((request, response) => {
  const path = new URL(request.url, 'http://x').pathname;
  if (path === '/') return response.writeHead(200, { 'Content-Type': 'text/html' }).end(page);
  if (path === '/favicon.ico') return response.writeHead(204).end();
  let file;
  try { file = readFileSync(resolve(root, '.' + path)); } catch { return response.writeHead(404).end(); }
  response.writeHead(200, { 'Content-Type': types[extname(path)] ?? 'application/octet-stream' }).end(file);
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const browser = await chromium.launch({
  ...(value('channel') ? { channel: value('channel') } : {}), ...(value('chromium') ? { executablePath: value('chromium') } : {}),
  args: ['--no-sandbox', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', ...args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6))],
});
try {
  const tab = await browser.newPage(), errors = [];
  // Chromium warns that this page waits for its own `readPixels`, which it has to.
  const expected = text => /GL Driver Message .*Performance.*ReadPixels/s.test(text);
  tab.on('console', m => { if ((m.type() === 'error' || m.type() === 'warning') && !expected(m.text())) errors.push(m.text()); });
  await tab.goto(`http://127.0.0.1:${server.address().port}/`);
  await tab.waitForFunction(() => window.result, null, { timeout: 60000 });
  const result = await tab.evaluate(() => window.result);
  if (result.error) throw new Error(result.error);
  if (value('out')) writeFileSync(value('out'), Buffer.from(result.rows.at(-1).picture.split(',')[1], 'base64'));
  const { afterFree } = result, rows = result.rows.map(({ picture, ...row }) => row);
  console.log(JSON.stringify({ rows, afterFree, errors }, null, 1));
  // Edges of sheets differ by a pixel between the two renderers, their insides do not.
  const pictures = rows.every(r => r.wrong <= 0.012 && r.colors >= 8);
  if (errors.length || !pictures || rows.map(r => r.copied).join() !== '1,0,1,0' || afterFree.join() !== '255,0,255,255') process.exitCode = 1;
} finally { await browser.close(); server.close(); }
