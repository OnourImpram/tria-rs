// node looks.mjs <out folder> [--chromium path] [--channel name] [--frames n] [--scene glass,mix,shade,open,solid] [--arg=..]
// The same small scenes in Tria.rs on WebGL2 and WebGPU and in three.js, as pictures side by side,
// with the median time of a frame where frames are not held back. `glass` has clear, frosted and
// tinted glass over a striped wall. `mix` has light that is added over a dark panel and foils that
// filter the wall. `shade` has poles and a roof under a wide sun, whose shadows get softer away from
// them; three.js has one width for all of a shadow (`VSMShadowMap`). `open` cuts shells within shells
// along two planes and `solid` thick ones, whose cuts are filled. three.js mixes the colors it has coded for the screen, Tria.rs mixes light, so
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
const shade = scene === 'shade';
const solid = scene === 'solid', open = scene === 'open' || solid;
const wall = shade || open ? [] : Array.from({ length: 18 }, (_, i) => ({ at: [(i - 8.5) * 0.55, 0, -2], size: [0.4, 8, 0.2], color: colors[i % 6] }));
if (!shade && !open) for (let i = 0; i < 7; i++) wall.push({ at: [0, (i - 3) * 0.9, -2.3], size: [12, 0.16, 0.1], color: [0.75, 0.75, 0.78] });
if (scene === 'mix') wall.push({ at: [-1.7, 0, -1.7], size: [3, 2.9, 0.1], color: [0.02, 0.02, 0.05] });
const balls = scene !== 'glass' ? [] : [
  { x: -1.75, roughness: 0, tint: [1, 1, 1], distance: 0 }, { x: 0, roughness: 0.35, tint: [1, 1, 1], distance: 0 },
  { x: 1.75, roughness: 0.05, tint: [0.15, 0.75, 0.5], distance: 0.8 }];
const N = 64, glow = new Uint8Array(N * N * 4).fill(255);
for (let i = 0; i < N * N; i++) glow[i * 4 + 3] = 255 * (1 - Math.min(1, Math.hypot(i % N + 0.5 - N / 2, Math.floor(i / N) + 0.5 - N / 2) * 2 / N)) ** 1.5;
const three = (x, far, size, on, off) => scene !== 'mix' ? [] : [0, 1, 2].map(i => ({ at: [x + far * Math.sin(i * 2.0944), far * Math.cos(i * 2.0944), i * 0.01], size, color: [0, 1, 2].map(c => c === i ? on : off) }));
const lights = three(-1.7, 0.42, 1.7, 1, 0.08), foils = three(1.7, 0.35, 1.3, 0.05, 0.95);
const eye = shade ? [0.2, 4.6, 5.4] : open ? [2.4, 1.6, 4.2] : [0, 0, 5], target = shade ? [0.3, 0.4, 0] : [0, 0, 0], fov = 0.8, thickness = 1.2;
const sun = shade ? [-0.55, 1, -0.5] : [0.4, 0.8, 0.6], ambient = shade ? 0.25 : open ? 0.35 : 0;
const planes = [{ normal: [0, 0, -1], constant: 0.1 }, { normal: [-0.4, -1, 0], constant: 1.1 }];
const shells = !open ? [] : [1.5, 1.15, 0.8, 0.45].map((radius, i) => ({ radius, color: colors[i % colors.length] }));
const stand = !shade ? [] : [{ at: [0.5, -0.05, 0], size: [14, 0.1, 9], color: [0.75, 0.72, 0.66] },
  ...[-2, -1.2, -0.4].map((x, i) => ({ at: [x, 0.6 + i * 0.5, 0.6 - i * 0.7], size: [0.14, 1.2 + i, 0.14], color: colors[i] })),
  { at: [1.6, 2, -0.6], size: [1.6, 0.08, 1.6], color: [0.1, 0.5, 0.9] }, ...[0.9, 2.3].map(x => ({ at: [x, 1, -1.3], size: [0.1, 2, 0.1], color: [0.9, 0.9, 0.9] })), { at: [0.6, 0.3, 1.5], size: [0.6, 0.6, 0.6], color: [0.95, 0.6, 0.05] }];
