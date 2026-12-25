// R49 supplemental lifetime guard for newly admitted MaterialOptions getters.
// Safe raw spy intercepts set_material before any freed native pointer is used.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAssets, TriaEngine as Assets } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const sha=b=>createHash("sha256").update(b).digest("hex");
const dispose="TriaEngine has been disposed",sentinel="R49_TEST_INTERCEPT_RAW_MATERIAL";
function fixture(t,Engine){
  const e=new Engine(65,65);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],fovY:.9});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  const geom=e.geometries.create({positions:[-.6,-.5,0,.6,-.5,0,0,.6,0]});
  const material=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const node=e.scene.addMesh("triangle",geom,material);
  const snapshot=()=>{
    const rgba=Buffer.from(e.renderCpu());
    assert.deepEqual([...rgba.subarray((32*65+32)*4,(32*65+33)*4)],[255,0,0,255]);
    assert.equal(e.pickPixel(32,32)?.nodeId,node);
    return {rgba:sha(rgba),scene:e.exportSceneJson(),ids:e.scene.ids(),values:e.materials.get(material)};
  };
  return {e,material,snapshot};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Assets,AssetRaw]]){
  test(entry+": R49 own-key diagnostics and unrelated prototype getter remain unevaluated",t=>{
    const f=fixture(t,Engine);const before=f.snapshot();
    let unknownReads=0,colorReads=0;
    const proto=Object.defineProperty({},"unrelated",{enumerable:true,get(){unknownReads++;throw Error("unrelated");}});
    const options=Object.create(proto);
    Object.defineProperties(options,{unlit:{value:true,enumerable:true},baseColor:{enumerable:true,get(){colorReads++;return [1,0,0,1];}}});
    const material=f.e.materials.create(options);
    assert.deepEqual(f.e.materials.get(material),before.values);
    assert.equal(unknownReads,0);assert.equal(colorReads,1);
    f.e.materials.remove(material);
    let forbiddenReads=0;
    const wrong={get metalness(){forbiddenReads++;return .5;},get baseColor(){forbiddenReads++;return [0,0,1,1];}};
    assert.throws(()=>f.e.materials.update(f.material,wrong),/unknown material option `metalness`, did you mean `metallic`/);
    assert.equal(forbiddenReads,0);
    assert.deepEqual(f.snapshot(),before);
    console.log("R49_MATERIAL_OWNER "+JSON.stringify({entry,kind:"unknown",unknownReads,colorReads,forbiddenReads,image:before.rgba}));
  });
  test(entry+": R49 disposed and reentrant material getters stop before raw entry",t=>{
    const healthy=fixture(t,Engine),before=healthy.snapshot();
    const owners=["disposedCreate","disposedUpdate","reentrantCreate","reentrantUpdate"].map(label=>({label,...fixture(t,Engine)}));
    owners[0].e.dispose();owners[1].e.dispose();
    const d=Object.getOwnPropertyDescriptor(Raw.prototype,"set_material");
    assert.equal(typeof d?.value,"function");
    let calls=0;const rows=[];
    Object.defineProperty(Raw.prototype,"set_material",{...d,value:function(){calls++;throw Error(sentinel);}});
    try{
      for(const {label,e,material} of owners){
        let reads=0,message=null;const n=calls;
        const options={get baseColor(){reads++;if(label.startsWith("reentrant"))e.dispose();return [0,0,1,1];}};
        try{if(label.endsWith("Create"))e.materials.create(options);else e.materials.update(material,options);}
        catch(error){message=String(error?.message??error);}
        rows.push({label,reads,calls:calls-n,message});
      }
    }finally{Object.defineProperty(Raw.prototype,"set_material",d);}
    assert.deepEqual(healthy.snapshot(),before);
    console.log("R49_MATERIAL_OWNER "+JSON.stringify({entry,kind:"lifetime",rows,image:before.rgba}));
    assert.deepEqual(rows,owners.map(({label})=>({label,reads:label.startsWith("disposed")?0:1,calls:0,message:dispose})),
      "R49 material owner must be checked before getters and after materialization");
  });
}
