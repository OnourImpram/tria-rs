// R51 existing opt-in transport contract: a genuine shared AbortSignal may
// have an earlier application listener that stops event propagation.
// Finite local Response/decoder doubles; actual native CPU rendering and
// glTF import, not a physical GPU/browser/decoder or external network test.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const RED = [255, 0, 0, 255], BLUE = [0, 0, 255, 255];
const url = "https://r51-shared-abort.invalid/pixel.png";
const data = Uint8Array.of(1, 2, 3, 4, 5, 6);
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const turn = () => new Promise(resolve => setImmediate(resolve));
const modes = ["live", "ordinary-abort", "shared-abort"];
const marker = row => console.log("R51_SHARED_ABORT " + JSON.stringify(row));
const settle = work => work.then(value => ({ ok: true, value }),
  error => ({ ok: false, name: error?.name, message: String(error?.message ?? error) }));

function caller(mode) {
  const controller = new AbortController();
  let priorEvents = 0, laterEvents = 0;
  // A genuine application listener existing before SDK registration.
  if (mode === "shared-abort") controller.signal.addEventListener("abort", event => {
    priorEvents++;
    event.stopImmediatePropagation();
  });
  controller.signal.addEventListener("abort", () => { laterEvents++; });
  return {
    controller, signal: controller.signal,
    abort() { controller.abort(); },
    verify() {
      assert.equal(controller.signal.aborted, mode !== "live");
      assert.equal(priorEvents, mode === "shared-abort" ? 1 : 0);
      assert.equal(laterEvents, mode === "ordinary-abort" ? 1 : 0);
      return { callerAborted: controller.signal.aborted, priorEvents, laterEvents };
    },
  };
}
function replaceGlobal(t, name, value) {
  const original = Object.getOwnPropertyDescriptor(globalThis, name);
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
  t.after(() => original ? Object.defineProperty(globalThis, name, original) : delete globalThis[name]);
}
function fixture(t, Engine) {
  const e = new Engine(65, 65);
  t.after(() => e.dispose());
  e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0], fovY: .9 });
  e.setClearColor([0, 0, 0, 1]);
  e.postProcess.set({ toneMap: "linear" });
  const prior = e.textures.create({ width: 1, height: 1, data: Uint8Array.of(...RED) }, { filter: "nearest" });
  const material = e.materials.create({ unlit: true, texture: prior });
  const geom = e.geometries.create({ positions: [-.6,-.5,0, .6,-.5,0, 0,.6,0], uvs: [0,0, 1,0, .5,1] });
  const node = e.scene.addMesh("prior red", geom, material, { position: [0, 0, -.5] });
  const snapshot = (color = RED, selected = node) => {
    const rgba = Buffer.from(e.renderCpu());
    assert.deepEqual([...rgba.subarray((32*65+32)*4, (32*65+33)*4)], color);
    assert.equal(e.pickPixel(32, 32)?.nodeId, selected);
    assert.equal(e.pickPixel(0, 0), null);
    assert.deepEqual(e.scene.getMaterials(node), [material]);
    assert.deepEqual(e.textures.size(prior), [1, 1]);
    return { rgba: sha(rgba), scene: e.exportSceneJson(), nodes: e.scene.ids(), material: e.materials.get(material) };
  };
  const before = snapshot();
  const unchanged = () => assert.deepEqual(snapshot(), before, "prior real CPU scene must remain unchanged");
  return {
    e, prior, material, before, snapshot, unchanged,
    showTexture(id) {
      assert.deepEqual(e.textures.size(id), [1, 1]);
      e.materials.update(material, { texture: id });
      const blue = snapshot(BLUE).rgba;
      assert.notEqual(blue, before.rgba);
      e.materials.update(material, { texture: prior });
      e.textures.remove(id);
      unchanged();
      return blue;
    },
  };
}

