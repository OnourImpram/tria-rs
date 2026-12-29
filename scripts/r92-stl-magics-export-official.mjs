// Genuine pinned Three.js r188 positive Magics-style STL parser, never exporter or renderer parity.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),sha=b=>createHash("sha256").update(b).digest("hex"),loader="examples/jsm/loaders/STLLoader.js";
for(const [n,bytes,h] of [[loader,10788,"a07441b8cd812faf8049741fe5e95373b19547e4038694753dfec26fe230a7eb"],["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]]){
 const b=readFileSync(resolve(root,n));assert.equal(b.length,bytes);assert.equal(sha(b),h);
}
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js"))),{STLLoader}=await import(pathToFileURL(resolve(root,loader)));
assert.equal(THREE.REVISION,"188");
const FACES=[[0,0,0,1,0,0,0,1,0],[1,0,0,1,1,0,0,1,0],[2,0,0,3,0,0,2,1,0]];
const cases=[["colored",FACES,[31,0x8000,0x7623],[13,97,222,173],"f4315b61d112ff3cbe604409c34e51e698e2fe22090ea0e04137efc9cb3ee50f"],["transparent",FACES.slice(0,2),[31,0x7623],[0,0,0,0],"1335d2fba97a5beb2048be2f2b49426061c08480e06f00f8c568f853a5398136"]];
const linear=v=>v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4),results=[];
for(const [name,faces,attrs,def,digest]of cases){
 const b=Buffer.alloc(84+50*faces.length);b.write("Tria.rs binary",0);b.write("COLOR=",14);b.set(def,20);b.writeUInt32LE(faces.length,80);
 faces.forEach((f,i)=>{[0,0,1,...f].forEach((x,j)=>b.writeFloatLE(x,84+50*i+4*j));b.writeUInt16LE(attrs[i],84+50*i+48);});assert.equal(sha(b),digest);
 const mesh=new STLLoader().parse(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));const p=[...mesh.getAttribute("position").array],n=[...mesh.getAttribute("normal").array],rgb=[...mesh.getAttribute("color").array];
 assert.equal(mesh.index,null);assert.equal(mesh.hasColors,true);assert.equal(mesh.alpha,def[3]/255);assert.deepEqual(p,faces.flat());assert.deepEqual(n,Array.from({length:faces.length*3},()=>[0,0,1]).flat());
 attrs.forEach((w,i)=>{const c=w&0x8000?def.slice(0,3).map(x=>x/255):[w&31,(w>>5)&31,(w>>10)&31].map(x=>x/31);for(let j=0;j<3;j++)for(let k=0;k<3;k++)assert.ok(Math.abs(rgb[i*9+j*3+k]-linear(c[k]))<1e-6);});
 results.push({case:name,wire:b.toString("hex"),positions:p,normals:n,linearRgb:rgb,alpha:mesh.alpha,nonIndexed:true});mesh.dispose();
}
console.log("R92_STL_MAGICS_OFFICIAL "+JSON.stringify({revision:188,scope:"positive Magics-style binary STL parser only; exact ordered positions/normals, scoped sRGB to linear RGB and global alpha; no exporter, other conventions or renderer parity",results}));
