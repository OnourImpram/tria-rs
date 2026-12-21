/**
 * Node ESM challenger runner for Tria.rs v1.0.0 (`batch_sweep_bench.mjs --mode pair`).
 *
 * Loads the compiled release `tria_wasm_bg.wasm` once at module load and uses
 * pre-allocated WASM linear-memory scratch buffers to avoid per-call malloc/free.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  initSync,
  bench_bezier3d_in_ptr,
  bench_bezier3d_out_ptr,
  bench_curve_in_ptr,
  bench_curve_out_ptr,
  bench_instances_ptr,
  bezier3d_batch,
  bezier3d_scratch,
  sample_curves_batch,
  sample_curves_scratch,
  step_particles_100k,
  traverse_flat_10k,
  traverse_hier_10k,
  update_instances_10k,
  wasm_memory,
} from "./wasm/tria_wasm.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const wasmPath = path.join(__dirname, "wasm", "tria_wasm_bg.wasm");
const wasmBytes = fs.readFileSync(wasmPath);
initSync({ module: wasmBytes });

const mem = wasm_memory();
const curveInPtr = bench_curve_in_ptr();
const curveOutPtr = bench_curve_out_ptr();
const bezier3dInPtr = bench_bezier3d_in_ptr();
const bezier3dOutPtr = bench_bezier3d_out_ptr();
const instPtr = bench_instances_ptr();

let cachedBuf = mem.buffer;
let curveInView = new Float64Array(cachedBuf, curveInPtr, 4096 * 5);
let curveOutView = new Float64Array(cachedBuf, curveOutPtr, 4096);
let bezier3dInView = new Float64Array(cachedBuf, bezier3dInPtr, 4096 * 13);
let bezier3dOutView = new Float64Array(cachedBuf, bezier3dOutPtr, 4096 * 3);
let instView = new Float32Array(cachedBuf, instPtr, 160000);

function refreshViewsIfGrown() {
  if (mem.buffer !== cachedBuf) {
    cachedBuf = mem.buffer;
    curveInView = new Float64Array(cachedBuf, curveInPtr, 4096 * 5);
    curveOutView = new Float64Array(cachedBuf, curveOutPtr, 4096);
    bezier3dInView = new Float64Array(cachedBuf, bezier3dInPtr, 4096 * 13);
    bezier3dOutView = new Float64Array(cachedBuf, bezier3dOutPtr, 4096 * 3);
    instView = new Float32Array(cachedBuf, instPtr, 160000);
  }
}

export function sampleCurvesBatch(packedFloat64) {
  const count = (packedFloat64.length / 5) | 0;
  if (count > 4096) return sample_curves_batch(packedFloat64);
  refreshViewsIfGrown();
  curveInView.set(packedFloat64);
  sample_curves_scratch(count);
  return curveOutView.subarray(0, count);
}

export function bezier3dBatch(packedFloat64) {
  const count = (packedFloat64.length / 13) | 0;
  if (count > 4096) return bezier3d_batch(packedFloat64);
  refreshViewsIfGrown();
  bezier3dInView.set(packedFloat64);
  bezier3d_scratch(count);
  return bezier3dOutView.subarray(0, count * 3);
}

export function traverseFlat10k() {
  return traverse_flat_10k();
}

export function traverseHier10k() {
  return traverse_hier_10k();
}

export function updateInstances10k(outMatrices, time) {
  const sum = update_instances_10k(time);
  refreshViewsIfGrown();
  outMatrices.set(instView);
  return sum;
}

export function stepParticles100k(dt) {
  return step_particles_100k(dt);
}
