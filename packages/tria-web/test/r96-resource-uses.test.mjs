// R96 test-first: bounded reverse authored resource attachments; no render filter.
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
const API="resourceUses",RAW="resource_node_uses",ALL=0xffffffff,HIGH=0x80000000,CAP=65536,W=96,H=72;
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=x=>console.log("R96_RESOURCE_USES_WEB "+JSON.stringify(x));
const triangle=x=>[x-.25,-.25,0,x+.25,-.25,0,x,.25,0];
const row=(nodeId,partIndex,layerMask)=>({nodeId,partIndex,layerMask});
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
const kinds=["geometry","material"];
const selectors=[[0,0],[0,1],[1,0],[1,1],[0,2],[1,2],[0,3],[0,4]];
const expected=[[row(1,0,1),row(4,0,0)],[row(2,0,2)],[row(1,0,1),row(7,0,0)],[row(2,0,2),row(4,0,0),row(6,0,2)],[],[],[row(6,0,2)],[row(7,0,0)]];
const words=rows=>rows.flatMap(r=>[r.nodeId,r.partIndex,r.layerMask]);
const digest=x=>sha(Buffer.from(JSON.stringify(x)));
function oldUses(e,kind,id){
 const result=[];
 for(const n of e.scene.ids().sort((a,b)=>a-b))for(const p of e.scene.partBindings(n,4096,65536))if((kind==="geometry"?p.geometryId:p.materialId)===id)result.push(row(n,p.partIndex,p.layerMask));
 return result;
}
function state(e){
 const ids=e.scene.ids();
 return {ids,nodes:ids.map(n=>e.scene.get(n)),parts:ids.map(n=>e.scene.partBindings(n,4096,65536)),active:e.scene.getActiveDrawLayerMask(),camera:e.camera.getOrthographicBounds(),telemetry:e.telemetry(),glb:Buffer.from(e.exportGlb({camera:false})).toString("hex")};
}
function frame(e,bits){
 const b=Buffer.from(e.renderCpu());assert.deepEqual(b,literal(bits));const runs=[],palette=[BLACK,RED,GREEN];
 for(let i=0;i<b.length;i+=4){const c=palette.findIndex(p=>p.every((v,j)=>v===b[i+j]));assert(c>=0);if(runs.at(-1)?.[0]===c)runs.at(-1)[1]++;else runs.push([c,1]);}
 return {bytes:b.length,sha256:sha(b),runs};
}
function make(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
 const g=[e.geometries.create({positions:triangle(-1)}),e.geometries.create({positions:triangle(1)})],m=[e.materials.create({unlit:true,baseColor:[1,0,0,1]}),e.materials.create({unlit:true,baseColor:[0,1,0,1]})];
 const gc=e.geometries.clone(g[0]),mc=e.materials.clone(m[0]),gl=e.geometries.create({positions:[0,0,0,1,0,0],topology:"lines"}),gp=e.geometries.create({positions:[0,0,0],topology:"points"});assert.deepEqual([g,m,gc,mc,gl,gp],[[0,1],[0,1],2,2,3,4]);
 const group=e.scene.addGroup("group"),a=e.scene.addMesh("panel",g[0],m[0],{parent:group,position:[0,-.75,0]}),b=e.scene.addMesh("peer",g[1],m[1],{parent:group,position:[0,.75,0]}),
 hiddenGroup=e.scene.addGroup("hidden group",{visible:false}),hidden=e.scene.addMesh("hidden",g[0],m[1],{parent:hiddenGroup}),empty=e.scene.addGroup("empty group"),line=e.scene.addMesh("hidden line",gl,m[1],{parent:hiddenGroup}),point=e.scene.addMesh("hidden point",gp,m[0],{parent:hiddenGroup});
 assert.deepEqual([group,a,b,hiddenGroup,hidden,empty,line,point],[0,1,2,3,4,5,6,7]);
 e.scene.setDrawLayerMask(a,1);e.scene.setDrawLayerMask(b,2);e.scene.setDrawLayerMask(hidden,0);e.scene.setDrawLayerMask(line,2);e.scene.setDrawLayerMask(point,0);e.scene.setActiveDrawLayerMask(ALL);
 const rgba=frame(e,9),picks=[e.pickPixel(24,54)?.nodeId,e.pickPixel(72,18)?.nodeId];assert.deepEqual(picks,[a,b]);
 const old=selectors.map(([k,id])=>oldUses(e,kinds[k],id));assert.deepEqual(old,expected);
 return {e,g,m,gc,mc,gl,gp,group,a,b,hiddenGroup,hidden,empty,line,point,gold:{rows:old,frame:rgba,glb:state(e).glb,picks}};
}
async function imported(t){
 const e=new Asset(W,H);t.after(()=>e.dispose());
 e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
 const model=await e.models.loadGltf(doc(),()=>{throw Error("unexpected external dependency");});
 const a=model.find("panel"),b=model.find("peer"),root=model.root,g=e.scene.getGeometries(a),m=e.scene.getMaterials(a);
 assert.deepEqual(g,[0,1]);assert.deepEqual(m,[0,1]);assert.equal(new Set([a,b,root]).size,3);
 e.scene.setDrawLayerMask(a,1);e.scene.setDrawLayerMaskAt(a,1,HIGH);e.scene.setDrawLayerMask(b,2);
 const want0=[row(a,0,1),row(b,0,2)].sort((x,y)=>x.nodeId-y.nodeId),want1=[row(a,1,HIGH),row(b,1,2)].sort((x,y)=>x.nodeId-y.nodeId);
 assert.deepEqual(oldUses(e,"geometry",0),want0);assert.deepEqual(oldUses(e,"material",1),want1);
 const rgba=frame(e,15),gold={ids:[root,a,b],g,m,rows:[want0,want1],frame:rgba,glb:state(e).glb};
 return {e,model,root,a,b,g,m,want0,want1,gold};
}
async function reference(t,Engine){
 const f=make(t,Engine),imp=Engine===Asset?await imported(t):null;
 return {...f,imp,gold:{...f.gold,imported:imp?.gold??null}};
}
function absent(f,Raw,entry,c){
 const types=[typeof f.e.scene[API],typeof Raw.prototype[RAW]];
 if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(f.e);
 assert.throws(()=>f.e.scene[API]("geometry",0,8,5),TypeError);
 assert.deepEqual(state(f.e),before);
 const direct=new Raw(8,8);
 try{const g=direct.primitive_geometry("box"),raw=Buffer.from(direct.geometry_attributes_snapshot(g,65536));
  assert.throws(()=>direct[RAW](0,g,0,0),TypeError);assert.deepEqual(Buffer.from(direct.geometry_attributes_snapshot(g,65536)),raw);
 }finally{direct.free();}
 if(f.imp){const q=state(f.imp.e);assert.throws(()=>f.imp.e.scene[API]("material",0,3,4),TypeError);assert.deepEqual(state(f.imp.e),q);}
 mark({entry,case:c+"-absent",goldDigest:digest(f.gold),types,errorClass:"TypeError",rawErrorClass:"TypeError",unchanged:true});assert.fail("R96_RESOURCE_USES_REQUIRED");
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R96 existing whole tree reverse reference and in-use retirement",async t=>{
  const f=await reference(t,Engine),{e}=f,before=state(e);
  assert.throws(()=>e.geometries.remove(0),/geometry 0 is still used by 2 nodes/);assert.throws(()=>e.materials.remove(0),/material 0 is still used by 2 nodes/);
  assert.deepEqual(state(e),before);
  let importedOld=null;
  if(f.imp){const q=f.imp,ext=q.e.scene.addMesh("survivor",0,0,{visible:false});
   q.model.remove();assert.deepEqual(oldUses(q.e,"geometry",0),[row(ext,0,ALL)]);assert.deepEqual(oldUses(q.e,"material",0),[row(ext,0,ALL)]);
   assert.throws(()=>q.e.geometries.remove(0),/still used by 1 node/);assert.throws(()=>q.e.materials.remove(0),/still used by 1 node/);
   q.e.scene.remove(ext);q.e.geometries.remove(0);q.e.materials.remove(0);
   importedOld={external:ext,rows:[row(ext,0,ALL)],removed:true};
  }
  mark({entry,case:"control",gold:f.gold,geometryUsers:2,materialUsers:2,importedOld,unboundClones:true,unchanged:true});
 });
 test(entry+": R96 one bounded native reverse packet includes hidden and zero masks",async t=>{
  const f=await reference(t,Engine);absent(f,Raw,entry,"identity");const {e}=f,orig=Raw.prototype[RAW],before=state(e);let calls=0;
  const actual=[],raw=[];
  try{Raw.prototype[RAW]=function(kind,id,n,p){calls++;assert.deepEqual([kind,id,n,p],[...selectors[calls-1],8,5]);const b=orig.call(this,kind,id,n,p);assert(b instanceof Uint32Array);raw.push([...b]);return b;};
   for(const [kind,id]of selectors)actual.push(e.scene[API](kinds[kind],id,8,5));
  }finally{Raw.prototype[RAW]=orig;}
  assert.equal(calls,8);assert.deepEqual(actual,expected);assert.deepEqual(raw,expected.map(words));assert.deepEqual(state(e),before);
  const held=e.scene[API]("geometry",0,CAP,CAP);held[0].nodeId=ALL;held.push(row(ALL,0,0));assert.deepEqual(e.scene[API]("geometry",0,8,5),expected[0]);
  e.scene.setVisible(f.group,false);e.scene.setActiveDrawLayerMask(0);const black=frame(e,0),hidden=state(e);
  assert.deepEqual(e.scene[API]("geometry",0,8,5),expected[0]);assert.deepEqual(e.scene[API]("material",1,8,5),expected[3]);assert.deepEqual(state(e),hidden);
  e.scene.setParent(f.a,f.empty,false);assert.notDeepEqual(e.scene.ids(),before.ids);assert.deepEqual(e.scene[API]("geometry",0,8,5),expected[0]);
  let importedRows=null;
  if(f.imp){const q=f.imp;assert.deepEqual(q.e.scene[API]("geometry",0,3,4),q.want0);assert.deepEqual(q.e.scene[API]("material",1,3,4),q.want1);importedRows=[q.want0,q.want1];}
  mark({entry,case:"identity",goldDigest:digest(f.gold),rows:actual,raw,rawCalls:calls,black,importedRows,owned:true,hiddenAndZero:true,sortedIds:true,noMutation:true});
 });
 test(entry+": R96 live resource rebind duplicate and imported retirement retain owned rows",async t=>{
  const f=await reference(t,Engine);absent(f,Raw,entry,"lifetime");const {e}=f;
  const held=e.scene[API]("geometry",0,8,5),heldM=e.scene[API]("material",0,8,5);
  e.scene.replacePart(f.a,0,f.gc,f.mc,0,1);const after=e.scene[API]("geometry",0,8,5),afterM=e.scene[API]("material",0,8,5);
  assert.deepEqual(after,[row(f.hidden,0,0)]);assert.deepEqual(afterM,[row(f.point,0,0)]);
  assert.deepEqual(e.scene[API]("geometry",f.gc,8,5),[row(f.a,0,0)]);
  assert.deepEqual(e.scene[API]("material",f.mc,8,5),[row(f.a,0,0)]);
  const dup=e.scene.duplicateSubtree(f.hidden,f.hiddenGroup).root;assert.equal(dup,8);
  const more=e.scene[API]("geometry",0,9,6);assert.deepEqual(more,[row(f.hidden,0,0),row(dup,0,0)]);
  e.scene.remove(dup);e.scene.remove(f.hiddenGroup);assert.deepEqual(e.scene[API]("geometry",0,4,2),[]);assert.deepEqual(e.scene[API]("material",0,4,2),[]);
  e.geometries.remove(0);e.materials.remove(0);assert.throws(()=>e.scene[API]("geometry",0,4,2));assert.throws(()=>e.scene[API]("material",0,4,2));
  const final=frame(e,8);assert.deepEqual(held,expected[0]);assert.deepEqual(heldM,expected[2]);
  let importedLife=null;
  if(f.imp){const q=f.imp,orig=q.e.scene[API]("geometry",0,3,4),ext=q.e.scene.addMesh("survivor",0,0,{visible:false});
   assert.deepEqual(q.e.scene[API]("geometry",0,4,5),[...q.want0,row(ext,0,ALL)].sort((a,b)=>a.nodeId-b.nodeId));q.model.remove();
   const surviving=q.e.scene[API]("geometry",0,1,1);assert.deepEqual(surviving,[row(ext,0,ALL)]);assert.deepEqual(q.e.scene[API]("material",0,1,1),surviving);
   q.e.scene.remove(ext);q.e.geometries.remove(0);q.e.materials.remove(0);assert.throws(()=>q.e.scene[API]("geometry",0,0,0));assert.deepEqual(orig,q.want0);q.e.dispose();assert.deepEqual(surviving,[row(ext,0,ALL)]);
   importedLife={external:ext,prior:orig,surviving,ownedAfterDispose:true};
  }
  e.dispose();assert.deepEqual(held,expected[0]);assert.deepEqual(heldM,expected[2]);
  mark({entry,case:"lifetime",goldDigest:digest(f.gold),held,heldM,after,afterM,more,final,importedLife,retired:true,ownedAfterDispose:true});
 });
 test(entry+": R96 global counts and strict no-coercion intrinsic transport denials",async t=>{
  const f=await reference(t,Engine);absent(f,Raw,entry,"denials");const {e}=f,orig=Raw.prototype[RAW];
  const dead=e.geometries.clone(0);e.geometries.remove(dead);const deadm=e.materials.clone(0);e.materials.remove(deadm);
  const deadEngine=new Engine(8,8),deadScene=deadEngine.scene;deadEngine.dispose();
  const doomed=new Engine(8,8);const doomedId=doomed.geometries.primitive("box");
  let calls=0,coercions=0,reads=0;
  const poison={[Symbol.toPrimitive](){coercions++;throw Error("coercion");}};
  const bad=[],base=["geometry",0,8,5],nums=[-1,.5,2**32,NaN,Infinity,"0",poison,null,undefined,true,1n,Symbol("bad")];
  for(const i of [1,2,3])for(const n of nums){const a=base.slice();a[i]=n;bad.push(a);}
  for(const k of ["Geometry","texture","",null,undefined,0,poison,true,1n,Symbol("bad")]){const a=base.slice();a[0]=k;bad.push(a);}
  bad.push(["geometry",0,CAP+1,5],["geometry",0,8,CAP+1]);
  const before=state(e);
  try{Raw.prototype[RAW]=()=>{calls++;throw Error("unexpected raw");};
   for(const a of bad)assert.throws(()=>e.scene[API](...a));assert.throws(()=>deadScene[API]("geometry",0,0,0),/disposed/i);assert.equal(calls,0);assert.equal(coercions,0);
   const det=new Uint32Array(3);structuredClone(det.buffer,{transfer:[det.buffer]});
   const invalid=[null,{},[0,0,0],new Float32Array(3),new Int32Array(3),new Uint8Array(12),new DataView(new ArrayBuffer(12)),new Uint32Array(new SharedArrayBuffer(12)),det,new Proxy(new Uint32Array(3),{}),Object.create(Uint32Array.prototype),new Uint32Array([0]),new Uint32Array([2,0,1,1,0,1]),new Uint32Array([1,0,1,1,0,2]),new Uint32Array([1,5,1]),new Uint32Array(18)];
   for(const v of invalid){Raw.prototype[RAW]=()=>v;assert.throws(()=>e.scene[API]("geometry",0,8,5));}
   Raw.prototype[RAW]=()=>new Uint32Array([1,0,1,2,0,1]);assert.throws(()=>e.scene[API]("geometry",0,1,5));
   const foreign=runInNewContext("new Uint32Array([99,1,0,2147483648,99])"),view=foreign.subarray(1,4);
   for(const n of ["buffer","byteLength","byteOffset","length"])Object.defineProperty(view,n,{get(){reads++;throw Error("own metadata");}});
   Raw.prototype[RAW]=()=>view;const owned=e.scene[API]("geometry",0,8,5);foreign.fill(0);assert.deepEqual(owned,[row(1,0,HIGH)]);assert.equal(reads,0);
   Raw.prototype[RAW]=()=>{doomed.dispose();return new Uint32Array(0);};assert.throws(()=>doomed.scene[API]("geometry",doomedId,0,0),/disposed/i);
  }finally{Raw.prototype[RAW]=orig;}
  const nativeBad=[["geometry",dead,8,5],["material",deadm,8,5],["geometry",ALL,8,5],["material",ALL,8,5],["geometry",0,7,5],["geometry",0,8,4],["geometry",f.gc,7,5],["material",f.mc,8,4],["geometry",0,0,5],["material",0,8,0]];
  for(const args of nativeBad)assert.throws(()=>e.scene[API](...args));
  assert.deepEqual(state(e),before);assert.equal(e.geometries.clone(0),dead+1);assert.equal(e.materials.clone(0),deadm+1);
  const empty=new Engine(8,8);t.after(()=>empty.dispose());const g=empty.geometries.primitive("box");
  assert.deepEqual(empty.scene[API]("geometry",g,0,0),[]);empty.scene.addGroup("empty");assert.deepEqual(empty.scene[API]("geometry",g,1,0),[]);assert.throws(()=>empty.scene[API]("geometry",g,0,0));
  mark({entry,case:"denials",goldDigest:digest(f.gold),invalidJs:bad.length,rawCalls:calls,coercions,malformedPackets:17,metadataReads:reads,rawDenials:nativeBad.length,emptyZeroCaps:true,disposedPrePost:true,offsetOwned:true,noIdConsumed:true,unchanged:true});
 });
}
