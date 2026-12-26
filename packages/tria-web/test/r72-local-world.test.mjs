// R72 test-first: synchronous checked authored node point conversions.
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

const W=96,H=72,P=[1,-2,4],MIRROR=[9,-14,-7],SHEAR=[13.24,5.36,41],EDIT=[17.24,4.36,42];
const MATRIX=[0,-4,0,0,0,0,16,0,1,0,0,0,5,-10,25,1];
const SHEAR_MATRIX=[.56,3.84,0,0,-3.84,2.24,0,0,0,0,4,0,5,6,25,1];
const PUBLIC=["localToWorld","worldToLocal"];
const RAW=["node_local_to_world","node_world_to_local"];
const MAX=3.4028234663852886e38;
const mark=o=>console.log("R72_LOCAL_WORLD "+JSON.stringify(o));
const capture=e=>Buffer.from(e.renderCpu());
const hash=b=>createHash("sha256").update(b).digest("hex");
const pixel=(b,x,y)=>[...b.subarray((y*W+x)*4,(y*W+x)*4+4)];
function near(actual,expected){
  assert.equal(actual.length,expected.length);
  for(let i=0;i<expected.length;i++)assert.ok(Number.isFinite(actual[i])&&
    Math.abs(actual[i]-expected[i])<=2e-5*Math.max(1,Math.abs(expected[i])),
    "point/matrix component "+i+": "+actual[i]+" != "+expected[i]);
}
// Independently apply existing public worldMatrix in JS, not the new point APIs.
const apply=(m,p)=>[0,1,2].map(i=>m[i]*p[0]+m[4+i]*p[1]+m[8+i]*p[2]+m[12+i]);
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  return e;
}
function fixture(t,Engine){
  const e=owner(t,Engine),g=e.geometries.create({positions:[-.65,-.65,0,.65,-.65,0,0,.65,0],indices:[0,1,2]});
  const mat=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  const mesh=e.scene.addMesh("visible reference",g,mat);
  const parent=e.scene.addGroup("reflected parent",{position:[3,-2,1],rotation:[0,0,1,0],scale:[-2,4,8]});
  const child=e.scene.addGroup("cyclic child",{parent,position:[1,2,3],rotation:[.5,.5,.5,.5],scale:[1,2,.5]});
  const shearParent=e.scene.addGroup("nonuniform parent",{position:[3,-2,1],scale:[2,4,8]});
  const shearChild=e.scene.addGroup("rotated child",{parent:shearParent,position:[1,2,3],rotation:[0,0,.6,.8],scale:[1,2,.5]});
  return {e,mesh,parent,child,shearParent,shearChild};
}
function snapshot(e){
  return {ids:e.scene.ids(),json:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry()};
}
function rendered(f){
  const b=capture(f.e);
  assert.equal(b.length,W*H*4);assert.deepEqual(pixel(b,48,36),[255,0,0,255]);
  assert.deepEqual(pixel(b,0,0),[0,0,0,255]);assert.equal(f.e.pick(0,0)?.nodeId,f.mesh);
  return b;
}
function control(t,Engine){
  const f=fixture(t,Engine),{e}=f,b=rendered(f),state=snapshot(e);
  assert.equal(state.ids.length,5);
  const m=e.scene.worldMatrix(f.child),s=e.scene.worldMatrix(f.shearChild);
  near(m,MATRIX);near(s,SHEAR_MATRIX);near(apply(m,P),MIRROR);near(apply(s,P),SHEAR);
  near(e.scene.worldPosition(f.child),[5,-10,25]);
  near(e.scene.worldPosition(f.parent),[3,-2,1]);
  assert.deepEqual(snapshot(e),state);
  e.scene.setPosition(f.shearParent,7,-3,2);
  near(apply(e.scene.worldMatrix(f.shearChild),P),EDIT);
  e.scene.setPosition(f.shearParent,3,-2,1);
  assert.equal(e.exportSceneJson(),state.json);assert.deepEqual(rendered(f),b);
  const gold={matrix:MATRIX,shearMatrix:SHEAR_MATRIX,input:P,mirror:MIRROR,shear:SHEAR,edited:EDIT,
    rgbaSha256:hash(b),probes:[pixel(b,48,36),pixel(b,0,0)],nodes:5};
  return {...f,b,gold};
}
function requireApi(f,Raw,entry,kind){
  const {e,gold}=f,types=[...PUBLIC.map(n=>typeof e.scene[n]),...RAW.map(n=>typeof Raw.prototype[n])];
  if(types.every(x=>x==="function"))return;
  assert.deepEqual(types,Array(4).fill("undefined"),"only uniformly absent bridge, not partial setup");
  const before=snapshot(e);assert.throws(()=>e.scene[PUBLIC[0]](f.child,P),TypeError);
  assert.deepEqual(snapshot(e),before);assert.deepEqual(rendered(f),f.b);
  mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});
  assert.fail("R72_LOCAL_WORLD_REQUIRED");
}
function callBoth(e,id,p){return PUBLIC.map(name=>()=>e.scene[name](id,p));}

