// R102 test-first: bounded same-cardinality index editing through the actual CPU routes.
// Selected JS transport is small; native complete payload/rebuild is explicitly bounded.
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

const API="updateIndexRange",RAW="update_geometry_indices_range",CAP=64*1024*1024,U32=0xffffffff;
const POS=[0,0,0,1,0,0,1,1,0,0,1,0],IND=[3,0,1,1,2,3,3,0,2],UPDATED=[3,0,2,0,2,3,3,0,2],PATCH=[2,0];
const PAYLOAD=164,ATTR_PAYLOAD=324;
const mark=o=>console.log("R102_INDEX_RANGE_UPDATE "+JSON.stringify(o));
function owner(t,Engine){const e=new Engine(16,16);t.after(()=>e.dispose());return e;}
function rawOwner(t,Raw){const r=new Raw(16,16);t.after(()=>r.free());return r;}
function create(e,topology="triangles",indices=IND,positions=POS){return e.geometries.create({positions,indices,topology});}
function rawCreate(r){return r.create_geometry(Float32Array.from(POS),Uint32Array.from(IND),undefined,undefined,undefined,undefined,undefined,"triangles");}
function fixture(t,Engine,Raw){
 const e=owner(t,Engine),g=create(e),cl=e.geometries.clone(g),ref=create(e),m=e.materials.create({unlit:true});
 const a=e.scene.addMesh("shared A",g,m),b=e.scene.addMesh("shared B",g,m),c=e.scene.addMesh("independent clone",cl,m);
 const r=rawOwner(t,Raw),rg=rawCreate(r);
 return {e,g,cl,ref,a,b,c,r,rg};
}
function links(x){const {e,a,b,c}=x;return {nodes:e.scene.ids(),parts:[a,b,c].map(n=>e.scene.getGeometries(n))};}
function state(e,g){return {attributes:e.geometries.readAttributes(g),info:e.geometries.info(g)};}
function snapshot(e,g,first,count,items,topology="triangles",vertices=4,total=9){
 const v=e.geometries.readIndexRange(g,first,count,count*4);
 assert.deepEqual({topology:v.topology,vertexCount:v.vertexCount,totalIndexCount:v.totalIndexCount,firstIndex:v.firstIndex},{topology,vertexCount:vertices,totalIndexCount:total,firstIndex:first});
 assert.deepEqual([...v.indices],items);return v.indices;
}
function oldControl(x){
 const {e,g,cl,ref,a,b,c,r,rg}=x,before=state(e,g),binding=links(x),owned=snapshot(e,g,2,2,[1,1]);
 assert.deepEqual(binding.parts,[[g],[g],[cl]]);
 assert.deepEqual([...before.attributes.positions],POS);assert.deepEqual([...before.attributes.indices],IND);
 assert.deepEqual(state(e,cl),before);assert.throws(()=>e.geometries.readAttributes(g,PAYLOAD-1));
 const raw=r.geometry_attributes_snapshot(rg,PAYLOAD);
 assert.throws(()=>r.geometry_attributes_snapshot(rg,PAYLOAD-1));
 assert.throws(()=>e.geometries.update(g,{indices:PATCH}));
 assert.throws(()=>r.update_geometry(rg,undefined,Uint32Array.from(PATCH)));
 assert.deepEqual(state(e,g),before);assert.deepEqual(r.geometry_attributes_snapshot(rg,PAYLOAD),raw);assert.deepEqual(links(x),binding);
 assert.equal(e.geometries.update(ref,{indices:UPDATED}),e.geometries);
 const expected=state(e,ref);assert.deepEqual([...expected.attributes.indices],UPDATED);
 assert.deepEqual([...expected.attributes.normals.slice(3,6)],[0,0,0]);
 assert.deepEqual(expected.info,before.info);assert.deepEqual(state(e,cl),before);
 owned.fill(U32);snapshot(e,g,2,2,[1,1]);
 assert.deepEqual(links(x),binding);
 return {before:IND,selected:[1,1],patch:PATCH,after:UPDATED,payload:PAYLOAD,partialWholeDenied:true,legacyWholeUpdate:true,unusedNormal:[0,0,0],sharedBindingsUnchanged:true,cloneUnchanged:true,ownedRead:true};
}
function requireApi(x,Raw,entry){
 const {e,g,r,rg}=x,types=[typeof e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"only exact absent SDK and raw ABI");
 const before=state(e,g),raw=r.geometry_attributes_snapshot(rg,PAYLOAD),binding=links(x);
 assert.throws(()=>e.geometries[API](g,2,Uint16Array.from(PATCH),PAYLOAD),TypeError);
 assert.throws(()=>r[RAW](rg,2,Uint32Array.from(PATCH),PAYLOAD),TypeError);
 assert.deepEqual(state(e,g),before);assert.deepEqual(r.geometry_attributes_snapshot(rg,PAYLOAD),raw);assert.deepEqual(links(x),binding);
 mark({entry,case:"update-absent",types,errorClass:"TypeError",rawErrorClass:"TypeError",unchanged:true});
 assert.fail("R102_INDEX_RANGE_UPDATE_REQUIRED");
}
function changed(x,Raw){
 const {e,g,cl,ref,r,rg}=x,proto=Raw.prototype,before=state(e,g),binding=links(x),oldOwned=snapshot(e,g,2,2,[1,1]);
 assert.equal(e.geometries.update(ref,{indices:UPDATED}),e.geometries);
 const expected=state(e,ref);
 const foreign=runInNewContext("new Uint16Array([99,2,0,99])"),view=foreign.subarray(1,3),foreignBuffer=foreign.buffer;
 let rawCalls=0,wholeCalls=0,metadataTouches=0;
 for(const key of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(view,key,{get(){metadataTouches++;throw Error("caller metadata");}});
 Object.defineProperty(view,Symbol.iterator,{value(){metadataTouches++;throw Error("caller iterator");}});
 const oldRaw=proto[RAW],wholeNames=["update_geometry","geometry_mesh_snapshot","geometry_attributes_snapshot","geometry_index_range"],whole=wholeNames.map(n=>proto[n]);
 try{
  for(const n of wholeNames)proto[n]=()=>{wholeCalls++;throw Error("unexpected whole transport");};
  proto[RAW]=function(id,first,items,cap){
   rawCalls++;assert.deepEqual([id,first,cap],[g,2,PAYLOAD]);
   assert.equal(Object.getPrototypeOf(items),Uint32Array.prototype);
   assert.deepEqual([...items],PATCH);assert.notEqual(items.buffer,foreignBuffer);
   foreign.fill(99);assert.deepEqual([...items],PATCH);
   return oldRaw.call(this,id,first,items,cap);
  };
  assert.equal(e.geometries[API](g,2,view,PAYLOAD),e.geometries);
 }finally{proto[RAW]=oldRaw;wholeNames.forEach((n,i)=>{proto[n]=whole[i];});}
 assert.equal(rawCalls,1);assert.equal(wholeCalls,0);assert.equal(metadataTouches,0);
 assert.deepEqual(state(e,g),expected);assert.deepEqual([...expected.attributes.normals.slice(3,6)],[0,0,0]);
 assert.deepEqual(state(e,cl),before);assert.deepEqual(links(x),binding);assert.deepEqual([...oldOwned],[1,1]);
 assert.deepEqual([...before.attributes.indices],IND);
 const own=Uint32Array.from(PATCH);
 for(const patch of [own,Object.freeze([...PATCH])]){
  assert.equal(e.geometries[API](g,2,patch,PAYLOAD),e.geometries);assert.deepEqual(state(e,g),expected);
 }
 own.fill(3);assert.deepEqual(state(e,g),expected);
 r[RAW](rg,2,Uint32Array.from(PATCH),PAYLOAD);
 assert.deepEqual([...r.geometry_index_range(rg,0,9,36)],[0,4,9,0,9,...UPDATED]);
 r[RAW](rg,2,Uint32Array.from(PATCH),PAYLOAD);
 assert.deepEqual([...r.geometry_index_range(rg,0,9,36)],[0,4,9,0,9,...UPDATED]);
 return {after:UPDATED,rawCalls,wholeCalls,metadataTouches,unchangedCardinality:true,referenceExact:true,cloneUnchanged:true,sharedBindingsUnchanged:true,ownedInput:true,oldSnapshotOwned:true,noOp:true,rawTyped:true};
}
function denials(x,Engine,Raw,t){
 const {e,g,r,rg}=x,proto=Raw.prototype,original=proto[RAW],stable=state(e,g),rawStable=r.geometry_attributes_snapshot(rg,PAYLOAD);
 const binding=links(x),retired=create(e);e.geometries.remove(retired);
 const dead=owner(t,Engine),deadId=create(dead);dead.dispose();
 const doomed=owner(t,Engine),doomedId=create(doomed);
 let rawCalls=0,coercions=0;
 const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");},[Symbol.toPrimitive](){coercions++;throw Error("coercion");}};
 const badNumeric=[-1,.5,NaN,Infinity,-Infinity,null,undefined,"1",true,1n,Symbol("x"),hostile,new Number(1)];
 const base=[g,2,PATCH,PAYLOAD],bad=[];
 for(const at of [0,1,3])for(const value of [...badNumeric,at===3?CAP+1:U32+1]){
  const args=base.slice();args[at]=value;bad.push(args);
 }
 const detached=Uint32Array.from(PATCH);structuredClone(detached.buffer,{transfer:[detached.buffer]});
 const resize=new ArrayBuffer(16,{maxByteLength:16}),oob=new Uint16Array(resize,8,2);resize.resize(0);
 for(const value of [null,undefined,{},new ArrayBuffer(8),new DataView(new ArrayBuffer(8)),Float32Array.from(PATCH),Int32Array.from(PATCH),Uint8Array.from(PATCH),[],new Array(2),detached,oob,new Uint16Array(new SharedArrayBuffer(4)),new Uint32Array(new SharedArrayBuffer(8)),new Proxy(Uint32Array.from(PATCH),{}),Object.create(Uint32Array.prototype),...[...badNumeric,U32+1].map(v=>[v,0])]){
  bad.push([g,2,value,PAYLOAD]);
 }
 bad.push([g,U32,PATCH,PAYLOAD],[g,2,PATCH,7],[g,2,PATCH],[g,2],[g]);
 try{
  proto[RAW]=()=>{rawCalls++;throw Error("unexpected raw");};
  for(const args of bad)assert.throws(()=>e.geometries[API](...args));
  assert.throws(()=>dead.geometries[API](deadId,0,[0],PAYLOAD),/disposed/i);
  const reentrant=[2,0];Object.defineProperty(reentrant,0,{get(){doomed.dispose();return 2;}});
  assert.throws(()=>doomed.geometries[API](doomedId,2,reentrant,PAYLOAD),/disposed/i);
  assert.equal(rawCalls,0);assert.equal(coercions,0);
 }finally{proto[RAW]=original;}
 const badNative=[[g,8,PATCH,PAYLOAD],[g,2,[4,0],PAYLOAD],[g,2,PATCH,PAYLOAD-1],[g,2,PATCH,8],[g,2,PATCH,0],[retired,0,[0],PAYLOAD],[U32,0,[0],PAYLOAD],[g,2,[U32,0],PAYLOAD]];
 for(const args of badNative)assert.throws(()=>e.geometries[API](...args));
 const rr=r.clone_geometry(rg);r.remove_geometry(rr);
 const badRaw=[[rg,8,PATCH,PAYLOAD],[rg,2,[4,0],PAYLOAD],[rg,2,PATCH,PAYLOAD-1],[rg,2,PATCH,8],[rg,2,PATCH,0],[rg,2,PATCH,CAP+1],[rg,U32,PATCH,PAYLOAD],[rg,2,[],PAYLOAD],[rr,0,[0],PAYLOAD],[U32,0,[0],PAYLOAD],[rg,2,[U32,0],PAYLOAD]];
 for(const [id,first,patch,cap]of badRaw)assert.throws(()=>r[RAW](id,first,Uint32Array.from(patch),cap));
 assert.deepEqual(state(e,g),stable);assert.deepEqual(links(x),binding);assert.deepEqual(r.geometry_attributes_snapshot(rg,PAYLOAD),rawStable);
 return {js:bad.length,rawCalls,coercions,native:badNative.length,rawTyped:badRaw.length,disposedPrecall:true,reentrantDisposed:true,wholeCapNoOpDenied:true,unchanged:true};
}
function supplementary(x){
 const {e}=x,geo=e.geometries;
 const line=create(e,"lines",[0,0,2,3]),point=create(e,"points",[0,2,1]),wide=create(e,"points",[65536,0,65535,65536],new Float32Array(65537*3));
 assert.equal(geo[API](line,1,Uint16Array.from([3,1]),144),geo);
 snapshot(e,line,0,4,[0,3,1,3],"lines",4,4);
 assert.equal(geo[API](point,-0,[-0],140),geo);snapshot(e,point,0,3,[0,2,1],"points",4,3);
 const widePayload=65537*32+16;
 assert.throws(()=>geo[API](wide,1,[65536],widePayload-1));
 assert.equal(geo[API](wide,1,Uint32Array.from([65536]),widePayload),geo);
 snapshot(e,wide,0,4,[65536,65536,65535,65536],"points",65537,4);
 const arr=new Float32Array([.25,.5,.75,1,.125,.25,.5,1,1,.5,.25,1,1,-0,.5,1]);
 const normals=Array.from({length:4},()=>[0,-0,2]).flat(),uvs=[0,0,1,0,1,1,0,1],uvs1=[.125,.25,.75,.125,.5,.25,.125,.75],tangents=Array.from({length:4},()=>[1,-0,0,1]).flat();
 const authored=geo.create({positions:POS,indices:IND,normals,uvs,uvs1,colors:arr,tangents}),ref=geo.clone(authored);
 const old=geo.readAttributes(authored,ATTR_PAYLOAD);
 assert.throws(()=>geo.readAttributes(authored,ATTR_PAYLOAD-1));assert.throws(()=>geo[API](authored,2,PATCH,ATTR_PAYLOAD-1));
 assert.equal(geo[API](authored,2,PATCH,ATTR_PAYLOAD),geo);geo.update(ref,{indices:UPDATED});
 const now=geo.readAttributes(authored,ATTR_PAYLOAD);
 assert.deepEqual(now,geo.readAttributes(ref,ATTR_PAYLOAD));assert.deepEqual(now,{...old,indices:Uint32Array.from(UPDATED)});
 assert.deepEqual([...now.normals],normals);assert.deepEqual([...now.tangents],tangents);
 return {line:[0,3,1,3],point:[0,2,1],wide:[65536,65536,65535,65536],widePayload,authoredPayload:ATTR_PAYLOAD,authoredNormalsAndStreamsExact:true,negativeZeroCanonical:true};
}
function morphText(){
 const parts=[],views=[],accessors=[];let offset=0;
 function add(xs,type,width,component=5126,bounds=false){
  const b=Buffer.alloc(xs.length*(component===5126?4:2));xs.forEach((v,i)=>component===5126?b.writeFloatLE(v,i*4):b.writeUInt16LE(v,i*2));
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
async function morphDenial(t){
 const e=owner(t,Asset),model=await e.models.loadGltf(morphText(),()=>null,{lights:false}),node=model.find("Panel");
 assert.ok(Number.isInteger(node));const ids=e.scene.getGeometries(node);assert.equal(ids.length,1);
 const g=ids[0],before=e.geometries.readMesh(g,72);model.setMorphWeights(node,[.75]);
 assert.throws(()=>e.geometries[API](g,2,PATCH,CAP));assert.deepEqual(e.geometries.readMesh(g,72),before);
 assert.deepEqual([...model.getMorphWeights(node)],[.75]);assert.deepEqual(e.scene.getGeometries(node),ids);
 return true;
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R102 legacy whole-update gap and healthy reference",t=>{const x=fixture(t,Engine,Raw),old=oldControl(x);mark({entry,case:"control",old});});
 test(entry+": R102 bounded selected connectivity update preserves identity and streams",async t=>{
  const x=fixture(t,Engine,Raw);requireApi(x,Raw,entry);
  const result=changed(x,Raw),rejections=denials(x,Engine,Raw,t),extra=supplementary(x);
  const morph=Engine===Asset?await morphDenial(t):null;
  mark({entry,case:"update",result,rejections,extra,morph});
 });
}
