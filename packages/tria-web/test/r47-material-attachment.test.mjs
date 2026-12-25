// R47 test-first: per-attachment material editing, not Three.js group emulation.
// Existing CPU pixels, picks and retirement are independent positive controls.
// Both public entries use real WASM; neither renderCpu path proves a GPU draw.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "../src/index.ts";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

before(() => {
  initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
});
const W = 96, H = 80, EYE = 4, FOV = .9;
const RED = [255,0,0,255], GREEN = [0,255,0,255], BLUE = [0,0,255,255], BLACK = [0,0,0,255];
const TRI = [-.4,-.35,0,.4,-.35,0,0,.45,0];
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const pixelAt = (bytes,[x,y]) => [...bytes.subarray((y*W+x)*4,(y*W+x+1)*4)];
const point = ([x,y]) => {
  const half = EYE * Math.tan(FOV/2);
  return [Math.floor(W/2+x/half*H/2),Math.floor(H/2-y/half*H/2)];
};
const sample = (bytes,probes) => probes.map(({xy}) => pixelAt(bytes,point(xy)));
function engine(Engine,t) {
  const e = new Engine(W,H);
  t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);
  e.postProcess.set({toneMap:"linear"});
  return e;
}
function material(e,rgba) {
  return e.materials.create({unlit:true,baseColor:rgba.slice(0,3).map(x=>x/255)});
}
function draw(e,probes,colors) {
  const bytes = Buffer.from(e.renderCpu());
  assert.equal(bytes.length,W*H*4);
  assert.deepEqual(pixelAt(bytes,[0,0]),BLACK);
  assert.deepEqual(sample(bytes,probes),colors);
  for (const {xy,node} of probes) {
    const hit=e.pickPixel(...point(xy));
    assert.equal(hit?.nodeId,node);
    assert.equal(hit?.primitive.kind,"triangle");
  }
  assert.equal(e.pickPixel(0,0),null);
  return bytes;
}
function requireSetter(e,Raw) {
  assert.deepEqual([typeof e.scene.setMaterialAt,typeof Raw.prototype.set_node_material_at],
    ["function","function"],"R47 public and raw per-attachment material setters are required");
}
const snapshot = (e,nodes) => ({
  scene:e.exportSceneJson(), frame:e.telemetry().frame_count,
  ids:e.scene.ids(), nodes:nodes.map(id=>e.scene.get(id)),
  bindings:nodes.map(id=>[e.scene.getGeometries(id),e.scene.getMaterials(id)]),
});
function single(Engine,t) {
  const e=engine(Engine,t),geometry=e.geometries.create({positions:TRI});
  const red=material(e,RED),blue=material(e,BLUE);
  const a=e.scene.addMesh("target",geometry,red,{position:[-.65,0,0]});
  const b=e.scene.addMesh("peer",geometry,red,{position:[.65,0,0]});
  const probes=[{xy:[-.65,0],node:a},{xy:[.65,0],node:b}];
  assert.deepEqual(e.scene.getMaterials(a),[red]);
  assert.deepEqual(e.scene.getMaterials(b),[red]);
  return {e,geometry,red,blue,a,b,probes};
}
for(const [label,Engine,Raw] of [["CPU",BaseEngine,BaseRaw],["GPU-capable CPU",AssetEngine,AssetRaw]]) {
  test(`${label}: R47 existing whole-node material replacement and independent shared-resource control`,t=>{
    const f=single(Engine,t),before=draw(f.e,f.probes,[RED,RED]);
    const frame=f.e.telemetry().frame_count;
    assert.equal(f.e.scene.setMaterial(f.a,f.blue),f.e.scene);
    assert.equal(f.e.telemetry().frame_count,frame);
    assert.deepEqual(f.e.scene.getMaterials(f.a),[f.blue]);
    assert.deepEqual(f.e.scene.getMaterials(f.b),[f.red]);
    assert.deepEqual(f.e.scene.getGeometries(f.a),[f.geometry]);
    assert.deepEqual(f.e.scene.getGeometries(f.b),[f.geometry]);
    assert.throws(()=>f.e.materials.remove(f.red),/still used/);
    const desired=draw(f.e,f.probes,[BLUE,RED]);
    assert.notDeepEqual(desired,before);
    console.log(`R47_SINGLE_CONTROL ${label} ${typeof f.e.scene.setMaterialAt} ${typeof Raw.prototype.set_node_material_at} ${sha(before)} ${sha(desired)}`);
  });
  test(`${label}: R47 single-attachment material setter, exact range and disposed-owner boundaries`,t=>{
    const f=single(Engine,t),before=draw(f.e,f.probes,[RED,RED]),ref=single(Engine,t);
    draw(ref.e,ref.probes,[RED,RED]);
    ref.e.scene.setMaterial(ref.a,ref.blue);
    const desired=draw(ref.e,ref.probes,[BLUE,RED]);
    assert.notDeepEqual(before,desired);
    const group=f.e.scene.addGroup("empty");
    const deadMaterial=material(f.e,GREEN);f.e.materials.remove(deadMaterial);
    const deadNode=f.e.scene.addGroup("removed");f.e.scene.remove(deadNode);
    requireSetter(f.e,Raw);
    const initial=snapshot(f.e,[f.a,f.b,group]);
    for(const part of [-1,.5,NaN,Infinity,0x100000000,"0",1]){
      assert.throws(()=>f.e.scene.setMaterialAt(f.a,part,f.blue),/partIndex|part|index/i);
      assert.deepEqual(snapshot(f.e,[f.a,f.b,group]),initial);
    }
    for(const [node,part,id,diagnostic] of [
      [group,0,f.blue,/part|index|group/i],
      [deadNode,0,f.blue,/nodeId/],
      [f.a,0,deadMaterial,/materialId/],
      [f.a,0,-1,/materialId/],
      [0x100000000,0,f.blue,/nodeId/],
      [f.a,0,0x100000000,/materialId/],
    ]){
      assert.throws(()=>f.e.scene.setMaterialAt(node,part,id),diagnostic);
      assert.deepEqual(snapshot(f.e,[f.a,f.b,group]),initial);
    }
    assert.equal(f.e.scene.setMaterialAt(f.a,0,f.red),f.e.scene);
    assert.deepEqual(snapshot(f.e,[f.a,f.b,group]),initial);
    assert.deepEqual(draw(f.e,f.probes,[RED,RED]),before);
    const frame=f.e.telemetry().frame_count;
    assert.equal(f.e.scene.setMaterialAt(f.a,0,f.blue),f.e.scene);
    assert.equal(f.e.telemetry().frame_count,frame);
    assert.deepEqual(f.e.scene.getGeometries(f.a),[f.geometry]);
    assert.deepEqual(f.e.scene.getGeometries(f.b),[f.geometry]);
    assert.deepEqual(f.e.scene.getMaterials(f.a),[f.blue]);
    assert.deepEqual(f.e.scene.getMaterials(f.b),[f.red]);
    assert.deepEqual(draw(f.e,f.probes,[BLUE,RED]),desired);
    assert.throws(()=>f.e.materials.remove(f.red),/still used/);
    // Interpose BEFORE the only stale-native boundary. Never invoke a freed
    // raw pointer, and retain the independently live reference engine.
    const scene=f.e.scene;f.e.dispose();
    const original=Raw.prototype.set_node_material_at;let calls=0;
    try {
      Raw.prototype.set_node_material_at=()=>{calls++;throw Error("R47 guard blocked stale native call");};
      assert.throws(()=>scene.setMaterialAt(f.a,0,f.red),/disposed/);
      assert.equal(calls,0);
    } finally {Raw.prototype.set_node_material_at=original;}
    assert.deepEqual(draw(ref.e,ref.probes,[BLUE,RED]),desired);
    console.log(`R47_SINGLE_EDIT ${label} ${sha(before)} ${sha(desired)} 0`);
  });
}

