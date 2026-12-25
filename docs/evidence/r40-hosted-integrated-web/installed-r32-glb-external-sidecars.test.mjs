// R32 test-first external GLB URL sidecar contract on bound R31 48734171.
// UNEXECUTED behavioral proposal. R31 deliberately treats URL GLB as standalone.
// A GLB may legally contain a BIN chunk AND external buffers/images:
// Khronos glTF 2.0, sections 3.6.1.2 and 4.1–4.2.
// No real network, external assets, browser or GPU device.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { initTriaSync, TriaEngine } from "@tria-rs/web/gpu";

const originalFetch = globalThis.fetch;
let activeNetwork;
before(() => {
  initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
  globalThis.fetch = (...args) => {
    if (!activeNetwork) throw Error("unexpected external GLB fixture fetch");
    return activeNetwork.fetch(...args);
  };
});
after(() => { globalThis.fetch = originalFetch; });

const floats = values => {
  const out = Buffer.alloc(values.length * 4);
  values.forEach((v, i) => out.writeFloatLE(v, i * 4));
  return out;
};
// Same self-authored triangle, blue PNG and camera as the verified R31 JSON transport witness.
const position = floats([-.5, -.5, 0, .5, -.5, 0, 0, .5, 0]);
const normal = floats([0, 0, 1, 0, 0, 1, 0, 0, 1]);
const uv = floats([0, 0, 1, 0, .5, 1]);
const blue = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYPj/HwADAgH/5ncLrgAAAABJRU5ErkJggg==", "base64");
const sidecars = new Map([["normal.bin", normal], ["uv.bin", uv], ["pixel.png", blue]]);
const jsonSidecars = new Map([["position.bin", position], ...sidecars]);
const dependencyBytes = [...sidecars.values()].reduce((n, b) => n + b.byteLength, 0);
const start = "https://glb-transport.invalid/alias/triangle.glb";
const final = "https://glb-transport.invalid/release/renamed.glb";
const jsonUrl = "https://glb-transport.invalid/release/triangle.gltf";
const turn = () => new Promise(resolve => setImmediate(resolve));

const document = {
  asset: { version: "2.0" }, extensionsUsed: ["KHR_materials_unlit"],
  buffers: [...jsonSidecars].slice(0, 3).map(([uri, bytes]) => ({ uri, byteLength: bytes.length })),
  bufferViews: [
    { buffer: 0, byteLength: 36, target: 34962 },
    { buffer: 1, byteLength: 36, target: 34962 },
    { buffer: 2, byteLength: 24, target: 34962 },
  ],
  accessors: [
    { bufferView: 0, componentType: 5126, count: 3, type: "VEC3", min: [-.5,-.5,0], max: [.5,.5,0] },
    { bufferView: 1, componentType: 5126, count: 3, type: "VEC3" },
    { bufferView: 2, componentType: 5126, count: 3, type: "VEC2" },
  ],
  // A second unused image refers to the same literal URI: only one transport
  // request, while the native retained-image budget still charges references.
  images: [{ uri: "pixel.png" }, { uri: "pixel.png" }],
  textures: [{ source: 0 }],
  materials: [{ name: "paint", doubleSided: true,
    pbrMetallicRoughness: { baseColorTexture: { index: 0 }, metallicFactor: 0 },
    extensions: { KHR_materials_unlit: {} } }],
  meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1, TEXCOORD_0: 2 }, material: 0 }] }],
  nodes: [{ name: "triangle", mesh: 0 }], scenes: [{ nodes: [0] }], scene: 0,
};

function glb(doc, bin) {
  const json = Buffer.from(JSON.stringify(doc));
  const j = Buffer.concat([json, Buffer.alloc((4-json.length%4)%4, 32)]);
  const b = Buffer.concat([bin, Buffer.alloc((4-bin.length%4)%4)]);
  const out = Buffer.alloc(28+j.length+b.length);
  out.write("glTF",0); out.writeUInt32LE(2,4); out.writeUInt32LE(out.length,8);
  out.writeUInt32LE(j.length,12); out.write("JSON",16); j.copy(out,20);
  out.writeUInt32LE(b.length,20+j.length); out.write("BIN\0",24+j.length); b.copy(out,28+j.length);
  return out;
}
function externalGlb({ required = false } = {}) {
  const doc = structuredClone(document);
  delete doc.buffers[0].uri; // the first buffer is the GLB's actual BIN positions
  if (required) {
    doc.extensionsUsed.push("VENDOR_not_supported");
    doc.extensionsRequired = ["VENDOR_not_supported"];
  }
  return glb(doc, position);
}
function standaloneGlb() {
  const doc = structuredClone(document);
  const data = Buffer.concat([position, normal, uv, blue]);
  doc.buffers = [{ byteLength: data.length }];
  doc.bufferViews[1] = { buffer: 0, byteOffset: 36, byteLength: 36, target: 34962 };
  doc.bufferViews[2] = { buffer: 0, byteOffset: 72, byteLength: 24, target: 34962 };
  doc.bufferViews.push({ buffer: 0, byteOffset: 96, byteLength: blue.length });
  doc.images = [{ bufferView: 3, mimeType: "image/png" }, { bufferView: 3, mimeType: "image/png" }];
  return glb(doc, data);
}

