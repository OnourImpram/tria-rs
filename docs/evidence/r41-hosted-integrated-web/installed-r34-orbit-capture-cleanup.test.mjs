import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "@tria-rs/web";
import * as gpu from "@tria-rs/web/gpu";
import { Element, send } from "./shared.mjs";

const file = (suffix) => readFileSync(new URL(import.meta.resolve(`@tria-rs/web/wasm/tria_wasm${suffix}_bg.wasm`)));
before(() => { cpu.initTriaSync(file("")); gpu.initTriaSync(file("_gpu")); });

// Structural capture double for the branch-level cleanup guards. Real DOM
// capture/retargeting is independently tested in the actual browser witness.
class CaptureElement extends Element {
  held = new Set();
  checked = [];
  released = [];
  checkThrows = new Set();
  releaseThrows = new Set();
  listeners = new Map();

  setPointerCapture(id) { this.held.add(id); }
  hasPointerCapture(id) {
    this.checked.push(id);
    if (this.checkThrows.has(id)) throw new Error("capture status unavailable");
    return this.held.has(id);
  }
  releasePointerCapture(id) {
    this.released.push(id);
    if (this.releaseThrows.has(id)) throw new Error("capture release failed");
    this.held.delete(id);
  }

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

for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${kind}: orbit capture cleanup checks only tracked IDs, tolerates release failure, and preserves live owners`, () => {
    const e = new sdk.TriaEngine(64, 64);
    const a = new CaptureElement(), b = new CaptureElement();
    b.style.touchAction = "pan-x";
    try {
      e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
      const old = e.camera.orbit(a, { smoothing: 0 });
      const originalListeners = a.count;
      assert.ok(originalListeners > 0);
      for (const id of [7, 8, 9, 10, 11]) {
        send(a, "pointerdown", { pointerId: id, clientX: 40, clientY: 30 });
      }
      a.held.delete(8); // tracked pointer whose capture is no longer on a
      send(a, "pointerup", { pointerId: 9 });
      a.held.delete(9); // ordinary completed drag
      a.held.add(99); // unrelated capture, never tracked by the controller
      a.releaseThrows.add(7);
      a.checkThrows.add(10);

      // Rejected replacement must not inspect or release the old capture.
      assert.throws(() => e.camera.orbit(b, { smoothing: 0, minDistance: 5, maxDistance: 1 }),
        /minDistance <= maxDistance/);
      assert.deepEqual(a.checked, []);
      assert.deepEqual(a.released, []);
      assert.deepEqual([...a.held], [7, 10, 11, 99]);
      assert.equal(a.style.touchAction, "none");
      assert.equal(a.count, originalListeners);
      assert.equal(b.count, 0);
      assert.equal(b.style.touchAction, "pan-x");

      const current = e.camera.orbit(b, { smoothing: 0 });
      assert.deepEqual(a.checked, [7, 8, 10, 11]);
      assert.deepEqual(a.released, [7, 11]); // still captured, including a failed release
      assert.deepEqual([...a.held], [7, 10, 99]); // mock errors leave those captures, unrelated one untouched
      assert.equal(a.count, 0);
      assert.equal(a.style.touchAction, "pan-y");
      assert.equal(b.count, originalListeners);
      assert.equal(b.style.touchAction, "none");

      send(b, "pointerdown", { pointerId: 22, clientX: 40, clientY: 30 });
      old.dispose();
      old.dispose();
      assert.deepEqual(a.checked, [7, 8, 10, 11]);
      assert.deepEqual(a.released, [7, 11]);
      assert.deepEqual([...b.held], [22]);
      assert.deepEqual(b.checked, []);
      assert.deepEqual(b.released, []);

      const before = e.camera.get();
      send(b, "pointermove", { pointerId: 22, clientX: 54, clientY: 35 });
      assert.equal(e.update(1 / 60), true);
      assert.notDeepEqual(e.camera.get(), before);
      assert.equal(e.update(1 / 60), false);
      current.dispose();
      current.dispose();
      assert.deepEqual(b.checked, [22]);
      assert.deepEqual(b.released, [22]);
      assert.deepEqual([...b.held], []);
      assert.equal(b.count, 0);
      assert.equal(b.style.touchAction, "pan-x");
      assert.equal(send(b, "wheel", { deltaY: 100, clientX: 100, clientY: 50 }).defaultPrevented, false);
      assert.equal(e.update(1 / 60), false);
    } finally {
      e.dispose();
    }
  });
}