// Self-authored glTF: two independently positioned triangle attachments,
// same two-part mesh shared across two nodes, one actual morph clip targeting
// only Panel. Independently authored material assignments are the oracle.
function documentFor(assignment=[0,1]) {
  const arrays=[
    TRI.map((v,i)=>i%3===0?v-.65:v),TRI.map((v,i)=>i%3===0?v+.65:v),
    [0,.3,0,0,.3,0,0,.3,0],[0,1],[0,1],
  ], views=[],accessors=[],pieces=[];
  let offset=0;
  for (let i=0;i<arrays.length;i++) {
    const array=arrays[i],bytes=Buffer.alloc(array.length*4);
    array.forEach((value,k)=>bytes.writeFloatLE(value,k*4));
    views.push({buffer:0,byteOffset:offset,byteLength:bytes.length});
    offset+=bytes.length;pieces.push(bytes);
    const type=i<3?"VEC3":"SCALAR",size=i<3?3:1;
    const mins=Array.from({length:size},(_,j)=>Math.min(...array.filter((_,k)=>k%size===j)));
    const maxs=Array.from({length:size},(_,j)=>Math.max(...array.filter((_,k)=>k%size===j)));
    accessors.push({bufferView:i,componentType:5126,count:array.length/size,type,min:mins,max:maxs});
  }
  const bytes=Buffer.concat(pieces);
  const mesh=ids=>({weights:[0],primitives:ids.map((id,index)=>({
    attributes:{POSITION:index},material:id,targets:[{POSITION:2}],
  }))});
  const original=[0,1], same=assignment.every((v,i)=>v===original[i]);
  const mats=[RED,GREEN,BLUE].map((color,i)=>({
    name:["Red","Green","Blue"][i],pbrMetallicRoughness:{baseColorFactor:color.map(x=>x/255)},
    extensions:{KHR_materials_unlit:{}},
  }));
  return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
    buffers:[{byteLength:bytes.length,uri:"data:application/octet-stream;base64,"+bytes.toString("base64")}],
    bufferViews:views,accessors,materials:mats,meshes:same?[mesh(original)]:[mesh(original),mesh(assignment)],
    nodes:[{name:"Panel",mesh:same?0:1,translation:[0,-.8,0]},{name:"Peer",mesh:0,translation:[0,.8,0]}],
    scenes:[{nodes:[0,1]}],scene:0,
    animations:[{name:"Lift",samplers:[{input:3,output:4,interpolation:"LINEAR"}],
      channels:[{sampler:0,target:{node:0,path:"weights"}}]}],
  });
}
async function multipart(t,assignment=[0,1]) {
  const e=engine(AssetEngine,t),model=await e.models.loadGltf(documentFor(assignment),
    uri=>{throw Error("unexpected dependency "+uri);});
  const a=model.find("Panel"), b=model.find("Peer");
  assert.ok(Number.isInteger(a)&&Number.isInteger(b)&&a!==b);
  const red=model.material("Red"),green=model.material("Green");
  assert.ok(Number.isInteger(red)&&Number.isInteger(green)&&red!==green);
  const geometryA=e.scene.getGeometries(a),geometryB=e.scene.getGeometries(b);
  assert.equal(geometryA.length,2);assert.equal(geometryB.length,2);
  assert.notEqual(geometryA[0],geometryA[1]);assert.notEqual(geometryB[0],geometryB[1]);
  if(assignment[0]===0&&assignment[1]===1) {
    assert.deepEqual(geometryA,geometryB);
    assert.deepEqual(e.scene.getMaterials(a),[red,green]);
  }
  assert.deepEqual(e.scene.getMaterials(b),[red,green]);
  assert.equal(model.clips.length,1);assert.equal(model.clips[0].name,"Lift");
  assert.equal(model.clips[0].duration,1);
  model.play("Lift",{loop:"once",speed:0,time:0});
  return {e,model,a,b,red,green,geometryA,geometryB};
}
function pose(f,time,colors) {
  f.model.time=time;
  assert.equal(f.model.time,time);
  const box=f.e.scene.worldBounds(f.a);
  assert.ok(box);
  assert.ok(Math.abs(box.min[1]-(-.8-.35+.3*time))<1e-5,JSON.stringify(box));
  assert.ok(Math.abs(box.max[1]-(-.8+.45+.3*time))<1e-5,JSON.stringify(box));
  const probes=[{xy:[-.65,-.8+.3*time],node:f.a},{xy:[.65,-.8+.3*time],node:f.a},
    {xy:[-.65,.8],node:f.b},{xy:[.65,.8],node:f.b}];
  return draw(f.e,probes,colors);
}
const ORIGINAL=[RED,GREEN,RED,GREEN],SELECTIVE=[RED,BLUE,RED,GREEN],WHOLE=[BLUE,BLUE,RED,GREEN];

