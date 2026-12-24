# `@tria-rs/web`

TypeScript SDK for **Tria.rs v1.0.0**. The scene, physics, particles and splats live in
WebAssembly, and the picture is drawn on the GPU or on the CPU.

| Import | Draws with | glTF models | WebAssembly | gzip |
|---|---|---|---|---|
| `@tria-rs/web` | CPU, also in Node | no | 1.3 MB | 430 kB |
| `@tria-rs/web/gpu` | WebGPU, WebGL2 and CPU | yes | 4.4 MB | 1521 kB |

Both have the same `TriaEngine`, but only the second one has `engine.models`, because the file
and image decoders alone take 1.9 MB in the first. They are separate modules, so CPU users do
not download the GPU renderer. In Node the second one works as well. Import everything from one of them, not from both. The sizes are those of the
`.wasm` files on 22 December 2026, with `gzip -9`.

## On a canvas with the GPU

```ts
import { GpuRenderer, initTria, rgb, TriaEngine } from "@tria-rs/web/gpu";

await initTria();
const canvas = document.querySelector("canvas")!;
const engine = new TriaEngine(canvas.width, canvas.height);
engine.camera.lookAt({ eye: [3, 2, 5], target: [0, 0, 0] });
engine.camera.orbit(canvas);
engine.lights.setSun([0.5, 0.8, 0.4], [3, 3, 3]);
const copper = engine.materials.create({ baseColor: rgb("#e6a879"), metallic: 1, roughness: 0.3 });
const ball = engine.scene.addPrimitive("ball", "sphere", copper);

const renderer = await GpuRenderer.create(canvas);
console.log(renderer.backend); // "webgpu" or "webgl2"

engine.animate((dt, time) => {
  engine.scene.setPosition(ball, 0, Math.sin(time * 2) / 2, 0);
}, { renderer });
```

[`examples/gpu.html`](examples/gpu.html) is a complete page with resizing.

- `GpuRenderer.create(canvas, options)` takes an `HTMLCanvasElement` or an `OffscreenCanvas`.
  It tries WebGPU, then WebGL2. `backend: "webgpu"` or `"webgl2"` forces one, and
  `renderer.fallbackReason` says why WebGPU was not used. Other options are `samples`,
  `shadowMapSize`, `autoRestore`, `onLost` and `onRestored`.
- `render(engine)` draws the engine's scene with its camera and returns the numbers of the
  frame, or `null` if none was drawn. The engine takes the size of the canvas, so
  `engine.pick()` fits the picture.
- `resize(width, height)` takes physical pixels, that is CSS size times `devicePixelRatio`.
- `free()` releases the GPU. Free the engine with `engine.dispose()`.
- A canvas keeps its first context type for good, so do not call `getContext` on it yourself.

### When the browser takes the GPU away

`render()` returns `null` until the device or context is back, which happens by itself, and
the next frame uploads the scene again. `onLost` and `onRestored` tell you about it. If the
device cannot be opened again, or is lost four times in quick succession, `render()` throws,
and `restore()` tries once more. With `autoRestore: false` every loss waits for `restore()`.

### Errors

Errors of the renderer are `TriaGpuError` with a stable `code`:

```ts
import { GpuRenderer, TriaGpuError } from "@tria-rs/web/gpu";

try {
  await GpuRenderer.create(canvas);
} catch (error) {
  if (error instanceof TriaGpuError && error.code === "no_backend") {
    // Neither WebGPU nor WebGL2: engine.renderToCanvas() draws on the CPU, on a new canvas.
  }
}
```

## Building a scene

An engine has one object for each kind of thing. What `create` and `add` return is a number, an
id, for the other calls. An id is never used again, so an old one is an error. All of this works
in both modules, only `engine.models` needs `@tria-rs/web/gpu`.

