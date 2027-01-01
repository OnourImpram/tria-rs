import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";
import { Element, send } from "./shared.mjs";

const file = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(file("")); gpu.initTriaSync(file("_gpu")); });
const wheel = { deltaY: 100, clientX: 100, clientY: 50 };
const make = (sdk) => {
  const e = new sdk.TriaEngine(64, 64);
  e.camera.lookAt({ eye: [0, 1, 4], target: [0, 0, 0] });
  return e;
};
const drag = (element, button = 0) => {
  send(element, "pointerdown", { button, clientX: 100, clientY: 50 });
  send(element, "pointermove", { clientX: 120, clientY: 55 });
  send(element, "pointerup");
};
for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${kind}: explicit undefined orbit flags match omitted defaults`, () => {
    const a = make(sdk), b = make(sdk), x = new Element(), y = new Element();
    try {
      a.camera.orbit(x, { smoothing: 0 });
      b.camera.orbit(y, { smoothing: 0, pan: undefined, zoom: undefined, rotate: undefined });
      for (const [e, el] of [[a, x], [b, y]]) {
        assert.equal(send(el, "wheel", wheel).defaultPrevented, true);
        drag(el);
        drag(el, 2);
        assert.equal(e.update(1 / 60), true);
      }
      assert.deepEqual(a.camera.get(), b.camera.get());
    } finally { a.dispose(); b.dispose(); }
  });
  test(`${kind}: validated flag getters are read once and event guards use admitted values`, () => {
    const e = make(sdk), el = new Element(), reads = { pan: 0, zoom: 0, rotate: 0 };
    const values = { pan: false, zoom: false, rotate: false };
    const options = { smoothing: 0 };
    for (const flag of Object.keys(values)) {
      Object.defineProperty(options, flag, { enumerable: true, get() { reads[flag]++; return values[flag]; } });
    }
    try {
      const c = e.camera.orbit(el, options);
      assert.deepEqual(reads, { pan: 1, zoom: 1, rotate: 1 });
      // Drain the initial native orbit pose representation before capturing
      // the untouched baseline; it canonicalizes the initial f32 eye.
      assert.equal(e.update(1 / 60), false);
      // Accessor output can change after admission, but the controller keeps
      // the admitted values and never re-enters the caller's getters.
      Object.assign(values, { pan: "ground", zoom: true, rotate: true });
      const before = e.camera.get();
      assert.equal(send(el, "wheel", wheel).defaultPrevented, false);
      drag(el); drag(el, 2);
      assert.equal(e.update(1 / 60), false);
      assert.deepEqual(e.camera.get(), before);
      assert.deepEqual(reads, { pan: 1, zoom: 1, rotate: 1 });
      c.enabled = false;
      assert.equal(send(el, "wheel", wheel).defaultPrevented, false);
      c.dispose();
    } finally { e.dispose(); }
  });
}
