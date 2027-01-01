// R107 OLD-first: preserve the selected record across the existing packed write boundary.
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

const MODES=[
 {key:"matrix",api:"updateInstancesBatch",raw:"update_instances_batch",stride:16,x:12},
 {key:"trs",api:"updateTransformsBatch",raw:"update_transforms_batch",stride:10,x:0},
];
const mark=o=>console.log("R107_BATCH_TRANSPORT "+JSON.stringify(o));
const trs=(x,scale=[1,1,1])=>[x,0,0,0,0,0,1,...scale];
const matrix=x=>[1,0,0,0,0,1,0,0,0,0,1,0,x,0,0,1];
const rec=(m,x)=>m.key==="matrix"?matrix(x):trs(x);
const words=v=>[...new Uint32Array(Float32Array.from(v).buffer)];
const local=(s,id)=>{const t=s.getTransform(id);return [...t.position,...t.rotation,...t.scale];};
const owner=(t,E)=>{const e=new E(24,24);t.after(()=>e.dispose());return e;};
function make(t,E){
 const e=owner(t,E),s=e.scene,a=s.addGroup("first",{position:[1,0,0]}),
 b=s.addGroup("second",{position:[2,0,0]});
 assert.deepEqual([a,b],[0,1]);return {e,s,a,b};
}
const positions=f=>[f.s.getTransform(f.a).position[0],f.s.getTransform(f.b).position[0]];
const exactState=f=>[words(local(f.s,f.a)),words(local(f.s,f.b))];
function withRaw(Raw,mode,act){
 const proto=Raw.prototype,old=proto[mode.raw];
 assert.equal(typeof old,"function");let calls=0,dead=false;
 proto[mode.raw]=function(...args){
  calls++;
  // A test-only tripwire: count actual calls but never enter freed native state.
  if(dead)throw new Error("R107_RAW_AFTER_DISPOSE");
  return Reflect.apply(old,this,args);
 };
 try{return act(()=>calls,()=>{dead=true;});}
 finally{proto[mode.raw]=old;}
}
function invoke(f,m,ids,values){
 try{return {rejected:false,count:f.s[m.api](ids,values),error:"none"};}
 catch(e){return {rejected:true,count:null,error:
  String(e?.message??e).includes("R107_RAW_AFTER_DISPOSE")?"raw-after-dispose":
  String(e?.message??e).includes("TriaEngine has been disposed")?"disposed":"rejected"};}
}
function mixed(t,E,R,m,kind){
 const f=make(t,E);let reads=0,ids,values,external;
 return withRaw(R,m,calls=>{
  if(kind.startsWith("typed-id")){
   ids=new Uint32Array([f.a]);const plain=rec(m,9);
   const mutate=()=>{reads++;ids[0]=f.b;};
   if(kind==="typed-id-index"){
    const v=plain[0];Object.defineProperty(plain,0,{get(){mutate();return v;}});values=plain;
   }else{
    values=new Proxy(plain,{get(target,key,receiver){if(key==="length")mutate();return Reflect.get(target,key,receiver);}});
   }
   external=()=>ids[0];
  }else{
   values=new Float32Array(rec(m,9));const plain=[f.a];
   const mutate=()=>{reads++;values[m.x]=99;};
   if(kind==="typed-value-index"){
    Object.defineProperty(plain,0,{get(){mutate();return f.a;}});ids=plain;
   }else{
    ids=new Proxy(plain,{get(target,key,receiver){if(key==="length")mutate();return Reflect.get(target,key,receiver);}});
   }
   external=()=>values[m.x];
  }
  const o=invoke(f,m,ids,values);return {mode:m.key,kind,...o,reads,rawCalls:calls(),external:external(),positions:positions(f)};
 });
}
function storage(t,E,R,m,kind){
 const f=make(t,E);
 return withRaw(R,m,calls=>{
  let ids=new Uint32Array([f.a]),values=new Float32Array(rec(m,9));
  if(kind==="sab-id"||kind==="sab-value"){
   if(kind==="sab-id"){ids=new Uint32Array(new SharedArrayBuffer(4));ids[0]=f.a;}
   else{values=new Float32Array(new SharedArrayBuffer(m.stride*4));values.set(rec(m,9));}
  }else if(kind==="rab-id"||kind==="rab-value"){
   if(kind==="rab-id"){ids=new Uint32Array(new ArrayBuffer(4,{maxByteLength:8}),0,1);ids[0]=f.a;}
   else{values=new Float32Array(new ArrayBuffer(m.stride*4,{maxByteLength:m.stride*4+4}),0,m.stride);values.set(rec(m,9));}
  }else if(kind==="rab-oob-pair"){
   const ib=new ArrayBuffer(8,{maxByteLength:16}),vb=new ArrayBuffer((m.stride+1)*4,{maxByteLength:(m.stride+2)*4});
   ids=new Uint32Array(ib,4,1);values=new Float32Array(vb,4,m.stride);ids[0]=f.a;values.set(rec(m,9));
   ib.resize(0);vb.resize(0);assert.equal(ids.length,0);assert.equal(values.length,0);
  }else if(kind==="sab-empty"){
   ids=new Uint32Array(new SharedArrayBuffer(0));values=new Float32Array();
  }else{
   assert.equal(kind,"rab-empty");ids=new Uint32Array(new ArrayBuffer(0,{maxByteLength:4}));values=new Float32Array();
  }
  const lens=[ids.length,values.length];const o=invoke(f,m,ids,values);
  return {mode:m.key,kind,lens,...o,rawCalls:calls(),positions:positions(f)};
 });
}
function malformed(t,E,R,m,kind){
 const f=make(t,E);
 return withRaw(R,m,calls=>{
  let ids=[f.a],values=rec(m,9),hook=0;
  if(kind==="id-coercion"){
   ids[0]={[Symbol.toPrimitive](){hook++;return "0";}};
  }else if(kind==="value-coercion"){
   values[0]={toJSON(){hook++;return 9;}};
  }else if(kind==="inherited-id"){
   delete ids[0];Object.setPrototypeOf(ids,Object.create(Array.prototype,{0:{get(){hook++;return f.a;}}}));
  }else{
   assert.equal(kind,"inherited-value");const v=values[0];delete values[0];
   Object.setPrototypeOf(values,Object.create(Array.prototype,{0:{get(){hook++;return v;}}}));
  }
  const o=invoke(f,m,ids,values);
  return {mode:m.key,kind,...o,hook,rawCalls:calls(),positions:positions(f)};
 });
}
function lifetime(t,E,R,m,kind){
 const f=make(t,E);
 return withRaw(R,m,(calls,retire)=>{
  let first=0,later=0,ids,values;
  const dispose=()=>{first++;retire();f.e.dispose();};
  if(kind==="already-disposed"){
   ids=[f.a,f.b];Object.defineProperty(ids,0,{get(){later++;return f.a;}});
   values=[...rec(m,9),...rec(m,10)];dispose();
  }else if(kind==="id-accessor"){
   ids=[f.a,f.b];Object.defineProperty(ids,0,{get(){dispose();return f.a;}});
   Object.defineProperty(ids,1,{get(){later++;return f.b;}});
   values=new Float32Array([...rec(m,9),...rec(m,10)]);
  }else if(kind==="value-accessor"){
   ids=new Uint32Array([f.a]);values=rec(m,9);const x=values[0],y=values[1];
   Object.defineProperty(values,0,{get(){dispose();return x;}});
   Object.defineProperty(values,1,{get(){later++;return y;}});
  }else{
   assert.equal(kind,"length-accessor");const plain=[f.a];Object.defineProperty(plain,0,{get(){later++;return f.a;}});
   ids=new Proxy(plain,{get(target,key,receiver){if(key==="length")dispose();return Reflect.get(target,key,receiver);}});
   values=new Float32Array(rec(m,9));
  }
  const o=invoke(f,m,ids,values);
  return {mode:m.key,kind,...o,disposed:first,laterReads:later,rawCalls:calls()};
 });
}
const desiredResult={rejected:false,count:1,error:"none"},denied={rejected:true,count:null,error:"rejected"};
const target=(entry,kind,actual,want)=>{mark({entry,case:kind,rows:actual});assert.deepEqual(actual,want,"R107_BATCH_TRANSPORT_REQUIRED "+kind);};
const mixedKinds=["typed-id-index","typed-id-length","typed-value-index","typed-value-length"];
const storageKinds=["sab-id","sab-value","rab-id","rab-value","rab-oob-pair","sab-empty","rab-empty"];
const malformedKinds=["id-coercion","value-coercion","inherited-id","inherited-value"];
const lifetimeKinds=["already-disposed","id-accessor","value-accessor","length-accessor"];

