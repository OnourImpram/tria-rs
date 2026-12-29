// Genuine pinned Three.js r188 PLYLoader positive vertex-only observations.
// Edge connectivity is explicitly NOT retained by r188; no exporter parity.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]);
const {PLYLoader}=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/PLYLoader.js")));
const {REVISION}=await import(pathToFileURL(resolve(root,"build/three.module.js")));
assert.equal(REVISION,"188");
const q=JSON.parse(readFileSync(new URL("./r94-ply-edge-export-expected.json",import.meta.url),"utf8"));
const plain=Buffer.from(q.wires.plain.hex,"hex"),colored=Buffer.from(q.wires.colored.hex,"hex");
const decl=Buffer.from("element edge 5\nproperty uint vertex1\nproperty uint vertex2\n");
const at=colored.indexOf(decl);assert.ok(at>0);const vertices=Buffer.concat([colored.subarray(0,at),colored.subarray(at+decl.length,colored.length-40)]);
const bits=a=>{if(!a)return null;const b=Buffer.alloc(a.array.length*4);for(let i=0;i<a.array.length;i++)b.writeFloatLE(a.array[i],i*4);return b.toString("hex");};
const rows=[];
for(const [name,b,color] of [["edge-plain",plain,false],["edge-colored",colored,true],["vertex-only-colored",vertices,true]]){
 const g=new PLYLoader().parse(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));
 const p=bits(g.getAttribute("position")),n=bits(g.getAttribute("normal")),uv=bits(g.getAttribute("uv")),rgb=bits(g.getAttribute("color"));
 assert.equal(p,q.official.positionBits);assert.equal(n,q.official.normalBits);assert.equal(uv,q.official.fileUvBits);
 assert.equal(rgb,color?q.official.linearRgbBits:null);
 assert.equal(g.getIndex(),null);assert.equal(g.getAttribute("position").count,5);
 rows.push({case:name,wire:b.toString("hex"),positions:p,normals:n,fileUV:uv,linearRgb:rgb,index:null,vertices:5});
}
console.log("R94_PLY_EDGES_OFFICIAL "+JSON.stringify({revision:188,scope:"ordinary valid PLY vertex streams only; r188 ignores edge connectivity; no edge exporter, alpha or renderer parity",results:rows}));
