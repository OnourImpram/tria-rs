import fs from 'node:fs';
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const [, , modulePath, modelPath, outPath] = process.argv;
assert(modulePath && modelPath && outPath);
const THREE = await import(pathToFileURL(modulePath));
assert.equal(THREE.REVISION, '188');
const model = JSON.parse(fs.readFileSync(modelPath, 'utf8'));
const word = (value) => {
    const view = new DataView(new ArrayBuffer(4));
    view.setFloat32(0, value === 0 ? 0 : value);
    return view.getUint32(0).toString(16).padStart(8, '0');
};
const near = (actual, expected) => assert(actual.every((v, i) => Number.isFinite(v) && Math.abs(v - expected[i]) <= 2e-6));
const rows = [];
for (const [key, c] of Object.entries(model.bases)) {
    const cols = c.columns.flatMap(v => [...v, 0]);
    const matrix = new THREE.Matrix4().fromArray([...cols, ...c.translation, 1]);
    const determinant = matrix.determinantAffine();
    assert.equal(determinant, c.determinant);
    const geometry = new THREE.BufferGeometry();
    geometry.setIndex([0, 1, 2]);
    geometry.setAttribute('position', new THREE.Float32BufferAttribute([0,0,0, 1,0,0, 0,1,0], 3));
    geometry.setAttribute('normal', new THREE.Float32BufferAttribute([0,0,1, 0,0,1, 0,0,1], 3));
    geometry.setAttribute('tangent', new THREE.Float32BufferAttribute([1,0,0,1, 1,0,0,-1, 1,0,0,1], 4));
    geometry.applyMatrix4(matrix);
    const pos = Array.from(geometry.attributes.position.array);
    const normals = Array.from(geometry.attributes.normal.array);
    const tangents = Array.from(geometry.attributes.tangent.array);
    assert.equal(pos.map(word).join(','), c.positions_words);
    for (let i = 0; i < 3; i++) {
        near(normals.slice(i*3, i*3+3), c.normal);
        near(tangents.slice(i*4, i*4+3), c.tangent);
    }
    // Three's static bake does not promise the Tria winding or tangent-hand rule.
    const indices = Array.from(geometry.index.array), hands = [tangents[3],tangents[7],tangents[11]];
    assert.deepEqual(indices, [0,1,2]);
    assert.deepEqual(hands, [1,-1,1]);
    rows.push({key, determinant, positionsWords: pos.map(word).join(','), normal: normals.slice(0,3), tangent: tangents.slice(0,3), threeIndicesUnchanged: indices, threeHandsUnchanged: hands});
    geometry.dispose();
}
assert.equal(rows.length, 8);
fs.writeFileSync(outPath, JSON.stringify({revision:'188', qualification:'Official determinant and static position/normal/tangent direction only. Three index/hand preservation is explicit, not Tria winding/hand or morph parity.', rows}, null, 2)+'\n');
console.log('R77_R188_REFERENCE revision=188 cases=8 vertices=24 limited=1');
