// R83 test-first: choose an existing draw attachment's layer without splitting its node.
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

const API="setDrawLayerMaskAt",RAW="set_node_draw_layer_mask_at",W=96,H=72;
const ALL=0xffffffff,HIGH=0x80000000,RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const centers=[[24,54],[72,54],[24,18],[72,18]],active=[ALL,1,HIGH,2,0,0x80000003];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R83_PART_LAYER "+JSON.stringify(o));
const triangles=x=>[x-.25,-.25,0,x+.25,-.25,0,x,.25,0];
const ortho={eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32};
const color=i=>i%2===0?RED:GREEN;
function literal(bits){
  const b=Buffer.alloc(W*H*4);for(let i=3;i<b.length;i+=4)b[i]=255;
  centers.forEach(([cx,cy],i)=>{
    if(!(bits&(1<<i)))return;let n=0;
    for(let y=cy-6;y<cy+6;y++)for(let x=cx-6;x<cx+6;x++){
      const dx=2*x+1-2*cx,dy=2*y+1-2*cy;
      if(2*Math.abs(dx)<dy+12){b.set(color(i),(y*W+x)*4);n++;}
    }assert.equal(n,72);
  });return b;
}
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.setOrthographic(ortho);e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  return e;
}
function split(t,Engine,multi){
  const e=owner(t,Engine),g=[e.geometries.create({positions:triangles(-1)}),e.geometries.create({positions:triangles(1)})];
  const m=[e.materials.create({unlit:true,baseColor:[1,0,0,1]}),e.materials.create({unlit:true,baseColor:[0,1,0,1]})];
  const group=e.scene.addGroup("split");
  const ids=centers.map((_,i)=>!multi&&i!==0&&i!==3?null:e.scene.addMesh("split",g[i%2],m[i%2],{parent:group,position:[0,i<2?-.75:.75,0]}));
  return {e,ids};
}
function single(t,Engine){
  const e=owner(t,Engine),g=[e.geometries.create({positions:triangles(-1)}),e.geometries.create({positions:triangles(1)})];
  const m=[e.materials.create({unlit:true,baseColor:[1,0,0,1]}),e.materials.create({unlit:true,baseColor:[0,1,0,1]})];
  const group=e.scene.addGroup("group"),a=e.scene.addMesh("panel",g[0],m[0],{parent:group,position:[0,-.75,0]});
  const b=e.scene.addMesh("peer",g[1],m[1],{parent:group,position:[0,.75,0]});
  e.scene.setShadows(a,{cast:false,receive:true});
  return {e,group,a,b,g,m,multi:false};
}
const state=f=>{const camera=f.e.camera.getOrthographicBounds();assert.notEqual(camera,null,"orthographic snapshot required");return {ids:f.e.scene.ids(),nodes:[f.a,f.b].map(n=>f.e.scene.get(n)),masks:[f.a,f.b].map(n=>f.e.scene.getDrawLayerMasks(n)),group:f.e.scene.get(f.group),active:f.e.scene.getActiveDrawLayerMask(),telemetry:f.e.telemetry(),camera,bounds:[f.a,f.b].map(n=>f.e.scene.worldBounds(n))};};
const bitsFor=(masks,shown,hidden=false)=>masks.reduce((bits,v,i)=>bits|(!hidden&&(v&shown)!==0?1<<i:0),0);
function glbParts(e,name){
  const b=Buffer.from(e.exportGlb({camera:false}));
  assert.equal(b.toString("ascii",0,4),"glTF");assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);
  const n=b.readUInt32LE(12);assert.equal(b.toString("ascii",16,20),"JSON");
  const j=JSON.parse(b.toString("utf8",20,20+n));const at=20+n;
  const node=j.nodes?.find(x=>x.name===name);if(node?.mesh===undefined)return [];
  assert.equal(b.toString("ascii",at+4,at+8),"BIN\0");
  return j.meshes[node.mesh].primitives.map(p=>{
    const a=j.accessors[p.attributes.POSITION],v=j.bufferViews[a.bufferView];assert.equal(a.componentType,5126);assert.equal(a.type,"VEC3");assert.equal(a.count,3);
    const start=at+8+(v.byteOffset??0)+(a.byteOffset??0),stride=v.byteStride??12;
    const xs=Array.from({length:3},(_,i)=>b.readFloatLE(start+i*stride));
    const left=xs.every(x=>x<0),right=xs.every(x=>x>0);assert.notEqual(left,right);
    const m=j.materials[p.material];assert.ok(Object.hasOwn(m.extensions??{},"KHR_materials_unlit"));
    assert.deepEqual(m.pbrMetallicRoughness.baseColorFactor,left?[1,0,0,1]:[0,1,0,1]);return left;
  });
}
function observe(f,r,m,shown,hidden=false){
  const {e}=f;
  assert.deepEqual(e.scene.getDrawLayerMasks(f.a),f.multi?m.slice(0,2):[m[0]]);
  assert.deepEqual(e.scene.getDrawLayerMasks(f.b),f.multi?m.slice(2):[m[3]]);
  e.scene.setActiveDrawLayerMask(shown);e.scene.setVisible(f.group,!hidden);
  // Imported model group and direct singleton group both retain locally visible children.
  assert.equal(e.scene.isVisible(f.a),true);assert.equal(e.scene.isVisible(f.b),true);
  const bits=bitsFor(m,shown,hidden);
  r.ids.forEach((id,i)=>{if(id!==null)r.e.scene.setVisible(id,(bits&(1<<i))!==0);});
  const image=Buffer.from(e.renderCpu()),reference=Buffer.from(r.e.renderCpu());
  assert.equal(image.length,W*H*4);assert.deepEqual(image,reference);assert.deepEqual(image,literal(bits));
  centers.forEach(([x,y],i)=>{
    const on=(bits&(1<<i))!==0;
    assert.deepEqual([...image.subarray((y*W+x)*4,(y*W+x)*4+4)],on?color(i):BLACK);
    const hit=e.pickPixel(x,y),rh=r.e.pickPixel(x,y);
    assert.equal(hit?.nodeId??null,on?(i<2?f.a:f.b):null);
    assert.equal(rh?.nodeId??null,on?r.ids[i]:null);
    if(on)assert.equal(hit?.primitive.kind,"triangle");
  });
  const want=(i)=>[0,1].filter(k=>bits&(1<<(i+k))).map(k=>k===0);
  assert.deepEqual(glbParts(e,"panel"),want(0));assert.deepEqual(glbParts(e,"peer"),want(2));
  return {active:shown,bits,sha256:sha(image)};
}
function controlSingle(t,Engine){
  const f=single(t,Engine),r=split(t,Engine,false),{e}=f;
  assert.deepEqual(e.scene.getDrawLayerMasks(f.a),[ALL]);
  e.scene.setDrawLayerMask(f.a,1);e.scene.setDrawLayerMask(f.b,2);
  const rows=active.map(v=>observe(f,r,[1,0,0,2],v));assert.deepEqual(rows.map(x=>x.bits),[9,1,0,8,0,9]);
  // Active mask remains nonzero, authored visibility unchanged, snapshots owned.
  const m=e.scene.getDrawLayerMasks(f.a);m[0]=HIGH;assert.deepEqual(e.scene.getDrawLayerMasks(f.a),[1]);
  return {f,r,gold:{bytes:W*H*4,rows}};
}
function requireApi(f,Raw,entry,which,gold){
  const {e}=f,types=[typeof e.scene[API],typeof Raw.prototype[RAW]];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,["undefined","undefined"]);
  const before=state(f);assert.throws(()=>e.scene[API](f.a,0,1),TypeError);assert.deepEqual(state(f),before);
  assert.deepEqual(Buffer.from(e.renderCpu()),literal(gold.rows.at(-1).bits));
  mark({entry,case:which+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});
  assert.fail("R83_PART_LAYER_REQUIRED");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R83 existing singleton whole-mask and exact pixels",t=>{
    const {gold}=controlSingle(t,Engine);
    mark({entry,case:"single-control",gold,wholeMask:true,ownedMasks:true,completeRgba:true,analytic:true,picks:true,glbParts:true});
  });
  test(entry+": R83 indexed single mask exact high zero and no-op",t=>{
    const {f,r,gold}=controlSingle(t,Engine),{e}=f;requireApi(f,Raw,entry,"single-indexed",gold);
    const before=state(f);assert.equal(e.scene[API](f.a,0,1),e.scene);assert.deepEqual(state(f),before);
    const stamp=e.telemetry();assert.equal(e.scene[API](f.a,0,HIGH),e.scene);
    assert.deepEqual(e.telemetry(),stamp);assert.deepEqual(e.scene.getDrawLayerMasks(f.a),[HIGH]);assert.deepEqual(e.scene.getDrawLayerMasks(f.b),[2]);
    assert.deepEqual(e.scene.get(f.a),before.nodes[0]);assert.deepEqual(e.scene.get(f.b),before.nodes[1]);assert.deepEqual(e.scene.ids(),before.ids);
    const rows=active.map(v=>observe(f,r,[HIGH,0,0,2],v));assert.deepEqual(rows.map(x=>x.bits),[9,0,1,8,0,9]);
    e.scene[API](f.a,0,0);const zero=observe(f,r,[0,0,0,2],ALL);assert.equal(zero.bits,8);
    e.scene[API](f.a,0,HIGH);assert.equal(observe(f,r,[HIGH,0,0,2],ALL,true).bits,0);
    assert.equal(observe(f,r,[HIGH,0,0,2],ALL,false).bits,9);
    e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],near:.25,far:32});
    const json=e.exportSceneJson(),stamp2=e.telemetry();
    e.scene[API](f.a,0,0);assert.equal(e.exportSceneJson(),json);assert.deepEqual(e.telemetry(),stamp2);
    mark({entry,case:"single-indexed",gold,rows,zero,wholeOtherPart:true,ownedAndSameNoop:true,completeRgba:true,analytic:true,picks:true,glbParts:true,jsonOmitted:true,hiddenAncestor:true,noRender:true});
  });
  test(entry+": R83 strict primitive stale part and disposed denials",t=>{
    const {f,gold}=controlSingle(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials",gold);
    const stale=e.scene.addGroup("retired");e.scene.remove(stale);
    const before=state(f);let calls=0,coercions=0;
    const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
    const invalid=[-1,0.5,NaN,Infinity,2**32,"0",true,0n,{},hostile];
    const original=Raw.prototype[RAW];
    try{
      Raw.prototype[RAW]=()=>{calls++;throw Error("unexpected raw call");};
      for(const bad of invalid){
        assert.throws(()=>e.scene[API](bad,0,1),TypeError);
        assert.throws(()=>e.scene[API](f.a,bad,1),TypeError);
        assert.throws(()=>e.scene[API](f.a,0,bad),TypeError);
      }
      assert.equal(calls,0);assert.equal(coercions,0);assert.deepEqual(state(f),before);
    }finally{Raw.prototype[RAW]=original;}
    for(const [id,part] of [[stale,0],[ALL,0],[f.group,0],[f.a,1],[f.a,ALL]]){
      assert.throws(()=>e.scene[API](id,part,0));assert.deepEqual(state(f),before);
    }
    assert.deepEqual(Buffer.from(e.renderCpu()),literal(gold.rows.at(-1).bits));
    const dead=new Engine(8,8),scene=dead.scene;dead.dispose();
    try{Raw.prototype[RAW]=()=>{calls++;throw Error("unexpected disposed raw call");};assert.throws(()=>scene[API](0,0,1),/disposed/i);assert.equal(calls,0);}
    finally{Raw.prototype[RAW]=original;}
    mark({entry,case:"denials",gold,invalidJs:30,coercions:0,invalidJsRawCalls:0,invalidNative:5,disposedRawCalls:0,atomic:true,completeRgba:true});
  });
}

