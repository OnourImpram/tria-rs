// R86 bounded stored static triangle proximity, not a draw/ray/pose query.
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

const API="closestSurfacePoint",RAW="geometry_closest_surface_point",CAP=250000,W=96,H=72;
const P=[1,-1,-1,1,1,-1,1,0,1,-1,2,-1,1,2,-1,0,2,1],I=[0,1,2,3,4,5],T=[0,1,2],SWAP=[3,4,5,0,1,2],B=[.25,.25,.5],Q=[0,0,0];
const OVER=[0,-1,-1,0,1,-1,0,0,1,2,-1,-1,2,1,-1,2,0,1];
const MAX=Math.fround(3.4028234663852886e38),S=(x,y,z)=>[x,0,0,0,0,y,0,0,0,0,z,0,0,0,0,1];
const ID=S(1,1,1),SCALED=S(4,1,2),TIE=S(2,1,1),REFLECT=[0,4,0,0,1,0,0,0,0,0,2,0,8,-3,1,1],SHEAR=[1,0,0,0,2,1,0,0,0,0,1,0,0,0,0,1];
const below=x=>{const a=new Float32Array([x]),b=new Uint32Array(a.buffer);b[0]-=1;return a[0];};
const mark=x=>console.log("R86_CLOSEST_SURFACE "+JSON.stringify(x));
const hash=b=>createHash("sha256").update(b).digest("hex"),pair=b=>({bytes:b.length,sha256:hash(b)});
function literal(){const b=Buffer.alloc(W*H*4);for(let i=3;i<b.length;i+=4)b[i]=255;b[(H/2*W+W/2)*4]=255;return b;}
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function geom(e,positions,indices,topology="triangles"){
  return e.geometries.create({positions,indices,topology,normals:positions.flatMap((_,i)=>i%3===2?[0,0,1]:[])});
}
function fixture(t,Engine){
  const e=owner(t,Engine),m=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  e.scene.addMesh("visible red marker",geom(e,Q,[0],"points"),m);
  const candidate=geom(e,P,I),swap=geom(e,P,SWAP),sheet=geom(e,[0,0,0,2,0,0,0,2,0],T),collapsed=geom(e,[0,0,0,4,0,0,0,0,4],T);
  const overflow=geom(e,OVER,I),unused=geom(e,OVER,T),line=geom(e,[0,0,0,1,0,0],[0,1],"lines"),point=geom(e,Q,[0],"points"),empty=geom(e,Q,[]);
  const hidden=e.scene.addMesh("hidden translated candidate",candidate,m,{position:[12,0,0],scale:[2,1,1],visible:false});
  e.scene.setDrawLayerMask(hidden,2);e.scene.setActiveDrawLayerMask(1);
  return {e,candidate,swap,sheet,collapsed,overflow,unused,line,point,empty,hidden};
}
const read=(e,id)=>e.geometries.readMesh(id),capture=e=>Buffer.from(e.renderCpu());
function png(e){try{return Buffer.from(e.exportPng());}catch{return null;}}
function state(f){const {e}=f;return {ids:e.scene.ids(),json:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),mesh:read(e,f.candidate),camera:e.camera.get(),up:e.camera.getUp(),mask:e.scene.getActiveDrawLayerMask(),png:png(e),telemetry:e.telemetry()};}
function controls(t,Engine){
  const f=fixture(t,Engine),{e}=f;
  const pixels=capture(e);assert.deepEqual(pixels,literal());const before=state(f);
  const stored=read(e,f.candidate);assert.deepEqual([...stored.positions],P);assert.deepEqual([...stored.indices],I);assert.equal(stored.topology,"triangles");
  assert.deepEqual([...read(e,f.swap).indices],SWAP);
  assert.deepEqual([...read(e,f.empty).indices],[]);
  assert.equal(read(e,f.line).topology,"lines");assert.equal(read(e,f.point).topology,"points");
  assert.deepEqual(e.scene.getDrawLayerMasks(f.hidden),[2]);assert.equal(e.scene.isVisible(f.hidden),false);
  const baked=e.geometries.transformed(f.candidate,SCALED);
  assert.deepEqual([...read(e,baked).positions],[4,-1,-2,4,1,-2,4,0,2,-4,2,-2,4,2,-2,0,2,2]);
  assert.deepEqual([...read(e,baked).indices],I);assert.notEqual(baked,f.candidate);e.geometries.remove(baked);
  assert.deepEqual(state(f),before);assert.deepEqual(capture(e),pixels);
  return {...f,pixels,gold:{rgba:pair(pixels),positions:P,indices:I,reordered:SWAP,baked:[4,-1,-2,4,1,-2,4,0,2,-4,2,-2,4,2,-2,0,2,2]}};
}
function required(f,Raw,entry,kind){
  const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
  if(types.every(v=>v==="function"))return;
  assert.deepEqual(types,["undefined","undefined"],"sole intended missing public/raw API");
  const before=state(f);assert.throws(()=>f.e.geometries[API](f.candidate,Q,1,2),TypeError);assert.deepEqual(state(f),before);assert.deepEqual(capture(f.e),f.pixels);
  mark({entry,case:kind+"-absent",gold:f.gold,types,unchanged:true,errorClass:"TypeError"});assert.fail("R86_CLOSEST_SURFACE_REQUIRED");
}
const hit=(triangle,distance,position,vertices,barycentric)=>({triangle,distance,position,vertices,barycentric});
function samples(f){
  const local=hit(0,1,[1,0,0],T,B),scaled=hit(1,2,[0,2,0],[3,4,5],B);
  return [
    [f.candidate,Q,1,undefined,local],[f.candidate,Q,below(1),undefined,null],[f.candidate,Q,0,undefined,null],
    [f.candidate,Q,2,SCALED,scaled],[f.candidate,Q,below(2),SCALED,null],[f.candidate,Q,1,ID,local],
    [f.candidate,Q,2,TIE,hit(0,2,[2,0,0],T,B)],[f.swap,Q,2,TIE,hit(0,2,[0,2,0],[3,4,5],B)],
    [f.candidate,[8,-3,1],2,REFLECT,hit(1,2,[10,-3,1],[3,4,5],B)],
    [f.sheet,[1.5,.5,3],3,SHEAR,hit(0,3,[1.5,.5,0],T,[.5,.25,.25])],
    [f.collapsed,[1,0,1],1,S(0,1,1),hit(0,1,[0,0,1],T,[0,.75,.25])],
    [f.collapsed,Q,0,S(0,0,0),hit(0,0,Q,T,[1,0,0])],
    [f.overflow,[.5,0,0],.5,S(MAX,1,1),null],[f.unused,[.5,0,0],.5,S(MAX,1,1),hit(0,.5,Q,T,B)],
    [f.line,Q,2,undefined,null],[f.point,Q,2,ID,null],[f.empty,Q,2,undefined,null],
  ];
}
const wire=h=>h===null?[]:[h.triangle,h.distance,...h.position,...h.vertices,...h.barycentric];
function exact(f,Raw,s,cap=CAP){
  const [id,q,d,m,want]=s,old=Raw.prototype[RAW];let raw,args,got;
  Raw.prototype[RAW]=function(...a){args=a;raw=old.apply(this,a);return raw;};
  try{got=f.e.geometries[API](id,q,d,cap,m);}finally{Raw.prototype[RAW]=old;}
  assert(raw instanceof Float64Array);assert.deepEqual([...raw],wire(want));assert.deepEqual(got,want);
  assert.deepEqual([args[0],[...args[1]],args[2],args[3],[...args[4]]],[id,q,d,cap,m??[]]);
  if(got!==null){assert.deepEqual(Object.keys(got).sort(),["barycentric","distance","position","triangle","vertices"]);assert(Array.isArray(got.position)&&Array.isArray(got.vertices)&&Array.isArray(got.barycentric));assert(got.position!==got.vertices&&got.vertices!==got.barycentric&&got.position!==got.barycentric);}
  return {got,raw};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R86 retained stored geometry, transformed copy and complete pixels",t=>{
    const f=controls(t,Engine);mark({entry,case:"control",gold:f.gold,storedExact:true,bakedCopyExact:true,oldTopology:true,hiddenPlacement:true,completeRgba:true});
  });
  test(entry+": R86 bounded local and explicit affine world metric, original triangle and weights",t=>{
    const f=controls(t,Engine),before=state(f);required(f,Raw,entry,"metric");
    const all=samples(f);
    for(const s of all.slice(0,10))exact(f,Raw,s);
    for(const s of all.slice(10))exact(f,Raw,s);
    const a=exact(f,Raw,all[0],2);a.got.position[0]=99;a.got.vertices[0]=99;a.got.barycentric[0]=9;
    assert.deepEqual([...a.raw],wire(all[0][4]));assert.deepEqual(exact(f,Raw,all[0],2).got,all[0][4]);
    assert.deepEqual(state(f),before);assert.deepEqual(capture(f.e),f.pixels);
    mark({entry,case:"metric",gold:f.gold,packet11:true,analyticRows:17,localMetric:true,worldMetric:true,inclusiveCutoff:true,originalTies:true,owned:true,hiddenPlacementIgnored:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R86 explicit reflection, shear, certified collapse and complete referenced preflight",t=>{
    const f=controls(t,Engine),{e}=f,before=state(f);required(f,Raw,entry,"affine");
    const a=samples(f);
    for(const s of a.slice(8,14))exact(f,Raw,s);
    const negativeZero=[...a[11]];negativeZero[2]=-0;
    assert.deepEqual(exact(f,Raw,negativeZero).got,a[11][4]);
    e.scene.setActiveDrawLayerMask(0);const disabled=state(f);assert.deepEqual(exact(f,Raw,a[3]).got,a[3][4]);assert.deepEqual(state(f),disabled);
    e.scene.setActiveDrawLayerMask(1);assert.deepEqual(state(f),before);assert.deepEqual(capture(e),f.pixels);
    mark({entry,case:"affine",gold:f.gold,explicitReflection:true,shear:true,alreadyCertifiedCollapsedPoint:true,collapsedSegment:true,completeReferencedOverflowMiss:true,unusedOverflowAllowed:true,signedZeroCutoff:true,activeLayerIgnored:true,noRenderQuery:true,completeRgba:true});
  });
  test(entry+": R86 strict input and intrinsic packet, liveness and scan-cap denials",t=>{
    const f=controls(t,Engine),{e}=f;required(f,Raw,entry,"denials");const before=state(f),g=e.geometries,old=Raw.prototype[RAW];
    let calls=0,coercions=0,meta=0;
    const hostile={valueOf(){coercions++;return 1;},toString(){coercions++;return "1";}};
    const badIds=[undefined,-1,2**32,.5,NaN,"1",hostile,1n,Symbol()];
    const badPoints=[null,1,"point",[],[0,0],[0,0,0,0],[0,0,NaN],[0,0,Infinity],[0,0,1e80],[0,0,1e-80],[0,0,hostile],[0,0,"1"],[0,0,1n],[0,0,Symbol()]];
    const badCutoffs=[undefined,-1,NaN,Infinity,1e80,1e-80,"1",hostile,1n,Symbol()];
    const badCaps=[undefined,0,-1,CAP+1,.5,NaN,Infinity,"2",hostile,1n,Symbol()];
    const change=(a,i,v)=>{const b=a.slice();b[i]=v;return b;};
    const badMatrices=[null,1,"matrix",[],ID.slice(0,15),[...ID,0],change(ID,0,NaN),change(ID,0,Infinity),change(ID,0,1e80),change(ID,0,1e-80),change(ID,0,hostile),change(ID,0,"1"),change(ID,3,.25),change(ID,3,1e-80),change(ID,15,1+2**-26)];
    try{
      Raw.prototype[RAW]=function(...a){calls++;return old.apply(this,a);};
      for(const id of badIds)assert.throws(()=>g[API](id,Q,1,2));
      for(const q of badPoints)assert.throws(()=>g[API](f.candidate,q,1,2));
      for(const d of badCutoffs)assert.throws(()=>g[API](f.candidate,Q,d,2));
      for(const c of badCaps)assert.throws(()=>g[API](f.candidate,Q,1,c));
      for(const m of badMatrices)assert.throws(()=>g[API](f.candidate,Q,1,2,m));
      assert.equal(calls,0);assert.equal(coercions,0);
      const reads=[],structural=(label,a)=>{const v={get length(){reads.push(label+"length");return a.length;},[Symbol.iterator](){throw Error("caller iterator");}};for(let i=0;i<a.length;i++)Object.defineProperty(v,i,{get(){reads.push(label+i);return a[i];}});return v;};
      const ans=g[API](f.candidate,structural("q",Q),2,CAP,structural("m",SCALED));assert.deepEqual(ans,samples(f)[3][4]);assert.equal(calls,1);
      assert.deepEqual(reads,["qlength","q0","q1","q2","mlength",...Array.from({length:16},(_,i)=>"m"+i)]);
      assert.throws(()=>g[API](f.candidate,Q,1,1));assert.throws(()=>g[API](f.candidate,Q,0,1));assert.throws(()=>g[API](0xffffffff,Q,1,2));
      const saved=calls,dead=owner(t,Engine),later=[];
      const dying={length:3,get 0(){later.push(0);dead.dispose();return 0;},get 1(){later.push(1);return 0;},get 2(){later.push(2);return 0;}};
      assert.throws(()=>dead.geometries[API](f.candidate,dying,1,2),/disposed/i);assert.deepEqual(later,[0]);assert.throws(()=>dead.geometries[API](f.candidate,Q,1,2),/disposed/i);
      const mid=owner(t,Engine),mr=[],model={length:16,get 0(){mr.push(0);mid.dispose();return 1;},get 1(){mr.push(1);return 0;}};
      assert.throws(()=>mid.geometries[API](f.candidate,Q,1,2,model),/disposed/i);assert.deepEqual(mr,[0]);assert.equal(calls,saved);
      const row=Float64Array.from(wire(samples(f)[0][4])),alter=(i,v)=>change(row,i,v);
      const shared=new Float64Array(new SharedArrayBuffer(88));shared.set(row);const detached=row.slice();structuredClone(detached.buffer,{transfer:[detached.buffer]});
      const packets=[Array.from(row),Float32Array.from(row),new Proxy(row,{}),row.slice(0,10),Float64Array.from([...row,0]),Float64Array.from([...row,...row]),alter(0,-1),alter(0,.5),alter(0,2),alter(0,2**32),alter(1,-1),alter(1,NaN),alter(1,1.5),alter(2,Infinity),alter(5,-1),alter(6,2**32),alter(7,.5),alter(8,-.125),alter(9,1.125),alter(10,NaN),alter(8,.5),shared,detached];
      for(const p of packets){Raw.prototype[RAW]=()=>p;assert.throws(()=>g[API](f.candidate,Q,1,2));}
      Raw.prototype[RAW]=()=>new Float64Array();assert.equal(g[API](f.candidate,Q,1,2),null);
      const storage=vm.runInNewContext("new Float64Array(13)");storage[0]=777;storage.set(row,1);storage[12]=888;
      const foreign=storage.subarray(1,12);foreign[8]=1;foreign[9]=-0;foreign[10]=0;
      for(const key of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(foreign,key,{get(){meta++;throw Error("caller metadata");}});
      Raw.prototype[RAW]=()=>foreign;const valid=g[API](f.candidate,Q,1,2);
      assert.deepEqual(valid.vertices,T);assert(Object.is(valid.barycentric[1],-0));assert.equal(meta,0);
      storage[6]=99;storage[10]=.5;assert.deepEqual(valid.vertices,T);assert(Object.is(valid.barycentric[1],-0));
      assert.deepEqual(state(f),before);
    }finally{Raw.prototype[RAW]=old;}
    assert.deepEqual(exact(f,Raw,samples(f)[0],CAP).got,samples(f)[0][4]);assert.deepEqual(state(f),before);assert.deepEqual(capture(e),f.pixels);
    const raw=new Raw(W,H);t.after(()=>raw.free());
    const gid=raw.create_geometry(new Float32Array(P),new Uint32Array(I),undefined,undefined,undefined,undefined,undefined,undefined);
    assert.deepEqual([...raw[RAW](gid,new Float32Array(Q),1,2,new Float32Array())],wire(samples(f)[0][4]));
    for(const [id,q,d,c,m] of [[gid,[0,0],1,2,[]],[gid,Q,-1,2,[]],[gid,Q,1,0,[]],[gid,Q,1,CAP+1,[]],[gid,Q,1,1,[]],[gid,Q,0,1,[]],[gid,Q,1,2,ID.slice(0,15)],[gid,Q,1,2,change(ID,3,.25)],[0xffffffff,Q,1,2,[]]])assert.throws(()=>raw[RAW](id,new Float32Array(q),d,c,new Float32Array(m)));
    raw.remove_geometry(gid);assert.throws(()=>raw[RAW](gid,new Float32Array(Q),1,2,new Float32Array()));
    const after=raw.create_geometry(new Float32Array(P),new Uint32Array(I),undefined,undefined,undefined,undefined,undefined,undefined);assert.equal(after,gid+1);
    mark({entry,case:"denials",gold:f.gold,invalidJs:badIds.length+badPoints.length+badCutoffs.length+badCaps.length+badMatrices.length,invalidJsRawCalls:0,coercions:0,readOnce:true,nativeOrWebDenials:3,rawDenials:10,fullScanCapBeforeMiss:true,maxInclusive:true,reentrantLaterReads:0,disposedRawCalls:0,malformedPackets:23,foreignOffsetOwned:true,signedZeroWeight:true,metadataReads:0,emptyPacketNull:true,nextIdExact:true,atomic:true,completeRgba:true});
  });
}
