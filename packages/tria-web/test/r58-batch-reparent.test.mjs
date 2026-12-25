// R58: native atomic world-preserving reparent, not an SDK loop or undo stack.
// Actual prior/new WASM CPU routes, independently authored geometry and hierarchy.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const W=96,H=80,EYE=4,FOV=.9;
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const TRI=[-.24,-.24,0,.24,-.24,0,0,.28,0];
const METHOD="reparentManyPreservingWorld",RAW="reparent_many_preserving_world";
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R58_ATOMIC_REPARENT "+JSON.stringify(row));
const near=(a,b)=>{assert.equal(a.length,b.length);a.forEach((x,i)=>assert.ok(Math.abs(x-b[i])<=2e-5*Math.max(1,Math.abs(x),Math.abs(b[i])),String(a)+" vs "+String(b)));};
const pos=m=>m.slice(12,15);
const xy=(x,y)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  return e;
}
function palette(e){
  return {g:e.geometries.create({positions:TRI}),
    red:e.materials.create({unlit:true,baseColor:[1,0,0]}),
    green:e.materials.create({unlit:true,baseColor:[0,1,0]})};
}
function draw(e,probes){
  const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,W*H*4);
  for(const [x,y,id,color] of probes){
    const [px,py]=xy(x,y),at=4*(py*W+px);
    assert.deepEqual([...rgba.subarray(at,at+4)],color);
    const hit=e.pickPixel(px,py);
    if(id===null)assert.equal(hit,null);
    else{assert.equal(hit?.nodeId,id);assert.equal(hit?.primitive.kind,"triangle");}
  }
  assert.deepEqual([...rgba.subarray(0,4)],BLACK);assert.equal(e.pickPixel(0,0),null);
  return rgba;
}
function snapshot(e){
  const s=e.scene,ids=s.ids();
  return {scene:e.exportSceneJson(),ids,roots:s.children(),nodes:ids.map(id=>s.get(id)),telemetry:e.telemetry()};
}
function shearFixture(t,Engine){
  const e=owner(t,Engine),s=e.scene,p=palette(e);
  const dest=s.addGroup("destination",{position:[.25,-.25,0],scale:[2,1,1]});
  const existing=s.addGroup("existing",{parent:dest});
  const good=s.addGroup("good",{position:[-.75,.25,0],scale:[2,1,1]});
  const goodMesh=s.addMesh("good mesh",p.g,p.red,{parent:good});
  const bad=s.addGroup("bad",{position:[.75,.25,0],euler:[0,0,Math.PI/4]});
  const badMesh=s.addMesh("bad mesh",p.g,p.green,{parent:bad});
  const probes=[[-.75,.25,goodMesh,RED],[.75,.25,badMesh,GREEN],[0,0,null,BLACK]];
  const m=s.worldMatrix(bad);
  // Known inverse destination diagonal in f64, not a native decomposition.
  const x=[m[0]/2,m[1],m[2]],y=[m[4]/2,m[5],m[6]];
  const dot=x.reduce((sum,v,i)=>sum+v*y[i],0)/(Math.hypot(...x)*Math.hypot(...y));
  assert.ok(Math.abs(dot-.6)<2e-6,String(dot));
  near(pos(s.worldMatrix(good)),[-.75,.25,0]);near(pos(s.worldMatrix(bad)),[.75,.25,0]);
  return {e,s,p,dest,existing,good,goodMesh,bad,badMesh,probes,dot};
}
function ordinaryFixture(t,Engine){
  const e=owner(t,Engine),s=e.scene,p=palette(e);
  const p1=s.addGroup("source 1",{position:[-.5,0,0]});
  const p2=s.addGroup("source 2",{position:[.5,0,0]});
  const a=s.addGroup("A",{parent:p1,position:[-.25,.5,0]});
  const tail1=s.addGroup("source tail",{parent:p1});
  const aMesh=s.addMesh("red",p.g,p.red,{parent:a,position:[0,-.125,0]});
  const b=s.addGroup("B",{parent:p2,position:[.25,-.5,0]});
  const tail2=s.addGroup("source tail",{parent:p2});
  const bMesh=s.addMesh("green",p.g,p.green,{parent:b,position:[0,.125,0]});
  const dest=s.addGroup("destination",{position:[.5,-.25,0],scale:2});
  const first=s.addGroup("existing first",{parent:dest});
  const noop=s.addGroup("hidden singular no-op",{parent:dest,position:[-.125,.5,0],scale:[-1,0,1],visible:false});
  const last=s.addGroup("existing last",{parent:dest});
  const probes=[[-.75,.375,aMesh,RED],[.75,-.375,bMesh,GREEN],[0,0,null,BLACK]];
  // Separate reference: direct authored world positions, no reparent operation.
  const ref=owner(t,Engine),rp=palette(ref);
  const ar=ref.scene.addMesh("red",rp.g,rp.red,{position:[-.75,.375,0]});
  const br=ref.scene.addMesh("green",rp.g,rp.green,{position:[.75,-.375,0]});
  const reference=draw(ref,[[-.75,.375,ar,RED],[.75,-.375,br,GREEN],[0,0,null,BLACK]]);
  const original=draw(e,probes);
  assert.deepEqual(original,reference);
  near(pos(s.worldMatrix(a)),[-.75,.5,0]);near(pos(s.worldMatrix(b)),[.75,-.5,0]);
  near(pos(s.worldMatrix(aMesh)),[-.75,.375,0]);near(pos(s.worldMatrix(bMesh)),[.75,-.375,0]);
  return {e,s,p,p1,p2,a,aMesh,b,bMesh,tail1,tail2,dest,first,noop,last,probes,reference,original};
}
function missingTarget(entry,kind,e,Raw,ids,parent,prior){
  const s=e.scene;
  if(typeof s[METHOD]==="undefined"){
    assert.equal(typeof Raw.prototype[RAW],"undefined");
    const before=snapshot(e);
    assert.throws(()=>s[METHOD](ids,parent),/is not a function/);
    assert.deepEqual(snapshot(e),before);
    mark({entry,case:kind+"-absent",prior,publicType:typeof s[METHOD],rawType:typeof Raw.prototype[RAW],unchanged:true});
    assert.equal(typeof s[METHOD],"function","R58_REPARENT_REQUIRED: missing additive atomic Web reparent");
  }
  assert.equal(typeof s[METHOD],"function");
  assert.equal(typeof Raw.prototype[RAW],"function");
}
function reject(f,ids,parent,message){
  const before=snapshot(f.e);
  assert.throws(()=>f.s[METHOD](ids,parent),message);
  assert.deepEqual(snapshot(f.e),before);
}
function rawGroup(raw,name,position=[0,0,0],scale=[1,1,1],parent=undefined){
  return raw.add_node(name,parent,undefined,undefined,new Float32Array([...position,0,0,0,1,...scale]),true);
}
function rawState(raw,ids){
  return {scene:raw.export_scene_json(),telemetry:raw.telemetry_json(),roots:[...raw.node_children(undefined)],
    nodes:ids.map(id=>({id,parent:raw.node_parent(id),children:[...raw.node_children(id)],local:[...raw.node_values(id)],world:[...raw.node_world(id)]}))};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R58 independent legacy sequence control, real prior pixels and shear",t=>{
    const results=[];
    for(const reverse of [false,true]){
      const f=shearFixture(t,Engine),beforeImage=draw(f.e,f.probes),before=snapshot(f.e);
      const worlds=[f.good,f.goodMesh,f.bad,f.badMesh].map(id=>f.s.worldMatrix(id));
      const sequence=reverse?[f.bad,f.good]:[f.good,f.bad];
      assert.throws(()=>{for(const id of sequence)f.s.setParent(id,f.dest,true);},/invalid.*transform|transform.*invalid/i);
      assert.equal(f.s.getParent(f.bad),null);
      assert.equal(f.s.getParent(f.badMesh),f.bad);
      assert.deepEqual(f.s.children(f.dest),reverse?[f.existing]:[f.existing,f.good]);
      assert.equal(f.s.getParent(f.good),reverse?null:f.dest);
      if(reverse)assert.deepEqual(snapshot(f.e),before);
      else assert.notDeepEqual(snapshot(f.e),before);
      [f.good,f.goodMesh,f.bad,f.badMesh].forEach((id,i)=>near(f.s.worldMatrix(id),worlds[i]));
      const afterImage=draw(f.e,f.probes);assert.deepEqual(afterImage,beforeImage);
      results.push({reverse,partial:!reverse,normalizedShear:Number(f.dot.toFixed(6)),rgba:hash(beforeImage),worldAndPixelsStable:true});
    }
    mark({entry,case:"legacy-control",results});
  });
  test(entry+": R58 valid batch authoring, exact order, stable resources and promotion",t=>{
    const f=ordinaryFixture(t,Engine),{s,e}=f,prior=hash(f.original);
    missingTarget(entry,"valid",e,Raw,[f.b,f.noop,f.a],f.dest,prior);
    const roots=s.children(),ids=s.ids().slice().sort((a,b)=>a-b);
    const descendants=[f.aMesh,f.bMesh,f.noop,f.tail1,f.tail2,f.first,f.last].map(id=>s.get(id));
    const world=[f.a,f.b].map(id=>s.worldMatrix(id)),telemetry=e.telemetry();
    assert.equal(s[METHOD](Object.freeze([f.b,f.noop,f.a]),f.dest),s);
    assert.deepEqual(s.children(),roots);
    assert.deepEqual(s.ids().slice().sort((a,b)=>a-b),ids);
    assert.deepEqual(s.children(f.p1),[f.tail1]);assert.deepEqual(s.children(f.p2),[f.tail2]);
    assert.deepEqual(s.children(f.dest),[f.first,f.noop,f.last,f.b,f.a]);
    assert.equal(s.getParent(f.a),f.dest);assert.equal(s.getParent(f.b),f.dest);
    near(s.getTransform(f.a).position,[-.625,.375,0]);near(s.getTransform(f.a).scale,[.5,.5,.5]);
    near(s.getTransform(f.b).position,[.125,-.125,0]);near(s.getTransform(f.b).scale,[.5,.5,.5]);
    [f.a,f.b].forEach((id,i)=>near(s.worldMatrix(id),world[i]));
    [f.aMesh,f.bMesh,f.noop,f.tail1,f.tail2,f.first,f.last].forEach((id,i)=>assert.deepEqual(s.get(id),descendants[i]));
    assert.equal(e.telemetry().frame_count,telemetry.frame_count);
    assert.equal(e.telemetry().nodes,telemetry.nodes);
    const grouped=draw(e,f.probes);assert.deepEqual(grouped,f.reference);
    assert.throws(()=>e.geometries.remove(f.p.g),/still used/);
    assert.throws(()=>e.materials.remove(f.p.red),/still used/);
    const noopBefore=snapshot(e);assert.equal(s[METHOD]([f.noop,f.a,f.b],f.dest),s);assert.deepEqual(snapshot(e),noopBefore);
    assert.equal(s[METHOD](new Uint32Array([f.a,f.b]),null),s);
    assert.deepEqual(s.children(),[...roots,f.a,f.b]);
    assert.deepEqual(s.children(f.dest),[f.first,f.noop,f.last]);
    assert.equal(s.getParent(f.a),null);assert.equal(s.getParent(f.b),null);
    [f.a,f.b].forEach((id,i)=>near(s.worldMatrix(id),world[i]));
    [f.aMesh,f.bMesh,f.noop,f.tail1,f.tail2,f.first,f.last].forEach((id,i)=>assert.deepEqual(s.get(id),descendants[i]));
    const promoted=draw(e,f.probes);assert.deepEqual(promoted,f.reference);
    mark({entry,case:"valid",prior,grouped:hash(grouped),promoted:hash(promoted),stableIds:ids.length,callerOrder:true,noOpExact:true,sharedResources:true});
  });
  test(entry+": R58 full atomic rejection in both shear orders plus stale and graph controls",t=>{
    const f=shearFixture(t,Engine),{s,e}=f,original=draw(e,f.probes),prior=hash(original);
    missingTarget(entry,"atomic",e,Raw,[f.good,f.bad],f.dest,prior);
    const stale=s.addGroup("retire");s.remove(stale);
    const singular=s.addGroup("singular destination",{scale:[0,1,1],visible:false});
    const absent=0xffffffff;
    const checks=[
      [[f.good,f.bad],f.dest,/invalid.*transform|transform.*invalid/i],
      [[f.bad,f.good],f.dest,/invalid.*transform|transform.*invalid/i],
      [[f.good,f.good],f.dest,/duplicate/i],
      [[f.good,f.goodMesh],f.dest,/descendant|overlap/i],
      [[f.good],f.goodMesh,/cycle|itself or one of its descendants/i],
      [[f.good,stale],f.dest,/no such object|missing/i],
      [[f.good,absent],f.dest,/no such object|missing/i],
      [[f.good],stale,/no such object|missing/i],
      [[f.good],singular,/invalid.*transform|transform.*invalid/i],
    ];
    for(const [ids,parent,why] of checks)reject(f,ids,parent,why);
    const untouched=snapshot(e);assert.equal(s[METHOD]([],stale),s);assert.deepEqual(snapshot(e),untouched);
    assert.deepEqual(s.children(f.dest),[f.existing]);
    assert.equal(s.getParent(f.good),null);assert.equal(s.getParent(f.bad),null);
    const after=draw(e,f.probes);assert.deepEqual(after,original);
    mark({entry,case:"atomic",prior,after:hash(after),failed:checks.length,emptyNoOp:true,unchanged:true,normalizedShear:Number(f.dot.toFixed(6))});
  });
  test(entry+": R58 public preconversion and disposed guards, real typed raw batch",t=>{
    const f=ordinaryFixture(t,Engine),{s,e}=f,prior=hash(f.original);
    missingTarget(entry,"raw",e,Raw,[f.a,f.b],f.dest,prior);
    const before=snapshot(e),saved=Raw.prototype[RAW];
    let deniedRaw=0,healthyRaw=0;
    Raw.prototype[RAW]=function(){deniedRaw++;throw new Error("R58 unexpected raw call");};
    try{
      const invalid=[[f.a,2**32+f.b],[f.a,-1],[f.a,.5],[f.a,NaN],[f.a,Infinity],[f.a,"0"],[f.a,,f.b],
        new Uint16Array([f.a]),new Float32Array([f.a]),{0:f.a,length:1},null];
      for(const ids of invalid)assert.throws(()=>s[METHOD](ids,f.dest),/id|array|selection|integer/i);
      for(const parent of [-1,.5,NaN,Infinity,2**32,"0",undefined])assert.throws(()=>s[METHOD]([f.a],parent),/parent|id|integer/i);
      const dying=new Engine(8,8),ds=dying.scene,id=ds.addGroup("disposed");
      const getter=[id];Object.defineProperty(getter,0,{get(){dying.dispose();return id;}});
      assert.throws(()=>ds[METHOD](getter,null),/disposed/i);
      assert.throws(()=>ds[METHOD]([],null),/disposed/i);
      assert.equal(deniedRaw,0);assert.deepEqual(snapshot(e),before);
    }finally{Raw.prototype[RAW]=saved;}
    const typed=runInNewContext("new Uint32Array([99,a,b,98]).subarray(1,3)",{a:f.a,b:f.b});
    Object.defineProperty(typed,"length",{value:1});
    Raw.prototype[RAW]=function(ids,parent){
      healthyRaw++;assert.equal(ids.length,2);assert.deepEqual([...ids],[f.a,f.b]);assert.equal(parent,f.dest);
      return saved.call(this,ids,parent);
    };
    try{assert.equal(s[METHOD](typed,f.dest),s);}finally{Raw.prototype[RAW]=saved;}
    assert.equal(healthyRaw,1);assert.deepEqual(s.children(f.dest),[f.first,f.noop,f.last,f.a,f.b]);
    assert.deepEqual(draw(e,f.probes),f.reference);
    // Independent actual raw owner: two valid roots, one previously existing child.
    const raw=new Raw(16,16);t.after(()=>raw.free());
    const d=rawGroup(raw,"dest",[.5,-.25,0],[2,2,2]);
    const existing=rawGroup(raw,"existing",[0,0,0],[1,1,1],d);
    const a=rawGroup(raw,"a",[-.75,.5,0]),b=rawGroup(raw,"b",[.75,-.5,0]);
    const ids=[d,existing,a,b],beforeRaw=rawState(raw,ids);
    assert.throws(()=>raw[RAW](new Uint32Array([a,0xffffffff]),d),/no such object|missing/i);
    assert.deepEqual(rawState(raw,ids),beforeRaw);
    assert.throws(()=>raw[RAW](new Uint32Array([a,a]),d),/duplicate/i);
    assert.deepEqual(rawState(raw,ids),beforeRaw);
    raw[RAW](new Uint32Array(),0xffffffff);assert.deepEqual(rawState(raw,ids),beforeRaw);
    raw[RAW](new Uint32Array([b,a]),d);
    assert.deepEqual([...raw.node_children(d)],[existing,b,a]);
    assert.equal(raw.node_parent(a),d);assert.equal(raw.node_parent(b),d);
    near([...raw.node_world(a)],beforeRaw.nodes[2].world);near([...raw.node_world(b)],beforeRaw.nodes[3].world);
    raw[RAW](new Uint32Array([a,b]),undefined);
    assert.deepEqual([...raw.node_children(undefined)],[d,a,b]);
    assert.deepEqual([...raw.node_children(d)],[existing]);
    near([...raw.node_world(a)],beforeRaw.nodes[2].world);near([...raw.node_world(b)],beforeRaw.nodes[3].world);
    mark({entry,case:"raw",prior,deniedRaw,healthyRaw,invalidLists:11,invalidParents:7,actualCrossRealm:true,rawAtomic:true,rawPromotion:true});
  });
}