// Real standard Response streams with only synthetic fixture URLs. The final
// retrieval URI is simulated here; no claim of a real HTTP redirect chain.
function network(source, deps, { requested = start, retrieved = final, missing } = {}) {
  const calls = [], reads = [];
  const resources = new Map([...deps].map(([uri, bytes]) => [new URL(uri, retrieved).href, bytes]));
  const stale = new Set([...deps.keys()].map(uri => new URL(uri, requested).href));
  async function fetch(input) {
    const url = String(input);
    calls.push(url);
    if (url === missing) return new Response("fixture missing", { status: 404 });
    const sourceRequest = url === requested;
    // A wrong base may retrieve a stale, deliberately invalid resource rather
    // than falling through to real network. Correct calls are asserted below.
    const data = sourceRequest ? source : resources.get(url) ?? (stale.has(url) ? Buffer.of(0) : undefined);
    if (!data) throw Error("unexpected fixture URL: "+url);
    const n = Math.max(1, Math.floor(data.length/3));
    const parts = [data.subarray(0,n), data.subarray(n,2*n), data.subarray(2*n)].filter(b=>b.length);
    const rec = { url, bytes: 0, cancelled: false };
    reads.push(rec);
    let i = 0, stopped = false;
    const response = new Response(new ReadableStream({
      async pull(controller) {
        await turn();
        if (stopped) return;
        const part = parts[i++];
        rec.bytes += part.length;
        controller.enqueue(new Uint8Array(part));
        if (i === parts.length) { stopped = true; controller.close(); }
      },
      cancel() { stopped = true; rec.cancelled = true; },
    }, { highWaterMark: 0 }), { headers: { "content-length": "1" } });
    Object.defineProperty(response, "url", { value: sourceRequest ? retrieved : url });
    return response;
  }
  return { fetch, calls, reads };
}
async function withNetwork(net, fn) {
  assert.equal(activeNetwork, undefined);
  activeNetwork = net;
  try { return await fn(); }
  finally { await turn(); await turn(); activeNetwork = undefined; }
}
function make(prior = false) {
  const e = new TriaEngine(64,64);
  e.camera.lookAt({ eye: [0,0,4], target: [0,0,0] });
  if (prior) e.scene.addPrimitive("prior", "sphere",
    e.materials.create({ baseColor: [.8,.2,.1,1], unlit: true }));
  return e;
}
function snapshot(e) {
  return { pixels: Buffer.from(e.renderCpu()), scene: e.exportSceneJson(), nodes: e.telemetry().nodes };
}
function triangle(e, model, name) {
  assert.equal(e.scene.getName(model.root), name);
  const bounds = e.scene.worldBounds(model.root);
  assert.deepEqual(bounds.min, [-.5,-.5,0]);
  assert.deepEqual(bounds.max, [.5,.5,0]);
  const pixels = Buffer.from(e.renderCpu());
  const center = (32*64+32)*4;
  assert.deepEqual([...pixels.subarray(center,center+4)], [0,0,255,255]);
  const hit = e.pick(0,0);
  assert.ok(hit);
  assert.equal(hit.nodeId, model.find("triangle"));
  assert.equal(hit.triangle, 0);
  assert.ok(hit.position.every(v=>Math.abs(v)<1e-5));
  assert.ok(hit.uv.every(v=>Math.abs(v-.5)<1e-5));
  return pixels;
}
const bytes = externalGlb();
test("R31 controls: JSON and embedded GLB render the same triangle; direct mixed GLB is standalone", async () => {
  const e = make();
  try {
    const n = network(Buffer.from(JSON.stringify(document)), jsonSidecars, { requested: jsonUrl, retrieved: jsonUrl });
    const a = await withNetwork(n,()=>e.models.load(jsonUrl,{}, { concurrency:1 }));
    const controlPixels = triangle(e,a,"triangle.gltf");
    assert.deepEqual(n.calls,[jsonUrl,...[...jsonSidecars.keys()].map(uri=>new URL(uri,jsonUrl).href)]);
    a.remove();
    const b = standaloneGlb(), url = "https://glb-transport.invalid/release/embedded.glb";
    const net = network(b,new Map(),{ requested:url,retrieved:url });
    const model = await withNetwork(net,()=>e.models.load(url,{},{
      maxSourceBytes:b.length,maxResources:0,maxDependencyBytes:0,
    }));
    assert.deepEqual(triangle(e,model,"embedded.glb"),controlPixels);
    assert.deepEqual(net.calls,[url]);
    model.remove();
    const before = snapshot(e);
    assert.throws(()=>e.models.loadGlb(bytes),/missing resource.*normal\.bin/i);
    assert.deepEqual(snapshot(e),before);
  } finally { e.dispose(); }
});

