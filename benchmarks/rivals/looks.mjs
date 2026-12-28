// node looks.mjs <out folder> [--chromium path] [--channel name] [--frames n] [--arg=..]
// The same small scenes in Tria.rs on WebGL2 and WebGPU and in three.js, as pictures side by side,
// with the median time of a frame where frames are not held back. `glass` has clear, frosted and
// tinted glass over a striped wall. `mix` has light that is added over a dark panel and foils that
// filter the wall. three.js mixes the colors it has coded for the screen, Tria.rs mixes light, so
// added light has another falloff there.
import { createServer } from 'node:http';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..'), args = process.argv.slice(2);
const value = (name, other) => { const i = args.indexOf('--' + name); return i < 0 ? other : args[i + 1]; };
const out = resolve(args[0] ?? 'looks'), frames = +value('frames', 10), W = 480, H = 320;

const page = `<!doctype html><style>body{margin:0;background:#000}canvas{display:block;width:${W}px;height:${H}px}</style>
<script type="importmap">{"imports":{"three":"/benchmarks/rivals/node_modules/three/build/three.module.js"}}</script><script type=module>
import { initTria, TriaEngine, GpuRenderer } from '/packages/tria-web/dist/gpu.js';
import * as THREE from 'three';
const W = ${W}, H = ${H}, q = new URLSearchParams(location.search), kind = q.get('kind'), scene = q.get('scene');
const colors = [[0.9, 0.1, 0.08], [0.95, 0.6, 0.05], [0.1, 0.5, 0.9], [0.9, 0.9, 0.9], [0.08, 0.6, 0.25], [0.5, 0.15, 0.7]];
const wall = Array.from({ length: 18 }, (_, i) => ({ at: [(i - 8.5) * 0.55, 0, -2], size: [0.4, 8, 0.2], color: colors[i % 6] }));
for (let i = 0; i < 7; i++) wall.push({ at: [0, (i - 3) * 0.9, -2.3], size: [12, 0.16, 0.1], color: [0.75, 0.75, 0.78] });
if (scene === 'mix') wall.push({ at: [-1.7, 0, -1.7], size: [3, 2.9, 0.1], color: [0.02, 0.02, 0.05] });
const balls = scene !== 'glass' ? [] : [
  { x: -1.75, roughness: 0, tint: [1, 1, 1], distance: 0 }, { x: 0, roughness: 0.35, tint: [1, 1, 1], distance: 0 },
  { x: 1.75, roughness: 0.05, tint: [0.15, 0.75, 0.5], distance: 0.8 }];
const N = 64, glow = new Uint8Array(N * N * 4).fill(255);
for (let i = 0; i < N * N; i++) glow[i * 4 + 3] = 255 * (1 - Math.min(1, Math.hypot(i % N + 0.5 - N / 2, Math.floor(i / N) + 0.5 - N / 2) * 2 / N)) ** 1.5;
const three = (x, far, size, on, off) => scene !== 'mix' ? [] : [0, 1, 2].map(i => ({ at: [x + far * Math.sin(i * 2.0944), far * Math.cos(i * 2.0944), i * 0.01], size, color: [0, 1, 2].map(c => c === i ? on : off) }));
const lights = three(-1.7, 0.42, 1.7, 1, 0.08), foils = three(1.7, 0.35, 1.3, 0.05, 0.95);
const eye = [0, 0, 5], fov = 0.8, sun = [0.4, 0.8, 0.6], thickness = 1.2;
const canvas = document.body.appendChild(Object.assign(document.createElement('canvas'), { width: W, height: H }));
let frame, label;
try {
  if (kind === 'three') {
    const color = c => new THREE.Color().setRGB(...c, THREE.LinearSRGBColorSpace);
    const r = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true }), s = new THREE.Scene();
    s.background = color([0.05, 0.06, 0.08]);
    const c = new THREE.PerspectiveCamera(fov * 180 / Math.PI, W / H, 0.1, 100); c.position.set(...eye);
    const add = (geometry, material, at) => { const m = new THREE.Mesh(geometry, material); m.position.set(...at); s.add(m); };
    for (const b of wall) add(new THREE.BoxGeometry(...b.size), new THREE.MeshBasicMaterial({ color: color(b.color) }), b.at);
    for (const b of balls) add(new THREE.SphereGeometry(0.75, 64, 48), new THREE.MeshPhysicalMaterial({ roughness: b.roughness, transmission: 1, thickness, attenuationColor: color(b.tint), attenuationDistance: b.distance || Infinity }), [b.x, 0, 0]);
    const map = new THREE.DataTexture(glow, N, N); map.magFilter = map.minFilter = THREE.LinearFilter; map.needsUpdate = true;
    const flat = (b, o) => add(new THREE.PlaneGeometry(b.size, b.size), new THREE.MeshBasicMaterial({ color: color(b.color), transparent: true, depthWrite: false, ...o }), b.at);
    for (const b of lights) flat(b, { map, blending: THREE.AdditiveBlending });
    for (const b of foils) flat(b, { blending: THREE.MultiplyBlending, premultipliedAlpha: true });
    const l = new THREE.DirectionalLight(0xffffff, 2.5); l.position.set(...sun); s.add(l);
    frame = () => r.render(s, c); label = 'three.js r' + THREE.REVISION;
  } else {
    await initTria();
    const r = await GpuRenderer.create(canvas, { backend: kind, glass: 'scene' }), e = new TriaEngine(W, H);
    e.setClearColor([0.05, 0.06, 0.08, 1]);
    e.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1 });
    e.lights.setSun(sun.map(v => v / Math.hypot(...sun)), [2.5, 2.5, 2.5]);
    e.lights.setAmbient([0, 0, 0]);
    wall.forEach((b, i) => e.scene.addPrimitive('wall' + i, 'box', e.materials.create({ baseColor: [...b.color, 1], unlit: true }), { position: b.at, scale: b.size }));
    // The sphere has a diameter of one, and the depth of glass is in units of the mesh.
    balls.forEach((b, i) => e.scene.addPrimitive('ball' + i, 'sphere', e.materials.create({ baseColor: [1, 1, 1, 1], roughness: b.roughness, transmission: 1, thickness: thickness / 1.5, attenuationColor: b.tint, attenuationDistance: b.distance }), { position: [b.x, 0, 0], scale: [1.5, 1.5, 1.5] }));
    const quad = e.geometries.create({ positions: [-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0], uvs: [0, 1, 1, 1, 1, 0, 0, 0], indices: [0, 1, 2, 0, 2, 3] });
    const texture = e.textures.create({ width: N, height: N, data: glow });
    const flat = (name, b, o) => e.scene.addMesh(name, quad, e.materials.create({ baseColor: [...b.color, 1], unlit: true, ...o }), { position: b.at, scale: [b.size, b.size, 1] });
    lights.forEach((b, i) => flat('light' + i, b, { blending: 'add', texture }));
    foils.forEach((b, i) => flat('foil' + i, b, { blending: 'multiply' }));
    e.camera.lookAt({ eye, target: [0, 0, 0], up: [0, 1, 0], fovY: fov });
    frame = () => r.render(e); label = r.label;
  }
  const next = () => new Promise(requestAnimationFrame), gaps = [];
  for (let i = 0; i < 5; i++) { frame(); await next(); }
  for (let i = 0, last = performance.now(); i < ${frames}; i++) { frame(); await next(); const now = performance.now(); gaps.push(now - last); last = now; }
  frame(); await next();
  window.result = { scene, label, frame: +gaps.sort((a, b) => a - b)[gaps.length >> 1].toFixed(3) };
} catch (error) { window.result = { scene, kind, error: String(error.stack ?? error) }; }
</script>`;

