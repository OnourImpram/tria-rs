// Genuine direct official Three r188 sphere-ray mathematics. The residual
// rows are a separately labeled comparison, not Tria's exact-origin oracle.
import assert from "node:assert/strict";
import fs from "node:fs";
import {pathToFileURL} from "node:url";
const THREE = await import(pathToFileURL(process.argv[2]));
const oracle = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
assert.equal(THREE.REVISION, "188");
const rows = [];
const vec = p => new THREE.Vector3(...p);
const zeroCanonical = p => p?.map(x => x === 0 ? 0 : x) ?? null;
function word(x) {
  const b = Buffer.alloc(8);
  b.writeDoubleBE(x);
  return b.toString("hex");
}
for (const row of oracle.reference) {
  const direction = vec(row.direction);
  assert.equal(direction.lengthSq(), 1);
  const origin = vec(row.origin);
  const center = vec(row.center);
  const ray = new THREE.Ray(origin, direction);
  const sphere = new THREE.Sphere(center, 1);
  const actual = ray.intersectSphere(sphere, new THREE.Vector3());
  const distance = actual === null ? null : actual.distanceTo(origin);
  const qualified = actual !== null &&
    (row.category !== "ordinary-compatible" || distance <= row.max);
  const point = qualified ? actual.toArray() : null;
  assert.deepEqual(zeroCanonical(point), zeroCanonical(row.point), row.key);
  rows.push({key: row.key, category: row.category, rawPoint: actual?.toArray().map(word) ?? null,
    rawDistanceFromReturnedPoint: distance === null ? null : word(distance),
    qualifiedPoint: point, externalCutoff: row.max ?? null});
}
assert.equal(rows.length, 34);
assert.equal(rows.filter(r => r.category === "ordinary-compatible").length, 16);
assert.equal(rows.filter(r => r.category === "represented-residual").length, 18);
console.log(JSON.stringify({revision: THREE.REVISION, status: "genuine_direct_reference",
  comparison: "16 ordinary-compatible rows; external max-distance postfilter; 18 separately labeled represented residual rows; not inside-solid or general solver equivalence",
  rows}, null, 2));
