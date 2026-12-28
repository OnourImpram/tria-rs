// node points-latency.mjs [--count 1000000] [--rounds 3] [--frames 60] [--no-loop] [--channel chromium] [--chromium path] [--headed] [--offscreen] [--arg=--flag] [--out file]
// What a cloud of points costs on WebGPU with no engine at all: the way Tria.rs draws it, and one thing at a time done another way.
// The picture is the scene `points` of this benchmark: one pass into rgba16float with depth, and one onto the canvas.
import { chromium } from 'playwright';
import http from 'node:http';
import { readFileSync, writeFileSync } from 'node:fs';

const args = process.argv.slice(2), flag = n => args.includes('--' + n);
const value = (n, fallback) => { const i = args.indexOf('--' + n); return i < 0 ? fallback : args[i + 1]; };
const rounds = Number(value('rounds', 3)), frames = Number(value('frames', 60)), count = Number(value('count', 1000000));
const TRIA = { index: true, storage: true, layout: 'floats' };
const VARIANTS = {
  'nothing drawn': { ...TRIA, none: true },
  'like Tria.rs': TRIA,
  'no index': { ...TRIA, index: false },
  'uniform matrix': { ...TRIA, storage: false },
  'color in bytes': { ...TRIA, layout: 'bytes' },
  'two streams': { ...TRIA, layout: 'streams' },
  'no index, uniform': { ...TRIA, index: false, storage: false },
  'no index, uniform, bytes': { index: false, storage: false, layout: 'bytes' },
  'no index, uniform, streams': { index: false, storage: false, layout: 'streams' },
  'two submits': { ...TRIA, submits: 2 },
  'two submits, late canvas': { ...TRIA, submits: 2, late: true },
  'two submits, late, no index, uniform': { index: false, storage: false, layout: 'streams', submits: 2, late: true },
  'all, onto the canvas': { index: false, storage: false, layout: 'bytes', single: true },
};

