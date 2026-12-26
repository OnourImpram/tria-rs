// Independent official r188 ordinary dyadic base and explicit linear delta transform.
// Scope: Matrix4 and Matrix3 math only. Not BufferGeometry.applyMatrix4 morph semantics.
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [modulePath, logPath, receiptPath] = process.argv.slice(2);
if (!modulePath || !logPath || !receiptPath) throw Error('module path, raw native geometry log, output');
const THREE = await import(pathToFileURL(resolve(modulePath)));
if (THREE.REVISION !== '188') throw Error('must execute genuine official r188');
const word = x => {
  const w = new DataView(new ArrayBuffer(4));
  w.setFloat32(0, x);
  return w.getUint32(0).toString(16).padStart(8, '0');
};
const base = [[-.5, -.5, .25], [.5, -.5, .25], [-.5, .5, .25]];
const delta = [[.125,0,.125], [.125,0,.125], [.125,0,.125], [0,.125,0], [.125,0,0], [0,-.125,.125]];
const source = readFileSync(logPath,'utf8');
const rows = [...source.matchAll(/R61_AFFINE_WORDS reflected=(false|true) base=([0-9a-f,]+) deltas=([0-9a-f,]+)/g)];
if (rows.length !== 2 || new Set(rows.map(r=>r[1])).size !== 2) throw Error('exact native two-row inventory missing');
const result = [];
for (const reflected of [false,true]) {
  const m = new THREE.Matrix4().set(reflected?-.5:.5, .25, 0, .125, 0,.5,0,-.125, 0,0,.5,.125, 0,0,0,1);
  const linear = new THREE.Matrix3().setFromMatrix4(m);
  const actualBase = base.flatMap(p=>new THREE.Vector3(...p).applyMatrix4(m).toArray()).map(word);
  const actualDelta = delta.flatMap(p=>new THREE.Vector3(...p).applyMatrix3(linear).toArray()).map(word);
  const row = rows.find(x=>x[1]===String(reflected));
  if (actualBase.join(',')!==row[2] || actualDelta.join(',')!==row[3] || actualBase.length!==9 || actualDelta.length!==18) throw Error('represented native/reference mismatch');
  result.push({reflected, base:actualBase, deltas:actualDelta, exactWords:27});
}
writeFileSync(receiptPath,JSON.stringify({revision:THREE.REVISION,scope:'ordinary represented affine base and explicit linear position delta only',rows:result,totalExactWords:54},null,2)+'\n');
