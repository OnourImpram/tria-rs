import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { isMainThread, Worker, workerData } from "node:worker_threads";

// Each worker gets fresh wasm-bindgen globals and lazily allocated scratch buffers.
// Inputs are complete ordinary Float64Array rows, never forged metadata or lengths.
const cases = ["first CSS curve", "first 3D curve", "memory growth", "scratch capacity and fallback"];
if (isMainThread) {
  for (const name of cases) {
    test(`CPU scratch: ${name}`, async () => {
      await new Promise((resolve, reject) => {
        const worker = new Worker(new URL(import.meta.url), { workerData: name });
        worker.once("error", reject);
        worker.once("exit", code => code === 0 ? resolve() : reject(new Error(`Worker exited ${code}`)));
      });
    });
  }
} else {
  const sdk = await import("../src/index.ts");
  const raw = await import("../wasm/tria_wasm.js");
  sdk.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  const memory = raw.wasm_memory();
  const css = Float64Array.of(.5, 0, 0, 1, 1);
  const bezier = Float64Array.of(.5, 0, 0, 0, 1, 2, 3, 2, 4, 6, 3, 6, 9);

  function assertScratch(actual, expected) {
    assert.equal(actual.buffer, memory.buffer, "small batches remain zero-copy WASM views");
    assert.deepEqual(actual, new Float64Array(expected));
  }

  function compareWithRaw(sample, reference, input) {
    // The allocating reference may itself grow memory; compute it first, before
    // obtaining the ephemeral scratch output view.
    const expected = reference(input);
    assertScratch(sample(input), expected);
  }

  function checkInstances() {
    const time = .75;
    const output = new Float32Array(160_000);
    const expectedSum = raw.update_instances_10k(time);
    const reference = new Float32Array(memory.buffer, raw.bench_instances_ptr(), 160_000).slice();
    assert.equal(sdk.updateInstances10k(output, time), expectedSum);
    assert.deepEqual(output, reference);
  }

  if (workerData === "first CSS curve") {
    // No allocating raw reference call before the initial public SDK call.
    const first = sdk.sampleCurvesBatch(css);
    assertScratch(first, [.5]);
    assertScratch(sdk.sampleCurvesBatch(css), [.5]);
    compareWithRaw(sdk.sampleCurvesBatch, raw.sample_curves_batch, css);
  } else if (workerData === "first 3D curve") {
    const first = sdk.bezier3dBatch(bezier);
    assertScratch(first, [1.5, 3, 4.5]);
    assertScratch(sdk.bezier3dBatch(bezier), [1.5, 3, 4.5]);
    compareWithRaw(sdk.bezier3dBatch, raw.bezier3d_batch, bezier);
  } else if (workerData === "memory growth") {
    // Begin with instance updates so this control can pass independently of
    // either curve's first-call initialization behavior.
    checkInstances();
    const old = sdk.sampleCurvesBatch(css);
    assertScratch(old, [.5]);
    assertScratch(sdk.bezier3dBatch(bezier), [1.5, 3, 4.5]);
    const oldBuffer = memory.buffer;
    // A single bounded, standard WebAssembly page grow invalidates all cached
    // views without altering any resident scratch content or its offsets.
    memory.grow(1);
    assert.notEqual(memory.buffer, oldBuffer);
    assert.equal(old.byteLength, 0);
    assertScratch(sdk.sampleCurvesBatch(css), [.5]);
    assertScratch(sdk.bezier3dBatch(bezier), [1.5, 3, 4.5]);
    checkInstances();
    compareWithRaw(sdk.sampleCurvesBatch, raw.sample_curves_batch, css);
    compareWithRaw(sdk.bezier3dBatch, raw.bezier3d_batch, bezier);
  } else {
    // Warm the resident state via the instance path, then compare the exact
    // small-batch capacity and the allocating fallback on complete rows.
    checkInstances();
    for (const [row, sample, reference] of [
      [css, sdk.sampleCurvesBatch, raw.sample_curves_batch],
      [bezier, sdk.bezier3dBatch, raw.bezier3d_batch],
    ]) {
      const packed = new Float64Array(4097 * row.length);
      for (let i = 0; i < 4097; i++) {
        packed.set(row, i * row.length);
        packed[i * row.length] = i % 3 / 2; // includes both endpoints and midpoint
      }
      compareWithRaw(sample, reference, packed.subarray(0, 4096 * row.length));
      const expected = reference(packed);
      const actual = sample(packed);
      assert.deepEqual(actual, expected);
      assert.notEqual(actual.buffer, memory.buffer, "large batches retain the allocating fallback");
      compareWithRaw(sample, reference, row);
    }
  }
}
