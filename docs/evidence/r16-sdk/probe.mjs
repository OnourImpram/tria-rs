import {readFileSync} from "node:fs";
import * as cpu from "../../../packages/tria-web/src/index.ts";
import * as gpu from "../../../packages/tria-web/src/gpu.ts";
const cap=f=>{try{return {ok:true,value:f()}}catch(e){return {ok:false,error:e.message}}};
const cases=[["sphere",(e,n,r,m)=>e.physics.addSphere(n,r,m)],["box",(e,n,r,m)=>e.physics.addBox(n,[r,r,r],m)],["capsule",(e,n,r,m)=>e.physics.addCapsule(n,r,r,m)]];
for(const [kind,sdk,suffix] of [["CPU",cpu,""],["GPU",gpu,"_gpu"]]){
 sdk.initTriaSync(readFileSync(new URL("../../../packages/tria-web/wasm/tria_wasm"+suffix+"_bg.wasm", import.meta.url)));
 for(const [shape,add] of cases) for(const [mass,size] of [[2**-149,.25],[Math.fround(3.4028234663852886e38),2],[1e-18,.25],[1e18,.25],[0,.25]]){
  const e=new sdk.TriaEngine(32,32),n=e.scene.addGroup("body",{position:[0,2,0]});
  let made=cap(()=>add(e,n,size,mass)),step=cap(()=>e.physics.step(1/60)),pose=cap(()=>e.scene.getTransform(n)),world=cap(()=>e.scene.worldPosition(n)),draw=cap(()=>e.renderCpu().length);
  console.log(JSON.stringify({kind,shape,mass,size,made,step,pose,world,draw}));e.dispose();
 }
}
