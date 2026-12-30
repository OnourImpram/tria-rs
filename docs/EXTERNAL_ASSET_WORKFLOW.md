# Bring externally generated 3D assets into Tria.rs

Tria renders assets; it does not generate 3D from images. Export the
representation you actually have:

| Producer output | Tria entry point | Current result |
|---|---|---|
| Polygon mesh, materials, hierarchy or animation in binary glTF 2.0 (GLB) | `engine.models.loadGlb(bytes)` from `@tria-rs/web/gpu` | Ordinary scene nodes; inspect warnings, bounds, material and clips. The same module can render on the CPU. |
| Split JSON `.gltf` with sidecars | `engine.models.loadGltf(json,resolver)` or `engine.models.load(url)` | Same model API, with explicit file/URL resolution. |
| Ordinary mesh PLY (not Gaussian splats) | `engine.geometries.fromPly(bytes)` from either CPU-capable entry | Bounded independent geometry, explicitly bind a node/material. For eligible ordinary nonempty triangle or identity-indexed point geometry, `engine.geometries.exportPly(id)` returns an owned bounded local binary LE PLY snapshot; no implicit file download, scene or pose export. |
| Standard vertex-only 3D Gaussian splat PLY, SH degree 0–3 | `engine.splats.loadPly(bytes, maxSplats)` from either Web entry point | One resident splat cloud; explicitly project with the active camera. |
| Small programmatic degree-zero preview | `engine.splats.loadPacked(Float32Array)` | Already activated position, scale, rotation, color and opacity; no higher SH. |
| Standalone gzip SPZ v3 (bounded profile) | `engine.splats.loadSpzV3(bytes,maxSplats)` from either Web entry, or native `tria::splats::SplatCloud::parse_spz_v3(bytes,max_splats)` | One resident cloud (Web) or decoded data (native), plus version and original antialias-source metadata; explicitly project in Web. No new renderer mode. |
| Mesh PLY with faces, other SPZ versions, Gaussian-specific glTF/GLB or arbitrary provider formats | Not the strict PLY loader | Export to a supported representation; optional ordinary point fallback is not Gaussian rendering. |

Use only assets you are authorized to process and redistribute. This recipe
uses independently authored synthetic data, not a particular model's code,
weights or output.

For a browser-only local preview with one JSON glTF, one named binary and one
PNG texture, see [Studio textured glTF import](STUDIO_LOCAL_TEXTURED_GLTF.md).
That explicit chooser is separate from the SDK resolution examples below.

**Verification state:** [the scoped R30 PLY receipt](evidence/r30-strict-ply/README.md)
passed native, host WASM and Node CPU tests, including fresh CPU and GPU-capable
module builds. [The earlier GLB bridge](THREEJS_GLB_BRIDGE.md) passed on the
verified installed R28 tarball and again on exact R29. The verified R30
package then passed an [independent installed PLY CPU replay](evidence/r30-installed-ply-replay/README.md)
and [44 actual software-browser visual stages](evidence/r30-browser-ply/README.md).
The copy-and-paste examples below are assembled from those tested APIs and
fixtures; they are not a separately executed combined acceptance run or
an assertion of physical GPU or external producer fidelity. R31 requires
fresh integrated replay for its own package.

## 1. Start with a verified local package

Node 22.18+ is used by the project source tests; actual scoped R30 was tested
with Node 24.22.3. In a new directory, install the available verified **local**
Tria Web tarball containing the R30 API (not an older same-version package):

```sh
TRIA_SRC=/absolute/path/to/tria-rs
TRIA_TGZ=/absolute/path/to/verified/tria-rs-web-1.0.0.tgz
mkdir tria-asset-consumer && cd tria-asset-consumer
npm init -y
npm install --offline --ignore-scripts "$TRIA_TGZ"
```

Use the fresh-bound tarball receipt and a checkout containing R29/R30.
No online npm registry availability is assumed. `@tria-rs/web` is ESM,
CPU-only; `@tria-rs/web/gpu` includes models plus browser GPU and Node CPU.
Import engine and renderer from the same module.

## 2. Gaussian PLY: format and camera contract

The strict loader accepts one vertex element, scalar float32 properties,
PLY 1.0 ASCII or binary little-endian. A filename ending in PLY alone is
not enough: a polygon mesh with face lists or a generic RGB point cloud is
a different representation.