async function page(v, count, frames) {
  const { cloud } = await import('/scenes.mjs'), { positions, colors, camera } = cloud(count);
  const canvas = document.querySelector('canvas'), adapter = await navigator.gpu.requestAdapter(), device = await adapter.requestDevice();
  const context = canvas.getContext('webgpu'), format = navigator.gpu.getPreferredCanvasFormat();
  context.configure({ device, format, alphaMode: 'opaque' });
  const upload = (data, usage) => { const b = device.createBuffer({ size: data.byteLength, usage: usage | 8 }); device.queue.writeBuffer(b, 0, data); return b; };
  const stride = v.layout === 'floats' ? 28 : 16, buffers = [];
  let layout;
  if (v.layout === 'streams') {
    buffers.push(upload(positions, 32), upload(colors, 32));
    layout = ['float32x3', 'float32x3'].map((format, i) => ({ arrayStride: 12, attributes: [{ format, offset: 0, shaderLocation: i }] }));
  } else {
    const data = new ArrayBuffer(stride * count), f = new Float32Array(data), b = new Uint8Array(data);
    for (let i = 0; i < count; i += 1) for (let k = 0; k < 4; k += 1) {
      if (k < 3) f[i * stride / 4 + k] = positions[3 * i + k];
      const c = k < 3 ? colors[3 * i + k] : 1;
      if (stride === 28) f[7 * i + 3 + k] = c; else b[16 * i + 12 + k] = Math.round(255 * Math.min(1, Math.max(0, c)));
    }
    buffers.push(upload(new Uint8Array(data), 32));
    layout = [{ arrayStride: stride, attributes: [{ format: 'float32x3', offset: 0, shaderLocation: 0 }, { format: stride === 28 ? 'float32x4' : 'unorm8x4', offset: 12, shaderLocation: 1 }] }];
  }
  const index = v.index ? upload(Uint32Array.from({ length: count }, (_, i) => i), 16) : null;
  // The numbers of a frame, the rows of the draws and the materials, as the engine keeps them.
  const globals = device.createBuffer({ size: 448, usage: 72 });
  const rows = new Float32Array(400); for (const k of [0, 5, 10, 15]) rows[k] = 1;
  const materials = new Float32Array(640).fill(1); materials.fill(0, 4, 8); materials[7] = -1;
  const module = device.createShaderModule({ code: `struct Globals { view_proj: mat4x4f, rest: array<vec4f, 24> }
    struct Material { base: vec4f, emissive: vec4f, rest: array<vec4f, 14> }
    @group(0) @binding(0) var<uniform> g: Globals;
    @group(0) @binding(1) var<storage, read> rows: array<vec4u>;
    @group(0) @binding(2) var<storage, read> materials: array<Material>;
    struct Out { @builtin(position) at: vec4f, @location(0) color: vec4f }
    fn row(i: u32) -> vec4f { return bitcast<vec4f>(rows[i]); }
    @vertex fn storage_vs(@location(0) p: vec3f, @location(1) c: vec4f, @builtin(instance_index) i: u32) -> Out {
      let b = i * 10u; let m = materials[rows[b + 8u].x];
      let color = m.base * c;
      return Out(g.view_proj * (mat4x4f(row(b), row(b + 1u), row(b + 2u), row(b + 3u)) * vec4f(p, 1.0)), vec4f(color.rgb + m.emissive.xyz, select(color.a, 1.0, m.emissive.w != -1.0)));
    }
    @vertex fn uniform_vs(@location(0) p: vec3f, @location(1) c: vec4f) -> Out { return Out(g.view_proj * vec4f(p, 1.0), c); }
    @fragment fn fs(o: Out) -> @location(0) vec4f { return o.color; }` });
  const entries = [{ binding: 0, visibility: 1, buffer: { type: 'uniform' } }, { binding: 1, visibility: 1, buffer: { type: 'read-only-storage' } }, { binding: 2, visibility: 1, buffer: { type: 'read-only-storage' } }].slice(0, v.storage ? 3 : 1);
  const groupLayout = device.createBindGroupLayout({ entries });
  const group = device.createBindGroup({ layout: groupLayout, entries: [globals, upload(rows, 128), upload(materials, 128)].slice(0, entries.length).map((buffer, binding) => ({ binding, resource: { buffer } })) });
  const points = device.createRenderPipeline({ layout: device.createPipelineLayout({ bindGroupLayouts: [groupLayout] }), vertex: { module, entryPoint: v.storage ? 'storage_vs' : 'uniform_vs', buffers: layout },
    fragment: { module, targets: [{ format: v.single ? format : 'rgba16float' }] }, primitive: { topology: 'point-list' }, depthStencil: { format: 'depth32float', depthWriteEnabled: true, depthCompare: 'less' } });
  const last = device.createShaderModule({ code: `@group(0) @binding(0) var t: texture_2d<f32>;
    @vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32(i & 1u) * 4.0 - 1.0, f32(i >> 1u) * 4.0 - 1.0, 0.0, 1.0); }
    @fragment fn fs(@builtin(position) p: vec4f) -> @location(0) vec4f { return sqrt(textureLoad(t, vec2i(p.xy), 0)); }` });
  const present = device.createRenderPipeline({ layout: 'auto', vertex: { module: last }, fragment: { module: last, targets: [{ format }] } });
  const size = [canvas.width, canvas.height], target = device.createTexture({ size, format: 'rgba16float', usage: 21 }), hdr = target.createView();
  const depth = device.createTexture({ size, format: 'depth32float', usage: 16 }).createView();
  const picture = device.createBindGroup({ layout: present.getBindGroupLayout(0), entries: [{ binding: 0, resource: hdr }] });
  const numbers = new Float32Array(112), eye = camera.eye[2], f = 1 / Math.tan(Math.PI / 8), aspect = size[0] / size[1], near = 0.1, far = 200;
  const frame = i => {
    const s = Math.sin(i * 0.006), c = Math.cos(i * 0.006), z = far / (near - far);
    // Column by column: a turn about y, the eye at a distance, a perspective.
    numbers.set([f / aspect * c, 0, z * s, -s, 0, f, 0, 0, -f / aspect * s, 0, z * c, -c, 0, 0, z * (near - eye), eye]);
    device.queue.writeBuffer(globals, 0, numbers);
    let encoder = device.createCommandEncoder(), view = v.late ? null : context.getCurrentTexture().createView();
    const pass = encoder.beginRenderPass({ colorAttachments: [{ view: v.single ? view : hdr, loadOp: 'clear', storeOp: 'store', clearValue: [0, 0, 0, 1] }], depthStencilAttachment: { view: depth, depthLoadOp: 'clear', depthStoreOp: 'discard', depthClearValue: 1 } });
    if (!v.none) {
      pass.setPipeline(points); pass.setBindGroup(0, group); buffers.forEach((b, k) => pass.setVertexBuffer(k, b));
      if (index) { pass.setIndexBuffer(index, 'uint32'); pass.drawIndexed(count); } else pass.draw(count);
    }
    pass.end();
    if (v.submits === 2) { device.queue.submit([encoder.finish()]); encoder = device.createCommandEncoder(); }
    if (!v.single) {
      view ??= context.getCurrentTexture().createView();
      const end = encoder.beginRenderPass({ colorAttachments: [{ view, loadOp: 'clear', storeOp: 'store', clearValue: [0, 0, 0, 1] }] });
      end.setPipeline(present); end.setBindGroup(0, picture); end.draw(3); end.end();
    }
    device.queue.submit([encoder.finish()]);
  };
  device.pushErrorScope('validation'); frame(0);
  const error = await device.popErrorScope(); if (error) throw new Error(error.message);
  // How many pixels the points cover, so that a way that draws nothing is seen.
  let lit = null;
  if (!v.single) {
    const back = device.createBuffer({ size: 8 * size[0] * size[1], usage: 9 }), encoder = device.createCommandEncoder();
    encoder.copyTextureToBuffer({ texture: target }, { buffer: back, bytesPerRow: 8 * size[0] }, size); device.queue.submit([encoder.finish()]);
    await back.mapAsync(1); const h = new Uint16Array(back.getMappedRange()); lit = 0;
    for (let i = 0; i < h.length; i += 4) lit += (h[i] | h[i + 1] | h[i + 2]) !== 0; back.destroy();
  }
  await device.queue.onSubmittedWorkDone();
  // As a page that draws does. With it the browser looks more often whether the card is done.
  if (!v.quiet) (function next() { requestAnimationFrame(next); })();
  const times = [];
  for (let i = 0; i < frames + 20; i += 1) {
    await new Promise(done => setTimeout(done, 0));
    const start = performance.now();
    frame(i);
    await device.queue.onSubmittedWorkDone();
    if (i >= 20) times.push(performance.now() - start);
  }
  times.sort((a, b) => a - b);
  return { lit, p5: times[Math.floor(times.length * 0.05)], p50: times[times.length >> 1], p95: times[Math.floor(times.length * 0.95)], device: adapter.info.vendor + ' ' + adapter.info.architecture };
}

