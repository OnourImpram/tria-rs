// URL-based glTF import must follow the document's final retrieval URI
// for relative sidecars. Loopback only; no internet, browser, or GPU needed.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { after, before, test } from "node:test";
import { initTriaSync, TriaEngine } from "../src/gpu.ts";

const blue = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYPj/HwADAgH/5ncLrgAAAABJRU5ErkJggg==", "base64");
const red = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg==", "base64");
function mesh(halfWidth) {
  const data = [-halfWidth, -0.5, 0, halfWidth, -0.5, 0, 0, 0.5, 0,
    0, 0, 1, 0, 0, 1, 0, 0, 1,
    0, 0, 1, 0, 0.5, 1];
  const out = Buffer.alloc(data.length * 4);
  data.forEach((v, i) => out.writeFloatLE(v, i * 4));
  return out;
}
const current = mesh(0.5);
const stale = mesh(1);
const document = {
  asset: { version: "2.0" },
  extensionsUsed: ["KHR_materials_unlit"],
  buffers: [{ uri: "mesh.bin", byteLength: current.length }],
  bufferViews: [
    { buffer: 0, byteOffset: 0, byteLength: 36, target: 34962 },
    { buffer: 0, byteOffset: 36, byteLength: 36, target: 34962 },
    { buffer: 0, byteOffset: 72, byteLength: 24, target: 34962 },
  ],
  accessors: [
    { bufferView: 0, componentType: 5126, count: 3, type: "VEC3", min: [-0.5, -0.5, 0], max: [0.5, 0.5, 0] },
    { bufferView: 1, componentType: 5126, count: 3, type: "VEC3" },
    { bufferView: 2, componentType: 5126, count: 3, type: "VEC2" },
  ],
  images: [{ uri: "pixel.png" }],
  textures: [{ source: 0 }],
  materials: [{ name: "paint", doubleSided: true, pbrMetallicRoughness: { baseColorTexture: { index: 0 }, metallicFactor: 0 }, extensions: { KHR_materials_unlit: {} } }],
  meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1, TEXCOORD_0: 2 }, material: 0 }] }],
  nodes: [{ name: "triangle", mesh: 0 }],
  scenes: [{ nodes: [0] }],
  scene: 0,
  // Arbitrary document metadata is not a transport URL.
  extras: { baseURI: "/stale/model.gltf", responseUrl: "/stale/model.gltf" },
};
const text = JSON.stringify(document);
function standaloneGlb() {
  const doc = structuredClone(document);
  const bin = Buffer.concat([current, blue]);
  doc.buffers = [{ byteLength: bin.length }];
  doc.bufferViews.push({ buffer: 0, byteOffset: current.length, byteLength: blue.length });
  doc.images = [{ bufferView: 3, mimeType: "image/png" }];
  const json = Buffer.from(JSON.stringify(doc));
  const padded = (b, fill) => Buffer.concat([b, Buffer.alloc((4 - b.length % 4) % 4, fill)]);
  const j = padded(json, 32);
  const b = padded(bin, 0);
  const out = Buffer.alloc(28 + j.length + b.length);
  out.write("glTF", 0);
  out.writeUInt32LE(2, 4);
  out.writeUInt32LE(out.length, 8);
  out.writeUInt32LE(j.length, 12);
  out.write("JSON", 16);
  j.copy(out, 20);
  out.writeUInt32LE(b.length, 20 + j.length);
  out.write("BIN\0", 24 + j.length);
  b.copy(out, 28 + j.length);
  return out;
}
const glb = standaloneGlb();
const requests = [];
const crossRequests = [];
let origin, crossOrigin;
function send(res, type, body) {
  res.writeHead(200, { "content-type": type });
  res.end(body);
}
function redirect(res, location) {
  res.writeHead(302, { location });
  res.end();
}
function missing(res) {
  res.writeHead(404);
  res.end("missing");
}
const remote = createServer((req, res) => {
  crossRequests.push(req.url);
  // A different loopback port is a different origin. Node's fetch does
  // not implement browser CORS; this checks URL resolution, not CORS policy.
  if (req.url === "/version/model.gltf") return send(res, "model/gltf+json", text);
  if (req.url === "/version/mesh.bin") return send(res, "application/octet-stream", current);
  if (req.url === "/version/pixel.png") return send(res, "image/png", blue);
  missing(res);
});
const server = createServer((req, res) => {
  requests.push(req.url);
  switch (req.url) {
    case "/direct/model.gltf":
    case "/release/v1/model.gltf":
    case "/missing/final.gltf":
      return send(res, "model/gltf+json", text);
    case "/alias/model.gltf":
    case "/stale/model.gltf":
      return redirect(res, "/release/v1/model.gltf");
    case "/chain/start.gltf":
      return redirect(res, "/middle/next.gltf");
    case "/middle/next.gltf":
      return redirect(res, "/release/v1/model.gltf");
    case "/failed/model.gltf":
      return redirect(res, "/missing/final.gltf");
    case "/external/model.gltf":
      return redirect(res, crossOrigin + "/version/model.gltf");
    case "/direct/mesh.bin":
    case "/release/v1/mesh.bin":
      return send(res, "application/octet-stream", current);
    case "/direct/pixel.png":
    case "/release/v1/pixel.png":
      return send(res, "image/png", blue);
    case "/stale/mesh.bin":
      return send(res, "application/octet-stream", stale);
    case "/stale/pixel.png":
      return send(res, "image/png", red);
    case "/alias/standalone.glb":
      return redirect(res, "/release/v1/current.glb");
    case "/release/v1/current.glb":
      return send(res, "model/gltf-binary", glb);
    default:
      return missing(res);
  }
});
async function listen(s) {
  await new Promise((resolve, reject) => {
    s.once("error", reject);
    s.listen(0, "127.0.0.1", resolve);
  });
  return "http://127.0.0.1:" + s.address().port;
}
before(async () => {
  initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
  crossOrigin = await listen(remote);
  origin = await listen(server);
});
after(async () => {
  await Promise.all([server, remote].map(s => new Promise(resolve => s.close(resolve))));
});
function make() {
  const engine = new TriaEngine(64, 64);
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  return engine;
}
function requireBlueCurrent(engine, model, name) {
  const { min, max } = engine.scene.worldBounds(model.root);
  assert.equal(max[0] - min[0], 1, "final version geometry, not stale width-2 mesh");
  assert.equal(engine.scene.getName(model.root), name);
  const center = (32 * 64 + 32) * 4;
  assert.deepEqual([...engine.renderCpu().subarray(center, center + 4)], [0, 0, 255, 255], "final version texture");
}
function requested(prefix, count) {
  const names = requests.slice(count);
  assert.deepEqual(names.sort(), [prefix + "/mesh.bin", prefix + "/pixel.png"].sort());
}