- Required property names: `x y z`, `f_dc_0..2`, `opacity`,
  `scale_0..2`, `rot_0..3`. The rotations are scalar-first **WXYZ**,
  normalized on load; zero/nonfinite rotations are invalid.
- Scales are natural logs of standard deviations; opacity is a logit
  (sigmoid on load). Do not put already activated scales or opacity
  into these fields. Saturated ±infinite opacity logits map to exact
  endpoints; other nonfinite fields and unrepresentable sums are rejected.
  Positive finite decoded scales use the existing `[1e-5, 1e3]` range.
- DC color is reconstructed as `0.5 + 0.2820948 * f_dc`.
  Higher-order `f_rest_0..N-1` must be contiguous and complete:
  0, 9, 24 or 45 higher-order scalar properties for degrees 0, 1, 2 or 3.
  For degree `d`, each RGB channel stores `(d+1)^2-1` terms
  consecutively (channel-major); do not interleave RGB per basis term.
  All active lobes are summed before negative color is clamped.
  Additional scalar float32 fields such as unused normals are checked
  for finiteness and ignored.
- Positions are retained in the producer's coordinates. There is no
  automatic axis or unit conversion, and the parser does not infer or convert
  producer SH color encoding. Rendering still maps its numeric linear values
  through the selected output/tone settings. Tria's usual orbit
  camera uses +Y up; choose an explicit perspective camera for your cloud.
  If the producer uses another basis, export positions, Gaussian
  orientations and view-dependent SH consistently in the desired basis,
  rather than flipping centers alone. Tria evaluates SH along the
  camera-to-splat direction in its existing linear numeric convention.
  Differences in producer color space, opacity filtering, antialiasing
  and compositing can change appearance.

Use an actual `ArrayBuffer` or `Uint8Array` (Node Buffer, byte subviews
and cross-realm views are supported), not `Float32Array` or `DataView`
for file bytes. The SDK uses the view's actual byte range;
don't pass a whole underlying buffer when the file occupies only a
slice. Set an application count limit below the hard cap of 2,000,000
where possible. The strict parser also caps the header at 64 KiB,
properties at 256, total input bytes at 256 MiB and declared resident
decoded storage at a separate 256 MiB. Check size before reading. These are parser/storage limits, not total
memory or projection-work caps.

### One-file synthetic PLY test (CPU, no generator dependency)

Save the following as `ply-preview.mjs` in the installed consumer.
The fixture records match the independently authored R30 test:
one isotropic splat at the origin (scale .25, opacity .9), DC zero,
controlled SH lobes. Degree0/3 smoke; source tests cover all degrees.

```js
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { initTriaSync, TriaEngine } from "@tria-rs/web";

function fixture(degree) {
  const n = (degree + 1)**2 - 1;
  const names = ["x","y","z","nx","ny","nz","f_dc_0","f_dc_1","f_dc_2",
    ...Array.from({length:3*n},(_,i)=>"f_rest_"+i),
    "opacity","scale_0","scale_1","scale_2","rot_0","rot_1","rot_2","rot_3"];
  const header = Buffer.from(["ply","format binary_little_endian 1.0",
    "element vertex 1",...names.map(name=>"property float "+name),
    "end_header",""].join("\n"));
  const rest = Array(3*n).fill(0);
  if (degree === 1 || degree === 3) rest[1] = .30;
  if (degree === 2) rest[3] = .30;
  if (degree === 3) rest[11] = .10; // cubic m=0 term; not xyz
  const vals = [0,0,0,0,0,0,0,0,0,...rest, Math.log(9),
    Math.log(.25),Math.log(.25),Math.log(.25),1,0,0,0];
  const row = Buffer.alloc(vals.length*4);
  vals.forEach((v,i)=>row.writeFloatLE(v,i*4));
  return Buffer.concat([header,row]);
}
initTriaSync(readFileSync(new URL(import.meta.resolve(
  "@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
const e = new TriaEngine(64,64);
const image = () => Buffer.from(e.renderCpu());
const center = rgba => [...rgba.subarray((32*64+32)*4,(32*64+32)*4+4)];
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
mkdirSync("ply-output",{recursive:true});
try {
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  const blank = image();
  for (const degree of [0,3]) {
    const bytes = fixture(degree);
    writeFileSync("ply-output/degree-"+degree+".ply",bytes);
    assert.equal(e.splats.loadPly(bytes,1),1);
    assert.equal(e.splats.shDegree(),degree);
    assert.deepEqual(image(),blank); // success clears old projection
    const shot = (z,label) => {
      e.camera.lookAt({eye:[0,0,z],target:[0,0,0]});
      assert.equal(e.splats.project(),1);
      const rgba = image();
      assert.notDeepEqual(rgba,blank);
      writeFileSync("ply-output/d"+degree+"-"+label+".png",e.exportPng());
      return rgba;
    };
    const front=shot(3,"front"),back=shot(-3,"back");
    if (degree===0) assert.deepEqual(front,back);
    else {
      assert(center(front)[0]<center(back)[0]);
      assert.deepEqual(center(front).slice(1),center(back).slice(1));
    }
    assert.throws(()=>e.splats.loadPly(bytes.subarray(0,-1),1));
    assert.deepEqual(image(),back); // failure preserves previous projection
    console.log({degree,front:center(front),back:center(back),
      frontSha256:sha(front),backSha256:sha(back)});
  }
} finally { e.dispose(); }
```

