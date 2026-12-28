// node frame-latency.mjs [--rounds 3] [--frames 60] [--channel chromium] [--chromium path] [--headed] [--offscreen] [--arg=--flag] [--out file]
// How long an almost empty WebGPU frame takes until `onSubmittedWorkDone`, with no engine at all: one pass
// into an rgba16float picture and one onto the canvas, and one thing at a time done as another engine does it.
// All engines of this benchmark but one needed about 2 ms more than that for a frame with nothing in it.
import { chromium } from 'playwright';
import http from 'node:http';
import { readFileSync, writeFileSync } from 'node:fs';

const args = process.argv.slice(2), flag = n => args.includes('--' + n);
const value = (n, fallback) => { const i = args.indexOf('--' + n); return i < 0 ? fallback : args[i + 1]; };
const rounds = Number(value('rounds', 3)), frames = Number(value('frames', 60));
const VARIANTS = {
  plain: {},
  'uniform write': { write: true },
  'premultiplied canvas': { alphaMode: 'premultiplied' },
  'canvas can be copied': { usage: 17 },
  'two submits': { split: true },
  'two submits, late canvas': { split: true, late: true },
  'all features': { features: true },
  'compatibility adapter': { compatibility: true },
  'high performance adapter': { high: true },
  'no depth': { flat: true },
  'canvas only': { single: true },
  'empty second submit': { trailing: true },
  'animation loop beside': { loop: true },
  'like three.js': { alphaMode: 'premultiplied', usage: 17, split: true, late: true, features: true, compatibility: true, loop: true },
};

async function page(variant, frames) {
  const v = variant, canvas = document.querySelector('canvas');
  const adapter = await navigator.gpu.requestAdapter({ ...(v.compatibility ? { featureLevel: 'compatibility' } : {}), ...(v.high ? { powerPreference: 'high-performance' } : {}) });
  const device = await adapter.requestDevice(v.features ? { requiredFeatures: [...adapter.features] } : {});
  const context = canvas.getContext('webgpu'), format = navigator.gpu.getPreferredCanvasFormat();
  context.configure({ device, format, usage: v.usage ?? 16, alphaMode: v.alphaMode ?? 'opaque' });
  const module = device.createShaderModule({ code: `@group(0) @binding(0) var t: texture_2d<f32>;
    @vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32(i & 1u) * 4.0 - 1.0, f32(i >> 1u) * 4.0 - 1.0, 0.0, 1.0); }
    @fragment fn fs(@builtin(position) p: vec4f) -> @location(0) vec4f { return sqrt(textureLoad(t, vec2i(p.xy), 0)); }` });
  const pipeline = device.createRenderPipeline({ layout: 'auto', vertex: { module }, fragment: { module, targets: [{ format }] } });
  const size = [canvas.width, canvas.height];
  const hdr = device.createTexture({ size, format: 'rgba16float', usage: 20 }).createView();
  const depth = device.createTexture({ size, format: 'depth32float', usage: 16 }).createView();
  const group = device.createBindGroup({ layout: pipeline.getBindGroupLayout(0), entries: [{ binding: 0, resource: hdr }] });
  const buffer = device.createBuffer({ size: 448, usage: 72 }), numbers = new Float32Array(112);
  const frame = i => {
    let view = v.late ? null : context.getCurrentTexture().createView();
    if (v.write) { numbers[0] = i; device.queue.writeBuffer(buffer, 0, numbers); }
    let encoder = device.createCommandEncoder();
    if (!v.single) {
      encoder.beginRenderPass({ colorAttachments: [{ view: hdr, loadOp: 'clear', storeOp: 'store', clearValue: [0.1, 0.2, (i % 60) / 60, 1] }],
        ...(v.flat ? {} : { depthStencilAttachment: { view: depth, depthLoadOp: 'clear', depthStoreOp: 'discard', depthClearValue: 1 } }) }).end();
      if (v.split) { device.queue.submit([encoder.finish()]); encoder = device.createCommandEncoder(); }
    }
    view ??= context.getCurrentTexture().createView();
    const pass = encoder.beginRenderPass({ colorAttachments: [{ view, loadOp: 'clear', storeOp: 'store', clearValue: [0, 0, 0, 1] }] });
    if (!v.single) { pass.setPipeline(pipeline); pass.setBindGroup(0, group); pass.draw(3); }
    pass.end();
    device.queue.submit([encoder.finish()]);
    if (v.trailing) device.queue.submit([device.createCommandEncoder().finish()]);
  };
  // A page that draws asks for the next picture all the time, and with that the browser looks more often whether the card is done.
  if (v.loop) (function next() { requestAnimationFrame(next); })();
  const times = [];
  for (let i = 0; i < frames + 20; i += 1) {
    await new Promise(done => setTimeout(done, 0));
    const start = performance.now();
    frame(i);
    await device.queue.onSubmittedWorkDone();
    if (i >= 20) times.push(performance.now() - start);
  }
  times.sort((a, b) => a - b);
  return { p5: times[Math.floor(times.length * 0.05)], p50: times[times.length >> 1], p95: times[Math.floor(times.length * 0.95)], device: adapter.info.vendor + ' ' + adapter.info.architecture };
}

const server = http.createServer((request, response) => response.writeHead(200, { 'Content-Type': 'text/html', 'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Embedder-Policy': 'require-corp' }).end('<canvas width=800 height=600></canvas>'));
await new Promise(done => server.listen(0, '127.0.0.1', done));
const runs = Object.fromEntries(Object.keys(VARIANTS).map(name => [name, []]));
for (let r = 0; r < rounds; r += 1) for (const [name, variant] of Object.entries(VARIANTS)) {
  const browser = await chromium.launch({ headless: !flag('headed'), ...(value('channel') ? { channel: value('channel') } : {}), ...(value('chromium') ? { executablePath: value('chromium') } : {}),
    args: ['--disable-frame-rate-limit', '--disable-gpu-vsync', ...args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6))] });
  try {
    const tab = await browser.newPage({ viewport: { width: 820, height: 620 } });
    if (flag('offscreen')) await tab.addInitScript(readFileSync(new URL('offscreen-webgpu.js', import.meta.url), 'utf8'));
    await tab.goto(`http://127.0.0.1:${server.address().port}/`);
    runs[name].push(await tab.evaluate(`(${page})(${JSON.stringify(variant)}, ${frames})`));
  } catch (error) { runs[name].push({ error: String(error).slice(0, 300) }); } finally { await browser.close(); }
}
server.close();
for (const [name, all] of Object.entries(runs)) console.log(name.padEnd(26), all.map(r => r.error ?? `${r.p50.toFixed(2)} [${r.p5.toFixed(2)}, ${r.p95.toFixed(2)}]`).join('  '), all[0]?.device ?? '');
if (value('out')) writeFileSync(value('out'), JSON.stringify(runs, null, 1));
