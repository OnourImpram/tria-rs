// R92 test-first: one atomic authored static part replacement, not whole-node mesh replacement.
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
const API="replacePart",RAW="replace_node_part_binding",ALL=0xffffffff,HIGH=0x80000000,W=96,H=72;
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=x=>console.log("R92_PART_REPLACEMENT_WEB "+JSON.stringify(x));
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
 const before=current(f),i=f.base.length-1;
 assert.throws(()=>f.e.scene[API](f.a,i,f.g[i],f.m[i],0,f.base.length),TypeError);
 assert.deepEqual(current(f),before);assert.deepEqual(frame(f,f.bits),f.gold.rgba);
 mark({entry,case:c+"-absent",gold:f.gold,types,unchanged:true,errorClass:"TypeError"});
 assert.fail("R92_PART_REPLACEMENT_REQUIRED");
}
function replace(f,geometry,material,mask,cap=f.base.length){
 return f.e.scene[API](f.a,f.base.length-1,geometry,material,mask,cap);
}
function rawRows(e,n){
 const g=[...e.node_geometries(n)],m=[...e.node_materials(n)],l=[...e.node_draw_layer_masks(n)];
 assert.equal(g.length,m.length);assert.equal(g.length,l.length);return g.map((v,i)=>row(i,v,m[i],l[i]));
}
function rawFrame(e,bits){const b=Buffer.from(e.render_cpu());assert.deepEqual(b,literal(bits));return{bytes:b.length,sha256:sha(b)};}
function rawFixture(t,Raw){
 const e=new Raw(W,H);t.after(()=>e.free());
 e.set_orthographic_camera(Float32Array.of(0,0,8),Float32Array.of(0,0,0),Float32Array.of(0,1,0),2,1.5,.25,32);
 e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));
 const g=[e.create_geometry(Float32Array.from(triangle(-1))),e.create_geometry(Float32Array.from(triangle(1)))];
 const m=[e.set_material(undefined,"unlit,baseColor",Float64Array.of(1,1,0,0,1)),e.set_material(undefined,"unlit,baseColor",Float64Array.of(1,0,1,0,1))];
 const trs=y=>Float32Array.of(0,y,0,0,0,0,1,1,1,1);
 const group=e.add_node("group",undefined,undefined,undefined,trs(0),true);
 const a=e.add_node("panel",group,g[0],m[0],trs(-.75),true),b=e.add_node("peer",group,g[1],m[1],trs(.75),true);
 e.set_node_draw_layer_mask(a,1);e.set_node_draw_layer_mask(b,2);e.set_active_draw_layer_mask(ALL);
 assert.deepEqual(g,[0,1]);assert.deepEqual(m,[0,1]);
 assert.deepEqual(rawRows(e,a),[row(0,0,0,1)]);assert.deepEqual(rawRows(e,b),[row(0,1,1,2)]);
 return{e,g,m,group,a,b,before:rawFrame(e,9)};
}
const rawState=f=>({rows:[f.a,f.b,f.group].map(n=>rawRows(f.e,n)),telemetry:f.e.telemetry_json(),glb:Buffer.from(f.e.export_scene_glb(false)).toString("hex"),active:f.e.active_draw_layer_mask(),trs:[...f.e.node_values(f.a)]});
for(const [entry,Engine,Raw,multi]of [["CPU",Base,BaseRaw,false],["GPU-capable CPU",Asset,AssetRaw,true]]){
 test(entry+": R92 legacy separate edits and whole mesh collapse are not one transaction",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f,i=f.base.length-1;
  assert.deepEqual(e.scene.partBindings(f.a,f.base.length,4),f.base);
  const geometry=e.geometries.clone(f.g[i]);assert.equal(geometry,2);
  e.scene.setGeometryAt(f.a,i,geometry);
  assert.throws(()=>e.scene.setMaterialAt(f.a,i,ALL));
  const partial=f.base.map((r,j)=>j===i?{...r,geometryId:2}:r);
  assert.deepEqual(legacy(e,f.a),partial);assert.deepEqual(legacy(e,f.b),f.peer);
  assert.deepEqual(frame(f,f.bits),f.gold.rgba);
  e.scene.setGeometryAt(f.a,i,f.g[i]);assert.deepEqual(legacy(e,f.a),f.base);
  e.scene.setMesh(f.a,f.g[i],f.m[i]);const collapsed=[row(0,f.g[i],f.m[i],ALL)];
  assert.deepEqual(legacy(e,f.a),collapsed);assert.deepEqual(legacy(e,f.b),f.peer);
  const collapsedFrame=frame(f,multi?14:9);
  mark({entry,case:"control",gold:f.gold,partial,collapsed,collapsedFrame,oldLateFailurePartial:true,oldGeometryRestored:true,wholeMeshCollapse:true,previousSnapshotAvailable:true,exactPeer:true,completeRgba:true});
 });
 test(entry+": R92 one atomic selected part replacement equals manual final state",async t=>{
  const f=await fixture(t,Engine,multi),r=await fixture(t,Engine,multi),{e}=f;absent(f,Raw,entry,"atomic");
  const i=f.base.length-1,held=e.scene.partBindings(f.a,f.base.length,4);
  for(const a of [f,r]){assert.equal(a.e.geometries.clone(a.g[i]),2);assert.equal(a.e.materials.clone(a.m[i]),2);}
  const before=current(f),raw=Raw.prototype[RAW];let calls=0;
  try{
   Raw.prototype[RAW]=function(...args){calls++;assert.deepEqual(args,[f.a,i,2,2,0,f.base.length]);return raw.apply(this,args);};
   assert.equal(replace(f,2,2,0),e.scene);assert.equal(calls,1);
  }finally{Raw.prototype[RAW]=raw;}
  r.e.scene.setGeometryAt(r.a,i,2);r.e.scene.setMaterialAt(r.a,i,2);r.e.scene.setDrawLayerMaskAt(r.a,i,0);
  const updated=f.base.map((v,j)=>j===i?row(j,2,2,0):v);
  assert.deepEqual(legacy(e,f.a),updated);assert.deepEqual(legacy(e,f.b),f.peer);
  assert.deepEqual(e.scene.partBindings(f.a,f.base.length,6),updated);assert.deepEqual(held,f.base);
  assert.deepEqual(current(f),current(r));assert.deepEqual(e.telemetry(),before.telemetry);
  const noOp=current(f);assert.equal(replace(f,2,2,0,4096),e.scene);assert.deepEqual(current(f),noOp);
  const changed=frame(f,multi?13:8);assert.deepEqual(changed,frame(r,multi?13:8));
  for(const a of [f,r]){a.e.scene.setVisible(a.group,false);a.e.scene.setActiveDrawLayerMask(0);}
  assert.equal(replace(f,f.g[i],f.m[i],HIGH),e.scene);
  r.e.scene.setGeometryAt(r.a,i,r.g[i]);r.e.scene.setMaterialAt(r.a,i,r.m[i]);r.e.scene.setDrawLayerMaskAt(r.a,i,HIGH);
  const hidden=f.base.map((v,j)=>j===i?{...v,layerMask:HIGH}:v);
  assert.deepEqual(legacy(e,f.a),hidden);assert.deepEqual(current(f),current(r));
  assert.deepEqual(frame(f,0),frame(r,0));
  mark({entry,case:"atomic",gold:f.gold,updated,hidden,changed,rawCalls:1,returnThis:true,oldOwned:true,completeGlb:true,completeRgba:true,noRender:true,noOp:true,siblings:true,peer:true});
 });
 test(entry+": R92 direct raw static replacement and no partial native denial",async t=>{
  const f=await fixture(t,Engine,multi);absent(f,Raw,entry,"raw");
  const a=rawFixture(t,Raw),{e}=a;const before=rawState(a);
  assert.equal(e[RAW](a.a,0,1,1,HIGH,1),undefined);
  const updated=[row(0,1,1,HIGH)];assert.deepEqual(rawRows(e,a.a),updated);
  assert.deepEqual(rawRows(e,a.b),[row(0,1,1,2)]);
  assert.deepEqual(e.telemetry_json(),before.telemetry);assert.deepEqual([...e.node_values(a.a)],before.trs);
  const changed=rawFrame(e,10),saved=rawState(a);
  assert.equal(e[RAW](a.a,0,1,1,HIGH,4096),undefined);assert.deepEqual(rawState(a),saved);
  for(const q of [[a.a,0,1,ALL,0,1],[a.a,1,1,1,0,1],[a.a,0,1,1,0,0],[a.a,0,1,1,0,4097],[a.group,0,1,1,0,1]]){
   assert.throws(()=>e[RAW](...q),Error);assert.deepEqual(rawState(a),saved);
  }
  assert.deepEqual(rawFrame(e,10),changed);e.set_node_visible(a.group,false);e.set_active_draw_layer_mask(0);
  assert.equal(e[RAW](a.a,0,1,1,0,1),undefined);assert.deepEqual(rawRows(e,a.a),[row(0,1,1,0)]);
  const hidden=rawFrame(e,0);
  mark({entry,case:"raw",gold:f.gold,rawBefore:a.before,rawUpdated:updated,rawChanged:changed,rawHidden:hidden,nativeDenials:5,atomic:true,completeGlb:true,completeRgba:true,noRender:true,noOp:true});
 });
 test(entry+": R92 strict primitive limits stale resources and atomic typed denials",async t=>{
  const f=await fixture(t,Engine,multi),{e}=f;absent(f,Raw,entry,"denials");
  const i=f.base.length-1,cap=f.base.length;
  const stale=e.scene.addGroup("retired");e.scene.remove(stale);
  const staleG=e.geometries.create({positions:triangle(0)});e.geometries.remove(staleG);
  const staleM=e.materials.create({unlit:true});e.materials.remove(staleM);
  const line=e.geometries.create({positions:[-1,0,0,1,0,0],topology:"lines"});
  const point=e.geometries.create({positions:[0,0,0],topology:"points"});
  const saved=current(f),raw=Raw.prototype[RAW];let calls=0,coercions=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const invalid=[-1,.5,NaN,Infinity,2**32,"0",true,0n,{},hostile,null,undefined,Symbol()];
  const good=[f.a,i,f.g[i],f.m[i],0,cap];let invalidJs=0;
  try{
   Raw.prototype[RAW]=()=>{calls++;throw Error("unexpected raw call");};
   for(let j=0;j<6;j++)for(const v of j===5?[...invalid,0,4097]:invalid){
    const args=[...good];args[j]=v;invalidJs++;assert.throws(()=>e.scene[API](...args),TypeError);
   }
   assert.equal(invalidJs,80);assert.equal(calls,0);assert.equal(coercions,0);assert.deepEqual(current(f),saved);
  }finally{Raw.prototype[RAW]=raw;}
  const bad=[
   [stale,0,f.g[0],f.m[0],0,cap],[ALL,0,f.g[0],f.m[0],0,cap],[f.group,0,f.g[0],f.m[0],0,cap],
   [f.a,cap,f.g[i],f.m[i],0,cap],[f.a,ALL,f.g[i],f.m[i],0,cap],
   [f.a,i,staleG,f.m[i],0,cap],[f.a,i,ALL,f.m[i],0,cap],[f.a,i,f.g[i],staleM,0,cap],[f.a,i,f.g[i],ALL,0,cap],
   [f.a,i,line,f.m[i],0,cap],[f.a,i,point,f.m[i],0,cap],...(multi?[[f.a,i,f.g[i],f.m[i],0,1]]:[])
  ];
  for(const args of bad){assert.throws(()=>e.scene[API](...args),x=>x instanceof Error&&!(x instanceof TypeError));assert.deepEqual(current(f),saved);}
  assert.deepEqual(frame(f,f.bits),f.gold.rgba);
  const dead=new Engine(8,8),deadScene=dead.scene;dead.dispose();
  try{Raw.prototype[RAW]=()=>{calls++;};assert.throws(()=>deadScene[API](0,0,0,0,0,1),/disposed/i);assert.equal(calls,0);}finally{Raw.prototype[RAW]=raw;}
  const live=new Engine(8,8);try{Raw.prototype[RAW]=()=>{live.dispose();};assert.throws(()=>live.scene[API](0,0,0,0,0,1),/disposed/i);}finally{Raw.prototype[RAW]=raw;live.dispose();}
  mark({entry,case:"denials",gold:f.gold,invalidJs,invalidJsRawCalls:0,coercions:0,nativeDenials:bad.length,disposedRawCalls:0,postRawDisposal:true,atomic:true,completeRgba:true});
 });
}
