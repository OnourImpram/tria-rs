// Actual official comparator: invoke only on the pinned, extracted r188 package.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [packageRoot, expectedPath] = process.argv.slice(2);
assert.ok(packageRoot && expectedPath && process.argv.length === 4);
const version = JSON.parse(fs.readFileSync(path.join(packageRoot,'package.json'),'utf8')).version;
assert.equal(version,'0.188.0');
const { BufferGeometry, BufferAttribute, REVISION } =
    await import(pathToFileURL(path.join(path.resolve(packageRoot),'src/Three.js')).href);
assert.equal(String(REVISION),'188');
const expected = JSON.parse(fs.readFileSync(expectedPath,'utf8'));
const rows = [];
for (const [name,row] of Object.entries(expected.official).sort(([a],[b])=>a.localeCompare(b,'en'))) {
    const position = new Float32Array(new Uint32Array(row.positions).buffer);
    const index = new Uint32Array(row.indices);
    const geometry = new BufferGeometry();
    geometry.setAttribute('position',new BufferAttribute(position,3));
    geometry.setIndex(new BufferAttribute(index,1));
    geometry.computeVertexNormals();
    const result = geometry.getAttribute('normal').array;
    assert.ok(result instanceof Float32Array);
    const normal = Array.from(new Uint32Array(result.buffer,result.byteOffset,result.length));
    assert.deepEqual(normal,row.normal_words,name);
    assert.deepEqual(Array.from(new Uint32Array(position.buffer)),row.positions,name);
    assert.deepEqual(Array.from(index),row.indices,name);
    rows.push({name,positions:row.positions,indices:row.indices,normal_words:normal});
    geometry.dispose();
}
assert.equal(rows.length,8);
process.stdout.write(JSON.stringify({revision:String(REVISION),version,rows})+'\n');
