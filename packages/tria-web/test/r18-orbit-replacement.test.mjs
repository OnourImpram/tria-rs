import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";
import { TriaEngine as RawCpu } from "../wasm/tria_wasm.js";
import { TriaEngine as RawGpu } from "../wasm/tria_wasm_gpu.js";
import { Element, send } from "./shared.mjs";

const file = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(file("")); gpu.initTriaSync(file("_gpu")); });
class TrackedElement extends Element {
  listeners = new Map();
  addEventListener(type, listener, options) {
    super.addEventListener(type, listener, options);
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type).add(listener);
  }
  removeEventListener(type, listener, options) {
    super.removeEventListener(type, listener, options);
    this.listeners.get(type)?.delete(listener);
  }
  get count() { return [...this.listeners.values()].reduce((n, set) => n + set.size, 0); }
}
const start = (sdk) => {
  const engine = new sdk.TriaEngine(64, 64);
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  return engine;
};
const wheel = { deltaY: 100, clientX: 100, clientY: 50 };

for (const [kind, sdk, Raw] of [["CPU", cpu, RawCpu], ["GPU module", gpu, RawGpu]]) {
  test(`${kind}: rejected orbit reconfiguration preserves old DOM and pending native/input state`, () => {
    const e = start(sdk), old = new TrackedElement(), candidate = new TrackedElement();
    try {
      const controls = e.camera.orbit(old, { smoothing: 0 });
      const count = old.count, before = e.camera.get();
      assert.ok(count > 0);
      send(old, "pointerdown", { pointerId: 7, clientX: 100, clientY: 50 });
      send(old, "pointermove", { pointerId: 7, clientX: 120, clientY: 55 });
      // Native movement is pending and the old drag is still active.
      assert.deepEqual(e.camera.get(), before);
      assert.throws(() => e.camera.orbit(candidate, { minDistance: 5, maxDistance: 1 }), /minDistance <= maxDistance/);
      assert.throws(() => e.camera.orbit(candidate, { enableDamping: true }), /unknown orbit option/);
      assert.throws(() => e.camera.orbit(null), /not an element/);
      const broken = new class extends TrackedElement {
        addEventListener(type, listener, options) {
          if (type === "wheel") throw new Error("listener installation failed");
          super.addEventListener(type, listener, options);
        }
      }();
      assert.throws(() => e.camera.orbit(broken), /listener installation failed/);
      assert.equal(broken.count, 0, "partial listener installation rolled back");
      assert.equal(broken.style.touchAction, "pan-y");
      assert.equal(old.style.touchAction, "none");
      assert.equal(candidate.style.touchAction, "pan-y");
      assert.equal(old.count, count);
      assert.equal(candidate.count, 0);
      assert.equal(e.update(1 / 60), true, "the already queued native rotation survives");
      const moved = e.camera.get();
      assert.notDeepEqual(moved, before);
      assert.equal(e.update(1 / 60), false, "zero smoothing drains all queued motion");
      // Do not send a new pointerdown: the existing drag must remain live too.
      send(old, "pointermove", { pointerId: 7, clientX: 135, clientY: 57 });
      send(old, "pointerup", { pointerId: 7 });
      assert.equal(e.update(1 / 60), true);
      assert.notDeepEqual(e.camera.get(), moved);
      assert.equal(send(old, "wheel", wheel).defaultPrevented, true);
      controls.dispose();
      assert.equal(old.count, 0);
      assert.equal(old.style.touchAction, "pan-y");
    } finally { e.dispose(); }
  });

  test(`${kind}: NaN distance bound is rejected without dropping the old orbit; Infinity remains unbounded`, () => {
    const e = start(sdk), old = new TrackedElement(), candidate = new TrackedElement();
    try {
      const controls = e.camera.orbit(old, { smoothing: 0 });
      assert.throws(() => e.camera.orbit(candidate, { maxDistance: NaN }), /maxDistance|distance limits/);
      assert.equal(old.style.touchAction, "none");
      assert.equal(candidate.count, 0);
      assert.equal(send(old, "wheel", wheel).defaultPrevented, true);
      assert.equal(e.update(1 / 60), true);

      const replacement = e.camera.orbit(candidate, { maxDistance: Infinity, smoothing: 0 });
      assert.equal(old.style.touchAction, "pan-y");
      assert.equal(old.count, 0);
      assert.equal(candidate.style.touchAction, "none");
      controls.dispose(); // the retired wrapper cannot stop the new native orbit
      assert.equal(send(candidate, "wheel", wheel).defaultPrevented, true);
      assert.equal(e.update(1 / 60), true);
      replacement.dispose();
      assert.equal(candidate.style.touchAction, "pan-y");
    } finally { e.dispose(); }
  });

  test(`${kind}: successful same-element orbit replacement transfers one listener/style owner`, () => {
    const e = start(sdk), element = new TrackedElement();
    try {
      const old = e.camera.orbit(element, { smoothing: 0 });
      const count = element.count;
      const next = e.camera.orbit(element, { smoothing: 0 });
      assert.equal(element.count, count);
      assert.equal(element.style.touchAction, "none");
      old.dispose();
      old.dispose();
      assert.equal(element.count, count);
      assert.equal(send(element, "wheel", wheel).defaultPrevented, true);
      assert.equal(e.update(1 / 60), true);
      next.dispose();
      assert.equal(element.count, 0);
      assert.equal(element.style.touchAction, "pan-y");
      assert.equal(send(element, "wheel", wheel).defaultPrevented, false);
      const last = e.camera.orbit(element);
      e.dispose();
      assert.equal(element.count, 0);
      assert.equal(element.style.touchAction, "pan-y");
      assert.doesNotThrow(() => last.dispose());
    } finally { e.dispose(); }
  });

  test(`${kind}: direct orbit constructors respect ownership on independent raw engines`, () => {
    const a = new Raw(64, 64), b = new Raw(64, 64);
    const first = new TrackedElement(), next = new TrackedElement(), independent = new TrackedElement();
    let retired, current, other;
    try {
      for (const raw of [a, b]) raw.set_camera(0, 0, 4, 0, 0, 0, 0.9, 0.1, 100);
      retired = new sdk.OrbitControls(a, first, { smoothing: 0 });
      other = new sdk.OrbitControls(b, independent, { smoothing: 0 });
      current = new sdk.OrbitControls(a, next, { smoothing: 0 });
      assert.equal(first.count, 0);
      assert.equal(first.style.touchAction, "pan-y");
      assert.equal(next.style.touchAction, "none");
      assert.equal(independent.style.touchAction, "none");
      retired.dispose();
      assert.equal(a.camera_controls_active(), true);
      assert.equal(b.camera_controls_active(), true);
      assert.equal(send(next, "wheel", wheel).defaultPrevented, true);
      assert.equal(a.update(1 / 60), true);
      current.dispose();
      assert.equal(a.camera_controls_active(), false);
      assert.equal(next.style.touchAction, "pan-y");
      assert.equal(b.camera_controls_active(), true);
      assert.equal(send(independent, "wheel", wheel).defaultPrevented, true);
      assert.equal(b.update(1 / 60), true);
    } finally {
      current?.dispose(); retired?.dispose(); other?.dispose();
      a.free(); b.free();
    }
    assert.equal(independent.style.touchAction, "pan-y");
  });
}
