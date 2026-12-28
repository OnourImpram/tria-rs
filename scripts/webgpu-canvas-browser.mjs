// node scripts/webgpu-canvas-browser.mjs [--chromium path] [--channel name]
// The canvas is configured as one that a page could shine through, because the browser then leaves
// out a pass of its own. This reads its texture back in a real browser and wants every pixel to
// be opaque on a solid ground, for each way a frame ends, with the colors of the longer way where a
// frame takes the short one. On a ground without opacity it wants the page to be seen, beside
// surfaces that look the same and edges that a browser can mix with the page.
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
// A scene without glass and effects is drawn to the canvas itself, the others by way of a picture that the last
// pass reads. A vignette too weak to see sends it there too.
const looks = { direct: { glass: false }, 'direct x4': { glass: false, samples: 4 }, plain: {}, 'plain x4': { samples: 4 }, general: { vignette: 0.8 }, fxaa: { fxaaEnabled: true }, bloom: { bloomEnabled: true } };
const W = 64, H = 48;
async function draw({ glass = true, samples = 1, ...effects }, opacity) {
  const canvas = Object.assign(document.createElement('canvas'), { width: W, height: H });
  const renderer = await GpuRenderer.create(canvas, { backend: 'webgpu', samples }), engine = new TriaEngine(W, H);
  engine.setClearColor([0.2, 0.4, 0.1, opacity]);
  engine.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1, ...effects });
  const mesh = engine.geometries.create({ positions: [-1, -1, 0, 1, -1, 0, 0, 1, 0], normals: [0, 0, 1, 0, 0, 1, 0, 0, 1], indices: [0, 1, 2] });
  engine.scene.addMesh('solid', mesh, engine.materials.create({ baseColor: [0.2, 0.05, 0.01, 1], roughness: 1 }), { position: [-1, 0, 0] });
  if (glass) engine.scene.addMesh('glass', mesh, engine.materials.create({ baseColor: [0, 0, 1, 0.5], blend: true }), { position: [1, 0, 0] });
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fovY: 0.9 });
  let passes = 0;
  const { beginRenderPass } = GPUCommandEncoder.prototype;
  GPUCommandEncoder.prototype.beginRenderPass = function (...a) { passes += 1; return beginRenderPass.apply(this, a); };
  renderer.render(engine);
  GPUCommandEncoder.prototype.beginRenderPass = beginRenderPass;
  const { device, texture, alphaMode } = canvas.__s, buffer = device.createBuffer({ size: 256 * H, usage: 9 }), encoder = device.createCommandEncoder();
  encoder.copyTextureToBuffer({ texture }, { buffer, bytesPerRow: 256 }, [W, H]);
  device.queue.submit([encoder.finish()]);
  await buffer.mapAsync(1);
  return { alphaMode, passes, bytes: new Uint8Array(buffer.getMappedRange().slice(0)) };
}
try {
  await initTria();
  const rows = [];
  for (const look of Object.keys(looks)) {
    const [open, solid, other] = [await draw(looks[look], 0), await draw(looks[look], 1), await draw({ vignette: 1e-9, ...looks[look] }, 1)];
    // Inside of a surface. At an edge Chromium takes the mean of four samples as they are encoded.
    const inside = i => [-256, -4, 4, 256].every(d => (other.bytes[i + d] ?? other.bytes[i]) === other.bytes[i]);
    const through = solid.bytes.filter((v, i) => i % 4 === 3 && v !== 255).length;
    // Seen through: the page in the corner, solid surfaces as before, no color above its opacity but for a glow.
    const ground = [...open.bytes.slice(0, 4)], cover = i => open.bytes[i - i % 4 + 3];
    const surfaces = open.bytes.filter((v, i) => cover(i) === 255).length / 4;
    const changed = look === 'bloom' ? 0 : open.bytes.filter((v, i) => cover(i) === 255 && Math.abs(v - solid.bytes[i]) > (look === 'fxaa' && !inside(i) ? 255 : 1)).length;
    const above = look === 'bloom' ? 0 : open.bytes.filter((v, i) => v > cover(i) + 1).length;
    const most = where => solid.bytes.reduce((m, v, i) => where(i) ? Math.max(m, Math.abs(v - other.bytes[i])) : m, 0);
    const apart = most(inside), edges = most(i => !inside(i));
    const colors = new Set(new Uint32Array(solid.bytes.buffer, 0, W * H)).size;
    const ok = through === 0 && ground[3] === 0 && (look === 'bloom' || Math.max(...ground) === 0) && surfaces > 100 && changed === 0 && above === 0 && open.passes > 1 && apart <= 1 && colors > 1 && other.passes > 1 && (solid.passes === 1) === look.startsWith('direct');
    rows.push({ look, alphaMode: solid.alphaMode, passes: solid.passes, through, ground, surfaces, changed, above, apart, edges, colors, ok });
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
