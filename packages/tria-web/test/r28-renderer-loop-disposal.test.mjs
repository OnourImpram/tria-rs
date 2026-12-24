// Actual SDK and WASM engines, with a simulated DOM/RAF and raw renderer.
// This verifies JavaScript ownership, not GPU rendering or browser scheduling.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { GpuRenderer, initTriaSync, TriaEngine } from "../src/gpu.ts";
import { GpuRenderer as RawRenderer } from "../wasm/tria_wasm_gpu.js";

before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url))));

class Canvas extends EventTarget {
  width = 4;
  height = 4;
  getContext() { return null; }
}

function page(t) {
  const listeners = new Set();
  const frames = new Map();
  let serial = 0;
  const document = new class extends EventTarget {
    hidden = false;
    addEventListener(type, fn, ...args) {
      if (type === "visibilitychange") listeners.add(fn);
      super.addEventListener(type, fn, ...args);
    }
    removeEventListener(type, fn, ...args) {
      if (type === "visibilitychange") listeners.delete(fn);
      super.removeEventListener(type, fn, ...args);
    }
  };
  for (const [name, value] of Object.entries({
    document,
    requestAnimationFrame: callback => (frames.set(++serial, callback), serial),
    cancelAnimationFrame: id => frames.delete(id),
  })) {
    const saved = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { value, configurable: true });
    t.after(() => saved ? Object.defineProperty(globalThis, name, saved) : delete globalThis[name]);
  }
  return {
    listeners, frames,
    hide(hidden) {
      document.hidden = hidden;
      document.dispatchEvent(new Event("visibilitychange"));
    },
    tick(now = 0) {
      // Native cancelAnimationFrame can cancel callbacks before they run.
      for (const id of [...frames.keys()]) {
        const callback = frames.get(id);
        frames.delete(id);
        callback?.(now);
      }
    },
  };
}

async function setup(t) {
  const clock = page(t);
  const owners = [];
  t.mock.method(RawRenderer, "create", async () => {
    const raw = {
      draws: 0, frees: 0,
      label: () => "stub WebGPU",
      render() { this.draws++; return Float64Array.of(0, 0, 0, 0, 0, 0); },
      free() { assert.equal(this.frees++, 0, "raw renderer freed twice"); },
    };
    owners.push(raw);
    return raw;
  });
  const engines = [], renderers = [];
  const engine = () => { const e = new TriaEngine(4, 4); engines.push(e); return e; };
  const renderer = async (canvas = new Canvas()) => {
    const r = await GpuRenderer.create(canvas, { backend: "webgpu" });
    renderers.push(r);
    return r;
  };
  // Cleanup happens before fake globals are restored, even for a red test.
  function dispose() {
    for (const e of engines) e.dispose();
    for (const r of renderers) r.free();
  }
  return { clock, engine, renderer, owners, dispose };
}

function status(clock, loop) {
  return [loop.running, clock.frames.size, clock.listeners.size];
}

test("freeing a hidden renderer immediately ends its paused loop and listener", async t => {
  const s = await setup(t);
  try {
    const e = s.engine(), r = await s.renderer();
    let calls = 0;
    const loop = e.animate(() => calls++, { renderer: r });
    s.clock.tick();
    assert.equal(calls, 1);
    assert.equal(s.owners[0].draws, 1);
    s.clock.hide(true);
    assert.deepEqual(status(s.clock, loop), [true, 0, 1]);
    r.free();
    assert.equal(r.state, "freed");
    assert.equal(s.owners[0].frees, 1);
    assert.deepEqual(status(s.clock, loop), [false, 0, 0]);
    s.clock.hide(false);
    s.clock.tick(16);
    assert.deepEqual(status(s.clock, loop), [false, 0, 0]);
    assert.equal(calls, 1);
    assert.equal(s.owners[0].draws, 1);
  } finally { s.dispose(); }
});

test("freeing a visible renderer cancels pending frames before any tick", async t => {
  const s = await setup(t);
  try {
    const e = s.engine(), r = await s.renderer();
    const loop = e.animate(() => assert.fail("callback after free"), { renderer: r });
    assert.deepEqual(status(s.clock, loop), [true, 1, 1]);
    r.free();
    r.free();
    assert.deepEqual(status(s.clock, loop), [false, 0, 0]);
    assert.equal(s.owners[0].frees, 1);
    assert.equal(s.owners[0].draws, 0);
  } finally { s.dispose(); }
});

test("one renderer ends only its own loops across engines and can be replaced", async t => {
  const s = await setup(t);
  try {
    const a = s.engine(), b = s.engine(), canvas = new Canvas();
    const shared = await s.renderer(canvas), independent = await s.renderer();
    const first = a.animate(() => {}, { renderer: shared });
    const second = b.animate(() => {}, { renderer: shared });
    const stopped = a.animate(() => {}, { renderer: shared });
    stopped.stop();
    const other = a.animate(() => {}, { renderer: independent });
    const cpuOnly = b.animate(() => {});
    assert.equal(s.clock.listeners.size, 4);
    shared.free();
    assert.deepEqual([first.running, second.running, stopped.running, other.running, cpuOnly.running],
      [false, false, false, true, true]);
    assert.equal(s.clock.listeners.size, 2);
    assert.equal(s.clock.frames.size, 2);
    // A fresh owner on the same canvas must not be stopped by stale free().
    const replacement = await s.renderer(canvas);
    const fresh = b.animate(() => {}, { renderer: replacement });
    shared.free();
    assert.equal(fresh.running, true);
    b.dispose();
    assert.deepEqual([fresh.running, cpuOnly.running, other.running], [false, false, true]);
    replacement.free();
    assert.equal(other.running, true);
    assert.equal(s.clock.listeners.size, 1);
    assert.equal(s.clock.frames.size, 1);
    independent.free();
    assert.deepEqual(status(s.clock, other), [false, 0, 0]);
  } finally { s.dispose(); }
});

test("a callback can free its own renderer without another draw or frame", async t => {
  const s = await setup(t);
  try {
    const e = s.engine(), r = await s.renderer();
    const loop = e.animate(() => r.free(), { renderer: r });
    s.clock.tick();
    assert.deepEqual(status(s.clock, loop), [false, 0, 0]);
    assert.equal(s.owners[0].draws, 0);
    assert.equal(s.owners[0].frees, 1);
  } finally { s.dispose(); }
});

test("structural custom renderers retain the existing next-frame state polling", async t => {
  const s = await setup(t);
  try {
    const e = s.engine();
    let draws = 0;
    const custom = { state: "ready", render() { draws++; } };
    const loop = e.animate(() => {}, { renderer: custom });
    s.clock.tick();
    assert.equal(draws, 1);
    custom.state = "freed";
    s.clock.tick(16);
    assert.deepEqual(status(s.clock, loop), [false, 0, 0]);
    assert.equal(draws, 1);
  } finally { s.dispose(); }
});
