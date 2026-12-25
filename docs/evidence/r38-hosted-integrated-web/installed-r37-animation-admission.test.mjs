// R37 actual CPU/asset WASM engines + controlled DOM/RAF and intercepted GPU factory.
// These are JS owner-admission tests; no real browser, native GPU, hidden-tab or stale
// native pointer invocation. Baseline logs only after complete independent controls.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as CPU from "@tria-rs/web";
import * as Asset from "@tria-rs/web/gpu";
import { TriaEngine as RawCpu } from "@tria-rs/web/wasm";
import { GpuRenderer as RawRenderer, TriaEngine as RawAsset } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

before(() => {
  CPU.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  Asset.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
});

function clock(t) {
  const listeners = new Set(), frames = new Map();
  let serial = 0, added = 0, removed = 0, requested = 0, canceled = 0;
  const document = new class extends EventTarget {
    hidden = false;
    addEventListener(type, fn, ...args) {
      if (type === "visibilitychange") {
        assert.ok(!listeners.has(fn), "one registration per loop");
        listeners.add(fn); added++;
      }
      super.addEventListener(type, fn, ...args);
    }
    removeEventListener(type, fn, ...args) {
      if (type === "visibilitychange" && listeners.delete(fn)) removed++;
      super.removeEventListener(type, fn, ...args);
    }
  };
  for (const [name, value] of Object.entries({
    document,
    requestAnimationFrame: fn => { requested++; frames.set(++serial, fn); return serial; },
    cancelAnimationFrame: id => { if (frames.delete(id)) canceled++; },
  })) {
    const prior = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { value, configurable: true });
    t.after(() => prior ? Object.defineProperty(globalThis, name, prior) : delete globalThis[name]);
  }
  return {
    hide(value) { document.hidden = value; document.dispatchEvent(new Event("visibilitychange")); },
    tick(now) {
      for (const id of [...frames.keys()]) {
        const fn = frames.get(id); frames.delete(id); fn?.(now);
      }
    },
    snapshot() { return { hidden: document.hidden, listeners: listeners.size, frames: frames.size,
      added, removed, requested, canceled }; },
  };
}