Run `node ply-preview.mjs`. It emits PLY/PNG files and witnesses in
`ply-output/`. Separately measured R30 64×64 center pixels (*CPU* on
both modules):

| Degree | Center red | Other observation |
|---|---:|---|
| 0 | 178 / 178, +Z / −Z | exact same degree-zero image |
| 1 | 152 / 200 | opposite poles differ |
| 2 | 193 / 158 / 193 | reflected XY direction differs; antipodal agrees |
| 3 | 137 / 210 | larger polar variation than degree 1 |

Degrees 0, 1 and 3: G/B178, alpha255 in the composited opaque-black
framebuffer (source opacity .9, not 1), 1004 changed pixels per frame.
Exact hashes and negative controls are in the R30 receipt. The example
asserts relationships, not universal byte-identical rendering.

For your own standard PLY, replace `fixture(degree)` with selected file
bytes. In a browser first check `file.size` against your smaller application
budget; then use `await file.arrayBuffer()` or a `Uint8Array` with
`loadPly(bytes,250_000)`. Resident and projected counts differ because
projection culls records. Choose a camera for the asset; there is no
node-based PLY fit.

### Browser rendering and lifecycle

Initialize the GPU-capable module only once and use its engine and
renderer together. An application with a canvas and already-supplied
`bytes` can use:

```js
import { initTria, TriaEngine, GpuRenderer } from "@tria-rs/web/gpu";
await initTria();
const engine = new TriaEngine(canvas.width,canvas.height);
let renderer,loop;
try {
  engine.splats.loadPly(bytes,250_000);
  engine.camera.lookAt({eye:[0,0,3],target:[0,0,0]});
  engine.camera.orbit(canvas);
  renderer = await GpuRenderer.create(canvas);
  console.log("selected backend",renderer.backend,renderer.fallbackReason);
  loop = engine.animate(() => {
    engine.splats.project(); // animate calls engine.update before this callback
  }, { renderer });
} catch (error) {
  renderer?.free();
  engine.dispose(); // also retires orbit listeners if GPU creation fails
  throw error;
}
const dispose = () => { loop?.stop(); renderer?.free(); engine.dispose(); };
// Call dispose() on teardown.
```

On nonzero physical-size changes, call `renderer.resize(w,h)` and
`engine.resize(w,h)` before projection. On errors or teardown release
owned objects; see [Web SDK README](../packages/tria-web/README.md).
Do not call `getContext` on the GPU-owned canvas. For CPU rendering,
use a separate, never GPU-owned canvas with `engine.renderToCanvas(cpuCanvas)`
after projection. Backend logging states the selected backend, not frame
success: `renderer.render()` can return null while paused/lost/busy. Recheck
after restoration; a real GPU claim needs a completed, fenced frame and
readback/screenshot. R30 software-browser acceptance is verified above;
replay the current package before claiming its GPU result.

A successful PLY load replaces the single resident cloud and clears
its old projected draw batch. Failed PLY loads preserve resident cloud,
degree and visible projection. `shDegree()` reports the loaded schema
even for zero vertices, and is zero when no cloud remains.
`telemetry().splats` is the resident count. Reproject after every camera
move, including orbit/control updates. For a small trusted programmatic
preview, `loadPacked(new Float32Array([...]))` uses 14 floats per splat,
position3, **linear** scale3, quaternion **XYZW**, **linear** rgba4
with direct alpha; call `project()` after loading. It resets SH degree
to 0 but the old projected batch may remain until explicit projection. Do not apply strict PLY admission claims to packed input.

## 3. Polygonal GLB: import, inspect, render

