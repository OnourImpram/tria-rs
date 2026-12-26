// R75 test-first: rebind one static triangular attachment, not a new renderer.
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

const API="setGeometryAt",RAW="set_node_geometry_at",W=96,H=72;
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const sha=x=>createHash("sha256").update(x).digest("hex");
const mark=o=>console.log("R75_GEOMETRY_AT "+JSON.stringify(o));
const tris=(x=0,y=0)=>[x-.25,y-.1875,0,x+.25,y-.1875,0,x,y+.25,0];
const px=(x,y)=>[Math.floor(W/2+24*x),Math.floor(H/2-24*y)];
const pixel=(b,x,y)=>[...b.subarray((y*W+x)*4,(y*W+x+1)*4)];
const bounds=(min,max)=>({min,max,center:min.map((v,i)=>(v+max[i])/2),size:min.map((v,i)=>max[i]-v)});
const ortho={eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32};
const state=(e,nodes)=>({camera:e.camera.getOrthographic(),activeMask:e.scene.getActiveDrawLayerMask(),telemetry:e.telemetry(),ids:e.scene.ids(),
  values:nodes.map(id=>e.scene.get(id)),geometries:nodes.map(id=>e.scene.getGeometries(id)),
  materials:nodes.map(id=>e.scene.getMaterials(id)),masks:nodes.map(id=>e.scene.getDrawLayerMasks(id))});
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.setOrthographic(ortho);e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  e.scene.setActiveDrawLayerMask(3);return e;
}
function image(e,points){
  const b=Buffer.from(e.renderCpu());
  assert.equal(b.length,W*H*4);assert.deepEqual(pixel(b,0,0),BLACK);
  for(const [x,y,color,node] of points){
    const [sx,sy]=px(x,y);assert.deepEqual(pixel(b,sx,sy),color,`${x},${y}`);
    const hit=e.pickPixel(sx,sy);assert.equal(hit?.nodeId??null,node);
    if(node!==null)assert.equal(hit?.primitive.kind,"triangle");
  }
  return b;
}
function single(t,Engine,replaced=false){
  const e=owner(t,Engine),g=e.geometries.create({positions:tris()}),moved=e.geometries.create({positions:tris(0,.5)});
  const red=e.materials.create({unlit:true,baseColor:[1,0,0,1]}),green=e.materials.create({unlit:true,baseColor:[0,1,0,1]});
  const group=e.scene.addGroup("root");
  const a=e.scene.addMesh("target",replaced?moved:g,red,{position:[-.75,-.5,0],parent:group});
  const b=e.scene.addMesh("peer",g,red,{position:[.75,-.5,0],parent:group});
  e.scene.setDrawLayerMask(a,2);e.scene.setDrawLayerMask(b,1);e.scene.setShadows(a,{cast:false,receive:true});
  return {e,g,moved,red,green,group,a,b};
}
function singleFrame(f,replaced){
  const b=image(f.e,[[-.75,-.5,replaced?BLACK:RED,replaced?null:f.a],
   [-.75,0,replaced?RED:BLACK,replaced?f.a:null],[.75,-.5,RED,f.b]]);
  assert.deepEqual(f.e.scene.worldBounds(f.a),replaced?bounds([-1,-.1875,0],[-.5,.25,0]):bounds([-1,-.6875,0],[-.5,-.25,0]));
  assert.deepEqual(f.e.scene.worldBounds(f.b),bounds([.5,-.6875,0],[1,-.25,0]));return b;
}
function requireApi(f,Raw,entry,kind,gold,frame){
  const types=[typeof f.e.scene[API],typeof Raw.prototype[RAW]];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,["undefined","undefined"],"only absent bridge, never partial implementation");
  const before=state(f.e,[f.a,f.b]);assert.throws(()=>f.e.scene[API](f.a,0,f.moved),TypeError);
  assert.deepEqual(state(f.e,[f.a,f.b]),before);assert.deepEqual(Buffer.from(f.e.renderCpu()),frame);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true});assert.fail("R75_GEOMETRY_AT_REQUIRED");
}
function singleReference(t,Engine){
  const f=single(t,Engine,false),ref=single(t,Engine,true);
  const before=singleFrame(f,false),after=singleFrame(ref,true);
  assert.notDeepEqual(before,after);
  return {f,before,after,gold:{bytes:before.length,before:sha(before),after:sha(after),oldProbe:RED,newProbe:BLACK,movedProbe:RED,peerProbe:RED}};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R75 existing single geometry reference and whole-node setter",t=>{
    const {f,before,after,gold}=singleReference(t,Engine),{e}=f;
    assert.throws(()=>e.geometries.remove(f.g),/used/i);
    const old=e.scene.getTransform(f.a),parent=e.scene.getParent(f.a);
    e.scene.setMaterialAt(f.a,0,f.green);assert.deepEqual(e.scene.getGeometries(f.a),[f.g]);
    e.scene.setMaterialAt(f.a,0,f.red);assert.deepEqual(singleFrame(f,false),before);
    e.scene.setMesh(f.a,f.moved,f.red);
    assert.deepEqual(e.scene.getDrawLayerMasks(f.a),[0xffffffff]);
    assert.deepEqual(e.scene.getTransform(f.a),old);assert.equal(e.scene.getParent(f.a),parent);
    assert.deepEqual(e.scene.getGeometries(f.b),[f.g]);assert.deepEqual(singleFrame(f,true),after);
    mark({entry,case:"single-control",gold,existingWholeReset:true,existingPartMaterial:true,sharedPeer:true});
  });
  test(entry+": R75 static geometry rebind and independent resource retirement",t=>{
    const {f,before,after,gold}=singleReference(t,Engine),{e}=f;
    requireApi(f,Raw,entry,"single-rebind",gold,before);
    const old=e.scene.get(f.a),masks=e.scene.getDrawLayerMasks(f.a),oldMesh=e.geometries.readMesh(f.g),stamp=e.telemetry();
    assert.equal(e.scene[API](f.a,0,f.g),e.scene);assert.deepEqual(e.telemetry(),stamp);
    assert.deepEqual(e.scene.getGeometries(f.a),[f.g]);
    assert.equal(e.scene[API](f.a,0,f.moved),e.scene);
    assert.deepEqual(e.telemetry(),stamp);
    assert.deepEqual(e.scene.getTransform(f.a),old.transform);assert.equal(e.scene.getParent(f.a),f.group);
    assert.deepEqual(e.scene.getDrawLayerMasks(f.a),masks);
    assert.deepEqual(e.scene.getShadows(f.a),{cast:false,receive:true});
    assert.deepEqual(e.scene.getMaterials(f.a),[f.red]);assert.deepEqual(e.scene.getGeometries(f.b),[f.g]);
    assert.deepEqual(e.geometries.readMesh(f.g),oldMesh);
    assert.deepEqual(singleFrame(f,true),after);
    assert.throws(()=>e.geometries.remove(f.g),/used/i);assert.throws(()=>e.geometries.remove(f.moved),/used/i);
    e.scene[API](f.a,0,f.g);assert.deepEqual(singleFrame(f,false),before);
    e.geometries.remove(f.moved);assert.throws(()=>e.geometries.info(f.moved));
    mark({entry,case:"single-rebind",gold,exactReference:true,materialMasksHierarchy:true,independentPeer:true,ownedResources:true,noRender:true,returnScene:true});
  });
  test(entry+": R75 atomic geometry admission and disposed boundary",t=>{
    const {f,before,gold}=singleReference(t,Engine),{e}=f;
    requireApi(f,Raw,entry,"single-denials",gold,before);
    const stale=e.geometries.clone(f.g);e.geometries.remove(stale);
    const line=e.geometries.create({positions:[-1,0,0,1,0,0],topology:"lines"});
    const point=e.geometries.create({positions:[0,0,0],topology:"points"});
    const ln=e.scene.addMesh("hidden line",line,f.red,{visible:false});
    const beforeState=state(e,[f.a,f.b,ln]);
    const proto=Raw.prototype,original=proto[RAW];let calls=0;
    try{
      proto[RAW]=function(){calls++;throw Error("unexpected native call");};
      for(const args of [[f.a,-1,f.moved],[f.a,NaN,f.moved],[f.a,Infinity,f.moved],[f.a,.5,f.moved],
        [f.a,2**32,f.moved],[f.a,"0",f.moved],[-1,0,f.moved],[f.a,0,-1],[{},0,f.moved],[f.a,0,{}]])
        assert.throws(()=>e.scene[API](...args),TypeError);
      assert.equal(calls,0);assert.deepEqual(state(e,[f.a,f.b,ln]),beforeState);
    }finally{proto[RAW]=original;}
    for(const args of [[f.group,0,f.moved],[0xffffffff,0,f.moved],[f.a,1,f.moved],[f.a,0,stale],
      [f.a,0,line],[f.a,0,point],[ln,0,f.moved]]){
      assert.throws(()=>e.scene[API](...args));assert.deepEqual(state(e,[f.a,f.b,ln]),beforeState);
    }
    assert.deepEqual(singleFrame(f,false),before);
    const next=e.geometries.create({positions:tris()});assert.equal(next,point+1);e.geometries.remove(next);
    const dead=new Engine(8,8),scene=dead.scene;dead.dispose();
    try{proto[RAW]=function(){calls++;throw Error("unexpected stale native call");};
      assert.throws(()=>scene[API](0,0,0),/disposed/);assert.equal(calls,0);
    }finally{proto[RAW]=original;}
    mark({entry,case:"single-denials",gold,invalidJs:10,invalidJsRawCalls:0,invalidNative:7,disposedRawCalls:0,idsUnconsumed:true,unchanged:true});
  });
}

