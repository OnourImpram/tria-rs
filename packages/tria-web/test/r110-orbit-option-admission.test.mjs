import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";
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

const wheel = { deltaY: 100, clientX: 100, clientY: 50 };
const drag = (element, pointerId, x) => send(element, "pointermove", { pointerId, clientX: x, clientY: 55 });
const make = (sdk) => {
  const engine = new sdk.TriaEngine(64, 64);
  engine.camera.lookAt({ eye: [0, 1, 4], target: [0, 0, 0] });
  return engine;
};

for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  for (const [field, value] of [["pan", true], ["pan", "groundd"], ["zoom", "false"], ["rotate", 0]]) {
    test(`${kind}: invalid JS orbit ${field}=${JSON.stringify(value)} rejects atomically`, () => {
      const engine = make(sdk), old = new TrackedElement(), candidate = new TrackedElement();
      try {
        const active = engine.camera.orbit(old, { smoothing: 0 });
        const count = old.count;
        assert.ok(count > 0);
        const start = engine.camera.get();
        send(old, "pointerdown", { pointerId: 7, clientX: 100, clientY: 50 });
        drag(old, 7, 120);
        assert.deepEqual(engine.camera.get(), start, "movement is queued, not applied");
        assert.throws(() => engine.camera.orbit(candidate, { smoothing: 0, [field]: value }),
          (error) => error instanceof TypeError && error.message.includes(field),
          "invalid declared option must reject, not silently enable input");
        assert.equal(candidate.count, 0);
        assert.equal(candidate.style.touchAction, "pan-y");
        assert.equal(old.count, count);
        assert.equal(old.style.touchAction, "none");
        assert.equal(engine.update(1 / 60), true, "queued native rotation remains");
        const moved = engine.camera.get();
        assert.notDeepEqual(moved, start);
        assert.equal(engine.update(1 / 60), false, "zero smoothing drains queued motion");
        drag(old, 7, 135);
        send(old, "pointerup", { pointerId: 7 });
        assert.equal(engine.update(1 / 60), true, "old in-flight drag remains live");
        assert.notDeepEqual(engine.camera.get(), moved);
        assert.equal(send(old, "wheel", wheel).defaultPrevented, true);
        active.dispose();
        assert.equal(old.count, 0);
        assert.equal(old.style.touchAction, "pan-y");
      } finally { engine.dispose(); }
    });
  }

  test(`${kind}: omitted and valid orbit modes retain real input and ownership behavior`, () => {
    const engine = make(sdk), element = new TrackedElement();
    try {
      const defaults = engine.camera.orbit(element, { smoothing: 0 });
      assert.equal(send(element, "wheel", wheel).defaultPrevented, true);
      assert.equal(engine.update(1 / 60), true);
      const count = element.count;
      const blocked = engine.camera.orbit(element, { smoothing: 0, pan: false, zoom: false, rotate: false });
      defaults.dispose();
      assert.equal(element.count, count);
      assert.equal(send(element, "wheel", wheel).defaultPrevented, false);
      send(element, "pointerdown", { clientX: 100, clientY: 50 });
      drag(element, 1, 120);
      send(element, "pointerup");
      assert.equal(engine.update(1 / 60), false);
      for (const pan of ["screen", "ground"]) {
        const prior = engine.camera.get();
        const next = engine.camera.orbit(element, { smoothing: 0, pan, zoom: true, rotate: true });
        blocked.dispose();
        send(element, "pointerdown", { button: 2, clientX: 100, clientY: 50 });
        drag(element, 1, 120);
        send(element, "pointerup");
        assert.equal(engine.update(1 / 60), true);
        assert.notDeepEqual(engine.camera.get(), prior);
        next.dispose();
        assert.equal(element.count, 0);
        assert.equal(element.style.touchAction, "pan-y");
      }
      blocked.dispose();
    } finally { engine.dispose(); }
  });
}
