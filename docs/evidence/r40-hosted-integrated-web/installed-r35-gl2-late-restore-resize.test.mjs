// R35 late-resize restoration state controls. Real SDK owner and WASM engine;
// fake raw renderer factory only, no browser/native GPU/pixel claim.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { GpuRenderer, initTriaSync, TriaEngine, TriaGpuError } from "@tria-rs/web/gpu";
import { GpuRenderer as RawRenderer } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

before(() => initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm")))));

class Canvas extends EventTarget {
  width = 65;
  height = 65;
  lost = false;
  context = {isContextLost: () => this.lost};
  getContext(kind) { assert.equal(kind, "webgl2"); return this.context; }
}

// Fake dimensions represent a device-limited typed error, not a real allocation.
const invalid = [8193, 1], valid = [97, 65];
const sizeError = () => Object.assign(new Error("test device limit"), {code: "invalid_size"});
const isSize = e => e instanceof TriaGpuError && e.code === "invalid_size" && e.message === "test device limit";

for (const mode of ["late-invalid", "late-valid", "unchanged"]) {
  test("WebGL2 pending restore: " + mode + " commits ready only after latest admitted resize", async t => {
    const canvas = new Canvas(), callbacks = [], handles = [], calls = [];
    let renderer, deliver, creates = 0;
    function handle(name, width, height) {
      let extent = [width, height], freed = false;
      const raw = {
        name,
        get extent() { return extent; },
        label: () => "WebGL2 · 1× MSAA (test-only)",
        resize(w, h) {
          assert.equal(freed, false);
          calls.push({handle: name, size: [w, h], state: renderer.state});
          if (w === invalid[0] && h === invalid[1]) throw sizeError();
          extent = [w, h];
        },
        render() {
          assert.equal(freed, false);
          return Float64Array.of(1, 2, 3, 4, 5, 6);
        },
        free() { assert.equal(freed, false, "exactly once free " + name); freed = true; },
        get freed() { return freed; },
      };
      handles.push(raw);return raw;
    }
    t.mock.method(RawRenderer, "create", async (target, backend, width, height) => {
      assert.equal(target, canvas);assert.equal(backend, "webgl2");
      const call = ++creates, raw = handle("raw-" + call, width, height);
      if (call === 2) return new Promise(resolve => { deliver = () => resolve(raw); });
      return raw;
    });
    const engine = new TriaEngine(65, 65);
    try {
      renderer = await GpuRenderer.create(canvas, {backend: "webgl2", autoRestore: false,
        onLost: e => callbacks.push("lost:" + e.code), onRestored: () => callbacks.push("restored")});
      assert.equal(renderer.state, "ready");
      assert.throws(() => renderer.resize(...invalid), isSize);
      assert.deepEqual([renderer.width, renderer.height], [65, 65]);
      assert.equal(renderer.error, null);
      assert.equal(renderer.state, "ready");
      assert.deepEqual(handles[0].extent, [65, 65]);

      canvas.lost = true;
      const event = new Event("webglcontextlost", {cancelable: true});
      canvas.dispatchEvent(event);
      assert.equal(event.defaultPrevented, true);
      assert.equal(renderer.state, "lost");
      assert.equal(handles[0].freed, true);
      assert.deepEqual(callbacks, ["lost:device_lost"]);
      canvas.lost = false;
      canvas.dispatchEvent(new Event("webglcontextrestored"));
      assert.equal(renderer.state, "lost", "manual restoration only");
      const pending = renderer.restore();
      // Attach a rejection handler immediately; no unhandled rejection if a
      // failing implementation violates the documented state control.
      const result = pending.then(() => ({ok: true}), error => ({ok: false, error}));
      assert.equal(renderer.state, "restoring");
      const requested = mode === "late-invalid" ? invalid : mode === "late-valid" ? valid : null;
      if (requested) {
        assert.equal(renderer.resize(...requested), renderer);
        assert.deepEqual([renderer.width, renderer.height], requested);
      }
      assert.equal(renderer.state, "restoring");
      assert.equal(calls.length, 1, "late request is queued, not forwarded to old native handle");
      assert.equal(typeof deliver, "function");
      deliver();
      const outcome = await result;
      const attempt = handles[1];
      if (mode === "late-invalid") {
        assert.equal(outcome.ok, false);
        assert.ok(isSize(outcome.error));
        assert.equal(renderer.state, "lost", "rejected late device limit cannot publish ready");
        assert.equal(renderer.error, outcome.error);
        assert.equal(attempt.freed, true, "failed temporary renderer retired");
        assert.deepEqual(attempt.extent, [65, 65]);
        assert.deepEqual([renderer.width, renderer.height], invalid);
        assert.deepEqual(callbacks, ["lost:device_lost"]);
        assert.throws(() => renderer.render(engine), isSize);
        renderer.resize(...valid);
        await renderer.restore();
        assert.equal(creates, 3);
        assert.equal(renderer.state, "ready");
        assert.equal(renderer.error, null);
        assert.deepEqual(handles[2].extent, valid);
        assert.deepEqual([renderer.width, renderer.height], valid);
        assert.deepEqual(calls, [
          {handle:"raw-1",size:invalid,state:"ready"},
          {handle:"raw-2",size:invalid,state:"restoring"},
        ]);
      } else {
        assert.equal(outcome.ok, true);
        assert.equal(renderer.state, "ready");
        assert.equal(renderer.error, null);
        assert.deepEqual([renderer.width, renderer.height], requested || [65, 65]);
        assert.deepEqual(attempt.extent, requested || [65, 65]);
        assert.equal(attempt.freed, false);
        assert.deepEqual(calls, [
          {handle:"raw-1",size:invalid,state:"ready"},
          ...(requested ? [{handle:"raw-2",size:requested,state:"restoring"}] : []),
        ]);
      }
      assert.deepEqual(callbacks, ["lost:device_lost", "restored"]);
      assert.deepEqual(renderer.render(engine), {instances:1,triangles:2,drawCalls:3,
        shadowDrawCalls:4,residentMeshes:5,residentTextures:6});
    } finally {
      renderer?.free();engine.dispose();
    }
    assert.ok(handles.every(h => h.freed));
  });
}
