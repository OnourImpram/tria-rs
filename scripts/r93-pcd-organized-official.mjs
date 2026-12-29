// Genuine pinned Three.js r188 PCDLoader positive parser only.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),sha=b=>createHash("sha256").update(b).digest("hex");
const names=[
 ["examples/jsm/loaders/PCDLoader.js",16733,"5931640bfcba801effbf6d6c5e73fdb318488d310dff14bf46aea016e867bf79"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]
];
for(const [n,l,h] of names){const b=readFileSync(resolve(root,n));assert.equal(b.length,l);assert.equal(sha(b),h);}
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js"))),{PCDLoader}=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/PCDLoader.js")));
assert.equal(THREE.REVISION,"188");
const fixture=JSON.parse(readFileSync(new URL("./r93-pcd-organized-expected.json",import.meta.url),"utf8"));
assert.equal(fixture.schema,"r93-organized-pcd-authored-oracle-v1");
const POS=[-1,0,.5,1,-0,.25,-1,0,.5,.25,.75,-.5,.5,-.5,.125,-.25,.625,-.25],N=[0,0,1,0,1,0,1,0,0,-1,0,0,0,-1,0,0,0,-1];
const C=[1,0,0,0,1,0,0,0,1,1,1,1,1,1,0,0,1,1];
const bits=a=>{const b=Buffer.alloc(4*a.length);a.forEach((x,i)=>b.writeFloatLE(x,4*i));return b.toString("hex");};
const results=[];
for(const mode of ["ascii","binary","binary_compressed"])for(const shape of ["3x2","2x3"]){
 const tag=mode+"-"+shape,row=fixture.wires[tag],b=Buffer.from(row.hex,"hex");
 assert.equal(b.length,row.bytes);assert.equal(sha(b),row.sha256);
 const points=new PCDLoader().parse(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)),g=points.geometry;
 assert.equal(g.index,null);assert.equal(g.getAttribute("position").count,6);
 const p=[...g.getAttribute("position").array],n=[...g.getAttribute("normal").array],c=[...g.getAttribute("color").array];
 assert.deepEqual(p,POS);assert.deepEqual(n,N);assert.deepEqual(c,C);
 results.push({case:tag,wire:row.hex,positionBits:bits(p),normalBits:bits(n),rgbBits:bits(c),nonIndexed:true,points:6});
 g.dispose();points.material.dispose();
}
console.log("R93_PCD_ORGANIZED_OFFICIAL "+JSON.stringify({revision:188,scope:"positive ordinary consistent organized PCD parser in original file order; no grid metadata, rejection policy, renderer or exporter parity",results}));