test("direct URL glTF uses its adjacent buffers and images", async () => {
  requests.length = 0;
  const engine = make();
  try {
    const model = await engine.models.load(origin + "/direct/model.gltf");
    requireBlueCurrent(engine, model, "model.gltf");
    assert.equal(requests[0], "/direct/model.gltf");
    requested("/direct", 1);
    model.remove();
  } finally { engine.dispose(); }
});

test("one redirect uses the glTF's final URL and never missing original sidecars", async () => {
  requests.length = 0;
  const engine = make();
  try {
    const model = await engine.models.load(new URL(origin + "/alias/model.gltf"));
    requireBlueCurrent(engine, model, "model.gltf");
    assert.deepEqual(requests.slice(0, 2), ["/alias/model.gltf", "/release/v1/model.gltf"]);
    requested("/release/v1", 2);
    model.remove();
  } finally { engine.dispose(); }
});

test("redirected glTF does not accidentally render stale original-folder resources", async () => {
  requests.length = 0;
  const engine = make();
  try {
    const model = await engine.models.load(origin + "/stale/model.gltf", { name: "my model" });
    requireBlueCurrent(engine, model, "my model");
    assert.deepEqual(requests.slice(0, 2), ["/stale/model.gltf", "/release/v1/model.gltf"]);
    requested("/release/v1", 2);
    model.remove();
  } finally { engine.dispose(); }
});