for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R72 independent current hierarchy and render controls",t=>{
    const f=control(t,Engine);
    mark({entry,case:"control",gold:f.gold,independentScalarMatrix:true,currentEdit:true,completeRgbaRetained:true,pickJson:true});
  });

  test(entry+": R72 checked local/world positions with current affine hierarchy",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"current");
    const before=snapshot(e);
    for(const [id,reference] of [[f.child,MIRROR],[f.shearChild,SHEAR]]){
      const input=[...P],a=e.scene.localToWorld(id,input),b=e.scene.worldToLocal(id,reference);
      assert.ok(Array.isArray(a)&&Array.isArray(b));near(a,reference);near(b,P);
      assert.notEqual(a,input);assert.notEqual(b,reference);assert.deepEqual(input,P);
      near(e.scene.worldToLocal(id,a),P);
      a[0]=123;b[1]=456;near(e.scene.localToWorld(id,P),reference);near(e.scene.worldToLocal(id,reference),P);
    }
    near(e.scene.localToWorld(f.parent,[0,0,0]),[3,-2,1]);near(e.scene.localToWorld(f.mesh,P),P);
    assert.deepEqual(snapshot(e),before);
    e.scene.setPosition(f.shearParent,7,-3,2);
    near(e.scene.localToWorld(f.shearChild,P),EDIT);near(e.scene.worldToLocal(f.shearChild,EDIT),P);
    e.scene.setPosition(f.shearParent,3,-2,1);
    assert.equal(e.exportSceneJson(),before.json);assert.deepEqual(Buffer.from(e.exportGlb({camera:false})),before.glb);
    assert.deepEqual(e.scene.ids(),before.ids);assert.deepEqual(rendered(f),f.b);
    mark({entry,case:"current",gold:f.gold,independentReflectionShear:true,currentEdit:true,bothDirections:true,
      ownedTuple:true,noRenderJsonGlbIdsRgbaRetained:true});
  });

  test(entry+": R72 fail-closed point boundary and singular forward",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    const singular=e.scene.addGroup("collapsed",{position:[3,4,5],scale:[0,2,3]});
    const large=e.scene.addGroup("large",{scale:[4,1,1]}),small=e.scene.addGroup("small",{scale:[.25,1,1]});
    const stale=e.scene.addGroup("retired");e.scene.remove(stale);
    assert.deepEqual(rendered(f),f.b);
    const before=snapshot(e),calls=[0,0],original=RAW.map(n=>Raw.prototype[n]);
    try{
      for(let i=0;i<RAW.length;i++)Raw.prototype[RAW[i]]=function(...args){calls[i]++;return original[i].apply(this,args);};
      const badPoints=[null,undefined,[],[1,2],[1,2,3,4],[NaN,0,0],[0,Infinity,0],[0,0,-Infinity],
        ["1",0,0],[1n,0,0],[1e100,0,0],{length:3,0:1,2:0}];
      for(const p of badPoints)for(const op of callBoth(e,f.child,p))assert.throws(op);
      const badIds=[NaN,-1,2**32,.5,"1"];
      for(const id of badIds)for(const op of callBoth(e,id,P))assert.throws(op);
      assert.deepEqual(calls,[0,0]);assert.deepEqual(snapshot(e),before);
      function oneRead(point){
        let reads=[0,0,0,0],iter=0;
        const value={get length(){reads[3]++;return 3;},
          get 0(){return ++reads[0]===1?point[0]:1000;},get 1(){return ++reads[1]===1?point[1]:1000;},
          get 2(){return ++reads[2]===1?point[2]:1000;},
          get [Symbol.iterator](){iter++;throw Error("caller iterator must not be consulted");}};
        return {value,check(){assert.deepEqual(reads,[1,1,1,1]);assert.equal(iter,0);}};
      }
      const p=oneRead(P),w=oneRead(MIRROR);
      near(e.scene.localToWorld(f.child,p.value),MIRROR);p.check();
      near(e.scene.worldToLocal(f.child,w.value),P);w.check();
      near(e.scene.localToWorld(singular,P),[3,0,17]);
      assert.throws(()=>e.scene.worldToLocal(singular,[3,0,17]));
      assert.throws(()=>e.scene.localToWorld(large,[MAX,0,0]));
      assert.throws(()=>e.scene.worldToLocal(small,[MAX,0,0]));
      for(const op of callBoth(e,stale,P))assert.throws(op);
      // A disposed owner must not reach native methods, even when a caller
      // getter disposes it during numeric tuple capture.
      const dead=owner(t,Engine);dead.dispose();
      const prev=[...calls];for(const op of callBoth(dead,f.child,P))assert.throws(op,/disposed/i);
      for(const name of PUBLIC){
        const dying=owner(t,Engine),id=dying.scene.addGroup("dying");
        const point={length:3,get 0(){dying.dispose();return 1;},1:2,2:3};
        assert.throws(()=>dying.scene[name](id,point),/disposed/i);
      }
      assert.deepEqual(calls,prev);
      assert.deepEqual(snapshot(e),before);
      // Malformed binding packets must not masquerade as valid tuples.
      for(let i=0;i<RAW.length;i++){
        const wrapped=Raw.prototype[RAW[i]];
        try{for(const packet of [new Float32Array(2),new Float32Array([0,NaN,0]),new Float32Array([0,0,0,0])]){
          Raw.prototype[RAW[i]]=()=>packet;
          assert.throws(()=>e.scene[PUBLIC[i]](f.child,P));
        }}finally{Raw.prototype[RAW[i]]=wrapped;}
      }
    }finally{for(let i=0;i<RAW.length;i++)Raw.prototype[RAW[i]]=original[i];}
    assert.deepEqual(snapshot(e),before);assert.deepEqual(rendered(f),f.b);
    mark({entry,case:"denials",gold:f.gold,invalidJsPoints:24,invalidJsIds:10,invalidJsRawCalls:0,
      readOnceIndicesLength:true,callerIteratorReads:0,singularForward:true,inverseRejected:true,overflow:2,stale:2,
      disposedRawCalls:0,reentrantDisposedRawCalls:0,malformedPackets:6,noRenderJsonGlbIdsRgbaRetained:true});
  });
}
