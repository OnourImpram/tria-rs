// R74 test-first one nearest triangle per retained draw; both real CPU entries.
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

const API="pickDrawHits", RAW="pick_draw_hits", W=96, H=72, CAP=7;
const ray=(origin=[0,0,8])=>({origin,direction:[0,0,-2]});
const camera=()=>({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
const ortho=()=>({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R74_DRAW_HITS "+JSON.stringify(o));
const rgba=e=>Buffer.from(e.renderCpu());
const pixel=(b,x=W/2,y=H/2)=>[...b.subarray((y*W+x)*4,(y*W+x)*4+4)];
const tri=z=>[-1,-1,z,1,-1,z,0,1,z];
const uv=n=>Array.from({length:n},()=>[.25,.75]).flat();
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt(camera());e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  return e;
}
function fixture(t,Engine){
  const e=owner(t,Engine);
  const red=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const frontMat=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const green=e.materials.create({unlit:true,baseColor:[0,1,0,1],line:{width:8,units:"pixels"}});
  const fg=e.geometries.create({positions:[...tri(1),...tri(2)],indices:[0,1,2,3,4,5],uvs:uv(6)});
  const tg=e.geometries.create({positions:tri(0),indices:[2,1,0],uvs:uv(3)});
  const lg=e.geometries.create({positions:[-1,0,0,1,0,0],indices:[0,1],uvs:uv(2),topology:"lines"});
  const pg=e.geometries.create({positions:[0,0,0],indices:[0],uvs:uv(1),topology:"points"});
  const front=e.scene.addMesh("two triangles",fg,frontMat);
  const far=e.scene.addMesh("far",tg,red);
  const tie=e.scene.addMesh("tie",tg,red);
  const off=e.scene.addMesh("off camera",tg,red,{position:[12,0,0]});
  const behind=e.scene.addMesh("behind",tg,red,{position:[0,0,10]});
  const styled=e.scene.addMesh("styled",lg,green,{position:[0,0,3]});
  const point=e.scene.addMesh("raw point",pg,red,{position:[0,0,4]});
  const hidden=e.scene.addMesh("hidden",tg,red,{position:[0,0,5],visible:false});
  const mg=e.geometries.create({positions:tri(0),indices:[0,1,2],uvs:uv(3)});
  const masked=e.scene.addMesh("inactive",mg,red,{position:[0,0,6]});
  for(const id of [front,far,tie,off,behind,styled,point,hidden])e.scene.setDrawLayerMask(id,1);
  e.scene.setDrawLayerMask(masked,2);e.scene.setActiveDrawLayerMask(1);
  return {e,front,far,tie,off,styled,point,masked,fg,frontMat};
}
function state(e){return {ids:e.scene.ids(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry(),mask:e.scene.getActiveDrawLayerMask()};}
function checkLegacy(f){
  const {e,front,styled,point}=f;
  const pick=e.pick(0,0);
  assert.equal(pick?.nodeId,front);assert.equal(pick?.triangle,1);
  assert.equal(e.pickPixel(W/2,H/2)?.nodeId,styled);
  assert.equal(e.pickPixel(W/2,H/2)?.primitive.kind,"flatTriangle");
  const raw=e.pickRawRay(ray(),{radius:0,near:0,far:8});
  assert.equal(raw?.nodeId,point);assert.equal(raw?.primitive.kind,"point");assert.equal(raw?.rayDistance,4);
}
function control(t,Engine){
  const f=fixture(t,Engine),{e}=f;
  assert.deepEqual([...e.geometries.readMesh(f.fg).indices],[0,1,2,3,4,5]);
  const before=state(e);checkLegacy(f);assert.deepEqual(state(e),before);assert.equal(e.telemetry().frame_count,0);
  const b=rgba(e);assert.equal(b.length,W*H*4);assert.deepEqual(pixel(b),[255,0,0,255]);assert.deepEqual(pixel(b,W/2+1),[0,255,0,255]);
  // Independently authored visibility/reference controls: one nearest/front,
  // then a farther tie, then a hidden/masked draw under an explicit layer.
  e.scene.setVisible(f.front,false);const farther=e.pick(0,0);
  assert.ok([f.far,f.tie].includes(farther?.nodeId));assert.equal(farther?.triangle,0);
  e.scene.setVisible(f.far,false);const sole=e.pick(0,0);assert.equal(sole?.nodeId,f.tie);
  e.scene.setVisible(f.far,true);e.scene.setVisible(f.front,true);
  e.scene.setActiveDrawLayerMask(2);assert.equal(e.pick(0,0)?.nodeId,f.masked);
  const layer=rgba(e);assert.equal(layer.length,W*H*4);assert.notDeepEqual(layer,b);
  e.scene.setActiveDrawLayerMask(1);assert.deepEqual(rgba(e),b);checkLegacy(f);
  const p=e.pick(0,0);const gold={bytes:b.length,rgba:hash(b),layerRgba:hash(layer),centerPixel:pixel(b),styledPixel:pixel(b,W/2+1),
    maskedPixel:pixel(layer),nearestTriangle:p.triangle,nearestZ:p.position[2],sourceIndices:[0,1,2,3,4,5]};
  assert.deepEqual(gold.maskedPixel,[255,0,0,255]);assert.equal(gold.nearestZ,2);
  return {...f,b,gold};
}
function requireApi(f,Raw,entry,kind){
  const {e,gold}=f,types=[typeof e[API],typeof Raw.prototype[RAW]];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,["undefined","undefined"],"only absent bridge, never partial setup");
  const before=state(e);assert.throws(()=>e[API](ray(),CAP),TypeError);
  assert.deepEqual(state(e),before);assert.deepEqual(rgba(e),f.b);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true});
  assert.fail("R74_DRAW_HITS_REQUIRED");
}
function hit(h,id,d,z,triangle,x=0){
  assert.deepEqual(Object.keys(h).sort(),["distance","draw","nodeId","position","triangle","uv"]);
  assert.ok(Number.isSafeInteger(h.draw)&&h.draw>=0&&h.draw<CAP);
  const {draw,...rest}=h;
  assert.deepEqual(rest,{nodeId:id,distance:d,position:[x,0,z],uv:[.25,.75],triangle});
  return draw;
}
function ordered(h,f){
  assert.equal(h.length,3);const front=hit(h[0],f.front,6,2,1);
  assert.deepEqual(h.slice(1).map(x=>x.nodeId).sort((a,b)=>a-b),[f.far,f.tie].sort((a,b)=>a-b));
  const a=hit(h[1],h[1].nodeId,8,0,0),b=hit(h[2],h[2].nodeId,8,0,0);
  assert.ok(a<b);assert.equal(new Set([front,a,b]).size,3);
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R74 existing nearest triangle, styled pixel, raw and layer controls",t=>{
    const f=control(t,Engine);
    mark({entry,case:"control",gold:f.gold,legacyTrianglePixelRaw:true,activeLayers:true,noRenderQuery:true});
  });
  test(entry+": R74 occluded ordered retained draw hits and ownership",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"order");
    const before=state(e),held=e[API](ray(),CAP);ordered(held,f);
    const onCamera=e[API](e.camera.ray(0,0),CAP);
    assert.equal(onCamera.length,3);
    assert.equal(onCamera[0].nodeId,f.front);assert.equal(onCamera[0].distance,e.pick(0,0).distance);
    const off=e[API](ray([12,0,8]),CAP);assert.equal(off.length,1);hit(off[0],f.off,8,0,0,12);
    assert.deepEqual(e[API](ray([20,0,8]),CAP),[]);
    const zero=e[API](ray([0,0,0]),CAP);assert.equal(zero.length,2);
    assert.ok(zero.every(h=>h.distance===0));assert.ok(zero[0].draw<zero[1].draw);
    held[0].position[0]=9;held[0].uv[0]=0;held[0].triangle=0;held.pop();
    ordered(e[API](ray(),CAP),f);assert.deepEqual(state(e),before);assert.deepEqual(rgba(e),f.b);
    e.materials.update(f.frontMat,{baseColor:[1,0,0,0],blend:true});
    ordered(e[API](ray(),CAP),f);
    e.materials.update(f.frontMat,{baseColor:[1,0,0,1],blend:false});
    assert.deepEqual(rgba(e),f.b);
    e.camera.setOrthographic(ortho());const orthographicBefore=state(e);
    ordered(e[API](ray(),CAP),f);assert.deepEqual(state(e),orthographicBefore);
    e.camera.lookAt(camera());assert.deepEqual(rgba(e),f.b);
    e.scene.setActiveDrawLayerMask(2);const masked=e[API](ray(),1);assert.equal(masked.length,1);
    hit(masked[0],f.masked,2,6,0);e.scene.setActiveDrawLayerMask(0);
    assert.deepEqual(e[API](ray(),1),[]);e.scene.setActiveDrawLayerMask(1);
    assert.deepEqual(rgba(e),f.b);assert.deepEqual(e.scene.ids(),before.ids);
    assert.deepEqual(Buffer.from(e.exportGlb({camera:false})),before.glb);
    mark({entry,case:"order",gold:f.gold,nearestPerDraw:true,occluded:true,tieDrawOrder:true,
      sourceTriangleUv:true,offCamera:true,zeroDistance:true,alphaIndependent:true,bothProjections:true,
      activeLayers:true,owned:true,completeRgbaRetained:true,noSceneFrameMutation:true});
  });
  test(entry+": R74 explicit budget, strict packet and reentrant disposal denials",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    const before=state(e),original=Raw.prototype[RAW];let calls=0;
    const row=(draw=0,dist=6)=>[f.front,draw,dist,0,0,2,.25,.75,1];
    try{
      Raw.prototype[RAW]=function(...args){calls++;return original.apply(this,args);};
      const bad=[
        [null,CAP],[{...ray(),surprise:1},CAP],[{origin:[0,0],direction:[0,0,-2]},CAP],
        [{origin:[0,0,8],direction:[0,0,Infinity]},CAP],[{origin:[0,0,1e80],direction:[0,0,-2]},CAP],
        [ray(),undefined],[ray(),0],[ray(),4097],[ray(),1.5],[ray(),"7"],[ray(),NaN],[ray(),Infinity]
      ];
      for(const [r,c] of bad){assert.throws(()=>e[API](r,c));assert.deepEqual(state(e),before);}
      assert.equal(calls,0);
      const r=ray();let originReads=0,directionReads=0,componentReads=0,iteratorReads=0;
      Object.defineProperty(r,"origin",{enumerable:true,get(){originReads++;return [0,0,8];}});
      const d=[0,0,-2];Object.defineProperty(d,2,{enumerable:true,get(){componentReads++;return -2;}});
      d[Symbol.iterator]=()=>{iteratorReads++;throw Error("unchecked iterator");};
      Object.defineProperty(r,"direction",{enumerable:true,get(){directionReads++;return d;}});
      ordered(e[API](r,CAP),f);
      assert.deepEqual([originReads,directionReads,componentReads,iteratorReads,calls],[1,1,1,0,1]);
      for(const [r,c] of [[{...ray(),direction:[0,0,0]},CAP],[ray(),CAP-1],[ray([20,0,8]),CAP-1]]){
        assert.throws(()=>e[API](r,c));assert.deepEqual(state(e),before);
      }
      assert.equal(calls,4);
      ordered(e[API](ray(),4096),f);
      const dead=owner(t,Engine),prev=calls;let disposeReads=0;
      const dying=ray();Object.defineProperty(dying,"origin",{enumerable:true,get(){disposeReads++;dead.dispose();return [0,0,8];}});
      assert.throws(()=>dead[API](dying,CAP),/disposed/i);assert.equal(disposeReads,1);
      assert.throws(()=>dead[API](ray(),CAP),/disposed/i);assert.equal(calls,prev);
      const packets=[new Float32Array(row()),Float64Array.from([1,2]),Float64Array.from(row(7)),
        Float64Array.from(row(.5)),Float64Array.from(row(0,-1)),Float64Array.from(row(0,NaN)),
        Float64Array.from([...row(0),...row(0)]),Float64Array.from([...row(0,7),...row(1,6)]),
        Float64Array.from([...row(1),...row(0)]),Float64Array.from([...row().slice(0,8),.5])];
      for(const p of packets){Raw.prototype[RAW]=()=>p;assert.throws(()=>e[API](ray(),CAP));}
    }finally{Raw.prototype[RAW]=original;}
    ordered(e[API](ray(),CAP),f);checkLegacy(f);assert.deepEqual(state(e),before);assert.deepEqual(rgba(e),f.b);
    const raw=new Raw(W,H);t.after(()=>raw.free());
    assert.deepEqual([...raw[RAW](new Float32Array([0,0,8]),new Float32Array([0,0,-2]),1)],[]);
    assert.throws(()=>raw[RAW](new Float32Array(2),new Float32Array([0,0,-2]),1));
    mark({entry,case:"denials",gold:f.gold,invalidJs:12,invalidJsRawCalls:0,readOnce:true,iteratorReads:0,
      nativeDenials:3,reentrantDisposeRawCalls:0,malformedPacket:10,healthyAfterDenials:true,completeRgbaRetained:true});
  });
}
