// Run at the repository root only after binding both freshly built modules.
// No GPU renderer, browser, network, provider asset or new production code.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { initTriaSync as initBase } from "./packages/tria-web/src/index.ts";
import { initTriaSync as initAsset } from "./packages/tria-web/src/gpu.ts";
import { TriaEngine as RawBase } from "./packages/tria-web/wasm/tria_wasm.js";
import { TriaEngine as RawAsset } from "./packages/tria-web/wasm/tria_wasm_gpu.js";

const OMITTED = '{"asset":{"version":"2.0"},"buffers":[{"uri":"mesh.bin","byteLength":108}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":36}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[0,1,0]}],"meshes":[{"name":"Lift","weights":[0.25],"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"targets":[{"POSITION":2}]}]}],"nodes":[{"name":"Lift","mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}';
const wire = Buffer.from("AAAAvwAAAL8AAAAAAAAAPwAAAL8AAAAAAAAAAAAAAD8AAAAAAAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgD8AAAAA", "base64");
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
assert.equal(wire.length, 108);
assert.equal(digest(wire), "441c8d84e30e71afdd4b1e7b606494c49166445694e997e793562058def54959");
assert.equal(digest(Buffer.from(OMITTED)), "d76e50811860b2b861392360c7d61b70eb74c8208b6989185802d99148d8b852");
initBase(readFileSync("./packages/tria-web/wasm/tria_wasm_bg.wasm"));
initAsset(readFileSync("./packages/tria-web/wasm/tria_wasm_gpu_bg.wasm"));
for (const entry of ["gltf_dependency_names", "glb_dependency_names", "load_gltf", "load_glb"]) {
  assert.equal(typeof RawBase.prototype[entry], "undefined", "base assets ABI unchanged");
  assert.equal(typeof RawAsset.prototype[entry], "function");
}
const base = new RawBase(4, 4);
try { assert.equal(base.render_cpu().length, 64); }
finally { base.free(); }

