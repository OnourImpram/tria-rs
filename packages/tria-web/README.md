# `@tria-rs/web`

TypeScript SDK and packed-batch WebAssembly bridge for **Tria.rs v1.0.0**.

## Batch-Boundary Architecture

Single-call JS <-> WASM crossings carry per-call marshaling overhead. `@tria-rs/web` keeps all heavy 3D state (`Stage`, `PhysicsWorld`, `ParticleSystem`, `SplatCloud`, `SoftwareFramebuffer`) resident in Rust/WASM linear memory and crosses the boundary with coarse-grained methods or packed `Float32Array` / `Float64Array` / `Uint32Array` batches.

## Quick Start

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

## Paired Benchmark Runner (`batch_sweep_bench.mjs`)

`packages/tria-web/bench_runner.mjs` exports the full challenger contract (`sampleCurvesBatch`, `bezier3dBatch`, `traverseFlat10k`, `traverseHier10k`, `updateInstances10k`, `stepParticles100k`) backed by release-compiled `packages/tria-web/wasm/tria_wasm_bg.wasm`.
