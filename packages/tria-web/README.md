# `@tria-rs/web`

TypeScript SDK for **Tria.rs v1.0.0**. The scene, physics, particles and splats live in
WebAssembly, and the picture is drawn on the GPU or on the CPU.

| Import | Draws with | WebAssembly | gzip |
|---|---|---|---|
| `@tria-rs/web` | CPU, also in Node | 0.7 MB | 253 kB |
| `@tria-rs/web/gpu` | WebGPU, WebGL2 and CPU | 2.7 MB | 917 kB |

Both have the same `TriaEngine`. They are separate modules, so CPU users do not download the
GPU renderer. Import everything from one of them, not from both. The sizes are those of the
`.wasm` files on 22 December 2026, with `gzip -9`.

## On a canvas with the GPU

```ts
import { GpuRenderer, initTria, TriaEngine } from "@tria-rs/web/gpu";

await initTria();
const canvas = document.querySelector("canvas")!;
const engine = new TriaEngine(canvas.width, canvas.height);
engine.camera.lookAt({ eye: [3, 2, 5], target: [0, 0, 0] });
engine.lights.setSun([0.5, 0.8, 0.4], [3, 3, 3]);
const copper = engine.materials.create({ baseColor: [0.9, 0.4, 0.2, 1], metallic: 1, roughness: 0.3 });
const ball = engine.scene.addPrimitive("ball", "sphere", copper);

const renderer = await GpuRenderer.create(canvas);
console.log(renderer.backend); // "webgpu" or "webgl2"

requestAnimationFrame(function frame(ms) {
  engine.scene.setTransform(ball, [0, Math.sin(ms / 500) / 2, 0]);
  renderer.render(engine);
  requestAnimationFrame(frame);
});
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
`Float32Array`, `Float64Array` or `Uint32Array`: `scene.updateInstancesBatch`,
`splats.loadPacked`, `particles.stepBatch`. `bench_runner.mjs` exports the benchmark functions
(`sampleCurvesBatch`, `bezier3dBatch`, `traverseFlat10k`, `traverseHier10k`,
`updateInstances10k`, `stepParticles100k`) for `batch_sweep_bench.mjs`.

## Building

```sh
python3 scripts/web_sources.py --build   # both WebAssembly modules, from the repository root
cd packages/tria-web
npm run build                            # dist, needs TypeScript
npm test                                 # Node 22.18 or newer, no browser
```

`python3 scripts/web_sources.py` tells whether the committed modules match the Rust sources.
`TRIA_PAGE=web node scripts/browser-smoke.cjs` draws the example in a browser with Playwright.
