import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const file = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(file("")); gpu.initTriaSync(file("_gpu")); });
const cloud = new Float32Array([0, 0, 0, 0.3, 0.3, 0.3, 0, 0, 0, 1, 0, 1, 0, 1]);

for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${kind}: successful scene import retires runtime emitters and splats, failed import does not`, () => {
    const e = new sdk.TriaEngine(64, 64), empty = new sdk.TriaEngine(64, 64);
    try {
      const blank = empty.exportSceneJson(), emptyImage = empty.renderCpu();
      const telemetry = () => {
        const { active_particles, splats } = e.telemetry();
        return [active_particles, splats];
      };
      const addEffects = () => {
        assert.equal(e.particles.addPreset("fountain", [0, 0, 0], 123n), 0, "fresh emitter list");
        const active = e.particles.stepBatch(0.1);
        assert.ok(active > 0);
        assert.equal(e.splats.loadPacked(cloud), 1);
        assert.equal(e.splats.project(), 1);
        return active;
      };
      const active = addEffects(), effected = e.renderCpu();
      assert.notDeepEqual(effected, emptyImage);
      assert.deepEqual(telemetry(), [active, 1]);

      // Invalid documents fail before the runtime effects or their draw batches change.
      assert.throws(() => e.importSceneJson("{ invalid JSON"));
      assert.deepEqual(telemetry(), [active, 1]);
      assert.equal(e.particles.stepBatch(0), active);
      assert.equal(e.splats.project(), 1);
      assert.deepEqual(e.renderCpu(), effected);

      // The replacement document has no runtime-only resources. The old
      // effects cannot reappear on the next caller-driven update/projection.
      assert.equal(e.importSceneJson(blank), 0);
      assert.deepEqual(e.renderCpu(), emptyImage);
      assert.deepEqual(telemetry(), [0, 0]);
      assert.equal(e.particles.stepBatch(0.25), 0);
      assert.equal(e.splats.project(), 0);
      assert.deepEqual(e.renderCpu(), emptyImage);

      // Repeated scene loads do not accumulate old emitters or clouds;
      // the new scene can still use the effects normally.
      for (let round = 0; round < 6; round += 1) {
        assert.equal(addEffects(), active);
        assert.deepEqual(telemetry(), [active, 1]);
        assert.notDeepEqual(e.renderCpu(), emptyImage);
        e.importSceneJson(blank);
        assert.deepEqual(telemetry(), [0, 0]);
      }
      assert.equal(e.particles.stepBatch(0.5), 0);
      assert.equal(e.splats.project(), 0);
      assert.deepEqual(e.renderCpu(), emptyImage);
    } finally { e.dispose(); empty.dispose(); }
  });
}