const headers = { 'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Embedder-Policy': 'require-corp' };
const server = http.createServer((request, response) => request.url === '/scenes.mjs'
  ? response.writeHead(200, { ...headers, 'Content-Type': 'text/javascript' }).end(readFileSync(new URL('src/scenes.mjs', import.meta.url)))
  : response.writeHead(200, { ...headers, 'Content-Type': 'text/html' }).end('<canvas width=800 height=600></canvas>'));
await new Promise(done => server.listen(0, '127.0.0.1', done));
const runs = Object.fromEntries(Object.keys(VARIANTS).map(name => [name, []]));
for (let r = 0; r < rounds; r += 1) for (const [name, variant] of Object.entries(VARIANTS)) {
  const browser = await chromium.launch({ headless: !flag('headed'), ...(value('channel') ? { channel: value('channel') } : {}), ...(value('chromium') ? { executablePath: value('chromium') } : {}),
    args: ['--disable-frame-rate-limit', '--disable-gpu-vsync', ...args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6))] });
  try {
    const tab = await browser.newPage({ viewport: { width: 820, height: 620 } });
    if (flag('offscreen')) await tab.addInitScript(readFileSync(new URL('offscreen-webgpu.js', import.meta.url), 'utf8'));
    await tab.goto(`http://127.0.0.1:${server.address().port}/`);
    runs[name].push(await tab.evaluate(`(${page})(${JSON.stringify({ ...variant, quiet: flag('no-loop') })}, ${count}, ${frames})`));
  } catch (error) { runs[name].push({ error: String(error).slice(0, 300) }); } finally { await browser.close(); }
}
server.close();
for (const [name, all] of Object.entries(runs)) console.log(name.padEnd(28), all.map(r => r.error ?? `${r.p50.toFixed(2)} [${r.p5.toFixed(2)}, ${r.p95.toFixed(2)}]`).join('  '), 'lit', all[0]?.lit, all[0]?.device ?? '');
if (value('out')) writeFileSync(value('out'), JSON.stringify({ count, runs }, null, 1));
