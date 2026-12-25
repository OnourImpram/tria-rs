// R43 additive convenience: the same NodeOptions accepted by addMesh now
// create built-in primitives directly. Actual CPU on both module entries.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "../src/index.ts";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "../src/gpu.ts";
before(() => {
  initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
});
const WIDTH = 64, HEIGHT = 48;
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
function make(Engine, t) {
  const e = new Engine(WIDTH, HEIGHT);
  t.after(() => e.dispose());
  e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0], fovY: Math.PI / 3 });
  e.setClearColor([0, 0, 0, 1]);
  e.postProcess.set({ toneMap: "linear" });
  const material = e.materials.create({ baseColor: [1, 0, 0, 1], unlit: true });
  return { e, material };
}
function hierarchy(Engine, t, convenience) {
  const { e, material } = make(Engine, t);
  const parent = e.scene.addGroup("Parent", { position: [.5, 0, 0] });
  const add = (name, kind, options) => convenience
    ? e.scene.addPrimitive(name, kind, material, options)
    : e.scene.addMesh(name, e.geometries.primitive(kind), material, options);
  // Structurally typed options can be inherited getters, not only plain literals.
  const options = Object.create({
    get parent() { return parent; },
    get position() { return [-.5, 0, 0]; },
    get euler() { return [0, 0, .3]; },
    get scale() { return [1.3, .8, 1]; },
  });
  const box = add("Box", "box", options);
  const hidden = add("Hidden", "sphere", {
    parent, position: [-.5, 0, .6], rotation: [0, 0, 0, 1], visible: false,
  });
  assert.equal(e.scene.getParent(box), parent);
  assert.equal(e.scene.getParent(hidden), parent);
  assert.deepEqual(e.scene.children(parent), [box, hidden]);
  assert.deepEqual(e.scene.worldPosition(box), [0, 0, 0]);
  assert.equal(e.scene.isVisible(hidden), false);
  assert.equal(e.scene.isVisible(box), true);
  const before = e.exportSceneJson();
  assert.equal(e.pickPixel(WIDTH / 2, HEIGHT / 2)?.nodeId, box,
    "visible box rather than hidden nearer sphere is picked");
  assert.equal(e.exportSceneJson(), before);
  const rgba = Buffer.from(e.renderCpu());
  let red = 0;
  for (let i = 0; i < rgba.length; i += 4) {
    assert.equal(rgba[i + 3], 255);
    red += Number(rgba[i] === 255 && rgba[i + 1] === 0 && rgba[i + 2] === 0);
  }
  assert.ok(red > 100 && red < WIDTH * HEIGHT, "actual nontrivial unlit render");
  assert.deepEqual([...rgba.subarray((HEIGHT / 2 * WIDTH + WIDTH / 2) * 4,
    (HEIGHT / 2 * WIDTH + WIDTH / 2) * 4 + 4)], [255, 0, 0, 255]);
  return {
    rgba, red, scene: before, transform: e.scene.getTransform(box),
    bounds: e.scene.worldBounds(parent), geometry: e.scene.getGeometries(box),
    telemetry: e.telemetry(),
  };
}
for (const [name, Engine] of [["CPU", BaseEngine], ["GPU-capable CPU", AssetEngine]]) {
  test(`${name}: inherited and literal NodeOptions match explicit primitive geometry + addMesh`, t => {
    const reference = hierarchy(Engine, t, false);
    const actual = hierarchy(Engine, t, true);
    assert.deepEqual(actual, reference, "local/world transforms, scene, GPU-free pixels and telemetry agree");
    console.log(`R43_PRIMITIVE_PLACEMENT ${name} ${actual.red} ${sha(actual.rgba)}`);
  });
  test(`${name}: legacy position and scale arguments, defaults and cached shape remain unchanged`, t => {
    const { e, material } = make(Engine, t);
    const a = e.scene.addPrimitive("A", "box", material);
    const b = e.scene.addPrimitive("B", "box", material, [2, 3, 4], [2, 3, 4]);
    const c = e.scene.addPrimitive("C", "box", material, undefined, 2);
    // Previously accepted structural JS positional input remains positional.
    const d = e.scene.addPrimitive("D", "box", material, new Float32Array([1, 2, 3]), 3);
    assert.deepEqual(e.scene.getTransform(a), { position: [0, 0, 0], rotation: [0, 0, 0, 1], scale: [1, 1, 1] });
    assert.deepEqual(e.scene.getTransform(b), { position: [2, 3, 4], rotation: [0, 0, 0, 1], scale: [2, 3, 4] });
    assert.deepEqual(e.scene.getTransform(c), { position: [0, 0, 0], rotation: [0, 0, 0, 1], scale: [2, 2, 2] });
    assert.deepEqual(e.scene.getTransform(d), { position: [1, 2, 3], rotation: [0, 0, 0, 1], scale: [3, 3, 3] });
    const geometry = e.scene.getGeometries(a);
    assert.equal(geometry.length, 1);
    assert.deepEqual(e.scene.getGeometries(b), geometry);
    assert.deepEqual(e.scene.getGeometries(c), geometry);
    assert.deepEqual(e.scene.getGeometries(d), geometry);
    assert.deepEqual(e.scene.children(), [a, b, c, d]);
  });
  test(`${name}: invalid NodeOptions reject before JavaScript placement allocates cached geometry`, t => {
    const actual = make(Engine, t), reference = make(Engine, t);
    for (const { e } of [actual, reference]) e.geometries.primitive("box");
    const { e, material } = actual;
    const before = e.exportSceneJson(), telemetry = e.telemetry();
    assert.throws(() => e.scene.addPrimitive("bad", "sphere", material, { scael: 2 }), /unknown node option .scael./);
    assert.throws(() => e.scene.addPrimitive("bad", "sphere", material, { rotation: [0, 0, 0, 1], euler: [0, 0, 0] }), /pass .rotation. or .euler., not both/);
    assert.throws(() => e.scene.addPrimitive("bad", "sphere", material, { position: [0, 1] }), /expected 3 numbers/);
    assert.throws(() => e.scene.addPrimitive("bad", "sphere", material, { parent: 1.5 }), /expected an id/);
    assert.throws(() => e.scene.addPrimitive("bad", "sphere", material, { scale: 2 }, 1), /scale.*NodeOptions|NodeOptions.*scale/);
    assert.deepEqual(e.scene.ids(), []);
    assert.equal(e.exportSceneJson(), before);
    assert.deepEqual(e.telemetry(), telemetry);
    assert.equal(e.geometries.primitive("torus"), reference.e.geometries.primitive("torus"),
      "JS-rejected placement did not intern the previously unseen sphere");
    assert.equal(e.geometries.primitive("sphere"), reference.e.geometries.primitive("sphere"));
  });
}