const active = x => [x.listeners, x.frames];
const add = (active, n, f) => [active[0] + n, active[1] + f];
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const errorInfo = e => ({ name: e?.name ?? null, message: String(e?.message ?? e) });
const disposedError = { name: "Error", message: "TriaEngine has been disposed" };
function redDelta(before, after, hidden) {
  return same(active(after), add(active(before), 1, hidden ? 0 : 1)) &&
    after.hidden === before.hidden && after.added === before.added + 1 &&
    after.removed === before.removed && after.requested === before.requested + (hidden ? 0 : 1) &&
    after.canceled === before.canceled;
}
function stoppedDelta(before, after) {
  return same(active(before), active(after)) && after.hidden === before.hidden &&
    [0, 1].includes(after.added - before.added) &&
    after.added - before.added === after.removed - before.removed &&
    [0, 1].includes(after.requested - before.requested) &&
    after.requested - before.requested === after.canceled - before.canceled;
}
function classify(row) {
  if (!row.controlsPass) return "inconclusive";
  const { before, afterAdmission, afterRepeatedDisposal, result, hidden, owner } = row;
  if (!same(afterAdmission, afterRepeatedDisposal)) return "inconclusive";
  if (result.kind === "loop" && result.running === true && redDelta(before, afterAdmission, hidden))
    return "confirmed_guarded_red";
  if (owner === "engine" && result.kind === "error" && same(result.error, disposedError) && same(before, afterAdmission))
    return "no_gap_observed";
  if (owner === "renderer" && result.kind === "loop" && result.running === false && stoppedDelta(before, afterAdmission))
    return "no_gap_observed";
  return "inconclusive";
}
function pixels(engine) {
  engine.setClearColor([1, 0, 0, 1]);
  engine.postProcess.set({ toneMap: "linear" });
  const p = engine.renderCpu();
  assert.equal(p.length, 4 * 4 * 4);
  for (let i = 0; i < p.length; i += 4) assert.deepEqual([...p.subarray(i, i + 4)], [255, 0, 0, 255]);
  return p.length;
}
function controller(t, api) {
  const c = clock(t), independent = new api.TriaEngine(4, 4);
  const initialPixels = pixels(independent);
  let healthyCalls = 0;
  const healthy = independent.animate(() => healthyCalls++);
  c.tick(0);
  assert.equal(healthyCalls, 1);
  assert.deepEqual(active(c.snapshot()), [1, 1]);
  return {
    c, independent, healthy, initialPixels,
    calls() { return healthyCalls; },
    finish() {
      assert.equal(healthy.running, true);
      assert.equal(pixels(independent), initialPixels);
      independent.dispose();
      assert.equal(healthy.running, false);
      assert.deepEqual(active(c.snapshot()), [0, 0]);
    },
    cleanup() { healthy.stop(); independent.dispose(); },
  };
}
function observation(owner, entry, hidden, s, attempt, repeat, guards) {
  if (hidden) s.c.hide(true);
  assert.deepEqual(active(s.c.snapshot()), [1, hidden ? 0 : 1]);
  const before = s.c.snapshot(), healthyBefore = s.calls();
  let loop, result, targetCalls = 0;
  try {
    try {
      loop = attempt(() => targetCalls++);
      assert.equal(typeof loop.stop, "function");
      result = { kind: "loop", running: loop.running };
    } catch (e) {
      result = { kind: "error", error: errorInfo(e) };
    }
    const afterAdmission = s.c.snapshot();
    repeat();
    const afterRepeatedDisposal = s.c.snapshot();
    assert.equal(targetCalls, 0);
    assert.equal(s.calls(), healthyBefore);
    assert.equal(s.healthy.running, true);
    const nativeAfterAdmission = guards();
    if (hidden) s.c.hide(false);
    s.c.tick(16);
    const afterVisibleTick = s.c.snapshot();
    const runningAfterTick = loop?.running ?? null;
    assert.equal(targetCalls, 0, "never call callback of dead admission");
    assert.equal(s.calls(), healthyBefore + 1, "independent live animation still runs");
    assert.equal(runningAfterTick, result.kind === "error" ? null : false);
    assert.deepEqual(active(afterVisibleTick), [1, 1], "only healthy owner remains after visibility/tick");
    const nativeAfterTick = guards();
    assert.deepEqual(nativeAfterTick, nativeAfterAdmission, "no stale native renderer draw/free");
    loop?.stop(); loop?.stop();
    assert.deepEqual(s.c.snapshot(), afterVisibleTick, "stopped loop stop remains idempotent");
    s.finish();
    const final = s.c.snapshot();
    const row = { schema: 1, owner, entry, hidden, before, afterAdmission, afterRepeatedDisposal,
      result, afterVisibleTick, runningAfterTick, healthyBefore, healthyAfter: s.calls(),
      targetCalls, nativeAfterAdmission, nativeAfterTick, initialPixels: s.initialPixels,
      final, controlsPass: true };
    row.classification = classify(row);
    console.log("R37_ANIMATION_ADMISSION " + JSON.stringify(row));
    assert.equal(row.classification, "no_gap_observed", "exact prior-dead admission contract");
  } finally {
    loop?.stop();
  }
}

