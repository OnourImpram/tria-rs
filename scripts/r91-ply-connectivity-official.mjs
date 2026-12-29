// Current immutable official Three.js r188 positive ordinary PLY parser only.
// No claim about malformed list rejection, Tria strip conventions or render parity.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),sha=b=>createHash("sha256").update(b).digest("hex");
const loader="examples/jsm/loaders/PLYLoader.js";
for(const [name,bytes,h]of [
 [loader,22857,"f6890c15fd623e7aa5130ddff91694771600499225a87f3c45541be6744fcf9f"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]
]){
 const b=readFileSync(resolve(root,name));assert.equal(b.length,bytes);assert.equal(sha(b),h);
}
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js")));
const {PLYLoader}=await import(pathToFileURL(resolve(root,loader)));
assert.equal(THREE.REVISION,"188");
const results=[],positions=[0,0,0,1,0,0,0,1,0],indices=[0,1,2];
const header=f=>Buffer.from(`ply\nformat ${f} 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nend_header\n`);
for(const [name,format,gold]of [
 ["clean-ascii","ascii","63b20ee04952175933ef1fb50ad90c6e1cd47c3f66106e9a0a51d88941e9abd8"],
 ["clean-le","binary_little_endian","7d5de24d2c59cddef20c4863b17b42804dcab225620017016c02a8aa779a29a0"],
 ["clean-be","binary_big_endian","f7dddb053eec29a791d360c54b05d6d9a38f071c335c4d778644842479b368be"]
]){
 let body;
 if(format==="ascii")body=Buffer.from("0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n");
 else{
  body=Buffer.alloc(49);const big=name==="clean-be";
  positions.forEach((v,i)=>big?body.writeFloatBE(v,i*4):body.writeFloatLE(v,i*4));
  body[36]=3;indices.forEach((v,i)=>big?body.writeUInt32BE(v,37+4*i):body.writeUInt32LE(v,37+4*i));
 }
 const wire=Buffer.concat([header(format),body]);assert.equal(sha(wire),gold);
 const g=new PLYLoader().parse(wire.buffer.slice(wire.byteOffset,wire.byteOffset+wire.byteLength));
 const pos=[...g.getAttribute("position").array],ix=[...g.getIndex().array];assert.deepEqual(pos,positions);assert.deepEqual(ix,indices);
 assert.equal(g.getAttribute("position").count,3);assert.equal(g.getIndex().count,3);
 results.push({case:name,wire:wire.toString("hex"),positions:pos,indices:ix});g.dispose();
}
console.log("R91_PLY_OFFICIAL "+JSON.stringify({revision:188,scope:"positive ordinary triangle ASCII/little-endian/big-endian PLY only; exact positions and indices; no malformed, tristrip or renderer parity",results}));