test("GPU-capable CPU: R47 existing multipart bindings, morph and whole-node replacement controls",async t=>{
  const f=await multipart(t),reference=await multipart(t,[0,2]),whole=await multipart(t,[2,2]);
  const old=pose(f,.5,ORIGINAL),deformed=pose(f,1,ORIGINAL);
  assert.notDeepEqual(deformed,old);
  const selective=pose(reference,.5,SELECTIVE),all=pose(whole,.5,WHOLE);
  assert.notDeepEqual(old,selective);assert.notDeepEqual(all,selective);assert.notDeepEqual(old,all);
  const blue=material(f.e,BLUE);
  assert.equal(f.e.scene.setMaterial(f.a,blue),f.e.scene);
  assert.deepEqual(f.e.scene.getMaterials(f.a),[blue,blue]);
  assert.deepEqual(f.e.scene.getMaterials(f.b),[f.red,f.green]);
  assert.deepEqual(f.e.scene.getGeometries(f.a),f.geometryA);
  assert.deepEqual(pose(f,.5,WHOLE),all);
  assert.deepEqual(pose(f,1,WHOLE),pose(whole,1,WHOLE));
  console.log(`R47_MULTIPART_CONTROL ${typeof f.e.scene.setMaterialAt} ${typeof AssetRaw.prototype.set_node_material_at} ${sha(old)} ${sha(selective)} ${sha(all)} ${sha(deformed)}`);
});

