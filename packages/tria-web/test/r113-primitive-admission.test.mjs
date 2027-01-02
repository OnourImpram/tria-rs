// R113: a legacy JS-rejected placement must not intern an unseen primitive.
// This extends R43's public next-geometry-ID oracle; no native rollback claim.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "../src/index.ts";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "../src/gpu.ts";

before(() => {
  initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
});

function fresh(Engine, t) {
  const e = new Engine(64, 48);
  t.after(() => e.dispose());
  const material = e.materials.create({ baseColor: [1, 0, 0, 1], unlit: true });
  return { e, material, box: e.geometries.primitive("box") };
}

function diagnostic(actual, reference) {
  return {
    actual: [actual.e.geometries.primitive("torus"), actual.e.geometries.primitive("sphere")],
    reference: [reference.e.geometries.primitive("torus"), reference.e.geometries.primitive("sphere")],
  };
}

function marker(row) {
  console.log("R113_PRIMITIVE_ADMISSION " + JSON.stringify(row));
}

function checkRetained(actual, reference, action, errorPattern) {
  const e = actual.e;
  const state = { ids: e.scene.ids(), json: e.exportSceneJson(), telemetry: e.telemetry() };
  assert.equal(actual.box, reference.box);
  assert.deepEqual(state.ids, []);
  assert.throws(action, { name: "TypeError", message: errorPattern });
  assert.deepEqual(e.scene.ids(), state.ids);
  assert.equal(e.exportSceneJson(), state.json);
  assert.deepEqual(e.telemetry(), state.telemetry);
  return diagnostic(actual, reference);
}

for (const [entry, Engine] of [["CPU", BaseEngine], ["GPU module", AssetEngine]]) {
  test(`R113 ${entry} healthy valid positional, typed and NodeOptions placement sharing`, t => {
    const { e, material, box } = fresh(Engine, t);
    const nodes = [
      e.scene.addPrimitive("default", "box", material),
      e.scene.addPrimitive("position", "box", material, [2, 3, 4], [2, 3, 4]),
      e.scene.addPrimitive("typed", "box", material, new Float32Array([1, 2, 3]), 3),
      e.scene.addPrimitive("uniform", "box", material, undefined, 2),
      e.scene.addPrimitive("options", "box", material, { position: [1, 2, 3], scale: [3, 3, 3] }),
    ];
    const positions = [[0,0,0], [2,3,4], [1,2,3], [0,0,0], [1,2,3]];
    const sizes = [[1,1,1], [2,3,4], [3,3,3], [2,2,2], [3,3,3]];
    for (const [i,id] of nodes.entries()) {
      assert.deepEqual(e.scene.getTransform(id), { position: positions[i], rotation: [0,0,0,1], scale: sizes[i] });
      assert.deepEqual(e.scene.getGeometries(id), [box]);
      assert.deepEqual(e.scene.getMaterials(id), [material]);
      assert.equal(e.scene.getParent(id), null);
      assert.equal(e.scene.isVisible(id), true);
    }
    assert.deepEqual(e.scene.children(), nodes);
    marker({ entry, kind: "healthy-valid", shapes: nodes.map(id => e.scene.getGeometries(id)), next: e.geometries.primitive("torus"), positions, sizes });
  });

  test(`R113 ${entry} healthy structural rejected placement retains public geometry IDs`, t => {
    const actual = fresh(Engine, t), reference = fresh(Engine, t);
    const observed = checkRetained(actual, reference,
      () => actual.e.scene.addPrimitive("bad", "sphere", actual.material, { position: [0, 1] }),
      /expected 3 numbers/);
    marker({ entry, kind: "healthy-structural", ...observed });
    assert.deepEqual(observed.actual, observed.reference);
  });

  test(`R113 ${entry} rejected legacy position must not allocate cached geometry`, t => {
    const actual = fresh(Engine, t), reference = fresh(Engine, t);
    const observed = checkRetained(actual, reference,
      () => actual.e.scene.addPrimitive("bad", "sphere", actual.material, [0, 1]),
      /expected 3 numbers/);
    marker({ entry, kind: "position", ...observed });
    assert.deepEqual(observed.actual, observed.reference, "R113_PRIMITIVE_POSITION_ID_DRIFT");
  });

  test(`R113 ${entry} rejected legacy typed scale must not allocate cached geometry`, t => {
    const actual = fresh(Engine, t), reference = fresh(Engine, t);
    const observed = checkRetained(actual, reference,
      () => actual.e.scene.addPrimitive("bad", "sphere", actual.material, new Float32Array([0, 1, 2]), new Float32Array([1, 2])),
      /expected 3 numbers/);
    marker({ entry, kind: "scale", ...observed });
    assert.deepEqual(observed.actual, observed.reference, "R113_PRIMITIVE_SCALE_ID_DRIFT");
  });
}
