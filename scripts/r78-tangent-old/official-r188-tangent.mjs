// Independent actual Three.js r188 used-vertex comparator.
// Input and expected values are the pre-frozen exact Fraction oracle.
// No claim about degenerate/unused legacy tangents, groups or MikkTSpace.
import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
const [moduleFile, oracleFile, outputFile] = process.argv.slice(2);
assert(moduleFile && oracleFile && outputFile);
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const coreFile = path.join(path.dirname(moduleFile), 'three.core.js');
const moduleHash = hash(fs.readFileSync(moduleFile));
const coreHash = hash(fs.readFileSync(coreFile));
assert.equal(moduleHash, '39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d');
assert.equal(coreHash, 'd1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7');
const THREE = await import(pathToFileURL(path.resolve(moduleFile)).href);
assert.equal(THREE.REVISION, '188');
const oracleBytes = fs.readFileSync(oracleFile);
const oracle = JSON.parse(oracleBytes);
const rows = [];
const buf = new ArrayBuffer(4), view = new DataView(buf);
const f32 = word => {
    view.setUint32(0, Number.parseInt(word, 16));
    return view.getFloat32(0);
};
const rawWord = value => {
    view.setFloat32(0, value);
    return view.getUint32(0).toString(16).padStart(8, '0');
};
const floats = words => words === '-' ? [] : words.split(',').map(f32);
let visited = 0;
for (const [name, want] of Object.entries(oracle.cases)) {
    if (want.officialUsedVertices.length === 0) continue;
    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.BufferAttribute(new Float32Array(floats(want.input.positions)), 3));
    geom.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(floats(want.input.normals)), 3));
    geom.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(floats(want.input.uv)), 2));
    geom.setIndex(want.input.indices.split(',').map(word => Number.parseInt(word, 16)));
    geom.computeTangents();
    const tangent = geom.getAttribute('tangent');
    assert.equal(tangent.count, want.vertices);
    const output = [];
    for (const i of want.officialUsedVertices) {
        const raw = [tangent.getX(i), tangent.getY(i), tangent.getZ(i), tangent.getW(i)].map(rawWord);
        const canon = raw.map(word => word === '80000000' ? '00000000' : word).join(',');
        assert.equal(canon, want.target[i], name + ':' + i);
        output.push({vertex:i, raw:raw.join(','), canonical:canon});
        visited++;
    }
    rows.push({case:name, used:output});
    geom.dispose();
}
assert.equal(rows.length, 14);
assert.equal(visited, 46);
const receipt = {
    qualification:'Actual official pinned r188 indexed static used vertices only; no Tria run.',
    revision:THREE.REVISION,
    moduleSHA256:moduleHash, coreSHA256:coreHash,
    oracleSHA256:hash(oracleBytes), cases:rows, caseCount:rows.length, vertices:visited
};
fs.writeFileSync(outputFile, JSON.stringify(receipt, null, 2)+'\n');
console.log('Actual Three.js r188 exact 14 indexed cases / 46 used vertices');
