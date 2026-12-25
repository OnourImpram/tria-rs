// R41 test-first: the advertised Geometries.edges() capability, not a claim
// that an earlier working feature regressed. Actual CPU renders of both
// module entries; no GPU adapter, network, imported asset or stale raw pointer.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "@tria-rs/web";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "@tria-rs/web/gpu";

before(() => {
  initBase(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  initAssets(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
});
const W=64,H=64, RED=[255,0,0,255], BLACK=[0,0,0,255];
const P=[-1,-1,0, 1,-1,0, 1,1,0, -1,1,0], I=[0,1,2,0,2,3];
const QUAD={positions:P,indices:I};
const bounds=(min,max)=>({min,max,center:min.map((v,i)=>(v+max[i])/2),size:min.map((v,i)=>max[i]-v)});
const BOX=bounds([-1,-1,0],[1,1,0]), MOVED=bounds([7,-1,0],[9,1,0]);
const SAMPLE=[[32,45],[45,32],[32,18],[18,32],[32,32],[0,0]];
const hash=data=>createHash("sha256").update(data).digest("hex");
const info=(vertices,indices,b=BOX)=>({vertices,indices,bounds:b});
const outline=(diagonal=false)=>({topology:"lines",positions:[0,1,1,2,2,3,3,0,...(diagonal?[0,2]:[])].flatMap(i=>P.slice(i*3,i*3+3))});

function make(Engine,t) {
  const e=new Engine(W,H);
  t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:Math.PI/3,near:.1,far:100});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  return e;
}
function material(e) {
  return e.materials.create({baseColor:[1,0,0,1],unlit:true,line:{width:4,units:"pixels"}});
}
function marker(e,options=outline()) {
  const geometry=e.geometries.create(options), mat=material(e), node=e.scene.addMesh("outline",geometry,mat);
  return {geometry,mat,node};
}
function at(bytes,x,y){return [...bytes.subarray(4*(y*W+x),4*(y*W+x+1))];}
function state(e){return {scene:hash(e.exportSceneJson()),telemetry:hash(JSON.stringify(e.telemetry())),frame:e.telemetry().frame_count,nodes:e.scene.ids().sort((a,b)=>a-b)};}
function capture(e,node){
  const before=state(e), hits=SAMPLE.map(([x,y])=>e.pickPixel(x,y)),
    picks=hits.map(h=>h?{nodeId:h.nodeId,kind:h.primitive.kind}:null);
  assert.deepEqual(state(e),before,"picking does not change scene or draw a frame");
  const rgba=Uint8Array.from(e.renderCpu()),after=state(e);
  assert.equal(after.frame,before.frame+1);assert.equal(after.scene,before.scene);
  assert.deepEqual(after.nodes,before.nodes);assert.equal(rgba.length,W*H*4);
  let red=0,black=0;
  for(let i=0;i<rgba.length;i+=4){
    assert.equal(rgba[i+3],255);
    red+=Number(rgba[i]===255&&rgba[i+1]===0&&rgba[i+2]===0);
    black+=Number(rgba[i]===0&&rgba[i+1]===0&&rgba[i+2]===0);
  }
  return {node,before,after,picks,samples:SAMPLE.map(([x,y])=>at(rgba,x,y)),
    red,black,bytes:rgba.byteLength,sha256:hash(rgba),rgba:Buffer.from(rgba).toString("base64")};
}
function requireOutline(v){
  const hit={nodeId:v.node,kind:"flatTriangle"};
  assert.deepEqual(v.picks,[hit,hit,hit,hit,null,null]);
  assert.deepEqual(v.samples,[RED,RED,RED,RED,BLACK,BLACK]);
  assert.ok(v.red>100&&v.black>100,"nonempty visible border with interior/background");
}
function sameImage(a,b){
  assert.equal(a.rgba,b.rgba,"exact full CPU RGBA against the independent manual outline");
  assert.equal(a.sha256,b.sha256);
  assert.deepEqual(a.picks.map(h=>h?.kind??null),b.picks.map(h=>h?.kind??null));
  assert.deepEqual(a.samples,b.samples);
}
function errorOf(fn,pattern){
  let error;
  try{fn();}catch(e){error=e;}
  assert.ok(error instanceof Error&&pattern.test(error.message),`expected ${pattern}: ${error}`);
  return {name:error.name,message:error.message};
}
function witness(row){console.log("R41_GEOMETRY_EDGES_WITNESS "+JSON.stringify(row));}

