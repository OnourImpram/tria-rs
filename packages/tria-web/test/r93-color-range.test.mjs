// R93 test-first: bounded owned RGBA range transport over existing static COLOR_0.
// No GPU upload or renderer performance claim. Native geometry is the authority.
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

const API="updateColorsRange",RAW="update_geometry_colors_range",W=96,H=72,CAP=64*1024*1024,PAYLOAD=456;
const P=[-.5,-.625,0,-.25,-.625,0,-.375,-.375,0,.25,-.625,0,.5,-.625,0,.375,-.375,0],I=[0,1,2,3,4,5];
const RED=[1,0,0,1],GREEN=[0,1,0,1],BLUE=[0,0,1,1],MASK=[0,0,1,0],HI=[2,-.25,-0,1];
const BLACK8=[0,0,0,255],RED8=[255,0,0,255],GREEN8=[0,255,0,255],BLUE8=[0,0,255,255],PAL=[BLACK8,RED8,GREEN8,BLUE8];
const repeat=(a,n)=>Array.from({length:n},()=>a).flat();
const allColors=c=>[...repeat(RED,3),...repeat(c,3)];
const N=repeat([0,0,1],6),UV=repeat([.75,.5],6),UV1=repeat([.25,.5],6),T=repeat([1,0,0,1],6);
const sha=b=>createHash("sha256").update(b).digest("hex"),hex=b=>Buffer.from(b).toString("hex");
const mark=o=>console.log("R93_COLOR_RANGE_WEB "+JSON.stringify(o));
const goldDigest=o=>sha(Buffer.from(JSON.stringify(o)));
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
function wire(c) {
  const out=Buffer.alloc(20+PAYLOAD);
  let at=0;
  for(const v of [1,0,6,6,13]) {out.writeUInt32LE(v,at);at+=4;}
  for(const v of [...P,...N,...UV,...UV1,...allColors(c),...T]) {out.writeFloatLE(v,at);at+=4;}
  for(const v of I) {out.writeUInt32LE(v,at);at+=4;}
  assert.equal(at,out.length);return out;
}
function owner(t,Engine) {
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function authored(e,c=GREEN,smooth=false) {
  return e.geometries.create({positions:P,indices:I,...(smooth?{}:{normals:N}),uvs:UV,uvs1:UV1,colors:allColors(c),tangents:T});
}
function setup(t,Engine,c=GREEN) {
  const e=owner(t,Engine),g=authored(e,c),copy=c===GREEN?e.geometries.clone(g):authored(e);
  const node=(name,id,x)=>e.scene.addMesh(name,id,e.materials.create({unlit:true,baseColor:[1,1,1,1],alphaCutoff:.5}),{position:[x,0,0]});
  const a=node("left",g,-1),b=node("right",g,1),d=node("clone",copy,0);
  return {e,g,copy,a,b,d};
}
function packet(e,g,Raw,c) {
  const proto=Raw.prototype,original=proto.geometry_attributes_snapshot;
  let observed=null,calls=0,snap;
  try{
    proto.geometry_attributes_snapshot=function(...args){calls++;const raw=original.apply(this,args);observed=Buffer.from(raw);return raw;};
    snap=e.geometries.readAttributes(g,PAYLOAD);
  }finally{proto.geometry_attributes_snapshot=original;}
  assert.equal(calls,1);assert.deepEqual(observed,wire(c));
  assert.deepEqual([...snap.positions],P);assert.deepEqual([...snap.normals],N);
  assert.deepEqual([...snap.uvs],UV);assert.deepEqual([...snap.uvs1],UV1);assert.equal(snap.sourceUv0,null);
  assert.deepEqual([...snap.colors],allColors(c));assert.deepEqual([...snap.tangents],T);
  assert.deepEqual([...snap.indices],I);assert.equal(snap.topology,"triangles");
  return {observed,snap};
}
function expected(c){
  const q=Buffer.from(repeat(BLACK8,W*H)),s=c===GREEN?GREEN8:c===BLUE?BLUE8:BLACK8;
  for(const [shift,other]of [[-24,s],[0,GREEN8],[24,s]])for(const [left,col]of [[36,RED8],[54,other]]){
    for(let y=45;y<51;y++)for(let x=left+shift;x<left+shift+6;x++){
      if(2*Math.abs(2*x+1-2*(left+shift+3))<2*y+1-90)q.set(col,(y*W+x)*4);
    }
  }
  return q;
}
function image(f,c){
  const bytes=Buffer.from(f.e.renderCpu());assert.deepEqual(bytes,expected(c));
  // Geometric selection intentionally ignores alpha. Masked draw still picks.
  for(const [x,y,n]of [[15,48,f.a],[33,48,f.a],[63,48,f.b],[81,48,f.b],[39,48,f.d],[57,48,f.d],[57,30,null]]){
    const hit=f.e.pickPixel(x,y);assert.equal(hit?.nodeId??null,n);
    if(n!==null)assert.equal(hit.primitive.kind,"triangle");
  }
  return bytes;
}
// Canonical lossless RGBA runs; avoids oversized TAP marker lines while
// retaining every actual byte. The independent Python guard decodes all runs.
function encodeFrame(b){
  const runs=[];
  for(let i=0;i<b.length;i+=4){
    const c=PAL.findIndex(p=>p.every((v,j)=>v===b[i+j]));assert.notEqual(c,-1);
    if(runs.length&&runs.at(-1)[0]===c)runs.at(-1)[1]++;
    else runs.push([c,1]);
  }
  return {bytes:b.length,sha256:sha(b),runs};
}
function snapshot(f){
  return {telemetry:f.e.telemetry(),ids:f.e.scene.ids(),nodes:[f.a,f.b,f.d].map(n=>f.e.scene.get(n)),
    bindings:[f.a,f.b,f.d].map(n=>f.e.scene.getGeometries(n)),g:f.e.geometries.readAttributes(f.g),copy:f.e.geometries.readAttributes(f.copy),glb:hex(glb(f.e))};
}
function sample(f,Raw,c){
  const {observed}=packet(f.e,f.g,Raw,c);packet(f.e,f.copy,Raw,GREEN);
  return {packet:hex(observed),frame:encodeFrame(image(f,c)),glb:hex(glb(f.e))};
}
function reference(t,Engine,Raw){
  const f=setup(t,Engine),b=setup(t,Engine,BLUE),m=setup(t,Engine,MASK);
  const gold={before:sample(f,Raw,GREEN),blue:sample(b,Raw,BLUE),mask:sample(m,Raw,MASK)};
  assert.notDeepEqual(gold.before,gold.blue);assert.notDeepEqual(gold.blue,gold.mask);
  return {f,b,m,gold};
}
function requireApi(f,Raw,entry,kind,gold){
  const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,["undefined","undefined"]);
  const s=snapshot(f);
  assert.throws(()=>f.e.geometries[API](f.g,3,repeat(BLUE,3),PAYLOAD),TypeError);
  assert.deepEqual(snapshot(f),s);assert.deepEqual(image(f,GREEN),expected(GREEN));
  mark({entry,case:kind+"-absent",goldDigest:goldDigest(gold),types,errorClass:"TypeError",unchanged:true});
  assert.fail("R93_COLOR_RANGE_REQUIRED");
}
function rawFixture(t,Raw){
  const r=new Raw(W,H);t.after(()=>r.free());
  const id=r.create_geometry(Float32Array.from(P),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(UV),Float32Array.from(UV1),Float32Array.from(allColors(GREEN)),Float32Array.from(T),undefined);
  assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(id,PAYLOAD)),wire(GREEN));return {r,id};
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R93 existing whole-color update and independent complete reference",t=>{
    const {f,gold}=reference(t,Engine,Raw);let old=snapshot(f);
    const previous=packet(f.e,f.g,Raw,GREEN).snap;
    assert.equal(f.e.geometries.update(f.g,{colors:allColors(BLUE)}),f.e.geometries);
    assert.deepEqual(f.e.telemetry(),old.telemetry);
    const blue=sample(f,Raw,BLUE);assert.deepEqual(blue,gold.blue);
    old=snapshot(f);
    assert.equal(f.e.geometries.update(f.g,{colors:allColors(MASK)}),f.e.geometries);
    assert.deepEqual(f.e.telemetry(),old.telemetry);
    const mask=sample(f,Raw,MASK);assert.deepEqual(mask,gold.mask);
    assert.deepEqual([...previous.colors],allColors(GREEN));
    const r=rawFixture(t,Raw);
    r.r.update_geometry(r.id,undefined,undefined,undefined,undefined,undefined,Float32Array.from(allColors(BLUE)),undefined,undefined);
    const rawBlue=Buffer.from(r.r.geometry_attributes_snapshot(r.id,PAYLOAD));assert.deepEqual(rawBlue,wire(BLUE));
    mark({entry,case:"control",gold:{before:gold.before,blue,mask},rawBlue:hex(rawBlue),oldOwned:true,fullRgba:true,noRender:true});
  });
  test(entry+": R93 same-ID RGBA range and exact independent alpha reference",t=>{
    const {f,gold}=reference(t,Engine,Raw);requireApi(f,Raw,entry,"range",gold);
    const {e,g}=f,proto=Raw.prototype,original=proto[RAW];let calls=0;
    const originalSnap=packet(e,g,Raw,GREEN).snap,initial=snapshot(f);
    assert.equal(e.geometries[API](g,3,repeat(GREEN,3),PAYLOAD),e.geometries);
    assert.deepEqual(snapshot(f),initial);
    const patch=repeat(BLUE,3),v=runInNewContext("new Float32Array("+JSON.stringify([99,...patch,99])+")").subarray(1,13);
    Object.defineProperties(v,{length:{value:99},byteOffset:{value:999},buffer:{value:new ArrayBuffer(0)}});
    try{
      proto[RAW]=function(...args){calls++;return original.apply(this,args);};
      assert.equal(e.geometries[API](g,3,v,PAYLOAD),e.geometries);assert.equal(calls,1);
    }finally{proto[RAW]=original;}
    assert.deepEqual(e.telemetry(),initial.telemetry);assert.deepEqual([...originalSnap.colors],allColors(GREEN));
    const blue=sample(f,Raw,BLUE);assert.deepEqual(blue,gold.blue);
    const stamp=snapshot(f),maskInput=repeat(MASK,3),reads=Array(12).fill(0);
    for(let i=0;i<maskInput.length;i++){const value=maskInput[i];Object.defineProperty(maskInput,i,{get(){reads[i]++;return value;}});}
    assert.equal(e.geometries[API](g,3,maskInput,PAYLOAD),e.geometries);assert.deepEqual(reads,Array(12).fill(1));
    assert.deepEqual(e.telemetry(),stamp.telemetry);
    const mask=sample(f,Raw,MASK);assert.deepEqual(mask,gold.mask);
    assert.equal(e.geometries[API](g,3,repeat(GREEN,3),PAYLOAD),e.geometries);
    const restored=sample(f,Raw,GREEN);assert.deepEqual(restored,gold.before);
    assert.deepEqual([f.a,f.b,f.d].map(n=>e.scene.getGeometries(n)),[[g],[g],[f.copy]]);
    mark({entry,case:"range",goldDigest:goldDigest(gold),blue,mask,restored,rawCalls:1,reads,ownedSnapshot:true,sameId:true,exactNoop:true,noRender:true});
  });
  test(entry+": R93 direct raw RGBA range, finite representation and static topology",t=>{
    const {f,gold}=reference(t,Engine,Raw);requireApi(f,Raw,entry,"raw",gold);
    const {r,id}=rawFixture(t,Raw);
    const before=Buffer.from(r.geometry_attributes_snapshot(id,PAYLOAD));
    assert.throws(()=>r[RAW](id,3,Float32Array.from(repeat(BLUE,3)),PAYLOAD-1),Error);
    assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(id,PAYLOAD)),before);
    assert.equal(r[RAW](id,3,Float32Array.from(repeat(BLUE,3)),PAYLOAD),undefined);
    const rawBlue=Buffer.from(r.geometry_attributes_snapshot(id,PAYLOAD));assert.deepEqual(rawBlue,wire(BLUE));
    assert.equal(r[RAW](id,3,Float32Array.from(repeat(MASK,3)),PAYLOAD),undefined);
    const rawMask=Buffer.from(r.geometry_attributes_snapshot(id,PAYLOAD));assert.deepEqual(rawMask,wire(MASK));
    const hi=[];
    for(const [topology,count]of [["lines",2],["points",1]]){
      const e=f.e,src=e.geometries.create({positions:P.slice(0,count*3),colors:repeat(GREEN,count),topology});
      const old=e.geometries.readAttributes(src);
      assert.equal(e.geometries[API](src,0,HI,CAP),e.geometries);
      const changed=e.geometries.readAttributes(src);
      assert.deepEqual([...changed.colors.slice(0,4)],HI);
      assert.deepEqual(changed.positions,old.positions);assert.deepEqual(changed.indices,old.indices);
      assert.deepEqual(changed.normals,old.normals);assert.deepEqual(changed.uvs,old.uvs);
      assert.deepEqual([...changed.colors.slice(4)],[...old.colors.slice(4)]);
      hi.push(hex(new Uint8Array(changed.colors.buffer,changed.colors.byteOffset,16)));
    }
    const e=f.e,zero=e.geometries.create({positions:[0,0,0],topology:"points",colors:[0,0,0,0]});
    e.geometries[API](zero,0,[0,0,0,-0],CAP);const word=e.geometries.readAttributes(zero).colors;
    assert(Object.is(word[3],-0));
    mark({entry,case:"raw",goldDigest:goldDigest(gold),rawBlue:hex(rawBlue),rawMask:hex(rawMask),hi,negativeZero:hex(new Uint8Array(word.buffer,word.byteOffset,16)),nativeCapAtomic:true,linePoint:true});
  });
  test(entry+": R93 strict transport and native atomic denials",t=>{
    const {f,gold}=reference(t,Engine,Raw);requireApi(f,Raw,entry,"denials",gold);
    const {e,g}=f,proto=Raw.prototype,original=proto[RAW],patch=repeat(BLUE,3);
    const absent=e.geometries.create({positions:P,indices:I}),stale=e.geometries.clone(g);e.geometries.remove(stale);
    let calls=0,coercions=0;const hostile={valueOf(){coercions++;throw Error("coerce");},[Symbol.toPrimitive](){coercions++;throw Error("coerce");}};
    const bad=[-1,.5,NaN,Infinity,2**32,"0",true,null,undefined,1n,Symbol(),hostile],badCap=[-1,.5,NaN,Infinity,CAP+1,"456",true,null,undefined,1n,Symbol(),hostile];
    const detached=new Float32Array(patch);structuredClone(detached.buffer,{transfer:[detached.buffer]});
    const malformed=[[],[1],[1,2,3],new Float64Array(patch),new DataView(new ArrayBuffer(48)),{length:12},new Proxy(new Float32Array(patch),{}),new Float32Array(new SharedArrayBuffer(48)),detached,[NaN,0,0,1],[Infinity,0,0,1],[Number.MAX_VALUE,0,0,1],[Number.MIN_VALUE,0,0,1],["1",0,0,1],[hostile,0,0,1],Array(4)];
    const state=snapshot(f);
    try{
      proto[RAW]=function(){calls++;throw Error("unexpected raw");};
      for(const x of bad){assert.throws(()=>e.geometries[API](x,0,patch,CAP),RangeError);assert.throws(()=>e.geometries[API](g,x,patch,CAP),RangeError);}
      for(const x of badCap)assert.throws(()=>e.geometries[API](g,0,patch,x),RangeError);
      for(const x of malformed)assert.throws(()=>e.geometries[API](g,0,x,CAP),e=>e instanceof RangeError||e instanceof TypeError);
      assert.throws(()=>e.geometries[API](g,0,patch,47),RangeError);
      assert.equal(calls,0);assert.equal(coercions,0);
    }finally{proto[RAW]=original;}
    const denials=[[g,6,BLUE,CAP],[g,5,patch,CAP],[g,0,patch,PAYLOAD-1],[absent,0,BLUE,CAP],[stale,0,BLUE,CAP],[0xffffffff,0,BLUE,CAP]];
    for(const args of denials){assert.throws(()=>e.geometries[API](...args),Error);assert.deepEqual(snapshot(f),state);}
    assert.equal(e.geometries.clone(g),stale+1);
    // Input accessor can dispose the owner; neither it nor post-raw disposal can
    // allow a successful result. No value is read twice and no invalid raw call.
    const doomed=owner(t,Engine),id=authored(doomed),input=[...patch];let reads=0,disposedRaw=0;
    Object.defineProperty(input,0,{get(){reads++;doomed.dispose();return patch[0];}});
    try{proto[RAW]=function(){disposedRaw++;throw Error("unexpected raw");};assert.throws(()=>doomed.geometries[API](id,3,input,PAYLOAD),/disposed/i);assert.equal(reads,1);assert.equal(disposedRaw,0);}finally{proto[RAW]=original;}
    const doomed2=owner(t,Engine),id2=authored(doomed2);let post=0;
    try{proto[RAW]=function(){post++;doomed2.dispose();};assert.throws(()=>doomed2.geometries[API](id2,3,patch,PAYLOAD),/disposed/i);assert.equal(post,1);}finally{proto[RAW]=original;}
    assert.deepEqual(image(f,GREEN),expected(GREEN));
    mark({entry,case:"denials",goldDigest:goldDigest(gold),invalidJs:bad.length*2+badCap.length+malformed.length+1,invalidJsRawCalls:0,coercions:0,nativeDenials:denials.length,reentrantReads:reads,disposedRawCalls:0,postRawDisposal:true,nextIdExact:true,unchanged:true});
  });
}
