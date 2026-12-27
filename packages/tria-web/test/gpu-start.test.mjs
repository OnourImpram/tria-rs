import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { GpuRenderer, TriaGpuError, initTria } from "../dist/gpu.js";

const wasm = readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url));

test("create() while the module is on its way lets the browser open the GPU at once", async (t) => {
  const order = [], had = Object.getOwnPropertyDescriptor(globalThis, "navigator");
  const gpu = { requestAdapter: async (options) => { order.push(["adapter", options]); throw new Error("none"); } };
  Object.defineProperty(globalThis, "navigator", { configurable: true, value: { gpu } });
  t.after(() => (had ? Object.defineProperty(globalThis, "navigator", had) : delete globalThis.navigator));
  const canvas = () => ({ width: 4, height: 4, getContext(...what) { order.push(what); return null; } });
  const code = (expected) => (error) => error instanceof TriaGpuError && error.code === expected;

  await assert.rejects(GpuRenderer.create(canvas(), { backend: "webgl2" }), code("not_initialized"));
  assert.deepEqual(order, []);

  // One that does not arrive is the error of both.
  const broken = initTria(new Uint8Array(3));
  const waiting = canvas(), lost = GpuRenderer.create(waiting, { backend: "webgl2" });
  await Promise.all([assert.rejects(broken), assert.rejects(lost, WebAssembly.CompileError)]);
  order.length = 0;

  const ready = initTria(wasm).then(() => order.push("ready"));
  const gl = GpuRenderer.create(waiting, { backend: "webgl2" });
  const card = GpuRenderer.create(canvas(), { backend: "webgpu" });
  await assert.rejects(GpuRenderer.create(waiting), code("canvas_in_use"));
  const early = order.splice(0);
  assert.deepEqual(early, [["webgl2", { antialias: false }], ["adapter", { powerPreference: "high-performance" }]]);
  await Promise.all([ready, assert.rejects(gl, code("canvas_unavailable")), assert.rejects(card, TriaGpuError)]);
  assert.equal(order[0], "ready", "the engine asks when it is there");
});
