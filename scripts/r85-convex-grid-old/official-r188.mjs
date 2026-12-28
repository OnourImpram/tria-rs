// The actual official npm Three.js r188 addon, not reimplemented hull code.
// Caller supplies the verified exact extracted public source and frozen
// analytical literal input charts. No Tria engine or product dependency.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [packageDir, oraclePath] = process.argv.slice(2);
const { Vector3, REVISION } = await import(pathToFileURL(resolve(packageDir, "build/three.module.js")).href);
const { ConvexGeometry } = await import(pathToFileURL(resolve(packageDir, "examples/jsm/geometries/ConvexGeometry.js")).href);
const { version } = JSON.parse(await readFile(resolve(packageDir, "package.json"), "utf8"));
assert.equal(REVISION, "188");
assert.equal(version, "0.188.0");
const oracle = JSON.parse(await readFile(oraclePath, "utf8"));
const dv = new DataView(new ArrayBuffer(4));
const fromWord = (w) => {
  assert.match(w, /^[0-9a-f]{8}$/);
  dv.setUint32(0, Number.parseInt(w, 16));
  return dv.getFloat32(0);
};
const rawWord = (x) => {
  assert(Number.isFinite(x));
  dv.setFloat32(0, x);
  return dv.getUint32(0).toString(16).padStart(8, "0");
};
const rows = [];
for (const cases of Object.values(oracle.tests)) {
  for (const chart of cases) {
    if (chart.kind !== "solid") continue;
    const points = chart.input.split(",").map((p) => {
      const [x, y, z] = p.split("/").map(fromWord);
      return new Vector3(x, y, z);
    });
    const geometry = new ConvexGeometry(points);
    const p = geometry.getAttribute("position");
    const n = geometry.getAttribute("normal");
    assert.equal(geometry.index, null);
    assert.equal(p.itemSize, 3);
    assert.equal(n.itemSize, 3);
    assert.equal(p.count, n.count);
    assert.equal(p.count, 3 * chart.triangles);
    assert.equal(p.array.constructor, Float32Array);
    assert.equal(n.array.constructor, Float32Array);
    const vertices = [];
    for (let k = 0; k < p.count; k++) {
      vertices.push([p.getX(k), p.getY(k), p.getZ(k), n.getX(k), n.getY(k), n.getZ(k)].map(rawWord).join("/"));
    }
    rows.push({ case: chart.case, input: chart.input, indexed: false, vertices: vertices.join(",") });
    geometry.dispose();
  }
}
assert.equal(rows.length, 15);
console.log(JSON.stringify({
  revision: REVISION,
  scope: "actual official ConvexGeometry, geometry only; no exact face-order or denial parity",
  rows,
}, null, 2));
