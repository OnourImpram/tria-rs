import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const fixture = (name) => readFileSync(new URL(`../../../crates/tria-assets/fixtures/${name}`, import.meta.url));
const ribbon = fixture("ribbon.glb"), gallery = fixture("gallery.glb");
const triangle = {
  positions: [-1, -0.5, 0, 1, -0.5, 0, 0, 0.5, 0], indices: [0, 1, 2],
  normals: [0, 0, 1, 0, 0, 1, 0, 0, 1], uvs: [0, 0, 1, 0, 0.5, 1],
  uvs1: [0, 0, 1, 0, 0.5, 1], colors: Array(12).fill(1),
  tangents: [1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1],
};
const file = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(file("")); gpu.initTriaSync(file("_gpu")); });

for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${kind}: ordinary geometry still accepts an authored vertex-count change`, () => {
    const e = new sdk.TriaEngine(64, 64);
    try {
      const geometry = e.geometries.primitive("box"), material = e.materials.create();
      const node = e.scene.addMesh("box", geometry, material);
      assert.equal(e.geometries.info(geometry).vertices, 24);
      e.geometries.update(geometry, triangle);
      assert.equal(e.geometries.info(geometry).vertices, 3);
      assert.deepEqual(e.scene.getGeometries(node), [geometry]);
      assert.deepEqual(e.scene.worldBounds(node).size, [2, 1, 0]);
    } finally { e.dispose(); }
  });
}

test("imported deformation streams survive same-count edits; impossible resizing is atomic", () => {
  const e = new gpu.TriaEngine(64, 64);
  try {
    const model = e.models.loadGlb(ribbon), cloth = model.find("Ribbon");
    const geometry = e.scene.getGeometries(cloth)[0], lift = model.find("Lift");
    const info = e.geometries.info(geometry);
    assert.equal(info.vertices, 6);
    model.play(0, { loop: "once", time: 1, speed: 0 });
    const pose = e.scene.worldBounds(cloth);
    assert.deepEqual(pose.max, [1, 1.5, 1]);
    e.geometries.update(geometry, { colors: new Float32Array(info.vertices * 4).fill(1) });
    assert.deepEqual(e.geometries.info(geometry), info);
    assert.deepEqual(e.scene.worldBounds(cloth), pose);
    assert.throws(() => e.geometries.update(geometry, triangle), /vertex count.*skin or morph/);
    assert.deepEqual(e.geometries.info(geometry), info);
    assert.deepEqual(e.scene.worldBounds(cloth), pose);
    assert.equal(model.time, 1);
    model.time = 0.5;
    assert.equal(e.scene.getTransform(lift).position[1], 0.5);
    assert.equal(e.scene.worldBounds(cloth).max[2], 0.5);
    model.stop();
    assert.equal(e.scene.worldBounds(cloth).max[2], 0);
  } finally { e.dispose(); }
});

test("mesh replacement detaches only old skin and morph bindings after validation", () => {
  const e = new gpu.TriaEngine(64, 64);
  try {
    const a = e.models.loadGlb(ribbon), b = e.models.loadGlb(ribbon, { position: [10, 0, 0] });
    const an = a.find("Ribbon"), bn = b.find("Ribbon"), lift = a.find("Lift");
    const [ag] = e.scene.getGeometries(an), [bg] = e.scene.getGeometries(bn);
    const [am] = e.scene.getMaterials(an), [bm] = e.scene.getMaterials(bn);
    const staleG = e.geometries.create(triangle), staleM = e.materials.create();
    e.geometries.remove(staleG); e.materials.remove(staleM);
    a.play(0, { loop: "once", time: 0.5, speed: 0 });
    const before = e.scene.worldBounds(an), other = e.scene.worldBounds(bn);
    assert.throws(() => e.scene.setMesh(an, staleG, bm), /geometryId/);
    assert.throws(() => e.scene.setMesh(an, bg, staleM), /materialId/);
    assert.deepEqual(e.scene.getGeometries(an), [ag]);
    assert.deepEqual(e.scene.getMaterials(an), [am]);
    assert.deepEqual(e.scene.worldBounds(an), before);
    const newMaterial = e.materials.create({ unlit: true });
    // Changing only a material keeps the old model's deformation.
    e.scene.setMaterial(an, newMaterial);
    a.time = 1;
    assert.deepEqual(e.scene.worldBounds(an).max, [1, 1.5, 1]);
    e.scene.setMesh(an, bg, bm);
    const replacement = e.scene.worldBounds(an);
    assert.deepEqual(replacement.max, [1, 0.5, 0]);
    assert.deepEqual(e.scene.getGeometries(an), [bg]);
    assert.deepEqual(e.scene.getMaterials(an), [bm]);
    a.time = 0.25;
    assert.equal(e.scene.getTransform(lift).position[1], 0.25, "transform clip still drives the bone");
    assert.deepEqual(e.scene.worldBounds(an), replacement);
    assert.deepEqual(e.scene.worldBounds(bn), other);
    b.play(0, { loop: "once", time: 1, speed: 0 });
    assert.deepEqual(e.scene.worldBounds(bn).max, [11, 1.5, 1]);
    assert.deepEqual(e.scene.worldBounds(an), replacement, "neither clip drives the replacement");
    a.remove();
    assert.deepEqual(e.scene.worldBounds(bn).max, [11, 1.5, 1]);
    b.remove();
    assert.doesNotThrow(() => e.materials.get(newMaterial));
  } finally { e.dispose(); }
});

test("file material lookup keeps live name/id pairs, and returns undefined for retired materials", () => {
  const e = new gpu.TriaEngine(64, 64);
  try {
    const model = e.models.loadGlb(gallery), node = model.find("Graduated pedestal");
    const names = ["Satin brass", "Burnished copper", "Midnight enamel", "Ivory dial", "Vermilion", "Turquoise", "Painted atlas"];
    const ids = names.map((name) => model.material(name));
    assert.ok(ids.every((id) => id !== undefined));
    const removed = model.material("Midnight enamel");
    assert.throws(() => e.materials.remove(removed), /still used/);
    assert.equal(model.material("Midnight enamel"), removed);
    const replacement = e.materials.create({ unlit: true });
    e.scene.setMaterial(node, replacement);
    e.materials.remove(removed);
    assert.throws(() => e.materials.get(removed), /materialId/);
    assert.equal(model.material("Midnight enamel"), undefined);
    names.forEach((name, i) => {
      if (ids[i] === removed) return;
      assert.equal(model.material(name), ids[i]);
      assert.doesNotThrow(() => e.materials.get(ids[i]));
    });
    assert.deepEqual(e.scene.getMaterials(node), Array(4).fill(replacement));
    model.remove();
    assert.doesNotThrow(() => e.materials.get(replacement));
  } finally { e.dispose(); }
});