test("GPU-capable CPU: R47 selected multipart material retains other attachment, peer and deformation",async t=>{
  const f=await multipart(t),reference=await multipart(t,[0,2]);
  const old=pose(f,.5,ORIGINAL),desired=pose(reference,.5,SELECTIVE);
  assert.notDeepEqual(old,desired);
  const blue=material(f.e,BLUE), scene=f.e.scene;
  requireSetter(f.e,AssetRaw);
  const node=scene.get(f.a),peer=scene.get(f.b),clock=f.model.time,frame=f.e.telemetry().frame_count;
  assert.equal(scene.setMaterialAt(f.a,1,blue),scene);
  assert.equal(f.e.telemetry().frame_count,frame);
  assert.equal(f.model.time,clock);
  assert.deepEqual(scene.get(f.a),{...node,materials:[f.red,blue]});
  assert.deepEqual(scene.get(f.b),peer);
  assert.deepEqual(scene.getGeometries(f.a),f.geometryA);
  assert.deepEqual(scene.getGeometries(f.b),f.geometryB);
  assert.deepEqual(scene.getMaterials(f.a),[f.red,blue]);
  assert.deepEqual(scene.getMaterials(f.b),[f.red,f.green]);
  assert.deepEqual(pose(f,.5,SELECTIVE),desired);
  const after=pose(f,1,SELECTIVE);
  assert.deepEqual(after,pose(reference,1,SELECTIVE));assert.notDeepEqual(after,desired);
  // The second imported material is still used by Peer, not silently
  // retired/replaced in the shared store.
  assert.equal(f.model.material("Green"),f.green);
  assert.throws(()=>f.e.materials.remove(f.green),/still used/);
  scene.remove(f.b);
  f.e.materials.remove(f.green);
  assert.equal(f.model.material("Green"),undefined);
  assert.equal(scene.getGeometries(f.a).length,2);
  assert.deepEqual(scene.getMaterials(f.a),[f.red,blue]);
  f.model.remove();
  assert.deepEqual(scene.ids(),[]);
  assert.throws(()=>f.e.materials.get(f.red),/materialId/);
  for(const id of f.geometryA)assert.throws(()=>f.e.geometries.info(id),/geometryId/);
  // User-created replacement is not model-owned.
  assert.doesNotThrow(()=>f.e.materials.get(blue));
  f.e.materials.remove(blue);
  assert.throws(()=>f.e.materials.get(blue),/materialId/);
  console.log(`R47_MULTIPART_EDIT ${sha(old)} ${sha(desired)} ${sha(after)}`);
});

test("GPU-capable CPU: R47 out-of-range multipart edits are atomic and whole-node API unchanged",async t=>{
  const f=await multipart(t),whole=await multipart(t,[2,2]),old=pose(f,.5,ORIGINAL);
  const desired=pose(whole,.5,WHOLE),blue=material(f.e,BLUE);
  assert.notDeepEqual(old,desired);
  requireSetter(f.e,AssetRaw);
  const before=snapshot(f.e,[f.a,f.b]);
  for(const part of [2,3,-1,.5,NaN,Infinity,0x100000001]){
    assert.throws(()=>f.e.scene.setMaterialAt(f.a,part,blue),/partIndex|part|index/i);
    assert.deepEqual(snapshot(f.e,[f.a,f.b]),before);
    assert.equal(f.model.time,.5);
  }
  assert.deepEqual(pose(f,.5,ORIGINAL),old);
  assert.equal(f.e.scene.setMaterialAt(f.a,0,blue),f.e.scene);
  assert.equal(f.e.scene.setMaterial(f.a,blue),f.e.scene);
  assert.deepEqual(pose(f,.5,WHOLE),desired);
  assert.deepEqual(pose(f,1,WHOLE),pose(whole,1,WHOLE));
  console.log(`R47_MULTIPART_ATOMIC ${sha(old)} ${sha(desired)}`);
});
