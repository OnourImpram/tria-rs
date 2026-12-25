// Each worker has fresh wasm-bindgen globals. Never dereference a handle from a replaced heap.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { isMainThread, Worker, workerData } from "node:worker_threads";

const modules = ["index", "gpu"];
const cases = ["concurrent", "sync-overlap", "failure-retry"];

if (isMainThread) {
  for (const module of modules) for (const name of cases) {
    test(module + ": initialization " + name, async () => {
      await new Promise((resolve, reject) => {
        const worker = new Worker(new URL(import.meta.url), { workerData: { module, name } });
        worker.once("error", reject);
        worker.once("exit", code => code === 0 ? resolve() : reject(new Error("Worker exited " + code)));
      });
    });
  }
} else {
  const { module, name } = workerData;
  const flavor = module === "gpu" ? "tria_wasm_gpu" : "tria_wasm";
  const sdk = await import("../src/" + module + ".ts");
  const bindings = await import("../wasm/" + flavor + ".js");
  const bytes = readFileSync(new URL("../wasm/" + flavor + "_bg.wasm", import.meta.url));
  let release, refuse;
  const waiting = new Promise((resolve, reject) => { release = resolve; refuse = reject; });
  let fetches = 0;
  globalThis.fetch = () => { fetches++; return waiting; };

  const first = sdk.initTria("https://example.invalid/tria.wasm");
  // Use normal public InitInput (URLs/bytes), not private binding handles.
  if (name === "concurrent") {
    const second = sdk.initTria("https://example.invalid/other.wasm");
    assert.equal(first, second, "callers should share one in-flight promise");
    assert.equal(fetches, 1);
    release(new Response(bytes, { headers: { "Content-Type": "application/wasm" } }));
    await Promise.all([first, second]);
  } else if (name === "sync-overlap") {
    assert.throws(() => sdk.initTriaSync(bytes), /initialization is in progress/);
    release(new Response(bytes, { headers: { "Content-Type": "application/wasm" } }));
    await first;
  } else {
    const second = sdk.initTria(bytes);
    const results = Promise.allSettled([first, second]);
    refuse(new Error("request failed"));
    for (const result of await results) {
      assert.equal(result.status, "rejected");
      assert.match(result.reason.message, /request failed/);
    }
    await sdk.initTria(bytes);
  }

  const memory = bindings.wasm_memory();
  const engine = new sdk.TriaEngine(61, 67);
  engine.scene.addPrimitive("sphere", "sphere", engine.materials.create({ baseColor: [1, 0, 0, 1] }));
  await sdk.initTria(bytes);
  // A sync call after successful async initialization is still a no-op.
  sdk.initTriaSync(bytes);
  assert.equal(bindings.wasm_memory(), memory);
  assert.deepEqual([engine.width, engine.height, engine.scene.ids().length], [61, 67, 1]);
  engine.dispose();
}
