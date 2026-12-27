// R76 test-first: bounded stored position-range transport, not partial GPU upload.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const API="updatePositionsRange",RAW="update_geometry_positions_range",W=96,H=72,CAP=64*1024*1024;
const P=[-.5,-.625,0,-.25,-.625,0,-.375,-.375,0,.25,-.625,0,.5,-.625,0,.375,-.375,0];
const PATCH=[.25,.125,0,.5,.125,0,.375,.375,0];
const CHANGED=[...P.slice(0,9),...PATCH],I=[0,1,2,3,4,5];
const ANGLED=[.25,-.625,0,.5,-.625,0,.375,-.375,.25],ANGLED_FULL=[...P.slice(0,9),...ANGLED];
const PAYLOAD=6*(8+4+2+4)*4+6*4; // base vertex, tangent, UV1, RGBA, indices
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLUE=[0,0,255,255],BLACK=[0,0,0,255];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R76_POSITION_RANGE "+JSON.stringify(o));
const pixel=(b,x,y)=>[...b.subarray((y*W+x)*4,(y*W+x+1)*4)];
const bounds=(min,max)=>({min,max,center:min.map((v,i)=>(v+max[i])/2),size:min.map((v,i)=>max[i]-v)});
const repeat=(a,n)=>Array.from({length:n},()=>a).flat();
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function authored(e,positions=P,smooth=false){
  return e.geometries.create({positions,indices:I,...(!smooth?{normals:repeat([0,0,1],6)}:{}),
    uvs:repeat([.75,.5],6),uvs1:repeat([.25,.5],6),colors:repeat([1,1,1,1],6),tangents:repeat([1,0,0,1],6)});
}
function setup(t,Engine,changed=false){
  const e=owner(t,Engine),g=authored(e,changed?CHANGED:P),copy=changed?authored(e):e.geometries.clone(g);
  const a=e.scene.addMesh("left",g,e.materials.create({unlit:true,baseColor:[1,0,0,1]}),{position:[-1,0,0]});
  const b=e.scene.addMesh("right",g,e.materials.create({unlit:true,baseColor:[0,1,0,1]}),{position:[1,0,0]});
  const c=e.scene.addMesh("clone",copy,e.materials.create({unlit:true,baseColor:[0,0,1,1]}));
  return {e,g,copy,a,b,c};
}
function image(f,changed){
  const b=Buffer.from(f.e.renderCpu());assert.equal(b.length,W*H*4);
  const pts=[[15,48,RED,f.a],[33,48,changed?BLACK:RED,changed?null:f.a],[33,30,changed?RED:BLACK,changed?f.a:null],
    [63,48,GREEN,f.b],[81,48,changed?BLACK:GREEN,changed?null:f.b],[81,30,changed?GREEN:BLACK,changed?f.b:null],
    [39,48,BLUE,f.c],[57,48,BLUE,f.c],[57,30,BLACK,null]];
  for(const [x,y,rgba,node] of pts){assert.deepEqual(pixel(b,x,y),rgba,`${x},${y}`);const hit=f.e.pickPixel(x,y);
    assert.equal(hit?.nodeId??null,node,`${x},${y}`);if(node!==null)assert.equal(hit.primitive.kind,"triangle");}
  const top=changed?.375:-.375;
  assert.deepEqual(f.e.scene.worldBounds(f.a),bounds([-1.5,-.625,0],[-.5,top,0]));
  assert.deepEqual(f.e.scene.worldBounds(f.b),bounds([.5,-.625,0],[1.5,top,0]));
  assert.deepEqual(f.e.scene.worldBounds(f.c),bounds([-.5,-.625,0],[.5,-.375,0]));
  return b;
}
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
const snapshot=f=>({telemetry:f.e.telemetry(),nodes:[f.a,f.b,f.c].map(n=>f.e.scene.get(n)),
  ids:f.e.scene.ids(),geometry:[f.a,f.b,f.c].map(n=>f.e.scene.getGeometries(n)),g:f.e.geometries.readMesh(f.g),copy:f.e.geometries.readMesh(f.copy)});