Prefer embedded glTF 2.0 GLB (right-handed, +Y up, meters, XYZW rotations).
Inspect warnings and [supported formats](ASSETS.md). For split glTF, use
`models.loadGltf(json,resolver)` with exact allowlisted URI strings, not
arbitrary local paths. Trusted `models.load(url)` follows fetch/CORS and
resolves relative sidecars beside the final redirected URL. Absolute URI
references remain absolute and normal CORS applies.

The synthetic bridge fixture already in the checkout has one named
unlit blue triangle under a translated parent. Replay its exact
existing installed-consumer verifier (fixture-specific, not an arbitrary
model importer):

```sh
cp "$TRIA_SRC/scripts/three-glb-bridge/bridge-import.mjs" .
node bridge-import.mjs \
  "$TRIA_SRC/docs/evidence/three-glb-bridge/bridge.glb" glb-output
```

It verifies the exact procedural fixture and writes `bridge.png`
and `witness.json`. Previously observed on the verified R28 tarball:
world position [.5,0,0], bounds [-.5,-.75,0] to [1.5,.75,0], 2090
changed pixels in 192×144, center RGBA [0,0,255,255] and a geometric
triangle0 hit on BridgeTriangle. This is a narrow core GLB export/import,
not all-glTF or rendering/API parity. See the actual
[bridge receipt](evidence/three-glb-bridge/README.md).

For your own GLB, use the same GPU-capable module and matching WASM
initialization, as in the existing verifier. Limit input bytes before
reading (native default source cap 64 MiB) and supply an actual byte
view. After initializing an engine:

```js
const model = engine.models.loadGlb(bytes,{name:"Imported asset"});
console.log({warnings:model.warnings,clips:model.clips,
  bounds:engine.scene.worldBounds(model.root)});
engine.camera.lookAt({eye:[0,0,3],target:[0,0,0]});
if (!engine.camera.fit(model.root)) throw Error("No mesh to fit");
engine.lights.setSun([0.5,0.8,0.4],[3,3,3]);
engine.lights.enableStudioIbl(0.6);
engine.renderCpu();
const png = engine.exportPng(); // e.g. writeFileSync("asset.png",png)
```

Move imported mesh nodes through `model.root`; remove with `model.remove()`.
Mesh animation/picking is separate from splats; geometric hits need not
match cutout or transparent render visibility.

## 4. Native Rust or deeper integration

Native default `tria` enables `splats` and `assets`:
`tria::splats::SplatCloud::parse_3dgs_ply(&bytes,max_splats)`
(`len()`, `sh_degree()`, `splats()`, `sh_rest()`), and
`tria::assets::load_glb(&bytes)` / `tria::Imported::glb(&bytes)`.
Use `Imported::glb_with_limits(bytes,limits,max_stage_texture_bytes)`
for explicit native budgets. No implicit disk/network resolver. The
historical native `parse_ply` remains permissive, not strict 3DGS.

For independently generated standalone gzip SPZ v3 data, the native
`SplatCloud::parse_spz_v3(&bytes,max_splats)` API supplies the same cloud
representation and separate authored antialias flag. It is data-only;
retain the returned wrapper if that metadata matters. For a Web engine,
the explicit `engine.splats.loadSpzV3(bytes,maxSplats)` method adopts the
same decoded cloud, returns copied count/version/antialias metadata, and
clears old projection only on success. Call `engine.splats.project()` with
the active perspective camera. Neither API transforms producer axes or
implements a producer's antialias mode. See the exact
[profile and bounds](ASSETS.md#gaussian-splat-interchange).

The actual focused project tests (from a source checkout with fresh
bound Web modules when testing the SDK) are:

```sh
cargo test --locked -p tria-splats
cd packages/tria-web
node --test test/r30-splats-ply.test.mjs
```

The R30 receipt records 11/11 native splat tests, 1/1 host raw focused
test, strict Clippy gates, fresh source/output binding, and 18/18 scoped
Node tests (six new PLY cases across the two module variants, both CPU).
The combined release has its own wider test gates.

The current Web PLY and SPZ v3 paths share one resident cloud, not node-bound
independent clouds; no splat picking, per-node material override, scene JSON
persistence, SPZ export or Gaussian glTF extension importer/exporter. Successful
`importSceneJson` scene replacement retires the resident cloud; loading a mesh alongside it with
`models.loadGlb` does not. Keep original bytes; a mesh GLB exporter or
point fallback is not a faithful Gaussian export.