// Self-authored embedded in-memory glTF: two mesh primitives shared by Panel
// and Peer. Independent desired document changes only Panel's second accessor.
function documentFor(replaced=false,morph=false){
  const arrays=[tris(-1),tris(1),tris(1,.5)];if(morph)arrays.push([0,.25,0,0,.25,0,0,.25,0]);
  const views=[],accessors=[],pieces=[];let off=0;
  for(const values of arrays){
    const b=Buffer.alloc(values.length*4);values.forEach((v,i)=>b.writeFloatLE(v,i*4));
    const axes=[0,1,2].map(axis=>values.filter((_,i)=>i%3===axis));
    views.push({buffer:0,byteOffset:off,byteLength:b.length});off+=b.length;pieces.push(b);
    accessors.push({bufferView:views.length-1,componentType:5126,count:3,type:"VEC3",min:axes.map(a=>Math.min(...a)),max:axes.map(a=>Math.max(...a))});
  }
  const bin=Buffer.concat(pieces),primitive=(pos,material)=>({attributes:{POSITION:pos},material,...(morph?{targets:[{POSITION:3}]}:{})});
  const mesh=changed=>({primitives:[primitive(0,0),primitive(changed?2:1,1)],...(morph?{weights:[0]}:{})});
  return {asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
    buffers:[{byteLength:bin.length,uri:"data:application/octet-stream;base64,"+bin.toString("base64")}],
    bufferViews:views,accessors,materials:[RED,GREEN].map((c,i)=>({name:["Red","Green"][i],
      pbrMetallicRoughness:{baseColorFactor:c.map(v=>v/255)},extensions:{KHR_materials_unlit:{}}})),
    meshes:replaced?[mesh(false),mesh(true)]:[mesh(false)],
    nodes:[{name:"Panel",mesh:replaced?1:0,translation:[0,-.75,0]},{name:"Peer",mesh:0,translation:[0,.75,0]}],
    scenes:[{nodes:[0,1]}],scene:0};
}
async function multipart(t,replaced=false,morph=false){
  const e=owner(t,Asset),model=await e.models.loadGltf(documentFor(replaced,morph),()=>{throw Error("unexpected dependency");});
  const a=model.find("Panel"),b=model.find("Peer");assert.ok(Number.isInteger(a)&&Number.isInteger(b)&&a!==b);
  const red=model.material("Red"),green=model.material("Green");
  const ga=e.scene.getGeometries(a),gb=e.scene.getGeometries(b);
  assert.equal(ga.length,2);assert.equal(gb.length,2);
  if(!replaced){assert.deepEqual(ga,gb);assert.notEqual(ga[0],ga[1]);}
  assert.deepEqual(e.scene.getMaterials(a),[red,green]);assert.deepEqual(e.scene.getMaterials(b),[red,green]);
  e.scene.setDrawLayerMask(a,2);e.scene.setDrawLayerMask(b,1);
  const moved=e.geometries.create({positions:tris(1,.5)});
  return {e,model,a,b,ga,gb,red,green,moved};
}
function panelFrame(f,replaced){
  const b=image(f.e,[[-1,-.75,RED,f.a],[1,-.75,replaced?BLACK:GREEN,replaced?null:f.a],
    [1,-.25,replaced?GREEN:BLACK,replaced?f.a:null],[-1,.75,RED,f.b],[1,.75,GREEN,f.b]]);
  assert.deepEqual(f.e.scene.worldBounds(f.a),replaced?bounds([-1.25,-.9375,0],[1.25,0,0]):bounds([-1.25,-.9375,0],[1.25,-.5,0]));
  assert.deepEqual(f.e.scene.worldBounds(f.b),bounds([-1.25,.5625,0],[1.25,1,0]));return b;
}
async function panelReference(t){
  const f=await multipart(t),r=await multipart(t,true);
  const before=panelFrame(f,false),after=panelFrame(r,true);assert.notDeepEqual(before,after);
  return {f,before,after,gold:{bytes:before.length,before:sha(before),after:sha(after),oldProbe:GREEN,newProbe:BLACK,movedProbe:GREEN,peerProbe:GREEN}};
}
test("GPU-capable CPU: R75 existing shared multipart geometry and independent reference",async t=>{
  const {f,before,gold}=await panelReference(t),{e}=f;
  e.scene.setMaterialAt(f.a,1,f.red);assert.deepEqual(e.scene.getGeometries(f.a),f.ga);
  e.scene.setMaterialAt(f.a,1,f.green);assert.deepEqual(panelFrame(f,false),before);
  e.scene.setMesh(f.a,f.moved,f.green);assert.deepEqual(e.scene.getGeometries(f.a),[f.moved]);
  assert.deepEqual(e.scene.getDrawLayerMasks(f.a),[0xffffffff]);assert.deepEqual(e.scene.getGeometries(f.b),f.gb);
  mark({entry:"GPU-capable CPU",case:"multipart-control",gold,legacyWholeCollapse:true,legacyPartMaterial:true,sharedMultipartPeer:true});
});
test("GPU-capable CPU: R75 independent imported multipart attachment geometry",async t=>{
  const {f,before,after,gold}=await panelReference(t),{e}=f;requireApi(f,AssetRaw,"GPU-capable CPU","multipart-rebind",gold,before);
  const old=e.scene.getTransform(f.a),parent=e.scene.getParent(f.a),material=e.scene.getMaterials(f.a),layers=e.scene.getDrawLayerMasks(f.a),stamp=e.telemetry();
  assert.equal(e.scene[API](f.a,1,f.moved),e.scene);
  assert.deepEqual(e.telemetry(),stamp);assert.deepEqual(e.scene.getGeometries(f.a),[f.ga[0],f.moved]);
  assert.deepEqual(e.scene.getGeometries(f.b),f.gb);assert.deepEqual(e.scene.getMaterials(f.a),material);
  assert.deepEqual(e.scene.getDrawLayerMasks(f.a),layers);assert.deepEqual(e.scene.getTransform(f.a),old);assert.equal(e.scene.getParent(f.a),parent);
  assert.deepEqual(panelFrame(f,true),after);
  assert.throws(()=>e.geometries.remove(f.ga[1]),/used/i);
  const held=e.geometries.readMesh(f.moved);f.model.remove();assert.deepEqual(e.geometries.readMesh(f.moved),held);
  e.geometries.remove(f.moved);assert.throws(()=>e.geometries.info(f.moved));
  mark({entry:"GPU-capable CPU",case:"multipart-rebind",gold,exactReference:true,onlySelectedPart:true,peerUnchanged:true,materialLayersHierarchy:true,callerOwnedSurvivesModel:true,noRender:true});
});
test("GPU-capable CPU: R75 imported morph rest and active manual pose denied atomically",async t=>{
  const {f,before,gold}=await panelReference(t);requireApi(f,AssetRaw,"GPU-capable CPU","morph-denials",gold,before);
  const m=await multipart(t,false,true),{e}=m;
  assert.deepEqual([...m.model.getMorphWeights(m.a)],[0]);
  const prior=state(e,[m.a,m.b]);assert.throws(()=>e.scene[API](m.a,1,m.moved));assert.deepEqual(state(e,[m.a,m.b]),prior);
  m.model.setMorphWeights(m.a,[.5]); const posed=Buffer.from(e.renderCpu()),stamp=state(e,[m.a,m.b]);
  assert.throws(()=>e.scene[API](m.a,0,m.moved));assert.deepEqual(state(e,[m.a,m.b]),stamp);
  assert.deepEqual([...m.model.getMorphWeights(m.a)],[.5]);assert.deepEqual(Buffer.from(e.renderCpu()),posed);
  mark({entry:"GPU-capable CPU",case:"morph-denials",gold,restDenied:true,manualPoseDenied:true,weightsAndRgbaUnchanged:true});
});
