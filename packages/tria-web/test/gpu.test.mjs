// The GPU module without a GPU: loading, errors and the life cycle around a lost device.
// Real drawing needs a browser, see scripts/web-smoke.cjs.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { GpuRenderer, initTriaSync, TriaEngine, TriaGpuError, version } from "../src/gpu.ts";
import { initTriaSync as initCpu, TriaEngine as CpuEngine } from "../src/index.ts";
import { GpuRenderer as RawRenderer } from "../wasm/tria_wasm_gpu.js";

const bytes = (name) => readFileSync(new URL(`../wasm/${name}`, import.meta.url));

/** A canvas that knows no context type and remembers what it was asked for. */
class Canvas extends EventTarget {
  width = 40;
  height = 30;
  asked = [];
  lost = false;
  contexts = {};
  getContext(type) {
    this.asked.push(type);
    return this.contexts[type] ?? null;
  }
}

const gpuError = (code, message = /./) => (error) =>
  error instanceof TriaGpuError && error.code === code && message.test(error.message);

test("create() before initTria() says so", async () => {
  await assert.rejects(GpuRenderer.create(new Canvas()), gpuError("not_initialized"));
});

test("with the module loaded", async (t) => {
  initTriaSync(bytes("tria_wasm_gpu_bg.wasm"));
  assert.equal(version(), "1.0.0");

  await t.test("the engine of the GPU module also draws on the CPU", () => {
    const engine = new TriaEngine(16, 16);
    assert.equal(engine.renderCpu().length, 16 * 16 * 4);
    engine.dispose();
  });

  await t.test("arguments are checked", async () => {
    await assert.rejects(GpuRenderer.create(null), gpuError("invalid_canvas"));
    await assert.rejects(GpuRenderer.create({}), gpuError("invalid_canvas"));
    await assert.rejects(GpuRenderer.create(new Canvas(), { backend: "vulkan" }), gpuError("invalid_options"));
    await assert.rejects(GpuRenderer.create(new Canvas(), { shadowMapSize: -1 }), gpuError("invalid_options"));
  });

  await t.test("no browser is a clear error for every backend", async () => {
    const canvas = new Canvas();
    await assert.rejects(GpuRenderer.create(canvas), gpuError("no_backend", /WebGPU: .+ WebGL2: .+/));
    assert.deepEqual(canvas.asked, ["webgl2"], "WebGPU must leave the canvas to WebGL2");
    await assert.rejects(GpuRenderer.create(canvas, { backend: "webgpu" }), gpuError("adapter_unavailable"));
    await assert.rejects(GpuRenderer.create(canvas, { backend: "webgl2" }), gpuError("canvas_unavailable", /webgl2 not available/));
    // The module still works, so none of these was a panic.
    new TriaEngine(4, 4).dispose();
  });

  await t.test("a WebGPU browser without an adapter or device leaves the canvas to WebGL2", async () => {
    const saved = Object.getOwnPropertyDescriptor(globalThis, "navigator");
    let adapter = null;
    const gpu = { requestAdapter: async () => adapter, getPreferredCanvasFormat: () => "bgra8unorm" };
    Object.defineProperty(globalThis, "navigator", { value: { gpu }, configurable: true });
    globalThis.Window = class {};
    globalThis.window = globalThis;
    try {
      const canvas = new Canvas();
      await assert.rejects(GpuRenderer.create(canvas), gpuError("no_backend", /adapter/));
      assert.deepEqual(canvas.asked, ["webgl2"]);

      const limits = new Proxy({}, { get: () => 16384 });
      globalThis.GPUAdapter = class {
        features = new Set();
        limits = limits;
        info = {};
        requestDevice() {
          return Promise.reject(new Error("no device today"));
        }
      };
      adapter = new GPUAdapter();
      canvas.asked = [];
      await assert.rejects(GpuRenderer.create(canvas), gpuError("no_backend", /device request failed/));
      assert.deepEqual(canvas.asked, ["webgl2"]);
    } finally {
      Object.defineProperty(globalThis, "navigator", saved);
      delete globalThis.window;
      delete globalThis.Window;
      delete globalThis.GPUAdapter;
    }
  });

  await t.test("life cycle around a lost device", async (t) => {
    const open = RawRenderer.create;
    t.after(() => {
      RawRenderer.create = open;
    });
    /** Stands in for the wasm renderer. */
    class Raw {
      static opened = [];
      static fail = null;
      freed = false;
      next = null;
      constructor(canvas, backend, width, height) {
        Object.assign(this, { backend, size: [width, height] });
        Raw.opened.push(this);
      }
      label() {
        return `fake ${this.backend}`;
      }
      resize(width, height) {
        this.size = [width, height];
      }
      render() {
        if (this.next) throw this.next;
        return this.size.includes(0) ? new Float64Array() : new Float64Array([1, 12, 1, 0, 1, 0]);
      }
      free() {
        assert.equal(this.freed, false, "freed twice");
        this.freed = true;
      }
    }
    const lost = () => Object.assign(new Error("gone"), { code: "device_lost" });
    RawRenderer.create = async (canvas, backend, width, height) => {
      if (Raw.fail) throw Raw.fail;
      return new Raw(canvas, backend, width, height);
    };
    t.beforeEach(() => {
      Raw.opened = [];
      Raw.fail = null;
    });
    const settle = () => new Promise((resolve) => setImmediate(resolve));

    await t.test("WebGPU comes back by itself", async () => {
      const seen = [];
      const engine = new TriaEngine(4, 4);
      const renderer = await GpuRenderer.create(new Canvas(), {
        onLost: (error) => seen.push(error.code),
        onRestored: () => seen.push("restored"),
      });
      assert.equal(renderer.backend, "webgpu");
      assert.equal(renderer.label, "fake webgpu");
      assert.deepEqual(renderer.render(engine), { instances: 1, triangles: 12, drawCalls: 1, shadowDrawCalls: 0, residentMeshes: 1, residentTextures: 0 });
      Raw.opened[0].next = lost();
      assert.equal(renderer.render(engine), null);
      assert.equal(renderer.state, "restoring");
      assert.equal(Raw.opened[0].freed, true);
      renderer.resize(80, 60);
      await settle();
      assert.equal(renderer.state, "ready");
      assert.deepEqual(Raw.opened[1].size, [80, 60], "the size set meanwhile");
      assert.deepEqual(seen, ["device_lost", "restored"]);
      assert.ok(renderer.render(engine));
      renderer.resize(0, 0);
      assert.equal(renderer.render(engine), null);
      assert.throws(() => renderer.resize(1.5, 2), gpuError("invalid_size"));
      assert.throws(() => renderer.resize(NaN, 2), gpuError("invalid_size"));
      renderer.free();
      renderer.free();
      assert.equal(Raw.opened[1].freed, true);
      assert.throws(() => renderer.render(engine), gpuError("freed"));
      await assert.rejects(renderer.restore(), gpuError("freed"));
      engine.dispose();
    });

    await t.test("a device that keeps dying is given up", async () => {
      const engine = new TriaEngine(4, 4);
      const renderer = await GpuRenderer.create(new Canvas());
      for (let i = 0; i < 3; i += 1) {
        Raw.opened.at(-1).next = lost();
        assert.equal(renderer.render(engine), null);
        await settle();
      }
      Raw.opened.at(-1).next = lost();
      assert.throws(() => renderer.render(engine), gpuError("device_lost"));
      await settle();
      assert.equal(renderer.state, "lost");
      await renderer.restore();
      assert.ok(renderer.render(engine));
    });

    await t.test("a failed restore is thrown by the next render", async () => {
      const engine = new TriaEngine(4, 4);
      const renderer = await GpuRenderer.create(new Canvas());
      Raw.opened[0].next = lost();
      Raw.fail = Object.assign(new Error("no adapter"), { code: "adapter_unavailable" });
      assert.equal(renderer.render(engine), null);
      await settle();
      assert.throws(() => renderer.render(engine), gpuError("adapter_unavailable"));
    });

    await t.test("WebGL2 waits for the browser to give the context back", async () => {
      const engine = new TriaEngine(4, 4);
      const canvas = new Canvas();
      canvas.contexts.webgl2 = { isContextLost: () => canvas.lost };
      const renderer = await GpuRenderer.create(canvas, { backend: "webgl2" });
      const event = new Event("webglcontextlost", { cancelable: true });
      canvas.lost = true;
      canvas.dispatchEvent(event);
      assert.equal(event.defaultPrevented, true);
      assert.equal(renderer.state, "lost");
      assert.equal(renderer.render(engine), null);
      await assert.rejects(renderer.restore(), gpuError("device_lost"));
      canvas.lost = false;
      canvas.dispatchEvent(new Event("webglcontextrestored"));
      await settle();
      assert.equal(renderer.state, "ready");
      assert.ok(renderer.render(engine));
      renderer.free();
      canvas.dispatchEvent(new Event("webglcontextlost"));
      assert.equal(renderer.state, "freed");
    });

    await t.test("without autoRestore the loss is thrown until restore()", async () => {
      const engine = new TriaEngine(4, 4);
      const renderer = await GpuRenderer.create(new Canvas(), { autoRestore: false });
      Raw.opened[0].next = lost();
      assert.throws(() => renderer.render(engine), gpuError("device_lost"));
      assert.throws(() => renderer.render(engine), gpuError("device_lost"));
      await Promise.all([renderer.restore(), renderer.restore()]);
      assert.equal(Raw.opened.length, 2);
      assert.ok(renderer.render(engine));
    });

    await t.test("an engine of the CPU module is refused by name", async () => {
      initCpu(bytes("tria_wasm_bg.wasm"));
      const renderer = await GpuRenderer.create(new Canvas());
      assert.throws(() => renderer.render(new CpuEngine(4, 4)), /TriaEngine from @tria-rs\/web\/gpu/);
    });
  });
});
