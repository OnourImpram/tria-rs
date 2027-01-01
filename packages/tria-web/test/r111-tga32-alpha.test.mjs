// R111 declared TGA 32-bit truecolor alpha, independent literal wire/pixel oracle.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { TriaEngine as Base, initTriaSync as initBase } from "../src/index.ts";
import { Model, TriaEngine as Asset, initTriaSync as initAsset } from "../src/gpu.ts";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const corpus = readFileSync(new URL("../../../crates/tria/tests/r111-tga32-alpha.tsv", import.meta.url));
const sha = b => createHash("sha256").update(b).digest("hex"), hex = b => Buffer.from(b).toString("hex"), bytes = s => Uint8Array.from(Buffer.from(s, "hex"));
assert.equal(sha(corpus), "adeb861a3159598615a58c6193c5ddef0146a470f52dae74749de87bd9e4ce26");
const [header, ...lines] = corpus.toString("utf8").trimEnd().split("\n"), cols = header.split("\t");
const rows = lines.map(line => Object.fromEntries(line.split("\t").map((v, i) => [cols[i], v]))).filter(c => c.web === "1");
assert.equal(rows.length, 25);
const OBJ = "mtllib alpha.mtl\no R111\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL = "newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./alpha.tga\n";
const enc = s => new TextEncoder().encode(s);
const mark = o => console.log("R111_TGA_WEB " + JSON.stringify(o));
const healthy = rows.find(c => c.case === "rgb24-rle-ul");
function control(rgba) {
  const wire = Buffer.alloc(50), want = bytes(rgba);
  wire[2] = 2; wire[12] = 4; wire[14] = 2; wire[16] = 32; wire[17] = 0x28;
  for (let i = 0; i < want.length; i += 4) {
    wire[18 + i] = want[i + 2]; wire[19 + i] = want[i + 1]; wire[20 + i] = want[i]; wire[21 + i] = want[i + 3];
  }
  return Uint8Array.from(wire);
}
function engine(Engine = Asset) {
  const e = new Engine(24, 20);
  e.camera.lookAt({ eye: [0, 0, 3], target: [0, 0, 0], up: [0, 1, 0], fovY: .9, near: .25, far: 32 });
  e.setClearColor([0, 0, 0, 1]); e.postProcess.set({ toneMap: "linear" });
  return e;
}
function load(e, wire, name = "actual") {
  const src = enc(OBJ), mtl = enc(MTL), p = new Uint8Array(wire.length + 8).fill(0xa5), v = p.subarray(3, 3 + wire.length);
  v.set(wire);
  const files = new Map([["alpha.mtl", mtl], ["./alpha.tga", v]]), before = [hex(src), hex(mtl), hex(p)];
  try { const model = e.models.loadObj(src, files, { name }); assert.ok(model instanceof Model); return model; }
  finally { assert.deepEqual([hex(src), hex(mtl), hex(p)], before); src.fill(0); mtl.fill(0); p.fill(0); files.clear(); }
}
function inspect(e, m) {
  const node = m.find("R111"), material = m.material("Ink");
  assert.ok(Number.isInteger(node)); assert.ok(Number.isInteger(material)); assert.equal(e.scene.getMaterials(node)[0], material);
  const geometry = e.scene.getGeometries(node)[0], mesh = e.geometries.readMesh(geometry), mat = e.materials.get(material);
  assert.deepEqual([...mesh.indices], [0, 1, 2, 0, 2, 3]); assert.deepEqual(mat.baseColor, [1, 1, 1, .75]); assert.equal(mat.blend, true);
  const texture = mat.texture; assert.ok(Number.isInteger(texture));
  const tx = e.textures.readPixels(texture, 32);
  assert.deepEqual([tx.width, tx.height, tx.colorSpace, tx.wrapU, tx.wrapV, tx.filter, tx.linearLevelZero], [4, 2, "srgb", "repeat", "repeat", "linear", false]);
  assert.equal(tx.data.length, 32); const rgba = hex(tx.data);
  tx.data.fill(0); assert.equal(hex(e.textures.readPixels(texture, 32).data), rgba);
  return { ids: { root: m.root, node, geometry, material, texture }, rgba };
}
function state(e) {
  const frame = Buffer.from(e.renderCpu()), glb = Buffer.from(e.exportGlb({ camera: false })), telemetry = e.telemetry(); delete telemetry.frame_count;
  assert.equal(frame.length, 24 * 20 * 4);
  assert.equal(glb.subarray(0, 4).toString(), "glTF");
  return { nodes: e.scene.ids(), lights: e.lights.ids(), telemetry, scene: e.exportSceneJson(), frame, glb };
}
function digest(s) { return sha(JSON.stringify({ nodes: s.nodes, lights: s.lights, telemetry: s.telemetry, scene: s.scene, frame: sha(s.frame), glb: sha(s.glb) })); }
function seed(e, r) {
  const a = inspect(e, load(e, bytes(healthy.wire), "seed")), b = inspect(r, load(r, bytes(healthy.wire), "seed"));
  assert.equal(a.rgba, healthy.new_rgba); assert.deepEqual(a, b);
  const s = state(e); assert.deepEqual(s, state(r)); return s;
}
function positive(c) {
  const e = engine(), r = engine();
  try {
    seed(e, r);
    const a = inspect(e, load(e, bytes(c.wire))), old = a.rgba !== c.new_rgba;
    if (old) { assert.equal(c.group, "target"); assert.equal(a.rgba, c.old_rgba); }
    else assert.equal(a.rgba, c.new_rgba);
    // Select only one of the two frozen literal byte oracles, never use the runtime
    // output as the source of expected pixels for the independent alpha8 control.
    const ref = inspect(r, load(r, control(old ? c.old_rgba : c.new_rgba)));
    assert.deepEqual(a, ref);
    const s = state(e); assert.deepEqual(s, state(r));
    mark({ case: c.case, group: c.group, old, wire: c.wire, rgba: a.rgba, referenceExact: true, owned: true, frameSha256: sha(s.frame), glbSha256: sha(s.glb), glbBytes: s.glb.length });
    return old;
  } finally { e.dispose(); r.dispose(); }
}
function denied(c) {
  const e = engine(), r = engine();
  try {
    const before = seed(e, r);
    assert.ok(c.detected.startsWith("D:"));
    const error = "asset: decoding failed: " + c.detected.slice(2);
    assert.throws(() => load(e, bytes(c.wire)), ex => String(ex.message ?? ex) === error);
    const after = state(e); assert.deepEqual(after, before);
    const a = inspect(e, load(e, bytes(healthy.wire), "recovery")), b = inspect(r, load(r, bytes(healthy.wire), "recovery"));
    assert.deepEqual(a, b); assert.deepEqual(state(e), state(r));
    mark({ case: c.case, group: c.group, old: false, wire: c.wire, error, before: digest(before), after: digest(after), recovered: true, atomic: true, owned: true });
  } finally { e.dispose(); r.dispose(); }
}
test("R111 TGA32 base entry remains model-free", () => {
  const e = engine(Base);
  try {
    assert.equal(e.models, undefined);
    const p = bytes(healthy.new_rgba), id = e.textures.create({ width: 4, height: 2, data: p }); p.fill(0);
    assert.equal(hex(e.textures.readPixels(id, 32).data), healthy.new_rgba);
    mark({ case: "base", group: "base", old: false, modelFree: true, owned: true, rgba: healthy.new_rgba });
  } finally { e.dispose(); }
});
test("R111 TGA32 declared alpha and legacy model controls", () => {
  const controls = rows.filter(c => c.group === "healthy"); assert.equal(controls.length, 12);
  for (const c of controls) assert.equal(positive(c), false);
});
test("R111 TGA32 absent attribute bits require opaque sidecar pixels", () => {
  const targets = rows.filter(c => c.group === "target"); assert.equal(targets.length, 8);
  let missing = 0; for (const c of targets) missing += Number(positive(c));
  assert.equal(missing, 0, "R111_TGA32_OPAQUE_WEB_REQUIRED");
});
test("R111 TGA32 malformed model imports remain atomic", () => {
  const controls = rows.filter(c => c.group === "deny"); assert.equal(controls.length, 5);
  for (const c of controls) denied(c);
});
