// Runs one scene in one engine and leaves the result in `window.result`.
import { WIDTH, HEIGHT } from './scenes.mjs';

const query = new URLSearchParams(location.search);
const get = (name, fallback) => query.get(name) ?? fallback;
const engine = get('engine'), backend = get('backend'), scene = get('scene'), count = Number(get('count', 0));
const warm = Number(get('warm', 20)), frames = Number(get('frames', 60)), counting = get('counting', '0') === '1';
const canvas = document.querySelector('canvas');
canvas.width = WIDTH;
canvas.height = HEIGHT;

const seen = { gl: null, device: null, adapter: null, memory: [] };
const counts = { draws: 0, submits: 0, uploadBytes: 0, uploadCalls: 0, bufferBytes: 0, textureTexels: 0, passes: 0 };
spy();

const percentile = (values, p) => { const v = [...values].sort((a, b) => a - b); return v[Math.min(v.length - 1, Math.ceil(p * v.length) - 1)]; };
const round = v => Math.round(v * 1000) / 1000;

async function finished() {
  if (seen.device) return seen.device.queue.onSubmittedWorkDone();
  // Of the canvas, whichever framebuffer the engine left bound for reading.
  const { gl } = seen, before = gl.getParameter(gl.READ_FRAMEBUFFER_BINDING);
  gl.bindFramebuffer(gl.READ_FRAMEBUFFER, null);
  gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
  gl.bindFramebuffer(gl.READ_FRAMEBUFFER, before);
}

/** The device of the context that this engine drew with, not of another page before it. */
function drawnBy() {
  if (seen.device) return { api: 'webgpu', ...seen.adapter };
  const info = seen.gl.getExtension('WEBGL_debug_renderer_info');
  return { api: 'webgl2', renderer: seen.gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : seen.gl.RENDERER) };
}

/** One turn of the event loop. The wait for WebGL2 is not one, and without it the answers of the workers that sort splats never arrive. */
const turn = (ms = 0) => new Promise(done => setTimeout(done, ms));

/** Draws one time again until such answers are in, or an engine is measured or pictured with no splats or an old order. */
async function settle(app, time) { for (let i = 0; i < 3; i += 1) { app.frame(time); await finished(); await turn(60); } }

async function main() {
  const model = get('model') ? await (await fetch(get('model'))).arrayBuffer() : undefined;
  const t0 = performance.now();
  const splats = scene === 'splats' && engine !== 'tria';
  const file = new URL(`./${splats ? engine + '-splats' : engine === 'three' ? `three-${backend === 'webgpu' ? 'webgpu' : 'webgl'}` : engine}.js`, location.href).href;
  const adapter = await import(file);
  const t1 = performance.now();
  const app = await adapter.start({ canvas, backend, scene, count, model, width: WIDTH, height: HEIGHT });
  const t2 = performance.now();
  app.frame(0);
  await finished();
  const t3 = performance.now();
  // For a profiler, which ends here. It counts for nothing: the next clock is read in the warm frames.
  await window.afterFirstFrame?.();
  const step = 1 / 60;
  let n = 1;
  // A page that draws asks for the next picture all the time. On WebGPU the browser then looks more often whether
  // the card is done. three.js does it by itself.
  if (backend === 'webgpu' && !get('noloop')) (function next() { requestAnimationFrame(next); })();
  const cpu = [], total = [], early = [];
  for (let i = 0; i < warm; i += 1, n += 1) { await turn(); const a = performance.now(); app.frame(n * step); await finished(); early.push(performance.now() - a); }
  await settle(app, (n - 1) * step);
  if (counting) for (const key of ['draws', 'submits', 'uploadBytes', 'uploadCalls', 'passes']) counts[key] = 0;
  for (let i = 0; i < frames; i += 1, n += 1) {
    await turn();
    const a = performance.now();
    app.frame(n * step);
    const b = performance.now();
    await finished();
    cpu.push(b - a);
    total.push(performance.now() - b + (b - a));
  }
  // Called from outside after a collection, so that waste which only waits for one does not count.
  window.memory = () => ({ jsHeap: performance.memory?.usedJSHeapSize ?? null, wasm: seen.memory.reduce((sum, m) => sum + m.buffer.byteLength, 0) });
  window.app = app;
  const counted = { ...counts };
  // The picture is always the one of time 1.
  await settle(app, 1);
  app.frame(1);
  const picture = await grab();
  return {
    engine, version: adapter.version, backend, scene, count, variant: app.variant, drawnBy: drawnBy(),
    load: { import: round(t1 - t0), start: round(t2 - t1), firstFrame: round(t3 - t2), total: round(t3 - t0) },
    cpu: { p50: round(percentile(cpu, 0.5)), p95: round(percentile(cpu, 0.95)) },
    complete: { p50: round(percentile(total, 0.5)), p95: round(percentile(total, 0.95)) },
    series: { early: early.map(round), cpu: cpu.map(round), complete: total.map(round) },
    ...(counting ? { counts: { draws: counted.draws / frames, submits: counted.submits / frames, passes: counted.passes / frames, uploadBytes: Math.round(counted.uploadBytes / frames), uploadCalls: counted.uploadCalls / frames, bufferBytes: counted.bufferBytes, textureTexels: counted.textureTexels } } : {}),
    picture,
  };
}

