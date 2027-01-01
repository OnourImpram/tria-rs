// Actual official Euler implementation; consumes the exact native f32 source words.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import crypto from 'node:crypto';

const [pkg, raw] = process.argv.slice(2);
if (!pkg || !raw) throw Error('usage: node reference.mjs extracted/package native.stdout');
const pin = '1ef0d4bd26e43c263223bbfef06263d2b44b18e1821072e06064d08680660f27';
const source = path.join(pkg, 'src/math/Euler.js');
if (crypto.createHash('sha256').update(fs.readFileSync(source)).digest('hex') !== pin) throw Error('Euler.js pin mismatch');
if (JSON.parse(fs.readFileSync(path.join(pkg, 'package.json'))).version !== '0.188.0') throw Error('wrong Three version');
const { Euler } = await import(pathToFileURL(source));
const { Matrix4 } = await import(pathToFileURL(path.join(pkg, 'src/math/Matrix4.js')));
const read = h => {
  const b = Buffer.alloc(4);
  b.writeUInt32LE(parseInt(h, 16));
  return b.readFloatLE();
};
let seen = new Set(), records = [];
for (const line of fs.readFileSync(raw, 'utf8').split('\n')) {
  const i = line.indexOf('R106_EULER ');
  if (i < 0) continue;
  const [, name, order, sign, ...words] = line.slice(i).split(' ');
  if (words.length !== 12 || words.some(x => !/^[a-f0-9]{8}$/.test(x))) throw Error('wrong native record');
  const key = [name, order, sign].join(':');
  if (seen.has(key)) throw Error('duplicate ' + key);
  seen.add(key);
  const [a,d,g,b,e,h,c,f,j] = words.slice(0,9).map(read);
  const m = new Matrix4().set(a,b,c,0,d,e,f,0,g,h,j,0,0,0,0,1);
  const result = new Euler().setFromRotationMatrix(m, order);
  records.push({key, source: words.slice(0,9), angles:[result.x,result.y,result.z]});
}
if (records.length !== 84) throw Error('wrong record count ' + records.length);
console.log(JSON.stringify({version:'0.188.0', sourceSha256:pin, records}));
