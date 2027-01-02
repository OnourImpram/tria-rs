// Frozen R112 ASCII STL facet boundary integrity, both CPU-capable Web entries.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { TriaEngine as Base, initTriaSync as initBase } from "../src/index.ts";
import { TriaEngine as Asset, initTriaSync as initAsset } from "../src/gpu.ts";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const rows = readFileSync(new URL("../../../crates/tria-geometry/tests/r112-stl-facet-boundaries.tsv", import.meta.url), "utf8")
 .trimEnd().split("\n").slice(1).map(line => {
   const [name, group, hex, desired, old] = line.split("\t");
   return {name, group, bytes: Uint8Array.from(Buffer.from(hex, "hex")), desired, old};
 });
const plain = rows.find(r => r.name === "lf-single").bytes;
const A = {positions: [0,0,0,1,0,0,0,1,0], normals: [0,0,1,0,0,1,0,0,1]};
const B = {positions: [10,0,0,10,1,0,10,0,1], normals: [1,0,0,1,0,0,1,0,0]};
const C = {positions: [0,0,0,1,0,0,2,0,0], normals: [0,1,0,0,1,0,0,1,0]};
const AB = {positions: [...A.positions,...B.positions], normals: [...A.normals,...B.normals]};
const meshes = {A, AB, C};
function verify(e, id, code) {
  const a = e.geometries.readAttributes(id), want = meshes[code];
  assert.ok(want, "unexpected mesh oracle");
  assert.deepEqual([...a.positions], want.positions);
  assert.deepEqual([...a.normals], want.normals);
  assert.deepEqual([...a.uvs], Array(want.positions.length / 3 * 2).fill(0));
  assert.deepEqual([...a.indices], Array.from({length: want.positions.length / 3}, (_,i) => i));
  assert.equal(a.topology, "triangles"); assert.equal(a.colors, null);
  assert.equal(a.tangents, null); assert.equal(a.uvs1, null); assert.equal(a.sourceUv0, null);
}
function fnv(b) {
  let h = 0xcbf29ce484222325n;
  for (const v of b) h = BigInt.asUintN(64, (h ^ BigInt(v)) * 0x100000001b3n);
  return h.toString(16).padStart(16,"0");
}
function one(e, r) {
  const g = e.geometries, before = g.fromStl(plain);
  verify(e, before, "A");
  const scene = e.exportSceneJson(), ids = e.scene.ids();
  let id, error;
  const carrier = new Uint8Array(r.bytes.length + 9).fill(0xa5);
  const view = carrier.subarray(3, 3+r.bytes.length); view.set(r.bytes);
  const wireBefore = Buffer.from(carrier);
  try { id = g.fromStl(view); } catch (ex) { error = ex; }
  assert.deepEqual(Buffer.from(carrier), wireBefore);
  carrier.fill(0); // accepted geometry must own its represented data
  let got;
  if (error === undefined) {
    assert.equal(id, before+1);
    const expected = r.group === "target" ? r.old : r.desired;
    assert.ok(expected.startsWith("mesh:"));
    verify(e, id, expected.slice(5)); got = expected;
  } else {
    assert.equal(id, undefined);
    got = "deny:"+String(error?.message ?? error);
  }
  assert.ok(got === r.desired || got === r.old, `${r.name}: ${got}`);
  assert.equal(e.exportSceneJson(), scene); assert.deepEqual(e.scene.ids(), ids);
  verify(e, before, "A");
  const after = g.fromStl(plain); verify(e, after, "A");
  assert.equal(after, before+(error === undefined ? 2 : 1));
  g.remove(after); if (id !== undefined) g.remove(id); g.remove(before);
  return got;
}
for (const [entry,Engine] of [["base",Base],["asset",Asset]]) {
  for (const [group,label] of [["healthy","healthy controls"],["deny","prior denials"],["target","facet boundary required"]]) {
    test(`R112 ${entry} STL ${label}`, t => {
      const e = new Engine(16,16); t.after(() => e.dispose());
      let divergences = 0;
      for (const r of rows.filter(r => r.group === group)) {
        const got = one(e,r);
        console.log("R112_STL_WEB "+[entry,r.name,r.group,r.bytes.length,fnv(r.bytes),got].join("\t"));
        divergences += Number(got !== r.desired);
      }
      assert.equal(divergences,0,"R112_STL_WEB_BOUNDARY_REQUIRED");
    });
  }
}
