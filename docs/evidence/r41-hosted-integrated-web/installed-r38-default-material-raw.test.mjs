// Asset-enabled raw WASM CPU-only material-factor admission witness.
// The fixture is the same independently authored triangle as the native test.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase } from "@tria-rs/web";
import { initTriaSync as initAsset } from "@tria-rs/web/gpu";
import { TriaEngine as RawBase } from "@tria-rs/web/wasm";
import { TriaEngine as RawAsset } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

const GEOMETRY = [
  -.75, -.75, .25, .75, -.75, .25, 0, .75, .25,
  0, 0, 1, 0, 0, 1, 0, 0, 1
];
const wire = Buffer.alloc(GEOMETRY.length * 4);
GEOMETRY.forEach((v, i) => wire.writeFloatLE(v, i * 4));
const expected = [1, 1];
const nativeLike = [0, Math.fround(.55)];
const custom = [.25, .75];

function document(kind, external) {
  const doc = {
    asset: { version: "2.0" },
    buffers: [{ ...(external ? { uri: "mesh.bin" } : {}), byteLength: 72 }],
    bufferViews: [
      { buffer: 0, byteOffset: 0, byteLength: 36, target: 34962 },
      { buffer: 0, byteOffset: 36, byteLength: 36, target: 34962 }
    ],
    accessors: [
      { bufferView: 0, componentType: 5126, count: 3, type: "VEC3",
        min: [-.75, -.75, .25], max: [.75, .75, .25] },
      { bufferView: 1, componentType: 5126, count: 3, type: "VEC3" }
    ],
    meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1 },
      ...(kind === "omitted" ? {} : { material: 0 }) }] }],
    nodes: [{ mesh: 0, name: "DefaultTriangle" }],
    scenes: [{ nodes: [0] }], scene: 0
  };
  if (kind !== "omitted") {
    const m = kind === "empty" ? {} : {
      pbrMetallicRoughness: {
        metallicFactor: kind === "one" ? 1 : kind === "native-like" ? 0 : .25,
        roughnessFactor: kind === "one" ? 1 : kind === "native-like" ? .55 : .75
      }
    };
    doc.materials = [m];
  }
  return doc;
}
function glb(kind) {
  const raw = Buffer.from(JSON.stringify(document(kind, false)));
  const json = Buffer.concat([raw, Buffer.alloc((4 - raw.length % 4) % 4, 32)]);
  const bytes = Buffer.alloc(28 + json.length + wire.length);
  bytes.write("glTF", 0);
  bytes.writeUInt32LE(2, 4);
  bytes.writeUInt32LE(bytes.length, 8);
  bytes.writeUInt32LE(json.length, 12);
  bytes.write("JSON", 16);
  json.copy(bytes, 20);
  bytes.writeUInt32LE(wire.length, 20 + json.length);
  bytes.write("BIN\0", 24 + json.length);
  wire.copy(bytes, 28 + json.length);
  return bytes;
}

before(() => {
  initBase(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  initAsset(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
});

function factors(kind, route) {
  const e = new RawAsset(64, 64);
  try {
    e.set_camera(0, 0, 4, 0, 0, 0, .9, .1, 100);
    let model;
    const calls = [];
    if (route === "JSON") {
      class Files extends Map {
        get(uri) { calls.push(uri); return super.get(uri); }
      }
      const json = JSON.stringify(document(kind, true));
      assert.deepEqual(e.gltf_dependency_names(json), ["mesh.bin"]);
      const files = new Files([["mesh.bin", Uint8Array.from(wire)]]);
      model = e.load_gltf(json, files, kind, false);
      assert.deepEqual(calls, ["mesh.bin"]);
    } else {
      const bytes = glb(kind);
      assert.deepEqual(e.glb_dependency_names(bytes), []);
      model = e.load_glb(bytes, kind, false);
    }
    const nodes = [...e.find_nodes("DefaultTriangle", e.model_root(model))];
    assert.equal(nodes.length, 1);
    const node = nodes[0];
    const geometries = [...e.node_geometries(node)];
    assert.equal(geometries.length, 1);
    assert.deepEqual([...e.geometry_info(geometries[0]).slice(0, 2)], [3, 3]);
    const materials = [...e.node_materials(node)];
    assert.equal(materials.length, 1);
    assert.equal(e.pick_ndc(0, 0)[0], node, "actual imported triangle pick");
    assert.equal(e.render_cpu().length, 4 * 64 * 64);
    return [...e.material_values(materials[0], "metallic,roughness")];
  } finally {
    e.free();
  }
}

test("R38 base CPU raw entry still has no asset-model ABI", () => {
  for (const name of ["load_gltf", "load_glb", "gltf_dependency_names", "glb_dependency_names"]) {
    assert.equal(typeof RawBase.prototype[name], "undefined");
    assert.equal(typeof RawAsset.prototype[name], "function");
  }
  const e = new RawBase(4, 4);
  try { assert.equal(e.render_cpu().length, 64); } finally { e.free(); }
});

test("R38 raw asset entry explicit empty and nondefault material controls", () => {
  for (const route of ["JSON", "GLB"]) {
    for (const [kind, want] of [["empty", expected], ["one", expected],
      ["native-like", nativeLike], ["custom", custom]]) {
      assert.deepEqual(factors(kind, route), want, `${route} explicit ${kind} factors`);
    }
  }
});

for (const route of ["JSON", "GLB"]) {
  test(`R38 raw asset entry ${route} omitted material matches explicit empty`, () => {
    const actual = factors("omitted", route);
    const reference = factors("empty", route);
    assert.deepEqual(reference, expected);
    console.log("R38 raw default material witness " + JSON.stringify({ route, actual, reference }));
    assert.deepEqual(actual, reference, `R38 ${route} omitted material used native defaults`);
  });
}