for(const [entry,Engine] of [["base",BaseEngine],["asset-module",AssetEngine]]){
  test(`R41 ${entry}: manual outline and independent filled/diagonal controls`,t=>{
    const e=make(Engine,t), m=marker(e);
    assert.deepEqual(e.geometries.info(m.geometry),info(8,8));
    // This analytic screen mapping is independent of any new edges method:
    // y=H/2+H/(2*4*tan(pi/6))=45.856..., border sample (32,45).
    const screen=e.camera.toScreen([0,-1,0]);
    assert.ok(screen?.visible&&Math.abs(screen.x-32)<1e-4&&Math.abs(screen.y-(32+8*Math.sqrt(3)))<1e-4);
    const manual=capture(e,m.node);requireOutline(manual);
    const occupied=errorOf(()=>e.geometries.remove(m.geometry),/geometry \d+ is still used by 1 node/);
    // Independent fresh engine with the authored diagonal.
    const diagonalEngine=make(Engine,t), diagonalNode=marker(diagonalEngine,outline(true));
    assert.deepEqual(diagonalEngine.geometries.info(diagonalNode.geometry),info(10,10));
    const diagonal=capture(diagonalEngine,diagonalNode.node);
    assert.deepEqual(diagonal.samples.slice(4),[RED,BLACK]);
    assert.deepEqual(diagonal.picks[4],{nodeId:diagonalNode.node,kind:"flatTriangle"});
    assert.notEqual(diagonal.sha256,manual.sha256);assert.ok(diagonal.red>manual.red);
    const filledEngine=make(Engine,t), filledNode=marker(filledEngine,QUAD);
    assert.deepEqual(filledEngine.geometries.info(filledNode.geometry),info(4,6));
    const filled=capture(filledEngine,filledNode.node);
    assert.deepEqual(filled.samples.slice(4),[RED,BLACK]);
    assert.deepEqual(filled.picks[4],{nodeId:filledNode.node,kind:"triangle"});
    assert.notEqual(filled.sha256,manual.sha256);assert.ok(filled.red>diagonal.red);
    const infos=[e.geometries.info(m.geometry),diagonalEngine.geometries.info(diagonalNode.geometry),filledEngine.geometries.info(filledNode.geometry)];
    assert.equal(e.scene.remove(m.node),1);e.geometries.remove(m.geometry);
    const retired=errorOf(()=>e.geometries.info(m.geometry),/geometryId.*no such object/);
    const next=e.geometries.create(outline());assert.equal(next,m.geometry+1);
    witness({entry,case:"manual",manual,diagonal,filled,screen,infos,occupied,retired,ids:[m.geometry,next]});
  });

  test(`R41 ${entry}: advertised edges returns independent local triangle snapshot`,t=>{
    const e=make(Engine,t),g=e.geometries,m=marker(e),source=g.create(QUAD);
    // A bound source is translated wholly offscreen. The derived mesh must
    // use its stored local positions, not node/world/posed geometry.
    const sourceNode=e.scene.addMesh("translated source",source,m.mat,{position:[20,0,0]});
    const sourceInfo=g.info(source),sourceWorld=e.scene.worldBounds(sourceNode);
    assert.deepEqual(sourceInfo,info(4,6));
    assert.deepEqual(sourceWorld,bounds([19,-1,0],[21,1,0]));
    const before=capture(e,m.node);requireOutline(before);
    const method=typeof g.edges;
    if(method==="undefined"){
      // Actual ordinary method call, only after the existing public controls
      // rendered/picked real geometry. This is deliberate additive absence,
      // not a generic failure, fake geometry or attempted stale pointer.
      const old=state(e),failure=errorOf(()=>g.edges(source),/^g\.edges is not a function$/);
      assert.equal(failure.name,"TypeError");assert.deepEqual(state(e),old);
      assert.deepEqual(g.info(source),sourceInfo);
      const after=capture(e,m.node);sameImage(after,before);
      assert.equal(after.before.scene,old.scene);assert.equal(after.before.telemetry,old.telemetry);
      const next=g.create(outline());assert.equal(next,source+1);
      witness({entry,case:"target",method,source,sourceNode,sourceInfo,sourceWorld,before,after,error:failure,next});
      assert.equal(method,"function","R41_GEOMETRIES_EDGES_REQUIRED: advertised method is absent");
    }
    assert.equal(method,"function");
    const original=state(e),derived=g.edges(source);assert.equal(derived,source+1);
    const derivedInfo=g.info(derived);assert.deepEqual(derivedInfo,info(8,8));
    // Native derivation is not a draw and does not change the original mesh.
    assert.equal(state(e).frame,original.frame);assert.deepEqual(g.info(source),sourceInfo);
    assert.deepEqual(e.scene.worldBounds(sourceNode),sourceWorld);
    assert.equal(e.scene.remove(sourceNode),1);
    e.scene.setMesh(m.node,derived,m.mat);
    assert.deepEqual(e.scene.getGeometries(m.node),[derived]);
    const actual=capture(e,m.node);sameImage(actual,before);requireOutline(actual);

    const fold=g.create({positions:[0,0,0,1,0,0,0,1,0,0,0,1],indices:[0,1,2,1,0,3]});
    const crease=g.edges(fold,.5),soft=g.edges(fold,2);
    const cube=g.primitive("box"),boxEdges=g.edges(cube,.02),empty=g.edges(cube,Math.PI);
    const counts=[g.info(crease),g.info(soft),g.info(boxEdges),g.info(empty)];
    assert.deepEqual(counts,[
      info(10,10,bounds([0,0,0],[1,1,1])),info(8,8,bounds([0,0,0],[1,1,1])),
      info(24,24,bounds([-.5,-.5,-.5],[.5,.5,.5])),info(0,0,null),
    ]);
    const point=g.create({positions:[0,0,0],topology:"points"});
    const retired=g.create(QUAD);g.remove(retired);
    const failures=[
      ["line",()=>g.edges(m.geometry),/triangle|topology|index count/i],
      ["point",()=>g.edges(point),/triangle|topology|index count/i],
      ["retired",()=>g.edges(retired),/geometryId.*no such object/],
      ["fractional",()=>g.edges(source+.75),/geometryId/],
      ["overflow",()=>g.edges(2**32+source),/geometryId/],
      ["negative",()=>g.edges(source,-.1),/angle/i],
      ["above-pi",()=>g.edges(source,Math.PI+.1),/angle/i],
      ["nan",()=>g.edges(source,NaN),/angle/i],
      ["infinity",()=>g.edges(source,Infinity),/angle/i],
      ["negative-infinity",()=>g.edges(source,-Infinity),/angle/i],
      ["numeric-string",()=>g.edges(source,".02"),/angle/i],
    ];
    const errors=[], beforeReject=state(e), priorPick=e.pickPixel(32,45);
    for(const [label,call,message] of failures){
      errors.push({label,...errorOf(call,message)});
      assert.deepEqual(state(e),beforeReject,"failed derivation is atomic");
      assert.deepEqual(g.info(source),sourceInfo);
      assert.deepEqual(g.info(derived),derivedInfo);
      assert.deepEqual(e.pickPixel(32,45),priorPick);
    }
    const afterReject=state(e),next=g.edges(source,0);assert.equal(next,retired+1);
    assert.deepEqual(g.info(next),derivedInfo);
    const unchanged=capture(e,m.node);sameImage(unchanged,before);
    assert.equal(g.update(source,{positions:P.map((p,i)=>i%3===0?p+8:p)}),g);
    const moved=g.info(source);assert.deepEqual(moved,info(4,6,MOVED));
    assert.deepEqual(g.info(derived),derivedInfo);g.remove(source);
    const removedSource=errorOf(()=>g.info(source),/geometryId.*no such object/);
    const snapshot=capture(e,m.node);sameImage(snapshot,before);requireOutline(snapshot);
    assert.deepEqual(g.info(derived),derivedInfo);
    const occupied=errorOf(()=>g.remove(derived),/geometry \d+ is still used by 1 node/);
    assert.equal(e.scene.remove(m.node),1);g.remove(derived);
    const removedDerived=errorOf(()=>g.info(derived),/geometryId.*no such object/);
    const remaining=g.info(next);assert.deepEqual(remaining,derivedInfo);
    witness({entry,case:"target",method,source,sourceNode,sourceInfo,sourceWorld,before,derived,derivedInfo,actual,
      counts,ids:[fold,crease,soft,cube,boxEdges,empty,point,retired,next],errors,beforeReject,afterReject,
      unchanged,moved,removedSource,snapshot,occupied,removedDerived,remaining});
  });
}
