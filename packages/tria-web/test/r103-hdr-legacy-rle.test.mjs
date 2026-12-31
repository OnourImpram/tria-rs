// R103: Radiance legacy RGBE run tokens; real source and installed public CPU/WASM.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {initTriaSync as initBase, TriaEngine as Base} from "../src/index.ts";
import {initTriaSync as initAsset, TriaEngine as Asset} from "../src/gpu.ts";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const A=[192,32,16,129],B=[16,192,32,129],C=[32,16,192,130],Z=[0,0,0,0];
const R=n=>[1,1,1,n];
const run=(p,n)=>Array.from({length:n},()=>p);
const file=(w,h,body,y="-",x="+")=>Uint8Array.from([...Buffer.from(`#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n${y}Y ${h} ${x}X ${w}\n`),...body.flat(Infinity)]);
const direct=(w,h,colors)=>({
  width:w,height:h,
  data:Float32Array.from(colors.flatMap(p=>{
    if(p===A)return [1.5,.25,.125];
    if(p===B)return [.125,1.5,.25];
    if(p===C)return [.5,.25,3];
    assert.equal(p,Z);return [0,0,0];
  })),
});
const sha=b=>createHash("sha256").update(b).digest("hex");
const marker=row=>console.log("R103_HDR_WEB "+JSON.stringify(row));
const pixel=(rgba,x,y)=>[...rgba.subarray((y*65+x)*4,(y*65+x+1)*4)];
const report=b=>({sha256:sha(b),left:pixel(b,22,32),right:pixel(b,43,32)});
function fixture(t,Engine) {
  const e=new Engine(65,65);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],fovY:.9,near:.1,far:100});
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  e.lights.clearSun().clearHemisphere().setAmbient([0,0,0]).clearIbl();
  const geo=e.geometries.create({positions:[-.36,-.36,0,.36,-.36,0,.36,.36,0,-.36,.36,0],indices:[0,1,2,0,2,3]});
  const left=e.scene.addMesh("dielectric",geo,e.materials.create({baseColor:[1,1,1],metallic:0,roughness:.8}),{position:[-.65,0,0]});
  const right=e.scene.addMesh("metal",geo,e.materials.create({baseColor:[1,1,1],metallic:1,roughness:.2}),{position:[.65,0,0]});
  const draw=()=>{
    const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,65*65*4);
    assert.equal(e.pickPixel(22,32)?.nodeId,left);assert.equal(e.pickPixel(43,32)?.nodeId,right);
    assert.equal(e.pickPixel(32,32),null);assert.deepEqual(pixel(rgba,32,32),[0,0,0,255]);
    return rgba;
  };
  const dark=draw();
  const set=source=>{
    const scene=e.exportSceneJson(),telemetry=e.telemetry();
    assert.equal(e.lights.setHdrEnvironment(source,{intensity:.18}),e.lights);
    assert.equal(e.exportSceneJson(),scene);
    assert.deepEqual(e.telemetry(),telemetry);
  };
  return {e,draw,dark,set};
}
function adaptive(row) {
  assert.equal(row.length,8);
  return [2,2,0,8,...[0,1,2,3].flatMap(i=>i===1?[8,...row.map(p=>p[i])]:[132,row[0][i],132,row[4][i]])];
}
const legacy=row=>[row[0],R(3),row[4],R(3)];
function equal(f,entry,kind,w,h,colors,encoded) {
  f.set(direct(w,h,colors));const desired=f.draw();assert.notDeepEqual(desired,f.dark);
  const flat=file(w,h,colors);f.set(flat);assert.deepEqual(f.draw(),desired,"independent flat bytes and direct pixels");
  // Change the prior environment to ensure equality cannot be satisfied by a failed write.
  f.set(direct(w,h,run(B,w*h)));const previous=f.draw();
  assert.notDeepEqual(previous,desired,"distinct prior environment");
  const scene=f.e.exportSceneJson(),telemetry=f.e.telemetry();
  let error=null;
  try {f.set(encoded);} catch(e) {error=String(e.message??e);}
  assert.equal(f.e.exportSceneJson(),scene);assert.deepEqual(f.e.telemetry(),telemetry);
  const actual=f.draw(),same=actual.equals(desired),unchanged=actual.equals(previous);
  marker({entry,kind,encodedBytes:encoded.length,desired:report(desired),previous:report(previous),actual:report(actual),
    state:error===null?(same?"equal":"wrong"):"error",error,unchanged});
  if(error!==null){assert.match(error,/^decoding failed:/);assert.equal(unchanged,true,"failed environment replacement is atomic");}
  return error===null&&same;
}
function deny(f,entry,kind,encoded) {
  const previousColors=run(C,4);f.set(direct(4,1,previousColors));const previous=f.draw();
  assert.notDeepEqual(previous,f.dark);
  const scene=f.e.exportSceneJson(),telemetry=f.e.telemetry();
  let error=null;
  try {f.set(encoded);} catch(e) {error=String(e.message??e);}
  assert.equal(f.e.exportSceneJson(),scene);assert.deepEqual(f.e.telemetry(),telemetry);
  const actual=f.draw(),unchanged=actual.equals(previous);
  marker({entry,kind,encodedBytes:encoded.length,previous:report(previous),actual:report(actual),state:error===null?"accepted":"denied",error,unchanged});
  return error!==null&&error.startsWith("decoding failed:")&&unchanged;
}
const all=cases=>assert.ok(cases.every(Boolean),"R103_HDR_REQUIRED");
for(const [entry,Engine] of [["CPU",Base],["GPU-capable CPU",Asset]]) {
  test(entry+": R103 existing flat adaptive direct pixels and atomic rejection",t=>{
    const f=fixture(t,Engine),row=[...run(A,4),...run(B,4)],other=[B,C,A,Z,A,A,C,B],colors=[...row,...other];
    all([
      equal(f,entry,"healthy-adaptive-flat",8,2,colors,file(8,2,[adaptive(row),other])),
      deny(f,entry,"healthy-truncated-flat",file(4,1,[A,B,C,Z]).subarray(0,-1)),
      deny(f,entry,"healthy-adaptive-width",file(8,1,[2,2,0,7])),
    ]);
  });
  test(entry+": R103 equal-length legacy tokens are not literal pixels",t=>{
    const f=fixture(t,Engine);
    all([equal(f,entry,"legacy-silent",4,1,[A,A,B,B],file(4,1,[A,R(1),B,R(1)]))]);
  });
  test(entry+": R103 compact legacy rows and multibyte counts",t=>{
    const f=fixture(t,Engine);
    all([
      equal(f,entry,"legacy-compact",6,2,[A,A,A,B,B,B,...run(C,6)],file(6,2,[A,R(2),B,R(2),C,R(5)])),
      equal(f,entry,"legacy-256-zero-digit",260,1,[...run(A,257),...run(B,3)],file(260,1,[A,R(0),R(1),B,R(2)])),
      equal(f,entry,"legacy-257-reset",263,1,[...run(C,258),...run(Z,5)],file(263,1,[C,R(1),R(1),Z,R(4)])),
    ]);
  });
  test(entry+": R103 mixed legacy adaptive flat scanlines and orientation",t=>{
    const f=fixture(t,Engine),rows=[[...run(A,4),...run(B,4)],[...run(C,4),...run(Z,4)],[A,B,C,Z,B,Z,C,A]];
    const colors=rows.flat(),results=[];
    for(const [y,x] of [["-","+"],["-","-"],["+","+"],["+","-"]]){
      const o=rows.map((row,i)=>({row:x==="-"?[...row].reverse():row,i}));
      if(y==="+")o.reverse();
      const encoded=o.map(({row,i})=>i===0?legacy(row):i===1?adaptive(row):row);
      results.push(equal(f,entry,"mixed"+y+x,8,3,colors,file(8,3,encoded,y,x)));
    }
    all(results);
  });
  test(entry+": R103 invalid old repeats deny atomically each scanline",t=>{
    const f=fixture(t,Engine);
    all([
      deny(f,entry,"first-repeat",file(3,1,[R(1),A,B])),
      deny(f,entry,"row-reset",file(3,2,[A,B,C,R(1),A,B])),
      deny(f,entry,"repeat-overrun",file(3,1,[A,R(3),B])),
      deny(f,entry,"repeat-high-overrun",file(4,1,[A,R(0),R(1),B])),
      deny(f,entry,"repeat-shift-overflow",file(8,1,[A,R(0),R(0),R(0),R(0),R(0),R(0),B,C,Z,A,B,C,Z])),
    ]);
  });
}
