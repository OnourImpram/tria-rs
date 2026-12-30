// R97 test-first: one bounded node-scoped multi-attachment replacement; no multi-node or GPU-render claim.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const API="replaceParts",RAW="replace_node_part_bindings",ALL=0xffffffff,HIGH=0x80000000,W=96,H=72;
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=x=>console.log("R97_PART_BATCH_WEB "+JSON.stringify(x));
const triangle=x=>[x-.25,-.25,0,x+.25,-.25,0,x,.25,0];
const row=(partIndex,geometryId,materialId,layerMask)=>({partIndex,geometryId,materialId,layerMask});
const centers=[[24,54],[72,54],[24,18],[72,18]];
function literal(bits){
 const b=Buffer.alloc(W*H*4);for(let i=3;i<b.length;i+=4)b[i]=255;
 centers.forEach(([cx,cy],i)=>{if(!(bits&(1<<i)))return;let n=0;
  for(let y=cy-6;y<cy+6;y++)for(let x=cx-6;x<cx+6;x++){
   const dx=2*x+1-2*cx,dy=2*y+1-2*cy;if(2*Math.abs(dx)<dy+12){b.set(i%2?GREEN:RED,(y*W+x)*4);n++;}
  }assert.equal(n,72);
 });return b;
}
function doc(){
 const arrays=[triangle(-1),triangle(1)],parts=arrays.map(a=>{const b=Buffer.alloc(a.length*4);a.forEach((v,i)=>b.writeFloatLE(v,i*4));return b;});
 const bin=Buffer.concat(parts);
 return {asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],buffers:[{byteLength:bin.length,uri:"data:application/octet-stream;base64,"+bin.toString("base64")}],
 bufferViews:parts.map((b,i)=>({buffer:0,byteOffset:i*parts[0].length,byteLength:b.length})),
 accessors:arrays.map((a,i)=>{const axes=[0,1,2].map(j=>a.filter((_,k)=>k%3===j));return {bufferView:i,componentType:5126,count:3,type:"VEC3",min:axes.map(v=>Math.min(...v)),max:axes.map(v=>Math.max(...v))};}),
 materials:[RED,GREEN].map((c,i)=>({name:["Red","Green"][i],pbrMetallicRoughness:{baseColorFactor:c.map(v=>v/255)},extensions:{KHR_materials_unlit:{}}})),
 meshes:[{primitives:[{attributes:{POSITION:0},material:0},{attributes:{POSITION:1},material:1}]}],
 nodes:[{name:"panel",mesh:0,translation:[0,-.75,0]},{name:"peer",mesh:0,translation:[0,.75,0]}],scenes:[{nodes:[0,1]}],scene:0};
}
function legacy(e,n){const g=e.scene.getGeometries(n),m=e.scene.getMaterials(n),l=e.scene.getDrawLayerMasks(n);assert.equal(g.length,m.length);assert.equal(g.length,l.length);return g.map((v,i)=>row(i,v,m[i],l[i]));}
const current=f=>({ids:f.e.scene.ids(),nodes:[f.a,f.b,f.group].map(n=>f.e.scene.get(n)),rows:[f.a,f.b,f.group].map(n=>legacy(f.e,n)),camera:f.e.camera.getOrthographicBounds(),active:f.e.scene.getActiveDrawLayerMask(),telemetry:f.e.telemetry(),glb:Buffer.from(f.e.exportGlb({camera:false})).toString("hex")});
function frame(f,bits){const raw=Buffer.from(f.e.renderCpu());assert.deepEqual(raw,literal(bits));const runs=[];for(let i=0;i<raw.length;i+=4){const c=raw[i]===255?1:raw[i+1]===255?2:0;if(runs.length&&runs.at(-1)[0]===c)runs.at(-1)[1]++;else runs.push([c,1]);}return {bytes:raw.length,sha256:sha(raw),runs};}
async function fixture(t,Engine,multi){
 const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
 let a,b,group,g,m;
 if(multi){
  const model=await e.models.loadGltf(doc(),()=>{throw Error("unexpected external dependency");});a=model.find("panel");b=model.find("peer");group=model.root;g=e.scene.getGeometries(a);m=e.scene.getMaterials(a);
 }else{
  g=[e.geometries.create({positions:triangle(-1)}),e.geometries.create({positions:triangle(1)})];
  m=[e.materials.create({unlit:true,baseColor:[1,0,0,1]}),e.materials.create({unlit:true,baseColor:[0,1,0,1]})];
  group=e.scene.addGroup("group");a=e.scene.addMesh("panel",g[0],m[0],{parent:group,position:[0,-.75,0]});b=e.scene.addMesh("peer",g[1],m[1],{parent:group,position:[0,.75,0]});
 }
 assert.ok([a,b,group].every(Number.isInteger));assert.deepEqual(g,[0,1]);assert.deepEqual(m,[0,1]);assert.equal(new Set([a,b,group]).size,3);
 e.scene.setDrawLayerMask(a,1);e.scene.setDrawLayerMask(b,2);if(multi)e.scene.setDrawLayerMaskAt(a,1,HIGH);e.scene.setActiveDrawLayerMask(ALL);
 const base=multi?[row(0,0,0,1),row(1,1,1,HIGH)]:[row(0,0,0,1)],peer=multi?[row(0,0,0,2),row(1,1,1,2)]:[row(0,1,1,2)];
 assert.deepEqual(legacy(e,a),base);assert.deepEqual(legacy(e,b),peer);assert.deepEqual(legacy(e,group),[]);
 const f={e,a,b,group,g,m,multi,base,peer,bits:multi?15:9};f.gold={ids:[group,a,b],panel:base,peer,rgba:frame(f,f.bits),glb:Buffer.from(e.exportGlb({camera:false})).toString("hex")};return f;
}
const useRows=(f,k,id)=>f.e.scene.resourceUses(k,id,3,f.multi?4:2);
const words=rows=>rows.flatMap(r=>[r.partIndex,r.geometryId,r.materialId,r.layerMask]);
const useRow=(nodeId,partIndex,layerMask)=>({nodeId,partIndex,layerMask});
const ordered=v=>Array.isArray(v)?v.map(ordered):v!==null&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,ordered(v[k])])):v;
const gd=g=>sha(Buffer.from(JSON.stringify(ordered(g))));
function retained(f){
 assert.deepEqual(f.e.scene.partBindings(f.a, f.base.length, 4),f.base);
 const old=useRows(f,"geometry",f.g[0]);assert.deepEqual(old,f.multi?[useRow(f.a,0,1),useRow(f.b,0,2)].sort((a,b)=>a.nodeId-b.nodeId):[useRow(f.a,0,1)]);
 return old;
}
function clone(f){for(let i=0;i<2;i++){assert.equal(f.e.geometries.clone(f.g[i]),i+2);assert.equal(f.e.materials.clone(f.m[i]),i+2);}}
const desired=f=>f.multi?[row(0,2,2,HIGH),row(1,3,3,0)]:[row(0,2,2,0)];
const packet=f=>f.multi?Uint32Array.of(1,3,3,0,0,2,2,HIGH):Uint32Array.of(0,2,2,0);
function absent(f,Raw,entry,c){
 const types=[typeof f.e.scene[API],typeof Raw.prototype[RAW]];
 if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);
 const before=current(f);assert.throws(()=>f.e.scene[API](f.a,Uint32Array.of(0,0,0,1),f.base.length),TypeError);
 assert.deepEqual(current(f),before);
 const r=new Raw(W,H);try{
  const g=r.primitive_geometry("box"),before=[...r.geometry_attributes_snapshot(g,65536)];
  assert.throws(()=>r[RAW](0,Uint32Array.of(0,g,0,1),1),TypeError);
  assert.deepEqual([...r.geometry_attributes_snapshot(g,65536)],before);
 }finally{r.free();}
 mark({entry,case:c+"-absent",goldDigest:gd(f.gold),types,unchanged:true,errorClass:"TypeError",rawErrorClass:"TypeError"});
 assert.fail("R97_PART_BATCH_REQUIRED");
}
for(const [entry,Engine,Raw,multi]of [["CPU",Base,BaseRaw,false],["GPU-capable CPU",Asset,AssetRaw,true]]){
 test(entry+": R97 existing one-part atomic call cannot transact a sequence",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f,oldUses=retained(f);clone(f);
  const held=e.scene.partBindings(f.a,f.base.length,8);
  const before=current(f);
  assert.equal(e.scene.replacePart(f.a,0,2,2,HIGH,f.base.length),e.scene);
  const later=multi?1:0;
  assert.throws(()=>e.scene.replacePart(f.a,later,multi?3:2,ALL,0,f.base.length));
  const partial=f.base.map((r,i)=>i===0?row(0,2,2,HIGH):r);
  assert.deepEqual(legacy(e,f.a),partial);assert.deepEqual(legacy(e,f.b),f.peer);
  assert.deepEqual(useRows(f,"geometry",2),[useRow(f.a,0,HIGH)]);
  assert.deepEqual(held,f.base);assert.deepEqual(e.telemetry(),before.telemetry);
  e.scene.replacePart(f.a,0,0,0,1,f.base.length);assert.deepEqual(current(f),before);
  for(const r of desired(f))e.scene.replacePart(f.a,r.partIndex,r.geometryId,r.materialId,r.layerMask,f.base.length);
  const manual=desired(f);assert.deepEqual(legacy(e,f.a),manual);
  const manualGlb=Buffer.from(e.exportGlb({camera:false})).toString("hex");
  const manualFrame=frame(f,multi?13:8);
  mark({entry,case:"control",gold:f.gold,oldUses,partial,manual,manualGlb,manualFrame,oldLateFailurePartial:true,oldSingleAtomic:true,wholeNodePartCountRetained:true,peer:true,oldOwned:true});
 });
 test(entry+": R97 one batch matches the complete manual final state",async t=>{
  const f=await fixture(t,Engine,multi),r=await fixture(t,Engine,multi),{e}=f;absent(f,Raw,entry,"atomic");
  const held=e.scene.partBindings(f.a,f.base.length,4),heldUses=retained(f);
  clone(f);clone(r);
  const before=current(f),raw=Raw.prototype[RAW],q=packet(f);let calls=0;
  try{
   Raw.prototype[RAW]=function(n,p,cap){calls++;assert.equal(n,f.a);assert.equal(cap,f.base.length);assert.ok(p instanceof Uint32Array);assert.notEqual(p,q);assert.notEqual(p.buffer,q.buffer);assert.deepEqual([...p],[...q]);return raw.call(this,n,p,cap);};
   assert.equal(e.scene[API](f.a,q,f.base.length),e.scene);assert.equal(calls,1);
  }finally{Raw.prototype[RAW]=raw;}
  for(const v of desired(r))r.e.scene.replacePart(r.a,v.partIndex,v.geometryId,v.materialId,v.layerMask,r.base.length);
  const updated=desired(f);assert.deepEqual(legacy(e,f.a),updated);assert.deepEqual(legacy(e,f.b),f.peer);
  assert.deepEqual(e.scene.partBindings(f.a,f.base.length,8),updated);assert.deepEqual(held,f.base);
  assert.deepEqual(useRows(f,"geometry",2),[useRow(f.a,0,multi?HIGH:0)]);
  if(multi)assert.deepEqual(useRows(f,"material",3),[useRow(f.a,1,0)]);
  assert.deepEqual(heldUses,multi?[useRow(f.a,0,1),useRow(f.b,0,2)].sort((a,b)=>a.nodeId-b.nodeId):[useRow(f.a,0,1)]);
  q.fill(ALL);assert.deepEqual(legacy(e,f.a),updated);
  assert.deepEqual(current(f),current(r));assert.deepEqual(e.telemetry(),before.telemetry);
  const noOp=current(f);assert.equal(e.scene[API](f.a,words(updated),4096),e.scene);assert.deepEqual(current(f),noOp);
  if(multi){
   assert.equal(e.scene[API](f.a,[1,1,1,0],2),e.scene);
   assert.deepEqual(legacy(e,f.a),[updated[0],row(1,1,1,0)]);
   assert.equal(e.scene[API](f.a,[1,3,3,0],2),e.scene);assert.deepEqual(current(f),noOp);
  }
  const glb=Buffer.from(e.exportGlb({camera:false})).toString("hex"),changed=frame(f,multi?13:8);
  assert.deepEqual(changed,frame(r,multi?13:8));
  const hit=e.pickPixel(24,54);assert.equal(hit?.nodeId,multi?f.a:undefined);
  assert.equal(e.pickPixel(72,54),null);
  e.scene.setVisible(f.group,false);e.scene.setActiveDrawLayerMask(0);
  assert.equal(e.scene[API](f.a,words(f.base),f.base.length),e.scene);
  assert.deepEqual(legacy(e,f.a),f.base);const hidden=frame(f,0);
  mark({entry,case:"atomic",goldDigest:gd(f.gold),updated,glb,changed,hidden,rawCalls:1,returnThis:true,oldOwned:true,exactPeer:true,reverseUses:true,hiddenRestore:true,subsetRetained:multi,noRender:true,noOp:true});
 });
 test(entry+": R97 late bad records and stale resources do not commit",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f;absent(f,Raw,entry,"denials");clone(f);
  const stale=e.scene.addGroup("retired");e.scene.remove(stale);
  const staleG=e.geometries.clone(f.g[0]);e.geometries.remove(staleG);
  const staleM=e.materials.clone(f.m[0]);e.materials.remove(staleM);
  const line=e.geometries.create({positions:[-1,0,0,1,0,0],topology:"lines"}),point=e.geometries.create({positions:[0,0,0],topology:"points"});
  const cap=f.base.length,saved=current(f),q=[0,2,2,HIGH],late=(g,m)=>multi?[...q,1,g,m,0]:[0,g,m,0];
  const bad=[[f.a,late(3,ALL),cap],[f.a,late(staleG,3),cap],[f.a,late(3,staleM),cap],[f.a,late(line,3),cap],[f.a,late(point,3),cap],
    [f.a,[cap,2,2,HIGH],cap],[f.a,[ALL,2,2,HIGH],cap],[f.group,q,cap],[ALL,q,cap],[stale,q,cap],
    ...(multi?[[f.a,[...q,...q],cap],[f.a,[...q,0,3,3,0],cap],[f.a,q,1]]:[])];
  for(const [id,p,c]of bad){assert.throws(()=>e.scene[API](id,p,c),Error);assert.deepEqual(current(f),saved);}
  const raw=Raw.prototype[RAW];let rawCalls=0;
  try {
   Raw.prototype[RAW]=function(n,p,c){rawCalls++;return raw.call(this,n,p,c);};
   assert.throws(()=>e.scene[API](f.a,late(3,ALL),cap),Error);assert.equal(rawCalls,1);
  }finally{Raw.prototype[RAW]=raw;}
  assert.deepEqual(current(f),saved);assert.deepEqual(frame(f,f.bits),f.gold.rgba);
  assert.equal(e.geometries.clone(0),point+1);assert.equal(e.materials.clone(0),staleM+1);
  // Direct generated raw method (ordinary CPU entry has one public part;
  // true multi-part imported raw is exercised through the same binding above).
  const r=new Raw(8,8);try{
   const g=r.primitive_geometry("box"),m=r.set_material(undefined,"unlit",Float64Array.of(1)),n=r.add_node("raw",undefined,g,m,Float32Array.of(0,0,0,0,0,0,1,1,1,1),false);
   const before=[...r.node_part_bindings_snapshot(n,1,2)];
   for(const [p,c] of [[[],1],[[0,g,m],1],[[0,g,m,0,0,g,m,0],1],[[0,g,ALL,0],1],[[0,g,m,0],0],[[0,g,m,0],4097]]){
    assert.throws(()=>r[RAW](n,Uint32Array.from(p),c),Error);assert.deepEqual([...r.node_part_bindings_snapshot(n,1,2)],before);
   }
   assert.equal(r[RAW](n,Uint32Array.of(0,g,m,HIGH),1),undefined);
   assert.deepEqual([...r.node_part_bindings_snapshot(n,1,2)],[0,g,m,HIGH]);
  }finally{r.free();}
  mark({entry,case:"denials",goldDigest:gd(f.gold),nativeDenials:bad.length,rawDenials:6,lateRawCalls:1,atomic:true,noIdConsumed:true,rawPositive:true,frameUnchanged:true});
 });
 test(entry+": R97 strict primitive and owned packet transport at the raw boundary",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f;absent(f,Raw,entry,"transport");
  const q=words(f.base),cap=f.base.length,saved=current(f),raw=Raw.prototype[RAW];let calls=0,coercions=0,reads=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const invalid=[-1,.5,NaN,Infinity,2**32,"0",true,0n,{},hostile,null,undefined,Symbol()];
  const detached=Uint32Array.from(q);structuredClone(detached.buffer,{transfer:[detached.buffer]});
  const sab=new Uint32Array(new SharedArrayBuffer(q.length*4));sab.set(q);
  const fake={length:q.length,[Symbol.toStringTag]:"Uint32Array"};
  const hole=[...q];delete hole[0];
  const oversized=Array(16388).fill(0);Object.defineProperty(oversized,0,{get(){reads++;throw Error("oversized index read");}});
  const badPackets=[null,undefined,"0",{},fake,new Float32Array(q),new Uint8Array(q),new DataView(new ArrayBuffer(16)),new Proxy(Uint32Array.from(q),{}),sab,detached,[],[0],[0,0,0],[...q,0],hole,oversized];
  let denied=0;
  try{
   Raw.prototype[RAW]=()=>{calls++;throw Error("unexpected raw call");};
   for(const v of invalid){assert.throws(()=>e.scene[API](v,q,cap),TypeError);denied++;}
   for(const v of [...invalid,0,4097]){assert.throws(()=>e.scene[API](f.a,q,v),TypeError);denied++;}
   for(const v of badPackets){assert.throws(()=>e.scene[API](f.a,v,4096),TypeError);denied++;}
   for(let i=0;i<4;i++)for(const v of invalid){const a=[...q];a[i]=v;assert.throws(()=>e.scene[API](f.a,a,cap),TypeError);denied++;}
   assert.equal(denied,97);assert.equal(calls,0);assert.equal(coercions,0);assert.equal(reads,0);assert.deepEqual(current(f),saved);
  }finally{Raw.prototype[RAW]=raw;}
  const foreign=runInNewContext("new Uint32Array(new ArrayBuffer(("+q.length+"+2)*4),4,"+q.length+")");foreign.set(q);
  for(const k of ["length","buffer","byteOffset"])Object.defineProperty(foreign,k,{get(){reads++;throw Error("metadata read");}});
  let captured;
  try{
   Raw.prototype[RAW]=function(n,p,c){calls++;assert.equal(n,f.a);assert.equal(c,cap);assert.ok(p instanceof Uint32Array);assert.deepEqual([...p],q);captured=p;return raw.call(this,n,p,c);};
   assert.equal(e.scene[API](f.a,foreign,cap),e.scene);assert.equal(calls,1);assert.equal(reads,0);
  }finally{Raw.prototype[RAW]=raw;}
  foreign[0]=ALL;assert.deepEqual([...captured],q);
  const max=Uint32Array.from({length:16384},(_,i)=>i%4===0?i/4:i%4===3?HIGH:0);let maxCalls=0;
  try{Raw.prototype[RAW]=function(n,p,c){maxCalls++;assert.equal(n,f.a);assert.equal(c,4096);assert.ok(p instanceof Uint32Array);assert.notEqual(p.buffer,max.buffer);assert.deepEqual([...p],[...max]);};assert.equal(e.scene[API](f.a,max,4096),e.scene);assert.equal(maxCalls,1);}finally{Raw.prototype[RAW]=raw;}
  const list=[...q];let indexReads=0;Object.defineProperty(list,0,{get(){indexReads++;return q[0];}});
  assert.equal(e.scene[API](f.a,list,cap),e.scene);assert.equal(indexReads,1);assert.deepEqual(current(f),saved);
  const dead=new Engine(8,8),scene=dead.scene;dead.dispose();
  try{Raw.prototype[RAW]=()=>{calls++;};assert.throws(()=>scene[API](0,[0,0,0,0],1),/disposed/i);assert.equal(calls,1);}finally{Raw.prototype[RAW]=raw;}
  const mid=new Engine(8,8),a=[0,0,0,0];Object.defineProperty(a,0,{get(){mid.dispose();return 0;}});
  try{Raw.prototype[RAW]=()=>{calls++;};assert.throws(()=>mid.scene[API](0,a,1),/disposed/i);assert.equal(calls,1);}finally{Raw.prototype[RAW]=raw;mid.dispose();}
  const live=new Engine(8,8);
  try{Raw.prototype[RAW]=()=>{live.dispose();};assert.throws(()=>live.scene[API](0,[0,0,0,0],1),/disposed/i);}finally{Raw.prototype[RAW]=raw;live.dispose();}
  mark({entry,case:"transport",goldDigest:gd(f.gold),invalidJs:denied,invalidRawCalls:0,coercions:0,metadataReads:0,offsetOwned:true,arrayReadOnce:true,maxTransportWords:16384,maxTransportCalls:1,disposedPreMidPost:true,unchanged:true});
 });
}
