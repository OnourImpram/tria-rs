// R32 test-first explicit renderer/engine owner boundary. UNEXECUTED/UNCOMPILED.
// Real WASM engines, intercepted raw renderer factory and draw stub. No GPU
// device/browser; the stale wrapper is never passed into native rendering.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { GpuRenderer, initTriaSync, TriaEngine, TriaGpuError } from "@tria-rs/web/gpu";
import { initTriaSync as initCpu, TriaEngine as CpuEngine } from "@tria-rs/web";
import { GpuRenderer as RawRenderer, TriaEngine as RawEngine } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

before(() => {
  initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
  initCpu(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
});

class Canvas extends EventTarget {
  width = 16;
  height = 16;
  getContext() { return null; }
}

const wanted = {
  instances: 1, triangles: 2, drawCalls: 3, shadowDrawCalls: 4,
  residentMeshes: 5, residentTextures: 6,
};
const image = engine => Buffer.from(engine.renderCpu());

for (const backend of ["webgpu", "webgl2"]) {
  test(backend + ": explicit render of a disposed engine rejects before the raw renderer boundary", async t => {
    const sentinel = new Error("test intercepted an attempted stale raw renderer entry");
    const liveRaw = [];
    let retiredRaw, staleCalls = 0, draws = 0, frees = 0, opens = 0;
    let staleAttempt = false, renderer;
    // Replace the factory, not a native object. Even if the owner guard is
    // missing, the only possible stale entry is this JS spy. Do not access
    // the raw engine pointer, call its methods, or delegate to wasm-bindgen.
    t.mock.method(RawRenderer, "create", async (_canvas, requestedBackend) => {
      assert.equal(requestedBackend, backend);
      opens++;
      return {
        label: () => "test-only simulated " + backend,
        render(raw) {
          if (staleAttempt) {
            staleCalls++;
            assert.equal(raw, retiredRaw, "the intercepted entry was the retired owner's wrapper");
            throw sentinel;
          }
          assert.notEqual(raw, retiredRaw, "retired raw wrapper must not be used by a live control");
          assert.ok(raw instanceof RawEngine);
          liveRaw.push(raw);
          draws++;
          return Float64Array.of(1, 2, 3, 4, 5, 6);
        },
        free() { assert.equal(frees++, 0, "test raw renderer must be freed only once"); },
      };
    });

    const a = new TriaEngine(16, 16), b = new TriaEngine(16, 16);
    const wrongModule = new CpuEngine(16, 16);
    try {
      renderer = await GpuRenderer.create(new Canvas(), { backend, autoRestore: false });
      assert.equal(renderer.backend, backend);
      assert.equal(opens, 1);
      assert.equal(renderer.state, "ready");
      b.setClearColor([0, 0, 0, 1]);
      b.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
      const material = b.materials.create({ unlit: true, baseColor: [1, 0, 0, 1] });
      b.scene.addPrimitive("independent live sphere", "sphere", material);
      const before = image(b);
      const scene = b.exportSceneJson();
      const nodes = b.telemetry().nodes;
      assert.ok(before.some((v, i) => i % 4 === 0 && v > before[i + 1] + 20 && v > before[i + 2] + 20),
        "the independent real engine has a visible CPU-rendered witness");
      assert.equal(nodes, 1);

      // Both real live engines can be drawn by the same independent wrapper.
      assert.deepEqual(renderer.render(a), wanted);
      assert.deepEqual(renderer.render(b), wanted);
      assert.equal(draws, 2);
      assert.notEqual(liveRaw[0], liveRaw[1]);
      const rawA = liveRaw[0], rawB = liveRaw[1];
      assert.throws(() => renderer.render(wrongModule), TypeError);

      a.dispose();
      retiredRaw = rawA; // keep only JS identity, never dereference the freed handle
      assert.equal(renderer.state, "ready", "disposing one engine does not free the renderer owner");
      assert.equal(frees, 0);
      let rejected = { returned: true };
      staleAttempt = true;
      try { renderer.render(a); }
      catch (error) { rejected = { returned: false, error }; }
      finally { staleAttempt = false; }

      // These controls run even on the expected-red baseline.
      assert.equal(renderer.state, "ready");
      assert.equal(renderer.error, null);
      assert.equal(frees, 0);
      assert.equal(opens, 1);
      assert.deepEqual(renderer.render(b), wanted);
      assert.equal(liveRaw.at(-1), rawB);
      assert.equal(draws, 3, "only admitted live draws count");
      assert.equal(b.exportSceneJson(), scene);
      assert.equal(b.telemetry().nodes, nodes);
      assert.deepEqual(image(b), before);

      renderer.free();
      renderer.free();
      assert.equal(frees, 1);
      assert.equal(renderer.state, "freed");
      assert.throws(() => renderer.render(a),
        error => error instanceof TriaGpuError && error.code === "freed",
        "freed renderer retains its existing first rejection precedence");
      assert.equal(draws, 3);

      assert.equal(staleCalls, 0, "disposed engine reached raw renderer boundary (spy stopped it safely)");
      assert.equal(rejected.returned, false, "disposed engine render must reject synchronously");
      assert.notEqual(rejected.error, sentinel);
      assert.notEqual(rejected.error?.cause, sentinel, "the spy is not a disposed-owner rejection");
      assert.match(String(rejected.error?.message ?? rejected.error), /disposed|freed/i);
    } finally {
      renderer?.free();
      a.dispose();
      b.dispose();
      wrongModule.dispose();
    }
  });
}