function reference(t,Engine){
  const f=setup(t,Engine),r=setup(t,Engine,true),before=image(f,false),after=image(r,true);
  assert.notDeepEqual(before,after);
  const beforeGlb=glb(f.e),afterGlb=glb(r.e);
  assert.notDeepEqual(beforeGlb,afterGlb);
  return {f,r,before,after,beforeGlb,afterGlb,gold:{bytes:before.length,before:sha(before),after:sha(after),beforeGlb:sha(beforeGlb),afterGlb:sha(afterGlb),probes:[RED,GREEN,BLUE,BLACK]}};
}
function requireApi(f,Raw,entry,kind,gold,prior){
  const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,["undefined","undefined"],"only intended public/raw absence");
  const s=snapshot(f);assert.throws(()=>f.e.geometries[API](f.g,3,PATCH,PAYLOAD),TypeError);
  assert.deepEqual(snapshot(f),s);assert.deepEqual(image(f,false),prior);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true});assert.fail("R76_POSITION_RANGE_REQUIRED");
}
function storage(e,g,positions){
  const snap=e.geometries.readMesh(g);assert.deepEqual([...snap.positions],positions);
  assert.deepEqual([...snap.indices],I);assert.equal(snap.topology,"triangles");
}
function autoReference(t,Engine){
  const e=owner(t,Engine),g=authored(e,P,true),ref=authored(e,ANGLED_FULL,true);
  e.scene.addMesh("source",g,e.materials.create({unlit:true,baseColor:[1,0,0,1]}));
  const other=owner(t,Engine),r=authored(other,ANGLED_FULL,true);
  other.scene.addMesh("source",r,other.materials.create({unlit:true,baseColor:[1,0,0,1]}));
  return {e,g,ref,other,b:glb(other)};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R76 existing whole-stream update and independent static reference",t=>{
    const {f,r,before,after,afterGlb,gold}=reference(t,Engine),s=snapshot(f);
    assert.throws(()=>f.e.geometries.remove(f.g),/used/i);
    assert.equal(f.e.geometries.update(f.g,{positions:CHANGED}),f.e.geometries);
    assert.deepEqual(f.e.telemetry(),s.telemetry);
    storage(f.e,f.g,CHANGED);storage(f.e,f.copy,P);
    assert.deepEqual(f.e.scene.getGeometries(f.a),[f.g]);
    assert.deepEqual(f.e.scene.getGeometries(f.b),[f.g]);
    assert.deepEqual(f.e.scene.getGeometries(f.c),[f.copy]);
    assert.deepEqual(image(f,true),after);assert.deepEqual(glb(f.e),afterGlb);
    const a=autoReference(t,Engine);a.e.geometries.update(a.g,{positions:ANGLED_FULL});
    storage(a.e,a.g,ANGLED_FULL);assert.deepEqual(glb(a.e),a.b);
    mark({entry,case:"whole-control",gold,autoGlb:sha(a.b),wholeUpdateExact:true,sharedUsers:true,cloneIndependent:true,existingNormalsReference:true,noRender:true});
  });
  test(entry+": R76 same-ID range exact static frame and stored streams",t=>{
    const {f,before,after,beforeGlb,afterGlb,gold}=reference(t,Engine);
    requireApi(f,Raw,entry,"range",gold,before);
    const e=f.e,s=snapshot(f),stamp=e.telemetry();
    assert.equal(e.geometries[API](f.g,3,P.slice(9),PAYLOAD),e.geometries);
    assert.deepEqual(snapshot(f),s);assert.deepEqual(glb(e),beforeGlb);
    const arr=runInNewContext("new Float32Array("+JSON.stringify(PATCH)+")"),actualBuffer=arr.buffer;
    const values=P.slice(9),reads=Array(9).fill(0);
    for(let i=0;i<values.length;i++){const v=values[i];Object.defineProperty(values,i,{get(){reads[i]++;return v;}});}
    assert.equal(e.geometries[API](f.g,3,values,PAYLOAD),e.geometries);assert.deepEqual(reads,Array(9).fill(1));
    Object.defineProperties(arr,{length:{value:99},byteOffset:{value:999},buffer:{value:new ArrayBuffer(0)}});
    const proto=Raw.prototype,original=proto[RAW];let calls=0;
    try{
      proto[RAW]=function(id,first,coords,cap){calls++;assert.equal(id,f.g);assert.equal(first,3);
        assert.deepEqual([...coords],PATCH);assert.equal(coords.length,9);assert.equal(cap,PAYLOAD);assert.notEqual(coords,arr);assert.notEqual(coords.buffer,actualBuffer);
        return original.call(this,id,first,coords,cap);};
      assert.equal(e.geometries[API](f.g,3,arr,PAYLOAD),e.geometries);
      assert.equal(calls,1);
    }finally{proto[RAW]=original;}
    assert.deepEqual(e.telemetry(),stamp);storage(e,f.g,CHANGED);storage(e,f.copy,P);
    assert.deepEqual(e.scene.getGeometries(f.a),[f.g]);assert.deepEqual(e.scene.getGeometries(f.b),[f.g]);
    assert.deepEqual(e.scene.getGeometries(f.c),[f.copy]);assert.deepEqual(glb(e),afterGlb);
    assert.deepEqual(image(f,true),after);
    mark({entry,case:"range",gold,exactReference:true,sameId:true,allUsers:true,cloneIndependent:true,ownedView:true,readOnce:true,exactNoop:true,noRender:true});
  });
  test(entry+": R76 auto normals, line/point and primitive range policy",t=>{
    const {f,before,gold}=reference(t,Engine);
    requireApi(f,Raw,entry,"policy",gold,before);
    const a=autoReference(t,Engine),e=a.e;
    e.geometries[API](a.g,3,ANGLED,PAYLOAD);storage(e,a.g,ANGLED_FULL);assert.deepEqual(glb(e),a.b);
    for(const [topology,count] of [["lines",2],["points",1]]){
      const id=e.geometries.create({positions:P.slice(0,count*3),topology}),m=e.geometries.readMesh(id);
      const p=[...m.positions.slice(0,3)];p[2]=.5;
      e.geometries[API](id,0,p);
      const changed=e.geometries.readMesh(id);assert.deepEqual([...changed.positions],[...p,...m.positions.slice(3)]);
      assert.deepEqual(changed.indices,m.indices);assert.equal(changed.topology,topology);
    }
    const primitive=e.geometries.primitive("box"),b=e.geometries.readMesh(primitive),p=[...b.positions.slice(0,3)];
    e.geometries[API](primitive,0,p);assert.equal(e.geometries.primitive("box"),primitive);
    p[2]+=.25;e.geometries[API](primitive,0,p);assert.notEqual(e.geometries.primitive("box"),primitive);
    assert.deepEqual([...e.geometries.readMesh(primitive).positions.slice(0,3)],p);
    mark({entry,case:"policy",gold,autoGlb:sha(a.b),existingNormalsReference:true,linePoint:true,primitiveNoop:true,primitiveRealEditEvicts:true});
  });
  test(entry+": R76 range admission, atomic failures and reentrant disposal",t=>{
    const {f,before,beforeGlb,gold}=reference(t,Engine);
    requireApi(f,Raw,entry,"denials",gold,before);
    const e=f.e,stale=e.geometries.clone(f.g);e.geometries.remove(stale);const s=snapshot(f);
    const bad=[[-1,0,PATCH,CAP],[f.g,-1,PATCH,CAP],[f.g,.5,PATCH,CAP],[f.g,2**32,PATCH,CAP],[f.g,NaN,PATCH,CAP],
      [f.g,"0",PATCH,CAP],[f.g,0,[],CAP],[f.g,0,[1],CAP],[f.g,0,new Float64Array(PATCH),CAP],
      [f.g,0,{length:3,0:0,1:0,2:0},CAP],[f.g,0,[NaN,0,0],CAP],[f.g,0,[Number.MAX_VALUE,0,0],CAP],
      [f.g,0,[Number.MIN_VALUE,0,0],CAP],[f.g,0,PATCH,-1],[f.g,0,PATCH,CAP+1],[f.g,0,PATCH,35]];
    const proto=Raw.prototype,original=proto[RAW];let raw=0;
    try{
      proto[RAW]=function(){raw++;throw Error("unexpected raw");};
      for(const args of bad)assert.throws(()=>e.geometries[API](...args));
      assert.equal(raw,0);
    }finally{proto[RAW]=original;}
    for(const args of [[f.g,6,PATCH,CAP],[f.g,5,PATCH,CAP],[f.g,0,PATCH,PAYLOAD-1],[stale,0,PATCH,CAP],[0xffffffff,0,PATCH,CAP]]){
      assert.throws(()=>e.geometries[API](...args));assert.deepEqual(snapshot(f),s);
    }
    assert.deepEqual(glb(e),beforeGlb);assert.deepEqual(image(f,false),before);
    const doomed=owner(t,Engine),g=authored(doomed),input=[...PATCH];let read=0,disposedRaw=0;
    Object.defineProperty(input,0,{get(){read++;doomed.dispose();return PATCH[0];}});
    try{proto[RAW]=function(){disposedRaw++;throw Error("unexpected disposed raw");};
      assert.throws(()=>doomed.geometries[API](g,3,input),/disposed/i);
      assert.equal(read,1);assert.equal(disposedRaw,0);
    }finally{proto[RAW]=original;}
    mark({entry,case:"denials",gold,invalidJs:bad.length,invalidJsRawCalls:0,invalidNative:5,reentrantReads:1,disposedRawCalls:0,unchanged:true});
  });
}
