// The GPU module without a GPU: loading, errors and the life cycle around a lost device.
// Real drawing needs a browser, see scripts/web-smoke.cjs.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { GpuRenderer, initTriaSync, rgb, TriaEngine, TriaGpuError, version } from "../src/gpu.ts";
import { initTriaSync as initCpu, TriaEngine as CpuEngine } from "../src/index.ts";
import { GpuRenderer as RawRenderer, wasm_memory } from "../wasm/tria_wasm_gpu.js";
import { fakePage, sceneTests } from "./shared.mjs";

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
    await assert.rejects(GpuRenderer.create(new Canvas(), { shadowMapSize: 2 ** 32 }), gpuError("invalid_options"));
    await assert.rejects(GpuRenderer.create(new Canvas(), { samples: 2 ** 32 + 4 }), gpuError("invalid_options"));
    await assert.rejects(GpuRenderer.create(new Canvas(), { glass: "clear" }), gpuError("invalid_options"));
    const oversized = new Canvas();
    oversized.width = 2 ** 32;
    await assert.rejects(GpuRenderer.create(oversized), gpuError("invalid_size"));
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

  await t.test("draws through a stand-in for WebGPU that takes every call", async (t) => {
    const limits = new Proxy({}, { get: (_, key) => (/^min/.test(String(key)) ? 256 : key === "then" ? undefined : 2 ** 28) });
    const order = [];
    let lose;
    /** An object with every WebGPU method. What the renderer reads back is listed here. */
    const stub = (name) => {
      const known = { limits, features: new Set(), label: "", size: 2 ** 20, width: 64, height: 64, mapState: "unmapped", then: undefined };
      known.popErrorScope = known.mapAsync = async () => null;
      known.getMappedRange = (_, size) => new ArrayBuffer(size);
      known.configure = (config) => (known.config = config);
      known.getConfiguration = () => known.config;
      known.destroy = () => order.push(`destroy ${name}`);
      if (name === "device") {
        known.queue = stub("queue");
        known.lost = new Promise((resolve) => (lose = resolve));
      }
      return new Proxy(known, {
        get: (_, key) => (key in known || typeof key === "symbol" ? known[key] : () => stub(String(key))),
      });
    };
    const saved = Object.getOwnPropertyDescriptor(globalThis, "navigator");
    globalThis.GPUCanvasContext = class {};
    globalThis.GPUAdapter = class {
      features = new Set();
      limits = limits;
      info = {};
      async requestDevice() {
        order.push("device");
        return stub("device");
      }
    };
    const gpu = { requestAdapter: async () => new GPUAdapter(), getPreferredCanvasFormat: () => "bgra8unorm" };
    Object.defineProperty(globalThis, "navigator", { value: { gpu }, configurable: true });
    globalThis.Window = class {};
    globalThis.window = globalThis;
    try {
      const canvas = new Canvas();
      const context = Object.setPrototypeOf(stub("context"), GPUCanvasContext.prototype);
      canvas.getContext = (type) => {
        order.push(type);
        return type === "webgpu" ? context : null;
      };
      const engine = new TriaEngine(10, 10);
      engine.lights.setSun([0, 1, 0], [1, 1, 1]);
      engine.scene.addPrimitive("ball", "sphere", engine.materials.create());
      let restored;
      const back = new Promise((resolve) => (restored = resolve));
      const renderer = await GpuRenderer.create(canvas, { samples: 1, onRestored: () => restored() });
      assert.equal(renderer.backend, "webgpu");
      assert.equal(order[0], "device", "the device comes before the canvas context");
      assert.equal(order[1], "webgpu");
      const stats = renderer.render(engine);
      assert.equal(stats.instances, 1);
      assert.equal(stats.drawCalls, 1);
      assert.equal(stats.shadowDrawCalls, 0, "no light casts shadows");
      assert.deepEqual([engine.width, engine.height], [40, 30], "the engine takes the canvas size");

      // Own data reaches the device, and what is removed leaves it.
      const { geometries, lights, materials, models, scene, textures } = engine;
      const texture = textures.create({ width: 2, height: 2, data: new Uint8Array(16) });
      const material = materials.create({ texture, shadingModel: { toon: 3 }, anisotropy: 0.5 });
      const geometry = geometries.create({ positions: [0, 0, 0, 1, 0, 0, 0, 1, 0] });
      const triangle = scene.addMesh("triangle", geometry, material);
      const spot = { position: [0, 3, 0], direction: [0, -1, 0], color: [1, 1, 1], intensity: 1, range: 9, innerAngle: 0.1, outerAngle: 1 };
      const lamp = lights.addSpot({ ...spot, castShadow: true });
      lights.addRect({ position: [0, 3, 0] });
      const own = renderer.render(engine);
      assert.deepEqual([own.instances, own.residentMeshes], [2, stats.residentMeshes + 1]);
      assert.equal(own.residentTextures, stats.residentTextures + 1);
      assert.ok(own.shadowDrawCalls > stats.shadowDrawCalls, "the spot light has a shadow pass");
      const glb = readFileSync(new URL("../../../crates/tria-assets/fixtures/ribbon.glb", import.meta.url));
      const model = models.loadGlb(glb).play();
      engine.update(0.5);
      assert.equal(renderer.render(engine).instances, 3);
      model.remove();
      for (let i = 0; i < 20; i += 1) {
        geometries.update(geometry, { positions: [0, 0, i, 1, 0, 0, 0, 1, 0] });
        textures.update(texture, { width: 2, height: 2, data: new Uint8Array(16).fill(i) });
        const again = renderer.render(engine);
        assert.equal(again.residentMeshes, own.residentMeshes, "an update replaces its mesh");
        assert.equal(again.residentTextures, own.residentTextures, "and its texture");
      }
      scene.remove(triangle);
      geometries.remove(geometry);
      materials.remove(material);
      textures.remove(texture);
      for (const id of lights.ids()) lights.remove(id);
      assert.throws(() => lights.remove(lamp), /`lightId`/);
      renderer.render(engine);
      assert.deepEqual(renderer.render(engine), stats);

      renderer.resize(100, 50);
      assert.deepEqual([canvas.width, canvas.height], [100, 50]);
      assert.ok(renderer.render(engine));
      assert.equal(engine.width, 100);

      lose({ reason: "unknown", message: "driver reset" });
      await new Promise((resolve) => setImmediate(resolve));
      assert.equal(renderer.render(engine), null);
      assert.match(renderer.error.message, /driver reset/);
      await back;
      assert.ok(renderer.render(engine));
      const page = fakePage(t);
      let frames = 0;
      const loop = engine.animate(() => (frames += 1), { renderer });
      page.tick(0);
      assert.equal(frames, 1);
      const before = order.length;
      renderer.free();
      page.tick(16);
      assert.deepEqual([frames, loop.running], [1, false], "the loop ends with the renderer");
      assert.ok(order.slice(before).includes("destroy device"));
      engine.dispose();
    } finally {
      Object.defineProperty(globalThis, "navigator", saved);
      for (const name of ["window", "Window", "GPUAdapter", "GPUCanvasContext"]) delete globalThis[name];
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

    await t.test("one canvas has a single pending or live owner", async () => {
      const canvas = new Canvas();
      const createRaw = RawRenderer.create;
      let release;
      const gate = new Promise(resolve => { release = resolve; });
      RawRenderer.create = async (...args) => {
        RawRenderer.create = createRaw;
        await gate;
        return createRaw(...args);
      };
      const first = GpuRenderer.create(canvas);
      await assert.rejects(GpuRenderer.create(canvas), gpuError("canvas_in_use"));
      release();
      const a = await first;
      await assert.rejects(GpuRenderer.create(canvas, { backend: "webgl2" }), gpuError("canvas_in_use"));
      assert.equal(Raw.opened.length, 1);
      a.free();
      // An old owner's repeated free and rejected restore must not unreserve B's canvas.
      const b = await GpuRenderer.create(canvas);
      a.free();
      await assert.rejects(a.restore(), gpuError("freed"));
      await assert.rejects(GpuRenderer.create(canvas), gpuError("canvas_in_use"));
      b.free();
      Raw.fail = Object.assign(new Error("not available"), { code: "adapter_unavailable" });
      await assert.rejects(GpuRenderer.create(canvas, { backend: "webgpu" }), gpuError("adapter_unavailable"));
      Raw.fail = null;
      (await GpuRenderer.create(canvas)).free();
    });

    await t.test("sizes that wrap to smaller wasm u32 values are rejected", async () => {
      const renderer = await GpuRenderer.create(new Canvas());
      const raw = Raw.opened.at(-1);
      const before = raw.size;
      for (const size of [2 ** 32, 2 ** 32 + 64, Number.MAX_SAFE_INTEGER]) {
        assert.throws(() => renderer.resize(size, 30), gpuError("invalid_size"));
        assert.throws(() => renderer.resize(40, size), gpuError("invalid_size"));
      }
      assert.equal(raw.size, before);
      assert.deepEqual([renderer.width, renderer.height], [40, 30]);
      renderer.free();
    });

    await t.test("canceled WebGL2 restore holds ownership until it drains", async () => {
      const canvas = new Canvas();
      const a = await GpuRenderer.create(canvas, { backend: "webgl2", autoRestore: false });
      const createRaw = RawRenderer.create;
      let release;
      const gate = new Promise(resolve => { release = resolve; });
      RawRenderer.create = async (...args) => {
        RawRenderer.create = createRaw;
        await gate;
        return createRaw(...args);
      };
      canvas.dispatchEvent(new Event("webglcontextlost", { cancelable: true }));
      const pending = a.restore();
      a.free();
      await assert.rejects(GpuRenderer.create(canvas, { backend: "webgl2" }), gpuError("canvas_in_use"));
      release();
      await assert.rejects(pending, gpuError("freed"));
      const b = await GpuRenderer.create(canvas, { backend: "webgl2" });
      a.free();
      await assert.rejects(a.restore(), gpuError("freed"));
      await assert.rejects(GpuRenderer.create(canvas, { backend: "webgl2" }), gpuError("canvas_in_use"));
      b.free();
    });

    await t.test("a late WebGPU restore cannot rebind a freed canvas", async () => {
      const createRaw = RawRenderer.create;
      const canvas = new Canvas();
      const engine = new TriaEngine(4, 4);
      const a = await GpuRenderer.create(canvas);
      let release;
      const gate = new Promise((resolve) => { release = resolve; });
      let bound = Raw.opened[0];
      RawRenderer.create = async (canvas, backend, width, height) => {
        RawRenderer.create = createRaw;
        await gate;
        const raw = await createRaw(canvas, backend, width, height);
        // Presenter configures the canvas for every non-zero initial size or resize.
        if (width && height) bound = raw;
        const resize = raw.resize.bind(raw);
        raw.resize = (w, h) => { if (w && h) bound = raw; resize(w, h); };
        return raw;
      };
      Raw.opened[0].next = lost();
      assert.equal(a.render(engine), null);
      const pending = a.restore();
      a.free();
      const b = await GpuRenderer.create(canvas);
      const current = Raw.opened.at(-1);
      bound = current;
      release();
      await assert.rejects(pending, gpuError("freed"));
      assert.equal(bound, current, "pending A must never configure B's live canvas");
      assert.equal(Raw.opened.at(-1).freed, true, "late device was released");
      assert.ok(b.render(engine));
      a.free();
      await assert.rejects(GpuRenderer.create(canvas), gpuError("canvas_in_use"));
      b.free();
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

    await t.test("a page that hears of a loss finds the WebGL2 context as it is without frames", async () => {
      const canvas = new Canvas(), blits = [], nothing = () => {};
      const gl = canvas.contexts.webgl2 = {
        FRAMEBUFFER: 1, DRAW_FRAMEBUFFER: 2, READ_FRAMEBUFFER: 3, isContextLost: () => canvas.lost, bindFramebuffer: nothing,
        framebufferTexture2D: nothing, drawBuffers: nothing, deleteTexture: nothing, getFramebufferAttachmentParameter: () => "a picture",
        blitFramebuffer: (...a) => blits.push(a.slice(0, 4)),
      };
      const own = () => {
        gl.bindFramebuffer(3, "of the page");
        gl.bindFramebuffer(2, null);
        gl.blitFramebuffer(0, 1, 2, 3, 0, 0, 2, 2, 1, 2);
      };
      const engine = new TriaEngine(4, 4), renderer = await GpuRenderer.create(canvas, { backend: "webgl2", autoRestore: false, onLost: own });
      Raw.opened[0].next = lost();
      assert.throws(() => renderer.render(engine), gpuError("device_lost"));
      own();
      assert.deepEqual(blits, [[0, 1, 2, 3], [0, 1, 2, 3]], "not turned over");
      renderer.free();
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

sceneTests("GPU module", () => ({ TriaEngine, rgb, memory: wasm_memory }));
