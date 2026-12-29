// Genuine pinned r188 VTKLoader valid ordinary legacy ASCII/BINARY comparison only.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),sha=b=>createHash("sha256").update(b).digest("hex");
const files=[
 ["examples/jsm/loaders/VTKLoader.js",30639,"b04a8c85f27ddfe0ba38b82a9a1d25362160b7393152127cf6f71c474bb991bc"],
 ["examples/jsm/libs/fflate.module.js",95583,"51f7e38ab3b2c7b4bb55f54922c4a1adbd2d634423671b73334e52b39c3501cd"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]];
for(const [n,l,h]of files){const b=readFileSync(resolve(root,n));assert.equal(b.length,l);assert.equal(sha(b),h);}
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js"))),{VTKLoader}=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/VTKLoader.js")));
assert.equal(THREE.REVISION,"188");
const Q=JSON.parse(readFileSync(new URL("./r96-vtk-import-expected.json",import.meta.url),"utf8"));assert.equal(Q.schema,"R96 independently authored legacy VTK triangle wire/packet test prospectus");
const fbits=a=>{const b=Buffer.alloc(a.length*4);a.forEach((v,i)=>b.writeFloatLE(v,4*i));return b.toString("hex");};
const ibits=a=>{const b=Buffer.alloc(a.length*4);a.forEach((v,i)=>b.writeUInt32LE(v,4*i));return b.toString("hex");};
const results=[];
for(const tag of Q.official){
 const v=Q.positives[tag],wire=Buffer.from(v.wire.hex,"hex");assert.equal(sha(wire),v.wire.sha256);assert.ok(wire.length>=250);
 const geometry=new VTKLoader().parse(wire.buffer.slice(wire.byteOffset,wire.byteOffset+wire.length));
 const p=geometry.getAttribute("position"),n=geometry.getAttribute("normal"),c=geometry.getAttribute("color");
 assert.equal(p.count,5);assert.equal(p.itemSize,3);assert.deepEqual([...p.array],Q.positions.flat());
 assert.ok(geometry.index);assert.deepEqual([...geometry.index.array],Q.indices);assert.equal(geometry.getAttribute("uv"),undefined);
 if(v.normal){assert.equal(n.itemSize,3);assert.equal(n.count,5);assert.deepEqual([...n.array],Q.normals.flat());}else assert.equal(n,undefined);
 if(v.colors){assert.equal(v.mode,"ASCII");assert.equal(c.itemSize,3);assert.equal(c.count,5);assert.deepEqual([...c.array],v.linearMathematical.flat());}else assert.equal(c,undefined);
 results.push({case:tag,wire:v.wire.hex,positions:fbits([...p.array]),indices:ibits([...geometry.index.array]),normals:n?fbits([...n.array]):null,rgb:c?fbits([...c.array]):null,noUv:true,vertices:5,triangles:2});geometry.dispose();
}
console.log("R96_VTK_OFFICIAL "+JSON.stringify({revision:188,scope:"valid ordinary legacy ASCII and big-endian binary indexed triangular POLYDATA positions, indices, authored normals and ASCII endpoint RGB only; no binary RGB, malformed-policy, caps, extra data, exporter or renderer parity",results}));
