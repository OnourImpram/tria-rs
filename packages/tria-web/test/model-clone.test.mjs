// model.clone(): a copy looks like a second load, plays by itself and shares what is heavy.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync, TriaEngine } from "../src/gpu.ts";

const ribbon = readFileSync(new URL("../../../crates/tria-assets/fixtures/ribbon.glb", import.meta.url));
const gallery = readFileSync(new URL("../../../crates/tria-assets/fixtures/gallery.glb", import.meta.url));
const LEFT = { position: [-0.6, 0.1, 0], euler: [0, 0.8, 0], scale: 0.5 };

before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url))));

function make(t) {
  const engine = new TriaEngine(64, 64);
  t.after(() => engine.dispose());
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  return engine;
}

/** What the ids of a model stand for, and whether they still do. */
function resources(engine, model) {
  const shown = engine.scene.ids(model.root).map((id) => engine.scene.get(id));
  return {
    geometries: [...new Set(shown.flatMap((node) => node.geometries))],
    materials: [...new Set(shown.flatMap((node) => node.materials))],
  };
}

test("a copy draws the same picture as a second load at the same place and time", (t) => {
  const [loaded, copied] = [make(t), make(t)];
  const pair = (engine, second) => {
    const first = engine.models.loadGlb(ribbon);
    return [first, second(engine, first)];
  };
  const a = pair(loaded, (engine) => engine.models.loadGlb(ribbon, LEFT));
  const b = pair(copied, (_, first) => first.clone(LEFT));
  const still = copied.renderCpu();
  assert.deepEqual(still, loaded.renderCpu());
  for (const time of [0, 0.4, 1]) {
    for (const [first, second] of [a, b]) {
      first.play(0, { loop: "once", time: 1 - time });
      second.play(0, { loop: "once", time });
    }
    const seen = copied.renderCpu();
    assert.deepEqual(seen, loaded.renderCpu(), `at ${time}`);
    assert.notDeepEqual(seen, still);
  }
  assert.deepEqual(copied.scene.worldBounds(b[1].root), loaded.scene.worldBounds(a[1].root));
});

test("a copy has ids, clips and warnings, and its own playback", (t) => {
  const engine = make(t);
  const first = engine.models.loadGlb(ribbon, { name: "flag" });
  first.play(0, { loop: "once", time: 1 });
  const second = first.clone();
  const height = (model) => engine.scene.getTransform(model.find("Lift")).position[1];
  assert.deepEqual(second.clips, first.clips);
  assert.deepEqual(second.warnings, first.warnings);
  assert.notEqual(second.root, first.root);
  assert.notEqual(second.find("Lift"), first.find("Lift"));
  assert.equal(second.material("Vermilion silk"), first.material("Vermilion silk"));
  assert.deepEqual([first.playing, first.time, second.playing, second.time], [first.clips[0], 1, null, 0]);
  const [up, rest] = [height(first), height(second)];
  assert.notEqual(up, rest);
  second.play(0, { time: 0.25, speed: 0.5 });
  engine.update(0.5);
  assert.deepEqual([first.time, second.time, second.speed], [1, 0.5, 0.5]);
  assert.equal(height(first), up);
  assert.ok(height(second) !== up && height(second) !== rest);
  first.stop();
  assert.equal(height(first), rest);
  assert.equal(second.playing, second.clips[0]);
});

test("options that are left out are as at the model", (t) => {
  const engine = make(t), { scene } = engine;
  const group = scene.addGroup("group");
  const model = engine.models.loadGlb(ribbon, { name: "flag", parent: group, ...LEFT, visible: false });
  const same = model.clone();
  const { children, ...expected } = scene.get(model.root);
  const { children: _, ...seen } = scene.get(same.root);
  assert.deepEqual({ ...seen, id: 0 }, { ...expected, id: 0 });
  const other = model.clone({ name: "top", parent: null, position: [1, 2, 3], rotation: [0, 0, 0, 1], visible: true });
  assert.equal(scene.getParent(other.root), null);
  assert.equal(scene.getName(other.root), "top");
  assert.equal(scene.isVisible(other.root), true);
  assert.deepEqual(scene.getTransform(other.root), { position: [1, 2, 3], rotation: [0, 0, 0, 1], scale: [0.5, 0.5, 0.5] });
});

test("copies share geometries, materials and textures until the last one is removed", (t) => {
  for (const file of [ribbon, gallery]) for (const order of [[0, 1, 2], [2, 1, 0], [1, 2, 0]]) {
    const engine = make(t);
    const model = engine.models.loadGlb(file);
    const one = resources(engine, model), nodes = engine.telemetry().nodes;
    const copy = model.clone(LEFT);
    const models = [model, copy, copy.clone()];
    assert.equal(engine.telemetry().nodes, 3 * nodes);
    for (const each of models) assert.deepEqual(resources(engine, each), one);
    // One change of a shared material changes all.
    engine.materials.update(one.materials[0], { baseColor: [0, 0, 1, 1] });
    for (const at of order) {
      for (const id of one.geometries) engine.geometries.info(id);
      for (const id of one.materials) engine.materials.get(id);
      engine.renderCpu();
      models[at].remove();
      assert.throws(() => models[at].clone(), /modelId|nodeId/);
    }
    assert.deepEqual(engine.scene.ids(), []);
    for (const id of one.geometries) assert.throws(() => engine.geometries.info(id), /geometryId/);
    for (const id of one.materials) assert.throws(() => engine.materials.get(id), /materialId/);
  }
});

test("a bad copy throws and changes nothing", (t) => {
  const engine = make(t);
  const model = engine.models.loadGlb(ribbon);
  const gone = engine.scene.addGroup("gone");
  engine.scene.remove(gone);
  const before = [engine.exportSceneJson(), engine.scene.ids(), engine.renderCpu()];
  for (const [options, message] of [
    [null, /clone options are null/],
    [{ nam: "x" }, /unknown clone option `nam`, did you mean `name`/],
    [{ materialVariant: 0 }, /unknown clone option `materialVariant`/],
    [{ name: 5 }, /`name`/],
    [{ parent: gone }, /nodeId/],
    [{ parent: -1 }, /parent/],
    [{ position: [0, NaN, 0] }, /position/],
    [{ position: [0, 0] }, /position/],
    [{ rotation: [0, 0, 0, 0] }, /rotation/],
    [{ rotation: [0, 0, 0, 1], euler: [0, 0, 0] }, /not both/],
    [{ scale: Infinity }, /scale/],
  ]) assert.throws(() => model.clone(options), message);
  assert.deepEqual([engine.exportSceneJson(), engine.scene.ids(), engine.renderCpu()], before);
  const lost = new TriaEngine(8, 8), orphan = lost.models.loadGlb(ribbon);
  const trap = { get position() { lost.dispose(); return [0, 0, 0]; } };
  assert.throws(() => orphan.clone(trap), /disposed/);
  assert.throws(() => orphan.clone(), /disposed/);
});

test("null is no choice for the place of a copy", (t) => {
  const engine = make(t);
  const first = engine.models.loadGlb(ribbon);
  for (const key of ["position", "rotation", "scale", "visible", "euler"]) {
    assert.throws(() => first.clone({ [key]: null }), undefined, key);
  }
});
