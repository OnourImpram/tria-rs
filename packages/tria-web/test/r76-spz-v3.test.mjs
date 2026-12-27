// Original standalone SPZ v3 fixture, both CPU-capable entries. No network or provider model.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {gzipSync,constants} from "node:zlib";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as RawBase} from "../wasm/tria_wasm.js";
import {TriaEngine as RawAsset} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const W=96,H=80,CAP=256*1024*1024,MARK="R76_SPZ_WEB ",ABSENT="R76_EXPECTED_MISSING_WEB_SPZ_V3";
const POS=[[-.5,-.25,0],[.5,.25,.125]],RGB=[[255,128,0],[0,255,128]],SCALE=[[128,144,136],[136,128,144]];
const SH=new Map([["0,1,0",160],["0,5,2",96],["0,11,1",144],["1,0,2",64],["1,1,0",192],["1,8,1",176]]);
const coeff=(i,b,k)=>SH.get([i,b,k].join(","))??128;
const count=d=>(d+1)**2-1;
function wire(d,aa){
 const b=Buffer.alloc(56+6*count(d));b.write("NGSP");b.writeUInt32LE(3,4);b.writeUInt32LE(2,8);b.set([d,12,Number(aa),0],12);
 let at=16;for(const p of POS)for(const x of p){b.writeIntLE(x*4096,at,3);at+=3;}
 b.set([255,255],at);at+=2;b.set(RGB.flat(),at);at+=6;b.set(SCALE.flat(),at);at+=6;
 b.writeUInt32LE(0xc0000000,at);b.writeUInt32LE(0xc0000000,at+4);at+=8;assert.equal(at,56);
 for(let i=0;i<2;i++)for(let j=0;j<count(d);j++)for(let k=0;k<3;k++)b[at++]=coeff(i,j,k);
 assert.equal(at,b.length);return b;
}
const member=(d,aa,fixed=false)=>gzipSync(wire(d,aa),fixed?{level:9,strategy:constants.Z_FIXED}:{level:0});
function ply(d){
 const ns=["x","y","z","f_dc_0","f_dc_1","f_dc_2",...Array.from({length:3*count(d)},(_,i)=>"f_rest_"+i),"opacity","scale_0","scale_1","scale_2","rot_0","rot_1","rot_2","rot_3"];
 const header=Buffer.from("ply\nformat binary_little_endian 1.0\nelement vertex 2\n"+ns.map(n=>"property float "+n+"\n").join("")+"end_header\n");
 const dc=[[3.3333333,.013071895,-3.3333333],[-3.3333333,3.3333333,.013071895]],logs=[[-2,-1,-1.5],[-1.5,-2,-1]];
 const b=Buffer.alloc(2*ns.length*4);
 for(let i=0;i<2;i++){
  const values=[...POS[i],...dc[i]];
  for(let k=0;k<3;k++)for(let j=0;j<count(d);j++)values.push((coeff(i,j,k)-128)/128);
  values.push(Infinity,...logs[i],1,0,0,0);assert.equal(values.length,ns.length);
  values.forEach((v,j)=>b.writeFloatLE(v,4*(i*ns.length+j)));
 }
 return Buffer.concat([header,b]);
}
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log(MARK+JSON.stringify(o));
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());view(e,4);e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function rawOwner(t,Raw){
 const e=new Raw(W,H);t.after(()=>e.free());rawView(e,4);e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;
}
function view(e,z){e.camera.lookAt({eye:[0,0,z],target:[0,0,0],up:[0,1,0],fovY:.9,near:.1,far:20});}
function rawView(e,z){e.set_camera_with_up(Float32Array.of(0,0,z),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.1,20);}
const frame=e=>Buffer.from(e.renderCpu()),rawFrame=e=>Buffer.from(e.render_cpu());
const wireRows=()=>Array.from({length:4},(_,degree)=>[degree,wire(degree,false).length,hash(wire(degree,false)),hash(wire(degree,true)),hash(ply(degree))]);
function desired(entry,caseName,e,Raw){
 const types=[typeof e.splats.loadSpzV3,typeof Raw.prototype.load_splats_spz_v3];
 if(types.every(v=>v==="undefined")){
  mark({entry,case:caseName+"-absent",types,wire:hash(wire(3,true))});assert.fail(ABSENT);
 }
 assert.deepEqual(types,["function","function"]);
}
function compareWithinOne(a,b){assert.equal(a.length,b.length);for(let i=0;i<a.length;i++)assert.ok(Math.abs(a[i]-b[i])<=1,`independent PLY quantized pixel ${i}: ${a[i]} vs ${b[i]}`);}
function subview(data){const all=new Uint8Array(data.length+9);all.fill(255);all.set(data,4);return all.subarray(4,4+data.length);}
function invalidMembers(){
 const good=member(3,true),wrong=[];
 for(const [at,v] of [[4,2],[8,0],[12,4],[13,11],[14,2],[15,1]]){const w=wire(3,true);w[at]=v;wrong.push(gzipSync(w,{level:0}));}
 const r=wire(3,true);r.writeUInt32LE(0xdff7fdff,48);wrong.push(gzipSync(r,{level:0}));
 const crc=Buffer.from(good);crc[crc.length-8]^=1;wrong.push(crc,good.subarray(0,good.length-1),Buffer.concat([good,good]),Buffer.concat([good,Buffer.from("x")]),Buffer.from("not gzip"));
 assert.equal(wrong.length,12);return wrong;
}
for(const [entry,Engine,Raw] of [["CPU",Base,RawBase],["GPU-capable CPU",Asset,RawAsset]]){
 test(entry+": prior native PLY and packed cloud controls",t=>{
  const e=owner(t,Engine),r=rawOwner(t,Raw),blank=frame(e),hashes=[];
  assert.deepEqual(rawFrame(r),blank);
  for(let d=0;d<4;d++){
   const bytes=ply(d);assert.equal(e.splats.loadPly(bytes,2),2);assert.equal(r.load_splats_ply(bytes,2),2);
   assert.equal(e.splats.shDegree(),d);assert.deepEqual(frame(e),blank);
   for(const z of [4,-4]){
    view(e,z);rawView(r,z);assert.equal(e.splats.project(),2);assert.equal(r.project_splats_batch(),2);
    const image=frame(e);assert.deepEqual(image,rawFrame(r));assert.notDeepEqual(image,blank);hashes.push(hash(image));
    const state=e.telemetry();assert.throws(()=>e.splats.loadPly(Buffer.from("not PLY"),2));assert.deepEqual(e.telemetry(),state);
    assert.deepEqual(frame(e),image);
   }
  }
  assert.equal(e.splats.loadPacked(Float32Array.of(0,0,0,.125,.125,.125,0,0,0,1,1,0,0,1)),1);
  assert.equal(e.splats.shDegree(),0);assert.equal(e.splats.project(),1);assert.notDeepEqual(frame(e),blank);
  mark({entry,case:"control",wire:wireRows(),hashes,plyAtomic:true,packed:true});
 });
 test(entry+": SPZ v3 copied metadata and exact complete CPU projection",t=>{
  const e=owner(t,Engine);desired(entry,"adopt",e,Raw);
  const raw=rawOwner(t,Raw),reference=owner(t,Engine),blank=frame(e),hashes=[],plyHashes=[];
  for(let d=0;d<4;d++){
   for(const aa of [false,true]){
    const bytes=member(d,aa,aa),metadata=e.splats.loadSpzV3(subview(bytes),2),packet=raw.load_splats_spz_v3(bytes,2);
    assert.deepEqual(metadata,{count:2,version:3,antialiased:aa});assert.deepEqual([...packet],[2,3,Number(aa)]);
    assert.equal(e.splats.shDegree(),d);assert.equal(e.telemetry().splats,2);assert.deepEqual(frame(e),blank);
    assert.equal(reference.splats.loadPly(ply(d),2),2);
    for(const z of [4,-4]){
     view(e,z);rawView(raw,z);view(reference,z);assert.equal(e.splats.project(),2);assert.equal(raw.project_splats_batch(),2);assert.equal(reference.splats.project(),2);
     const image=frame(e),p=frame(reference);assert.notDeepEqual(image,blank);assert.deepEqual(image,rawFrame(raw));compareWithinOne(image,p);
     hashes.push(hash(image));plyHashes.push(hash(p));
    }
   }
   const at=d*4;assert.deepEqual(hashes.slice(at,at+2),hashes.slice(at+2,at+4));
  }
  assert.notEqual(hashes[0],hashes[12]);
  mark({entry,case:"adopt",forms:8,views:2,wire:wireRows(),hashes,plyHashes,completePublicRaw:true,independentPlyPerByteTolerance:1,metadataOnly:true,projectionReset:true});
 });
 test(entry+": SPZ v3 denials are atomic and bounded before glue",t=>{
  const e=owner(t,Engine);desired(entry,"denials",e,Raw);
  assert.equal(e.splats.loadPly(ply(2),2),2);assert.equal(e.splats.project(),2);const before=frame(e);
  const good=member(3,true),desc=Object.getOwnPropertyDescriptor(Raw.prototype,"load_splats_spz_v3");let calls=0;
  assert.equal(typeof desc.value,"function");
  Object.defineProperty(Raw.prototype,"load_splats_spz_v3",{...desc,value:function(...args){calls++;return Reflect.apply(desc.value,this,args);}});
  try {
   const badJs=[()=>e.splats.loadSpzV3(new Uint8ClampedArray(2),2),()=>e.splats.loadSpzV3(new DataView(new ArrayBuffer(2)),2),()=>e.splats.loadSpzV3({byteLength:2},2),()=>e.splats.loadSpzV3(good,1.5),()=>e.splats.loadSpzV3(good,-1),()=>e.splats.loadSpzV3(good,2_000_001),()=>e.splats.loadSpzV3(good,Infinity),()=>e.splats.loadSpzV3(new Uint8Array(CAP+1),2)];
   for(const f of badJs){const s=e.telemetry();assert.throws(f);assert.deepEqual(e.telemetry(),s);assert.deepEqual(frame(e),before);}
   assert.equal(calls,0);
   for(const b of invalidMembers()){const s=e.telemetry();assert.throws(()=>e.splats.loadSpzV3(b,2));assert.deepEqual(e.telemetry(),s);assert.equal(e.splats.shDegree(),2);assert.deepEqual(frame(e),before);assert.equal(e.splats.project(),2);assert.deepEqual(frame(e),before);}
   for(const cap of [0,1]){const s=e.telemetry();assert.throws(()=>e.splats.loadSpzV3(good,cap));assert.deepEqual(e.telemetry(),s);assert.deepEqual(frame(e),before);}
   assert.equal(calls,14);
   assert.deepEqual(e.splats.loadSpzV3(good,2),{count:2,version:3,antialiased:true});
   assert.equal(calls,15);assert.equal(e.splats.project(),2);
  } finally {Object.defineProperty(Raw.prototype,"load_splats_spz_v3",desc);}
  mark({entry,case:"denials",invalidJs:8,invalidRawCalls:0,malformed:12,countCaps:2,knownRawCalls:15,atomic:true,afterValid:true});
 });
 test(entry+": SPZ v3 exact local view, ownership, disposal and camera boundary",t=>{
  const e=owner(t,Engine);desired(entry,"lifetime",e,Raw);
  const bytes=member(3,true),other=owner(t,Engine),blank=frame(e),foreign=runInNewContext("new Uint8Array(n+9)",{n:bytes.length});
  foreign.fill(255);foreign.set(bytes,4);const local=foreign.subarray(4,4+bytes.length);
  const first=e.splats.loadSpzV3(local,2);local.fill(0);
  const second=other.splats.loadSpzV3(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),2);
  assert.deepEqual(first,{count:2,version:3,antialiased:true});assert.deepEqual(second,first);assert.notEqual(second,first);
  assert.equal(e.splats.project(),2);assert.equal(other.splats.project(),2);const image=frame(e);assert.deepEqual(image,frame(other));assert.notDeepEqual(image,blank);
  const dead=new Engine(W,H),stale=dead.splats,desc=Object.getOwnPropertyDescriptor(Raw.prototype,"load_splats_spz_v3");let staleCalls=0;
  dead.dispose();Object.defineProperty(Raw.prototype,"load_splats_spz_v3",{...desc,value:function(){staleCalls++;throw new Error("stale attempted native call");}});
  try{assert.throws(()=>stale.loadSpzV3(bytes,2),/disposed/i);assert.equal(staleCalls,0);}finally{Object.defineProperty(Raw.prototype,"load_splats_spz_v3",desc);}
  assert.deepEqual(frame(other),image);
  e.splats.loadSpzV3(bytes,2);assert.deepEqual(frame(e),blank);
  e.camera.setOrthographic({eye:[0,0,4],target:[0,0,0],up:[0,1,0],xMag:2,yMag:2,near:.1,far:20});const state=e.telemetry();
  assert.throws(()=>e.splats.project(),/perspective/i);assert.deepEqual(e.telemetry(),state);view(e,4);assert.equal(e.splats.project(),2);assert.deepEqual(frame(e),image);
  const scene=e.exportSceneJson();e.importSceneJson(scene);assert.equal(e.splats.project(),0);assert.equal(e.telemetry().splats,0);
  mark({entry,case:"lifetime",crossRealm:true,owned:true,independent:true,copiedMetadata:true,disposedRawCalls:0,orthoBoundary:true,retirement:true,rgba:hash(image)});
 });
}
