// Actual asset-module WASM/CPU-side resource APIs; no browser or GPU required.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync, TriaEngine } from "../src/gpu.ts";
const gallery = readFileSync(new URL("../../../crates/tria-assets/fixtures/gallery.glb", import.meta.url));
before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url))));
function models(e, nested = false) {
  const group = e.scene.addGroup("co-retired imports");
  const a = e.models.loadGlb(gallery, { parent: group, lights: false });
  const b = e.models.loadGlb(gallery, { parent: nested ? a.root : group, lights: false });
  const am = a.material("Painted atlas"), bm = b.material("Painted atlas");
  assert.notEqual(am, undefined); assert.notEqual(bm, undefined); assert.notEqual(am, bm);
  const at = e.materials.get(am).texture, bt = e.materials.get(bm).texture;
  assert.notEqual(at, null); assert.notEqual(bt, null); assert.notEqual(at, bt);
  assert.deepEqual(e.textures.size(at), [512, 256]);
  assert.deepEqual(e.textures.size(bt), [512, 256]);
  function exchange() {
    e.materials.update(am, { texture: bt }); e.materials.update(bm, { texture: at });
    assert.deepEqual([e.materials.get(am).texture, e.materials.get(bm).texture], [bt, at]);
  }
  function removeBoth() {
    e.scene.remove(group); assert.deepEqual(e.scene.ids(), []);
    assert.throws(() => e.materials.get(am), /materialId/);
    assert.throws(() => e.materials.get(bm), /materialId/);
  }
  return { group, a, b, am, bm, at, bt, exchange, removeBoth };
}
for (const nested of [false, true]) {
  test("one subtree removal retires cross-referenced imported textures (" + (nested ? "nested" : "siblings") + ")", () => {
    const e = new TriaEngine(8, 8);
    try { const m = models(e, nested); m.exchange(); m.removeBoth();
      for (const id of [m.at, m.bt]) assert.throws(() => e.textures.size(id), /textureId/, "co-retired texture " + id + " stayed live");
    } finally { e.dispose(); }
  });
}
test("unshared co-retired imports still remove both textures", () => {
  const e = new TriaEngine(8, 8);
  try { const m = models(e); m.removeBoth();
    assert.throws(() => e.textures.size(m.at), /textureId/);
    assert.throws(() => e.textures.size(m.bt), /textureId/);
  } finally { e.dispose(); }
});
test("an external material retains an imported texture even without a visible node", () => {
  const e = new TriaEngine(8, 8);
  try { const m = models(e); const kept = e.materials.create({ texture: m.at }); m.removeBoth();
    assert.equal(e.materials.get(kept).texture, m.at);
    assert.deepEqual(e.textures.size(m.at), [512, 256]); assert.throws(() => e.textures.size(m.bt), /textureId/);
    assert.throws(() => e.textures.remove(m.at), /still used/);
    e.materials.remove(kept); e.textures.remove(m.at); assert.throws(() => e.textures.size(m.at), /textureId/);
  } finally { e.dispose(); }
});
test("separate model removals keep the documented explicit shared-resource cleanup", () => {
  const e = new TriaEngine(8, 8);
  try { const m = models(e); m.exchange(); m.a.remove();
    assert.equal(e.materials.get(m.bm).texture, m.at);
    assert.deepEqual(e.textures.size(m.at), [512, 256]); assert.deepEqual(e.textures.size(m.bt), [512, 256]);
    assert.throws(() => e.materials.get(m.am), /materialId/);
    m.b.remove(); e.scene.remove(m.group); assert.deepEqual(e.scene.ids(), []);
    assert.throws(() => e.textures.size(m.bt), /textureId/);
    assert.deepEqual(e.textures.size(m.at), [512, 256]); e.textures.remove(m.at);
    assert.throws(() => e.textures.size(m.at), /textureId/);
  } finally { e.dispose(); }
});
