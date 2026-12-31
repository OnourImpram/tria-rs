// R101 test-first: bounded stored index items, never a live view or sampled pose.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const API="readIndexRange",RAW="geometry_index_range",CAP=64*1024*1024,U32=0xffffffff;
const POS=[0,0,0,1,0,0,1,1,0,0,1,0],IND=[3,0,1,1,2,3,3,0,2],CHANGED=[0,1,2,2,1,3,1,0,3];
const codes={triangles:0,lines:1,points:2};
const mark=o=>console.log("R101_INDEX_RANGE "+JSON.stringify(o));
function owner(t,Engine){const e=new Engine(16,16);t.after(()=>e.dispose());return e;}
function rawOwner(t,Raw){const r=new Raw(16,16);t.after(()=>r.free());return r;}
function create(e,topology="triangles",indices=IND,positions=POS){
 return e.geometries.create({positions,indices,topology});
}
function rawCreate(r,topology="triangles",indices=IND,positions=POS){
 return r.create_geometry(Float32Array.from(positions),indices===undefined?undefined:Uint32Array.from(indices),undefined,undefined,undefined,undefined,undefined,topology);
}
function fixture(t,Engine,Raw){
 const e=owner(t,Engine),g=create(e),r=rawOwner(t,Raw),rg=rawCreate(r);
 return {e,g,r,rg};
}
function state(e,g){return {mesh:e.geometries.readMesh(g),info:e.geometries.info(g),telemetry:e.telemetry(),nodes:e.scene.ids()};}
function oldControl(x){
 const {e,g,r,rg}=x,m=e.geometries.readMesh(g,84),a=e.geometries.readAttributes(g,164);
 assert.deepEqual([...m.positions],POS);assert.deepEqual([...m.indices],IND);
 assert.deepEqual([...a.indices],IND);assert.equal(m.topology,"triangles");
 assert.deepEqual([...e.geometries.readAttributeRange(g,"positions",1,1,12)],[1,0,0]);
 for(const cap of [0,4,12,83])assert.throws(()=>e.geometries.readMesh(g,cap));
 for(const cap of [0,4,12,163])assert.throws(()=>e.geometries.readAttributes(g,cap));
 assert.throws(()=>e.geometries.readAttributeRange(g,"indices",0,1,4),TypeError);
 assert.throws(()=>r.geometry_attribute_range(rg,7,0,1,4));
 assert.throws(()=>r.geometry_mesh_snapshot(rg,83));assert.throws(()=>r.geometry_attributes_snapshot(rg,163));
 const raw=r.geometry_mesh_snapshot(rg,84),v=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
 assert.deepEqual([0,4,8].map(i=>v.getUint32(i,true)),[0,4,9]);
 assert.deepEqual(Array.from({length:9},(_,i)=>v.getUint32(12+48+i*4,true)),IND);
 const before=state(e,g);m.indices.fill(0);a.indices.fill(0);assert.deepEqual(state(e,g),before);
 return {vertices:4,indices:9,wanted:IND.slice(2,5),wantedBytes:12,wholeMeshBytes:84,wholeAttributesBytes:164,indexSelectorDenied:true,ownedLegacy:true};
}
function requireApi(x,Raw,entry,kind,extra=null){
 const {e,g,r,rg}=x,types=[typeof e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"only exact absent wrapper and raw ABI");
 const before=state(e,g),raw=r.geometry_mesh_snapshot(rg,84);
 const old=oldControl(x);
 assert.throws(()=>e.geometries[API](g,2,3,12),TypeError);
 assert.throws(()=>r[RAW](rg,2,3,12),TypeError);
 assert.deepEqual(state(e,g),before);assert.deepEqual(r.geometry_mesh_snapshot(rg,84),raw);
 mark({entry,case:kind+"-absent",types,errorClass:"TypeError",rawErrorClass:"TypeError",old,unchanged:true,...(extra?{extra}:{})});
 assert.fail("R101_INDEX_RANGE_REQUIRED");
}
function exact(v,topology,vertexCount,totalIndexCount,firstIndex,items){
 assert.deepEqual(Object.keys(v).sort(),["firstIndex","indices","topology","totalIndexCount","vertexCount"]);
 assert.equal(v.topology,topology);assert.equal(v.vertexCount,vertexCount);assert.equal(v.totalIndexCount,totalIndexCount);assert.equal(v.firstIndex,firstIndex);
 assert.equal(Object.getPrototypeOf(v.indices),Uint32Array.prototype);assert.deepEqual([...v.indices],items);return v.indices;
}
function packet(r,topology,vertexCount,total,first,items){
 assert.equal(Object.getPrototypeOf(r),Uint32Array.prototype);
 assert.deepEqual([...r],[codes[topology],vertexCount,total,first,items.length,...items]);return r;
}
const ranges=[[0,1],[2,3],[8,1],[3,0],[9,0],[0,9]];
function morphText(){
 const parts=[],views=[],accessors=[];let offset=0;
 function add(xs,type,width,component=5126,bounds=false){
  const b=Buffer.alloc(xs.length*(component===5126?4:2));
  xs.forEach((v,i)=>component===5126?b.writeFloatLE(v,i*4):b.writeUInt16LE(v,i*2));
  parts.push(b);views.push({buffer:0,byteOffset:offset,byteLength:b.length});offset+=b.length;
  const a={bufferView:views.length-1,componentType:component,count:xs.length/width,type};
  if(bounds){a.min=Array.from({length:width},(_,i)=>Math.min(...xs.filter((_,j)=>j%width===i)));a.max=Array.from({length:width},(_,i)=>Math.max(...xs.filter((_,j)=>j%width===i)));}
  accessors.push(a);return accessors.length-1;
 }
 const attributes={POSITION:add(POS,"VEC3",3,5126,true),NORMAL:add([0,0,1,0,0,1,0,0,1,0,0,1],"VEC3",3)};
 const target=add([.25,0,0,.25,0,0,.25,0,0,.25,0,0],"VEC3",3,5126,true);
 const indices=add([3,0,1,1,2,3],"SCALAR",1,5123),bin=Buffer.concat(parts);
 return JSON.stringify({asset:{version:"2.0"},buffers:[{byteLength:bin.length,uri:"data:application/octet-stream;base64,"+bin.toString("base64")}],bufferViews:views,accessors,
 meshes:[{weights:[0],primitives:[{attributes,indices,targets:[{POSITION:target}]}]}],nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
async function morphFixture(t){
 const e=owner(t,Asset),model=await e.models.loadGltf(morphText(),()=>null,{lights:false}),node=model.find("Panel");
 assert.ok(Number.isInteger(node));const ids=e.scene.getGeometries(node);assert.equal(ids.length,1);
 return {e,model,node,g:ids[0]};
}
function morphOld(x){
 const {e,g,model,node}=x,a=e.geometries.readMesh(g,72);
 assert.equal(a.topology,"triangles");assert.deepEqual([...a.positions],POS);assert.deepEqual([...a.indices],[3,0,1,1,2,3]);
 assert.throws(()=>e.geometries.readMesh(g,8));assert.throws(()=>e.geometries.readAttributes(g));assert.throws(()=>e.geometries.readAttributeRange(g,"positions",0,1,12));
 model.setMorphWeights(node,[.75]);assert.deepEqual([...model.getMorphWeights(node)],[.75]);
 assert.deepEqual([...e.geometries.readMesh(g,72).indices],[3,0,1,1,2,3]);
 return {vertices:4,indices:6,authored:[3,0,1,1,2,3],morphWeight:.75,wholeSmallDenied:true,attributesDenied:true,vertexRangeDenied:true};
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R101 existing full-read and attribute-selector gap controls",t=>{
  const x=fixture(t,Engine,Raw),old=oldControl(x);mark({entry,case:"control",old});
 });
 test(entry+": R101 exact arbitrary item intervals, fixed packet and ownership",t=>{
  const x=fixture(t,Engine,Raw);requireApi(x,Raw,entry,"ranges");const {e,g,r,rg}=x,proto=Raw.prototype,original=proto[RAW],whole=proto.geometry_mesh_snapshot,attrs=proto.geometry_attributes_snapshot;
  const before=state(e,g),result=[];let calls=0,wholeCalls=0,lastArgs=null;
  try{
   proto.geometry_mesh_snapshot=proto.geometry_attributes_snapshot=function(){wholeCalls++;throw Error("unexpected whole read");};
   proto[RAW]=function(...args){calls++;assert.deepEqual(args,lastArgs);const v=original.apply(this,args);packet(v,"triangles",4,9,args[1],IND.slice(args[1],args[1]+args[2]));return v;};
   for(const [first,count]of ranges){
    const wanted=IND.slice(first,first+count);lastArgs=[g,first,count,4*count];
    const a=exact(e.geometries[API](...lastArgs),"triangles",4,9,first,wanted);result.push([...a]);a.fill(U32);
    const b=exact(e.geometries[API](...lastArgs),"triangles",4,9,first,wanted);assert.notEqual(a.buffer,b.buffer);
   }
  }finally{proto[RAW]=original;proto.geometry_mesh_snapshot=whole;proto.geometry_attributes_snapshot=attrs;}
  assert.equal(calls,12);assert.equal(wholeCalls,0);
  for(const [first,count]of ranges)packet(r[RAW](rg,first,count,count*4),"triangles",4,9,first,IND.slice(first,first+count));
  assert.deepEqual(state(e,g),before);mark({entry,case:"ranges",result,rawCalls:calls,wholeCalls,unchanged:true,owned:true});
 });
 test(entry+": R101 line, point, empty, omitted indices, wide u32 and live lifetime",t=>{
  const x=fixture(t,Engine,Raw);requireApi(x,Raw,entry,"lifetime");const {e,g,r,rg}=x;
  const line=create(e,"lines",[0,0,2,3]),point=create(e,"points",[2,0,2]),identity=e.geometries.create({positions:POS.slice(0,9)}),box=e.geometries.primitive("box"),empty=e.geometries.edges(box,Math.PI);
  const wp=new Float32Array(65537*3);const wide=e.geometries.create({positions:wp,indices:[65536,0,65535,65536],topology:"points"});
  exact(e.geometries[API](line,1,2,8),"lines",4,4,1,[0,2]);exact(e.geometries[API](point,1,2,8),"points",4,3,1,[0,2]);exact(e.geometries[API](identity,1,2,8),"triangles",3,3,1,[1,2]);
  exact(e.geometries[API](empty,0,0,0),"lines",0,0,0,[]);exact(e.geometries[API](wide,0,4,16),"points",65537,4,0,[65536,0,65535,65536]);
  assert.throws(()=>e.geometries.readMesh(wide,16));assert.throws(()=>e.geometries.readAttributes(wide,16));
  const rawWide=rawCreate(r,"points",[65536,0,65535,65536],wp);
  packet(r[RAW](rawWide,1,2,8),"points",65537,4,1,[0,65535]);
  const clone=e.geometries.clone(g),before=exact(e.geometries[API](g,2,3,12),"triangles",4,9,2,IND.slice(2,5));
  e.geometries.update(g,{indices:CHANGED});
  exact(e.geometries[API](g,2,3,12),"triangles",4,9,2,CHANGED.slice(2,5));exact(e.geometries[API](clone,2,3,12),"triangles",4,9,2,IND.slice(2,5));
  e.geometries.remove(clone);assert.throws(()=>e.geometries[API](clone,0,0,0));assert.throws(()=>e.geometries[API](U32,0,0,0));
  e.dispose();assert.deepEqual([...before],IND.slice(2,5));
  mark({entry,case:"lifetime",line:[0,2],point:[0,2],identity:[1,2],empty:true,wide:[65536,0,65535,65536],cloneBefore:IND.slice(2,5),updated:CHANGED.slice(2,5),ownedAfterDispose:true,wholeWideDenied:true});
 });
 test(entry+": R101 strict primitive and raw transport denials before/after WASM",t=>{
  const x=fixture(t,Engine,Raw);requireApi(x,Raw,entry,"denials");const {e,g,r,rg}=x,proto=Raw.prototype,original=proto[RAW],before=state(e,g);
  const base=[g,2,3,12],retired=e.geometries.clone(g);e.geometries.remove(retired);
  const dead=owner(t,Engine),deadId=create(dead);dead.dispose();const doomed=owner(t,Engine),doomedId=create(doomed);
  let calls=0,coercions=0,metadataTouches=0;
  const hostile={valueOf(){coercions++;throw Error("coercion")},toString(){coercions++;throw Error("coercion")},[Symbol.toPrimitive](){coercions++;throw Error("coercion")}};
  const common=[-1,.5,NaN,Infinity,-Infinity,null,undefined,"1",true,1n,Symbol("x"),hostile,new Number(1)];
  const bad=[];
  for(let i=0;i<4;i++)for(const v of [...common,i===3?CAP+1:U32+1]){const args=base.slice();args[i]=v;bad.push(args);}
  bad.push([g,U32,1,CAP],[g,0,U32,CAP],[g,0,3,11],[g,0,1,0],[g,0,1],[g,0],[g]);
  const good=[0,4,9,2,3,...IND.slice(2,5)],detached=Uint32Array.from(good);structuredClone(detached.buffer,{transfer:[detached.buffer]});
  const invalid=[null,{},good,Float32Array.from(good),Uint8Array.from(good),new DataView(new ArrayBuffer(32)),detached,
    Uint32Array.from(good.slice(0,-1)),Uint32Array.from([...good,0]),Uint32Array.from([3,...good.slice(1)]),
    Uint32Array.from([0,4,8,2,3,...IND.slice(2,5)]),Uint32Array.from([0,4,9,1,3,...IND.slice(2,5)]),
    Uint32Array.from([0,4,9,2,2,...IND.slice(2,5)]),Uint32Array.from([0,4,3,2,3,...IND.slice(2,5)]),
    Uint32Array.from([0,0,9,2,3,0,0,0]),Uint32Array.from([0,4,9,2,3,4,0,2]),
    new Uint32Array(new SharedArrayBuffer(good.length*4)),new Proxy(Uint32Array.from(good),{}),Object.create(Uint32Array.prototype)];
  try{
   proto[RAW]=()=>{calls++;throw Error("unexpected raw");};
   for(const args of bad)assert.throws(()=>e.geometries[API](...args));assert.throws(()=>dead.geometries[API](deadId,0,0,0),/disposed/i);
   assert.equal(calls,0);assert.equal(coercions,0);
   for(const value of invalid){proto[RAW]=()=>value;assert.throws(()=>e.geometries[API](...base));}
   const foreign=runInNewContext("new Uint32Array("+JSON.stringify([99,...good,99])+")"),view=foreign.subarray(1,1+good.length);
   for(const n of ["buffer","byteLength","byteOffset","length"])Object.defineProperty(view,n,{get(){metadataTouches++;throw Error("own metadata")}});
   proto[RAW]=()=>view;const owned=exact(e.geometries[API](...base),"triangles",4,9,2,IND.slice(2,5));foreign.fill(0);assert.deepEqual([...owned],IND.slice(2,5));
   class Sub extends Uint32Array{get length(){metadataTouches++;throw Error("sub metadata")}*[Symbol.iterator](){metadataTouches++;throw Error("sub iterator")}}
   const sub=new Sub(good);proto[RAW]=()=>sub;exact(e.geometries[API](...base),"triangles",4,9,2,IND.slice(2,5));assert.equal(metadataTouches,0);
   proto[RAW]=()=>Uint32Array.from([2,U32,U32,U32-1,1,U32-1]);exact(e.geometries[API](g,U32-1,1,4),"points",U32,U32,U32-1,[U32-1]);
   proto[RAW]=()=>{doomed.dispose();return Uint32Array.from([0,4,9,0,0]);};
   assert.throws(()=>doomed.geometries[API](doomedId,0,0,0),/disposed/i);
  }finally{proto[RAW]=original;}
  const nativeBad=[[g,10,0,0],[g,8,2,8],[retired,0,0,0],[U32,0,0,0]];
  for(const args of nativeBad)assert.throws(()=>e.geometries[API](...args));
  const rawBefore=r.geometry_mesh_snapshot(rg,84),rr=r.clone_geometry(rg);r.remove_geometry(rr);
  const rawBad=[[rg,10,0,0],[rg,8,2,8],[rg,U32,1,CAP],[rg,0,3,11],[rg,0,0,CAP+1],[rr,0,0,0],[U32,0,0,0]];
  for(const args of rawBad)assert.throws(()=>r[RAW](...args));assert.deepEqual(r.geometry_mesh_snapshot(rg,84),rawBefore);
  assert.deepEqual(state(e,g),before);
  mark({entry,case:"denials",invalidJs:bad.length,rawCalls:calls,coercions,malformedPackets:invalid.length,metadataTouches,nativeDenials:nativeBad.length,rawDenials:rawBad.length,crossRealmOffsetOwned:true,subclassIntrinsic:true,highU32Metadata:true,disposedPrePost:true,unchanged:true});
 });
}
test("GPU-capable CPU: R101 existing morph authored connectivity control",async t=>{
 const a=await morphFixture(t),old=morphOld(a);mark({entry:"GPU-capable CPU",case:"morph-control",old});
});
test("GPU-capable CPU: R101 authored connectivity ignores imported morph pose",async t=>{
 const x=fixture(t,Asset,AssetRaw),a=await morphFixture(t),old=morphOld(a);
 requireApi(x,AssetRaw,"GPU-capable CPU","morph",old);
 const before=state(a.e,a.g),w=a.model.getMorphWeights(a.node);
 const result=exact(a.e.geometries[API](a.g,1,2,8),"triangles",4,6,1,[0,1]);
 a.model.setMorphWeights(a.node,[.25]);exact(a.e.geometries[API](a.g,1,2,8),"triangles",4,6,1,[0,1]);
 assert.deepEqual([...result],[0,1]);assert.deepEqual([...w],[.75]);assert.deepEqual(a.e.geometries.readMesh(a.g),before.mesh);
 mark({entry:"GPU-capable CPU",case:"morph",old,result:[0,1],authoredUnchanged:true,weightsChanged:true});
});