for (const [entry, api, Raw] of [["cpu", CPU, RawCpu], ["asset-module", Asset, RawAsset]]) {
  for (const hidden of [false, true]) {
    test("disposed " + entry + " engine animate admission " + (hidden ? "hidden" : "visible"), { timeout: 10_000 }, t => {
      const s = controller(t, api), target = new api.TriaEngine(4, 4);
      let rawOwner, capturing = false, disposed = false, staleUpdateCalls = 0;
      const nativeUpdate = Raw.prototype.update;
      const staleSentinel = new Error("test intercepted dead owner update");
      t.mock.method(Raw.prototype, "update", function (...args) {
        if (capturing) rawOwner = this;
        if (disposed && this === rawOwner) { staleUpdateCalls++; throw staleSentinel; }
        return nativeUpdate.apply(this, args);
      });
      try {
        assert.equal(pixels(target), 64);
        capturing = true; target.update(0); capturing = false;
        assert.ok(rawOwner, "actual live raw identity captured before disposal");
        target.dispose(); disposed = true;
        // A prior guarded public API establishes disposed identity before any stale
        // native entry; context acquisition must not run on a dead engine.
        let contextCalls = 0;
        assert.throws(() => target.renderToCanvas({ getContext() { contextCalls++; return null; } }),
          { name: "Error", message: "TriaEngine has been disposed" });
        assert.equal(contextCalls, 0);
        observation("engine", entry, hidden, s, fn => target.animate(fn),
          () => target.dispose(), () => {
            assert.equal(staleUpdateCalls, 0, "never enter dead native update");
            return { contextCalls, staleUpdateCalls };
          });
      } finally { target.dispose(); s.cleanup(); }
    });
  }
}
class Canvas extends EventTarget {
  width = 4; height = 4;
  getContext() { return null; }
}
for (const hidden of [false, true]) {
  test("already freed SDK GPU renderer animate admission " + (hidden ? "hidden" : "visible"), { timeout: 10_000 }, async t => {
    const s = controller(t, Asset), canvas = new Canvas(), target = new Asset.TriaEngine(4, 4), handles = [];
    t.mock.method(RawRenderer, "create", async () => {
      const h = { draws: 0, frees: 0, label: () => "stub WebGPU",
        render() { assert.equal(this.frees, 0, "never enter a freed raw renderer"); this.draws++;
          return Float64Array.of(1, 2, 1, 0, 1, 0); },
        free() { assert.equal(this.frees++, 0, "exactly once native free"); } };
      handles.push(h); return h;
    });
    let old, next;
    try {
      assert.equal(pixels(target), 64);
      old = await Asset.GpuRenderer.create(canvas, { backend: "webgpu" });
      assert.equal(old.state, "ready");
      assert.equal(old.render(target).instances, 1);
      old.free();
      assert.equal(old.state, "freed");
      assert.deepEqual(handles.map(h => [h.draws, h.frees]), [[1, 1]]);
      // Independent replacement on the same canvas is safe to admit and render.
      next = await Asset.GpuRenderer.create(canvas, { backend: "webgpu" });
      assert.notEqual(next, old);
      assert.equal(next.state, "ready");
      assert.equal(next.render(s.independent).instances, 1);
      assert.deepEqual(handles.map(h => [h.draws, h.frees]), [[1, 1], [1, 0]]);
      observation("renderer", "asset-module", hidden, s, fn => target.animate(fn, { renderer: old }),
        () => old.free(), () => {
          assert.equal(old.state, "freed"); assert.equal(next.state, "ready");
          assert.deepEqual(handles.map(h => [h.draws, h.frees]), [[1, 1], [1, 0]]);
          return { oldDraws: handles[0].draws, oldFrees: handles[0].frees,
            replacementDraws: handles[1].draws, replacementFrees: handles[1].frees,
            oldState: old.state, replacementState: next.state };
        });
      assert.equal(next.render(target).instances, 1);
    } finally {
      old?.free(); next?.free(); target.dispose(); s.cleanup();
    }
  });
}
test("structural custom already-freed renderer keeps next-frame polling", { timeout: 10_000 }, t => {
  const s = controller(t, CPU);
  let loop, reads = 0, calls = 0, draws = 0;
  const custom = { get state() { reads++; return "freed"; }, render() { draws++; } };
  try {
    s.c.hide(true);
    const before = s.c.snapshot();
    loop = s.independent.animate(() => calls++, { renderer: custom });
    const admission = s.c.snapshot();
    assert.equal(loop.running, true, "structural custom renderer is still polled at next frame");
    assert.equal(reads, 0);
    assert.ok(redDelta(before, admission, true));
    s.c.hide(false); s.c.tick(16);
    assert.equal(loop.running, false);
    assert.deepEqual([reads, calls, draws, s.calls()], [1, 0, 0, 2]);
    assert.deepEqual(active(s.c.snapshot()), [1, 1]);
    s.finish();
    console.log("R37_CUSTOM_CONTROL " + JSON.stringify({ schema: 1, before, admission,
      reads, calls, draws, healthyCalls: s.calls(), final: s.c.snapshot(), verified: true }));
  } finally { loop?.stop(); s.cleanup(); }
});
