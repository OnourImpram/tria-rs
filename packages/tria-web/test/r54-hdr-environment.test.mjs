// R54 direct original RGBE / linear HDR, genuine CPU/WASM both public entries.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const sha = bytes=>createHash("sha256").update(bytes).digest("hex");
const marker = row=>console.log("R54_HDR_ENVIRONMENT "+JSON.stringify(row));
const W=16,H=8,A=[192,32,16,129],B=[16,192,32,129],L=[128,32,16,129];
function rgbe(colors,width,height,orientation=`-Y ${height} +X ${width}`) {
  assert.equal(colors.length,width*height);
  return Uint8Array.from([...Buffer.from(`#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n${orientation}\n`),...colors.flat()]);
}
const flat=color=>rgbe(Array.from({length:W*H},()=>color),W,H);
const linear=colors=>Float32Array.from(colors.flatMap(c=>c.slice(0,3).map(v=>v*2**(c[3]-136))));
const direct=color=>({width:W,height:H,data:linear(Array.from({length:W*H},()=>color))});
const pixel=(rgba,x,y)=>[...rgba.slice((y*65+x)*4,(y*65+x+1)*4)];
function fixture(t,Engine) {
  const e=new Engine(65,65);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],fovY:.9,near:.1,far:100});
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  e.lights.clearSun().clearHemisphere().setAmbient([0,0,0]).clearIbl();
  const geo=e.geometries.create({positions:[-.36,-.36,0,.36,-.36,0,.36,.36,0,-.36,.36,0],indices:[0,1,2,0,2,3]});
  const make=(name,mat,position,scale=1)=>e.scene.addMesh(name,geo,e.materials.create(mat),{position,scale});
  const left=make("dielectric",{baseColor:[1,1,1],metallic:0,roughness:.8},[-.65,0,0]);
  const right=make("metal",{baseColor:[1,1,1],metallic:1,roughness:.2},[.65,0,0]);
  const green=make("independent unlit",{baseColor:[0,1,0],unlit:true},[0,.9,0],.55);
  const draw=()=>{
    const rgba=Buffer.from(e.renderCpu());
    assert.equal(rgba.length,65*65*4);
    assert.equal(e.pickPixel(22,32)?.nodeId,left);
    assert.equal(e.pickPixel(43,32)?.nodeId,right);
    assert.equal(e.pickPixel(32,18)?.nodeId,green);
    assert.equal(e.pickPixel(32,32),null);
    assert.deepEqual(pixel(rgba,32,18),[0,255,0,255]);
    assert.deepEqual(pixel(rgba,32,32),[0,0,0,255]);
    return rgba;
  };
  const dark=draw();
  e.lights.enableStudioIbl(.25);
  const studio=draw();assert.notDeepEqual(studio,dark);
  e.lights.clearIbl();assert.deepEqual(draw(),dark);
  return {e,draw,dark,studio};
}
function api(e,Raw) {
  assert.equal(typeof e.lights.setHdrEnvironment,"function","R54 guarded missing public HDR environment method");
  assert.equal(typeof Raw.prototype.set_hdr_environment,"function","R54 missing raw RGBE method");
  assert.equal(typeof Raw.prototype.set_hdr_environment_pixels,"function","R54 missing raw RGB pixels method");
}
const summary=rgba=>({sha256:sha(rgba),left:pixel(rgba,22,32),right:pixel(rgba,43,32)});
function colored(rgba,order) {
  for(const x of [22,43]) {
    const p=pixel(rgba,x,32);
    assert.ok(p[order[0]]>p[order[1]]&&p[order[1]]>p[order[2]]&&p[3]===255,JSON.stringify(p));
  }
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]) {
  test(entry+": R54 independent existing procedural/clear IBL and geometry control",t=>{
    const f=fixture(t,Engine);
    marker({entry,kind:"control",dark:summary(f.dark),studio:summary(f.studio)});
  });
  test(entry+": R54 original RGBE and direct HDR exact render, true HDR and same-size replacement",t=>{
    const f=fixture(t,Engine);
    marker({entry,kind:"hdrPreflight",dark:summary(f.dark),studio:summary(f.studio)});
    api(f.e,Raw);
    const scene=f.e.exportSceneJson(),telemetry=f.e.telemetry();
    assert.equal(f.e.lights.setHdrEnvironment(flat(A),{intensity:.25}),f.e.lights);
    assert.equal(f.e.exportSceneJson(),scene);
    assert.deepEqual(f.e.telemetry(),telemetry);
    const a=f.draw();colored(a,[0,1,2]);
    f.e.lights.setHdrEnvironment(direct(A),{intensity:.25});
    assert.deepEqual(f.draw(),a);
    f.e.lights.setHdrEnvironment(flat(L),{intensity:.25});
    const l=f.draw(),high=pixel(a,22,32)[0],low=pixel(l,22,32)[0];
    assert.ok(high<250&&high-low>=8,`actual HDR vs clipped matte channel ${high} vs ${low}`);
    f.e.lights.setHdrEnvironment(flat(B),{intensity:.25});const b=f.draw();colored(b,[1,2,0]);
    assert.notDeepEqual(b,a);
    f.e.lights.setHdrEnvironment(direct(A),{intensity:.25});assert.deepEqual(f.draw(),a);
    f.e.lights.clearIbl();assert.deepEqual(f.draw(),f.dark);
    f.e.lights.enableStudioIbl(.25);assert.deepEqual(f.draw(),f.studio);
    marker({entry,kind:"hdr",a:summary(a),clipped:summary(l),b:summary(b),exactDirect:true,actualHdrSeparation:high-low,restoredDark:true,restoredStudio:true});
  });
  test(entry+": R54 genuine cross-realm subviews, orientation and malformed HDR leave prior image",t=>{
    const f=fixture(t,Engine);
    marker({entry,kind:"atomicPreflight",dark:summary(f.dark),studio:summary(f.studio)});
    api(f.e,Raw);
    const colors=[A,B,L,[32,16,192,129],B,L,A,[16,64,128,129]];
    const canonical=rgbe(colors,4,2),reversed=rgbe([...colors].reverse(),4,2,"+Y 2 -X 4");
    f.e.lights.setHdrEnvironment(canonical.buffer,{intensity:.25});const expected=f.draw();
    f.e.lights.setHdrEnvironment(reversed,{intensity:.25});assert.deepEqual(f.draw(),expected);
    const floats=vm.runInNewContext("new Float32Array([...prefix,...pixels,...suffix]).subarray(3,27)",{
      prefix:[-1,-1,-1],pixels:[...linear(colors)],suffix:[-1,-1,-1]});
    assert.equal(floats.length,24);
    f.e.lights.setHdrEnvironment({width:4,height:2,data:floats},{intensity:.25});
    floats.fill(0);assert.deepEqual(f.draw(),expected);
    // The caller's byte buffer and padded subview can also be changed/detached.
    const bytes=vm.runInNewContext("new Uint8Array([255, ...file, 255]).subarray(1,-1)",{file:[...canonical]});
    f.e.lights.setHdrEnvironment(bytes,{intensity:.25});
    bytes.fill(0);structuredClone(bytes.buffer,{transfer:[bytes.buffer]});
    assert.deepEqual(f.draw(),expected);
    const scene=f.e.exportSceneJson(),telemetry=f.e.telemetry();
    const badHeader=Uint8Array.from(Buffer.from("#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 4096 +X 4096\n"));
    const detached=new Float32Array([1,2,3]);structuredClone(detached.buffer,{transfer:[detached.buffer]});
    const bad=[
      ()=>f.e.lights.setHdrEnvironment(new Uint8Array([1,2,3])),
      ()=>f.e.lights.setHdrEnvironment(canonical.subarray(0,-1)),
      ()=>f.e.lights.setHdrEnvironment(badHeader),
      ()=>f.e.lights.setHdrEnvironment({width:0,height:1,data:new Float32Array()}),
      ()=>f.e.lights.setHdrEnvironment({width:.5,height:1,data:new Float32Array(3)}),
      ()=>f.e.lights.setHdrEnvironment({width:2**32+1,height:1,data:new Float32Array(3)}),
      ()=>f.e.lights.setHdrEnvironment({width:4096,height:4096,data:new Float32Array(3)}),
      ()=>f.e.lights.setHdrEnvironment({width:1,height:1,data:new Float32Array(2)}),
      ()=>f.e.lights.setHdrEnvironment({width:1,height:1,data:new Uint8Array(3)}),
      ()=>f.e.lights.setHdrEnvironment({width:1,height:1,data:detached}),
      ...[NaN,Infinity,-1,65505].map(v=>()=>f.e.lights.setHdrEnvironment({width:1,height:1,data:new Float32Array([v,0,0])})),
      ...["1",-1,Infinity,NaN,3.4e38].map(intensity=>()=>f.e.lights.setHdrEnvironment(flat(A),{intensity})),
      ()=>f.e.lights.setHdrEnvironment(flat(A),{intensty:1}),
    ];
    const unchanged=rejected=>{
      assert.throws(rejected);
      assert.equal(f.e.exportSceneJson(),scene);
      assert.deepEqual(f.e.telemetry(),telemetry);
    };
    // Dimension/length/view failures must never enter WASM marshalling. A
    // safe sentinel catches an accidental call without a large allocation.
    let preCopyNativeCalls=0;
    const rawPixels=Raw.prototype.set_hdr_environment_pixels;
    Raw.prototype.set_hdr_environment_pixels=()=>{preCopyNativeCalls++;throw Error("R54 invalid pixel raw call");};
    try {for(const rejected of bad.slice(3,10)) unchanged(rejected);}
    finally {Raw.prototype.set_hdr_environment_pixels=rawPixels;}
    assert.equal(preCopyNativeCalls,0);
    for(const rejected of [...bad.slice(0,3),...bad.slice(10)]) unchanged(rejected);
    assert.deepEqual(f.draw(),expected);
    marker({entry,kind:"atomic",orientation:summary(expected),rejects:bad.length,preCopyNativeCalls,viewCopied:true,detachedSafe:true,unchanged:true});
  });
  test(entry+": R54 structural getters, owner boundary, zero intensity and scene replacement",t=>{
    const f=fixture(t,Engine);
    marker({entry,kind:"ownerPreflight",dark:summary(f.dark),studio:summary(f.studio)});
    api(f.e,Raw);
    const blank=f.e.exportSceneJson();
    let reads=[0,0,0,0];
    class Pixels {
      get width(){reads[0]++;return W;}
      get height(){reads[1]++;return H;}
      get data(){reads[2]++;return direct(A).data;}
    }
    class Options {get intensity(){reads[3]++;return .25;}}
    f.e.lights.setHdrEnvironment(new Pixels(),new Options());
    assert.deepEqual(reads,[1,1,1,1]);
    const lit=f.draw();colored(lit,[0,1,2]);
    f.e.lights.setHdrEnvironment(flat(A),{intensity:0});assert.deepEqual(f.draw(),f.dark);
    f.e.lights.setHdrEnvironment(flat(A),{intensity:.25});assert.deepEqual(f.draw(),lit);
    assert.throws(()=>f.e.importSceneJson("not json"));assert.deepEqual(f.draw(),lit);
    assert.equal(f.e.exportSceneJson(),blank);
    const saved=Raw.prototype.set_hdr_environment,savedPixels=Raw.prototype.set_hdr_environment_pixels;
    let calls=0,ownerReads=0;
    const sentinel=()=>{calls++;throw Error("R54 stale native call intercepted");};
    Raw.prototype.set_hdr_environment=sentinel;Raw.prototype.set_hdr_environment_pixels=sentinel;
    try {
      const disposed=new Engine(8,8);disposed.dispose();
      assert.throws(()=>disposed.lights.setHdrEnvironment({get width(){ownerReads++;return 1;},height:1,data:new Float32Array(3)}),/disposed/);
      const reentrant=new Engine(8,8);t.after(()=>reentrant.dispose());
      assert.throws(()=>reentrant.lights.setHdrEnvironment(flat(A),{get intensity(){ownerReads++;reentrant.dispose();return .25;}}),/disposed/);
      const duringData=new Engine(8,8);t.after(()=>duringData.dispose());
      assert.throws(()=>duringData.lights.setHdrEnvironment({width:1,height:1,get data(){ownerReads++;duringData.dispose();return new Float32Array(3);}}),/disposed/);
      assert.equal(calls,0);assert.equal(ownerReads,2);
    } finally {Raw.prototype.set_hdr_environment=saved;Raw.prototype.set_hdr_environment_pixels=savedPixels;}
    assert.deepEqual(f.draw(),lit,"independent owner remains healthy");
    f.e.importSceneJson(blank);assert.deepEqual(Buffer.from(f.e.renderCpu()),f.dark);
    marker({entry,kind:"owner",hdr:summary(lit),reads,ownerReads,staleRawCalls:calls,zeroDark:true,failedImportUnchanged:true,successfulImportCleared:true});
  });
}
