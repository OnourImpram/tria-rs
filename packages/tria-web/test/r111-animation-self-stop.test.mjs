// Actual CPU and asset/GPU-module WASM engines under a controlled asynchronous
// RAF/EventTarget scheduler. No native GPU or genuine browser scheduling claim.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as CPU from "../src/index.ts";
import * as Asset from "../src/gpu.ts";

before(() => {
  CPU.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  Asset.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
});

function page(t) {
  const listeners = new Set(), frames = new Map();
  let serial = 0;
  const document = new class extends EventTarget {
    hidden = false;
    addEventListener(type, fn, ...args) {
      if (type === "visibilitychange") {
        assert.ok(!listeners.has(fn), "no duplicate active listener");
        listeners.add(fn);
      }
      super.addEventListener(type, fn, ...args);
    }
    removeEventListener(type, fn, ...args) {
      if (type === "visibilitychange") listeners.delete(fn);
      super.removeEventListener(type, fn, ...args);
    }
  }();
  for (const [name, value] of Object.entries({
    document,
    requestAnimationFrame: fn => (frames.set(++serial, fn), serial),
    cancelAnimationFrame: id => frames.delete(id),
  })) {
    const saved = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { value, configurable: true });
    t.after(() => saved ? Object.defineProperty(globalThis, name, saved) : delete globalThis[name]);
  }
  return {
    state: () => [frames.size, listeners.size],
    tick(now) {
      // A frame requested from inside a callback cannot run in this same tick.
      for (const id of [...frames.keys()]) {
        const callback = frames.get(id);
        frames.delete(id);
        callback?.(now);
      }
    },
    hide(value) {
      document.hidden = value;
      document.dispatchEvent(new Event("visibilitychange"));
    },
  };
}

function renderer(engine, trace, name) {
  let state = "ready", reads = 0, draws = 0;
  return {
    get state() { reads++; trace.push(name + ":state"); return state; },
    render(owner) { assert.equal(owner, engine); draws++; trace.push(name + ":draw"); },
    free() { state = "freed"; },
    counts: () => [reads, draws],
  };
}

function engineFor(module, trace) {
  const e = new module.TriaEngine(4, 4);
  // Preserve real SDK and WASM execution: this observation forwards to the
  // original update method and checks an independently callable WASM API.
  const update = e.update.bind(e);
  e.update = dt => { trace.push("update"); return update(dt); };
  assert.equal(e.width, 4);
  assert.equal(e.height, 4);
  assert.equal(e.renderCpu().length, 64);
  return e;
}

function log(entry, kind, value) {
  console.log("R111_ANIMATION_SELF_STOP " + JSON.stringify({ entry, kind, ...value }));
}

