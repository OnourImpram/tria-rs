// R106 OLD-first: sparse authored local transform snapshots for existing packed updates.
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

const API="readTransformsBatch", RAW="node_transforms_batch", MAGIC=0x31535442;
const W=80,H=60,MAX=3.4028234663852886e38,MIN=2**-149,CAP=16*1024*1024,ROW=44;
const mark=o=>console.log("R106_TRANSFORM_BATCH "+JSON.stringify(o));
const sha=b=>createHash("sha256").update(b).digest("hex");
const bits=values=>[...new Uint32Array(Float32Array.from(values).buffer)];
const local=(s,id)=>{const {position,rotation,scale}=s.getTransform(id);return [...position,...rotation,...scale];};
const A=[-0,2,3,0,-0,0,2,2,-0,-3],B=[1,-0,5,-0,0,0,-2,-1,0,4];
const GOLD={zeroId:true,signedZero:true,nonunitQuaternion:true,negativeScale:true,zeroScale:true,hiddenChild:true,roundTrip:true,rgba:"03f221aa20aa3fbfc4ea1c509685ed8568e73072e7a8159393f1c8dcda06149b"};
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());return e;
}
function make(t,Engine){
 const e=owner(t,Engine),s=e.scene;
 e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
 const a=s.addGroup("zero parent",{visible:false});
 const b=s.addGroup("child",{parent:a,visible:true});
 assert.deepEqual([a,b],[0,1]);
 const g=e.geometries.create({positions:[0,0,0],indices:[0],topology:"points"});
 const m=e.materials.create({unlit:true,baseColor:[0,1,0,1]});
 const p=s.addMesh("visible independent point",g,m);
 assert.equal(s.updateTransformsBatch([a,b],[...A,...B]),2);
 assert.deepEqual(bits(local(s,a)),bits(A));assert.deepEqual(bits(local(s,b)),bits(B));
 assert.equal(s.getParent(a),null);assert.equal(s.getParent(b),a);
 assert.equal(s.isVisible(a),false);assert.equal(s.isVisible(b),true);
 return {e,s,a,b,p,g,m};
}
function frame(f){
 const expected=Buffer.alloc(W*H*4);expected.fill(Buffer.from([0,0,0,255]));
 expected.set([0,255,0,255],4*(H/2*W+W/2));
 const actual=Buffer.from(f.e.renderCpu());assert.deepEqual(actual,expected);
 assert.equal(f.e.pickRawPointPixel(W/2,H/2)?.nodeId,f.p);assert.equal(sha(actual),GOLD.rgba);
 return actual;
}
function state(f){
 const {e,s}=f;
 return {ids:s.ids(),rows:s.ids().map(id=>[id,s.getName(id),s.getParent(id),s.isVisible(id),bits(local(s,id)),s.getGeometries(id),s.getMaterials(id)]),telemetry:e.telemetry(),json:e.exportSceneJson()};
}
function controls(t,Engine){
 const f=make(t,Engine),{s,a,b,e}=f,initial=frame(f),before=state(f);
 const old=[...local(s,a),...local(s,b)];
 // Existing packed update accepts duplicates and keeps the last authored row.
 const alternate=[4,5,6,0,0,0,1,1,2,-1];
 assert.equal(s.updateTransformsBatch([a,a,b],[...alternate,...A,...alternate]),3);
 assert.deepEqual(bits(local(s,a)),bits(A));assert.deepEqual(bits(local(s,b)),bits(alternate));
 assert.equal(s.updateTransformsBatch([a,b],old),2);
 assert.deepEqual(state(f),before);assert.deepEqual(frame(f),initial);
 return {...f,initial};
}
function overflow(t,Engine){
 const e=owner(t,Engine),s=e.scene;
 const parent=s.addGroup("overflow parent",{scale:[MAX,1,1],visible:false});
 const child=s.addGroup("valid hidden local",{parent,scale:[2,1,1],position:[-0,3,4],rotation:[0,0,0,2]});
 const want=[-0,3,4,0,0,0,2,2,1,1];
 assert.equal(parent,0);assert.deepEqual(bits(local(s,child)),bits(want));
 assert.throws(()=>s.worldMatrix(child));assert.throws(()=>s.hierarchySnapshot(16,4096));
 assert.equal(s.getParent(child),parent);assert.equal(s.isVisible(parent),false);
 return {e,s,parent,child,want};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.s[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"partial R106 API is not the frozen OLD baseline");
 const before=state(f);assert.throws(()=>f.s[API]([f.a],ROW),TypeError);
 assert.deepEqual(state(f),before);assert.deepEqual(frame(f),f.initial);
 mark({entry,case:kind+"-absent",gold:GOLD,types,missingFacadeInvocations:1,unchanged:true});
 assert.fail("R106_TRANSFORM_BATCH_REQUIRED "+kind);
}
function result(s,ids,expect,cap=ids.length*ROW){
 const got=s[API](ids,cap);
 assert.deepEqual(Object.keys(got).sort(),["ids","transforms"]);
 assert.ok(got.ids instanceof Uint32Array && got.transforms instanceof Float32Array);
 assert.deepEqual([...got.ids],Array.from(ids));assert.deepEqual(bits(got.transforms),bits(expect));
 assert.notEqual(got.ids.buffer,got.transforms.buffer);
 return got;
}
function rawGroup(raw,name,position,rotation,scale,parent=undefined){
 return raw.add_node(name,parent,undefined,undefined,new Float32Array([...position,...rotation,...scale]),false);
}
function expectedPacket(ids,values){
 assert.equal(values.length,ids.length*10);
 const out=[MAGIC,ids.length];for(let i=0;i<ids.length;i++)out.push(ids[i],...bits(values.slice(i*10,i*10+10)));
 return Uint32Array.from(out);
}
const flip=(x,i,value)=>{const y=x.slice();y[i]=value;return y;};
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R106 retained authored local values packed edit round trip and point frame",t=>{
  const f=controls(t,Engine);assert.equal(Object.is(local(f.s,f.a)[0],-0),true);
  assert.equal(Object.is(local(f.s,f.a)[8],-0),true);
  mark({entry,case:"control",gold:GOLD});
 });
 test(entry+": R106 retained local values remain legal beneath invalid authored world",t=>{
  const f=overflow(t,Engine),before=f.e.telemetry();
  assert.deepEqual(bits(local(f.s,f.child)),bits(f.want));
  const stale=f.s.addGroup("retired");f.s.remove(stale);assert.throws(()=>f.s.getTransform(stale));
  assert.deepEqual(bits(local(f.s,f.child)),bits(f.want));
  assert.equal(f.e.telemetry().frame_count,before.frame_count);
  mark({entry,case:"local-only-control",localWords:bits(f.want),parent:0,worldDenied:true,hierarchyDenied:true,staleDenied:true});
 });
 test(entry+": R106 selected local transform batch order duplicate identity and owned restore",t=>{
  const f=controls(t,Engine);requireApi(f,Raw,entry,"ordered");const {s,a,b,e}=f,before=state(f);
  const ids=new Uint32Array([b,a,b]),expect=[...B,...A,...B];
  const snapshot=result(s,ids,expect);
  assert.notEqual(snapshot.ids.buffer,ids.buffer);
  assert.deepEqual(state(f),before);ids.fill(99);
  assert.deepEqual([...snapshot.ids],[b,a,b]);assert.deepEqual(bits(snapshot.transforms),bits(expect));
  const second=result(s,[b,a,b],expect);
  second.ids[0]=99;second.transforms[0]=99;
  assert.deepEqual(state(f),before);assert.deepEqual(bits(snapshot.transforms),bits(expect));
  const changed=[9,8,7,0,0,0,1,1,1,1];
  assert.equal(s.updateTransformsBatch([a,b],[...changed,...changed]),2);
  assert.equal(s.updateTransformsBatch(snapshot.ids,snapshot.transforms),3);
  assert.deepEqual(state(f),before);assert.deepEqual(frame(f),f.initial);
  const held=result(s,[a],A);
  e.dispose();assert.deepEqual([...held.ids],[a]);assert.deepEqual(bits(held.transforms),bits(A));
  mark({entry,case:"ordered",gold:GOLD,records:3,duplicateOrder:true,ownedAfterInputAndOwner:true,noRenderRead:true,roundTrip:true,completeFrame:true});
 });
 test(entry+": R106 bounded sparse authored selection through invalid world and stale records",t=>{
  const f=controls(t,Engine);requireApi(f,Raw,entry,"bounded");const q=overflow(t,Engine);
  const f0=q.e.telemetry();
  const got=result(q.s,[q.child],q.want,ROW);assert.deepEqual(q.e.telemetry(),f0);
  assert.throws(()=>q.s.worldMatrix(q.child));
  const ids=[],values=[];
  for(let i=0;i<256;i++){
   const id=q.s.addGroup("sparse node "+i,{position:[i,-0,-i],scale:[-1,0,1]});
   const want=[i,-0,-i,0,0,0,1,-1,0,1];
   assert.deepEqual(bits(local(q.s,id)),bits(want));ids.push(id);values.push(want);
  }
  const selected=[],expected=[];
  for(let i=0;i<1024;i++){
   const index=(i*73)%256;selected.push(ids[index]);expected.push(...values[index]);
  }
  const cap=selected.length*ROW;assert.equal(cap,45056);
  result(q.s,new Uint32Array(selected),expected,cap);
  assert.throws(()=>q.s[API](selected,cap-1));assert.throws(()=>q.s[API]([q.child],0));
  result(q.s,[],[],0);result(q.s,new Uint32Array(),[],CAP);
  const stale=q.s.addGroup("retired");q.s.remove(stale);
  const before=q.s.ids(),localBefore=bits(local(q.s,q.child)),telemetry=q.e.telemetry();
  for(const missing of [stale,0xffffffff])assert.throws(()=>q.s[API]([q.child,missing],2*ROW));
  assert.deepEqual(q.s.ids(),before);assert.deepEqual(bits(local(q.s,q.child)),localBefore);
  assert.deepEqual(q.e.telemetry(),telemetry);assert.deepEqual(bits(got.transforms),bits(q.want));
  mark({entry,case:"bounded",gold:GOLD,selectedRecords:1024,distinctSelected:256,payload:45056,capExact:true,capBelowDenied:true,emptyZero:true,staleLaterDenied:true,unknownLaterDenied:true,invalidWorldLocal:true,sceneUnchanged:true});
 });
 test(entry+": R106 strict input liveness and exact owned uint32 packet transport",t=>{
  const f=controls(t,Engine);requireApi(f,Raw,entry,"denials");const {s,a,b}=f;
  const raw=new Raw(W,H);t.after(()=>raw.free());
  const rid=rawGroup(raw,"zero",A.slice(0,3),A.slice(3,7),A.slice(7));
  const sid=rawGroup(raw,"child",B.slice(0,3),B.slice(3,7),B.slice(7),rid);
  assert.deepEqual([rid,sid],[0,1]);
  const original=Raw.prototype[RAW],before=state(f);let calls=0,coercions=0,metadataReads=0,iteratorReads=0,later=0;
  const hostile={valueOf(){coercions++;return 0;},toString(){coercions++;return "0";},toJSON(){coercions++;return 0;}};
  const shared=new Uint32Array(new SharedArrayBuffer(4));
  const detached=new Uint32Array([a]);structuredClone(detached.buffer,{transfer:[detached.buffer]});
  const resizable=new ArrayBuffer(4,{maxByteLength:8}),resizableView=new Uint32Array(resizable);
  const outOfBounds=new Uint32Array(resizable,0,1);resizable.resize(0);
  const inBoundsResizable=new Uint32Array(new ArrayBuffer(4,{maxByteLength:8}));
  const inherited=[];inherited.length=1;const ancestor=Object.create(Array.prototype);Object.defineProperty(ancestor,"0",{get(){later++;return a;}});Object.setPrototypeOf(inherited,ancestor);
  const malformed=[null,undefined,{},[NaN],[Infinity],[-1],[.5],[2**32],["0"],[0n],[Symbol()],[new Number(0)],[hostile],new Array(1),inherited,new Float32Array([0]),new Int32Array([0]),new Uint16Array([0]),new Proxy(new Uint32Array([a]),{}),shared,detached,resizableView,outOfBounds,inBoundsResizable,{length:1,0:a},new DataView(new ArrayBuffer(4)),new Proxy([],{get(t,k){return k==="length"?NaN:Reflect.get(t,k);}})];
  const badCaps=[NaN,Infinity,-1,.5,CAP+1,2**32,"44",44n,Symbol(),new Number(44),hostile];
  const hook=()=>{Raw.prototype[RAW]=function(...args){calls++;return original.apply(this,args);};};
  try{
   hook();
   for(const ids of malformed)assert.throws(()=>s[API](ids,ROW));
   for(const cap of badCaps)assert.throws(()=>s[API]([a],cap));
   assert.throws(()=>s[API]([a,b],ROW));
   assert.equal(calls,0);assert.equal(coercions,0);assert.equal(later,0);
   const valid=[a,b];const reads=[0,0];let lengthReads=0;const once=new Proxy(valid,{get(t,k){if(k==="length")lengthReads++;if(k==="0"||k==="1"){const i=Number(k);return ++reads[i]===1?t[i]:9999;}if(k===Symbol.iterator){iteratorReads++;throw Error("iterator");}return Reflect.get(t,k);}});
   const owned=s[API](once,2*ROW);assert.deepEqual([...owned.ids],[a,b]);assert.deepEqual(bits(owned.transforms),bits([...A,...B]));assert.deepEqual(reads,[1,1]);assert.equal(lengthReads,1);
   const foreign=runInNewContext("new Uint32Array([99,0,1,88]).subarray(1,3)");
   for(const key of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(foreign,key,{get(){metadataReads++;throw Error("metadata");}});
   const copied=s[API](foreign,2*ROW);assert.deepEqual([...copied.ids],[a,b]);assert.deepEqual(bits(copied.transforms),bits([...A,...B]));
   foreign[0]=99;assert.deepEqual([...copied.ids],[a,b]);
   assert.equal(calls,2);
   let packet;Raw.prototype[RAW]=function(...args){packet=original.apply(this,args);return packet;};
   const validResult=s[API]([b,a,b],3*ROW),good=expectedPacket([b,a,b],[...B,...A,...B]);
   assert.ok(packet instanceof Uint32Array);assert.deepEqual(packet,good);
   validResult.ids[0]=99;validResult.transforms[0]=89;assert.deepEqual(packet,good);
   packet[2]=99;assert.deepEqual([...validResult.ids],[99,a,b]);assert.equal(validResult.transforms[0],89);
   const sharedPacket=new Uint32Array(new SharedArrayBuffer(good.byteLength));sharedPacket.set(good);
   const detachedPacket=good.slice();structuredClone(detachedPacket.buffer,{transfer:[detachedPacket.buffer]});
   const rabPacket=new Uint32Array(new ArrayBuffer(good.byteLength,{maxByteLength:good.byteLength+4}));rabPacket.set(good);
   const zeroQuat=good.slice();zeroQuat.fill(0,6,10);
   const malformedPackets=[Array.from(good),new Float32Array(good),good.slice(0,-1),Uint32Array.from([...good,0]),flip(good,0,0),flip(good,1,2),flip(good,2,a),flip(good,3,0x7fc00000),flip(good,8,0x7f800000),flip(good,12,0xff800000),zeroQuat,new Proxy(good,{}),sharedPacket,detachedPacket,rabPacket];
   for(const bad of malformedPackets){Raw.prototype[RAW]=()=>bad;assert.throws(()=>s[API]([b,a,b],3*ROW));}
   const foreignPacket=runInNewContext("new Uint32Array([99,...good,88]).subarray(1,good.length+1)",{good:[...good]});
   for(const key of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(foreignPacket,key,{get(){metadataReads++;throw Error("metadata");}});
   Object.defineProperty(foreignPacket,Symbol.iterator,{get(){iteratorReads++;throw Error("iterator");}});
   Object.defineProperty(foreignPacket,"subarray",{get(){iteratorReads++;throw Error("subarray");}});
   Raw.prototype[RAW]=()=>foreignPacket;
   const returned=s[API]([b,a,b],3*ROW);assert.deepEqual([...returned.ids],[b,a,b]);assert.deepEqual(bits(returned.transforms),bits([...B,...A,...B]));
   foreignPacket[2]=99;foreignPacket[3]=0;assert.deepEqual([...returned.ids],[b,a,b]);assert.deepEqual(bits(returned.transforms),bits([...B,...A,...B]));
   Raw.prototype[RAW]=original;
   const native=raw[RAW](new Uint32Array([sid,rid,sid]),3*ROW);assert.deepEqual(native,expectedPacket([sid,rid,sid],[...B,...A,...B]));
   assert.deepEqual(raw[RAW](new Uint32Array(),0),new Uint32Array([MAGIC,0]));
   for(const [ids,cap] of [[[rid],ROW-1],[[rid,sid],ROW],[[rid,0xffffffff],2*ROW],[[],CAP+1]])assert.throws(()=>raw[RAW](new Uint32Array(ids),cap));
   raw.remove_node(sid);assert.throws(()=>raw[RAW](new Uint32Array([rid,sid]),2*ROW));
   assert.deepEqual(raw[RAW](new Uint32Array([rid]),ROW),expectedPacket([rid],A));
   hook();const prior=calls;
   const dead=owner(t,Engine),deadScene=dead.scene;dead.dispose();assert.throws(()=>deadScene[API]([],0),/disposed/i);
   const duringLength=owner(t,Engine),lid=duringLength.scene.addGroup("length");
   const lengthProxy=new Proxy([lid],{get(target,key){if(key==="length"){duringLength.dispose();return 1;}if(key==="0")later++;return Reflect.get(target,key);}});
   assert.throws(()=>duringLength.scene[API](lengthProxy,ROW),/disposed/i);
   const duringOwn=owner(t,Engine),oid=duringOwn.scene.addGroup("own");
   const ownProxy=new Proxy([oid],{getOwnPropertyDescriptor(target,key){if(key==="0")duringOwn.dispose();return Reflect.getOwnPropertyDescriptor(target,key);},get(target,key){if(key==="0")later++;return Reflect.get(target,key);}});
   assert.throws(()=>duringOwn.scene[API](ownProxy,ROW),/disposed/i);
   const duringRead=owner(t,Engine),xid=duringRead.scene.addGroup("read");
   const read=[xid,xid];Object.defineProperty(read,"0",{get(){duringRead.dispose();return xid;}});Object.defineProperty(read,"1",{get(){later++;return xid;}});
   assert.throws(()=>duringRead.scene[API](read,2*ROW),/disposed/i);
   assert.equal(calls,prior);assert.equal(later,0);
   const duringRaw=owner(t,Engine),n=duringRaw.scene.addGroup("return");
   Raw.prototype[RAW]=()=>{duringRaw.dispose();return expectedPacket([n],[0,0,0,0,0,0,1,1,1,1]);};
   assert.throws(()=>duringRaw.scene[API]([n],ROW),/disposed/i);
   assert.deepEqual(state(f),before);
  }finally{Raw.prototype[RAW]=original;}
  assert.equal(coercions,0);assert.equal(metadataReads,0);assert.equal(iteratorReads,0);assert.equal(later,0);assert.deepEqual(frame(f),f.initial);
  mark({entry,case:"denials",gold:GOLD,invalidInputs:27,invalidCaps:11,rawBeforeInputValidation:0,coercions:0,readOnce:true,metadataReads:0,iteratorReads:0,malformedPackets:15,foreignOffsetOwned:true,nativeDenials:5,disposedBeforeRaw:4,disposedAfterRaw:1,laterReadsAfterDispose:0,sceneUnchanged:true,completeFrame:true});
 });
}
