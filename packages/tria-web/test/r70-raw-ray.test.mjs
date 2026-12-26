// R70 test-first bounded raw world-radius line/point selection, real CPU both entries.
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

const API="pickRawRay",RAW="pick_raw_ray",W=96,H=72;
const perspective=()=>({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
const ortho=()=>({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
const ray=(origin=[0,0,0])=>({origin,direction:[0,0,2]});
const settings=(radius=.125,near=0,far=4)=>({radius,near,far});
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R70_RAW_RAY "+JSON.stringify(o));
const capture=e=>Buffer.from(e.renderCpu());
const triangle={positions:[-.75,-.75,0,.75,-.75,0,0,.75,0],indices:[0,1,2]};
const line={positions:[-1,0,0,1,0,0],indices:[1,0],uvs:[0,0,1,1],topology:"lines"};
const points={positions:[.125,0,0,10,0,0],indices:[1,0,0],uvs:[.25,.75,.75,.25],topology:"points"};
const pixel=(b,x=W/2,y=H/2)=>[...b.subarray((y*W+x)*4,(y*W+x)*4+4)];
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt(perspective());e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  return e;
}
function fixture(t,Engine){
  const e=owner(t,Engine),pointMat=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const mat=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const wide=e.materials.create({unlit:true,baseColor:[0,1,0,1],line:{width:8,units:"pixels"}});
  const pg=e.geometries.create(points),lg=e.geometries.create(line),tg=e.geometries.create(triangle);
  const parent=e.scene.addGroup("p",{position:[0,0,2]});
  const point=e.scene.addMesh("raw point",pg,pointMat,{parent});
  const lineId=e.scene.addMesh("raw line",lg,mat,{position:[0,0,4]});
  e.scene.addMesh("hidden point",pg,mat,{position:[0,0,1],visible:false});
  const tri=e.scene.addMesh("ordinary triangle",tg,mat,{position:[0,0,.5]});
  const styled=e.scene.addMesh("styled line",lg,wide,{position:[0,0,1]});
  return {e,point,lineId,tri,styled,pg,lg,pointMat};
}
function state(e){
  return {ids:e.scene.ids(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry()};
}
function legacy(t,Engine){
  const e=owner(t,Engine);
  const red=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const tId=e.scene.addMesh("legacy triangle",e.geometries.create(triangle),red);
  assert.equal(e.pick(0,0)?.nodeId,tId);assert.equal(e.pickPixel(W/2,H/2)?.nodeId,tId);
  assert.equal(e.pickPixel(W/2,H/2)?.primitive.kind,"triangle");
  assert.equal(e.telemetry().frame_count,0);
  const a=capture(e);assert.equal(a.length,W*H*4);assert.deepEqual(pixel(a),[255,0,0,255]);
  e.scene.remove(tId);
  const green=e.materials.create({unlit:true,baseColor:[0,1,0,1],line:{width:8,units:"pixels"}});
  const lId=e.scene.addMesh("legacy styled",e.geometries.create(line),green);
  assert.equal(e.pick(0,0),null);assert.equal(e.pickPixel(W/2,H/2)?.nodeId,lId);
  assert.equal(e.pickPixel(W/2,H/2)?.primitive.kind,"flatTriangle");
  const b=capture(e);assert.deepEqual(pixel(b),[0,255,0,255]);assert.notDeepEqual(a,b);
  return {triangleSha256:hash(a),styledSha256:hash(b),trianglePixel:pixel(a),styledPixel:pixel(b)};
}
function control(t,Engine){
  const gold=legacy(t,Engine),f=fixture(t,Engine),{e}=f;
  assert.deepEqual([...e.geometries.readMesh(f.pg).indices],points.indices);
  assert.deepEqual([...e.geometries.readMesh(f.pg).positions],points.positions);
  assert.deepEqual([...e.geometries.readMesh(f.lg).indices],line.indices);
  assert.deepEqual(e.scene.worldPosition(f.point),[0,0,2]);
  assert.equal(e.pick(0,0)?.nodeId,f.tri);assert.equal(e.pickPixel(W/2,H/2)?.nodeId,f.styled);
  assert.equal(e.telemetry().frame_count,0);
  const b=capture(e);assert.equal(b.length,W*H*4);assert.equal(pixel(b)[3],255);
  return {...f,b,gold:{...gold,rawSceneSha256:hash(b),pointIndices:points.indices,lineIndices:line.indices}};
}
function requireApi(f,Raw,entry,kind){
  const {e,gold}=f,types=[typeof e[API],typeof Raw.prototype[RAW]];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,["undefined","undefined"],"missing APIs only, not partial/inconsistent setup");
  const before=state(e);
  assert.throws(()=>e[API](ray(),settings()),TypeError);
  assert.deepEqual(state(e),before);assert.deepEqual(capture(e),f.b);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});
  assert.fail("R70_RAW_RAY_REQUIRED");
}
function checkHit(hit,want){
  assert.ok(hit);assert.ok(Number.isSafeInteger(hit.draw)&&hit.draw>=0);
  const {draw,...rest}=hit;
  assert.deepEqual(rest,want);
  assert.deepEqual(Object.keys(hit).sort(),["draw","nodeId","position","primitive","rayDistance","separation","uv"]);
  return draw;
}
const pointExpected=f=>({nodeId:f.point,primitive:{kind:"point",occurrence:1,vertex:0},
  position:[.125,0,2],uv:[.25,.75],rayDistance:2,separation:.125});
const lineExpected=f=>({nodeId:f.lineId,primitive:{kind:"line",segment:0,vertices:[1,0],fraction:.5},
  position:[0,0,4],uv:[.5,.5],rayDistance:4,separation:0});
const offExpected=f=>({nodeId:f.point,primitive:{kind:"point",occurrence:0,vertex:1},
  position:[10,0,2],uv:[.75,.25],rayDistance:2,separation:0});

for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R70 existing triangle/styled pixel and raw geometry controls",t=>{
    const f=control(t,Engine);
    mark({entry,case:"control",gold:f.gold,legacyTriangleStyled:true,rawStoredIndexOrder:true,rawVisibleFrame:true});
  });
  test(entry+": R70 bounded raw point/line source identity and camera independence",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"active");
    const before=state(e);
    const held=e[API](ray(),settings());
    const pointDraw=checkHit(held,pointExpected(f));
    const lineDraw=checkHit(e[API](ray(),settings(0,4,4)),lineExpected(f));
    assert.notEqual(pointDraw,lineDraw);
    assert.equal(e[API](ray(),settings(.124,2,2)),null);
    assert.equal(e[API](ray(),settings(0,0,1)),null,"hidden and styled/triangle geometry are excluded");
    checkHit(e[API](ray([10,0,0]),settings(0,2,2)),offExpected(f));
    // An owned hit remains independent of its next query and source data.
    held.position[0]=100;held.uv[0]=0;held.primitive.vertex=1;
    checkHit(e[API](ray(),settings()),pointExpected(f));
    assert.deepEqual(state(e),before);
    assert.deepEqual(capture(e),f.b);
    // Alpha/compositing is outside this query. Restore the material before the
    // exact original scene/frame comparison.
    e.materials.update(f.pointMat,{baseColor:[1,0,0,0],blend:true});
    checkHit(e[API](ray(),settings()),pointExpected(f));
    e.materials.update(f.pointMat,{baseColor:[1,0,0,1],blend:false});
    assert.deepEqual(capture(e),f.b);
    e.camera.setOrthographic(ortho());
    const orthographicBefore=state(e);
    checkHit(e[API](ray(),settings()),pointExpected(f));
    checkHit(e[API](ray(),settings(0,4,4)),lineExpected(f));
    assert.deepEqual(state(e),orthographicBefore);
    e.camera.lookAt(perspective());
    assert.deepEqual(capture(e),f.b);
    assert.deepEqual(e.scene.ids(),before.ids);assert.deepEqual(Buffer.from(e.exportGlb({camera:false})),before.glb);
    mark({entry,case:"active",gold:f.gold,originalPointOccurrence:true,orderedLineEndpoints:true,
      closestPairUvFraction:true,nearestRayNotSeparation:true,closedBoundsZeroRadius:true,offCamera:true,
      hiddenStyledTriangleExcluded:true,alphaNotVisibility:true,bothCameraProjections:true,ownedSnapshot:true,
      completeRgbaRetained:true,noFrameOrSceneMutation:true});
  });
  test(entry+": R70 raw query argument, packet and disposed-owner denials",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    const before=state(e),orig=Raw.prototype[RAW];let calls=0;
    try{
      Raw.prototype[RAW]=function(...args){calls++;return orig.apply(this,args);};
      const bad=[
        [null,settings()],[{origin:[0,0],direction:[0,0,2]},settings()],
        [{origin:[0,0,0],direction:[0,0,Infinity]},settings()],
        [{...ray(),unknown:true},settings()],[ray(),null],[ray(),{...settings(),unknown:true}],
        [ray(),settings(NaN)],[ray(),settings(-1)],[ray(),settings(0,-1,4)],
        [ray(),settings(0,5,4)],[ray(),settings(0,0,Infinity)],[ray(),settings(1e80)]
      ];
      for(const [r,s] of bad){assert.throws(()=>e[API](r,s));assert.deepEqual(state(e),before);}
      assert.equal(calls,0,"malformed JS arguments rejected before native access");
      const r=ray(),s=settings();let originReads=0,radiusReads=0;
      Object.defineProperty(r,"origin",{enumerable:true,get(){originReads++;return [0,0,0];}});
      Object.defineProperty(s,"radius",{enumerable:true,get(){radiusReads++;return .125;}});
      r.direction[Symbol.iterator]=()=>{throw Error("unchecked iterator");};
      checkHit(e[API](r,s),pointExpected(f));assert.equal(originReads,1);assert.equal(radiusReads,1);
      assert.equal(calls,1);
      assert.throws(()=>e[API]({origin:[0,0,0],direction:[0,0,0]},settings()));
      assert.deepEqual(state(e),before);
      const dead=owner(t,Engine);let disposeReads=0;const prev=calls;
      const dying=ray();Object.defineProperty(dying,"origin",{enumerable:true,get(){disposeReads++;dead.dispose();return [0,0,0];}});
      assert.throws(()=>dead[API](dying,settings()),/disposed/i);assert.equal(disposeReads,1);
      assert.throws(()=>dead[API](ray(),settings()),/disposed/i);assert.equal(calls,prev);
      checkHit(e[API](ray(),settings()),pointExpected(f));
      // Invalid returned packet must not become a fabricated source hit.
      Raw.prototype[RAW]=()=>Float64Array.from([1,0,7]);
      assert.throws(()=>e[API](ray(),settings()));
      Raw.prototype[RAW]=()=>Float64Array.from([1,0,0,1,0,1,0,2,.125,.125,0,2,.25,.75]);
      assert.throws(()=>e[API](ray(),settings()),/packet|raw|hit/i);
    }finally{Raw.prototype[RAW]=orig;}
    assert.deepEqual(state(e),before);assert.deepEqual(capture(e),f.b);
    const raw=new Raw(W,H);t.after(()=>raw.free());
    assert.deepEqual([...raw[RAW](new Float32Array([0,0,0]),new Float32Array([0,0,2]),.125,0,4)],[]);
    assert.throws(()=>raw[RAW](new Float32Array(2),new Float32Array([0,0,2]),.125,0,4));
    mark({entry,case:"denials",gold:f.gold,invalidJs:12,invalidJsRawCalls:0,readOnce:true,
      ignoredIterator:true,zeroDirectionRejected:true,reentrantDisposedRawCalls:0,disposedRawCalls:0,
      malformedPackets:2,rawPacketEmptyControl:true,healthyAfterDenials:true,completeRgbaRetained:true});
  });
}