/** Finds the device or context of the engine, and in a counting run also what it sends. */
function spy() {
  const getContext = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind, ...rest) {
    const context = getContext.call(this, kind, ...rest);
    if (this === canvas && kind === 'webgl2') seen.gl = context;
    return context;
  };
  for (const name of ['instantiate', 'instantiateStreaming']) {
    const real = WebAssembly[name];
    WebAssembly[name] = async function (...a) {
      const out = await real.apply(this, a);
      for (const item of Object.values((out.instance ?? out).exports)) if (item instanceof WebAssembly.Memory) seen.memory.push(item);
      return out;
    };
  }
  const wrap = (proto, name, before) => { const real = proto[name]; if (real) proto[name] = function (...a) { before.apply(this, a); return real.apply(this, a); }; };
  if (globalThis.GPUAdapter) {
    const request = GPUAdapter.prototype.requestDevice;
    GPUAdapter.prototype.requestDevice = async function (...a) {
      const device = await request.apply(this, a);
      seen.device = device;
      const { vendor, architecture, device: name, description, isFallbackAdapter = null } = this.info ?? {};
      seen.adapter = { vendor, architecture, device: name, description, isFallbackAdapter };
      device.addEventListener('uncapturederror', e => console.error('GPU error: ' + e.error.message));
      return device;
    };
  }
  if (!counting) return;
  const size = (data, start, length) => { if (data == null) return 0; if (typeof data === 'number') return 0; const unit = data.BYTES_PER_ELEMENT ?? 1; return length ? length * unit : data.byteLength - (start ?? 0) * unit; };
  // What an image, a canvas or a frame of a video has to give, as four bytes a pixel.
  const pixelsOf = image => 4 * (image.displayWidth ?? image.naturalWidth ?? image.width) * (image.displayHeight ?? image.naturalHeight ?? image.height);
  const upload = bytes => { counts.uploadCalls += 1; counts.uploadBytes += bytes; };
  if (globalThis.GPUQueue) {
    const draw = () => { counts.draws += 1; };
    for (const proto of [GPURenderPassEncoder.prototype, GPURenderBundleEncoder.prototype]) for (const name of ['draw', 'drawIndexed', 'drawIndirect', 'drawIndexedIndirect']) wrap(proto, name, draw);
    wrap(GPUQueue.prototype, 'submit', () => { counts.submits += 1; });
    wrap(GPUQueue.prototype, 'writeBuffer', (buffer, offset, data, start, length) => upload(size(data, start, length)));
    wrap(GPUQueue.prototype, 'writeTexture', (to, data) => upload(data.byteLength));
    wrap(GPUQueue.prototype, 'copyExternalImageToTexture', ({ source }) => upload(pixelsOf(source)));
    const range = GPUBuffer.prototype.getMappedRange;
    GPUBuffer.prototype.getMappedRange = function (...a) { const out = range.apply(this, a); if (!(this.usage & GPUBufferUsage.MAP_READ)) upload(out.byteLength); return out; };
    wrap(GPUDevice.prototype, 'createBuffer', d => { counts.bufferBytes += d.size; });
    wrap(GPUDevice.prototype, 'createTexture', d => { const s = d.size, [w, h = 1, l = 1] = Array.isArray(s) ? s : [s.width, s.height, s.depthOrArrayLayers]; counts.textureTexels += w * h * l * (d.sampleCount ?? 1); });
    wrap(GPUCommandEncoder.prototype, 'beginRenderPass', () => { counts.passes += 1; });
  }
  const GL = WebGL2RenderingContext.prototype;
  for (const name of ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements']) wrap(GL, name, () => { counts.draws += 1; });
  wrap(GL, 'bufferData', (target, data, usage, start, length) => { const bytes = typeof data === 'number' ? data : size(data, start, length); counts.bufferBytes += bytes; if (typeof data !== 'number') upload(bytes); });
  wrap(GL, 'bufferSubData', (target, offset, data, start, length) => upload(size(data, start, length)));
  for (const name of ['texImage2D', 'texSubImage2D', 'texImage3D', 'texSubImage3D']) wrap(GL, name, (...a) => { const data = a.find(x => typeof x === 'object' && x !== null); if (data) upload(ArrayBuffer.isView(data) ? data.byteLength : pixelsOf(data)); });
  wrap(GL, 'texStorage2D', (t, levels, f, w, h) => { counts.textureTexels += w * h; });
  for (const name of Object.getOwnPropertyNames(GL)) {
    if (/^uniform(Matrix)?\d(x\d)?u?[fi]v$/.test(name)) wrap(GL, name, (...a) => upload(4 * (a.find(x => x?.length) ?? []).length));
    else if (/^uniform\d(u?i|f)$/.test(name)) wrap(GL, name, (...a) => upload(4 * (a.length - 1)));
  }
}

/** The canvas as a PNG, WebGPU through a copy of its texture where the page has the offscreen stand-in. */
async function grab() {
  if (globalThis.__grab && seen.device) return globalThis.__grab(canvas);
  return canvas.toDataURL('image/png');
}

main().then(result => { window.result = result; }, error => { window.result = { engine, backend, scene, count, error: String(error?.stack ?? error).slice(0, 1500) }; });