| | |
|---|---|
| `engine.scene` | `addMesh`, `addPrimitive`, `addGroup`, `remove`, `find`, `setParent`, `setPosition`, `setEuler`, `setRotation`, `setScale`, `setVisible`, `setShadows`, `worldBounds`, `worldPosition`, `updateInstancesBatch`, `updateTransformsBatch` |
| `engine.geometries` | `create` from flat lists, `update`, `info`, `primitive`, `remove` |
| `engine.textures` | `create` from pixels, images, canvases and videos, `load` from an address, `update`, `remove` |
| `engine.materials` | `create`, `update` and `get` with all options of `MaterialOptions`, `remove` |
| `engine.lights` | `setSun`, `setSunShadow`, `addDirectional`, `addPoint`, `addSpot`, `addRect`, `updatePoint` and so on, `remove`, `setHemisphere`, `setAmbient`, `enableStudioIbl`, `setFogExp2` |
| `engine.models` | `load`, `loadGlb`, `loadGltf`, then `model.play`, `model.find`, `model.remove` |
| `engine.physics` | `addGround`, `addSphere`, `addBox`, `addCapsule`, `addStaticMesh`, `raycast`, `joinBall`, `joinHinge`, `joinDistance`, `removeJoint`, `step` |
| `engine.camera` | `lookAt`, `orbit`, `fit`, `toScreen`, `get`, `getUp`, `ray`, `rayAt` |
| `engine` | `animate`, `update`, `pick`, `pickAt`, `pickPixel`, `dispose` |

- Colors are linear. `rgb("#ff8800")` or `rgb(0xff8800)` converts a CSS color.
- An option with a wrong name is an error that names the right one, also for names of three.js:
  ``unknown material option `metalness`, did you mean `metallic`?``
- `remove` frees memory at once. A geometry, texture or material that is still in use is an
  error. Removing a node removes all nodes below it with their lights and physics bodies.
- Normal, metallic-roughness and occlusion maps hold numbers, so create them with
  `colorSpace: "linear"`. Texture creation and loading accept `filter: "nearest"` for
  exact pixel-art sampling (mip 0 on CPU and GPU); the default `"linear"` is
  unchanged. Updating pixels keeps the filter, wrapping and encoding. This is
  a texture API option, not independent minification/magnification controls;
  scene-file and glTF decoding still use the default filter.
- Up to 4 spot and 2 point lights can have `castShadow`. A light with `node` follows that node.
- While `enableStudioIbl()` is on, ambient and hemisphere light have no effect.
- `engine.animate()` advances model clips and camera controls. With a loop of your own, call
  `engine.update(dt)` for that. It returns false when nothing moves, so you can stop drawing.

### Atomic local transform batches

For an animation or a scene editor, update many local transforms without a
separate call for every node. Use `updateTransformsBatch` if the authored
values are position, quaternion and scale: ten floats per node, in the order
`[px, py, pz, qx, qy, qz, qw, sx, sy, sz]`. Zero scale and signed scale
components are supported, just like `setTransform`, so a scale-to-zero
animation does not need a special path.

```ts
const first = engine.scene.addGroup("first");
const second = engine.scene.addGroup("second");
engine.scene.updateTransformsBatch(
  new Uint32Array([first, second]),
  new Float32Array([
    1, 0, 0,  0, 0, 0, 1,  1, 1, 1,
    2, 0, 0,  0, 0, 0, 1,  1, 0, -1,
  ])
);
```

`updateInstancesBatch` is unchanged for clients that start with matrices: it
takes sixteen column-major floats per node and rejects matrices that cannot
be decomposed to translation, rotation and scale (including singular axes,
shear and projective matrices). Both methods validate the entire batch
before applying any records, return the number of records, and use the last
record for a duplicated live ID. A stale ID or invalid record leaves
everything unchanged.

Use `Uint32Array` IDs and `Float32Array` values for large batches; validated
plain number arrays are also accepted. No fractions, strings, NaN or
out-of-range IDs are silently coerced. A pre-constructed `Uint32Array` has
already converted its values: fill it with IDs actually returned by this
engine. Individual transform setters also require numeric coordinates of the
documented shapes.

### Rigid bodies and joints

A body ID is not a scene node ID. Add bodies first, then pass **their returned IDs** to a joint.
Anchors and hinge axes are in world space. For example, this rod keeps the two points one unit
apart as the bob swings. Step physics on your fixed simulation clock, not once per animation frame.

```ts
const hookNode = engine.scene.addGroup("hook", { position: [0, 2, 0] });
const bobNode = engine.scene.addGroup("bob", { position: [1, 2, 0] });
const hook = engine.physics.addSphere(hookNode, 0.1, 0);
const bob = engine.physics.addSphere(bobNode, 0.15, 1);
const rod = engine.physics.joinDistance(hook, bob, [0, 2, 0], [1, 2, 0]);
engine.physics.step(1 / 60);
engine.physics.removeJoint(rod);
```

