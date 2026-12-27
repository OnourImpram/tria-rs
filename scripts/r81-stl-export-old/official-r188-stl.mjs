import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
const root=resolve(process.argv[2]),expected=JSON.parse(readFileSync(process.argv[3]));
const M=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);
const {STLExporter}=await import(pathToFileURL(resolve(root,"examples/jsm/exporters/STLExporter.js")).href);
assert.equal(M.REVISION,"188");
const p=[1,2,3,3,2,3,1,5,3,1,2,7,10,11,12],i=[2,0,1,0,3,1,2,1,0];
for(const [label,positions,indices,key] of [
 ["indexed",p,i,"ordinary"],
 ["edited",[1,2,3,4,2,3,1,5,3,1,2,7,10,11,12],i,"edited"],
 ["single",p,[2,0,1],"single"],
 ["nonindexed",i.flatMap(j=>p.slice(3*j,3*j+3)),null,"ordinary"],
]){
 const g=new M.BufferGeometry();g.setAttribute("position",new M.Float32BufferAttribute(positions,3));
 if(indices!==null)g.setIndex(indices);
 const mesh=new M.Mesh(g,new M.MeshBasicMaterial());mesh.updateMatrixWorld(true);
 const out=new STLExporter().parse(mesh,{binary:true});assert.ok(out instanceof DataView);
 const got=Buffer.from(out.buffer,out.byteOffset,out.byteLength),want=Buffer.from(expected[key].hex,"hex");
 assert.equal(got.length,want.length);assert.deepEqual(got.subarray(0,80),Buffer.alloc(80));
 const n=got.readUInt32LE(80);assert.equal(n,want.readUInt32LE(80));
 for(let off=84;off<got.length;off+=50){
  for(let j=0;j<12;j++){const a=got.readFloatLE(off+j*4),b=want.readFloatLE(off+j*4);assert.ok(Number.isFinite(a));assert.equal(a===0?0:a,b===0?0:b);}
  assert.equal(got.readUInt16LE(off+48),0);
 }
 console.log("R81_STL_EXPORT_R188 "+JSON.stringify({case:label,revision:M.REVISION,bytes:got.length,sha256:createHash("sha256").update(got).digest("hex"),hex:got.toString("hex"),count:n,payloadExact:got.subarray(80).equals(want.subarray(80)),semanticExact:true}));
 g.dispose();mesh.material.dispose();
}