function documentFor(){
  const arrays=[triangles(-1),triangles(1)],parts=arrays.map(values=>{
    const b=Buffer.alloc(values.length*4);values.forEach((v,i)=>b.writeFloatLE(v,i*4));return b;
  });
  const bin=Buffer.concat(parts),accessors=arrays.map((values,i)=>{
    const ax=[0,1,2].map(axis=>values.filter((_,k)=>k%3===axis));
    return {bufferView:i,componentType:5126,count:3,type:"VEC3",min:ax.map(v=>Math.min(...v)),max:ax.map(v=>Math.max(...v))};
  });
  return {asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
    buffers:[{byteLength:bin.length,uri:"data:application/octet-stream;base64,"+bin.toString("base64")}],
    bufferViews:parts.map((b,i)=>({buffer:0,byteOffset:i*parts[0].length,byteLength:b.length})),accessors,
    materials:[RED,GREEN].map((c,i)=>({name:["Red","Green"][i],pbrMetallicRoughness:{baseColorFactor:c.map(v=>v/255)},extensions:{KHR_materials_unlit:{}}})),
    meshes:[{primitives:[{attributes:{POSITION:0},material:0},{attributes:{POSITION:1},material:1}]}],
    nodes:[{name:"panel",mesh:0,translation:[0,-.75,0]},{name:"peer",mesh:0,translation:[0,.75,0]}],scenes:[{nodes:[0,1]}],scene:0};
}
async function controlMulti(t){
  const e=owner(t,Asset),model=await e.models.loadGltf(documentFor(),()=>{throw Error("unexpected external dependency");});
  const a=model.find("panel"),b=model.find("peer"),group=model.root;
  assert.ok(Number.isInteger(a)&&Number.isInteger(b)&&a!==b&&a!==group&&b!==group);
  const g=e.scene.getGeometries(a),m=e.scene.getMaterials(a);
  assert.equal(g.length,2);assert.equal(m.length,2);assert.notEqual(g[0],g[1]);assert.notEqual(m[0],m[1]);
  assert.deepEqual(e.scene.getGeometries(b),g);assert.deepEqual(e.scene.getMaterials(b),m);
  const f={e,a,b,group,g,m,multi:true},r=split(t,Asset,true);
  e.scene.setDrawLayerMask(a,1);e.scene.setDrawLayerMask(b,2);
  const rows=active.map(v=>observe(f,r,[1,1,2,2],v));assert.deepEqual(rows.map(x=>x.bits),[15,3,0,12,0,15]);
  return {f,r,gold:{bytes:W*H*4,rows}};
}
test("GPU-capable CPU: R83 multipart existing whole-mask and shared resource reference",async t=>{
  const {f,gold}=await controlMulti(t);
  const owned=f.e.scene.getDrawLayerMasks(f.a);owned[1]=HIGH;
  assert.deepEqual(f.e.scene.getDrawLayerMasks(f.a),[1,1]);
  mark({entry:"GPU-capable CPU",case:"multi-control",gold,wholeBothParts:true,ownedMasks:true,sharedResourceIds:true,completeRgba:true,analytic:true,picks:true,glbParts:true});
});
test("GPU-capable CPU: R83 multipart selected layer without splitting authored node",async t=>{
  const entry="GPU-capable CPU",{f,r,gold}=await controlMulti(t),{e}=f;requireApi(f,AssetRaw,entry,"multi-indexed",gold);
  const before=state(f);assert.equal(e.scene[API](f.a,0,1),e.scene);assert.deepEqual(state(f),before);
  const stamp=e.telemetry();assert.equal(e.scene[API](f.a,1,HIGH),e.scene);
  assert.deepEqual(e.telemetry(),stamp);assert.deepEqual(e.scene.getDrawLayerMasks(f.a),[1,HIGH]);assert.deepEqual(e.scene.getDrawLayerMasks(f.b),[2,2]);
  assert.deepEqual(e.scene.get(f.a),before.nodes[0]);assert.deepEqual(e.scene.get(f.b),before.nodes[1]);assert.deepEqual(e.scene.ids(),before.ids);
  assert.deepEqual(e.scene.getGeometries(f.a),f.g);assert.deepEqual(e.scene.getGeometries(f.b),f.g);
  assert.deepEqual(e.scene.getMaterials(f.a),f.m);assert.deepEqual(e.scene.getMaterials(f.b),f.m);
  const rows=active.map(v=>observe(f,r,[1,HIGH,2,2],v));assert.deepEqual(rows.map(x=>x.bits),[15,1,2,12,0,15]);
  e.scene[API](f.a,1,0);const zero=observe(f,r,[1,0,2,2],ALL);assert.equal(zero.bits,13);
  e.scene[API](f.a,1,HIGH);assert.equal(observe(f,r,[1,HIGH,2,2],ALL,true).bits,0);
  assert.equal(observe(f,r,[1,HIGH,2,2],ALL,false).bits,15);
  e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],near:.25,far:32});
  const json=e.exportSceneJson(),stamp2=e.telemetry();e.scene[API](f.a,1,0);
  assert.equal(e.exportSceneJson(),json);assert.deepEqual(e.telemetry(),stamp2);
  assert.deepEqual(e.scene.getDrawLayerMasks(f.a),[1,0]);assert.deepEqual(e.scene.getDrawLayerMasks(f.b),[2,2]);
  mark({entry,case:"multi-indexed",gold,rows,zero,stablePartAndSibling:true,sharedResourceIds:true,sameNoop:true,completeRgba:true,analytic:true,picks:true,glbParts:true,jsonOmitted:true,hiddenAncestor:true,noRender:true});
});