const types = { '.js': 'text/javascript', '.wasm': 'application/wasm' };
const server = createServer((request, response) => {
  const path = new URL(request.url, 'http://x').pathname, file = resolve(root, '.' + path);
  if (path === '/') return response.writeHead(200, { 'Content-Type': 'text/html' }).end(page);
  try {
    if (!file.startsWith(root + sep)) throw new Error('outside');
    const body = readFileSync(file);
    response.writeHead(200, { 'Content-Type': types[extname(file)] ?? 'application/octet-stream' }).end(body);
  } catch { response.writeHead(404).end(); }
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const card = value('channel'), browser = await chromium.launch({
  ...(card ? { channel: card, headless: false } : { executablePath: value('chromium') }),
  args: ['--no-sandbox', '--ignore-gpu-blocklist', '--enable-unsafe-webgpu', '--disable-gpu-vsync', '--disable-frame-rate-limit',
    ...(card ? [] : ['--enable-unsafe-swiftshader', '--use-webgpu-adapter=swiftshader']), ...args.filter(a => a.startsWith('--arg=')).map(a => a.slice(6))],
});
mkdirSync(out, { recursive: true });
try {
  for (const scene of ['glass', 'mix']) for (const kind of ['webgl2', 'webgpu', 'three']) {
    const tab = await browser.newPage({ viewport: { width: W, height: H } });
    await tab.goto(`http://127.0.0.1:${server.address().port}/?kind=${kind}&scene=${scene}`);
    await tab.waitForFunction(() => window.result, null, { timeout: 90000 });
    const result = await tab.evaluate(() => window.result);
    console.log(JSON.stringify(result));
    if (result.error) process.exitCode = 1;
    writeFileSync(resolve(out, `${scene}-${kind}.png`), await tab.screenshot());
    await tab.close();
  }
} finally { await browser.close(); server.close(); }
