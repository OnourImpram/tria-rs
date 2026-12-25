// R31 test-first disposal regression. Expected red on R30 by static review,
// NOT executed or compiled yet. The stale raw call is intercepted before it
// can allocate/copy bytes or invoke a freed native pointer.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";
import { TriaEngine as RawCpu } from "../wasm/tria_wasm.js";
import { TriaEngine as RawGpu } from "../wasm/tria_wasm_gpu.js";

// Exact tiny self-authored degree-zero R30 fixture; no provider asset.
function fixture() {
  const names = ["x","y","z","nx","ny","nz","f_dc_0","f_dc_1","f_dc_2",
    "opacity","scale_0","scale_1","scale_2","rot_0","rot_1","rot_2","rot_3"];
  const header = Buffer.from(["ply","format binary_little_endian 1.0","element vertex 1",
    ...names.map(name=>"property float "+name),"end_header",""].join("\n"));
  const vals = [0,0,0,0,0,0,0,0,0,Math.log(9),Math.log(.25),Math.log(.25),Math.log(.25),1,0,0,0];
  const row = Buffer.alloc(vals.length*4);
  vals.forEach((v,i)=>row.writeFloatLE(v,i*4));
  const bytes = Buffer.concat([header,row]);
  assert.equal(bytes.length,479);
  return bytes;
}

for (const [name,sdk,Raw,file] of [
  ["cpu",cpu,RawCpu,"tria_wasm_bg.wasm"],
  ["asset-enabled CPU",gpu,RawGpu,"tria_wasm_gpu_bg.wasm"],
]) {
  test(name+": disposed PLY facade must reject before raw marshalling, not retire another engine",async()=>{
    sdk.initTriaSync(readFileSync(new URL("../wasm/"+file,import.meta.url)));
    const descriptor=Object.getOwnPropertyDescriptor(Raw.prototype,"load_splats_ply");
    assert.equal(typeof descriptor?.value,"function");
    const bytes=fixture(), a=new sdk.TriaEngine(64,64);
    let b;
    const stale=a.splats;
    const image=()=>Buffer.from(b.renderCpu());
    const sentinel=new Error("test intercepted stale raw marshalling boundary");
    let staleAttempt=false, staleCalls=0, liveCalls=0;
    // Live calls still use the actual original implementation. During the
    // single stale attempt, a raw entry is a failing observation: stop here,
    // never delegate to the generated marshalling code or invalid native handle.
    try {
      b=new sdk.TriaEngine(64,64);
      Object.defineProperty(Raw.prototype,"load_splats_ply",{
        ...descriptor, value:function(...args) {
          if(staleAttempt) { staleCalls++; throw sentinel; }
          liveCalls++;
          return Reflect.apply(descriptor.value,this,args);
        },
      });
      b.setClearColor([0,0,0,1]);
      b.postProcess.set({toneMap:"linear"});
      b.camera.lookAt({eye:[0,0,3],target:[0,0,0]});
      const blank=image();
      assert.equal(a.splats.loadPly(bytes,1),1);
      assert.equal(b.splats.loadPly(bytes,1),1);
      assert.equal(b.splats.project(),1);
      const before=image();
      assert.notDeepEqual(before,blank);
      assert.equal(b.telemetry().splats,1);
      assert.equal(b.splats.shDegree(),0);

      // Two normal deferred file-read completions start while both owners
      // are live. A is disposed before either settles; B remains independent.
      let deliverA, deliverB;
      const readA=new Promise(resolve=>{deliverA=resolve;});
      const readB=new Promise(resolve=>{deliverB=resolve;});
      const attemptA=readA.then(data=>{
        try { return {returned:true,value:stale.loadPly(data,1)}; }
        catch(error) { return {returned:false,error}; }
      });
      const attemptB=readB.then(data=>b.splats.loadPly(data,1));

      a.dispose();
      let rejected;
      staleAttempt=true;
      try { deliverA(bytes); rejected=await attemptA; }
      finally { staleAttempt=false; }

      // Check the live engine even on the expected-red baseline.
      assert.equal(b.telemetry().splats,1);
      assert.equal(b.splats.shDegree(),0);
      assert.deepEqual(image(),before);
      deliverB(bytes);
      assert.equal(await attemptB,1);
      assert.deepEqual(image(),blank,"live replacement still clears projected batch");
      assert.equal(b.splats.project(),1);
      assert.deepEqual(image(),before);
      assert.equal(b.telemetry().splats,1);
      assert.equal(liveCalls,3,"only live operations enter and delegate to raw");

      assert.equal(staleCalls,0,"disposed PLY facade reached raw marshalling boundary (spy intercepted safely)");
      assert.equal(rejected.returned,false,"disposed PLY load must reject synchronously");
      assert.notEqual(rejected.error,sentinel,"the spy is not a disposed-owner rejection");
      assert.match(String(rejected.error?.message??rejected.error),/disposed|freed/i);
    } finally {
      Object.defineProperty(Raw.prototype,"load_splats_ply",descriptor);
      a.dispose();
      b?.dispose();
    }
  });
}
