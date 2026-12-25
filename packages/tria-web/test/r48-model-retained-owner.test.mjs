// R48 retained imported-model owner boundary, test-first on real WASM.
// Every old raw method under a stale owner is intercepted before invocation;
// this fixture never calls native methods using a freed engine pointer.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync, TriaEngine } from "../src/gpu.ts";
import { TriaEngine as RawEngine } from "../wasm/tria_wasm_gpu.js";

initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const W=65,H=65,EYE=4,FOV=.9;
const RED=[255,0,0,255],BLACK=[0,0,0,255];
const sha=bytes=>createHash("sha256").update(bytes).digest("hex");
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-5,`${a} != ${b}`);

// Self-authored triangle, unlit red and one local translation animation.
function gltf() {
  const arrays=[
    [-.6,-.5,0,.6,-.5,0,0,.6,0],
    [0,1],
    [0,0,0,.8,0,0],
  ],chunks=[],views=[];
  let byteOffset=0;
  for(const values of arrays){
    const b=Buffer.alloc(values.length*4);
    values.forEach((x,i)=>b.writeFloatLE(x,4*i));
    chunks.push(b);views.push({buffer:0,byteOffset,byteLength:b.length});byteOffset+=b.length;
  }
  const bytes=Buffer.concat(chunks);
  return JSON.stringify({
    asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
    buffers:[{byteLength:bytes.length,uri:"data:application/octet-stream;base64,"+bytes.toString("base64")}],
    bufferViews:views,accessors:[
      {bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-.6,-.5,0],max:[.6,.6,0]},
      {bufferView:1,componentType:5126,count:2,type:"SCALAR",min:[0],max:[1]},
      {bufferView:2,componentType:5126,count:2,type:"VEC3"},
    ],
    materials:[{name:"Red",pbrMetallicRoughness:{baseColorFactor:[1,0,0,1]},extensions:{KHR_materials_unlit:{}}}],
    meshes:[{primitives:[{attributes:{POSITION:0},material:0}]}],
    nodes:[{name:"Triangle",mesh:0}],scenes:[{nodes:[0]}],scene:0,
    animations:[{name:"Slide",samplers:[{input:1,output:2,interpolation:"LINEAR"}],
      channels:[{sampler:0,target:{node:0,path:"translation"}}]}],
  });
}
function point(x) {
  return [Math.floor(W/2+x/(EYE*Math.tan(FOV/2))*H/2),Math.floor(H/2)];
}
const pixel=(rgba,[x,y])=>[...rgba.subarray((y*W+x)*4,(y*W+x+1)*4)];
function snapshot(f,x) {
  const e=f.engine,m=f.model,xy=point(x);
  const pos=e.scene.getTransform(f.node).position;
  close(pos[0],x);close(pos[1],0);close(pos[2],0);
  const rgba=Buffer.from(e.renderCpu());
  assert.equal(rgba.length,W*H*4);
  assert.deepEqual(pixel(rgba,xy),RED);
  assert.deepEqual(pixel(rgba,[0,0]),BLACK);
  assert.equal(e.pickPixel(...xy)?.nodeId,f.node);
  assert.equal(e.pickPixel(0,0),null);
  assert.deepEqual(e.scene.getMaterials(f.node),[f.material]);
  assert.deepEqual(e.scene.getGeometries(f.node),[f.geometry]);
  assert.equal(m.find("Triangle"),f.node);
  assert.equal(m.material("Red"),f.material);
  return {rgba,scene:e.exportSceneJson(),ids:e.scene.ids(),frame:e.telemetry().frame_count,
    time:m.time,speed:m.speed,playing:m.playing&&{...m.playing}};
}
async function fixture(t,engine=new TriaEngine(W,H)) {
  t.after(()=>engine.dispose());
  engine.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  engine.setClearColor(BLACK);engine.postProcess.set({toneMap:"linear"});
  const model=await engine.models.loadGltf(gltf(),uri=>{throw Error("unexpected dependency "+uri);});
  const node=model.find("Triangle"),material=model.material("Red");
  assert.ok(Number.isInteger(node)&&Number.isInteger(material));
  const [geometry]=engine.scene.getGeometries(node);
  assert.ok(Number.isInteger(geometry));
  assert.equal(model.find("Absent"),undefined);
  assert.equal(model.material("Absent"),undefined);
  assert.deepEqual(model.clips,[{name:"Slide",duration:1}]);
  assert.deepEqual(model.warnings,[]);
  assert.equal(model.playing,null);assert.equal(model.time,0);assert.equal(model.speed,0);
  const f={engine,model,node,material,geometry};
  f.initial=snapshot(f,0);
  return f;
}
function unchanged(f,before,x) {
  const after=snapshot(f,x);
  assert.equal(after.frame,before.frame+1);
  const {frame,...rest}=after;
  const {frame:_oldFrame,...old}=before;
  assert.deepEqual(rest,old);
}
const names=["find_nodes","model_material_names","model_materials","play_clip_at","stop_clips","clip_state","set_clip_state","remove_node"];
const sentinel="R48_TEST_BLOCKED_STALE_RAW";
const disposed="TriaEngine has been disposed";
function rawBoundary(){
  const calls=[],descriptors=[];
  for(const name of names){
    const d=Object.getOwnPropertyDescriptor(RawEngine.prototype,name);
    assert.equal(typeof d?.value,"function",name);
    descriptors.push([name,d]);
    Object.defineProperty(RawEngine.prototype,name,{...d,value:function(){
      calls.push(name);
      throw Error(sentinel+":"+name);
    }});
  }
  return {calls,restore:()=>{for(const [name,d] of descriptors.reverse())Object.defineProperty(RawEngine.prototype,name,d);}};
}
function attempt(boundary,label,fn){
  const start=boundary.calls.length;
  let message=null;
  try{fn();}catch(e){message=String(e?.message??e);}
  return {label,calls:boundary.calls.slice(start),message};
}
const expected=labels=>labels.map(label=>({label,calls:[],message:disposed}));

