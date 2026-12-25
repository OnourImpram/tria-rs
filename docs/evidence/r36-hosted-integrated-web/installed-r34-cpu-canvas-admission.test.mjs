// R34 CPU canvas admission guard. Real WASM owners, JS-only boundary spy;
// actual HTMLCanvasElement/WebGL2/2D pixels are checked by the browser verifier.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import * as cpu from "@tria-rs/web";
import * as gpu from "@tria-rs/web/gpu";
import { TriaEngine as RawCpu } from "@tria-rs/web/wasm";
import { TriaEngine as RawGpu } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

for (const [name, sdk, Raw, file] of [
  ["cpu", cpu, RawCpu, "tria_wasm_bg.wasm"],
  ["asset-enabled CPU", gpu, RawGpu, "tria_wasm_gpu_bg.wasm"],
]) {
  test(name + ": incompatible and disposed canvas blits reject before native rendering or resize", t => {
    sdk.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/" + file))));
    const a = new sdk.TriaEngine(64, 64), b = new sdk.TriaEngine(64, 64);
    let contextCalls = 0, writes = 0, rawCalls = 0;
    const sentinel = new Error("test intercepted CPU pointer rendering");
    // Stop any attempted pointer render here, especially a disposed raw
    // handle; never delegate the spy to generated bindings.
    t.mock.method(Raw.prototype, "render_cpu_ptr", () => {
      rawCalls++;
      throw sentinel;
    });
    const incompatible = {
      get width() { return 97; },
      set width(_value) { writes++; },
      get height() { return 65; },
      set height(_value) { writes++; },
      getContext(kind) {
        contextCalls++;
        assert.equal(kind, "2d");
        return null;
      },
    };
    try {
      b.setClearColor([0, 0, 0, 1]);
      b.postProcess.set({toneMap: "linear"});
      b.camera.lookAt({eye: [0, 0, 4], target: [0, 0, 0]});
      const material = b.materials.create({unlit: true, baseColor: [0, 0, 1, 1]});
      b.scene.addPrimitive("independent live sphere", "sphere", material);
      const beforePixels = Buffer.from(b.renderCpu());
      const before = b.telemetry(), scene = b.exportSceneJson();
      assert.equal(before.nodes, 1);
      assert.ok(beforePixels.some((v, i) => i % 4 === 2 && v === 255));
      assert.throws(() => b.renderToCanvas(incompatible),
        e => e !== sentinel && e.message === "Failed to acquire 2D blit context");
      assert.equal(contextCalls, 1);
      assert.equal(writes, 0);
      assert.equal(rawCalls, 0);
      assert.equal(b.telemetry().frame_count, before.frame_count);
      assert.equal(b.exportSceneJson(), scene);

      a.dispose();
      assert.throws(() => a.renderToCanvas(incompatible),
        e => e !== sentinel && e.message === "TriaEngine has been disposed");
      assert.equal(contextCalls, 1, "disposed owner must not bind or inspect a canvas");
      assert.equal(writes, 0);
      assert.equal(rawCalls, 0);
      assert.equal(b.telemetry().frame_count, before.frame_count);
      assert.deepEqual(Buffer.from(b.renderCpu()), beforePixels);
      assert.equal(b.exportSceneJson(), scene);
    } finally {
      a.dispose();
      b.dispose();
    }
  });
}
