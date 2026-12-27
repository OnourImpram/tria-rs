// R78 exact raw PointList pixel identity, separate from legacy triangle/styled/radius picks.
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

const API="pickRawPointPixel", RAW="pick_raw_point_pixel";
const W=96,H=72,W2=128,O=1/64, RED=[255,0,0,255], GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const eye=[0,0,8],target=[0,0,0],up=[0,1,0];
const ortho=()=>({eye:[...eye],target:[...target],up:[...up],xMag:2,yMag:1.5,near:.5,far:16.5});
const perspective=()=>({eye:[...eye],target:[...target],up:[...up],fovY:.9,near:.5,far:16.5});
const positions=[2,0,2,-2,1.5,2,O,-O,2,0,-1.5,2,1,-.5,7.5,-1,-.5,-8.5,1,.5,9];
const indices=[1,2,2,0,3,4,5,6],uvs=[0,0,.125,.875,.375,.625,0,0,.75,.25,0,0,0,0];
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R78_RAW_POINT_PIXEL "+JSON.stringify(o));
const buffer=e=>Buffer.from(e.renderCpu());
const pixel=(b,w,x,y)=>[...b.subarray((y*w+x)*4,(y*w+x)*4+4)];
const worldRay=()=>({origin:[...eye],direction:[0,0,-1]});
function literal(w,coords,color){
  const b=Buffer.alloc(w*H*4);
  for(let i=0;i<b.length;i+=4)b.set(BLACK,i);
  for(const [x,y] of coords)b.set(color,(y*w+x)*4);
  return b;
}
const redLiteral=w=>literal(w,[[0,0],[w/2,H/2],[w*3/4,48]],RED);
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.setOrthographic(ortho());e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function fixture(t,Engine){
  const e=owner(t,Engine),red=e.materials.create({unlit:true,baseColor:[1,0,0,1]}),
    blue=e.materials.create({unlit:true,baseColor:[0,0,1,1]}),green=e.materials.create({unlit:true,baseColor:[0,1,0,1]});
  const single=p=>e.geometries.create({positions:p,indices:[0],uvs:[.25,.75],topology:"points"});
  const pg=e.geometries.create({positions,indices,uvs,topology:"points"});
  const a=e.scene.addMesh("first tied point draw",pg,red);
  const b=e.scene.addMesh("second tied point draw",pg,red);
  const far=e.scene.addMesh("far ray point",single([0,0,0]),blue);
  const masked=e.scene.addMesh("inactive closer point",single([O,-O,3]),green);
  const hidden=e.scene.addMesh("hidden closer point",single([O,-O,4]),green,{visible:false});
  for(const id of [a,b,far,hidden])e.scene.setDrawLayerMask(id,1);
  e.scene.setDrawLayerMask(masked,2);e.scene.setActiveDrawLayerMask(1);
  return {e,a,b,far,masked,hidden,pg};
}
function mixed(f){
  const {e}=f,blue=e.materials.create({unlit:true,baseColor:[0,0,1,1]}),
    green=e.materials.create({unlit:true,baseColor:[0,1,0,1],line:{width:8,units:"pixels"}});
  const tg=e.geometries.create({positions:[-1,-1,4,1,-1,4,0,1,4],indices:[0,1,2]});
  const lg=e.geometries.create({positions:[-1,0,5,1,0,5],indices:[0,1],topology:"lines"});
  const tri=e.scene.addMesh("ordinary nearer triangle",tg,blue),line=e.scene.addMesh("styled nearer line",lg,green);
  for(const n of [tri,line])e.scene.setDrawLayerMask(n,1);
  return {tri,line};
}
function state(e){
  return {ids:e.scene.ids(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry(),
    projection:e.camera.getOrthographic(),mask:e.scene.getActiveDrawLayerMask()};
}
function legacy(f,m){
  const {e}=f;
  if(m){
    assert.equal(e.pick(0,0)?.nodeId,m.tri);
    const p=e.pickPixel(W/2,H/2);assert.equal(p?.nodeId,m.line);assert.equal(p?.primitive.kind,"flatTriangle");
  }else{assert.equal(e.pick(0,0),null);assert.equal(e.pickPixel(W/2,H/2),null);}
  const raw=e.pickRawRay(worldRay(),{radius:0,near:0,far:16});assert.equal(raw?.nodeId,f.far);
  assert.equal(raw?.rayDistance,8);assert.deepEqual(raw?.primitive,{kind:"point",occurrence:0,vertex:0});
}
function controls(t,Engine){
  const f=fixture(t,Engine),{e}=f;
  assert.deepEqual([...e.geometries.readMesh(f.pg).indices],indices);
  const old=state(e);legacy(f);assert.deepEqual(state(e),old);assert.equal(e.telemetry().frame_count,0);
  const b=buffer(e);assert.deepEqual(b,redLiteral(W));
  e.resize(W2,H);const b2=buffer(e);assert.deepEqual(b2,redLiteral(W2));e.resize(W,H);
  e.scene.setActiveDrawLayerMask(2);const mask=buffer(e);assert.deepEqual(mask,literal(W,[[48,36]],GREEN));
  e.scene.setActiveDrawLayerMask(0);assert.deepEqual(buffer(e),literal(W,[],BLACK));
  e.scene.setActiveDrawLayerMask(1);assert.deepEqual(buffer(e),b);
  const m=fixture(t,Engine),near=mixed(m);
  const before=state(m.e);legacy(m,near);assert.deepEqual(state(m.e),before);
  assert.deepEqual(pixel(buffer(m.e),W,48,36),GREEN);
  const gold={rgba:{bytes:b.length,sha256:hash(b),redPixels:3},resized:{bytes:b2.length,sha256:hash(b2),redPixels:3},
    mask:{bytes:mask.length,sha256:hash(mask),greenPixels:1},center:[...RED],mixedCenter:[...GREEN],storedIndices:indices};
  return {...f,baselineRgba:b,gold};
}
function requireApi(f,Raw,entry,kind){
  const {e,baselineRgba,gold}=f,types=[typeof e[API],typeof Raw.prototype[RAW]];
  if(types.every(v=>v==="function"))return;
  assert.deepEqual(types,["undefined","undefined"],"only the intended public/raw missing pair");
  const before=state(e);assert.throws(()=>e[API](48,36),{name:"TypeError",message:/is not a function/});
  assert.deepEqual(state(e),before);assert.deepEqual(buffer(e),baselineRgba);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});assert.fail("R78_RAW_POINT_PIXEL_REQUIRED");
}
function hit(h,id,occurrence,vertex,depth,position,uv){
  assert.ok(h);
  assert.deepEqual(Object.keys(h).sort(),["depth","draw","nodeId","occurrence","position","uv","vertex"]);
  assert.ok(Number.isInteger(h.draw)&&h.draw>=0&&h.draw<=0xffffffff);
  const {draw,...rest}=h;assert.deepEqual(rest,{nodeId:id,occurrence,vertex,depth,position,uv});return draw;
}
function center(e,f){
  const h=e[API](e.width/2,H/2);hit(h,f.a,1,2,5.5/16,[O,-O,2],[.375,.625]);return h;
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R78 existing raw raster ray triangle and styled controls",t=>{
    const f=controls(t,Engine);
    mark({entry,case:"control",gold:f.gold,analyticFullRgba:true,legacyRayTriangleStyled:true,layerMask:true,noRenderQuery:true});
  });
  test(entry+": R78 exact raw pixel source identity clipping and resize",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"identity");
    const before=state(e),h=center(e,f);
    hit(e[API](0,0),f.a,0,1,5.5/16,[-2,1.5,2],[.125,.875]);
    hit(e[API](72,48),f.a,5,4,0,[1,-.5,7.5],[.75,.25]);
    for(const p of [[W,36],[48,H],[24,48],[72,24],[95,36],[48,71],[49,36]])assert.equal(e[API](...p),null);
    assert.deepEqual(state(e),before);assert.deepEqual(buffer(e),f.baselineRgba);
    e.resize(W2,H);const resized=state(e);center(e,f);hit(e[API](96,48),f.a,5,4,0,[1,-.5,7.5],[.75,.25]);
    assert.deepEqual(state(e),resized);assert.deepEqual(buffer(e),redLiteral(W2));
    e.resize(W,H);e.camera.lookAt(perspective());const pstate=state(e),p=e[API](48,36);
    assert.equal(p?.nodeId,f.a);assert.equal(p?.occurrence,1);assert.deepEqual(p?.position,[O,-O,2]);
    assert.ok(p.depth>0&&p.depth<1);assert.deepEqual(p.uv,[.375,.625]);
    assert.deepEqual(state(e),pstate);e.camera.setOrthographic(ortho());
    h.position[0]=99;h.uv[0]=0;h.vertex=0;center(e,f);
    assert.deepEqual(buffer(e),f.baselineRgba);
    mark({entry,case:"identity",gold:f.gold,sourceOccurrence:true,ownPointPosition:true,depthAndUv:true,clipEdges:true,nearFar:true,resize:true,bothProjections:true,owned:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R78 retained draw ties masks and legacy geometric exclusions",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"ordering");
    const first=center(e,f);
    e.scene.setVisible(f.a,false);hit(e[API](48,36),f.b,1,2,5.5/16,[O,-O,2],[.375,.625]);
    e.scene.setVisible(f.a,true);assert.deepEqual(center(e,f),first);
    e.scene.setActiveDrawLayerMask(2);hit(e[API](48,36),f.masked,0,0,4.5/16,[O,-O,3],[.25,.75]);
    e.scene.setActiveDrawLayerMask(0);assert.equal(e[API](48,36),null);
    e.scene.setActiveDrawLayerMask(1);assert.deepEqual(center(e,f),first);
    const near=mixed(f);const img=buffer(e),before=state(e);legacy(f,near);
    center(e,f);assert.deepEqual(state(e),before);assert.deepEqual(buffer(e),img);assert.deepEqual(pixel(img,W,48,36),GREEN);
    e.scene.setPosition(f.a,.5,0,0);e.scene.setVisible(f.b,false);
    const posed=e[API](60,36);hit(posed,f.a,1,2,5.5/16,[.5+O,-O,2],[.375,.625]);
    assert.equal(e[API](48,36)?.nodeId,f.far);
    e.scene.setPosition(f.a,0,0,0);e.scene.setVisible(f.b,true);center(e,f);assert.deepEqual(buffer(e),img);
    mark({entry,case:"ordering",gold:f.gold,stableTie:true,repeatedSource:true,hidden:true,activeMask:true,legacyTriangleStyledRay:true,occlusionIndependent:true,liveTransform:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R78 strict integer coordinates owned packet and disposal denials",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    const before=state(e),original=Raw.prototype[RAW];let calls=0,poison=0,actual;
    const wrong={valueOf(){poison++;return 0;}};
    const malformed=[[-1,0],[NaN,0],[0,Infinity],[.5,0],[0,.25],[2**32,0],["0",0],[null,0],[undefined,0],[wrong,0],[0,1n]];
    try{
      Raw.prototype[RAW]=function(...args){calls++;const v=original.apply(this,args);actual=v.slice();return v;};
      for(const p of malformed)assert.throws(()=>e[API](...p));
      assert.equal(calls,0);assert.equal(poison,0);
      const h=center(e,f);const good=actual;
      assert.ok(good instanceof Float64Array);assert.equal(good.length,10);
      assert.deepEqual([...good],[h.nodeId,h.draw,h.occurrence,h.vertex,h.depth,...h.position,...h.uv]);
      assert.equal(calls,1);assert.equal(e[API](0xffffffff,0xffffffff),null);
      function bad(i,v){const x=good.slice();x[i]=v;return x;}
      const packets=[Array.from(good),Float32Array.from(good),good.slice(0,9),Float64Array.from([...good,0]),
        bad(0,-1),bad(1,.5),bad(2,2**32),bad(3,-1),bad(4,-.1),bad(4,1),bad(5,NaN),bad(6,Infinity),bad(8,NaN),bad(9,-Infinity)];
      for(const value of packets){Raw.prototype[RAW]=()=>value;assert.throws(()=>e[API](48,36));}
      Raw.prototype[RAW]=function(...args){calls++;return original.apply(this,args);};
      const dead=owner(t,Engine);dead.dispose();const previous=calls;
      assert.throws(()=>dead[API](0,0),/disposed/i);assert.equal(calls,previous);
      assert.deepEqual(state(e),before);center(e,f);assert.deepEqual(buffer(e),f.baselineRgba);
    }finally{Raw.prototype[RAW]=original;}
    mark({entry,case:"denials",gold:f.gold,malformedCoords:11,malformedPackets:14,invalidJsRawCalls:0,poisonCoercions:0,disposedRawCalls:0,rawPacket:true,outsideU32:true,atomic:true,completeRgba:true});
  });
}
