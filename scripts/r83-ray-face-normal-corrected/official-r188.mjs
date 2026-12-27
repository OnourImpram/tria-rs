// Pinned, narrowly equivalent official face-normal and double-sided ray test.
// Node execution only on the actual root-dispatched isolated evidence runner.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const [modulePath, expectedPath] = process.argv.slice(2);
if (!modulePath || !expectedPath || process.argv.length !== 4) throw Error('module and oracle paths required');
const THREE = await import(pathToFileURL(resolve(modulePath)).href);
if (THREE.REVISION !== '188') throw Error('wrong official revision');
const expected = JSON.parse(readFileSync(expectedPath, 'utf8'));
const words = (values, bits) => {
  const buffer = new ArrayBuffer(bits / 8), view = new DataView(buffer);
  return values.map(x => {
    if (bits === 32) view.setFloat32(0, x, false);
    else view.setFloat64(0, x, false);
    return Array.from(new Uint8Array(buffer), v => v.toString(16).padStart(2, '0')).join('');
  });
};
const rows = {};
for (const [name, row] of Object.entries(expected.official)) {
  const positions = row.vertices.map(v => Array.from(new Float32Array(v)));
  const origin = Array.from(new Float32Array(row.origin));
  const direction = Array.from(new Float32Array(row.direction));
  const [a, b, c] = positions.map(v => new THREE.Vector3(...v));
  const normal = THREE.Triangle.getNormal(a, b, c, new THREE.Vector3()).toArray();
  const hit = new THREE.Ray(new THREE.Vector3(...origin), new THREE.Vector3(...direction))
    .intersectTriangle(a, b, c, false, new THREE.Vector3());
  if (hit === null) throw Error('official geometric ray miss ' + name);
  const point = hit.toArray();
  if (![...normal, ...point].every(Number.isFinite)) throw Error('official nonfinite ' + name);
  rows[name] = {
    positions, origin, direction, normal, point,
    positionWords: positions.map(v => words(v, 32)),
    originWords: words(origin, 32), directionWords: words(direction, 32),
    normalWords: words(normal, 64), pointWords: words(point, 64)
  };
}
if (Object.keys(rows).length !== 17) throw Error('unexpected official source inventory');
console.log(JSON.stringify({revision: THREE.REVISION, comparison: 'Triangle.getNormal and Ray.intersectTriangle only', rows}, null, 2));
