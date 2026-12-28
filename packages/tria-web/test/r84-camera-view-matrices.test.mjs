// R84 test-first: immutable native camera matrices for full and contained physical-pixel crop.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const API="getViewMatrices",RAW="camera_view_matrices",W=96,H=72,W2=144;
const EYE=[0,0,8],UP=[0,1,0],ROLL=[1,0,0];
const hash=b=>createHash("sha256").update(b).digest("hex");
const measure=b=>({bytes:b.length,sha256:hash(b)});
const mark=o=>console.log("R84_VIEW_MATRIX "+JSON.stringify(o));
function perspective(e,up=UP){e.camera.lookAt({eye:[...EYE],target:[0,0,0],up:[...up],fovY:Math.PI/2,near:1,far:17});}
function ortho(e,up=ROLL){e.camera.setOrthographicBounds({eye:[...EYE],target:[0,0,0],up:[...up],left:-1,right:3,bottom:-.5,top:2.5,near:1,far:17});}
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());perspective(e);
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  const g=e.geometries.create({positions:[0,0,6],indices:[0],topology:"points"});
  const m=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const id=e.scene.addMesh("red center point",g,m);return {e,id};
}
function literal(w){const b=Buffer.alloc(w*H*4);b.fill(Buffer.from([0,0,0,255]));b.set([255,0,0,255],4*(H/2*w+w/2));return b;}
function capture(e){return Buffer.from(e.renderCpu());}
function cachedPng(e){try{return Buffer.from(e.exportPng());}catch(error){assert.match(String(error),/nothing to export/);return null;}}
function state(e){
  const bounds=e.camera.getOrthographicBounds();
  return {camera:bounds===null?e.camera.get():null,bounds,up:e.camera.getUp(),viewport:[e.width,e.height],
    ids:e.scene.ids(),glb:Buffer.from(e.exportGlb({camera:false})),json:bounds===null?e.exportSceneJson():null,cachedPng:cachedPng(e),telemetry:e.telemetry()};
}
function close(a,b,eps=2e-6){
  assert.equal(a.length,b.length);
  for(let i=0;i<a.length;i++)assert.ok(Number.isFinite(a[i])&&Math.abs(a[i]-b[i])<=eps,JSON.stringify({i,actual:a[i],expected:b[i],eps}));
}
function region(e){return {x:e.width/4,y:0,width:e.width/2,height:e.height/2};}
function fullRegion(e){return {x:0,y:0,width:e.width,height:e.height};}
function expected(e,rolled,orthographic,crop){
  const view=rolled?[0,1,0,0,-1,0,0,0,0,0,1,0,0,0,-8,1]:[1,0,0,0,0,1,0,0,0,0,1,0,0,0,-8,1];
  const sx=H/e.width;
  const projection=orthographic
    ?crop?[1,0,0,0,0,4/3,0,0,0,0,-1/16,0,-1,-7/3,-1/16,1]:[.5,0,0,0,0,2/3,0,0,0,0,-1/16,0,-.5,-2/3,-1/16,1]
    :crop?[2*sx,0,0,0,0,2,0,0,0,1,-17/16,-1,0,0,-17/16,0]:[sx,0,0,0,0,1,0,0,0,0,-17/16,-1,0,0,-17/16,0];
  const viewProjection=Array.from({length:16},(_,i)=>[0,1,2,3].reduce((sum,k)=>sum+projection[4*k+i%4]*view[4*Math.floor(i/4)+k],0));
  return {view,projection,viewProjection};
}
function point(m,world){
  const vec=[...world,1],q=[0,1,2,3].map(r=>vec.reduce((a,v,c)=>a+m[4*c+r]*v,0));return q.slice(0,3).map(v=>v/q[3]);
}
function retained(e,rolled,isOrtho){
  const before=state(e),world=(x,y,z)=>rolled?[y,-x,z]:[x,y,z],f=expected(e,rolled,isOrtho,false);
  for(const z of [7,-9]){
    const depth=z===7?0:1;
    const w=isOrtho?world(1,1,z):world(0,0,z);
    const p=e.camera.toScreen(w);assert.ok(p);close([p.x,p.y,p.depth],[e.width/2,e.height/2,depth],2e-5);
    close(e.camera.fromScreen(p.x,p.y,p.depth),w,2e-5);
    // Full projection edges do not require the desired query.
    for(const [x,y,nx,ny] of isOrtho?[[-1,-.5,-1,-1],[3,2.5,1,1]]:[[-(8-z)*e.width/H,-(8-z),-1,-1],[(8-z)*e.width/H,8-z,1,1]]){
      const a=world(x,y,z),q=e.camera.toScreen(a);assert.ok(q);close([q.x,q.y,q.depth],[(nx+1)*e.width/2,(1-ny)*H/2,depth],2e-4);close(point(f.viewProjection,a),[nx,ny,depth]);
    }
  }
  const p=e.camera.toScreen([0,0,6]);assert.ok(p);
  close(e.camera.fromScreen(p.x,p.y,p.depth),[0,0,6],2e-5);
  const ray=e.camera.rayAt(p.x,p.y);assert.ok(ray);
  const [x,y,z]=[0,0,6].map((v,i)=>v-ray.origin[i]),[dx,dy,dz]=ray.direction;
  assert.ok(Math.hypot(y*dz-z*dy,z*dx-x*dz,x*dy-y*dx)<2e-4&&x*dx+y*dy+z*dz>=-2e-5);
  assert.equal(e.camera.toScreen([0,0,9]),null);
  assert.deepEqual(state(e),before);
}
function pick(f){const {e,id}=f,h=e.pickRawPointPixel(e.width/2,H/2);assert.ok(h);assert.equal(h.nodeId,id);assert.deepEqual(h.position,[0,0,6]);}
function controls(t,Engine){
  const f=owner(t,Engine),{e}=f;
  const plain=state(e),initial=capture(e);assert.deepEqual(initial,literal(W));pick(f);retained(e,false,false);
  e.resize(W2,H);retained(e,false,false);const wide=capture(e);assert.deepEqual(wide,literal(W2));pick(f);
  e.resize(W,H);perspective(e,ROLL);retained(e,true,false);
  ortho(e);retained(e,true,true);const bounds=e.camera.getOrthographicBounds();assert.ok(bounds);
  e.resize(W2,H);retained(e,true,true);assert.deepEqual(e.camera.getOrthographicBounds(),bounds);
  e.resize(W,H);perspective(e);
  assert.deepEqual(state(e).glb,plain.glb);assert.equal(state(e).json,plain.json);assert.deepEqual(capture(e),initial);pick(f);
  return {...f,initial,gold:{initial:measure(initial),wide:measure(wide),rows:5}};
}
function requireApi(f,Raw,entry,kind){
  const {e,initial,gold}=f,types=[typeof e.camera[API],typeof Raw.prototype[RAW]];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,["undefined","undefined"]);
  const before=state(e);assert.throws(()=>e.camera[API](),TypeError);assert.deepEqual(state(e),before);
  assert.deepEqual(capture(e),initial);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});
  assert.fail("R84_VIEW_MATRIX_REQUIRED");
}
function arrays(v){
  assert.deepEqual(Object.keys(v).sort(),["projection","view","viewProjection"]);
  const out=[v.view,v.projection,v.viewProjection];
  for(const a of out){assert.ok(a instanceof Float32Array);assert.equal(a.length,16);assert.ok(a.every(Number.isFinite));assert.ok(a.buffer instanceof ArrayBuffer);}
  assert.equal(new Set(out.map(x=>x.buffer)).size,3,"three individually owned matrix arrays");
  return out;
}
function verify(e,Raw,rolled,orthographic){
  const before=state(e),original=Raw.prototype[RAW],raw=[];
  try{
    Raw.prototype[RAW]=function(r){const v=original.call(this,r);assert.ok(r instanceof Uint32Array);assert.ok(v instanceof Float32Array);assert.equal(v.length,48);raw.push({region:[...r],value:v});return v;};
    const f=e.camera[API](),crop=e.camera[API](region(e)),same=e.camera[API](fullRegion(e));
    const fa=arrays(f),ca=arrays(crop),sa=arrays(same);
    const r=region(e);assert.deepEqual(raw.map(x=>x.region),[[],[r.x,r.y,r.width,r.height],[0,0,e.width,e.height]]);
    for(const [i,v] of [f,crop,same].entries()){
      const a=arrays(v),b=expected(e,rolled,orthographic,i===1);
      for(const [j,k] of ["view","projection","viewProjection"].entries()){
        close(a[j],b[k],4e-6);assert.deepEqual(a[j],raw[i].value.slice(16*j,16*j+16));
      }
    }
    assert.deepEqual(fa,sa);assert.deepEqual(fa[0],ca[0]);
    for(let c=0;c<4;c++)for(const row of [2,3])assert.ok(Object.is(fa[1][4*c+row],ca[1][4*c+row]));
    const world=(x,y,z)=>rolled?[y,-x,z]:[x,y,z];
    for(const z of [7,-9]){
      const depth=z===7?0:1,d=8-z;
      const a=orthographic?world(0,1,z):world(-d*e.width/H/2,0,z);
      const b=orthographic?world(2,2.5,z):world(d*e.width/H/2,d,z);
      close(point(crop.viewProjection,a),[-1,-1,depth]);close(point(crop.viewProjection,b),[1,1,depth]);
      for(const [w,local] of [[a,[0,H/2]],[b,[e.width/2,0]]]){
        const p=e.camera.toScreen(w);assert.ok(p);close([p.x-r.x,p.y-r.y],local,2e-4);
      }
    }
    const v=f.view[0];f.view[0]=99;assert.notEqual(raw[0].value[0],99);raw[2].value[0]=88;assert.equal(same.view[0],v);
    assert.equal(e.camera[API]().view[0],v);assert.deepEqual(state(e),before);
  }finally{Raw.prototype[RAW]=original;}
  retained(e,rolled,orthographic);
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R84 retained camera projection rays resize and complete pixels",t=>{
    const f=controls(t,Engine);mark({entry,case:"control",gold:f.gold,legacyRows:5,existingRays:true,existingInverse:true,rawPicks:true,completeRgba:true,glbJsonExact:true,noRenderQuery:true});
  });
  test(entry+": R84 perspective full and cropped matrices exact owned packet",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"perspective");
    const plain=state(e);verify(e,Raw,false,false);assert.deepEqual(capture(e),f.initial);
    e.resize(W2,H);verify(e,Raw,false,false);assert.deepEqual(capture(e),literal(W2));
    e.resize(W,H);perspective(e,ROLL);verify(e,Raw,true,false);perspective(e);
    assert.deepEqual(state(e).glb,plain.glb);assert.equal(state(e).json,plain.json);assert.deepEqual(capture(e),f.initial);pick(f);
    mark({entry,case:"perspective",gold:f.gold,rows:3,fullCropExact:true,rawPacketFloats:48,threeOwnedArrays:true,nearFar:true,rolled:true,resize:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R84 asymmetric orthographic crop preserves authored pose and depth",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"ortho");const plain=state(e);
    ortho(e);verify(e,Raw,true,true);const full=arrays(e.camera[API]());
    e.resize(W2,H);verify(e,Raw,true,true);assert.deepEqual(arrays(e.camera[API]()),full);
    e.resize(W,H);perspective(e);verify(e,Raw,false,false);assert.deepEqual(state(e).glb,plain.glb);assert.equal(state(e).json,plain.json);
    assert.deepEqual(capture(e),f.initial);pick(f);
    mark({entry,case:"ortho",gold:f.gold,rows:2,asymmetric:true,crop:true,depthRowsExact:true,fullResizeExact:true,threeOwnedArrays:true,completeRgba:true,noRenderQuery:true});
  });
  test(entry+": R84 malformed region packet and disposed owner denials",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");const before=state(e),original=Raw.prototype[RAW];
    let calls=0,coercions=0,metadataReads=0,actual;
    const hostile={valueOf(){coercions++;return 0;},toString(){coercions++;return "0";}},goodRegion=region(e);
    const invalid=[null,1,"crop",[],{},...["x","y","width","height"].flatMap(k=>[-1,.5,NaN,Infinity,2**32,"1",null,undefined,hostile,1n,Symbol(),new Number(1)].map(v=>({...goodRegion,[k]:v})))];
    try{
      Raw.prototype[RAW]=function(r){calls++;actual=original.call(this,r);return actual;};
      for(const r of invalid)assert.throws(()=>e.camera[API](r));
      assert.equal(calls,0);assert.equal(coercions,0);
      const reads=[],one={};
      for(const k of ["x","y","width","height"])Object.defineProperty(one,k,{get(){reads.push(k);return reads.filter(v=>v===k).length===1?goodRegion[k]:999;}});
      const owned=e.camera[API](one);assert.deepEqual(reads,["x","y","width","height"]);assert.equal(calls,1);
      const packet=actual.slice(),oa=arrays(owned);oa[0][0]=99;assert.notEqual(actual[0],99);
      for(const r of [{...goodRegion,width:0},{...goodRegion,height:0},{x:W,y:0,width:1,height:1},{x:0,y:H,width:1,height:1},{x:W-1,y:0,width:2,height:1},{x:0,y:H-1,width:1,height:2},{x:0xffffffff,y:0,width:2,height:1}])assert.throws(()=>e.camera[API](r));
      // Actual native camera representation denials are distinct from JS input denials.
      assert.deepEqual(arrays(e.camera[API]({x:0,y:0,width:1,height:1})).map(a=>a.length),[16,16,16]);
      assert.deepEqual(arrays(e.camera[API]({x:W-1,y:H-1,width:1,height:1})).map(a=>a.length),[16,16,16]);
      const altered=(i,v)=>{const p=packet.slice();p[i]=v;return p;};
      const shared=new Float32Array(new SharedArrayBuffer(48*4));shared.set(packet);
      const detached=packet.slice();structuredClone(detached.buffer,{transfer:[detached.buffer]});
      const badPackets=[Array.from(packet),Float64Array.from(packet),packet.slice(0,47),Float32Array.from([...packet,0]),altered(0,NaN),altered(17,Infinity),altered(47,-Infinity),new Proxy(packet,{}),shared,detached];
      for(const p of badPackets){Raw.prototype[RAW]=()=>p;assert.throws(()=>e.camera[API](goodRegion));}
      const storage=vm.runInNewContext("new Float32Array(50)");storage[0]=777;storage.set(packet,1);storage[49]=888;
      const foreign=storage.subarray(1,49);foreign[0]=-0;
      for(const k of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(foreign,k,{get(){metadataReads++;throw Error("own metadata");}});
      Raw.prototype[RAW]=()=>foreign;const held=arrays(e.camera[API](goodRegion));assert.ok(Object.is(held[0][0],-0));
      assert.deepEqual([...held[1]],[...packet.slice(16,32)]);assert.deepEqual([...held[2]],[...packet.slice(32,48)]);
      storage[1]=123;assert.ok(Object.is(held[0][0],-0));assert.equal(metadataReads,0);
      Raw.prototype[RAW]=function(r){calls++;return original.call(this,r);};
      const dead=owner(t,Engine).e,facade=dead.camera;dead.dispose();const frozenCalls=calls;
      assert.throws(()=>facade[API](),/disposed/i);assert.equal(calls,frozenCalls);
      const reentrant=owner(t,Engine).e,seen=[];
      const getterRegion={get x(){seen.push("x");reentrant.dispose();return 0;},get y(){seen.push("y");return 0;},get width(){seen.push("width");return 1;},get height(){seen.push("height");return 1;}};
      assert.throws(()=>reentrant.camera[API](getterRegion),/disposed/i);assert.deepEqual(seen,["x"]);assert.equal(calls,frozenCalls);
      assert.deepEqual(state(e),before);
      ortho(e);e.resize(10_000_000,1);const wide=state(e);
      assert.throws(()=>e.camera[API]({x:0,y:0,width:1,height:1}));arrays(e.camera[API]());assert.deepEqual(state(e),wide);
      e.resize(W,H);perspective(e);retained(e,false,false);assert.deepEqual(capture(e),f.initial);pick(f);
    }finally{Raw.prototype[RAW]=original;}
    mark({entry,case:"denials",gold:f.gold,invalidJs:53,invalidJsRawCalls:0,coercions:0,readEachOnce:true,invalidBounds:7,legalEdgeRegions:2,malformedPackets:10,foreignOffsetOwned:true,signedZero:true,metadataReads:0,disposedRawCalls:0,reentrantLaterReads:0,representationDenial:true,atomic:true,completeRgba:true});
  });
}