for (const [label, retrieved] of [["direct",start],["redirected final URI",final]]) {
  test("R32 desired: external-sidecar GLB URL renders the exact triangle ("+label+")", async () => {
    const e=make(), net=network(bytes,sidecars,{retrieved}), progress=[];
    try {
      // Establish an independent per-test reference, so a name-filtered run
      // does not depend on another test having run first.
      const control=e.models.loadGlb(standaloneGlb(),{name:"embedded-control"});
      const expectedPixels=triangle(e,control,"embedded-control");
      control.remove();
      const result=await withNetwork(net,()=>e.models.load(start,{},{
        maxSourceBytes:bytes.length,maxDependencyBytes:dependencyBytes,maxResources:sidecars.size,
        concurrency:1,onProgress:p=>progress.push(p),
      }).then(model=>({model}),error=>({error})));
      assert.ok(result.model, "valid external GLB should load; calls="+JSON.stringify(net.calls)
        +"; error="+String(result.error?.message??result.error));
      const pixels=triangle(e,result.model,"triangle.glb");
      assert.deepEqual(pixels,expectedPixels);
      assert.deepEqual(net.calls,[start,...[...sidecars.keys()].map(uri=>new URL(uri,retrieved).href)]);
      assert.equal(progress.at(-1).phase,"import");
      assert.equal(progress.at(-1).sourceBytes,bytes.length);
      assert.equal(progress.at(-1).dependencyBytes,dependencyBytes);
      assert.equal(progress.at(-1).resourcesCompleted,sidecars.size);
      result.model.remove();
    } finally { e.dispose(); }
  });
}

async function rejected(net, transport, reason, check) {
  const e=make(true);
  try {
    const before=snapshot(e);
    await withNetwork(net,()=>assert.rejects(e.models.load(start,{},transport),reason));
    assert.deepEqual(snapshot(e),before);
    check(net);
  } finally { e.dispose(); }
}

test("R32 desired: external GLB sidecars obey aggregate byte and resource bounds", async () => {
  await rejected(network(bytes,sidecars),{ concurrency:1,maxDependencyBytes:dependencyBytes-1 },
    /dependency.*byte/i,net=>{
      assert.deepEqual(net.calls,[start,...[...sidecars.keys()].map(uri=>new URL(uri,final).href)]);
    });
  await rejected(network(bytes,sidecars),{ maxResources:sidecars.size-1 },/resource.*count.*limit/i,net=>{
    assert.deepEqual(net.calls,[start]);
  });
});

test("R32 desired: abort while reading actual external GLB bytes stops queued sidecars", async () => {
  const ctl=new AbortController();
  const net=network(bytes,sidecars);
  await rejected(net,{ concurrency:1,signal:ctl.signal,onProgress:p=>{
    if(p.phase==="dependencies"&&p.dependencyBytes>0)ctl.abort();
  }}, {name:"AbortError"}, n=>{
    assert.deepEqual(n.calls,[start,new URL("normal.bin",final).href]);
    const rec=n.reads.find(r=>r.url===new URL("normal.bin",final).href);
    assert.ok(rec.cancelled&&rec.bytes<normal.length,"unfinished external body must be cancelled");
  });
});

test("R32 desired: missing required GLB sidecar rejects from actual transport", async () => {
  const missing=new URL("normal.bin",final).href;
  await rejected(network(bytes,sidecars,{missing}),{concurrency:1},/normal\.bin.*404/i,n=>{
    assert.deepEqual(n.calls,[start,missing]);
  });
});

test("R31 controls: unknown required, corrupt GLB and too-small source cap never start sidecars", async () => {
  const bad=Buffer.from(bytes); bad.writeUInt32LE(bad.length+4,8);
  await rejected(network(externalGlb({required:true}),sidecars),{},
    /required extension VENDOR_not_supported/i,n=>assert.deepEqual(n.calls,[start]));
  await rejected(network(bad,sidecars),{},/GLB version or length/i,n=>assert.deepEqual(n.calls,[start]));
  await rejected(network(bytes,sidecars),{maxSourceBytes:bytes.length-1},
    /source.*byte/i,n=>assert.deepEqual(n.calls,[start]));
});
