// R71 test-first: explicit Stage draw-binding masks, not authored scene query layers.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const W=96,H=72,ALL=0xffffffff,HIGH=0x80000000;
const PUBLIC=["setDrawLayerMask","getDrawLayerMasks","setActiveDrawLayerMask","getActiveDrawLayerMask"];
const RAW=["set_node_draw_layer_mask","node_draw_layer_masks","set_active_draw_layer_mask","active_draw_layer_mask"];
const MASKS=[ALL,1,HIGH,0];
const capture=e=>Buffer.from(e.renderCpu());
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R71_DRAW_LAYERS "+JSON.stringify(o));
const pixel=(b,x)=>[...b.subarray((36*W+x)*4,(36*W+x)*4+4)];
const mesh={positions:[-.65,-.65,0,.65,-.65,0,0,.65,0],indices:[0,1,2]};
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  return e;
}
function fixture(t,Engine){
  const e=owner(t,Engine),g=e.geometries.create(mesh);
  const red=e.materials.create({unlit:true,baseColor:[1,0,0,1]}),green=e.materials.create({unlit:true,baseColor:[0,1,0,1]});
  const group=e.scene.addGroup("parent");
  const left=e.scene.addMesh("left",g,red,{parent:group,position:[-.9,0,0]});
  const right=e.scene.addMesh("right",g,green,{parent:group,position:[.9,0,0]});
  return {e,g,red,green,group,left,right};
}
function names(e){
  const glb=Buffer.from(e.exportGlb({camera:false}));
  assert.equal(glb.subarray(0,4).toString(),"glTF");assert.equal(glb.subarray(16,20).toString(),"JSON");
  const d=JSON.parse(glb.subarray(20,20+glb.readUInt32LE(12)).toString("utf8"));
  return (d.nodes??[]).filter(n=>n.mesh!==undefined).map(n=>n.name).sort();
}
function pick(f,left,right){
  assert.equal(f.e.pick(-.35,0)?.nodeId??null,left?f.left:null);
  assert.equal(f.e.pick(.35,0)?.nodeId??null,right?f.right:null);
}
function flags(mask){return [Boolean(mask&1),Boolean(mask&HIGH)];}
function expectedNames(left,right){return [left?"left":null,right?"right":null].filter(Boolean);}
function control(t,Engine){
  // An independent old API-only visibility-toggle reference, not the target's
  // new masks or a replay of a result produced by them.
  const ref=fixture(t,Engine),f=fixture(t,Engine),frames=[];
  for(const mask of MASKS){
    const [l,r]=flags(mask);
    ref.e.scene.setVisible(ref.left,l).setVisible(ref.right,r);
    const frame=capture(ref.e);assert.equal(frame.length,W*H*4);pick(ref,l,r);
    assert.deepEqual(pixel(frame,31),l?[255,0,0,255]:[0,0,0,255]);
    assert.deepEqual(pixel(frame,65),r?[0,255,0,255]:[0,0,0,255]);
    assert.deepEqual(names(ref.e),expectedNames(l,r));
    frames.push(frame);
  }
  assert.equal(new Set(frames.map(hash)).size,4);
  const b=capture(f.e);assert.deepEqual(b,frames[0]);pick(f,true,true);
  const json=f.e.exportSceneJson(),bounds=f.e.scene.worldBounds(),ids=f.e.scene.ids();
  assert.equal(ids.length,3);
  assert.deepEqual(f.e.scene.getGeometries(f.left),[f.g]);assert.deepEqual(f.e.scene.getMaterials(f.left),[f.red]);
  const reopened=owner(t,Engine);reopened.importSceneJson(json);
  assert.deepEqual(capture(reopened),frames[0]);
  return {...f,b,frames,json,bounds,ids,gold:{masks:MASKS,rgbaSha256:frames.map(hash),
    probes:frames.map(b=>[pixel(b,31),pixel(b,65)]),sceneNodes:3,geometry:[...mesh.indices]}};
}
function state(e){return {ids:e.scene.ids(),json:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry()};}
function requireApi(f,Raw,entry,kind){
  const {e,gold}=f,types=[...PUBLIC.map(n=>typeof e.scene[n]),...RAW.map(n=>typeof Raw.prototype[n])];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,Array(8).fill("undefined"),"only uniformly absent bridge, not partial setup");
  const before=state(e);assert.throws(()=>e.scene[PUBLIC[0]](f.left,1),TypeError);
  assert.deepEqual(state(e),before);assert.deepEqual(capture(e),f.b);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});
  assert.fail("R71_DRAW_LAYERS_REQUIRED");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R71 independent visibility picks GLB and JSON controls",t=>{
    const f=control(t,Engine);
    mark({entry,case:"control",gold:f.gold,independentFullRgba:true,picks:true,glbMeshes:true,jsonReopen:true});
  });
  test(entry+": R71 active drawing masks preserve authored identity",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"active");
    assert.equal(e.scene.getActiveDrawLayerMask(),ALL);
    assert.deepEqual(e.scene.getDrawLayerMasks(f.left),[ALL]);assert.deepEqual(e.scene.getDrawLayerMasks(f.group),[]);
    assert.equal(e.scene.setDrawLayerMask(f.left,1).setDrawLayerMask(f.right,HIGH),e.scene);
    for(const mask of [...MASKS,ALL,1,1]){
      const [l,r]=flags(mask);
      assert.equal(e.scene.setActiveDrawLayerMask(mask),e.scene);
      assert.equal(e.scene.getActiveDrawLayerMask(),mask);
      assert.deepEqual(e.scene.getDrawLayerMasks(f.left),[1]);assert.deepEqual(e.scene.getDrawLayerMasks(f.right),[HIGH]);
      assert.deepEqual(capture(e),f.frames[MASKS.indexOf(mask)]);pick(f,l,r);
      assert.deepEqual(names(e),expectedNames(l,r));assert.equal(e.exportSceneJson(),f.json);
      assert.deepEqual(e.scene.worldBounds(),f.bounds);assert.deepEqual(e.scene.ids(),f.ids);
      for(const id of f.ids)assert.equal(e.scene.isVisible(id),true);
      assert.deepEqual(e.scene.getGeometries(f.left),[f.g]);assert.deepEqual(e.scene.getMaterials(f.left),[f.red]);
    }
    const reopened=owner(t,Engine);reopened.importSceneJson(e.exportSceneJson());
    assert.equal(reopened.scene.getActiveDrawLayerMask(),ALL);
    const left=reopened.scene.find("left");assert.ok(left!==undefined);
    assert.deepEqual(reopened.scene.getDrawLayerMasks(left),[ALL]);
    assert.deepEqual(capture(reopened),f.frames[0]);
    mark({entry,case:"active",gold:f.gold,allHighZero:true,fullRgbaEqualsIndependent:true,picks:true,
      authoredVisibilityBoundsIds:true,materialsGeometryRetained:true,glbActiveMeshes:true,
      jsonCanonicalOmission:true,jsonReopenDefaults:true,repeatedMask:true});
  });
  test(entry+": R71 owned masks and fail-closed owner arguments",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    e.scene.setDrawLayerMask(f.left,HIGH);
    const held=e.scene.getDrawLayerMasks(f.left);held[0]=0;
    assert.deepEqual(e.scene.getDrawLayerMasks(f.left),[HIGH]);
    e.scene.setMaterialAt(f.left,0,f.red).setMaterial(f.left,f.red);
    assert.deepEqual(e.scene.getDrawLayerMasks(f.left),[HIGH]);
    e.scene.setMesh(f.left,f.g,f.red);assert.deepEqual(e.scene.getDrawLayerMasks(f.left),[ALL]);
    e.scene.setDrawLayerMask(f.left,1);
    const stale=e.scene.addGroup("stale");e.scene.remove(stale);
    const before=state(e),nativeCalls=[0,0,0,0],original=RAW.map(n=>Raw.prototype[n]);
    try{
      for(let i=0;i<RAW.length;i++)Raw.prototype[RAW[i]]=function(...args){nativeCalls[i]++;return original[i].apply(this,args);};
      const invalid=[NaN,Infinity,-1,2**32,.5,"1",1n,null];
      for(const bad of invalid){
        assert.throws(()=>e.scene.setDrawLayerMask(f.left,bad));
        assert.throws(()=>e.scene.setActiveDrawLayerMask(bad));
        assert.deepEqual(state(e),before);
      }
      for(const bad of [NaN,-1,2**32,.5,"1"]){
        assert.throws(()=>e.scene.setDrawLayerMask(bad,1));assert.throws(()=>e.scene.getDrawLayerMasks(bad));
        assert.deepEqual(state(e),before);
      }
      assert.deepEqual(nativeCalls,[0,0,0,0]);
      assert.throws(()=>e.scene.setDrawLayerMask(stale,0));assert.throws(()=>e.scene.getDrawLayerMasks(stale));
      assert.throws(()=>e.scene.setDrawLayerMask(f.group,0));assert.deepEqual(e.scene.getDrawLayerMasks(f.group),[]);
      const dead=owner(t,Engine);dead.dispose();const prev=[...nativeCalls];
      assert.throws(()=>dead.scene.setDrawLayerMask(f.left,0),/disposed/i);
      assert.throws(()=>dead.scene.getDrawLayerMasks(f.left),/disposed/i);
      assert.throws(()=>dead.scene.setActiveDrawLayerMask(0),/disposed/i);
      assert.throws(()=>dead.scene.getActiveDrawLayerMask(),/disposed/i);
      assert.deepEqual(nativeCalls,prev);
    }finally{for(let i=0;i<RAW.length;i++)Raw.prototype[RAW[i]]=original[i];}
    assert.deepEqual(state(e),before);assert.equal(e.scene.getActiveDrawLayerMask(),ALL);
    assert.deepEqual(e.scene.getDrawLayerMasks(f.left),[1]);assert.deepEqual(e.scene.getDrawLayerMasks(f.right),[ALL]);
    assert.deepEqual(capture(e),f.b);
    mark({entry,case:"denials",gold:f.gold,ownedSnapshot:true,materialsPreserve:true,meshReplacementDefaults:true,
      invalidMasks:16,invalidIds:10,invalidJsRawCalls:0,staleGroupAtomic:true,disposedRawCalls:0,completeRgbaRetained:true});
  });
}