For terrain, `addStaticMesh(geometryId, position?, rotation?)` copies a snapshot at the given
world-space position and quaternion (xyzw). Counter-clockwise triangles are solid only from the
front; there is no swept collision for fast bodies. The terrain does not draw, inherit a node's
scale or track geometry edits; it lives until scene replacement or disposal. Removing a bound
node removes its body and connected joints. Never keep their IDs across scene imports.

Use `engine.physics.addCapsule(nodeId, radius, halfHeight, mass)` for body-shaped objects.
The capsule starts at the node's world pose; its central cylinder is aligned with the node's
local +Y, has length twice the half-height, and has a hemisphere of the given radius at each end.
A half-height of zero is spherical, and mass zero makes the capsule static.

A query such as `engine.physics.raycast([0, 5, 0], [0, -1, 0], 10)` returns the
closest solid collider (or `null`): its live `bodyId`, `distance` in world units,
world-space `point` and unit surface `normal`. Static triangle colliders are included even
after the render geometry they were made from is deleted. The direction need not be normalized,
but it must be finite and nonzero; the maximum distance must be finite and nonnegative.
Removed bodies are never hit, and IDs refer to live physics bodies, not scene nodes.
Start the ray outside colliders for a surface intersection; an origin inside a collider may
report a zero-distance overlap, rather than its exit surface.
Use `engine.pick()` for visual selection instead.

### Overhead views and pointer rays

The web camera is perspective. Set an explicit, nonparallel world-up vector
to orient a top-down view without replacing the scene or invalidating its IDs:

```ts
engine.camera.endOrbit();
engine.camera.lookAt({ eye: [0, 8, 0], target: [0, 0, 0], up: [0, 0, -1] });
console.log(engine.camera.getUp());
const ray = engine.camera.rayAt(32, 32);
if (ray) {
  console.log(engine.physics.raycast(ray.origin, ray.direction, 100));
}
```

Omitted up and projection options keep their current values (+Y initially).
`camera.get()` retains its previous shape; `getUp()` returns the authored
world-up vector. The camera ray starts on the near clipping plane, not at the
eye, has a unit direction, and is unbounded. `ray(x,y)` uses NDC (+Y up);
`rayAt(x,y,element?)` takes continuous top-left-origin physical pixels or CSS
offsets. Outside coordinates are valid for dragging; a zero-sized element
returns null. This ray can query physics independently of visible geometry.

Orbit controls are deliberately +Y-up and cannot start from a rolled or
exactly vertical view. End them before changing to an incompatible pose.
Invalid camera changes do not alter the previous pose or controls. An
incompatible scene import stops orbit and releases its DOM listeners and
touch-action override. A compatible +Y-up scene import retains the orbit.
These are orientation and ray-query APIs for perspective cameras, not
orthographic projection.

### Picking styled geometry as well as triangles

`engine.pick()` and `pickAt()` remain continuous world-space triangle ray queries.
Use `engine.pickPixel(x, y, element?)` to sample the center of the physical
pixel containing the coordinates. Coordinates are top-left-origin physical
pixels by default, or content-box CSS offsets if an element is given.
Fractional coordinates round down **after** CSS-to-physical scaling; outside
the picture returns null. Queries work without drawing first, at up to 16 Mi
pixels.

```ts
const hit = engine.pickPixel(32, 32);
if (hit) {
  console.log(engine.scene.getName(hit.nodeId), hit.primitive.kind, hit.depth);
}
```

The result has `nodeId`, world `position`, normalized unjittered `depth` in
[0, 1), `uv` and `primitive`. A `triangle` index is local to the source
mesh; a `flatTriangle` index is local to the viewport-expanded geometry of a
styled line or sprite, not the original segment or point. This is geometric
coverage, including dash gaps, occlusion by closer triangles and the current
skin/morph pose. It does not test alpha masks, transparency compositing or
custom shader displacement. Unstyled single-pixel lines/points, particles,
splats and debug lines are not selected.

For nearest-neighbor artwork without changing every other texture:

```ts
const pixelArt = engine.textures.create(
  { width: 2, height: 1, data: new Uint8Array([255, 0, 0, 255, 0, 0, 255, 255]) },
  { wrapU: "clamp", filter: "nearest" }
);
```

### Model playback clocks and failed samples

For loaded models, `model.play(clip, {time: ...})` and
`model.time = ...` accept finite clock times in seconds. The clock is
mapped before evaluating the pose: once mode clamps, repeat wraps at
the clip duration, and pingpong keeps a two-duration phase and samples
forward then backward. A zero-duration clip stays at time zero.
This lets a long-running or externally synchronized timeline seek without
losing fractional frame times before wrapping.