test("multi-redirect uses the last URL but keeps original model display name", async () => {
  requests.length = 0;
  const engine = make();
  try {
    const model = await engine.models.load(origin + "/chain/start.gltf");
    requireBlueCurrent(engine, model, "start.gltf");
    assert.deepEqual(requests.slice(0, 3), ["/chain/start.gltf", "/middle/next.gltf", "/release/v1/model.gltf"]);
    requested("/release/v1", 3);
    model.remove();
  } finally { engine.dispose(); }
});

test("redirect to another loopback origin uses that final document's sidecars", async () => {
  requests.length = crossRequests.length = 0;
  const engine = make();
  try {
    const model = await engine.models.load(origin + "/external/model.gltf");
    requireBlueCurrent(engine, model, "model.gltf");
    assert.deepEqual(requests, ["/external/model.gltf"]);
    assert.equal(crossRequests[0], "/version/model.gltf");
    assert.deepEqual(crossRequests.slice(1).sort(), ["/version/mesh.bin", "/version/pixel.png"]);
    model.remove();
  } finally { engine.dispose(); }
});

test("redirected standalone GLB remains embedded and keeps original display name", async () => {
  requests.length = 0;
  const engine = make();
  try {
    const model = await engine.models.load(origin + "/alias/standalone.glb");
    requireBlueCurrent(engine, model, "standalone.glb");
    assert.deepEqual(requests, ["/alias/standalone.glb", "/release/v1/current.glb"]);
    model.remove();
  } finally { engine.dispose(); }
});

test("caller-provided glTF resolver receives exact relative strings unchanged", async () => {
  const names = [];
  const engine = make();
  try {
    const model = await engine.models.loadGltf(text, uri => {
      names.push(uri);
      return uri === "mesh.bin" ? current : uri === "pixel.png" ? blue : null;
    });
    requireBlueCurrent(engine, model, "model");
    assert.deepEqual(names.sort(), ["mesh.bin", "pixel.png"]);
    model.remove();
  } finally { engine.dispose(); }
});

test("missing redirected sidecar rejects without changing the prior model", async () => {
  requests.length = 0;
  const engine = make();
  try {
    const existing = await engine.models.load(origin + "/direct/model.gltf");
    requireBlueCurrent(engine, existing, "model.gltf");
    const before = Buffer.from(engine.renderCpu());
    requests.length = 0;
    await assert.rejects(engine.models.load(origin + "/failed/model.gltf"), /404/);
    assert.deepEqual(Buffer.from(engine.renderCpu()), before);
    requireBlueCurrent(engine, existing, "model.gltf");
    assert.deepEqual(requests.slice(0, 2), ["/failed/model.gltf", "/missing/final.gltf"]);
    // A failed Promise.all may finish one remaining request later; do
    // not depend on timing or require both 404s to have completed.
    assert.ok(requests.slice(2).length >= 1);
    assert.ok(requests.slice(2).every(path => path.startsWith("/missing/")));
    existing.remove();
  } finally { engine.dispose(); }
});

test("synthetic Response with no retrieval URL falls back to caller URL", async t => {
  const seen = [];
  t.mock.method(globalThis, "fetch", async url => {
    const path = new URL(url).pathname;
    seen.push(path);
    switch (path) {
      case "/mock/model.gltf": return new Response(text);
      case "/mock/mesh.bin": return new Response(current);
      case "/mock/pixel.png": return new Response(blue);
      default: return new Response("missing", { status: 404 });
    }
  });
  const engine = make();
  try {
    const model = await engine.models.load(origin + "/mock/model.gltf");
    requireBlueCurrent(engine, model, "model.gltf");
    assert.deepEqual(seen.sort(), ["/mock/mesh.bin", "/mock/model.gltf", "/mock/pixel.png"]);
    model.remove();
  } finally { engine.dispose(); }
});
