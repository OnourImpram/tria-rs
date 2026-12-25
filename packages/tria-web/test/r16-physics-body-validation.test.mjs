import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const file = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(file("")); gpu.initTriaSync(file("_gpu")); });
const smallest = 2 ** -149;
const underflow = 2 ** -150;
const maxF32 = Math.fround(3.4028234663852886e38);
const sdkError = (pattern) => (error) => error instanceof Error && pattern.test(error.message);
const kinds = [
  ["sphere", (e, n, mass, size = 0.25) => e.physics.addSphere(n, size, mass)],
  ["box", (e, n, mass, size = 0.25) => e.physics.addBox(n, [size, size, size], mass)],
  ["capsule", (e, n, mass, size = 0.25) => e.physics.addCapsule(n, size, size, mass)],
];

for (const [module, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${module}: invalid dynamic mass or inertia cannot consume a body slot or poison scene pixels`, () => {
    const e = new sdk.TriaEngine(64, 64);
    try {
      const seed = e.scene.addGroup("retired", { position: [10, 0, 0] });
      const oldId = e.physics.addSphere(seed, 0.25, 1);
      e.scene.remove(seed);
      assert.equal(e.telemetry().physics_bodies, 0);
      const material = e.materials.create({ unlit: true, baseColor: [1, 0, 0, 1] });
      const node = e.scene.addPrimitive("candidate", "sphere", material, [0, 2, 0]);
      e.camera.lookAt({ eye: [0, 2, 4], target: [0, 2, 0] });
      const before = e.scene.getTransform(node), pixels = e.renderCpu();
      for (const [shape, add] of kinds) {
        assert.throws(() => add(e, node, smallest), sdkError(/inverse mass/), `${shape} inverse mass overflow`);
        assert.throws(() => add(e, node, maxF32, 2), sdkError(/inertia/), `${shape} inertia overflow`);
        assert.equal(e.telemetry().physics_bodies, 0);
        assert.equal(e.physics.step(1 / 60), 0);
        assert.equal(e.physics.raycast([0, 2, 3], [0, 0, -1], 6), null);
        assert.deepEqual(e.scene.getTransform(node), before);
        assert.deepEqual(e.renderCpu(), pixels);
      }
      const next = e.physics.addSphere(node, 0.25, 1);
      assert.equal(next, oldId + 1, "failed creation consumes no stable handle");
      assert.equal(e.physics.step(1 / 60), 1);
      assert.ok(e.scene.getTransform(node).position[1] < before.position[1]);
      assert.deepEqual(e.scene.getTransform(node).rotation, [0, 0, 0, 1]);
      assert.doesNotThrow(() => e.renderCpu());
    } finally { e.dispose(); }
  });

  test(`${module}: a nonzero mass must not silently become static through f32 underflow`, () => {
    const e = new sdk.TriaEngine(32, 32);
    try {
      const node = e.scene.addGroup("body", { position: [0, 2, 0] });
      const before = e.scene.getTransform(node);
      for (const [shape, add] of kinds) {
        for (const invalid of [underflow, -underflow]) {
          assert.throws(() => add(e, node, invalid), (error) => error instanceof RangeError && /mass/.test(error.message), `${shape}: ${invalid}`);
          assert.equal(e.telemetry().physics_bodies, 0);
          assert.equal(e.physics.step(1 / 60), 0);
          assert.deepEqual(e.scene.getTransform(node), before);
        }
      }
      assert.equal(e.physics.addSphere(node, 0.25, 0), 0, "exact zero mass remains static");
      e.physics.step(1 / 60);
      assert.deepEqual(e.scene.getTransform(node), before);
    } finally { e.dispose(); }
  });

  test(`${module}: ordinary, static and representable extreme masses preserve valid motion`, () => {
    for (const [shape, add] of kinds) {
      for (const mass of [0, 1, 1e-18, 1e18]) {
        const e = new sdk.TriaEngine(32, 32);
        try {
          const node = e.scene.addGroup("body", { position: [0, 2, 0] });
          assert.equal(add(e, node, mass), 0);
          assert.equal(e.physics.step(1 / 60), 1);
          const pose = e.scene.getTransform(node);
          assert.ok(pose.position.every(Number.isFinite), `${shape}: ${mass}`);
          if (mass === 0) assert.deepEqual(pose.position, [0, 2, 0]);
          else assert.ok(pose.position[1] < 2, `${shape}: ${mass} still falls`);
          assert.deepEqual(pose.rotation, [0, 0, 0, 1]);
        } finally { e.dispose(); }
      }
    }
  });
}
