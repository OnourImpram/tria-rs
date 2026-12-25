// R32 fresh-binding and low-level GLB contract. All assets are tiny and
// authored here. No external network, GPU device, or native filesystem use.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { initTriaSync as initCpu } from "@tria-rs/web";
import { initTriaSync as initGpu, TriaEngine } from "@tria-rs/web/gpu";
import { TriaEngine as RawCpu } from "@tria-rs/web/wasm/tria_wasm.js";
import { TriaEngine as RawGpu } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

const originalFetch = globalThis.fetch;
const uri = "./Side%20Car.bin";
before(() => {
  initCpu(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  initGpu(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
  globalThis.fetch = () => { throw Error("unexpected R32 fixture fetch"); };
});
after(() => { globalThis.fetch = originalFetch; });

function glb(doc, bin = null) {
  const payload = Buffer.from(JSON.stringify(doc));
  const json = Buffer.concat([payload, Buffer.alloc((4 - payload.length % 4) % 4, 32)]);
  const bytes = Buffer.alloc(20 + json.length + (bin === null ? 0 : 8 + bin.length));
  bytes.write("glTF", 0);
  bytes.writeUInt32LE(2, 4);
  bytes.writeUInt32LE(bytes.length, 8);
  bytes.writeUInt32LE(json.length, 12);
  bytes.write("JSON", 16);
  json.copy(bytes, 20);
  if (bin !== null) {
    assert.equal(bin.length % 4, 0);
    bytes.writeUInt32LE(bin.length, 20 + json.length);
    bytes.write("BIN\0", 24 + json.length);
    bin.copy(bytes, 28 + json.length);
  }
  return bytes;
}

test("R32 GLB raw entry points are assets-only and retain native magic and sidecar checks", () => {
  assert.equal(typeof RawCpu.prototype.glb_dependency_names, "undefined");
  assert.equal(typeof RawCpu.prototype.load_glb_with, "undefined");
  assert.equal(typeof RawGpu.prototype.glb_dependency_names, "function");
  assert.equal(typeof RawGpu.prototype.load_glb_with, "function");
  const raw = new RawGpu(32, 32);
  const doc = { asset: { version: "2.0" },
    buffers: [{ byteLength: 1 }, { uri, byteLength: 4 }],
    nodes: [{ name: "fixture" }], scenes: [{ nodes: [0] }], scene: 0 };
  const valid = glb(doc, Buffer.of(9, 0, 0, 0));
  const malformed = glb(doc, Buffer.of(9, 0, 0, 1));
  const json = Buffer.from(JSON.stringify(doc));
  const calls = [];
  class Files extends Map {
    get(name) { calls.push(name); return super.get(name); }
  }
  const resources = new Files([[uri, Uint8Array.of(1, 2, 3, 4)]]);
  try {
    const initial = raw.export_scene_json();
    assert.deepEqual(raw.glb_dependency_names(valid), [uri]);
    assert.equal(raw.export_scene_json(), initial);
    const oversize = glb({ ...doc, buffers: [...doc.buffers.slice(0, 1),
      { uri, byteLength: 128 * 1024 * 1024 }] }, Buffer.of(9, 0, 0, 0));
    for (const [bytes, pattern] of [
      [json, /GLB magic/i],
      [malformed, /GLB buffer index, length or padding/i],
      // Tiny input declares the full external budget plus one embedded byte.
      [oversize, /external buffer bytes/i],
    ]) {
      assert.throws(() => raw.glb_dependency_names(bytes), pattern);
      assert.throws(() => raw.load_glb_with(bytes, resources, "invalid", true), pattern);
      assert.deepEqual(calls, []);
      assert.equal(raw.export_scene_json(), initial);
    }
    assert.throws(() => raw.load_glb(valid, "standalone", true), /missing resource.*Side%20Car\.bin/i);
    assert.throws(() => raw.load_glb_with(valid, new Map(), "missing", true),
      /missing resource.*Side%20Car\.bin/i);
    assert.equal(raw.export_scene_json(), initial);
    const model = raw.load_glb_with(valid, resources, "raw-mixed", true);
    assert.deepEqual(calls, [uri]);
    assert.equal(raw.node_name(raw.model_root(model)), "raw-mixed");
    assert.notEqual(raw.export_scene_json(), initial);
  } finally { raw.free(); }
});

test("R32 URL preflight keeps no-sidecar GLB progress and accepts external-only GLB without BIN", async () => {
  const source = "https://glb-abi.invalid/original.glb";
  const dependency = new URL(uri, source).href;
  const doc = { asset: { version: "2.0" }, nodes: [{ name: "fixture" }],
    scenes: [{ nodes: [0] }], scene: 0 };
  const standalone = glb(doc);
  const external = glb({ ...doc, buffers: [{ uri, byteLength: 4 }] });
  const e = new TriaEngine(32, 32);
  try {
    for (const [data, expected] of [[standalone, [source]], [external, [source, dependency]]]) {
      const calls = [], progress = [];
      globalThis.fetch = async input => {
        const url = String(input);
        calls.push(url);
        // A genuine Response has an empty final URL without an actual network.
        if (url === source) return new Response(data);
        if (url === dependency && data === external) return new Response(Uint8Array.of(1, 2, 3, 4));
        throw Error("unexpected R32 fixture URL: " + url);
      };
      const model = await e.models.load(source, {}, {
        maxSourceBytes: data.length, maxDependencyBytes: data === external ? 4 : 0,
        maxResources: data === external ? 1 : 0, onProgress: p => progress.push(p),
      });
      assert.deepEqual(calls, expected);
      assert.equal(e.scene.getName(model.root), "original.glb");
      assert.ok(model.find("fixture") !== undefined);
      assert.equal(progress.at(-1).phase, "import");
      assert.equal(progress.at(-1).sourceBytes, data.length);
      assert.equal(progress.at(-1).dependencyBytes, data === external ? 4 : 0);
      assert.equal(progress.some(p => p.phase === "dependencies"), data === external);
      model.remove();
    }
    const before = e.exportSceneJson();
    const bad = glb({ ...doc, buffers: [{ byteLength: 1 }, { uri, byteLength: 128 * 1024 * 1024 }] },
      Buffer.of(9, 0, 0, 0));
    const calls = [];
    globalThis.fetch = async input => {
      calls.push(String(input));
      assert.equal(String(input), source, "native GLB preflight must precede sidecar requests");
      return new Response(bad);
    };
    await assert.rejects(e.models.load(source), /external buffer bytes/i);
    assert.deepEqual(calls, [source]);
    assert.equal(e.exportSceneJson(), before);
  } finally {
    globalThis.fetch = () => { throw Error("unexpected R32 fixture fetch"); };
    e.dispose();
  }
});