Animations are sampled before committing their transforms, morph weights,
and clocks. If an authored interpolation cannot produce a finite valid
pose, the call throws and leaves the previous model pose and animation
state intact. If any animation sample in a tick fails, **all** active
models remain at their prior state. You can stop or seek a valid time rather than
recovering a partially applied pose.

### Editing imported model resources

An imported skinned or morphed mesh keeps its authored deformation streams
when updated in place with the same vertex count and vertex correspondence.
These streams are not writable through `geometries.update()`, so changing
that count throws before changing the mesh. To choose a different vertex count, create a new
geometry and call `scene.setMesh(node, geometry, material)`: this replaces the
mesh binding and detaches its old skin/morph drivers, while leaving the
model's node transform animation intact. To change only a material and keep
the deformation, use `scene.setMaterial()`.

A file material name refers to its original imported material while it
remains live. If all its users have been replaced or removed and you free it
with `materials.remove(id)`, `model.material(name)` returns `undefined`
(or the next still-live material with that name). Replacing a node's material
does not rename or rebind the imported material lookup.

### Scene replacement and transient effects

A successful `engine.importSceneJson(json)` replaces the current scene. The
canonical JSON does not serialize runtime-only particle emitters or splat
clouds, so any such resources in the previous scene are discarded on import.
The next `particles.stepBatch(dt)` or `splats.project()` cannot revive those
old effects; add or load them again if the new scene needs them. A failed
import leaves the current scene and runtime effects intact.

## Coming from three.js

Both sides assume a `scene`, a `camera` and a `renderer`, or an `engine` and a `renderer`.

<table>
<tr><th>three.js</th><th>Tria.rs</th></tr>
<tr><td colspan="2">A mesh</td></tr>
<tr><td>

```js
const mesh = new THREE.Mesh(
  new THREE.SphereGeometry(0.5),
  new THREE.MeshStandardMaterial({
    color: 0xe6a879, metalness: 1, roughness: 0.3,
  }),
);
scene.add(mesh);
```

</td><td>

```ts
const copper = engine.materials.create({
  baseColor: rgb(0xe6a879), metallic: 1, roughness: 0.3,
});
const mesh = engine.scene.addPrimitive("ball", "sphere", copper);
```

</td></tr>
<tr><td colspan="2">Own geometry</td></tr>
<tr><td>

```js
const geometry = new THREE.BufferGeometry();
geometry.setAttribute("position",
  new THREE.BufferAttribute(positions, 3));
geometry.setIndex(new THREE.BufferAttribute(indices, 1));
geometry.computeVertexNormals();
scene.add(new THREE.Mesh(geometry, material));
```

</td><td>

```ts
const geometry = engine.geometries.create({ positions, indices });
const own = engine.scene.addMesh("own", geometry, material);
```

</td></tr>
<tr><td colspan="2">Textures</td></tr>
<tr><td>

```js
const loader = new THREE.TextureLoader();
const map = await loader.loadAsync("wood.jpg");
map.colorSpace = THREE.SRGBColorSpace;
const normalMap = await loader.loadAsync("wood-normal.png");
const wood = new THREE.MeshStandardMaterial({ map, normalMap });
```

</td><td>

```ts
const texture = await engine.textures.load("wood.jpg");
const normalTexture = await engine.textures.load("wood-normal.png", {
  colorSpace: "linear",
});
const wood = engine.materials.create({ texture, normalTexture });
```

</td></tr>
<tr><td colspan="2">Sprites, wide and dashed lines</td></tr>
<tr><td>

```js
const leaves = await loader.loadAsync("tree.png");
const sprite = new THREE.Sprite(
  new THREE.SpriteMaterial({ map: leaves, alphaTest: 0.5 }),
);
sprite.center.set(0.5, 0);
sprite.scale.set(2, 3, 1);
scene.add(sprite);
const path = new LineSegments2(
  new LineSegmentsGeometry().setPositions([0, 0, 0, 4, 0, 0]),
  new LineMaterial({
    color: 0xffaa00, linewidth: 4,
    dashed: true, dashSize: 0.3, gapSize: 0.1,
  }),
);
path.computeLineDistances();
scene.add(path);
```

</td><td>

