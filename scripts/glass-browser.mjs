// node scripts/glass-browser.mjs [--chromium path] [--channel name]
// Glass that shows the scene behind it, in a real browser on WebGL2 and on WebGPU, with one sample
// and with four. The native tests know what the glass has to look like. This wants both to draw it
// and to agree, because wgpu stops at limits of WebGL2 that no native test meets.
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
const W = 160, H = 96;
async function draw(backend, samples, glass) {
  const canvas = Object.assign(document.createElement('canvas'), { width: W, height: H });
  const renderer = await GpuRenderer.create(canvas, { backend, samples, glass }), engine = new TriaEngine(W, H);
  engine.setClearColor([0.05, 0.1, 0.2, 1]);
  engine.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1 });
  const material = options => engine.materials.create(options);
  for (let i = 0; i < 9; i++) {
    const baseColor = [[0.9, 0.2, 0.1, 1], [0.9, 0.8, 0.2, 1], [0.1, 0.4, 0.9, 1]][i % 3];
    engine.scene.addPrimitive('bar' + i, 'box', material({ baseColor, unlit: true }), { position: [(i - 4) * 0.7, 0, -2], scale: [0.45, 6, 0.2] });
  }
  [{ roughness: 0, thickness: 0.8 }, { roughness: 0.5 }, { roughness: 0.1, thickness: 1, attenuationColor: [0.2, 0.8, 0.5], attenuationDistance: 0.7 }].forEach((look, i) =>
    engine.scene.addPrimitive('ball' + i, 'sphere', material({ baseColor: [1, 1, 1, 1], transmission: 1, ...look }), { position: [(i - 1) * 1.2, 0, 0] }));
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fovY: 0.7 });
  for (let i = 0; i < 2; i++) renderer.render(engine);
  let bytes = new Uint8Array(W * H * 4);
  if (backend === 'webgl2') {
    const gl = canvas.getContext('webgl2'), rows = new Uint8Array(bytes.length);
    gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, rows);
    for (let y = 0; y < H; y++) bytes.set(rows.subarray((H - 1 - y) * W * 4, (H - y) * W * 4), y * W * 4);
    if (gl.getError()) throw new Error('WebGL2 reports an error');
  } else {
    const { device, texture } = canvas.__s, row = 256 * Math.ceil(W / 64), buffer = device.createBuffer({ size: row * H, usage: 9 }), encoder = device.createCommandEncoder();
    encoder.copyTextureToBuffer({ texture }, { buffer, bytesPerRow: row }, [W, H]);
    device.queue.submit([encoder.finish()]);
    await buffer.mapAsync(1);
    const all = new Uint8Array(buffer.getMappedRange()), swap = texture.format.startsWith('bgra');
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) for (let c = 0; c < 4; c++) bytes[(y * W + x) * 4 + c] = all[y * row + x * 4 + (swap && c < 3 ? 2 - c : c)];
  }
  renderer.free(); engine.dispose();
  return bytes;
}
const far = (a, b, by) => { let n = 0; for (let i = 0; i < a.length; i += 4) n += [0, 1, 2].some(c => Math.abs(a[i + c] - b[i + c]) > by); return n; };
try {
  await initTria();
  const rows = [];
  for (const samples of [1, 4]) {
    const [gl, gpu, veil] = [await draw('webgl2', samples, 'scene'), await draw('webgpu', samples, 'scene'), await draw('webgl2', samples, 'veil')];
    // Four samples differ at edges where a processor draws, because WebGL2 keeps one sample there.
    // One sample may fall on the other side of an edge, because WebGL2 draws the picture from below.
    const edge = i => [-W, -1, 1, W].some(d => [0, 1, 2].some(c => Math.abs((gl[(i + d) * 4 + c] ?? gl[i * 4 + c]) - gl[i * 4 + c]) > 10));
    const at = Array.from({ length: W * H }, (_, i) => edge(i)), inside = gpu.map((v, i) => at[i >> 2] ? gl[i] : v);
    const apart = far(gl, inside, samples === 1 ? 6 : 30), beside = samples === 1 ? far(gl, gpu, 6) - apart : 0, glass = far(gl, veil, 12);
    rows.push({ samples, edges: at.reduce((n, v) => n + v, 0), apart, beside, glass, ok: apart <= (samples === 1 ? 8 : 80) && beside <= 200 && glass > 1200 });
  }
  window.result = { rows };
} catch (error) { window.result = { error: String(error.stack ?? error) }; }
</script>`;

const types = { '.js': 'text/javascript', '.wasm': 'application/wasm' };
const server = createServer((request, response) => {
  const { pathname } = new URL(request.url, 'http://x');
  if (pathname === '/') return response.writeHead(200, { 'Content-Type': 'text/html' }).end(page);
  const file = resolve(root, '.' + decodeURIComponent(pathname));
  try {
    if (!file.startsWith(root + sep)) throw new Error('outside');
    const body = readFileSync(file);
    response.writeHead(200, { 'Content-Type': types[extname(file)] ?? 'application/octet-stream' }).end(body);
  } catch { response.writeHead(404).end(); }
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const browser = await chromium.launch({
  ...(value('chromium') ? { executablePath: value('chromium') } : {}), ...(value('channel') ? { channel: value('channel') } : {}),
  args: ['--no-sandbox', '--enable-unsafe-webgpu', ...(value('channel') ? [] : ['--enable-unsafe-swiftshader', '--use-webgpu-adapter=swiftshader']), ...args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6))],
});
let result;
try {
  const tab = await browser.newPage();
  // Its stand-in for the canvas keeps the texture, which the page can then read.
  await tab.addInitScript(readFileSync(resolve(root, 'benchmarks/rivals/offscreen-webgpu.js'), 'utf8'));
  await tab.goto(`http://127.0.0.1:${server.address().port}/`);
  await tab.waitForFunction(() => window.result, null, { timeout: 120000 });
  result = await tab.evaluate(() => window.result);
} finally { await browser.close(); server.close(); }
if (result.error) console.error(result.error);
for (const row of result.rows ?? []) console.log(JSON.stringify(row));
process.exitCode = result.rows?.every(row => row.ok) ? 0 : 1;