const forms = [
  ["omitted", undefined],
  ["named-object", { arbitrary: { tags: ["x", false] }, targetNames: ["Raise λ"] }],
  ["null", null],
  ["string", "asset metadata"],
  ["boolean", true],
  ["integer", 7],
  ["heterogeneous-array", [123, { source: "metadata" }]],
  ["positional-looking-array", [["unrelated metadata"]]],
];
const document = extra => {
  const doc = JSON.parse(OMITTED);
  if (extra !== undefined) doc.meshes[0].extras = extra;
  return doc;
};
function glb(doc) {
  // Only the buffer location changes; the 108-byte geometry is the same.
  delete doc.buffers[0].uri;
  const payload = Buffer.from(JSON.stringify(doc));
  const json = Buffer.concat([payload, Buffer.alloc((4 - payload.length % 4) % 4, 32)]);
  const out = Buffer.alloc(28 + json.length + wire.length);
  out.write("glTF", 0);
  out.writeUInt32LE(2, 4);
  out.writeUInt32LE(out.length, 8);
  out.writeUInt32LE(json.length, 12);
  out.write("JSON", 16);
  json.copy(out, 20);
  out.writeUInt32LE(wire.length, 20 + json.length);
  out.write("BIN\0", 24 + json.length);
  wire.copy(out, 28 + json.length);
  return out;
}
function engine() {
  const e = new RawAsset(64, 64);
  e.set_camera(0, 0, 4, 0, 0, 0, 0.9, 0.1, 100);
  e.set_clear_color(0, 0, 0, 1);
  return e;
}
function files(calls) {
  class Files extends Map {
    get(uri) { calls.push(uri); return super.get(uri); }
  }
  return new Files([["mesh.bin", Uint8Array.from(wire)]]);
}
const reports = [];
let reference = null;
function witness(e, model, label, route, dependencies, calls) {
  const root = e.model_root(model);
  const nodes = [...e.find_nodes("Lift", root)];
  assert.equal(nodes.length, 1);
  const node = nodes[0];
  const geometries = [...e.node_geometries(node)];
  assert.equal(geometries.length, 1);
  assert.deepEqual([...e.geometry_info(geometries[0]).slice(0, 2)], [3, 3]);
  const materials = [...e.node_materials(node)];
  assert.equal(materials.length, 1);
  // A controlled unlit red material is applied identically after import, so
  // the witness is geometry and raw admission, not an implicit PBR judgment.
  e.set_material(materials[0], "unlit,baseColor", Float64Array.of(1, 1, 0, 0, 1));
  const pixels = e.render_cpu();
  assert.equal(pixels.length, 64 * 64 * 4);
  const center = [...pixels.subarray(4 * (32 * 64 + 32), 4 * (32 * 64 + 33))];
  assert.deepEqual(center, [255, 0, 0, 255]);
  const hit = e.pick_ndc(0, 0);
  assert.equal(hit[0], node, "actual triangle pick");
  const hash = digest(pixels);
  if (reference === null) reference = hash;
  assert.equal(hash, reference, "metadata must not alter the controlled CPU frame");
  reports.push({ label, route, dependencies, calls, vertices: 3, indices: 3, pick: true, center, sha256: hash });
}
const originalFetch = globalThis.fetch;
globalThis.fetch = () => { throw Error("unexpected external fetch"); };
try {
  for (const [label, extra] of forms) {
    for (const route of ["external-json", "embedded-glb"]) {
      const e = engine();
      try {
        if (route === "external-json") {
          const json = JSON.stringify(document(extra));
          const calls = [];
          const deps = e.gltf_dependency_names(json);
          assert.deepEqual(deps, ["mesh.bin"]);
          assert.deepEqual(calls, []);
          const model = e.load_gltf(json, files(calls), label, false);
          assert.deepEqual(calls, ["mesh.bin"]);
          witness(e, model, label, route, deps, calls);
        } else {
          const bytes = glb(document(extra));
          const deps = e.glb_dependency_names(bytes);
          assert.deepEqual(deps, []);
          const model = e.load_glb(bytes, label, false);
          witness(e, model, label, route, deps, []);
        }
      } finally { e.free(); }
    }
  }
  const e = engine();
  try {
    const calls = [];
    const valid = JSON.stringify(document(undefined));
    const model = e.load_gltf(valid, files(calls), "prior", false);
    assert.deepEqual(calls, ["mesh.bin"]);
    const node = e.find_nodes("Lift", e.model_root(model))[0];
    e.set_material(e.node_materials(node)[0], "unlit,baseColor", Float64Array.of(1, 1, 0, 0, 1));
    const before = digest(e.render_cpu());
    const prior = [...e.find_nodes()];
    const deep = document(undefined);
    deep.meshes[0].extras = Array.from({ length: 70 }).reduce(x => [x], null);
    const over = document(undefined);
    over.buffers[0].byteLength = 128 * 1024 * 1024 + 1;
    for (const [label, doc, error] of [
      ["old malformed targetNames", document({ targetNames: 7 }), /decoding failed:/],
      ["metadata depth", deep, /asset limit exceeded: JSON depth/],
      ["declared external budget", over, /asset limit exceeded: external buffer bytes/],
    ]) {
      const json = JSON.stringify(doc);
      const denied = [];
      assert.throws(() => e.gltf_dependency_names(json), error);
      assert.throws(() => e.load_gltf(json, files(denied), "rejected", false), error);
      assert.deepEqual(denied, [], label);
      assert.deepEqual([...e.find_nodes()], prior, label);
      assert.equal(digest(e.render_cpu()), before, label);
    }
  } finally { e.free(); }
} finally { globalThis.fetch = originalFetch; }
assert.equal(reports.length, 16);
console.log(JSON.stringify({
  scope: "fresh asset-enabled raw WASM CPU geometry/admission, no GPU device; native tests verify exact morph names (raw has no name readback)",
  baseAbsence: true,
  frameSha256: reference,
  positiveRows: reports,
  rejectedWithoutResolveOrSceneChange: ["old malformed targetNames", "metadata depth", "declared external budget"]
}, null, 2));
