// R103 test first: bounded selected decoded RGBA8, not a GPU readback.
// Both actual public modules exercise the CPU entry route. Synthetic packet
// substitutions below test only the JavaScript wrapper boundary.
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
const API="readRegion",RAW="texture_pixel_region",CAP=64*1024*1024,U32=0xffffffff;
const FULL=Uint8Array.from([
  1,2,3,4,11,12,13,0,21,22,23,31,31,32,33,63,
  41,42,43,127,51,52,53,0,61,62,63,85,71,72,73,171,
  81,82,83,255,91,92,93,17,101,102,103,33,111,112,113,49,
]);
const CROP=[51,52,53,0,61,62,63,85,91,92,93,17,101,102,103,33];
const PATCH=Uint8Array.from([219,31,202,0,7,9,11,255,177,44,91,13,2,4,6,128]);
const UPDATED=Uint8Array.from([
  1,2,3,4,11,12,13,0,21,22,23,31,31,32,33,63,
  41,42,43,127,219,31,202,0,7,9,11,255,71,72,73,171,
  81,82,83,255,177,44,91,13,2,4,6,128,111,112,113,49,
]);
const OPTIONS={colorSpace:"srgb",wrapU:"mirror",wrapV:"clamp",filter:"nearest"};
const OTHER={colorSpace:"linear",wrapU:"repeat",wrapV:"mirror",filter:"linear"};
const mark=o=>console.log("R103_TEXTURE_READ_REGION "+JSON.stringify(o));
const bytes=(header,pixels)=>{const b=Buffer.alloc(header.length*4);header.forEach((v,i)=>b.writeUInt32LE(v,i*4));return Uint8Array.from(Buffer.concat([b,Buffer.from(pixels)]));};
const fullPacket=(pixels=FULL)=>bytes([4,3,0,1,2,1,0],pixels);
// 11 u32 words: full dimensions, exact rectangle, color, U/V wrap, filter, linearLevelZero.
const regionPacket=(x=1,y=1,w=2,h=2,pixels=CROP,fullW=4,fullH=3,meta=[0,1,2,1,0])=>bytes([fullW,fullH,x,y,w,h,...meta],pixels);
const expectedRegion=(x,y,width,height,data,textureWidth=4,textureHeight=3,options=OPTIONS,linearLevelZero=false)=>({textureWidth,textureHeight,x,y,width,height,data:Uint8Array.from(data),...options,linearLevelZero});
function owner(t,Engine){const e=new Engine(16,16);t.after(()=>e.dispose());return e;}
function rawOwner(t,Raw){const r=new Raw(16,16);t.after(()=>r.free());return r;}
function create(e,options=OPTIONS,pixels=FULL){return e.textures.create({width:4,height:3,data:Uint8Array.from(pixels)},options);}
function rawCreate(r){return r.create_texture_with_filter(4,3,Uint8Array.from(FULL),"srgb","mirror","clamp","nearest");}
function fixture(t,Engine,Raw){
 const e=owner(t,Engine),id=create(e),peer=e.textures.clone(id),other=create(e,OTHER);
 const mats=[id,id,peer].map(texture=>e.materials.create({texture,unlit:true}));
 const mesh=e.geometries.primitive("plane"),nodes=mats.map((m,i)=>e.scene.addMesh("atlas "+i,mesh,m));
 const r=rawOwner(t,Raw),rawId=rawCreate(r);
 return {e,id,peer,other,mats,nodes,r,rawId};
}
function bindings(f){return {nodes:f.nodes.map(n=>f.e.scene.getMaterials(n)),textures:f.mats.map(m=>f.e.materials.get(m).texture),ids:f.e.scene.ids()};}
function state(f){const {e,id,peer,other}=f;return {images:[id,peer,other].map(i=>e.textures.readPixels(i,48)),bindings:bindings(f),telemetry:e.telemetry(),scene:e.exportSceneJson()};}
function oldControl(f){
 const {e,id,peer,other,r,rawId}=f,g=e.textures,held=g.readPixels(id,48),raw=r.texture_pixel_snapshot(rawId,48),initial=state(f);
 assert.deepEqual(held,{width:4,height:3,data:FULL,...OPTIONS,linearLevelZero:false});
 assert.deepEqual(g.readPixels(other,48),{width:4,height:3,data:FULL,...OTHER,linearLevelZero:false});
 assert.deepEqual(raw,fullPacket());assert.deepEqual(g.readPixels(peer,48),held);
 assert.deepEqual(bindings(f).textures,[id,id,peer]);
 assert.deepEqual([...held.data.subarray(20,28),...held.data.subarray(36,44)],CROP);
 assert.throws(()=>g.readPixels(id,16),/maxBytes/);assert.throws(()=>g.readPixels(id,47),/maxBytes/);
 assert.throws(()=>r.texture_pixel_snapshot(rawId,16),/maxBytes/);assert.throws(()=>r.texture_pixel_snapshot(rawId,47),/maxBytes/);
 assert.throws(()=>g.updateRegion(id,1,1,{width:2,height:2,data:PATCH},16),/maxBytes/);
 assert.throws(()=>r.update_texture_region(rawId,1,1,2,2,PATCH,16),/maxBytes/);
 assert.deepEqual(state(f),initial);assert.deepEqual(r.texture_pixel_snapshot(rawId,48),raw);
 const input=PATCH.slice();assert.equal(g.updateRegion(id,1,1,{width:2,height:2,data:input},48),g);input.fill(0);
 r.update_texture_region(rawId,1,1,2,2,PATCH,48);
 assert.deepEqual(g.readPixels(id,48).data,UPDATED);assert.deepEqual(r.texture_pixel_snapshot(rawId,48),fullPacket(UPDATED));
 assert.deepEqual(g.readPixels(peer,48).data,FULL);assert.deepEqual(held.data,FULL);assert.deepEqual(bindings(f),initial.bindings);
 assert.deepEqual(e.telemetry(),initial.telemetry);
 held.data.fill(0);assert.deepEqual(g.readPixels(peer,48).data,FULL);
 return {fullBytes:48,selectedBytes:16,crop:CROP,fullAndRawCapsDenied:true,editStillWholeCap:true,oldRawExact:true,legacyEdit:true,ownedRead:true,cloneUnchanged:true,bindingsUnchanged:true,noRender:true};
}
function requireApi(f,Raw,entry,desired){
 const {e,id,r,rawId}=f,types=[typeof e.textures[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"only exact absent SDK and raw ABI");
 const old=state(f),raw=r.texture_pixel_snapshot(rawId,48);
 assert.throws(()=>e.textures[API](id,1,1,2,2,16),TypeError);
 assert.throws(()=>r[RAW](rawId,1,1,2,2,16),TypeError);
 assert.deepEqual(state(f),old);assert.deepEqual(r.texture_pixel_snapshot(rawId,48),raw);
 mark({entry,case:desired+"-absent",types,errorClass:"TypeError",rawErrorClass:"TypeError",unchanged:true});
 assert.fail("R103_TEXTURE_READ_REGION_REQUIRED");
}
function exact(f,Raw){
 const {e,id,peer,other,r,rawId}=f,g=e.textures,proto=Raw.prototype,initial=state(f);
 const oldRaw=proto[RAW],wholeNames=["texture_pixel_snapshot","texture_metadata_snapshot","texture_size"],whole=wholeNames.map(n=>proto[n]);
 let rawCalls=0,wholeCalls=0,packet;
 // Insist on one selected packet, not a full texture/metadata query followed by JS cropping.
 try{
  for(const n of wholeNames)proto[n]=()=>{wholeCalls++;throw Error("unexpected whole or metadata transport");};
  proto[RAW]=function(...args){rawCalls++;assert.deepEqual(args,[id,1,1,2,2,16]);packet=oldRaw.apply(this,args);assert.deepEqual(packet,regionPacket());return packet;};
  const first=g[API](id,1,1,2,2,16);assert.deepEqual(first,expectedRegion(1,1,2,2,CROP));
  assert.equal(Object.getPrototypeOf(first.data),Uint8Array.prototype);assert.notEqual(first.data.buffer,packet.buffer);
  packet.fill(0);assert.deepEqual([...first.data],CROP);
 }finally{proto[RAW]=oldRaw;wholeNames.forEach((n,i)=>{proto[n]=whole[i];});}
 assert.deepEqual([rawCalls,wholeCalls],[1,0]);
 const a=g[API](id,1,1,2,2,16),b=g[API](id,1,1,2,2,16);
 assert.deepEqual(a,expectedRegion(1,1,2,2,CROP));assert.deepEqual(b,a);assert.notEqual(a.data.buffer,b.data.buffer);
 const edge=[111,112,113,49],column=[11,12,13,0,51,52,53,0,91,92,93,17];
 assert.deepEqual(g[API](id,3,2,1,1,4),expectedRegion(3,2,1,1,edge));
 assert.deepEqual(g[API](id,1,0,1,3,12),expectedRegion(1,0,1,3,column));
 assert.deepEqual(g[API](id,0,0,4,3,48),expectedRegion(0,0,4,3,FULL));
 assert.deepEqual(g[API](id,-0,-0,1,1,4),expectedRegion(0,0,1,1,[1,2,3,4]));
 assert.deepEqual(g[API](other,1,1,2,2,16),expectedRegion(1,1,2,2,CROP,4,3,OTHER));
 assert.deepEqual(r[RAW](rawId,1,1,2,2,16),regionPacket());
 assert.deepEqual(r[RAW](rawId,3,2,1,1,4),regionPacket(3,2,1,1,edge));
 assert.deepEqual(r[RAW](rawId,0,0,4,3,48),regionPacket(0,0,4,3,FULL));
 assert.deepEqual(state(f),initial);
 a.data.fill(7);assert.deepEqual([...b.data],CROP);assert.deepEqual(g.readPixels(id,48).data,FULL);
 const held=g[API](id,1,1,2,2,16);g.updateRegion(id,1,1,{width:2,height:2,data:PATCH},48);
 assert.deepEqual(g[API](id,1,1,2,2,16),expectedRegion(1,1,2,2,PATCH));
 assert.deepEqual(g[API](peer,1,1,2,2,16),expectedRegion(1,1,2,2,CROP));assert.deepEqual([...held.data],CROP);
 assert.deepEqual(bindings(f),initial.bindings);
 const standalone=create(e),removed=g[API](standalone,1,1,2,2,16);g.remove(standalone);
 assert.deepEqual([...removed.data],CROP);assert.throws(()=>g[API](standalone,1,1,2,2,16));
 e.dispose();assert.deepEqual([...held.data],CROP);assert.deepEqual([...removed.data],CROP);
 assert.throws(()=>g[API](id,1,1,2,2,16),/disposed/i);
 // The exact current selected view is a decoded level-zero observation, not rendered color.
 return {crop:CROP,edge,column,rawHeaderWords:11,rawPacketBytes:60,rawCalls,wholeCalls,fullExact:true,negativeZeroCanonical:true,colorAndSamplerExact:true,rawExact:true,ownedOutput:true,unchangedRead:true,cloneUnchanged:true,bindingsUnchanged:true,afterRemoveDispose:true,patch:[...PATCH],noRender:true};
}
function denials(f,Engine,Raw,t){
 const {e,id,r,rawId}=f,g=e.textures,proto=Raw.prototype,original=proto[RAW];
 const retired=create(e);g.remove(retired);const rawRetired=r.clone_texture(rawId);r.remove_texture(rawRetired);
 const initial=state(f),rawBefore=r.texture_pixel_snapshot(rawId,48);
 const dead=owner(t,Engine),deadId=create(dead);dead.dispose();
 let rawCalls=0,coercions=0;
 const poison={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");},[Symbol.toPrimitive](){coercions++;throw Error("coercion");}};
 const malformed=[-1,.5,NaN,Infinity,-Infinity,null,undefined,"1",true,1n,Symbol("x"),poison,new Number(1)];
 const base=[id,1,1,2,2,16],bad=[];
 for(let i=0;i<6;i++)for(const value of [...malformed,i===5?CAP+1:U32+1]){const args=base.slice();args[i]=value;bad.push(args);}
 bad.push([id,1,1,0,2,16],[id,1,1,2,0,16],[id,U32,1,2,2,16],[id,1,U32,2,2,16],[id,0,0,U32,U32,CAP],[id,1,1,2,2,15],[id,1,1,2,2,0],[id,1,1,2,2],[id,1,1,2],[id]);
 try{
  proto[RAW]=()=>{rawCalls++;throw Error("unexpected raw");};
  for(const args of bad)assert.throws(()=>g[API](...args));
  assert.throws(()=>dead.textures[API](deadId,1,1,2,2,16),/disposed/i);
  assert.equal(rawCalls,0);assert.equal(coercions,0);
 }finally{proto[RAW]=original;}
 for(const args of [[id,3,2,2,1,8],[id,2,2,1,2,8],[id,4,0,1,1,4],[id,0,3,1,1,4],[retired,0,0,1,1,4],[U32,0,0,1,1,4]])assert.throws(()=>g[API](...args));
 const rawBad=[[rawId,3,2,2,1,8],[rawId,2,2,1,2,8],[rawId,4,0,1,1,4],[rawId,0,3,1,1,4],[rawRetired,0,0,1,1,4],[U32,0,0,1,1,4],[rawId,0,0,0,1,4],[rawId,0,0,1,0,4],[rawId,U32,0,2,1,8],[rawId,0,U32,1,2,8],[rawId,0,0,U32,U32,CAP],[rawId,1,1,2,2,15],[rawId,1,1,2,2,0],[rawId,1,1,2,2,CAP+1]];
 for(const args of rawBad)assert.throws(()=>r[RAW](...args));
 assert.deepEqual(state(f),initial);assert.deepEqual(r.texture_pixel_snapshot(rawId,48),rawBefore);
 return {js:bad.length,rawCalls,coercions,native:6,rawTyped:rawBad.length,disposedPrecall:true,unchanged:true};
}
function wrapper(f,Engine,Raw,t){
 const {e,id}=f,g=e.textures,proto=Raw.prototype,original=proto[RAW],initial=state(f),valid=regionPacket();
 const badPacket=(header,value)=>{const q=valid.slice();new DataView(q.buffer).setUint32(header*4,value,true);return q;};
 const detached=valid.slice();structuredClone(detached.buffer,{transfer:[detached.buffer]});
 const resized=new ArrayBuffer(valid.length+8,{maxByteLength:valid.length+8}),oob=new Uint8Array(resized,4,valid.length);resized.resize(0);
 const shared=new Uint8Array(new SharedArrayBuffer(valid.length));shared.set(valid);
 const extended=new Uint8Array(valid.length+1);extended.set(valid);
 const invalid=[null,{},[...valid],valid.buffer,new DataView(valid.buffer),new Int8Array(valid),new Uint8ClampedArray(valid),new Proxy(valid,{}),Object.create(Uint8Array.prototype),shared,detached,oob,valid.slice(0,-1),extended,
  badPacket(0,0),badPacket(1,0),badPacket(0,2),badPacket(1,2),badPacket(2,0),badPacket(3,0),badPacket(4,1),badPacket(5,1),badPacket(6,2),badPacket(7,3),badPacket(8,3),badPacket(9,2),badPacket(10,2),badPacket(10,1),badPacket(0,U32),badPacket(1,U32)];
 let rawCalls=0,metadataTouches=0,prototypeTouches=0,accepted,prototypeAccepted;
 const foreign=runInNewContext("Uint8Array.from([99,98,"+[...valid].join(",")+",97]).subarray(2,"+(valid.length+2)+")");
 const intrinsic=Object.getPrototypeOf(Uint8Array.prototype);
 const buffer=Object.getOwnPropertyDescriptor(intrinsic,"buffer").get,foreignBuffer=buffer.call(foreign);
 const hostile=()=>{metadataTouches++;throw Error("caller view metadata");};
 for(const key of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(foreign,key,{get:hostile});
 Object.defineProperty(foreign,Symbol.iterator,{value:hostile});
 Object.defineProperty(foreign,"slice",{value:hostile});Object.defineProperty(foreign,"subarray",{value:hostile});
 Object.defineProperty(foreign,"constructor",{get:hostile});
 const doomed=owner(t,Engine),doomedId=create(doomed);
 const local=Uint8Array.from(valid),A8=Uint8Array;
 const fail=()=>{prototypeTouches++;throw Error("mutable typed-array hook");};
 const changes=[
  ...["length","buffer","byteOffset","byteLength"].map(key=>[intrinsic,key,{get:fail,configurable:true}]),
  [intrinsic,Symbol.iterator,{value:fail,configurable:true}],
  [intrinsic,"slice",{value:fail,configurable:true}],
  [intrinsic,"subarray",{value:fail,configurable:true}],
  [intrinsic,"set",{value:fail,configurable:true}],
  [A8.prototype,"constructor",{value:{get [Symbol.species](){return fail();}},configurable:true}],
  [globalThis,"Uint8Array",{value:fail,configurable:true}],
 ];
 const descriptors=changes.map(([target,key])=>[target,key,Object.getOwnPropertyDescriptor(target,key)]);
 try{
  for(const item of invalid){proto[RAW]=()=>{rawCalls++;return item;};assert.throws(()=>g[API](id,1,1,2,2,16));}
  proto[RAW]=()=>{rawCalls++;return foreign;};accepted=g[API](id,1,1,2,2,16);
  assert.deepEqual(accepted,expectedRegion(1,1,2,2,CROP));assert.notEqual(accepted.data.buffer,foreignBuffer);
  new Uint8Array(foreignBuffer).fill(0);assert.deepEqual([...accepted.data],CROP);assert.equal(metadataTouches,0);
  proto[RAW]=()=>{rawCalls++;return local;};
  try{
   for(const [target,key,descriptor] of changes)Object.defineProperty(target,key,descriptor);
   prototypeAccepted=g[API](id,1,1,2,2,16);
  }finally{for(const [target,key,descriptor] of descriptors.reverse()){
   if(descriptor)Object.defineProperty(target,key,descriptor);else delete target[key];
  }}
  assert.equal(prototypeTouches,0);assert.deepEqual(prototypeAccepted,expectedRegion(1,1,2,2,CROP));
  assert.notEqual(prototypeAccepted.data.buffer,local.buffer);local.fill(0);assert.deepEqual([...prototypeAccepted.data],CROP);
  proto[RAW]=()=>{rawCalls++;doomed.dispose();return valid;};assert.throws(()=>doomed.textures[API](doomedId,1,1,2,2,16),/disposed/i);
 }finally{proto[RAW]=original;}
 assert.equal(rawCalls,invalid.length+3);assert.deepEqual(state(f),initial);
 return {invalidPackets:invalid.length,rawCalls,metadataTouches,prototypeTouches,foreignOffset:true,ownedCopy:true,disposedDuringCall:true,unchanged:true};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R103 legacy whole-read cap and rectangular edit controls",t=>{const f=fixture(t,Engine,Raw);mark({entry,case:"control",old:oldControl(f)});});
 test(entry+": R103 selected top-first RGBA rectangle and ownership",t=>{const f=fixture(t,Engine,Raw);requireApi(f,Raw,entry,"region");mark({entry,case:"region",result:exact(f,Raw)});});
 test(entry+": R103 numeric range and malformed packet denials",t=>{const f=fixture(t,Engine,Raw);requireApi(f,Raw,entry,"denials");mark({entry,case:"denials",result:denials(f,Engine,Raw,t),wrapper:wrapper(f,Engine,Raw,t)});});
}
