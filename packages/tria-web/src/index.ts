import init, {
  initSync,
  TriaEngine as WasmTriaEngine,
  bench_bezier3d_in_ptr,
  bench_bezier3d_out_ptr,
  bench_curve_in_ptr,
  bench_curve_out_ptr,
  bench_instances_ptr,
  bezier3d_batch,
  bezier3d_scratch,
  reset_particles_100k,
  sample_curves_batch,
  sample_curves_scratch,
  step_particles_100k,
  transform_point_identity,
  traverse_flat_10k,
  traverse_hier_10k,
  tria_wasm_version,
  update_instances_10k,
  wasm_memory,
  type InitInput,
} from "../wasm/tria_wasm.js";

import { EngineBase } from "./engine.ts";
import { checkViewportDimensions } from "./options.ts";

export { FrameLoop, OrbitControls } from "./controls.ts";
export {
  Camera,
  EngineBase,
  Geometries,
  Lights,
  Materials,
  Particles,
  Physics,
  PostProcess,
  Scene,
  ShaderGraph,
  Splats,
  Textures,
} from "./engine.ts";
export { rgb } from "./options.ts";
export type * from "./types.ts";

let initialized = false;
let initializing: Promise<void> | null = null;
const MAX_SCRATCH_CURVES = 4096;
let cachedBuf: ArrayBufferLike | null = null;
let curveInView: Float64Array | null = null;
let curveOutView: Float64Array | null = null;
let bezier3dInView: Float64Array | null = null;
let bezier3dOutView: Float64Array | null = null;
let instView: Float32Array | null = null;

function refreshViewsIfGrown(): void {
  const mem = wasm_memory();
  if (cachedBuf !== mem.buffer || !curveInView || !curveOutView || !bezier3dInView || !bezier3dOutView || !instView) {
    // The first pointer lookup lazily allocates the resident benchmark state,
    // which may grow WASM memory and detach the original buffer. Resolve all
    // offsets before capturing the buffer used by the refreshed views.
    const curveInPtr = bench_curve_in_ptr();
    const curveOutPtr = bench_curve_out_ptr();
    const bezier3dInPtr = bench_bezier3d_in_ptr();
    const bezier3dOutPtr = bench_bezier3d_out_ptr();
    const instPtr = bench_instances_ptr();
    const buffer = mem.buffer;
    curveInView = new Float64Array(buffer, curveInPtr, MAX_SCRATCH_CURVES * 5);
    curveOutView = new Float64Array(buffer, curveOutPtr, MAX_SCRATCH_CURVES);
    bezier3dInView = new Float64Array(buffer, bezier3dInPtr, MAX_SCRATCH_CURVES * 13);
    bezier3dOutView = new Float64Array(buffer, bezier3dOutPtr, MAX_SCRATCH_CURVES * 3);
    instView = new Float32Array(buffer, instPtr, 160_000);
    cachedBuf = buffer;
  }
}

/**
 * Initializes the Tria.rs WebAssembly module asynchronously (browser or bundler).
 * Concurrent calls share the first initialization; later calls are no-ops.
 */
export function initTria(moduleOrPath?: InitInput): Promise<void> {
  if (initialized) return Promise.resolve();
  // wasm-bindgen's generated initializer is not single-flight. A second completion
  // would replace its heap and invalidate every engine created in the meantime.
  initializing ??= init(moduleOrPath === undefined ? undefined : { module_or_path: moduleOrPath })
    .then(() => { initialized = true; })
    .finally(() => { initializing = null; });
  return initializing;
}

/**
 * Initializes the Tria.rs WebAssembly module synchronously from compiled bytes or a `WebAssembly.Module`
 * (ideal for Node ESM and zero-overhead test/benchmark runners).
 * Throws if asynchronous initialization is already pending; await `initTria()` instead.
 */
export function initTriaSync(moduleBytes: BufferSource | WebAssembly.Module): void {
  if (initialized) return;
  if (initializing) throw new Error("Asynchronous Tria initialization is in progress; await initTria()");
  initSync({ module: moduleBytes });
  initialized = true;
}

/** Returns the compiled Rust `tria-wasm` crate version. */
export function version(): string {
  return tria_wasm_version();
}

/** Verifies WASM math bridge liveness via identity transform. */
export function transformPointIdentity(x: number, y: number, z: number): Float32Array {
  return transform_point_identity(x, y, z);
}

/**
 * Packed 1D CSS cubic-bezier batch evaluator (`[t, x1, y1, x2, y2]` per row -> `N` floats).
 * Uses pre-allocated WASM scratch views refreshed automatically if linear memory grows.
 */
export function sampleCurvesBatch(packedFloat64: Float64Array): Float64Array {
  const count = (packedFloat64.length / 5) | 0;
  if (count > MAX_SCRATCH_CURVES) return sample_curves_batch(packedFloat64);
  refreshViewsIfGrown();
  curveInView!.set(packedFloat64);
  sample_curves_scratch(count);
  return curveOutView!.subarray(0, count);
}

/**
 * Packed 3D cubic Bezier batch evaluator (`[t, p0..p3]` 13 floats per row -> `N * 3` floats).
 * Uses pre-allocated WASM scratch views refreshed automatically if linear memory grows.
 */
export function bezier3dBatch(packedFloat64: Float64Array): Float64Array {
  const count = (packedFloat64.length / 13) | 0;
  if (count > MAX_SCRATCH_CURVES) return bezier3d_batch(packedFloat64);
  refreshViewsIfGrown();
  bezier3dInView!.set(packedFloat64);
  bezier3d_scratch(count);
  return bezier3dOutView!.subarray(0, count * 3);
}

/** Traverses a persistent 10,000-node flat `tria::scene::Scene` inside WASM linear memory. */
export function traverseFlat10k(): number {
  return traverse_flat_10k();
}

/** Traverses a persistent 10,000-node depth-4 hierarchical `tria::scene::Scene` inside WASM linear memory. */
export function traverseHier10k(): number {
  return traverse_hier_10k();
}

/**
 * Updates 10,000 instance transforms in WASM linear memory and copies the resulting
 * `160,000` column-major floats into `outMatrices` in a single memcpy.
 */
export function updateInstances10k(outMatrices: Float32Array, time: number): number {
  const sum = update_instances_10k(time);
  refreshViewsIfGrown();
  const count = Math.min(outMatrices.length, 160_000);
  outMatrices.set(instView!.subarray(0, count));
  return sum;
}

/** Resets the 100,000 WASM-resident SoA particles to their deterministic initial seed. */
export function resetParticles100k(): void {
  reset_particles_100k();
}

/** Steps 100,000 WASM-resident SoA particles by `dt` seconds and returns the Y-position checksum. */
export function stepParticles100k(dt: number): number {
  return step_particles_100k(dt);
}

/**
 * High-level TypeScript facade around a stateful WASM-resident `TriaEngine`.
 *
 * All heavy state (`Stage`, `PhysicsWorld`, `ParticleSystem`, `SplatCloud`,
 * `SoftwareFramebuffer`) stays inside Rust/WASM linear memory; JavaScript drives
 * frames via coarse-grained and packed typed-array calls.
 */
export class TriaEngine extends EngineBase {
  constructor(width: number, height: number) {
    checkViewportDimensions(width, height);
    super(new WasmTriaEngine(width, height), wasm_memory);
  }
}
