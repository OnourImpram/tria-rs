// R105 test first: normalized authored linear directions, never points or surface normals.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const API=["localDirectionToWorld","worldDirectionToLocal"],RAW=["node_local_direction_to_world","node_world_direction_to_local"];
const W=80,H=60,U32=0xffffffff,MAX=3.4028234663852886e38,MIN=2**-149,D=[1,2,3];
const mark=o=>console.log("R105_NODE_DIRECTION "+JSON.stringify(o));
const sha=b=>createHash("sha256").update(b).digest("hex");
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a];
const unit=a=>{const n=Math.hypot(...a);assert.ok(Number.isFinite(n)&&n>0);return a.map(v=>v/n);};
function near(actual,expected,eps=2e-6){
 assert.equal(actual.length,3);for(let i=0;i<3;i++)assert.ok(Number.isFinite(actual[i])&&Math.abs(actual[i]-expected[i])<=eps,JSON.stringify([actual,expected,i]));
}
function linear(m,d){return [0,1,2].map(i=>m[i]*d[0]+m[i+4]*d[1]+m[i+8]*d[2]);}
// Independent scalar inverse via columns and cofactors, not engine inverse or a normal transform.
function inverse(m,d){
 const a=[m[0],m[1],m[2]],b=[m[4],m[5],m[6]],c=[m[8],m[9],m[10]];
 const p=cross(b,c),q=cross(c,a),r=cross(a,b),det=dot(a,p);
 assert.ok(Number.isFinite(det)&&det!==0);
 return [dot(p,d)/det,dot(q,d)/det,dot(r,d)/det];
}
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function fixture(t,Engine){
 const e=owner(t,Engine);
 const g=e.geometries.create({positions:[0,0,0],indices:[0],topology:"points"});
 const m=e.materials.create({unlit:true,baseColor:[0,1,0,1]});
 const point=e.scene.addMesh("one green raw point",g,m);
 const identity=e.scene.addGroup("identity");assert.equal(identity,1);
 const mirrorParent=e.scene.addGroup("reflection",{position:[5,-2,9],scale:[2,3,-4]});
 const mirror=e.scene.addGroup("permuted hidden child",{parent:mirrorParent,position:[-1,2,3],rotation:[.5,.5,.5,.5],scale:[1,2,.5],visible:false});
 const shearParent=e.scene.addGroup("nonuniform parent",{position:[3,-2,1],scale:[2,4,8]});
 const shear=e.scene.addGroup("rotated child",{parent:shearParent,position:[1,2,3],rotation:[0,0,.6,.8],scale:[1,2,.5]});
 const far=e.scene.addGroup("large translation",{position:[2**30,0,0],scale:[.5,2,4]});
 return {e,point,identity,mirror,mirrorParent,shearParent,shear,far};
}
function frame(f){
 const want=Buffer.alloc(W*H*4);want.fill(Buffer.from([0,0,0,255]));want.set([0,255,0,255],4*(H/2*W+W/2));
 const actual=Buffer.from(f.e.renderCpu());assert.deepEqual(actual,want);assert.equal(f.e.pickRawPointPixel(W/2,H/2)?.nodeId,f.point);return actual;
}
function state(e){return {ids:e.scene.ids(),json:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry()};}
function controls(t,Engine){
 const f=fixture(t,Engine),{e}=f,initial=frame(f),before=state(e);
 assert.equal(e.scene.isVisible(f.mirror),false);
 near(e.scene.localToWorld(f.mirror,D),[6,7,-19]);
 near(e.scene.worldToLocal(f.mirror,[6,7,-19]),D);
 near(unit(linear(e.scene.worldMatrix(f.mirror),D)),unit([3,3,-16]));
 near(unit(inverse(e.scene.worldMatrix(f.mirror),[3,3,-16])),unit(D));
 const m=e.scene.worldMatrix(f.shear),want=unit(linear(m,D));
 near(e.scene.localToWorld(f.shear,D),[-2.12,14.32,37],4e-5);
 near(e.scene.worldToLocal(f.shear,[-2.12,14.32,37]),D,4e-5);
 near(unit(inverse(m,want)),unit(D));
 const normal=e.scene.localNormalToWorld(f.shear,D);
 assert.ok(Math.hypot(...normal.map((v,i)=>v-want[i]))>.1,"surface normal is not direction");
 const oldOrigin=e.scene.localToWorld(f.far,[0,0,0]),oldEnd=e.scene.localToWorld(f.far,[1,0,0]);
 assert.deepEqual(oldOrigin,[2**30,0,0]);assert.deepEqual(oldEnd,oldOrigin,"large translation erased a nonzero direction");
 near(unit(linear(e.scene.worldMatrix(f.far),[1,0,0])),[1,0,0]);
 assert.deepEqual(state(e),before);
 return {...f,initial,gold:{rgba:sha(initial),lostPointDifference:true,normalDistinct:true,matrixOracle:true,hidden:true,legacyPoints:true}};
}
function requireApi(f,Raw,entry,kind){
 const types=[...API.map(n=>typeof f.e.scene[n]),...RAW.map(n=>typeof Raw.prototype[n])];
 if(types.every(t=>t==="function"))return;
 assert.ok(types.every(t=>t==="undefined"),"partial R105 API is not the frozen old baseline");
 // A genuine old JavaScript invocation, distinct from assertions of future behavior.
 const before=state(f.e);for(const name of API)assert.throws(()=>f.e.scene[name](f.identity,D),TypeError);
 assert.deepEqual(state(f.e),before);assert.deepEqual(frame(f),f.initial);
 mark({entry,case:kind+"-absent",gold:f.gold,types,missingFacadeInvocations:2,unchanged:true});
 assert.fail("R105_NODE_DIRECTION_REQUIRED "+kind);
}
function both(f,id,d){
 const {e}=f,m=e.scene.worldMatrix(id),forward=unit(linear(m,d));
 const w=e.scene.localDirectionToWorld(id,d);near(w,forward);
 const l=e.scene.worldDirectionToLocal(id,w);near(l,unit(d));
 near(e.scene.worldDirectionToLocal(id,d),unit(inverse(m,d)));
 assert.ok(Array.isArray(w)&&Array.isArray(l));w[0]=99;l[1]=77;
 near(e.scene.localDirectionToWorld(id,d),forward);
 return forward;
}
function rawGroup(raw,position=[0,0,0],scale=[1,1,1]){
 return raw.add_node("raw direction",undefined,undefined,undefined,Float32Array.from([...position,0,0,0,1,...scale]),true);
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R105 retained point normal and authored matrix controls expose lost direction",t=>{
  const f=controls(t,Engine);mark({entry,case:"control",gold:f.gold});
 });
 test(entry+": R105 linear unit direction through reflection hierarchy shear and translation",t=>{
  const f=controls(t,Engine);requireApi(f,Raw,entry,"linear");const {e}=f,before=state(e);
  for(const id of [f.identity,f.mirror,f.shear,f.far])both(f,id,D);
  near(e.scene.localDirectionToWorld(f.mirror,D),unit([3,3,-16]));
  near(e.scene.localDirectionToWorld(f.far,[1,0,0]),[1,0,0]);
  assert.deepEqual(state(e),before);
  const old=both(f,f.shear,D);e.scene.setPosition(f.shearParent,-10,5,7);near(e.scene.localDirectionToWorld(f.shear,D),old);
  e.scene.setPosition(f.shearParent,3,-2,1);assert.deepEqual(state(e),before);
  e.scene.setScale(f.shearParent,-4,2,1);const changed=both(f,f.shear,D);assert.ok(Math.hypot(...changed.map((v,i)=>v-old[i]))>.1);
  e.scene.setScale(f.shearParent,2,4,8);assert.deepEqual(state(e),before);
  assert.deepEqual(frame(f),f.initial);mark({entry,case:"linear",gold:f.gold,referenceCases:4,inverseRoundTrips:true,liveParentScale:true,translationIndependent:true,ordinaryNormalRetained:true,owned:true,completeFrame:true,noRenderQuery:true});
 });
 test(entry+": R105 finite extrema and nonzero singular forward direction",t=>{
  const f=controls(t,Engine);requireApi(f,Raw,entry,"extremes");const {e}=f,before=state(e);
  for(const d of [[MAX,MAX,0],[MIN,MIN,0],[-MAX,MAX,MIN]])both(f,f.identity,d);
  const huge=e.scene.addGroup("max translation",{position:[MAX,0,0],scale:[.5,2,4]});
  const collapsed=e.scene.addGroup("collapsed",{position:[3,4,5],scale:[0,2,3]});
  const tiny=e.scene.addGroup("tiny",{scale:[MIN,1,1]});
  const snapshot=e.scene.ids().map(id=>[id,[...e.scene.worldMatrix(id)]]),telemetry=e.telemetry();
  assert.throws(()=>e.scene.worldToLocal(huge,[MAX,0,0]));
  both(f,huge,D);
  near(e.scene.localDirectionToWorld(collapsed,[1,1,0]),[0,1,0]);
  assert.throws(()=>e.scene.localDirectionToWorld(collapsed,[1,0,0]));
  assert.throws(()=>e.scene.worldDirectionToLocal(collapsed,[0,1,0]));
  near(e.scene.localDirectionToWorld(tiny,[1,0,0]),[1,0,0]);
  assert.throws(()=>e.scene.worldDirectionToLocal(tiny,[1,0,0]));
  assert.deepEqual(e.scene.ids().map(id=>[id,[...e.scene.worldMatrix(id)]]),snapshot);assert.deepEqual(e.telemetry(),telemetry);
  for(const id of [huge,collapsed,tiny])e.scene.remove(id);
  assert.deepEqual(e.exportSceneJson(),before.json);assert.deepEqual(frame(f),f.initial);
  mark({entry,case:"extremes",gold:f.gold,extremeInputs:3,maxTranslationDirection:true,failedPointInverseRetained:true,forwardCollapseNonzero:true,collapsedZeroDenied:true,singularInverseDenied:true,tinyForward:true,tinyInverseDenied:true,sceneUnchanged:true});
 });
 test(entry+": R105 checked direction transport owned output and malformed input denials",t=>{
  const f=controls(t,Engine);requireApi(f,Raw,entry,"denials");const {e}=f;
  const stale=e.scene.addGroup("retired");e.scene.remove(stale);const before=state(e);
  const raw=new Raw(W,H);t.after(()=>raw.free());const rid=rawGroup(raw),sing=rawGroup(raw,[0,0,0],[0,2,3]);
  const originals=RAW.map(n=>Raw.prototype[n]),calls=[0,0];let coercions=0,metadataReads=0;
  const hostile={valueOf(){coercions++;return 1;},toString(){coercions++;return "1";}};
  const invalidIds=[NaN,-1,U32+1,.5,"1",1n,Symbol(),new Number(1),hostile];
  const invalidDirections=[null,undefined,[],[1,2],[1,2,3,4],[NaN,0,0],[0,Infinity,0],[0,0,-Infinity],["1",0,0],[1n,0,0],[Symbol(),0,0],[new Number(1),0,0],[hostile,0,0],[0,hostile,0],[0,0,hostile],[MAX*2,0,0],[Number.MIN_VALUE,1,0],[0,0,0],[-0,0,0],{length:3,0:1,2:0}];
  const hook=()=>RAW.forEach((name,i)=>{Raw.prototype[name]=function(...args){calls[i]++;return originals[i].apply(this,args);};});
  try{
   hook();for(const d of invalidDirections)for(const api of API)assert.throws(()=>e.scene[api](f.identity,d));for(const id of invalidIds)for(const api of API)assert.throws(()=>e.scene[api](id,D));
   assert.deepEqual(calls,[0,0]);assert.equal(coercions,0);
   for(const api of API){
    let seen=[0,0,0,0],iter=0;const once={get length(){seen[3]++;return 3;},get 0(){return ++seen[0]===1?1:99;},get 1(){return ++seen[1]===1?2:99;},get 2(){return ++seen[2]===1?3:99;},get [Symbol.iterator](){iter++;throw Error("iterator");}};
    near(e.scene[api](f.identity,once),unit(D));assert.deepEqual(seen,[1,1,1,1]);assert.equal(iter,0);assert.throws(()=>e.scene[api](stale,D));
   }
   for(let i=0;i<2;i++){
    const api=API[i],name=RAW[i];let got;Raw.prototype[name]=function(...args){got=originals[i].apply(this,args);return got;};
    const result=e.scene[api](f.identity,D);assert.ok(got instanceof Float32Array);near(result,unit(D));const good=Float32Array.from(got);
    result[0]=99;near(got,unit(D));got[1]=88;near(e.scene[api](f.identity,D),unit(D));
    const bad=(j,v)=>{const x=good.slice();x[j]=v;return x;};
    const shared=new Float32Array(new SharedArrayBuffer(12));shared.set(good);const detached=good.slice();structuredClone(detached.buffer,{transfer:[detached.buffer]});
    const malformed=[Array.from(good),Float64Array.from(good),good.slice(0,2),Float32Array.from([...good,0]),bad(0,NaN),bad(1,Infinity),bad(2,-Infinity),new Proxy(good,{}),shared,detached,new Float32Array(3),Float32Array.from([2,0,0])];
    for(const packet of malformed){Raw.prototype[name]=()=>packet;assert.throws(()=>e.scene[api](f.identity,D));}
    const view=runInNewContext("new Float32Array([99,...values,88]).subarray(1,4)",{values:Array.from(good)});
    for(const key of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(view,key,{get(){metadataReads++;throw Error("metadata");}});
    Raw.prototype[name]=()=>view;const held=e.scene[api](f.identity,D);near(held,unit(D));view[0]=77;near(held,unit(D));
    Raw.prototype[name]=originals[i];near(raw[name](rid,Float32Array.from(D)),unit(D));
    for(const d of [new Float32Array(0),new Float32Array(2),Float32Array.from([1,2,3,4]),Float32Array.from([NaN,0,0]),new Float32Array(3)])assert.throws(()=>raw[name](rid,d));
   }
   assert.equal(metadataReads,0);near(raw[RAW[0]](sing,Float32Array.from([1,1,0])),[0,1,0]);assert.throws(()=>raw[RAW[0]](sing,Float32Array.from([1,0,0])));assert.throws(()=>raw[RAW[1]](sing,Float32Array.from([0,1,0])));
   hook();const count=[...calls];
   for(const api of API){
    let later=0;const dead=owner(t,Engine),id=dead.scene.addGroup("disposed"),facade=dead.scene;dead.dispose();assert.throws(()=>facade[api](id,D),/disposed/i);
    const dying=owner(t,Engine),a=dying.scene.addGroup("dispose in length");assert.throws(()=>dying.scene[api](a,{get length(){dying.dispose();return 3;},get 0(){later++;return 1;},1:2,2:3}),/disposed/i);
    const dying2=owner(t,Engine),b=dying2.scene.addGroup("dispose in component");assert.throws(()=>dying2.scene[api](b,{length:3,get 0(){dying2.dispose();return 1;},get 1(){later++;return 2;},2:3}),/disposed/i);assert.equal(later,0);
   }
   assert.deepEqual(calls,count);
   for(let i=0;i<2;i++){
    const dying=owner(t,Engine),id=dying.scene.addGroup("dispose in native return");
    Raw.prototype[RAW[i]]=()=>{dying.dispose();return Float32Array.from(unit(D));};
    assert.throws(()=>dying.scene[API[i]](id,D),/disposed/i);
    Raw.prototype[RAW[i]]=originals[i];
   }
   assert.deepEqual(state(e),before);
  }finally{RAW.forEach((name,i)=>{Raw.prototype[name]=originals[i];});}
  assert.deepEqual(frame(f),f.initial);
  mark({entry,case:"denials",gold:f.gold,invalidJsDirections:40,invalidJsIds:18,invalidJsRawCalls:0,coercions:0,readOnce:true,malformedPackets:24,metadataReads:0,foreignOffsetOwned:true,nativeInputDenials:10,staleDenials:2,singularRawDenials:2,disposedRawCalls:0,disposedDuringRawReturn:2,laterGetterReadsAfterDispose:0,unchanged:true,completeFrame:true});
 });
}
