// Measure API-side transform updates only, on identical authored TRS input.
// Build packages/tria-web/dist and regenerate both WASM entry points first.
// This is not a renderer FPS or Three.js comparison.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { cpus, platform, arch } from "node:os";
import { performance } from "node:perf_hooks";
import * as sdk from "../packages/tria-web/dist/index.js";

const binary = readFileSync(new URL("../packages/tria-web/wasm/tria_wasm_bg.wasm",import.meta.url));
sdk.initTriaSync(binary);
function median(a) { const v=[...a].sort((x,y)=>x-y); return v[Math.floor(v.length/2)]; }
function fixture(n) {
  const e=new sdk.TriaEngine(16,16), ids=new Uint32Array(n);
  for(let i=0;i<n;i++) ids[i]=e.scene.addGroup("object"+i);
  return {e, ids};
}
function records(n,phase){
  const items=[], packed=new Float32Array(n*10);
  for(let i=0;i<n;i++){
    const pos=[(i%53)*0.125+phase,(i%31)*0.25,-(i%71)*0.125];
    const rot=[0,0,0,1], scale=[1+(i%5)*0.25,1,1+(i%3)*0.125];
    items.push({pos,rot,scale}); packed.set([...pos,...rot,...scale],i*10);
  }
  return {items,packed};
}
function check(a,b,n){
  const digest=createHash("sha256");
  for(let i=0;i<n;i++){
    const x=a.e.scene.getTransform(a.ids[i]),y=b.e.scene.getTransform(b.ids[i]);
    assert.deepEqual(x,y);
    digest.update(JSON.stringify(x));
  }
  return digest.digest("hex");
}
function run(n){
  const one=fixture(n), batch=fixture(n);
  const direct=[],packed=[];
  let equalityHash;
  try{
    for(let i=0;i<12;i++){
      const data=records(n,i/8);
      const single=()=>{
        const t=performance.now();
        for(let j=0;j<n;j++){const r=data.items[j];one.e.scene.setTransform(one.ids[j],r.pos,r.rot,r.scale);}
        return performance.now()-t;
      };
      const many=()=>{
        const t=performance.now();
        assert.equal(batch.e.scene.updateTransformsBatch(batch.ids,data.packed),n);
        return performance.now()-t;
      };
      let s,m;
      if(i%2===0){s=single();m=many();} else {m=many();s=single();}
      if(i>=3){direct.push(s);packed.push(m);}
      // Compare every object, excluding verification and input preparation from timing.
      equalityHash=check(one,batch,n);
    }
  }finally{one.e.dispose();batch.e.dispose();}
  return {nodes:n, warmup_pairs:3, measured_pairs:9, direct_ms:direct, batch_ms:packed,
    median_direct_ms:median(direct), median_batch_ms:median(packed),
    ratio_of_medians:median(direct)/median(packed), all_authored_transforms_exact:true, equalityHash};
}
const report={scope:"CPU WASM public API edit submission only; prebuilt same input, alternating order, all authored data verified; not FPS, no physical GPU, shared host concurrency",
  node:process.version,platform:platform(),arch:arch(),cpu:cpus()[0]?.model,wasm_sha256:createHash("sha256").update(binary).digest("hex"),
  cases:[1000,10000].map(run)};
const result=JSON.stringify(report,null,2)+"\n";
if(process.argv[2])writeFileSync(process.argv[2],result);
process.stdout.write(result);
