// R82 test-first: authored node normal conversion, not positions or posed geometry.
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
const W=80,H=60,API=["localNormalToWorld","worldNormalToLocal"],RAW=["node_local_normal_to_world","node_world_normal_to_local"];
const MIRROR=[9,-48,2],SHEAR=[1,2,3],POINT=[1,2,3],MP=[6,7,-19],SP=[-2.12,14.32,37],EP=[-15.12,21.32,43];
const MM=[0,3,0,0,0,0,-8,0,1,0,0,0,3,4,-3,1],SM=[.56,3.84,0,0,-3.84,2.24,0,0,0,0,4,0,5,6,25,1];
const MAX=3.4028234663852886e38,MIN=2**-149;
const hash=b=>createHash("sha256").update(b).digest("hex"),measure=b=>({bytes:b.length,sha256:hash(b)});
const mark=o=>console.log("R82_NORMAL_WORLD "+JSON.stringify(o));
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a];
const unit=a=>{const l=Math.hypot(...a);assert.ok(Number.isFinite(l)&&l>0);return a.map(v=>v/l);};
const MW=[2/7,3/7,6/7],SW=unit([-34,31,75]);
function near(a,b,eps=2e-5){assert.equal(a.length,b.length);for(let i=0;i<b.length;i++)assert.ok(Number.isFinite(a[i])&&Math.abs(a[i]-b[i])<=eps,JSON.stringify([a,b,i]));}
function linear(m,p){return [0,1,2].map(i=>m[i]*p[0]+m[i+4]*p[1]+m[i+8]*p[2]);}
// Independent scalar cofactor formula, including the determinant sign. The
// actual represented worldMatrix is old runtime data, not the new bridge.
function reference(m,n){const a=[...m.slice(0,3)],b=[...m.slice(4,7)],c=[...m.slice(8,11)],x=cross(b,c),y=cross(c,a),z=cross(a,b),d=dot(a,x);assert.ok(Number.isFinite(d)&&d!==0);return unit([0,1,2].map(i=>(n[0]*x[i]+n[1]*y[i]+n[2]*z[i])/d));}
function owner(t,Engine){const e=new Engine(W,H);t.after(()=>e.dispose());return e;}
function fixture(t,Engine){
  const e=owner(t,Engine);e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  const g=e.geometries.create({positions:[0,0,0],indices:[0],topology:"points"}),m=e.materials.create({unlit:true,baseColor:[0,1,0,1]});
  const marker=e.scene.addMesh("one green raw point",g,m);
  const mirrorParent=e.scene.addGroup("reflected parent",{position:[5,-2,9],scale:[2,3,-4]});
  const mirror=e.scene.addGroup("hidden cyclic child",{parent:mirrorParent,position:[-1,2,3],rotation:[.5,.5,.5,.5],scale:[1,2,.5],visible:false});
  const shearParent=e.scene.addGroup("nonuniform parent",{position:[3,-2,1],scale:[2,4,8]});
  const shear=e.scene.addGroup("rotated child",{parent:shearParent,position:[1,2,3],rotation:[0,0,.6,.8],scale:[1,2,.5]});
  return {e,marker,mirror,shearParent,shear};
}
function literal(){const b=Buffer.alloc(W*H*4);b.fill(Buffer.from([0,0,0,255]));b.set([0,255,0,255],4*(H/2*W+W/2));return b;}
const state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry()});
function frame(f){const b=Buffer.from(f.e.renderCpu());assert.deepEqual(b,literal());assert.equal(f.e.pickRawPointPixel(W/2,H/2)?.nodeId,f.marker);return b;}
function oldControls(f){const {e}=f;assert.equal(e.scene.ids().length,5);assert.equal(e.scene.isVisible(f.mirror),false);
  for(const [id,m,p,n,w] of [[f.mirror,MM,MP,MIRROR,MW],[f.shear,SM,SP,SHEAR,SW]]){
    const actual=e.scene.worldMatrix(id);near(actual,m);near(e.scene.localToWorld(id,POINT),p);near(e.scene.worldToLocal(id,p),POINT);near(reference(actual,n),w);
  }
  for(const tangent of [[16,3,0],[2,0,-9]])assert.ok(Math.abs(dot(MW,linear(MM,tangent)))<1e-12);
}
function controls(t,Engine){const f=fixture(t,Engine),{e}=f,initial=frame(f),before=state(e);oldControls(f);assert.deepEqual(state(e),before);
  e.scene.setPosition(f.shearParent,-10,5,7);near(e.scene.localToWorld(f.shear,POINT),EP);near(reference(e.scene.worldMatrix(f.shear),SHEAR),SW);
  e.scene.setPosition(f.shearParent,3,-2,1);assert.equal(e.exportSceneJson(),before.json);assert.deepEqual(Buffer.from(e.exportGlb({camera:false})),before.glb);assert.deepEqual(e.scene.ids(),before.ids);assert.deepEqual(frame(f),initial);
  return {...f,initial,gold:{rgba:measure(initial),points:5,normalReferences:3,tangentDots:2}};
}
function requireApi(f,Raw,entry,kind){const {e,initial,gold}=f,types=[...API.map(n=>typeof e.scene[n]),...RAW.map(n=>typeof Raw.prototype[n])];
  if(types.every(v=>v==="function"))return;
  assert.deepEqual(types,Array(4).fill("undefined"),"only uniformly absent normal conversion pair");const before=state(e);
  for(const n of API)assert.throws(()=>e.scene[n](f.mirror,MIRROR),{name:"TypeError",message:/is not a function/});
  assert.deepEqual(state(e),before);assert.deepEqual(frame(f),initial);mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});assert.equal(types[0],"function","R82_NORMAL_WORLD_REQUIRED");
}
function both(e,id,n,w){const input=[...n],a=e.scene[API[0]](id,input),b=e.scene[API[1]](id,w);assert.ok(Array.isArray(a)&&Array.isArray(b));
  near(a,w);near([Math.hypot(...a)],[1]);near(b,unit(n));near(e.scene[API[1]](id,a),unit(n));assert.deepEqual(input,n);assert.notEqual(a,input);assert.notEqual(b,w);a[0]=123;b[0]=456;near(e.scene[API[0]](id,n),w);near(e.scene[API[1]](id,w),unit(n));}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R82 retained authored hierarchy, point conversion and complete pixels",t=>{const f=controls(t,Engine);mark({entry,case:"control",gold:f.gold,legacyPointRows:5,scalarNormalReferences:3,hiddenGroup:true,tangentDots:2,translationEdit:true,rawPointPick:true,completeRgba:true,glbJsonExact:true,noRenderQuery:true});});
  test(entry+": R82 unit normal reflection shear translation and ownership",t=>{const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"hierarchy");const before=state(e);
    both(e,f.mirror,MIRROR,MW);both(e,f.shear,SHEAR,SW);both(e,f.marker,[0,3,4],[0,.6,.8]);
    const actual=e.scene[API[0]](f.mirror,MIRROR);for(const tangent of [[16,3,0],[2,0,-9]])assert.ok(Math.abs(dot(actual,linear(MM,tangent)))<2e-5);
    assert.deepEqual(state(e),before);e.scene.setPosition(f.shearParent,-10,5,7);both(e,f.shear,SHEAR,SW);near(e.scene.localToWorld(f.shear,POINT),EP);
    e.scene.setPosition(f.shearParent,3,-2,1);assert.equal(e.exportSceneJson(),before.json);assert.deepEqual(Buffer.from(e.exportGlb({camera:false})),before.glb);assert.deepEqual(e.scene.ids(),before.ids);assert.deepEqual(frame(f),f.initial);
    mark({entry,case:"hierarchy",gold:f.gold,rows:4,reflected:true,sheared:true,hiddenGroup:true,identityMesh:true,tangentDots:2,translationInvariant:true,bothDirections:true,owned:true,completeRgba:true,glbJsonExact:true,noRenderQuery:true});});
  test(entry+": R82 represented finite normal extremes without translation inverse",t=>{const f=controls(t,Engine);requireApi(f,Raw,entry,"extremes");const e=owner(t,Engine),huge=e.scene.addGroup("huge translation",{position:[MAX,0,0],scale:[.5,2,4]}),id=e.scene.addGroup("identity");
    const before={matrix:[...e.scene.worldMatrix(huge)],identity:[...e.scene.worldMatrix(id)],ids:e.scene.ids(),telemetry:e.telemetry()};
    assert.throws(()=>e.scene.worldToLocal(huge,[MAX,0,0]));both(e,huge,[1,1,1],unit([8,2,1]));for(const n of [[MAX,MAX,0],[MIN,MIN,0]])both(e,id,n,unit([1,1,0]));
    assert.deepEqual({matrix:[...e.scene.worldMatrix(huge)],identity:[...e.scene.worldMatrix(id)],ids:e.scene.ids(),telemetry:e.telemetry()},before);
    assert.deepEqual(frame(f),f.initial);mark({entry,case:"extremes",gold:f.gold,rows:3,translationInverseIgnored:true,pointInverseStillRejected:true,maxNormal:true,minSubnormalNormal:true,bothDirections:true,noRenderQuery:true,completeRgba:true});});
  test(entry+": R82 strict normal input packets owners and native denials",t=>{const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    const singular=e.scene.addGroup("collapsed",{position:[3,4,5],scale:[0,2,3]}),tiny=e.scene.addGroup("unrepresentable inverse",{scale:[MIN,1,1]}),stale=e.scene.addGroup("retired");e.scene.remove(stale);assert.deepEqual(frame(f),f.initial);const before=state(e);
    const originals=RAW.map(n=>Raw.prototype[n]),calls=[0,0];let coercions=0,metadataReads=0;const hostile={valueOf(){coercions++;return 1;},toString(){coercions++;return "1";}};
    const invalidN=[null,undefined,[],[1,2],[1,2,3,4],[NaN,0,0],[0,Infinity,0],[0,0,-Infinity],["1",0,0],[1n,0,0],[Symbol(),0,0],[new Number(1),0,0],[hostile,0,0],[0,hostile,0],[0,0,hostile],[MAX*2,0,0],[0,Number.MIN_VALUE,1],[0,0,0],[-0,0,0],{length:3,0:1,2:0}];
    const invalidId=[NaN,-1,2**32,.5,"1",1n,Symbol(),new Number(1),hostile];
    const launch=()=>{for(let i=0;i<2;i++)Raw.prototype[RAW[i]]=function(...args){calls[i]++;return originals[i].apply(this,args);};};
    try{launch();for(const n of invalidN)for(const api of API)assert.throws(()=>e.scene[api](f.mirror,n));for(const id of invalidId)for(const api of API)assert.throws(()=>e.scene[api](id,MIRROR));assert.deepEqual(calls,[0,0]);assert.equal(coercions,0);
      const oneRead=n=>{let reads=[0,0,0,0],iter=0;return {value:{get length(){reads[3]++;return 3;},get 0(){return ++reads[0]===1?n[0]:999;},get 1(){return ++reads[1]===1?n[1]:999;},get 2(){return ++reads[2]===1?n[2]:999;},get [Symbol.iterator](){iter++;throw Error("iterator");}},check(){assert.deepEqual(reads,[1,1,1,1]);assert.equal(iter,0);}};};
      const l=oneRead(MIRROR),r=oneRead(MW);near(e.scene[API[0]](f.mirror,l.value),MW);near(e.scene[API[1]](f.mirror,r.value),unit(MIRROR));l.check();r.check();
      for(const id of [singular,tiny,stale])for(const api of API)assert.throws(()=>e.scene[api](id,SHEAR));near(e.scene.localToWorld(singular,POINT),[3,8,14]);assert.throws(()=>e.scene.worldToLocal(singular,[3,8,14]));
      for(let i=0;i<2;i++){const args=[f.mirror,i===0?MIRROR:MW],expected=i===0?MW:unit(MIRROR);let actual;
        Raw.prototype[RAW[i]]=function(...a){const p=originals[i].apply(this,a);actual=p;return p;};const own=e.scene[API[i]](...args);assert.ok(actual instanceof Float32Array);near(actual,expected);near(own,expected);const good=actual.slice();own[0]=77;near(actual,expected);actual[0]=88;near(e.scene[API[i]](...args),expected);
        const bad=(j,v)=>{const x=good.slice();x[j]=v;return x;};const shared=new Float32Array(new SharedArrayBuffer(12));shared.set(good);const detached=good.slice();structuredClone(detached.buffer,{transfer:[detached.buffer]});
        const packets=[Array.from(good),Float64Array.from(good),good.slice(0,2),Float32Array.from([...good,0]),bad(0,NaN),bad(1,Infinity),bad(2,-Infinity),new Proxy(good,{}),shared,detached,new Float32Array(3),Float32Array.from([2,0,0])];for(const packet of packets){Raw.prototype[RAW[i]]=()=>packet;assert.throws(()=>e.scene[API[i]](...args));}
        const storage=Float32Array.from([999,...good,999]),view=storage.subarray(1,4);for(const k of ["length","byteLength","byteOffset","buffer"])Object.defineProperty(view,k,{get(){metadataReads++;throw Error("own metadata");}});Raw.prototype[RAW[i]]=()=>view;const held=e.scene[API[i]](...args);near(held,expected);storage[1]=123;near(held,expected);}
      assert.equal(metadataReads,0);launch();const count=[...calls];const dead=owner(t,Engine),facade=dead.scene;dead.dispose();for(const api of API)assert.throws(()=>facade[api](f.mirror,MIRROR),/disposed/i);
      for(const api of API){let later=0;const dying=owner(t,Engine),id=dying.scene.addGroup("dying length"),n={get length(){dying.dispose();return 3;},get 0(){later++;return 1;},1:2,2:3};assert.throws(()=>dying.scene[api](id,n),/disposed/i);assert.equal(later,0);
        const dying2=owner(t,Engine),id2=dying2.scene.addGroup("dying index"),n2={length:3,get 0(){dying2.dispose();return 1;},get 1(){later++;return 2;},2:3};assert.throws(()=>dying2.scene[api](id2,n2),/disposed/i);assert.equal(later,0);}
      assert.deepEqual(calls,count);assert.deepEqual(state(e),before);assert.deepEqual(frame(f),f.initial);
      const badWorld=owner(t,Engine),a=badWorld.scene.addGroup("large scale",{scale:[MAX,1,1]}),b=badWorld.scene.addGroup("invalid represented world",{parent:a,scale:[2,1,1]});assert.throws(()=>badWorld.scene.worldMatrix(b));const old={ids:badWorld.scene.ids(),local:badWorld.scene.getTransform(b),telemetry:badWorld.telemetry()};for(const api of API)assert.throws(()=>badWorld.scene[api](b,SHEAR));assert.deepEqual({ids:badWorld.scene.ids(),local:badWorld.scene.getTransform(b),telemetry:badWorld.telemetry()},old);
    }finally{for(let i=0;i<2;i++)Raw.prototype[RAW[i]]=originals[i];}
    mark({entry,case:"denials",gold:f.gold,invalidNormals:40,invalidIds:18,invalidJsRawCalls:0,coercions:0,readOnce:true,iteratorReads:0,nativeNodeDenials:6,invalidWorldDenials:2,malformedPackets:24,metadataReads:0,disposedRawCalls:0,reentrantDisposedRawCalls:0,laterGetterReadsAfterDispose:0,ownedRawOffset:true,singularPointForwardRetained:true,atomic:true,completeRgba:true,glbJsonExact:true});
  });
}