// A wall between two radii, or a ball without the inner one, as one closed surface.
const shell = radius => {
  const arc = (r, up) => Array.from({ length: 49 }, (_, i) => { const a = (i / 48 - 0.5) * Math.PI * up; return new THREE.Vector2(Math.abs(Math.cos(a)) * r, Math.sin(a) * r); });
  return new THREE.LatheGeometry(radius < 0.5 ? arc(radius, 1) : [...arc(radius, 1), ...arc(radius - 0.22, -1)], 64);
};
const canvas = document.body.appendChild(Object.assign(document.createElement('canvas'), { width: W, height: H }));
let frame, label;
try {
  if (kind === 'three') {
    const color = c => new THREE.Color().setRGB(...c, THREE.LinearSRGBColorSpace);
    const r = new THREE.WebGLRenderer({ canvas, antialias: true, stencil: solid, preserveDrawingBuffer: true }), s = new THREE.Scene();
    s.background = color([0.05, 0.06, 0.08]);
    const c = new THREE.PerspectiveCamera(fov * 180 / Math.PI, W / H, 0.1, 100); c.position.set(...eye); c.lookAt(...target);
    const add = (geometry, material, at) => { const m = new THREE.Mesh(geometry, material); m.position.set(...at); s.add(m); };
    for (const b of wall) add(new THREE.BoxGeometry(...b.size), new THREE.MeshBasicMaterial({ color: color(b.color) }), b.at);
    if (open) {
      r.clippingPlanes = planes.map(p => new THREE.Plane(new THREE.Vector3(...p.normal), p.constant).normalize());
      s.add(new THREE.AmbientLight(0xffffff, 0.35 * Math.PI));
      shells.forEach(b => add(solid ? shell(b.radius) : new THREE.SphereGeometry(b.radius, 64, 48), new THREE.MeshStandardMaterial({ color: color(b.color), roughness: 0.6, side: solid ? THREE.FrontSide : THREE.DoubleSide }), [0, 0, 0]));
      // It has no option for this: the stencil counts how often each plane is inside of a mesh, and a
      // plate is drawn where it is, for each plane and each mesh.
      if (solid) {
        const cuts = r.clippingPlanes; r.clippingPlanes = []; r.localClippingEnabled = true;
        for (const mesh of s.children.filter(m => m.isMesh)) mesh.material.clippingPlanes = cuts;
        let order = 1;
        for (const b of shells) for (const cut of cuts) {
          const ball = shell(b.radius);
          for (const [side, op] of [[THREE.BackSide, THREE.IncrementWrapStencilOp], [THREE.FrontSide, THREE.DecrementWrapStencilOp]]) {
            add(ball, new THREE.MeshBasicMaterial({ side, clippingPlanes: [cut], colorWrite: false, depthWrite: false, depthFunc: THREE.AlwaysDepth, stencilWrite: true, stencilFunc: THREE.AlwaysStencilFunc, stencilFail: op, stencilZFail: op, stencilZPass: op }), [0, 0, 0]);
            s.children.at(-1).renderOrder = order;
          }
          const keep = { stencilFail: THREE.ReplaceStencilOp, stencilZFail: THREE.ReplaceStencilOp, stencilZPass: THREE.ReplaceStencilOp };
          add(new THREE.PlaneGeometry(6, 6), new THREE.MeshStandardMaterial({ color: color(b.color), roughness: 0.6, side: THREE.DoubleSide, clippingPlanes: cuts.filter(p => p !== cut), stencilWrite: true, stencilRef: 0, stencilFunc: THREE.NotEqualStencilFunc, ...keep }), cut.coplanarPoint(new THREE.Vector3()).toArray());
          const plate = s.children.at(-1); plate.lookAt(plate.position.clone().sub(cut.normal)); plate.renderOrder = order + 0.1; plate.onAfterRender = () => r.clearStencil();
          order++;
        }
      }
    }
    for (const b of balls) add(new THREE.SphereGeometry(0.75, 64, 48), new THREE.MeshPhysicalMaterial({ roughness: b.roughness, transmission: 1, thickness, attenuationColor: color(b.tint), attenuationDistance: b.distance || Infinity }), [b.x, 0, 0]);
    const map = new THREE.DataTexture(glow, N, N); map.magFilter = map.minFilter = THREE.LinearFilter; map.needsUpdate = true;
    const flat = (b, o) => add(new THREE.PlaneGeometry(b.size, b.size), new THREE.MeshBasicMaterial({ color: color(b.color), transparent: true, depthWrite: false, ...o }), b.at);
    for (const b of lights) flat(b, { map, blending: THREE.AdditiveBlending });
    for (const b of foils) flat(b, { blending: THREE.MultiplyBlending, premultipliedAlpha: true });
    const l = new THREE.DirectionalLight(0xffffff, shade ? 3 : 2.5); l.position.set(...sun.map(v => v * 6)); s.add(l);
    if (shade) {
      s.add(new THREE.AmbientLight(0xffffff, ambient * Math.PI)); l.intensity *= 1;
      r.shadowMap.enabled = true; r.shadowMap.type = THREE.VSMShadowMap;
      Object.assign(l, { castShadow: true }); l.shadow.mapSize.set(1024, 1024); l.shadow.radius = 6; l.shadow.blurSamples = 16; l.shadow.bias = -0.0005;
      Object.assign(l.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 0.5, far: 20 });
      for (const b of stand) { add(new THREE.BoxGeometry(...b.size), new THREE.MeshStandardMaterial({ color: color(b.color), roughness: 0.9 }), b.at); Object.assign(s.children.at(-1), { castShadow: true, receiveShadow: true }); }
    }
    frame = () => r.render(s, c); label = 'three.js r' + THREE.REVISION;
  } else {
    await initTria();
    const r = await GpuRenderer.create(canvas, { backend: kind, glass: 'scene' }), e = new TriaEngine(W, H);
    e.setClearColor([0.05, 0.06, 0.08, 1]);
    e.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1 });
    e.lights.setSun(sun.map(v => v / Math.hypot(...sun)), shade ? [3, 3, 3] : [2.5, 2.5, 2.5]);
    e.lights.setAmbient([ambient, ambient, ambient]);
    if (open) e.setClippingPlanes(planes, { caps: solid });
    if (solid) shells.forEach((b, i) => {
      const { attributes: { position, normal }, index } = shell(b.radius);
      const mesh = e.geometries.create({ positions: position.array, normals: normal.array, indices: new Uint32Array(index.array) });
      e.scene.addMesh('shell' + i, mesh, e.materials.create({ baseColor: [...b.color, 1], roughness: 0.6 }));
    });
    else shells.forEach((b, i) => e.scene.addPrimitive('shell' + i, 'sphere', e.materials.create({ baseColor: [...b.color, 1], roughness: 0.6, doubleSided: true }), { scale: 2 * b.radius }));
    if (shade) e.lights.setSunShadow({ cascades: 1, resolution: 1024, maxDistance: 11, softness: 0.12 });
    stand.forEach((b, i) => e.scene.addPrimitive('stand' + i, 'box', e.materials.create({ baseColor: [...b.color, 1], roughness: 0.9 }), { position: b.at, scale: b.size }));
    wall.forEach((b, i) => e.scene.addPrimitive('wall' + i, 'box', e.materials.create({ baseColor: [...b.color, 1], unlit: true }), { position: b.at, scale: b.size }));
    // The sphere has a diameter of one, and the depth of glass is in units of the mesh.
    balls.forEach((b, i) => e.scene.addPrimitive('ball' + i, 'sphere', e.materials.create({ baseColor: [1, 1, 1, 1], roughness: b.roughness, transmission: 1, thickness: thickness / 1.5, attenuationColor: b.tint, attenuationDistance: b.distance }), { position: [b.x, 0, 0], scale: [1.5, 1.5, 1.5] }));
    const quad = e.geometries.create({ positions: [-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0], uvs: [0, 1, 1, 1, 1, 0, 0, 0], indices: [0, 1, 2, 0, 2, 3] });
    const texture = e.textures.create({ width: N, height: N, data: glow });
    const flat = (name, b, o) => e.scene.addMesh(name, quad, e.materials.create({ baseColor: [...b.color, 1], unlit: true, ...o }), { position: b.at, scale: [b.size, b.size, 1] });
    lights.forEach((b, i) => flat('light' + i, b, { blending: 'add', texture }));
    foils.forEach((b, i) => flat('foil' + i, b, { blending: 'multiply' }));
    e.camera.lookAt({ eye, target, up: [0, 1, 0], fovY: fov });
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
  for (const scene of value('scene', 'glass,mix,shade,open,solid').split(',')) for (const kind of ['webgl2', 'webgpu', 'three']) {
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
