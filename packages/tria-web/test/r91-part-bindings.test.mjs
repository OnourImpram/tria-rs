// R91 test-first: one owned ordered authored part binding snapshot; no render filter.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const API="partBindings",RAW="node_part_bindings_snapshot",ALL=0xffffffff,HIGH=0x80000000,W=96,H=72;
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=x=>console.log("R91_PART_BINDINGS_WEB "+JSON.stringify(x));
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
function frame(f,bits){const raw=Buffer.from(f.e.renderCpu());assert.deepEqual(raw,literal(bits));return {bytes:raw.length,sha256:sha(raw)};}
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
 const f={e,a,b,group,g,m,multi,base,peer,bits:multi?15:9};f.gold={panel:base,peer,rgba:frame(f,f.bits)};return f;
}
function absent(f,Raw,entry,c){
 const types=[typeof f.e.scene[API],typeof Raw.prototype[RAW]];
 if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);
 const before=current(f);assert.throws(()=>f.e.scene[API](f.a,2,4),TypeError);assert.deepEqual(current(f),before);assert.deepEqual(frame(f,f.bits),f.gold.rgba);
 mark({entry,case:c+"-absent",gold:f.gold,types,unchanged:true,errorClass:"TypeError"});assert.fail("R91_PART_BINDINGS_REQUIRED");
}
for(const [entry,Engine,Raw,multi]of [["CPU",Base,BaseRaw,false],["GPU-capable CPU",Asset,AssetRaw,true]]){
 test(entry+": R91 existing parallel authored part getters and exact pixels",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f;const before=current(f);
  const g=e.scene.getGeometries(f.a),m=e.scene.getMaterials(f.a),l=e.scene.getDrawLayerMasks(f.a);g[0]=ALL;m[0]=ALL;l[0]=ALL;
  assert.deepEqual(current(f),before);assert.deepEqual(frame(f,f.bits),f.gold.rgba);
  mark({entry,case:"control",gold:f.gold,ownedLegacyArrays:true,groupEmpty:true,sharedMultipart:multi,completeRgba:true,noSnapshotRuntime:true});
 });
 test(entry+": R91 one aligned owned part packet includes hidden and zero-mask parts",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f;absent(f,Raw,entry,"bridge");
  const raw=Raw.prototype[RAW],before=current(f);let calls=0;
  try{
   Raw.prototype[RAW]=function(...args){calls++;return raw.apply(this,args);};
   const x=e.scene[API](f.a,f.base.length,4),y=e.scene[API](f.b,f.peer.length,4),group=e.scene[API](f.group,1,1);
   assert.deepEqual(x,f.base);assert.deepEqual(y,f.peer);assert.deepEqual(group,[]);
   x[0].geometryId=ALL;x.push(row(2,ALL,ALL,ALL));y[0].layerMask=0;
   assert.deepEqual(e.scene[API](f.a,4096,65536),f.base);assert.equal(calls,4);
  }finally{Raw.prototype[RAW]=raw;}
  assert.deepEqual(current(f),before);assert.deepEqual(frame(f,f.bits),f.gold.rgba);
  e.scene.setDrawLayerMaskAt(f.a,f.base.length-1,0);e.scene.setVisible(f.group,false);e.scene.setActiveDrawLayerMask(0);
  const hidden=f.base.map((r,i)=>({...r,layerMask:i===f.base.length-1?0:r.layerMask}));const state=current(f);
  assert.deepEqual(e.scene[API](f.a,2,4),hidden);assert.deepEqual(e.scene[API](f.b,2,4),f.peer);assert.deepEqual(current(f),state);assert.deepEqual(frame(f,0),{bytes:27648,sha256:sha(literal(0))});
  mark({entry,case:"bridge",gold:f.gold,hidden,peer:f.peer,rawCalls:4,owned:true,emptyGroup:true,zeroActive:true,completeRgba:true,noRender:true});
 });
 test(entry+": R91 live attachment edits preserve old owned snapshots",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f;absent(f,Raw,entry,"edits");
  const i=f.base.length-1,original=e.scene[API](f.a,2,4);const geometry=e.geometries.clone(f.g[i]),material=e.materials.clone(f.m[i]);assert.equal(geometry,2);assert.equal(material,2);
  e.scene.setGeometryAt(f.a,i,geometry);e.scene.setMaterialAt(f.a,i,material);e.scene.setDrawLayerMaskAt(f.a,i,0);
  const next=f.base.map((r,j)=>j===i?row(j,2,2,0):r);const before=current(f);
  assert.deepEqual(e.scene[API](f.a,2,6),next);assert.deepEqual(e.scene[API](f.b,2,6),f.peer);
  assert.deepEqual(original,f.base);assert.deepEqual(current(f),before);assert.deepEqual(frame(f,multi?13:8),{bytes:27648,sha256:sha(literal(multi?13:8))});
  const raw=f.e.scene[API](f.a,2,6);raw[0].materialId=ALL;assert.deepEqual(e.scene[API](f.a,2,6),next);
  mark({entry,case:"edits",gold:f.gold,updated:next,peer:f.peer,oldOwned:true,exactResources:true,completeRgba:true,noRender:true});
 });
 test(entry+": R91 strict primitive caps stale IDs and malformed packet ownership",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f;absent(f,Raw,entry,"denials");
  const stale=e.scene.addGroup("retired");e.scene.remove(stale);const before=current(f),orig=Raw.prototype[RAW];let calls=0,coercions=0,reads=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const ids=[-1,.5,NaN,Infinity,2**32,"0",true,0n,{},hostile,null,undefined,Symbol()];
  try{Raw.prototype[RAW]=()=>{calls++;throw Error("unexpected raw call");};
   for(const x of ids)assert.throws(()=>e.scene[API](x,2,4),TypeError);
   for(const x of [...ids,0,4097])assert.throws(()=>e.scene[API](f.a,x,4),TypeError);
   for(const x of [...ids,0,65537])assert.throws(()=>e.scene[API](f.a,2,x),TypeError);
   assert.equal(calls,0);assert.equal(coercions,0);assert.deepEqual(current(f),before);
  }finally{Raw.prototype[RAW]=orig;}
  for(const args of [[stale,2,4],[ALL,2,4],[f.a,2,3],...(multi?[[f.a,1,4]]:[])]){
   assert.throws(()=>e.scene[API](...args));assert.deepEqual(current(f),before);
  }
  const det=new Uint32Array([0,0,0,1]);structuredClone(det.buffer,{transfer:[det.buffer]});
  const invalid=[null,undefined,[0,0,0,1],{},new Uint8Array(4),new Int32Array(4),new Float32Array(4),new BigUint64Array(4),new Proxy(new Uint32Array(4),{}),new Uint32Array(new SharedArrayBuffer(16)),det,new Uint32Array([0]),new Uint32Array([0,0,0,1,0]),new Uint32Array([1,0,0,1]),new Uint32Array([0,0,0,1,0,1,1,1]),new Uint32Array([0,0,0,1,2,1,1,1]),new Uint32Array([0,0,0,1,1,1,1,1,2,2,2,1])];
  try{
   let packetCalls=0;for(const p of invalid){Raw.prototype[RAW]=()=>{packetCalls++;return p;};assert.throws(()=>e.scene[API](f.a,2,4));}assert.equal(packetCalls,invalid.length);
   const storage=new Uint32Array([99,0,ALL,ALL,HIGH,99]),typed=storage.subarray(1,5);
   for(const k of ["length","buffer","byteOffset","byteLength"])Object.defineProperty(typed,k,{get(){reads++;throw Error("caller metadata");}});
   Raw.prototype[RAW]=()=>typed;const x=e.scene[API](f.a,2,4);assert.deepEqual(x,[row(0,ALL,ALL,HIGH)]);x[0].geometryId=0;assert.deepEqual(e.scene[API](f.a,2,4),[row(0,ALL,ALL,HIGH)]);const held=e.scene[API](f.a,2,4);storage.fill(0);assert.deepEqual(held,[row(0,ALL,ALL,HIGH)]);assert.equal(reads,0);
  }finally{Raw.prototype[RAW]=orig;}
  assert.deepEqual(current(f),before);assert.deepEqual(frame(f,f.bits),f.gold.rgba);
  const dead=new Engine(8,8),scene=dead.scene;dead.dispose();
  try{Raw.prototype[RAW]=()=>{calls++;return new Uint32Array(0);};assert.throws(()=>scene[API](0,2,4),/disposed/i);assert.equal(calls,0);}finally{Raw.prototype[RAW]=orig;}
  const live=new Engine(8,8);try{Raw.prototype[RAW]=()=>{live.dispose();return new Uint32Array(0);};assert.throws(()=>live.scene[API](0,2,4),/disposed/i);}finally{Raw.prototype[RAW]=orig;live.dispose();}
  mark({entry,case:"denials",gold:f.gold,invalidJs:43,invalidJsRawCalls:0,coercions:0,nativeDenials:multi?4:3,malformedPackets:invalid.length,metadataReads:0,ownedOffset:true,maxUint32Ids:true,disposedRawCalls:0,postRawDisposal:true,atomic:true,completeRgba:true});
 });
}
