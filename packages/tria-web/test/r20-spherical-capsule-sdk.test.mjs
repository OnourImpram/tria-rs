// Public SDK control for the exact-zero spherical mesh CCD exception.
// Positive-height capsules still use the limited center path.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const bytes = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(bytes("")); gpu.initTriaSync(bytes("_gpu")); });

function fall(sdk, shape, x, z) {
  const e = new sdk.TriaEngine(32, 32);
  try {
    const tile = e.geometries.create({
      positions: [0, 0, -1, 0, 0, 1, 2, 0, 0],
      indices: [0, 1, 2],
    });
    e.physics.addStaticMesh(tile);
    const node = e.scene.addGroup("falling", { position: [x, 2, z] });
    if (shape === "sphere") e.physics.addSphere(node, 0.1, 1);
    else e.physics.addCapsule(node, 0.1, shape === "zero" ? 0 : 0.2, 1);
    // A deliberately large gravity-only step for the exceptional sweep, not
    // recommended as an accurate simulation timestep.
    e.physics.step(0.5);
    return e.scene.getTransform(node);
  } finally { e.dispose(); }
}

for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${kind}: exact zero-height capsule matches spherical fixed-front mesh sweep`, () => {
    for (const [feature, x, z] of [
      ["exposed edge", -0.06, 0],
      ["exposed corner", -0.03, 1.05],
      ["face", 0.5, 0],
    ]) {
      const sphere = fall(sdk, "sphere", x, z);
      const capsule = fall(sdk, "zero", x, z);
      assert.ok(sphere.position[1] > 0, `sphere reached ${feature}`);
      assert.deepEqual(capsule, sphere, `zero-height capsule matches sphere at ${feature}`);
      if (feature !== "face") {
        const taller = fall(sdk, "positive", x, z);
        assert.ok(taller.position[1] < 0, "positive-height capsule retains center-path-only sweep");
      }
    }
    const miss = fall(sdk, "sphere", -0.2, 0);
    assert.ok(miss.position[1] < 0);
    assert.deepEqual(fall(sdk, "zero", -0.2, 0), miss, "no contact beyond the radius");
  });
}
