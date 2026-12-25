// R45 additive node inspection. Independent native getters and CPU pixels
// are the controls, not a renderer timing or full Object3D parity claim.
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
const WIDTH=64, HEIGHT=48, CENTER=(HEIGHT/2*WIDTH+WIDTH/2)*4;
const sha=bytes=>createHash("sha256").update(bytes).digest("hex");

function make(Engine,t) {
  const e=new Engine(WIDTH,HEIGHT);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],fovY:Math.PI/3});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  const red=e.materials.create({baseColor:[1,0,0,1],unlit:true});
  const geometry=e.geometries.primitive("box");
  const parent=e.scene.addGroup("Assembly",{position:[2,0,0],rotation:[0,0,1,0],scale:[2,3,1]});
  const mesh=e.scene.addMesh("Panel",geometry,red,{parent,position:[1,0,0],scale:[.5,.25,1]});
  const annotation=e.scene.addGroup("Annotation",{parent:mesh});
  const shared=e.scene.addMesh("Shared",geometry,red,{parent,position:[-8,0,0],visible:false});
  e.scene.setShadows(mesh,{cast:false,receive:true});
  return {e,red,geometry,parent,mesh,annotation,shared};
}
const state=e=>({scene:e.exportSceneJson(),telemetry:e.telemetry(),ids:e.scene.ids()});
const snap=(e,id)=>{const before=state(e),v=e.scene.get(id);assert.deepEqual(state(e),before,"node inspection must not draw or mutate");return v;};
function requireGetter(e){assert.equal(typeof e.scene.get,"function","R45 typed current node getter is required");}
function numericMatrix(v) {return [...v].map(x=>Object.is(x,-0)?0:x);}
function priorControls(f) {
  const {e,red,geometry,parent,mesh,annotation,shared}=f;
  assert.equal(e.scene.getName(mesh),"Panel");
  assert.equal(e.scene.getParent(mesh),parent);
  assert.deepEqual(e.scene.children(parent),[mesh,shared]);
  assert.deepEqual(e.scene.children(mesh),[annotation]);
  assert.deepEqual(e.scene.getTransform(mesh),{position:[1,0,0],rotation:[0,0,0,1],scale:[.5,.25,1]});
  assert.deepEqual(numericMatrix(e.scene.worldMatrix(mesh)),[-1,0,0,0,0,-.75,0,0,0,0,1,0,0,0,0,1]);
  assert.deepEqual(e.scene.getMaterials(mesh),[red]);
  assert.deepEqual(e.scene.getGeometries(mesh),[geometry]);
  assert.deepEqual(e.scene.getMaterials(shared),[red]);
  assert.deepEqual(e.scene.getGeometries(shared),[geometry]);
  assert.deepEqual(e.scene.getMaterials(parent),[]);
  assert.deepEqual(e.scene.getGeometries(parent),[]);
  assert.deepEqual(e.scene.getShadows(mesh),{cast:false,receive:true});
  assert.equal(e.scene.isVisible(mesh),true);
  assert.equal(e.scene.isVisible(shared),false);
  assert.equal(e.pickPixel(WIDTH/2,HEIGHT/2)?.nodeId,mesh);
  assert.equal(e.telemetry().frame_count,0);
}
function picture(e,pixel,id) {
  const hit=e.pickPixel(WIDTH/2,HEIGHT/2)?.nodeId??null;
  assert.equal(hit,id);
  const rgba=Buffer.from(e.renderCpu());
  assert.deepEqual([...rgba.subarray(CENTER,CENTER+4)],pixel);
  return rgba;
}
function independent(e,id,visibleInHierarchy) {
  // Use the separately-established individual native queries as exact
  // representation controls. The analytic matrix was checked independently.
  return {id,name:e.scene.getName(id),parent:e.scene.getParent(id),children:e.scene.children(id),
    transform:e.scene.getTransform(id),worldMatrix:e.scene.worldMatrix(id),visible:e.scene.isVisible(id),
    visibleInHierarchy,shadows:e.scene.getShadows(id),geometries:e.scene.getGeometries(id),materials:e.scene.getMaterials(id)};
}
for(const [label,Engine,Raw] of [["CPU",BaseEngine,BaseRaw],["GPU-capable CPU",AssetEngine,AssetRaw]]) {
  test(`${label}: prior node getters, analytic matrix and hierarchy visibility actual draw controls`,t=>{
    const f=make(Engine,t),{e,parent,mesh}=f;priorControls(f);
    const visible=picture(e,[255,0,0,255],mesh);
    let red=0;for(let i=0;i<visible.length;i+=4)red+=Number(visible[i]===255&&visible[i+1]===0&&visible[i+2]===0&&visible[i+3]===255);
    assert.ok(red>20&&red<WIDTH*HEIGHT);
    e.scene.setVisible(parent,false);
    assert.equal(e.scene.isVisible(mesh),true,"local switch remains true beneath hidden ancestor");
    const hidden=picture(e,[0,0,0,255],null);
    assert.notDeepEqual(visible,hidden);
    assert.ok(hidden.every((v,i)=>v===(i%4===3?255:0)));
    console.log(`R45_NODE_CONTROL ${label} ${red} ${sha(visible)} ${sha(hidden)}`);
  });
  test(`${label}: get contains all typed current node values and ancestor switches, without a draw`,t=>{
    const f=make(Engine,t),{e,parent,mesh,annotation,shared}=f;priorControls(f);
    requireGetter(e);
    assert.deepEqual(snap(e,mesh),independent(e,mesh,true));
    assert.deepEqual(snap(e,parent),independent(e,parent,true));
    assert.deepEqual(snap(e,shared),independent(e,shared,false));
    assert.deepEqual(snap(e,annotation),independent(e,annotation,true));
    e.scene.setVisible(parent,false);
    const hidden=snap(e,mesh);
    assert.deepEqual(hidden,independent(e,mesh,false));
    assert.equal(hidden.visible,true);
    assert.equal(snap(e,annotation).visibleInHierarchy,false);
    assert.equal(e.pickPixel(WIDTH/2,HEIGHT/2),null);
    e.scene.setVisible(parent,true).setVisible(mesh,false);
    assert.deepEqual(snap(e,mesh),independent(e,mesh,false));
    assert.equal(snap(e,annotation).visibleInHierarchy,false);
    e.scene.setVisible(mesh,true);
    assert.deepEqual(snap(e,mesh),independent(e,mesh,true));
    assert.equal(e.telemetry().frame_count,0);
    assert.equal(e.pickPixel(WIDTH/2,HEIGHT/2)?.nodeId,mesh);
  });
  test(`${label}: get snapshots own arrays and follow reparenting, edits and resource reassignment`,t=>{
    const f=make(Engine,t),{e,red,geometry,parent,mesh}=f;priorControls(f);
    requireGetter(e);
    const prior=snap(e,mesh),expected=structuredClone(prior),copy=snap(e,mesh);
    assert.notStrictEqual(copy,prior);
    for(const name of ["children","worldMatrix","geometries","materials","transform","shadows"])assert.notStrictEqual(copy[name],prior[name]);
    assert.notStrictEqual(copy.transform.position,prior.transform.position);
    assert.notStrictEqual(copy.worldMatrix.buffer,prior.worldMatrix.buffer);
    // The matrix is a mutable Float32Array by the existing Mat4 contract.
    copy.worldMatrix[12]=999;
    for(const mutate of [()=>copy.children.push(999),()=>copy.geometries[0]=999,()=>copy.materials[0]=999,
      ()=>copy.transform.position[0]=999,()=>copy.transform.scale[0]=99,()=>copy.shadows.cast=true]){
      try{mutate();}catch(error){assert(error instanceof TypeError);}
    }
    assert.deepEqual(snap(e,mesh),expected);
    assert.deepEqual(prior,expected);
    const before=picture(e,[255,0,0,255],mesh);
    const other=e.scene.addGroup("Other");
    const blue=e.materials.create({baseColor:[0,0,1,1],unlit:true});
    e.scene.setParent(mesh,other).setPosition(mesh,0,0,0).setName(mesh,"Edited").setMaterial(mesh,blue);
    e.scene.setShadows(mesh,{cast:true,receive:false});
    assert.deepEqual(snap(e,mesh),independent(e,mesh,true));
    const after=snap(e,mesh);
    assert.equal(after.parent,other);
    assert.equal(after.name,"Edited");
    assert.deepEqual(after.transform.position,[0,0,0]);
    assert.deepEqual(after.materials,[blue]);assert.deepEqual(after.geometries,[geometry]);
    assert.deepEqual(after.shadows,{cast:true,receive:false});
    assert.notDeepEqual(after.worldMatrix,prior.worldMatrix);
    assert.deepEqual(prior,expected,"earlier snapshot survives later edits");
    assert.notDeepEqual(picture(e,[0,0,255,255],mesh),before);
    e.scene.remove(mesh);
    assert.deepEqual(prior,expected,"earlier snapshot survives node retirement");
    // Removing one node does not retire shared geometry or material.
    assert.equal(e.scene.getGeometries(f.shared)[0],geometry);
    assert.equal(e.scene.getMaterials(f.shared)[0],red);
    assert.equal(e.scene.getParent(f.shared),parent);
    assert.throws(()=>e.scene.get(mesh),/nodeId/);
  });
  test(`${label}: get validates node IDs, invalid composed transforms, and disposed owner before raw access`,t=>{
    const f=make(Engine,t),{e,mesh}=f;priorControls(f);
    const alternate=make(Engine,t);priorControls(alternate);
    requireGetter(e);
    const initial=state(e),good=snap(e,mesh);
    for(const id of [-1,.5,NaN,0x100000000,"0"])assert.throws(()=>e.scene.get(id),/expected an id returned by this engine/);
    assert.throws(()=>e.scene.get(999),/nodeId/);
    assert.deepEqual(state(e),initial);
    const big=e.scene.addGroup("large",{scale:1e30});
    const invalid=e.scene.addGroup("overflow",{parent:big,position:[1e30,0,0]});
    assert.throws(()=>e.scene.worldMatrix(invalid),/invalid.*transform/);
    const ids=e.scene.ids(),frame=e.telemetry().frame_count,local=e.scene.getTransform(invalid);
    assert.throws(()=>e.scene.get(invalid),/invalid.*transform/);
    assert.deepEqual(e.scene.ids(),ids);
    assert.deepEqual(e.scene.getTransform(invalid),local);
    assert.equal(e.telemetry().frame_count,frame);
    assert.deepEqual(e.scene.get(mesh),good,"unrelated overflow must not block a healthy node");
    e.scene.remove(big);
    assert.deepEqual(state(e),initial);
    const owner=e.scene;e.dispose();
    // Intercept every raw getter this API may invoke. Never call a freed WASM
    // pointer, even against a future missing lifetime guard.
    const methods=["node_name","node_parent","node_children","node_values","node_world","node_visible",
      "node_casts_shadow","node_receives_shadow","node_geometries","node_materials"];
    const originals=methods.map(name=>[name,Raw.prototype[name]]);
    let rawCalls=0;const blocked=()=>{rawCalls++;throw new Error("guard fixture blocked raw node query");};
    try{
      for(const name of methods)Raw.prototype[name]=blocked;
      assert.throws(()=>owner.get(mesh),/disposed/);
      assert.equal(rawCalls,0);
    }finally{for(const [name,fn] of originals)Raw.prototype[name]=fn;}
    assert.deepEqual(snap(alternate.e,alternate.mesh),good);
  });
}
