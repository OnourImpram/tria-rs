// Original authored PCD bytes. Genuine r188 PCDLoader only for valid LF cases.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const [packageDir, fixtureDir, oracleFile] = process.argv.slice(2);
assert.equal(process.argv.length,5);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const pins = {
  'package.json':'6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196',
  'LICENSE':'8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc',
  'build/three.module.js':'39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d',
  'build/three.core.js':'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7',
  'examples/jsm/loaders/PCDLoader.js':'5931640bfcba801effbf6d6c5e73fdb318488d310dff14bf46aea016e867bf79',
};
for (const [file,digest] of Object.entries(pins)) assert.equal(sha(fs.readFileSync(path.join(packageDir,file))),digest);
const {REVISION}=await import(pathToFileURL(path.resolve(packageDir,'build/three.module.js')).href);
const {PCDLoader}=await import(pathToFileURL(path.resolve(packageDir,'examples/jsm/loaders/PCDLoader.js')).href);
assert.equal(REVISION,'188');
const oracleBytes=fs.readFileSync(oracleFile);const o=JSON.parse(oracleBytes);
const rows=[];
for(const name of ['plain-ascii','plain-binary','rgb-u-ascii','rgb-u-binary','rgb-f-ascii','rgb-f-binary']) {
  const spec=o.files[name], raw=fs.readFileSync(path.join(fixtureDir,name+'.pcd'));
  assert.equal(raw.length,spec.bytes);assert.equal(sha(raw),spec.sha256);
  const points=new PCDLoader().parse(raw.buffer.slice(raw.byteOffset, raw.byteOffset+raw.byteLength));
  assert.equal(points.isPoints,true);const geom=points.geometry;
  assert.equal(geom.index,null);assert.deepEqual(Array.from(geom.getAttribute('position').array),o.positions);
  const normals=geom.getAttribute('normal'),rgb=geom.getAttribute('color');
  if(spec.colored){
    assert.deepEqual(Array.from(normals.array),o.normals);
    assert.equal(rgb.itemSize,3);assert.equal(rgb.array.length,o.rgb.length);
    for(let i=0;i<o.rgb.length;i++) assert.ok(Math.abs(rgb.array[i]-o.rgb[i])<=1e-6,`${name} linear RGB ${i}`);
  }else {assert.equal(normals,undefined);assert.equal(rgb,undefined);}
  assert.equal(geom.getAttribute('uv'),undefined);
  rows.push({name,bytes:raw.length,sha256:sha(raw),positions:Array.from(geom.getAttribute('position').array),normals:normals?Array.from(normals.array):[],rgb:rgb?Array.from(rgb.array):[],nonindexed:true,points:true,uvAbsent:true});
}
console.log(JSON.stringify({scope:'genuine r188 valid ordinary LF PCD xyz/normal/linear RGB only',revision:'188',oracleSha256:sha(oracleBytes),rows}));