for (const [entry, Engine, Raw] of [["CPU", Base, BaseRaw], ["GPU-capable CPU", Asset, AssetRaw]]) {
  for (const mode of modes) {
    test(entry + ": R51 texture " + mode, async t => {
      const f = fixture(t, Engine), c = caller(mode);
      let reads = 0, cancelled = false, finished = false, decodes = 0, closes = 0, uploads = 0, fetches = 0;
      let internal;
      const original = Raw.prototype.create_texture_with_filter;
      assert.equal(typeof original, "function");
      t.mock.method(Raw.prototype, "create_texture_with_filter", function (...args) {
        uploads++;
        return Reflect.apply(original, this, args);
      });
      replaceGlobal(t, "fetch", async (input, init) => {
        assert.equal(String(input), url);
        fetches++;
        internal = init?.signal;
        assert.ok(internal instanceof AbortSignal);
        assert.notEqual(internal, c.signal, "SDK fetch must own its internal signal");
        assert.equal(internal.aborted, false);
        return new Response(new ReadableStream({
          async pull(stream) {
            await turn();
            if (finished) return;
            const at = reads++ * 2;
            stream.enqueue(data.slice(at, at + 2));
            if (reads === 1 && mode !== "live") c.abort();
            if (reads === 3 && !finished) { finished = true; stream.close(); }
          },
          cancel() { assert.equal(cancelled, false); cancelled = true; finished = true; },
        }, { highWaterMark: 0 }), { status: 200 });
      });
      replaceGlobal(t, "createImageBitmap", async (blob, options) => {
        decodes++;
        assert.deepEqual(new Uint8Array(await blob.arrayBuffer()), data);
        assert.deepEqual(options, { premultiplyAlpha: "none", colorSpaceConversion: "none" });
        return { width: 1, height: 1, data: Uint8ClampedArray.of(...BLUE),
          close() { closes++; assert.equal(closes, 1); } };
      });
      const result = await settle(f.e.textures.load(url, { filter: "nearest" }, { signal: c.signal }));
      const observedCaller = c.verify();
      assert.equal(fetches, 1);
      assert.equal(finished, true);
      const blue = result.ok ? f.showTexture(result.value) : null;
      f.unchanged();
      const uploadsAtSettlement = uploads;
      const next = f.e.textures.create({ width: 1, height: 1, data: Uint8Array.of(...RED) });
      f.e.textures.remove(next);
      f.unchanged();
      marker({ entry, lane: "texture", mode, ...observedCaller, internalAborted: internal.aborted,
        reads, cancelled, decodes, closes, uploads: uploadsAtSettlement, nextDelta: next - f.prior,
        result: result.ok ? "resolved" : result.name, blue, prior: f.before.rgba, unchanged: true });
      if (mode === "live") {
        assert.equal(result.ok, true);
        assert.deepEqual([internal.aborted, reads, cancelled, decodes, closes, uploadsAtSettlement, next - f.prior],
          [false, 3, false, 1, 1, 1, 2]);
      } else {
        assert.equal(result.ok, false, "genuinely aborted shared signal must not upload");
        assert.equal(result.name, "AbortError");
        assert.deepEqual([internal.aborted, reads, cancelled, decodes, closes, uploadsAtSettlement, next - f.prior],
          [true, 1, true, 0, 0, 0, 1]);
      }
    });
  }
}

const position = Buffer.alloc(36);
[-.6,-.5,0, .6,-.5,0, 0,.6,0].forEach((v,i) => position.writeFloatLE(v, i*4));
const document = {
  asset: { version: "2.0" }, extensionsUsed: ["KHR_materials_unlit"],
  buffers: [{ uri: "position.bin", byteLength: position.length }],
  bufferViews: [{ buffer: 0, byteLength: position.length, target: 34962 }],
  accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: "VEC3", min: [-.6,-.5,0], max: [.6,.6,0] }],
  materials: [{ doubleSided: true, extensions: { KHR_materials_unlit: {} },
    pbrMetallicRoughness: { baseColorFactor: [0,0,1,1], metallicFactor: 0 } }],
  meshes: [{ primitives: [{ attributes: { POSITION: 0 }, material: 0 }] }],
  nodes: [{ name: "blue triangle", mesh: 0 }], scenes: [{ nodes: [0] }], scene: 0,
};
for (const mode of modes) {
  test("asset-enabled CPU: R51 model resolver " + mode, async t => {
    const f = fixture(t, Asset), c = caller(mode), calls = [], phases = [];
    let started, release, completed = false;
    const entered = new Promise(resolve => { started = resolve; });
    const pending = new Promise(resolve => { release = resolve; });
    const operation = settle(f.e.models.loadGltf(document, (...args) => {
      calls.push(args); started(); return pending;
    }, { name: "blue model" }, {
      signal: c.signal, concurrency: 1, onProgress: progress => phases.push(progress.phase),
    })).then(result => { completed = true; return result; });
    await entered;
    f.unchanged();
    if (mode !== "live") c.abort();
    // Drain promise/microtask reactions before releasing the finite resolver.
    // This is a causal ordering witness, not a wall-clock performance claim.
    await turn();
    await turn();
    const settledBeforeBytes = completed;
    release(Uint8Array.from(position));
    const result = await operation;
    await turn();
    assert.deepEqual(calls, [["position.bin"]]);
    const observedCaller = c.verify();
    let blue = null;
    if (result.ok) {
      const model = result.value;
      assert.equal(f.e.scene.getName(model.root), "blue model");
      const triangle = model.find("blue triangle");
      assert.ok(triangle !== undefined && triangle !== model.root);
      const bounds = f.e.scene.worldBounds(model.root);
      assert.ok(bounds && Math.abs(bounds.size[0] - 1.2) < 1e-5 && Math.abs(bounds.size[1] - 1.1) < 1e-5);
      blue = f.snapshot(BLUE, triangle).rgba;
      assert.notEqual(blue, f.before.rgba);
      model.remove();
    }
    f.unchanged();
    marker({ entry: "GPU-capable CPU", lane: "model", mode, ...observedCaller,
      settledBeforeBytes, calls, importProgress: phases.includes("import"), phases,
      result: result.ok ? "resolved" : result.name, blue, prior: f.before.rgba, unchanged: true });
    if (mode === "live") {
      assert.equal(result.ok, true);
      assert.equal(settledBeforeBytes, false);
      assert.equal(phases.includes("import"), true);
    } else {
      assert.equal(result.ok, false, "genuinely aborted shared signal must not adopt a model");
      assert.equal(result.name, "AbortError");
      assert.equal(settledBeforeBytes, true, "cancel without waiting for caller-owned I/O");
      assert.equal(phases.includes("import"), false);
    }
  });
}
