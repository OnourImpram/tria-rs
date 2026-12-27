// R81 test-first explicit physical-screen and WebGPU clip-depth inverse, both entries.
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

const API="fromScreen",RAW="unproject_point",W=96,H=72,W2=144;
const EYE=[0,0,8],UP=[0,1,0],ROLL=[1,0,0];
const PERSPECTIVE=[[[48,36,0],[0,0,7]],[[24,18,.5],[-1,.75,6.5]],[[48,36,1],[0,0,5]]];
const WIDE=[[36,18,.5],[-1.5,.75,6.5]],ROLLED=[[24,18,.5],[.75,1,6.5]];
const SYMMETRIC=[[48,36,.5],[0,0,-.5]];
const ASYMMETRIC=[[[48,36,.5],[1,1,-.5]],[[-24,36,.5],[-2,1,-.5]]];
const ASYM_WIDE=[[[72,36,.5],[1,1,-.5]],[[-36,36,.5],[-2,1,-.5]]];
const F32_MAX=3.4028234663852886e38;
const hash=b=>createHash("sha256").update(b).digest("hex");
const measure=b=>({bytes:b.length,sha256:hash(b)});
const mark=o=>console.log("R81_SCREEN_WORLD "+JSON.stringify(o));
const capture=e=>Buffer.from(e.renderCpu());
function perspective(e,up=UP,near=1,far=3){
  e.camera.lookAt({eye:[...EYE],target:[0,0,0],up:[...up],fovY:Math.PI/2,near,far});
}
function orthographic(e,asymmetric){
  const common={eye:[...EYE],target:[0,0,0],up:[...UP],near:.5,far:16.5};
  if(asymmetric)e.camera.setOrthographicBounds({...common,left:-1,right:3,bottom:-.5,top:2.5});
  else e.camera.setOrthographic({...common,xMag:2,yMag:1.5});
}
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  perspective(e);e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  const g=e.geometries.create({positions:[0,0,6.5],indices:[0],topology:"points"});
  const m=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  e.scene.addMesh("one known red raw point",g,m);
  return e;
}
function literal(w){
  const b=Buffer.alloc(w*H*4);
  b.fill(Buffer.from([0,0,0,255]));b.set([255,0,0,255],4*(H/2*w+w/2));return b;
}
function state(e){
  const bounds=e.camera.getOrthographicBounds();
  return {camera:bounds===null?e.camera.get():null,bounds,up:e.camera.getUp(),
    viewport:[e.width,e.height],ids:e.scene.ids(),glb:Buffer.from(e.exportGlb({camera:false})),
    telemetry:e.telemetry()};
}
function close(a,b,eps){
  assert.equal(a.length,b.length);
  for(let i=0;i<a.length;i++)assert.ok(Number.isFinite(a[i])&&Math.abs(a[i]-b[i])<=eps,JSON.stringify([a,b,i,eps]));
}
function project(e,[s,world]){
  const p=e.camera.toScreen(world);assert.ok(p);
  close([p.x,p.y],s.slice(0,2),5e-4);close([p.depth],s.slice(2),1e-6);
  const ray=e.camera.rayAt(s[0],s[1]),ndc=e.camera.ray(2*s[0]/e.width-1,1-2*s[1]/e.height);
  assert.ok(ray);close(ray.origin,ndc.origin,2e-5);close(ray.direction,ndc.direction,2e-5);
  const [dx,dy,dz]=ray.direction,[x,y,z]=world.map((v,i)=>v-ray.origin[i]);
  assert.ok(Math.abs(dx*dx+dy*dy+dz*dz-1)<1e-5);
  assert.ok(Math.hypot(y*dz-z*dy,z*dx-x*dz,x*dy-y*dx)<2e-4&&x*dx+y*dy+z*dz>=-2e-5);
}
function projectCases(e,cases){
  const before=state(e);
  for(const c of cases)project(e,c);
  assert.deepEqual(state(e),before);
}
function controls(t,Engine){
  const e=owner(t,Engine),plain=state(e).glb;
  projectCases(e,PERSPECTIVE);
  const initial=capture(e);assert.deepEqual(initial,literal(W));
  e.resize(W2,H);projectCases(e,[WIDE]);const wide=capture(e);assert.deepEqual(wide,literal(W2));
  e.resize(W,H);perspective(e,ROLL);projectCases(e,[ROLLED]);assert.deepEqual(capture(e),initial);
  orthographic(e,false);projectCases(e,[SYMMETRIC]);
  orthographic(e,true);projectCases(e,ASYMMETRIC);assert.equal(e.camera.toScreen(ASYMMETRIC[1][1]).visible,false);
  e.resize(W2,H);projectCases(e,ASYM_WIDE);e.resize(W,H);
  perspective(e);assert.deepEqual(capture(e),initial);
  perspective(e,UP,1,1e8);const ray=e.camera.ray(0,0);close(ray.origin,[0,0,7],1e-6);close(ray.direction,[0,0,-1],1e-6);
  perspective(e);assert.deepEqual(state(e).glb,plain);
  return {e,initial,gold:{initial:measure(initial),wide:measure(wide),rows:10}};
}
function requireApi(f,Raw,entry,kind){
  const {e,initial,gold}=f,types=[typeof e.camera[API],typeof Raw.prototype[RAW]];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,["undefined","undefined"],"only the intended missing public/raw pair");
  const before=state(e);assert.throws(()=>e.camera[API](48,36,.5),{name:"TypeError",message:/is not a function/});
  assert.deepEqual(state(e),before);assert.deepEqual(capture(e),initial);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});
  assert.equal(types[0],"function","R81_SCREEN_WORLD_REQUIRED");
}
function verify(e,cases){
  const before=state(e);
  for(const [s,w] of cases){
    const p=e.camera[API](...s);assert.ok(Array.isArray(p));close(p,w,2e-5);project(e,[s,p]);
    if(s[2]===.5){const q=e.camera.toScreen(w);close(e.camera[API](q.x,q.y,q.depth),w,2e-5);}
  }
  assert.deepEqual(state(e),before);
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R81 retained projection rays camera transitions and complete pixels",t=>{
    const f=controls(t,Engine);
    mark({entry,case:"control",gold:f.gold,legacyProjectionRows:10,existingRays:true,bothProjections:true,resize:true,rolled:true,completeRgba:true,glbExact:true,noRenderQuery:true});
  });
  test(entry+": R81 explicit perspective depth inverse roundtrip and owned points",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"perspective");
    const plain=state(e).glb;verify(e,PERSPECTIVE);assert.deepEqual(capture(e),f.initial);
    e.resize(W2,H);verify(e,[WIDE]);assert.deepEqual(capture(e),literal(W2));
    e.resize(W,H);perspective(e,ROLL);verify(e,[ROLLED]);
    const point=e.camera[API](...ROLLED[0]);point[0]=99;close(e.camera[API](...ROLLED[0]),ROLLED[1],2e-5);
    assert.deepEqual(capture(e),f.initial);assert.deepEqual(state(e).glb,plain);
    mark({entry,case:"perspective",gold:f.gold,rows:5,nearFarClosed:true,actualRoundtrip:true,resize:true,rolled:true,owned:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R81 asymmetric orthographic fixed bounds and offscreen inverse",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"ortho");
    const plain=state(e).glb;orthographic(e,false);verify(e,[SYMMETRIC]);
    orthographic(e,true);verify(e,ASYMMETRIC);
    e.resize(W2,H);verify(e,ASYM_WIDE);e.resize(W,H);perspective(e);verify(e,PERSPECTIVE);
    assert.deepEqual(capture(e),f.initial);assert.deepEqual(state(e).glb,plain);
    mark({entry,case:"ortho",gold:f.gold,rows:5,asymmetric:true,offscreen:true,resizeFixed:true,perspectiveRestored:true,glbExact:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R81 strict scalar raw packet and disposed-owner denials",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    const before=state(e),original=Raw.prototype[RAW];let calls=0,coercions=0,metadataReads=0,actual;
    const hostile={valueOf(){coercions++;return 0;},toString(){coercions++;return "0";}};
    const invalid=[[NaN,0,.5],[0,Infinity,.5],[-Infinity,0,.5],[0,0,NaN],[0,0,Infinity],[0,0,-.01],[0,0,1.01],
      [0,0,1+Number.EPSILON],[0,0,-Number.MIN_VALUE],[2**128,0,.5],[0,2**128,.5],[Number.MIN_VALUE,0,.5],
      [0,Number.MIN_VALUE,.5],[0,0,Number.MIN_VALUE],["0",0,.5],[0,null,.5],[0,0,undefined],
      [hostile,0,.5],[0,hostile,.5],[0,0,hostile],[0,0,1n],[Symbol(),0,.5],[new Number(0),0,.5]];
    try{
      Raw.prototype[RAW]=function(...args){calls++;const v=original.apply(this,args);actual=v;return v;};
      for(const args of invalid)assert.throws(()=>e.camera[API](...args));
      assert.equal(calls,0);assert.equal(coercions,0);
      const owned=e.camera[API](...PERSPECTIVE[1][0]);assert.ok(actual instanceof Float32Array);assert.equal(actual.length,3);
      close([...actual],PERSPECTIVE[1][1],2e-5);close(owned,PERSPECTIVE[1][1],2e-5);assert.equal(calls,1);
      const good=actual.slice();owned[0]=99;close([...actual],PERSPECTIVE[1][1],2e-5);
      actual[0]=88;close(e.camera[API](...PERSPECTIVE[1][0]),PERSPECTIVE[1][1],2e-5);
      const badValue=(i,v)=>{const x=good.slice();x[i]=v;return x;};
      const shared=new Float32Array(new SharedArrayBuffer(12));shared.set(good);
      const detached=good.slice();structuredClone(detached.buffer,{transfer:[detached.buffer]});
      const packets=[Array.from(good),Float64Array.from(good),good.slice(0,2),Float32Array.from([...good,0]),
        badValue(0,NaN),badValue(1,Infinity),badValue(2,-Infinity),new Proxy(good,{}),shared,detached];
      for(const packet of packets){Raw.prototype[RAW]=()=>packet;assert.throws(()=>e.camera[API](48,36,.5));}
      const storage=Float32Array.from([999,...good,999]),view=storage.subarray(1,4);
      for(const k of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(view,k,{get(){metadataReads++;throw Error("own metadata");}});
      Raw.prototype[RAW]=()=>view;const held=e.camera[API](48,36,.5);close(held,PERSPECTIVE[1][1],2e-5);
      storage[1]=123;close(held,PERSPECTIVE[1][1],2e-5);assert.equal(metadataReads,0);
      Raw.prototype[RAW]=function(...args){calls++;return original.apply(this,args);};
      const dead=owner(t,Engine),facade=dead.camera;dead.dispose();const count=calls;
      assert.throws(()=>facade[API](48,36,.5),/disposed/i);assert.equal(calls,count);
      assert.deepEqual(state(e),before);
      e.resize(1,1);const tiny=state(e);assert.throws(()=>e.camera[API](F32_MAX,0,.5));assert.deepEqual(state(e),tiny);
      e.resize(W,H);perspective(e,UP,1,1e8);const extreme=state(e);
      close(e.camera[API](48,36,0),[0,0,7],2e-5);assert.throws(()=>e.camera[API](48,36,1));assert.deepEqual(state(e),extreme);
      perspective(e);verify(e,PERSPECTIVE);assert.deepEqual(capture(e),f.initial);
    }finally{Raw.prototype[RAW]=original;}
    mark({entry,case:"denials",gold:f.gold,invalidJs:23,invalidJsRawCalls:0,coercions:0,malformedPackets:10,metadataReads:0,disposedRawCalls:0,ownedRawOffset:true,finiteOverflow:true,representedFarFailure:true,nearValid:true,atomic:true,completeRgba:true});
  });
}