```ts
const leaves = await engine.textures.load("tree.png");
const tree = engine.materials.create({
  texture: leaves, alphaCutoff: 0.5,
  point: { size: [2, 3], anchor: [0.5, 1] },
});
engine.scene.addPrimitive("tree", "point", tree);
const segments = engine.geometries.create({
  positions: [0, 0, 0, 4, 0, 0], topology: "lines",
});
const dashes = engine.materials.create({
  baseColor: rgb(0xffaa00),
  line: { width: 4, dash: 0.3, gap: 0.1 },
});
engine.scene.addMesh("path", segments, dashes);
```

</td></tr>
<tr><td colspan="2">Lights and shadows</td></tr>
<tr><td>

```js
renderer.shadowMap.enabled = true;
const sun = new THREE.DirectionalLight(0xffffff, 3);
sun.position.set(5, 8, 4);
sun.castShadow = true;
scene.add(sun);
const lamp = new THREE.PointLight(0xffffff, 20, 10);
lamp.position.set(0, 3, 0);
lamp.castShadow = true;
scene.add(lamp);
mesh.castShadow = mesh.receiveShadow = true;
```

</td><td>

```ts
engine.lights.setSun([5, 8, 4], [3, 3, 3]).setSunShadow();
const lamp = engine.lights.addPoint({
  position: [0, 3, 0], color: [1, 1, 1],
  intensity: 20, range: 10, castShadow: true,
});
```

</td></tr>
<tr><td colspan="2">Groups and transforms</td></tr>
<tr><td>

```js
const arm = new THREE.Group();
arm.position.set(0, 1, 0);
arm.rotation.set(0, Math.PI / 4, 0);
arm.add(mesh);
scene.add(arm);
const box = new THREE.Box3().setFromObject(arm);
```

</td><td>

```ts
const arm = engine.scene.addGroup("arm", {
  position: [0, 1, 0], euler: [0, Math.PI / 4, 0],
});
engine.scene.setParent(mesh, arm);
const box = engine.scene.worldBounds(arm);
```

</td></tr>
<tr><td colspan="2">Animation loop</td></tr>
<tr><td>

```js
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  mesh.rotation.y += clock.getDelta();
  renderer.render(scene, camera);
});
```

</td><td>

```ts
const loop = engine.animate((dt, time) => {
  engine.scene.setEuler(mesh, 0, time, 0);
}, { renderer });
```

</td></tr>
<tr><td colspan="2">Orbit controls</td></tr>
<tr><td>

```js
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI / 2;
// and controls.update() in every frame
```

</td><td>

```ts
const controls = engine.camera.orbit(canvas, { minElevation: 0 });
```

</td></tr>
<tr><td colspan="2">A model with animation</td></tr>
<tr><td>

```js
const gltf = await new GLTFLoader().loadAsync("robot.glb");
scene.add(gltf.scene);
const mixer = new THREE.AnimationMixer(gltf.scene);
const walk = THREE.AnimationClip.findByName(
  gltf.animations, "Walk");
mixer.clipAction(walk).play();
const head = gltf.scene.getObjectByName("Head");
// and mixer.update(dt) in every frame
```

</td><td>

```ts
const robot = await engine.models.load("robot.glb");
robot.play("Walk");
const head = robot.find("Head");
engine.camera.fit(robot.root);
```

</td></tr>
<tr><td colspan="2">Picking</td></tr>
<tr><td>

```js
const raycaster = new THREE.Raycaster();
canvas.addEventListener("click", (event) => {
  const pointer = new THREE.Vector2(
    (event.offsetX / canvas.clientWidth) * 2 - 1,
    1 - (event.offsetY / canvas.clientHeight) * 2);
  raycaster.setFromCamera(pointer, camera);
  const [hit] = raycaster.intersectObjects(scene.children);
  if (hit) console.log(hit.object.name, hit.point);
});
```

</td><td>

```ts
canvas.addEventListener("click", (event) => {
  const hit = engine.pickAt(event.offsetX, event.offsetY, canvas);
  if (hit) console.log(engine.scene.getName(hit.nodeId), hit.position);
});
```

</td></tr>
<tr><td colspan="2">Cleaning up</td></tr>
<tr><td>

```js
scene.remove(mesh);
mesh.geometry.dispose();
mesh.material.dispose();
controls.dispose();
renderer.setAnimationLoop(null);
renderer.dispose();
```

</td><td>

```ts
engine.scene.remove(mesh);
engine.materials.remove(copper);
renderer.free();
engine.dispose(); // ends the controls and the loop as well
```

</td></tr>
</table>

