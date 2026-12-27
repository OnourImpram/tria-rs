import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { REVISION } from 'three';
import { PCDLoader } from 'three/addons/loaders/PCDLoader.js';

assert.equal(REVISION, '188');
assert.equal(new Uint8Array(new Uint32Array([0x12345678]).buffer)[0], 0x78, 'LE host only');
const [fixtures, expectedPath] = process.argv.slice(2);
assert(fixtures && expectedPath && process.argv.length === 4);
const rows = JSON.parse(readFileSync(expectedPath, 'utf8')).positive.filter(r => r.case !== 'cap');
assert.equal(rows.length, 4);
function meta(b) {
    return {bytes: b.byteLength, sha256: createHash('sha256').update(b).digest('hex')};
}
function attr(g, name, points, expected) {
    const a = g.getAttribute(name);
    if (expected === null) {
        assert.equal(a, undefined, name);
        return null;
    }
    assert(a && a.array instanceof Float32Array && a.itemSize === 3 && a.count === points);
    const b = Buffer.from(a.array.buffer, a.array.byteOffset, a.array.byteLength);
    const measured = meta(b);
    assert.deepEqual(measured, expected, name);
    return measured;
}
for (const r of rows) {
    const b = readFileSync(join(fixtures, `${r.case}.pcd`));
    assert.deepEqual(meta(b), {bytes: r.bytes, sha256: r.sha256});
    const input = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
    const points = new PCDLoader().parse(input);
    assert.equal(points.isPoints, true);
    const g = points.geometry;
    assert.equal(g.getIndex(), null);
    const attributes = {
        position: attr(g, 'position', r.points, r.referenceAttributes.position),
        normal: attr(g, 'normal', r.points, r.referenceAttributes.normal),
        color: attr(g, 'color', r.points, r.referenceAttributes.color)
    };
    assert.equal(g.getAttribute('uv'), undefined);
    console.log(JSON.stringify({
        officialRevision: REVISION, case: r.case, points: r.points,
        wire: meta(b), attributes, indexed: false
    }));
    g.dispose();
    points.material.dispose();
}
