// R85 supplemental triangle source surface coordinates, both real CPU entries.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import vm from "node:vm";
import {initTriaSync as initBase,TriaEngine as Base} from "../src/index.ts";
import {initTriaSync as initAsset,TriaEngine as Asset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const API="pickDrawSurfaceHits",RAW="pick_draw_surface_hits",OLD="pick_draw_hits",W=96,H=72,CAP=8;
const ORIGIN=[12.5,.25,8],DIR=[0,0,-2],ABC=[.625,.25,.125];
const ray=(origin=ORIGIN)=>({origin,direction:DIR});
const perspective=()=>({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
const ortho=()=>({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R85_DRAW_SURFACE "+JSON.stringify(o));
const pair=b=>({bytes:b.length,sha256:hash(b)}),capture=e=>Buffer.from(e.renderCpu());
function literal(){const b=Buffer.alloc(W*H*4);for(let i=3;i<b.length;i+=4)b[i]=255;const at=(H/2*W+W/2)*4;b[at]=255;return b;}
function owner(t,Engine){const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt(perspective());e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;}
const frontG=e=>e.geometries.create({positions:[14,0,2,12,2,2,12,0,2,14,0,1,12,2,1,12,0,1],indices:[5,3,4,2,0,1],uvs:[1,0,0,1,0,0,1,0,0,1,0,0]});
const backG=e=>e.geometries.create({positions:[12,0,0,12,2,0,14,0,0],indices:[1,2,0],uvs:[0,0,0,1,1,0]});
function fixture(t,Engine){
  const e=owner(t,Engine),m=e.materials.create({unlit:true,baseColor:[1,0,0,1]}),fg=frontG(e),bg=backG(e);
  const front=e.scene.addMesh("near",fg,m),far=e.scene.addMesh("far",bg,m),tie=e.scene.addMesh("tie",bg,m);
  const other=e.scene.addMesh("other offscreen",bg,m,{position:[8,0,0]});
  const behind=e.scene.addMesh("behind ray",bg,m,{position:[0,0,10]});
  const lg=e.geometries.create({positions:[12,.25,3,14,.25,3],indices:[0,1],topology:"lines"});
  const line=e.scene.addMesh("raw line",lg,m);
  const pg=e.geometries.create({positions:[12.5,.25,4],indices:[0],topology:"points"});
  const rawPoint=e.scene.addMesh("raw point",pg,m);
  const mg=e.geometries.create({positions:[0,0,0],indices:[0],topology:"points"});
  const marker=e.scene.addMesh("visible red marker",mg,m);
  const group=e.scene.addGroup("hidden ancestor",{visible:false});
  const child=e.scene.addMesh("visible but ancestor hidden",bg,m,{parent:group,position:[0,0,5]});
  const masked=e.scene.addMesh("other layer",bg,m,{position:[0,0,6]});
  for(const n of [front,far,tie,other,behind,line,rawPoint,marker,child])e.scene.setDrawLayerMask(n,1);
  e.scene.setDrawLayerMask(masked,2);e.scene.setActiveDrawLayerMask(1);
  return {e,front,far,tie,other,masked,rawPoint,fg,bg};
}
function reflected(t,Engine){
  const e=owner(t,Engine),g=backG(e),m=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const p=e.scene.addGroup("reflected nonuniform parent",{position:[40,0,0],scale:[-2,.5,1]});
  const n=e.scene.addMesh("indexed child",g,m,{parent:p});
  return {e,n};
}
function cachedPng(e){try{return Buffer.from(e.exportPng());}catch{return null;}}
function state(e){const bounds=e.camera.getOrthographicBounds();return {ids:e.scene.ids(),glb:Buffer.from(e.exportGlb({camera:false})),json:bounds===null?e.exportSceneJson():null,view:bounds??e.camera.get(),up:e.camera.getUp(),mask:e.scene.getActiveDrawLayerMask(),cachedPng:cachedPng(e),telemetry:e.telemetry()};}
const rawWords=a=>Buffer.from(a.buffer,a.byteOffset,a.byteLength);
const legacyRow=h=>[h.nodeId,h.draw,h.distance,...h.position,...h.uv,h.triangle];
function legacy(e,Raw,r=ray(),cap=CAP){
  const original=Raw.prototype[OLD];let wire;
  Raw.prototype[OLD]=function(...a){wire=original.apply(this,a);return wire;};
  try{
    const hits=e.pickDrawHits(r,cap);
    assert(wire instanceof Float64Array);assert.equal(wire.length,9*hits.length);
    assert.deepEqual(rawWords(wire),rawWords(Float64Array.from(hits.flatMap(legacyRow))));
    return {hits,wire};
  }finally{Raw.prototype[OLD]=original;}
}
function analytic(e,Raw,r=ray(),cap=CAP,abc=ABC){
  const old=legacy(e,Raw,r,cap),rows=old.hits.map(h=>{
    assert.deepEqual(h.position.slice(0,2),r.origin.slice(0,2));assert.equal(h.position[2],r.origin[2]-h.distance);
    assert.equal(h.uv[0],abc[1]);assert.equal(h.uv[1],abc[2]);
    const vertices=h.triangle===1?[2,0,1]:[1,2,0];assert(h.triangle===0||h.triangle===1);
    return {...h,vertices,barycentric:h.triangle===1?abc.slice():[abc[2],abc[1],abc[0]]};
  });return {old,rows};
}
function ordered(f,Raw){
  const a=analytic(f.e,Raw),h=a.rows;
  assert.equal(h.length,3);assert.deepEqual([h[0].nodeId,h[0].distance,h[0].triangle],[f.front,6,1]);
  assert.deepEqual(h.slice(1).map(x=>x.nodeId).sort((a,b)=>a-b),[f.far,f.tie].sort((a,b)=>a-b));
  assert(h[1].draw<h[2].draw);assert(h.slice(1).every(x=>x.distance===8&&x.triangle===0));
  assert.deepEqual(h[0].vertices,[2,0,1]);assert.deepEqual(h[0].barycentric,ABC);
  assert.deepEqual(h[1].vertices,[1,2,0]);assert.deepEqual(h[1].barycentric,[.125,.25,.625]);
  return a;
}
function legacyPicks(f){
  assert.equal(f.e.pick(0,0),null);assert.equal(f.e.pickPixel(W/2,H/2),null);
  const p=f.e.pickRawRay(ray(),{radius:0,near:0,far:8});
  assert.equal(p?.nodeId,f.rawPoint);assert.equal(p?.primitive.kind,"point");assert.equal(p?.rayDistance,4);
}
const cases=[
  [ray([12,0,8]),[1,0,0],3],[ray([13,0,8]),[.5,.5,0],3],[ray([12,1,8]),[.5,0,.5],3],
  [ray([20.5,.25,8]),ABC,1],[ray([30,.25,8]),ABC,0],[ray([12.5,.25,0]),ABC,2],
];
function controls(t,Engine,Raw){
  const f=fixture(t,Engine),{e}=f;
  assert.deepEqual([...e.geometries.readMesh(f.fg).indices],[5,3,4,2,0,1]);assert.deepEqual([...e.geometries.readMesh(f.bg).indices],[1,2,0]);
  const pixels=capture(e);assert.deepEqual(pixels,literal());const before=state(e);ordered(f,Raw);legacyPicks(f);
  for(const [r,w,n] of cases)assert.equal(analytic(e,Raw,r,CAP,w).rows.length,n);
  assert.equal(analytic(e,Raw,cases[3][0]).rows[0].nodeId,f.other);assert(analytic(e,Raw,cases[5][0]).rows.every(x=>x.distance===0));
  assert.deepEqual(state(e),before);e.scene.setActiveDrawLayerMask(2);
  const masked=analytic(e,Raw,ray(),1).rows;assert.equal(masked.length,1);assert.deepEqual([masked[0].nodeId,masked[0].distance],[f.masked,2]);
  e.scene.setActiveDrawLayerMask(0);assert.deepEqual(legacy(e,Raw,ray(),1).hits,[]);
  e.scene.setActiveDrawLayerMask(1);assert.deepEqual(capture(e),pixels);
  const r=reflected(t,Engine),reflectedBefore=state(r.e),hit=analytic(r.e,Raw,ray([15,.125,8]),1).rows;
  assert.equal(hit.length,1);assert.deepEqual([hit[0].nodeId,hit[0].distance],[r.n,8]);assert.deepEqual(hit[0].barycentric,[.125,.25,.625]);assert.deepEqual(state(r.e),reflectedBefore);
  return {...f,pixels,gold:{rgba:pair(pixels),oldHitCounts:[3,...cases.map(x=>x[2])],frontIndices:[5,3,4,2,0,1],backIndices:[1,2,0],interiorABC:ABC}};
}
function requireApi(f,Raw,entry,kind){
  const types=[typeof f.e[API],typeof Raw.prototype[RAW]];
  if(types.every(v=>v==="function"))return;
  assert.deepEqual(types,["undefined","undefined"],"sole intended missing public/raw API");
  const before=state(f.e);assert.throws(()=>f.e[API](ray(),CAP),TypeError);assert.deepEqual(state(f.e),before);
  assert.deepEqual(capture(f.e),f.pixels);
  mark({entry,case:kind+"-absent",gold:f.gold,types,unchanged:true,errorClass:"TypeError"});
  assert.fail("R85_DRAW_SURFACE_REQUIRED");
}
function exact(e,Raw,r=ray(),cap=CAP,abc=ABC){
  const {old,rows}=analytic(e,Raw,r,cap,abc),original=Raw.prototype[RAW];let raw;
  Raw.prototype[RAW]=function(...a){raw=original.apply(this,a);return raw;};
  let got;try{got=e[API](r,cap);}finally{Raw.prototype[RAW]=original;}
  assert(raw instanceof Float64Array);assert.equal(raw.length,15*rows.length);assert.equal(got.length,rows.length);
  for(let i=0;i<rows.length;i++){
    const h=got[i],w=rows[i],offset=15*i;
    assert.deepEqual(Object.keys(h).sort(),["barycentric","distance","draw","nodeId","position","triangle","uv","vertices"]);
    assert.deepEqual(rawWords(raw.subarray(offset,offset+9)),rawWords(old.wire.subarray(9*i,9*i+9)));
    assert.deepEqual(legacyRow(h),legacyRow(w));assert.deepEqual(h.vertices,w.vertices);
    assert.deepEqual([...raw.subarray(offset+9,offset+12)],w.vertices);
    assert(Array.isArray(h.barycentric)&&h.barycentric.length===3&&h.barycentric!==h.position&&h.barycentric!==h.vertices);
    for(let j=0;j<3;j++){assert(h.barycentric[j]===w.barycentric[j]);assert(raw[offset+12+j]===w.barycentric[j]);}
  }
  return {got,raw,rows};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R85 retained old ordered draws, triangle source order and complete pixels",t=>{
    const f=controls(t,Engine,Raw);mark({entry,case:"control",gold:f.gold,oldRaw9:true,nearestPerDraw:true,tieDrawOrder:true,edgeVertex:true,offCamera:true,closedRay:true,activeLayers:true,reflectedNonuniform:true,legacyPicks:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R85 original indexed vertices and barycentric weights in owned packet",t=>{
    const f=controls(t,Engine,Raw),{e}=f;requireApi(f,Raw,entry,"surface");
    const before=state(e),a=exact(e,Raw);
    a.got[0].vertices[0]=99;a.got[0].barycentric[0]=9;a.got[0].position[0]=0;a.got.pop();
    assert.equal(a.raw[9],2);assert.equal(a.raw[12],.625);
    assert.deepEqual(exact(e,Raw).got[0].vertices,[2,0,1]);assert.deepEqual(exact(e,Raw).got[0].barycentric,ABC);
    for(const [r,w,n]of cases)assert.equal(exact(e,Raw,r,CAP,w).got.length,n);
    legacyPicks(f);assert.deepEqual(state(e),before);assert.deepEqual(capture(e),f.pixels);
    mark({entry,case:"surface",gold:f.gold,rawPacket15:true,oldRaw9FirstWordsExact:true,originalTriplet:true,analyticWeights:true,nearestPerDraw:true,tieDrawOrder:true,edgeVertex:true,offCamera:true,closedRay:true,owned:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R85 reflected parent, projection and active-layer surface controls",t=>{
    const f=controls(t,Engine,Raw),{e}=f;requireApi(f,Raw,entry,"transforms");
    const regular=exact(e,Raw).got;e.camera.setOrthographic(ortho());const before=state(e);assert.deepEqual(exact(e,Raw).got,regular);assert.deepEqual(state(e),before);
    e.camera.lookAt(perspective());assert.deepEqual(capture(e),f.pixels);
    e.scene.setActiveDrawLayerMask(2);const mask=exact(e,Raw,ray(),1).got;assert.equal(mask.length,1);assert.equal(mask[0].nodeId,f.masked);
    e.scene.setActiveDrawLayerMask(0);assert.deepEqual(exact(e,Raw,ray(),1).got,[]);
    e.scene.setActiveDrawLayerMask(1);assert.deepEqual(capture(e),f.pixels);
    const r=reflected(t,Engine),s=state(r.e),h=exact(r.e,Raw,ray([15,.125,8]),1).got;
    assert.equal(h.length,1);assert.deepEqual([h[0].nodeId,h[0].distance],[r.n,8]);assert.deepEqual(h[0].vertices,[1,2,0]);assert.deepEqual(h[0].barycentric,[.125,.25,.625]);assert.deepEqual(state(r.e),s);
    mark({entry,case:"transforms",gold:f.gold,reflectedNonuniform:true,parentTransform:true,bothProjections:true,activeLayers:true,hiddenAncestor:true,sourceTriplet:true,analyticWeights:true,oldRaw9FirstWordsExact:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R85 bounded draw query and intrinsic packet denials remain atomic",t=>{
    const f=controls(t,Engine,Raw),{e}=f;requireApi(f,Raw,entry,"denials");
    const before=state(e),original=Raw.prototype[RAW];let calls=0,coercions=0,metadataReads=0;
    const hostile={valueOf(){coercions++;return 8;},toString(){coercions++;return "8";}};
    const badCaps=[undefined,0,-1,4097,.5,NaN,Infinity,"8",hostile,1n,Symbol()];
    const badRays=[null,1,"ray",{}, {...ray(),extra:true},
      {origin:[0,0],direction:DIR},{origin:[12.5,.25,1e80],direction:DIR},{origin:[12.5,.25,NaN],direction:DIR},
      {origin:ORIGIN,direction:[0,0,Infinity]},{origin:ORIGIN,direction:[0,0,hostile]},
      {origin:ORIGIN,direction:[0,0,1n]},{origin:ORIGIN,direction:[0,0,Symbol()]},{origin:ORIGIN,direction:[0,0,"-2"]}];
    try{
      Raw.prototype[RAW]=function(...a){calls++;return original.apply(this,a);};
      for(const cap of badCaps)assert.throws(()=>e[API](ray(),cap));
      for(const r of badRays)assert.throws(()=>e[API](r,CAP));
      assert.equal(calls,0);assert.equal(coercions,0);
      const seen=[];const vector=(label,values)=>({get length(){seen.push(label+"length");return 3;},
        get 0(){seen.push(label+"0");return values[0];},get 1(){seen.push(label+"1");return values[1];},get 2(){seen.push(label+"2");return values[2];},
        [Symbol.iterator](){throw Error("caller iterator");}});
      const obj={get origin(){seen.push("origin");return vector("o",ORIGIN);},get direction(){seen.push("direction");return vector("d",DIR);}};
      const h=e[API](obj,CAP);assert.equal(h.length,3);
      assert.deepEqual(seen,["origin","olength","o0","o1","o2","direction","dlength","d0","d1","d2"]);assert.equal(calls,1);
      assert.throws(()=>e[API](ray(),CAP-1));assert.throws(()=>e[API](ray([30,.25,8]),CAP-1));
      assert.throws(()=>e[API]({...ray(),direction:[0,0,0]},CAP));assert.equal(e[API](ray(),4096).length,3);
      const frozenCalls=calls,dead=owner(t,Engine),later=[];
      const dying={get origin(){later.push("origin");dead.dispose();return ORIGIN;},get direction(){later.push("direction");return DIR;}};
      assert.throws(()=>dead[API](dying,CAP),/disposed/i);assert.deepEqual(later,["origin"]);assert.throws(()=>dead[API](ray(),CAP),/disposed/i);
      const mid=owner(t,Engine),read=[];const midRay={origin:{length:3,get 0(){read.push("0");mid.dispose();return 12.5;},get 1(){read.push("1");return .25;},get 2(){read.push("2");return 8;}},get direction(){read.push("direction");return DIR;}};
      assert.throws(()=>mid[API](midRay,CAP),/disposed/i);assert.deepEqual(read,["0"]);assert.equal(calls,frozenCalls);
      const row=Float64Array.from([...legacyRow(ordered(f,Raw).old.hits[0]),2,0,1,.625,.25,.125]);
      const altered=(i,v)=>{const a=row.slice();a[i]=v;return a;};
      const row2=(draw,distance)=>{const a=row.slice();a[1]=draw;a[2]=distance;return a;};
      const shared=new Float64Array(new SharedArrayBuffer(15*8));shared.set(row);
      const detached=row.slice();structuredClone(detached.buffer,{transfer:[detached.buffer]});
      const invalidPackets=[Array.from(row),Float32Array.from(row),new Proxy(row,{}),row.slice(0,14),Float64Array.from([...row,0]),
        altered(0,-1),altered(1,CAP),altered(1,.5),altered(2,-1),altered(2,NaN),altered(3,Infinity),altered(8,.5),
        altered(9,-1),altered(10,2**32),altered(11,.5),altered(12,-.125),altered(13,1.125),altered(14,NaN),altered(12,.5),
        Float64Array.from([...row,...row]),Float64Array.from([...row2(0,7),...row2(1,6)]),Float64Array.from([...row2(1,6),...row2(0,6)]),shared,detached];
      for(const p of invalidPackets){Raw.prototype[RAW]=()=>p;assert.throws(()=>e[API](ray(),CAP));}
      Raw.prototype[RAW]=()=>Float64Array.from([...row2(0,6),...row2(1,7)]);assert.throws(()=>e[API](ray(),1));
      const storage=vm.runInNewContext("new Float64Array(17)");storage[0]=777;storage.set(row,1);storage[16]=888;
      const foreign=storage.subarray(1,16);foreign[12]=1;foreign[13]=-0;foreign[14]=0;
      for(const key of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(foreign,key,{get(){metadataReads++;throw Error("own metadata");}});
      Raw.prototype[RAW]=()=>foreign;const valid=e[API](ray(),CAP);
      assert.equal(valid.length,1);assert.deepEqual(valid[0].vertices,[2,0,1]);assert(Object.is(valid[0].barycentric[1],-0));assert.equal(metadataReads,0);
      storage[10]=99;storage[14]=.5;assert.deepEqual(valid[0].vertices,[2,0,1]);assert(Object.is(valid[0].barycentric[1],-0));
      assert.deepEqual(state(e),before);
    }finally{Raw.prototype[RAW]=original;}
    assert.equal(exact(e,Raw).got.length,3);legacyPicks(f);assert.deepEqual(state(e),before);assert.deepEqual(capture(e),f.pixels);
    const raw=new Raw(W,H);t.after(()=>raw.free());
    assert.deepEqual([...raw[RAW](new Float32Array(ORIGIN),new Float32Array(DIR),1)],[]);
    for(const [o,d,c] of [[new Float32Array(2),new Float32Array(DIR),1],[new Float32Array(ORIGIN),new Float32Array(2),1],[new Float32Array(ORIGIN),new Float32Array(DIR),0],[new Float32Array(ORIGIN),new Float32Array(DIR),4097]])assert.throws(()=>raw[RAW](o,d,c));
    mark({entry,case:"denials",gold:f.gold,invalidJs:badCaps.length+badRays.length,invalidJsRawCalls:0,coercions:0,readOnce:true,nativeOrWebDenials:3,rawDenials:4,maxInclusive:true,reentrantLaterReads:0,disposedRawCalls:0,malformedPackets:25,foreignOffsetOwned:true,signedZero:true,metadataReads:0,atomic:true,completeRgba:true});
  });
}
