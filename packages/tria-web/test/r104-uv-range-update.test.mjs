// R104 test first: a bounded edit of stored primary sampling UV pairs, not a GPU upload.
// Existing secondary UV1 and complementary imported UV0 are distinct stored streams.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const API="updateUvsRange",RAW="update_geometry_uvs_range",CAP=64*1024*1024,U32=0xffffffff,W=96,H=72,PAYLOAD=456;
const POS=[-.5,-.625,0,-.25,-.625,0,-.375,-.375,0,.25,-.625,0,.5,-.625,0,.375,-.375,0],IND=[0,1,2,3,4,5];
const repeat=(xs,n)=>Array.from({length:n},()=>xs).flat();
const N=repeat([0,-0,2],6),T=repeat([1,-0,0,1],6),C=repeat([1,1,1,1],6);
const UV1=[.875,.75,.625,.5,.375,.25,.125,-0,.25,.5,.75,1];
const OLD=repeat([.75,.5],3),PATCH=repeat([.25,.5],3),UV=[...PATCH,...OLD],UPDATED=[...PATCH,...PATCH];
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const mark=o=>console.log("R104_UV_RANGE_UPDATE "+JSON.stringify(o));
const sha=b=>createHash("sha256").update(b).digest("hex");
function words(xs){const b=Buffer.alloc(xs.length*4);Array.from(xs).forEach((v,i)=>b.writeFloatLE(v,i*4));return Array.from(xs,(_,i)=>b.readUInt32LE(i*4));}
function wire(uv){const b=Buffer.alloc(PAYLOAD+20);let at=0;
 for(const v of [1,0,6,6,13]){b.writeUInt32LE(v,at);at+=4;}
 for(const v of [...POS,...N,...uv,...UV1,...C,...T]){b.writeFloatLE(v,at);at+=4;}
 for(const v of IND){b.writeUInt32LE(v,at);at+=4;}
 assert.equal(at,b.length);return b;
}
function expectedFrame(changed){
 const q=Buffer.from(repeat(BLACK,W*H));
 for(const [shift,second]of [[-24,changed?RED:GREEN],[0,GREEN],[24,changed?RED:GREEN]])
  for(const [left,color]of [[36,RED],[54,second]])
   for(let y=45;y<51;y++)for(let x=left+shift;x<left+shift+6;x++)
    if(2*Math.abs(2*x+1-2*(left+shift+3))<2*y+1-90)q.set(color,(y*W+x)*4);
 return q;
}
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function create(e){return e.geometries.create({positions:POS,indices:IND,normals:N,uvs:UV,uvs1:UV1,colors:C,tangents:T});}
function rawOwner(t,Raw){const r=new Raw(W,H);t.after(()=>r.free());return r;}
function rawCreate(r){return r.create_geometry(Float32Array.from(POS),Uint32Array.from(IND),Float32Array.from(N),Float32Array.from(UV),Float32Array.from(UV1),Float32Array.from(C),Float32Array.from(T),"triangles");}
function fixture(t,Engine,Raw){
 const e=owner(t,Engine),g=create(e),cl=e.geometries.clone(g),ref=create(e);
 const tex=e.textures.create({width:2,height:1,data:Uint8Array.from([...RED,...GREEN])},{colorSpace:"linear",wrapU:"clamp",wrapV:"clamp",filter:"nearest"});
 const m=e.materials.create({unlit:true,baseColor:[1,1,1,1],texture:tex});
 const a=e.scene.addMesh("left",g,m,{position:[-1,0,0]}),b=e.scene.addMesh("right",g,m,{position:[1,0,0]}),c=e.scene.addMesh("clone",cl,m);
 const r=rawOwner(t,Raw),rg=rawCreate(r);return {e,g,cl,ref,a,b,c,r,rg};
}
const state=(e,g)=>({attributes:e.geometries.readAttributes(g,PAYLOAD),info:e.geometries.info(g)});
const links=f=>({nodes:f.e.scene.ids(),parts:[f.a,f.b,f.c].map(n=>f.e.scene.getGeometries(n))});
function whole(f){return {geometry:state(f.e,f.g),clone:state(f.e,f.cl),links:links(f)};}
function assertUv(f,uv){
 const {e,g,r,rg}=f,a=e.geometries.readAttributes(g,PAYLOAD);
 assert.deepEqual(a,{positions:Float32Array.from(POS),normals:Float32Array.from(N),indices:Uint32Array.from(IND),topology:"triangles",uvs:Float32Array.from(uv),uvs1:Float32Array.from(UV1),sourceUv0:null,colors:Float32Array.from(C),tangents:Float32Array.from(T)});
 assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(rg,PAYLOAD)),wire(uv));
}
function frame(f,changed){const bytes=Buffer.from(f.e.renderCpu());assert.deepEqual(bytes,expectedFrame(changed));return sha(bytes);}
function legacy(f){
 const {e,g,cl,r,rg}=f,geo=e.geometries,before=whole(f),raw=r.geometry_attributes_snapshot(rg,PAYLOAD);
 assertUv(f,UV);assert.deepEqual(before.links.parts,[[g],[g],[cl]]);
 const oldFrame=frame(f,false),owned=geo.readAttributeRange(g,"uvs",3,3,24);
 assert.deepEqual([...owned],OLD);assert.deepEqual([...r.geometry_attribute_range(rg,2,3,3,24)],OLD);
 assert.throws(()=>geo.readAttributes(g,PAYLOAD-1));assert.throws(()=>r.geometry_attributes_snapshot(rg,PAYLOAD-1));
 // The existing full-stream writer cannot consume just the selected pairs.
 assert.throws(()=>geo.update(g,{uvs:PATCH}));assert.throws(()=>r.update_geometry(rg,undefined,undefined,undefined,Float32Array.from(PATCH)));
 assert.deepEqual(whole(f),before);assert.deepEqual(r.geometry_attributes_snapshot(rg,PAYLOAD),raw);
 assert.equal(geo.update(g,{uvs:UPDATED}),geo);r.update_geometry(rg,undefined,undefined,undefined,Float32Array.from(UPDATED));
 assertUv(f,UPDATED);const newFrame=frame(f,true);assert.notEqual(oldFrame,newFrame);
 assert.deepEqual(state(e,cl),before.clone);assert.deepEqual(links(f),before.links);assert.deepEqual([...owned],OLD);
 owned.fill(0);assert.deepEqual([...geo.readAttributeRange(cl,"uvs",3,3,24)],OLD);
 return {completePayload:PAYLOAD,selectedPayload:24,oldWords:words(OLD),patchWords:words(PATCH),wholeCapDenied:true,wholePartialDenied:true,legacyWholeEdit:true,cloneUnchanged:true,bindingsUnchanged:true,ownedRead:true,oldFrame,newFrame};
}
function requireApi(f,Raw,entry,kind){
 const {e,g,r,rg}=f,types=[typeof e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"exact old absence from both public and raw ABI");
 const old=whole(f),raw=r.geometry_attributes_snapshot(rg,PAYLOAD);
 assert.throws(()=>e.geometries[API](g,3,Float32Array.from(PATCH),PAYLOAD),TypeError);
 assert.throws(()=>r[RAW](rg,3,Float32Array.from(PATCH),PAYLOAD),TypeError);
 assert.deepEqual(whole(f),old);assert.deepEqual(r.geometry_attributes_snapshot(rg,PAYLOAD),raw);
 mark({entry,case:kind+"-absent",types,errorClass:"TypeError",rawErrorClass:"TypeError",unchanged:true});
 assert.fail("R104_UV_RANGE_UPDATE_REQUIRED");
}
function edit(f,Raw){
 const {e,g,cl,ref,r,rg}=f,geo=e.geometries,proto=Raw.prototype,old=whole(f),oldFrame=frame(f,false),held=geo.readAttributeRange(g,"uvs",3,3,24);
 geo.update(ref,{uvs:UPDATED});const reference=state(e,ref);
 const foreign=runInNewContext("Float32Array.from([99,"+PATCH.join(",")+",98])"),view=foreign.subarray(1,7),foreignBuffer=foreign.buffer;
 let rawCalls=0,wholeCalls=0,metadataTouches=0;
 for(const key of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(view,key,{get(){metadataTouches++;throw Error("caller metadata");}});
 Object.defineProperty(view,Symbol.iterator,{value(){metadataTouches++;throw Error("caller iterator");}});
 const raw=proto[RAW],blocked=["update_geometry","geometry_attributes_snapshot","geometry_mesh_snapshot","geometry_attribute_range"],saved=blocked.map(n=>proto[n]);
 try{
  for(const n of blocked)proto[n]=()=>{wholeCalls++;throw Error("unexpected whole transport");};
  proto[RAW]=function(id,first,selected,cap){
   rawCalls++;assert.deepEqual([id,first,cap],[g,3,PAYLOAD]);assert.equal(Object.getPrototypeOf(selected),Float32Array.prototype);
   assert.deepEqual(words(selected),words(PATCH));assert.notEqual(selected.buffer,foreignBuffer);
   foreign.fill(99);assert.deepEqual(words(selected),words(PATCH));
   return raw.call(this,id,first,selected,cap);
  };
  assert.equal(geo[API](g,3,view,PAYLOAD),geo);
 }finally{proto[RAW]=raw;blocked.forEach((n,i)=>{proto[n]=saved[i];});}
 assert.deepEqual([rawCalls,wholeCalls,metadataTouches],[1,0,0]);
 r[RAW](rg,3,Float32Array.from(PATCH),PAYLOAD);assertUv(f,UPDATED);assert.deepEqual(state(e,g),reference);
 assert.deepEqual(state(e,cl),old.clone);assert.deepEqual(links(f),old.links);assert.deepEqual([...held],OLD);
 const newFrame=frame(f,true);assert.notEqual(oldFrame,newFrame);
 const input=Float32Array.from(PATCH);assert.equal(geo[API](g,3,input,PAYLOAD),geo);input.fill(9);
 assert.equal(geo[API](g,3,Object.freeze([...PATCH]),PAYLOAD),geo);assert.deepEqual(state(e,g),reference);
 r[RAW](rg,3,Float32Array.from(PATCH),PAYLOAD);assertUv(f,UPDATED);
 assert.equal(geo[API](g,5,[-0,1.5],PAYLOAD),geo);r[RAW](rg,5,Float32Array.from([-0,1.5]),PAYLOAD);
 assertUv(f,[...UPDATED.slice(0,10),-0,1.5]);
 const signed=geo.readAttributeRange(g,"uvs",5,1,8);assert(Object.is(signed[0],-0));assert.equal(signed[1],1.5);
 // An implicit primary stream exists for every vertex, including nontriangles.
 const point=geo.create({positions:[0,0,0],topology:"points"}),line=geo.create({positions:[0,0,0,1,0,0],topology:"lines"});
 assert.deepEqual([...geo.readAttributeRange(point,"uvs",0,1,8)],[0,0]);
 assert.equal(geo[API](point,-0,[-0,-.25],36),geo);assert.deepEqual(words(geo.readAttributeRange(point,"uvs",0,1,8)),words([-0,-.25]));
 assert.equal(geo[API](line,1,[2,-1],72),geo);assert.deepEqual([...geo.readAttributeRange(line,"uvs",0,2,16)],[0,0,2,-1]);
 return {selectedBytes:24,completePayload:PAYLOAD,rawCalls,wholeCalls,metadataTouches,referenceExact:true,allOtherStreamsExact:true,ownedInput:true,oldSnapshotOwned:true,cloneUnchanged:true,bindingsUnchanged:true,rawExact:true,repeatNoOpValues:true,signedWords:words(signed),pointWords:words([-0,-.25]),line:[0,0,2,-1],oldFrame,newFrame};
}
function denials(f,Engine,Raw,t){
 const {e,g,r,rg}=f,geo=e.geometries,proto=Raw.prototype,raw=proto[RAW],stable=whole(f),rawStable=r.geometry_attributes_snapshot(rg,PAYLOAD);
 const retired=create(e);geo.remove(retired);const dead=owner(t,Engine),deadId=create(dead);dead.dispose();
 const doomed=owner(t,Engine),doomedId=create(doomed);
 let rawCalls=0,coercions=0;
 const poison={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");},[Symbol.toPrimitive](){coercions++;throw Error("coercion");}};
 const malformed=[-1,.5,NaN,Infinity,-Infinity,null,undefined,"1",true,1n,Symbol("x"),poison,new Number(1)];
 const base=[g,3,PATCH,PAYLOAD],bad=[];
 for(const k of [0,1,3])for(const value of [...malformed,k===3?CAP+1:U32+1]){const args=base.slice();args[k]=value;bad.push(args);}
 const detached=Float32Array.from(PATCH);structuredClone(detached.buffer,{transfer:[detached.buffer]});
 const rb=new ArrayBuffer(16,{maxByteLength:16}),oob=new Float32Array(rb,8,2);rb.resize(0);
 const invalid=[null,undefined,{},new ArrayBuffer(8),new DataView(new ArrayBuffer(8)),new Float64Array(2),new Uint32Array(2),[],[1],new Array(2),detached,oob,new Float32Array(new SharedArrayBuffer(8)),new Proxy(Float32Array.from(PATCH),{}),Object.create(Float32Array.prototype),[NaN,0],[Infinity,0],[Number.MAX_VALUE,0],[Number.MIN_VALUE,0],["1",0],[true,0],[poison,0]];
 for(const value of invalid)bad.push([g,3,value,PAYLOAD]);
 bad.push([g,U32,[0,0],PAYLOAD],[g,3,PATCH,23],[g,3,PATCH],[g,3],[g]);
 try{
  proto[RAW]=()=>{rawCalls++;throw Error("unexpected raw");};
  for(const args of bad)assert.throws(()=>geo[API](...args));
  assert.throws(()=>dead.geometries[API](deadId,0,[0,0],PAYLOAD),/disposed/i);
  const reentrant=[.25,.5];Object.defineProperty(reentrant,0,{get(){doomed.dispose();return .25;}});
  assert.throws(()=>doomed.geometries[API](doomedId,3,reentrant,PAYLOAD),/disposed/i);
  assert.deepEqual([rawCalls,coercions],[0,0]);
 }finally{proto[RAW]=raw;}
 const badNative=[[g,4,PATCH,PAYLOAD],[g,3,OLD,PAYLOAD-1],[g,3,PATCH,24],[retired,0,[0,0],PAYLOAD],[U32,0,[0,0],PAYLOAD]];
 for(const args of badNative)assert.throws(()=>geo[API](...args));
 const rr=r.clone_geometry(rg);r.remove_geometry(rr);
 const badRaw=[[rg,4,PATCH,PAYLOAD],[rg,3,OLD,PAYLOAD-1],[rg,3,PATCH,24],[rg,3,PATCH,CAP+1],[rg,U32,[0,0],PAYLOAD],[rg,3,[],PAYLOAD],[rg,3,[0],PAYLOAD],[rg,3,[NaN,0],PAYLOAD],[rg,3,[Infinity,0],PAYLOAD],[rr,0,[0,0],PAYLOAD],[U32,0,[0,0],PAYLOAD]];
 for(const [id,first,patch,cap]of badRaw)assert.throws(()=>r[RAW](id,first,Float32Array.from(patch),cap));
 assert.deepEqual(whole(f),stable);assert.deepEqual(r.geometry_attributes_snapshot(rg,PAYLOAD),rawStable);
 return {js:bad.length,rawCalls,coercions,native:badNative.length,rawTyped:badRaw.length,disposedPrecall:true,reentrantDisposed:true,wholeCapNoOpDenied:true,unchanged:true};
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R104 legacy complete UV replacement and bounded selected-read control",t=>{const f=fixture(t,Engine,Raw);mark({entry,case:"control",old:legacy(f)});});
 test(entry+": R104 selected primary UV edit, exact rendered reference and ownership",t=>{const f=fixture(t,Engine,Raw);requireApi(f,Raw,entry,"edit");mark({entry,case:"edit",result:edit(f,Raw)});});
 test(entry+": R104 bounded UV edit transport and atomic denials",t=>{const f=fixture(t,Engine,Raw);requireApi(f,Raw,entry,"denials");mark({entry,case:"denials",result:denials(f,Engine,Raw,t)});});
}