Differences to know: of the directional lights only the sun casts shadows. Lights are no objects of
their own, so give a light a `node` to move it. UVs start at the top left as in glTF, so there is no
`flipY`. Every mesh throws and receives shadows until `engine.scene.setShadows()` says otherwise.

## Image effects

```ts
engine.postProcess.set({
  toneMap: "neutral",
  bloomEnabled: true,
  dofEnabled: true,
  dofFocusDistance: 4,
});
engine.scene.setSelected(mesh, true); // draws an outline around it
```

`PostProcessOptions` lists all of them. Temporal smoothing, reflections and light shafts need
WebGPU, the others also work with WebGL2 and on the CPU.

## On the CPU

```ts
import { initTria, TriaEngine } from "@tria-rs/web";

await initTria();
const engine = new TriaEngine(640, 360);
engine.camera.lookAt({ eye: [0, 1.5, 4.5], target: [0, 0, 0] });
engine.lights.enableStudioIbl(0.9).enableCsm(4, 1024, 120);
engine.postProcess.setCinematic(true);

const mat = engine.materials.create({
  baseColor: [0.85, 0.35, 0.12, 1.0],
  metallic: 0.75,
  roughness: 0.25,
  clearcoat: 0.4,
});
engine.scene.addPrimitive("copper_sphere", "sphere", mat, [0, 0, 0], [1.2, 1.2, 1.2]);

const rgba = engine.renderCpu();
const png = engine.exportPng();
const json = engine.exportSceneJson();
engine.dispose();
```

In Node, pass the bytes yourself:

```ts
import { readFileSync } from "node:fs";
import { initTriaSync } from "@tria-rs/web";

initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
```

Every method checks its arguments. A wrong value throws an `Error` at the call that names it,
for example ``"`sun direction` is [0, 0, 0], expected a finite vector that is not zero"``.

## Batches

A call between JavaScript and WebAssembly has a fixed cost, so large data crosses in one packed
`Float32Array`, `Float64Array` or `Uint32Array`: `scene.updateInstancesBatch`, `scene.updateTransformsBatch`,
`splats.loadPacked`, `particles.stepBatch`. `bench_runner.mjs` exports the benchmark functions
(`sampleCurvesBatch`, `bezier3dBatch`, `traverseFlat10k`, `traverseHier10k`,
`updateInstances10k`, `stepParticles100k`). From a source checkout,
`node scripts/benchmark-web.mjs` verifies and measures these six kernels; it does not compare rendering performance.

## Building

```sh
python3 scripts/web_sources.py --build   # both WebAssembly modules, from the repository root
cd packages/tria-web
npm ci                                   # installs the pinned TypeScript compiler
npm run build                            # generates dist; npm pack checks the fresh WASM binding first
npm test                                 # Node 22.18 or newer, no browser
```

`npm test` also typechecks every TypeScript block of this file, and runs those of the table
above, when it finds `tsc`.

`python3 scripts/web_sources.py` checks the fresh build binding against the committed Rust build inputs
and the exact CPU/GPU generated file inventory. It is a local integrity check, not a signed attestation.
For local debugging with manually built or reused bytes, `python3 scripts/web_sources.py --update`
records a **manual/unverified** binding; `python3 scripts/web_sources.py --allow-manual` explicitly
checks its integrity without asserting a fresh compilation. CI, source ZIPs and npm packing require
the fresh `--build` mode. A fresh build can recreate missing known Web-generated files in a checkout; missing Rust inputs or extra generated files remain errors. From a checkout, npm prepack also runs the Rust source check; from a standalone
package it can verify the recorded generated outputs only. After rebuilding in a checkout, stage the
new `wasm/BUILD_BINDING.json` and `wasm/SOURCES.sha256` and generated modules before packaging.
`TRIA_PAGE=web node scripts/browser-smoke.cjs` draws the example in a browser with Playwright. [Release controls](../../docs/RELEASE_VALIDATION.md) describes forced backends and the flat-canvas negative control.

From the repository root, `python3 scripts/npm_consumer.py` packs a fresh copy without prebuilt JavaScript, installs only that tarball in a clean consumer, and renders through both exported entry points.

## Licences

`@tria-rs/web` is MIT OR Apache-2.0. `THIRD_PARTY.txt` has the notices of the crates inside the
WebAssembly files, wgpu, naga and others. `python3 scripts/notices.py --web` writes it from the
lockfile and the crates, and `scripts/web_sources.py --build` runs that.