for (const [entry, module] of [["CPU", CPU], ["GPU module", Asset]]) {
  for (const method of ["stop", "dispose", "replacement"]) {
    test(`R111 ${entry} self-stop ${method} prevents stale draw`, t => {
      const clock = page(t), trace = [];
      const e = engineFor(module, trace);
      const oldRender = renderer(e, trace, "old");
      const newRender = renderer(e, trace, "new");
      let old, replacement;
      try {
        old = e.animate(() => {
          trace.push("old:callback");
          if (method === "dispose") old[Symbol.dispose]();
          else old.stop();
          assert.equal(old.running, false, "public stop is synchronous");
          if (method === "replacement") replacement = e.animate(() => trace.push("new:callback"), { renderer: newRender });
        }, { renderer: oldRender });
        assert.deepEqual(clock.state(), [1, 1]);
        clock.tick(1000);
        const first = { trace: [...trace], old: oldRender.counts(), next: newRender.counts(),
          page: clock.state(), oldRunning: old.running, replacementRunning: replacement?.running ?? false };
        clock.tick(1016);
        const second = { trace: [...trace], old: oldRender.counts(), next: newRender.counts(),
          page: clock.state(), oldRunning: old.running, replacementRunning: replacement?.running ?? false };
        replacement?.stop();
        old.stop();
        clock.hide(true);
        clock.hide(false);
        clock.tick(1032);
        const final = { trace: [...trace], old: oldRender.counts(), next: newRender.counts(),
          page: clock.state(), oldRunning: old.running, replacementRunning: replacement?.running ?? false };
        log(entry, method, { first, second, final });
        const baseline = ["old:state", "update", "old:callback"];
        const hasReplacement = method === "replacement";
        const nextTrace = hasReplacement ? [...baseline, "new:state", "update", "new:callback", "new:state", "new:draw"] : baseline;
        assert.deepEqual(first, { trace: baseline, old: [1, 0], next: [0, 0], page: hasReplacement ? [1, 1] : [0, 0],
          oldRunning: false, replacementRunning: hasReplacement }, "R111_STOP_RENDER_FENCE_REQUIRED");
        assert.deepEqual(second, { trace: nextTrace, old: [1, 0], next: hasReplacement ? [2, 1] : [0, 0],
          page: hasReplacement ? [1, 1] : [0, 0], oldRunning: false, replacementRunning: hasReplacement });
        assert.deepEqual(final, { ...second, page: [0, 0], replacementRunning: false });
      } finally {
        old?.stop(); replacement?.stop(); e.dispose();
      }
    });
  }

  test(`R111 ${entry} healthy ordered draw, independent owner and external stop`, t => {
    const clock = page(t), trace = [];
    const e = engineFor(module, trace), other = engineFor(module, trace);
    const r = renderer(e, trace, "one"), s = renderer(other, trace, "other");
    let a, b;
    try {
      a = e.animate(() => trace.push("one:callback"), { renderer: r });
      b = other.animate(() => trace.push("other:callback"), { renderer: s });
      assert.deepEqual(clock.state(), [2, 2]);
      clock.tick(1000);
      const first = ["one:state", "update", "one:callback", "one:state", "one:draw",
        "other:state", "update", "other:callback", "other:state", "other:draw"];
      assert.deepEqual(trace, first);
      a.stop();
      assert.deepEqual(clock.state(), [1, 1]);
      clock.hide(true); assert.deepEqual(clock.state(), [0, 1]);
      clock.hide(false); clock.tick(2000);
      const expected = [...first, "other:state", "update", "other:callback", "other:state", "other:draw"];
      assert.deepEqual(trace, expected);
      b.stop();
      clock.tick(2016);
      assert.deepEqual(clock.state(), [0, 0]);
      assert.deepEqual(trace, expected);
      assert.deepEqual([a.running, b.running, r.counts(), s.counts()], [false, false, [2, 1], [4, 2]]);
      log(entry, "healthy-external-stop", { trace, first: r.counts(), other: s.counts(), page: clock.state() });
    } finally { a?.stop(); b?.stop(); e.dispose(); other.dispose(); }
  });

  test(`R111 ${entry} healthy callback disposal, exception and preframe freed renderer`, t => {
    const clock = page(t), trace = [];
    const a = engineFor(module, trace), b = engineFor(module, trace), c = engineFor(module, trace);
    const r = renderer(a, trace, "disposed"), s = renderer(b, trace, "throw"), f = renderer(c, trace, "freed");
    let first, second, third;
    try {
      first = a.animate(() => { trace.push("disposed:callback"); a.dispose(); }, { renderer: r });
      clock.tick(1000);
      assert.deepEqual([first.running, clock.state(), r.counts()], [false, [0, 0], [1, 0]]);
      second = b.animate(() => { trace.push("throw:callback"); throw new Error("R111 healthy callback exception"); }, { renderer: s });
      assert.throws(() => clock.tick(1016), /R111 healthy callback exception/);
      assert.deepEqual([second.running, clock.state(), s.counts()], [false, [0, 0], [1, 0]]);
      third = c.animate(() => assert.fail("freed renderer callback"), { renderer: f });
      f.free();
      clock.tick(1032);
      assert.deepEqual([third.running, clock.state(), f.counts()], [false, [0, 0], [1, 0]]);
      assert.deepEqual(trace, ["disposed:state", "update", "disposed:callback",
        "throw:state", "update", "throw:callback", "freed:state"]);
      log(entry, "healthy-disposal-exception-freed", { trace, counts: [r.counts(), s.counts(), f.counts()], page: clock.state() });
    } finally { first?.stop(); second?.stop(); third?.stop(); a.dispose(); b.dispose(); c.dispose(); }
  });
}
