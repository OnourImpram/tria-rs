// Genuine pinned r188 DDSLoader preserves compressed blocks, not decoded RGBA.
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
  'examples/jsm/loaders/DDSLoader.js':'c0ebc0ccd6ab51852958f2fcd5b04d99c550b016c750b87c94e96e50460f9301',
};
for(const [n,digest] of Object.entries(pins)) assert.equal(sha(fs.readFileSync(path.join(packageDir,n))),digest);
const {REVISION,RGBA_S3TC_DXT5_Format}=await import(pathToFileURL(path.resolve(packageDir,'build/three.module.js')).href);
const {DDSLoader}=await import(pathToFileURL(path.resolve(packageDir,'examples/jsm/loaders/DDSLoader.js')).href);
assert.equal(REVISION,'188');
assert.equal(RGBA_S3TC_DXT5_Format,33779);
const ob=fs.readFileSync(oracleFile),o=JSON.parse(ob),rows=[];
for(const name of ['one','crop','tiny','rows','endpoints']) {
  const s=o.samples[name],raw=fs.readFileSync(path.join(fixtureDir,name+'.dds'));
  assert.equal(raw.length,s.wireBytes); assert.equal(sha(raw),s.wireSha256);
  const d=new DDSLoader().parse(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),true);
  assert.equal(d.width,s.width);assert.equal(d.height,s.height);assert.equal(d.format,33779);
  assert.equal(d.isCubemap,false);assert.equal(d.mipmapCount,1);assert.equal(d.mipmaps.length,1);
  const m=d.mipmaps[0], blocks=Buffer.from(m.data);
  assert.equal(m.width,s.width);assert.equal(m.height,s.height);
  assert.equal(blocks.length,Math.ceil(s.width/4)*Math.ceil(s.height/4)*16);
  assert.deepEqual(blocks,raw.subarray(128));assert.equal(blocks.toString('hex'),s.blocksHex);
  rows.push({name,width:d.width,height:d.height,format:d.format,isCubemap:d.isCubemap,mipCount:d.mipmapCount,wireSha256:sha(raw),blocksHex:blocks.toString('hex')});
}
console.log(JSON.stringify({scope:'genuine r188 DXT5 single-level dimensions and compressed blocks only',revision:'188',oracleSha256:sha(ob),rows}));
