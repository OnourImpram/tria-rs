// R113 retained glTF base TANGENT.w (glTF 2.0.1 section 3.7.2.1).
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Asset, initTriaSync as initAsset} from "../src/gpu.ts";
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const fixture=readFileSync(new URL("../../../crates/tria/tests/r113-tangent-handedness.tsv",import.meta.url),"utf8");
const lines=fixture.trimEnd().split("\n");
assert.equal(lines.shift(),"case\tgroup\tdesired\told\texport\tmorph\tjson\tbin\tglb");
const rows=lines.map(line=>{
 const [name,group,desired,old,exported,morph,json,bin,glb]=line.split("\t");
 return {name,group,desired,old,exported,morph:morph==="morph",json:Buffer.from(json,"hex").toString("utf8"),bin:Buffer.from(bin,"hex"),glb:Buffer.from(glb,"hex")};
});
assert.equal(rows.length,37);
const healthy=rows.find(r=>r.name==="f32-positive");
const opts={name:"actual",lights:false};
function state(e) {
 return {ids:e.scene.ids(),stats:e.telemetry(),glb:Buffer.from(e.exportGlb({camera:false,animations:true}))};
}
function carrier(wire) {
 const src=new Uint8Array(wire.length+9).fill(0xa5),view=src.subarray(3,3+wire.length);view.set(wire);
 const before=Buffer.from(src);return {view,finish:()=>{assert.deepEqual(Buffer.from(src),before);src.fill(0);}};
}
async function load(e,r,route) {
 const c=carrier(route==="glb"?r.glb:r.bin);let calls=0;
 try {
  if(route==="glb")return await e.models.loadGlb(c.view,opts);
  return await e.models.loadGltf(r.json,uri=>{assert.equal(uri,"tangent.bin");calls++;return c.view;},opts);
 } finally {
  assert.equal(calls,route==="glb"?0:1);c.finish();
 }
}
function exported(e,m,r) {
 assert.ok(Number.isInteger(m.find(r.name)));
 const wire=Buffer.from(e.exportGlb({camera:false,animations:true}));
 assert.equal(wire.toString("ascii",0,4),"glTF");assert.equal(wire.readUInt32LE(8),wire.length);
 const n=wire.readUInt32LE(12),doc=JSON.parse(wire.toString("utf8",20,20+n)),bin=wire.subarray(28+n);
 const node=doc.nodes.find(x=>x.name===r.name);assert.ok(node);
 const p=doc.meshes[node.mesh].primitives[0];
 function bits(i,width,type) {
  const a=doc.accessors[i],v=doc.bufferViews[a.bufferView];
  assert.equal(a.componentType,5126);assert.equal(a.type,type);assert.equal(a.count,3);assert.ok(!a.normalized);
  return Array.from({length:3*width},(_,j)=>bin.readUInt32LE((v.byteOffset??0)+(a.byteOffset??0)+Math.floor(j/width)*(v.byteStride??4*width)+4*(j%width)));
 }
 if(r.morph)assert.deepEqual(bits(p.targets[0].TANGENT,3,"VEC3"),[0,0x3e800000,0,0,0x3e800000,0,0,0x3e800000,0]);
 else assert.equal(p.targets,undefined);
 if(p.attributes.TANGENT===undefined)return "ok:-";
 const w=bits(p.attributes.TANGENT,4,"VEC4");
 for(let i=0;i<w.length;i+=4)assert.deepEqual(w.slice(i,i+3),[0x3f800000,0,0]);
 return "ok:"+[w[3],w[7],w[11]].map(x=>x.toString(16).padStart(8,"0")).join(",");
}
function fnv(b) {
 let h=0xcbf29ce484222325n;
 for(const v of b)h=BigInt.asUintN(64,(h^BigInt(v))*0x100000001b3n);
 return h.toString(16).padStart(16,"0");
}
async function one(r,route) {
 const e=new Asset(24,24),ref=new Asset(24,24);
 try {
  if(r.group!=="healthy"){await load(e,healthy,route);await load(ref,healthy,route);}
  const before=r.group==="healthy"?null:state(e);let model,error;
  try{model=await load(e,r,route);}catch(ex){error=ex;}
  if(error!==undefined){
   assert.notEqual(r.group,"healthy");assert.equal(model,undefined);
   assert.equal(String(error),"Error: invalid asset: "+r.desired.slice(5));
   assert.deepEqual(state(e),before);
   const a=await load(e,healthy,route),b=await load(ref,healthy,route);
   assert.equal(a.find(healthy.name),b.find(healthy.name));
   assert.deepEqual(state(e),state(ref));
   return r.desired;
  }
  assert.notEqual(r.group,"deny");
  if(before!==null)assert.notDeepEqual(state(e),before);
  const got=exported(e,model,r);assert.equal(got,r.exported);
  return got;
 }finally{e.dispose();ref.dispose();}
}
for(const [group,label,count] of [["healthy","controls",16],["deny","prior denials",7],["target","required",14]]) {
 test("R113 retained tangent "+label,async()=>{
  const selected=rows.filter(r=>r.group===group);assert.equal(selected.length,count);
  let divergences=0;
  for(const r of selected){
   const json=await one(r,"json"),glb=await one(r,"glb");assert.equal(json,glb);
   console.log("R113_TANGENT_WEB "+[r.name,r.group,r.glb.length,fnv(r.glb),glb].join("\t"));
   divergences+=Number(glb!==(r.group==="healthy"?r.exported:r.desired));
  }
  assert.equal(divergences,0,"R113_TANGENT_SIGN_REQUIRED");
 });
}
