#!/usr/bin/env node
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { REVISION } from 'three';
import { PCDLoader } from 'three/addons/loaders/PCDLoader.js';
if (REVISION !== '188') throw Error('exact official Three revision required');
const [dir] = process.argv.slice(2);
if (!dir || process.argv.length !== 3) throw Error('expected fixture directory');
const hex = attr => {
  if (!attr) return null;
  const out = Buffer.alloc(attr.array.length * 4);
  for (let i = 0; i < attr.array.length; ++i) out.writeFloatLE(attr.array[i], i * 4);
  return out.toString('hex');
};
for (const kind of ['ascii', 'binary', 'binary_compressed', 'plain']) {
  const b = readFileSync(join(dir, kind + '.pcd'));
  const points = new PCDLoader().parse(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
  if (!points.isPoints) throw Error('expected Points');
  const g = points.geometry;
  console.log('R82_PCD_R188 ' + JSON.stringify({
    case: kind, revision: REVISION,
    wire: { bytes: b.length, sha256: createHash('sha256').update(b).digest('hex') },
    points: g.getAttribute('position').count, indexNull: g.index === null,
    position: hex(g.getAttribute('position')), normal: hex(g.getAttribute('normal')),
    color: hex(g.getAttribute('color')), uvAbsent: !g.hasAttribute('uv')
  }));
  g.dispose(); points.material.dispose();
}