test("R48 live import/model animation, normal retirement and a new live model remain genuine",async t=>{
  const f=await fixture(t);
  let reads=0;
  assert.equal(f.model.play("Slide",{loop:"once",get speed(){reads++;return 0;}}),f.model);
  assert.equal(reads,1);
  assert.deepEqual(f.model.playing,{name:"Slide",duration:1});
  f.model.time=.5;
  const half=snapshot(f,.4);assert.equal(half.time,.5);assert.equal(half.speed,0);
  assert.notDeepEqual(half.rgba,f.initial.rgba);
  f.model.speed=1;assert.equal(f.model.speed,1);
  f.engine.update(.25);const moved=snapshot(f,.6);close(moved.time,.75);
  assert.notDeepEqual(moved.rgba,half.rgba);
  assert.equal(f.model.stop(),f.model);
  assert.equal(f.model.playing,null);
  assert.equal(f.model.time,0);assert.equal(f.model.speed,0);
  assert.deepEqual(snapshot(f,0).rgba,f.initial.rgba);
  // Normal model retirement on a live engine retains existing native stale
  // ID diagnostics and must not silently affect the next imported model.
  f.model.remove();
  assert.deepEqual(f.engine.scene.ids(),[]);
  assert.throws(()=>f.engine.geometries.info(f.geometry),/geometryId/);
  assert.throws(()=>f.engine.materials.get(f.material),/materialId/);
  assert.throws(()=>f.model.find("Triangle"),/nodeId/);
  assert.throws(()=>f.model.material("Red"),/modelId/);
  const next=await fixture(t,f.engine);
  assert.notEqual(next.model.root,f.model.root);assert.notEqual(next.node,f.node);
  assert.notEqual(next.material,f.material);assert.notEqual(next.geometry,f.geometry);
  assert.deepEqual(next.initial.rgba,f.initial.rgba);
  assert.throws(()=>f.model.remove(),/nodeId/);
  unchanged(next,next.initial,0);
  console.log("R48_LIVE_CONTROL "+[f.initial.rgba,half.rgba,moved.rgba].map(sha).join(" "));
});

test("R48 retained model rejects each native operation before stale raw invocation",async t=>{
  const f=await fixture(t),healthy=await fixture(t);
  f.model.play("Slide",{loop:"once",speed:0,time:.5});
  const pose=snapshot(f,.4);
  assert.notDeepEqual(pose.rgba,f.initial.rgba);
  const cache={root:f.model.root,clips:f.model.clips,warnings:f.model.warnings};
  f.engine.dispose(); // All subsequent listed operations must stop in JS.
  const boundary=rawBoundary(),rows=[];
  let optionReads=0;
  try{
    assert.deepEqual({root:f.model.root,clips:f.model.clips,warnings:f.model.warnings},cache);
    for(const [label,fn] of [
      ["find",()=>f.model.find("Triangle")],
      ["material",()=>f.model.material("Red")],
      ["play",()=>f.model.play("Slide",{loop:"once",speed:0})],
      ["stop",()=>f.model.stop()],
      ["playing",()=>f.model.playing],
      ["getTime",()=>f.model.time],
      ["setTime",()=>{f.model.time=.25;}],
      ["getSpeed",()=>f.model.speed],
      ["setSpeed",()=>{f.model.speed=1;}],
      ["remove",()=>f.model.remove()],
      ["playGetter",()=>f.model.play("Slide",{get speed(){optionReads++;return 0;}})],
    ])rows.push(attempt(boundary,label,fn));
  }finally{boundary.restore();}
  unchanged(healthy,healthy.initial,0);
  console.log("R48_RETAINED "+JSON.stringify({rows,optionReads,healthy:sha(healthy.initial.rgba)}));
  assert.deepEqual({rows,optionReads},{rows:expected(rows.map(r=>r.label)),optionReads:0},
    "R48 retained Model must reject in JS before raw access or evaluating disposed-owner options");
});

test("R48 play options can synchronously retire this owner; no stale native play",async t=>{
  const f=await fixture(t),healthy=await fixture(t);
  f.model.play(0,{loop:"once",speed:0,time:.25});
  const old=snapshot(f,.2);assert.notDeepEqual(old.rgba,f.initial.rgba);
  let reads=0;
  const boundary=rawBoundary();
  let row;
  try {
    row=attempt(boundary,"reentrantPlay",()=>f.model.play("Slide",{
      loop:"once",get speed(){reads++;f.engine.dispose();return 0;},time:.5,
    }));
  }finally{boundary.restore();}
  assert.equal(reads,1,"ordinary structural getter is evaluated exactly once on entry-live owner");
  unchanged(healthy,healthy.initial,0);
  console.log("R48_REENTRANT "+JSON.stringify({row,reads,healthy:sha(healthy.initial.rgba)}));
  assert.deepEqual(row,expected(["reentrantPlay"])[0],"R48 play must recheck owner after valid options reads");
});
