// Genuine pinned Three.js r188 XYZLoader: valid ordinary parsing only.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),sha=b=>createHash("sha256").update(b).digest("hex");
const files=[
 ["examples/jsm/loaders/XYZLoader.js",3352,"7ac5b00a247578a07752bdabdae82b428f31b9178ff78e113ac3fef3d85e3c35"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]];
for(const [n,l,h]of files){const b=readFileSync(resolve(root,n));assert.equal(b.length,l);assert.equal(sha(b),h);}
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js"))),{XYZLoader}=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/XYZLoader.js")));
assert.equal(THREE.REVISION,"188");
const Q=JSON.parse(readFileSync(new URL("./r95-xyz-import-expected.json",import.meta.url),"utf8"));assert.equal(Q.schema,"r95-xyz-import-authored-oracle-v1");
const bits=a=>{const b=Buffer.alloc(a.length*4);a.forEach((v,i)=>b.writeFloatLE(v,4*i));return b.toString("hex");};
const results=[];
for(const tag of ["plain","endpoints","midtones"]){
 const v=Q.positives[tag],wire=Buffer.from(v.xyz.hex,"hex");assert.equal(sha(wire),v.xyz.sha256);
 const g=new XYZLoader().parse(wire.toString("ascii"));assert.equal(g.index,null);assert.equal(g.getAttribute("position").count,5);
 assert.deepEqual([...g.getAttribute("position").array],Q.positions.flat());assert.equal(g.getAttribute("normal"),undefined);assert.equal(g.getAttribute("uv"),undefined);
 const c=g.getAttribute("color");if(tag==="plain")assert.equal(c,undefined);
 else{assert.equal(c.count,5);assert.equal(c.itemSize,3);for(let i=0;i<15;i++){const expected=v.linearMathematical.flat()[i],actual=c.array[i];assert.ok(Math.abs(expected-actual)<=Q.officialMidtoneTolerance);if(tag==="endpoints")assert.equal(actual,expected);}}
 results.push({case:tag,wire:v.xyz.hex,positions:bits([...g.getAttribute("position").array]),rgb:c?bits([...c.array]):null,nonIndexed:true,noNormal:true,noUv:true,points:5});g.dispose();
}
console.log("R95_XYZ_OFFICIAL "+JSON.stringify({revision:188,scope:"valid ordinary XYZ/XYZRGB positions and optional linear RGB only; no malformed-policy, caps, alpha, index, normal, UV, exporter or renderer parity",results}));
