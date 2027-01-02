// Exact current CPU and GPU-module WASM; camera queries and controlled pointer
// events only. No browser or physical GPU rendering claim.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as CPU from "../src/index.ts";
import * as Asset from "../src/gpu.ts";

before(() => {
  CPU.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  Asset.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
});

const pose = () => ({
  eye: [1, 2, 8], target: [0, 0, 0], up: [0, 1, 0],
  fovY: 0.9, near: 0.25, far: 50,
});
const snapshot = e => ({
  pose: e.camera.get(), up: e.camera.getUp(),
  screen: e.camera.toScreen([0.25, 0.25, 0]),
  matrices: [...e.camera.getViewMatrices().viewProjection],
  ids: e.scene.ids(),
});
const mark = (entry, kind, data) => console.log("R112_PERSPECTIVE_SNAPSHOT " + JSON.stringify({ entry, kind, ...data }));

function engines(t, module) {
  const reference = new module.TriaEngine(96, 72), e = new module.TriaEngine(96, 72);
  t.after(() => { e.dispose(); reference.dispose(); });
  reference.camera.lookAt(pose());
  e.camera.lookAt({ ...pose(), eye: [0, 0, 12] });
  return { e, reference };
}

function element() {
  return new class extends EventTarget {
    style = { touchAction: "auto" };
    clientWidth = 96;
    clientHeight = 72;
    setPointerCapture() {}
    hasPointerCapture() { return false; }
  }();
}
function gesture(el, e) {
  for (const [type, x] of [["pointerdown", 24], ["pointermove", 35], ["pointerup", 35]]) {
    const event = new Event(type);
    Object.assign(event, { pointerId: 1, clientX: x, clientY: 24, button: 0 });
    el.dispatchEvent(event);
  }
  e.update(0.05);
}

for (const [entry, module] of [["CPU", CPU], ["GPU module", Asset]]) {
  test(`R112 ${entry} healthy plain perspective and rejection atomicity`, t => {
    const { e, reference } = engines(t, module);
    assert.equal(e.camera.lookAt(pose()), e.camera);
    assert.deepEqual(snapshot(e), snapshot(reference));
    const plain = snapshot(e), p = pose();
    assert.equal(e.camera.lookAt({ ...p, eye: new Float32Array(p.eye), target: new Float32Array(p.target), up: new Float32Array(p.up) }), e.camera);
    assert.deepEqual(snapshot(e), plain);
    e.camera.setOrthographic({ eye: p.eye, target: p.target, up: p.up, near: p.near, far: p.far, xMag: 2, yMag: 1 });
    assert.notEqual(e.camera.getOrthographic(), null);
    e.camera.lookAt({ eye: pose().eye, target: pose().target });
    assert.equal(e.camera.getOrthographic(), null);
    assert.deepEqual(snapshot(e), plain);
    const left = element(), right = element();
    const one = e.camera.orbit(left), two = reference.camera.orbit(right);
    try {
      e.update(0); reference.update(0);
      const before = snapshot(e);
      assert.deepEqual(before, snapshot(reference));
      for (const bad of [
        { ...pose(), eye: ["1", 2, 8] },
        { ...pose(), target: pose().eye },
        { ...pose(), up: [0, 0, 0] },
        { ...pose(), near: -1 },
      ]) {
        assert.throws(() => e.camera.lookAt(bad));
        assert.deepEqual(snapshot(e), before);
        assert.equal(left.style.touchAction, "none");
      }
      gesture(left, e); gesture(right, reference);
      const after = snapshot(e);
      assert.notDeepEqual(after.pose.eye, before.pose.eye);
      assert.deepEqual(after, snapshot(reference));
      mark(entry, "healthy", { plain, invalid: 4, orthoReturn: true, before, after, orbitActive: true });
    } finally { one.dispose(); two.dispose(); }
    assert.equal(left.style.touchAction, "auto");
    assert.equal(right.style.touchAction, "auto");
  });

  test(`R112 ${entry} perspective uses admitted indexed tuples not a second getter read`, t => {
    const { e, reference } = engines(t, module), expected = snapshot(reference);
    const p = pose(), reads = [];
    for (const [field, changed] of [["eye", [4, 3, 9]], ["target", [1, 1, 0]], ["up", [1, 0, 0]]]) {
      const first = p[field], tuple = [...first], count = [0, 0, 0];
      for (let i = 0; i < 3; i++) Object.defineProperty(tuple, i, {
        get: () => (++count[i] === 1 ? first[i] : changed[i]), configurable: true,
      });
      p[field] = tuple; reads.push(count);
    }
    assert.equal(e.camera.lookAt(p), e.camera);
    const actual = snapshot(e);
    mark(entry, "getter", { reads, expected, actual });
    assert.deepEqual({ reads, actual }, { reads: [[1,1,1],[1,1,1],[1,1,1]], actual: expected }, "R112_PERSPECTIVE_GETTER_SNAPSHOT_REQUIRED");
  });

  test(`R112 ${entry} perspective validates and uses one indexed tuple representation`, t => {
    const { e, reference } = engines(t, module), expected = snapshot(reference);
    const p = pose(), calls = [];
    for (const [field, changed] of [["eye", [4, 3, 9]], ["target", [1, 1, 0]], ["up", [1, 0, 0]]]) {
      const tuple = p[field];
      Object.defineProperty(tuple, Symbol.iterator, {
        value: function* () { calls.push(field); yield* changed; }, configurable: true,
      });
    }
    assert.equal(e.camera.lookAt(p), e.camera);
    const actual = snapshot(e);
    mark(entry, "iterator", { calls, expected, actual });
    assert.deepEqual({ calls, actual }, { calls: [], actual: expected }, "R112_PERSPECTIVE_ITERATOR_SNAPSHOT_REQUIRED");
  });
}