for(const [entry,E,R] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R107 fixed typed offsets, own metadata and atomic packed controls",t=>{
  for(const m of MODES){
   const f=make(t,E);withRaw(R,m,calls=>{
    const ids=runInNewContext(`(()=>{const v=new Uint32Array(new ArrayBuffer(16),4,2);v.set([0,1]);return v})()`);
    const vals=runInNewContext(`(()=>{const v=new Float32Array(new ArrayBuffer(${(m.stride*2+2)*4}),4,${m.stride*2});v.set(${JSON.stringify([...rec(m,7),...rec(m,8)])});return v})()`);
    let metadata=0;
    for(const x of [ids,vals])for(const name of ["length","buffer","byteOffset",Symbol.iterator])
     Object.defineProperty(x,name,{get(){metadata++;throw new Error("must use intrinsic typed metadata");}});
    assert.equal(f.s[m.api](ids,vals),2);assert.equal(metadata,0);assert.equal(calls(),1);
    assert.deepEqual(positions(f),[7,8]);assert.deepEqual([ids[0],ids[1]],[0,1]);assert.equal(vals[m.x],7);assert.equal(vals[m.stride+m.x],8);
    // Dense ordinary arrays and duplicates retain the prior last-record policy.
    assert.equal(f.s[m.api]([f.a,f.a],[...rec(m,3),...rec(m,4)]),2);assert.deepEqual(positions(f),[4,8]);
    const baseline=exactState(f);const bad=rec(m,6);
    if(m.key==="matrix")bad[0]=0;else bad[6]=0;
    assert.throws(()=>f.s[m.api]([f.a,f.b],[...rec(m,5),...bad]));assert.deepEqual(exactState(f),baseline);
    assert.throws(()=>f.s[m.api]([f.a,0xffffffff],[...rec(m,5),...rec(m,6)]));assert.deepEqual(exactState(f),baseline);
    f.s.remove(f.b);const alive=words(local(f.s,f.a));
    assert.throws(()=>f.s[m.api]([f.a,f.b],[...rec(m,5),...rec(m,6)]));assert.deepEqual(words(local(f.s,f.a)),alive);
    assert.equal(f.s[m.api](new Uint32Array(),new Float32Array()),0);
   });
  }
  // TRS retains exact represented authored values, including signed zero/subnormal and nonunit q.
  const f=make(t,E),record=[-0,2**-149,3,0,-0,0,2,2,-0,-3];
  assert.equal(f.s.updateTransformsBatch(new Uint32Array([f.a]),new Float32Array(record)),1);
  assert.deepEqual(words(local(f.s,f.a)),words(record));
  mark({entry,case:"fixed-control",modes:2,crossRealmOffset:true,metadataReads:0,duplicateLast:true,dense:true,atomicLater:true,unknownLater:true,staleLater:true,ordinaryEmpty:true,exactTrsBits:true});
 });
 test(entry+": R107 detached buffers reject before any partner read or native call",t=>{
  for(const m of MODES)for(const kind of ["id","value","empty-id","empty-value"]){
   const f=make(t,E);withRaw(R,m,calls=>{
    let partnerReads=0,ids,values,buffer;
    if(kind.endsWith("id")){
     buffer=new ArrayBuffer(kind.startsWith("empty")?0:4);ids=new Uint32Array(buffer);
     values=rec(m,9);Object.defineProperty(values,0,{get(){partnerReads++;return 9;}});
    }else{
     buffer=new ArrayBuffer(kind.startsWith("empty")?0:m.stride*4);values=new Float32Array(buffer);
     ids=[f.a];Object.defineProperty(ids,0,{get(){partnerReads++;return f.a;}});
    }
    structuredClone(buffer,{transfer:[buffer]});
    assert.equal(buffer.detached,true);assert.equal(buffer.byteLength,0);
    assert.equal(kind.endsWith("id")?ids.length:values.length,0);
    assert.equal(invoke(f,m,ids,values).rejected,true);assert.equal(calls(),0);assert.equal(partnerReads,0);
    assert.deepEqual(positions(f),[1,2]);
   });
  }
  mark({entry,case:"detached-control",modes:2,cases:8,detachedIncludingEmpty:true,partnerReads:0,rawCalls:0,unchanged:true});
 });
 test(entry+": R107 ten thousand fixed typed batch records retain both real update routes",t=>{
  const e=owner(t,E),s=e.scene,N=10000,ids=new Uint32Array(N),values=new Float32Array(N*10),matrices=new Float32Array(N*16);
  for(let i=0;i<N;i++){ids[i]=s.addGroup("node");values.set(trs(i,[i%2?-1:1,0,2]),i*10);matrices.set(matrix(N-i),i*16);}
  assert.equal(s.updateTransformsBatch(ids,values),N);
  const first=s.readTransformsBatch(ids,N*44);assert.deepEqual(first.ids,ids);assert.deepEqual(first.transforms,values);
  assert.equal(s.updateInstancesBatch(ids,matrices),N);
  const second=s.readTransformsBatch(ids,N*44);assert.deepEqual(second.ids,ids);
  for(let i=0;i<N;i++)assert.deepEqual(Array.from(second.transforms.subarray(i*10,i*10+10)),trs(N-i));
  mark({entry,case:"large-control",records:N,trs:N,matrix:N,authoredExact:true,matrixExact:true});
 });
 test(entry+": R107 mixed typed partner snapshot precedes every ordinary array read",t=>{
  const rows=MODES.flatMap(m=>mixedKinds.map(k=>mixed(t,E,R,m,k)));
  const wanted=MODES.flatMap(m=>mixedKinds.map(kind=>({mode:m.key,kind,...desiredResult,reads:1,rawCalls:1,external:kind.startsWith("typed-id")?1:99,positions:[9,2]})));
  target(entry,"mixed",rows,wanted);
 });
 test(entry+": R107 shared and resizable backing storage is denied before native mutation",t=>{
  const rows=MODES.flatMap(m=>storageKinds.map(k=>storage(t,E,R,m,k)));
  const wanted=MODES.flatMap(m=>storageKinds.map(kind=>({mode:m.key,kind,lens:kind.endsWith("empty")||kind==="rab-oob-pair"?[0,0]:[1,m.stride],...denied,rawCalls:0,positions:[1,2]})));
  target(entry,"storage",rows,wanted);
 });
 test(entry+": R107 hostile primitive conversion and inherited array holes are never read",t=>{
  const rows=MODES.flatMap(m=>malformedKinds.map(k=>malformed(t,E,R,m,k)));
  const wanted=MODES.flatMap(m=>malformedKinds.map(kind=>({mode:m.key,kind,...denied,hook:0,rawCalls:0,positions:[1,2]})));
  target(entry,"malformed",rows,wanted);
 });
 test(entry+": R107 disposed owner stops all later caller reads before any raw call",t=>{
  const rows=MODES.flatMap(m=>lifetimeKinds.map(k=>lifetime(t,E,R,m,k)));
  const wanted=MODES.flatMap(m=>lifetimeKinds.map(kind=>({mode:m.key,kind,rejected:true,count:null,error:"disposed",disposed:1,laterReads:0,rawCalls:0})));
  target(entry,"lifetime",rows,wanted);
 });
}
