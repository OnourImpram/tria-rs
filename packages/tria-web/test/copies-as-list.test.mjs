// `copies: "list"`: many copies in EXT_mesh_gpu_instancing stay instances of one node.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync, TriaEngine } from "../src/gpu.ts";

before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url))));

const COPIES = 2000;

function make(t) {
  const engine = new TriaEngine(48, 48);
  t.after(() => engine.dispose());
  engine.camera.lookAt({ eye: [0, 0, 6], target: [0, 0, 0] });
  return engine;
}

/** A field of boxes, as the engine itself writes it. */
function field(t) {
  const engine = make(t), row = [];
  for (let i = 0; i < COPIES; i += 1) row.push(Math.sin(i) * 2, Math.cos(i * 1.7) * 2, -i / COPIES, 0, 0, 0, 1, 0.2, 0.3, 0.2);
  const box = engine.geometries.primitive("box"), red = engine.materials.create({ baseColor: [0.9, 0.3, 0.2, 1] });
  engine.scene.addInstances("trees", box, red, { transforms: new Float32Array(row) });
  return engine.exportGlb();
}

const json = (glb) => JSON.parse(new TextDecoder().decode(glb.subarray(20, 20 + new DataView(glb.buffer, glb.byteOffset).getUint32(12, true))));

test("thousands of copies come as one node and look like the nodes", async (t) => {
  const glb = field(t), nodes = make(t), list = make(t);
  const usual = nodes.models.loadGlb(glb);
  const model = list.models.loadGlb(glb, { copies: "list" });
  assert.equal(nodes.scene.ids().length - list.scene.ids().length, COPIES);
  assert.ok(list.scene.ids().length < 6);
  assert.deepEqual(list.renderCpu(), nodes.renderCpu());
  // It is moved, copied and removed like any other model.
  usual.clone({ position: [0.5, 0, 0] });
  model.clone({ position: [0.5, 0, 0] });
  assert.deepEqual(list.renderCpu(), nodes.renderCpu());
  assert.deepEqual(json(list.exportGlb()).nodes.filter(n => n.extensions?.EXT_mesh_gpu_instancing).length, 2);
  model.remove();
  usual.remove();
  assert.deepEqual(list.renderCpu(), nodes.renderCpu());
});

test("every way to load a file knows the option", async (t) => {
  const glb = field(t), expected = make(t);
  expected.models.loadGlb(glb, { copies: "list", name: "a.glb" });
  const { fetch } = globalThis;
  globalThis.fetch = async () => new Response(glb);
  t.after(() => { globalThis.fetch = fetch; });
  const text = json(glb), bin = glb.subarray(20 + new DataView(glb.buffer, glb.byteOffset).getUint32(12, true) + 8);
  text.buffers[0].uri = "copies.bin";
  const ways = {
    loadGlbAsync: (m, o) => m.loadGlbAsync(glb, o),
    load: (m, o) => m.load("https://example.test/a.glb", o),
    loadGltf: (m, o) => m.loadGltf(text, () => bin, o),
  };
  for (const [name, load] of Object.entries(ways)) {
    const engine = make(t);
    await load(engine.models, { copies: "list", name: "a.glb" });
    assert.deepEqual(engine.exportGlb(), expected.exportGlb(), name);
    const usual = make(t);
    await load(usual.models, { copies: "nodes" });
    assert.ok(usual.scene.ids().length > COPIES, name);
    await assert.rejects(load(make(t).models, { copies: "tree" }), /`copies` is "tree", expected "nodes" or "list"/);
    const talks = { toJSON() { throw new Error("called"); }, toString() { throw new Error("called"); } };
    await assert.rejects(load(make(t).models, { copies: talks }), /`copies` is of type object, expected "nodes" or "list"/);
  }
  assert.throws(() => make(t).models.loadGlb(glb, { copies: true }), /`copies` is of type boolean/);
  assert.throws(() => make(t).models.loadGlb(new Uint8Array([1, 2, 3, 4]), { copies: "list" }), /GLB/);
});
