// R64 test-first additive snapshot overload, not a previously missing setter.
// Real base and asset-capable CPU WASM; independent authored references.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const W=96,H=80,EYE=4,FOV=.9;
const OLD=Object.freeze({position:Object.freeze([-.625,-.0625,0]),rotation:Object.freeze([0,0,0,1]),scale:Object.freeze([1,1,1])});
const NEXT=Object.freeze({position:Object.freeze([.125,.0625,0]),rotation:Object.freeze([0,0,1,0]),scale:Object.freeze([-.75,1.25,1])});
const TRI=[-.28,-.24,0,.28,-.24,0,0,.3,0],N=[0,0,1,0,0,1,0,0,1];
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const METHOD="setTransform",RAW="set_node_transform";
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R64_TRANSFORM_SNAPSHOT "+JSON.stringify(o));
const same=(a,b)=>assert.deepEqual(a,b);
const near=(a,b)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>assert.ok(Math.abs(v-b[i])<2e-6,String(a)+" vs "+String(b)));};
const xy=(x,y)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
const flat=t=>[...t.position,...t.rotation,...t.scale];
function fixture(t,Engine,pose=OLD){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  const s=e.scene,g=e.geometries.create({positions:TRI,normals:N});
  const red=e.materials.create({unlit:true,baseColor:[1,0,0],doubleSided:true});
  const green=e.materials.create({unlit:true,baseColor:[0,1,0],doubleSided:true});
  const parent=s.addGroup("parent",{position:[.25,.125,0],scale:2});
  const group=s.addGroup("selection",{parent,...pose});
  const mesh=s.addMesh("triangle",g,red,{parent:group});
  const peer=s.addMesh("unrelated",g,green,{position:[1.65,-.6,0],scale:.6});
  const hidden=s.addGroup("hidden zero-scale control",{parent,visible:false});
  s.setShadows(mesh,{cast:false,receive:true});
  return {e,s,g,red,green,parent,group,mesh,peer,hidden};
}
function frame(f,next){
  const b=Buffer.from(f.e.renderCpu());assert.equal(b.length,W*H*4);
  const probes=[[-1,0,next?null:f.mesh,next?BLACK:RED],[.5,.25,next?f.mesh:null,next?RED:BLACK],[1.65,-.6,f.peer,GREEN]];
  const colors=[];
  for(const [x,y,id,c] of probes){
    const [px,py]=xy(x,y),at=4*(py*W+px),pixel=[...b.subarray(at,at+4)];
    same(pixel,c);colors.push(pixel);
    const hit=f.e.pickPixel(px,py);
    if(id===null)assert.equal(hit,null);
    else {assert.equal(hit?.nodeId,id);assert.equal(hit?.primitive.kind,"triangle");}
  }
  same([...b.subarray(0,4)],BLACK);assert.equal(f.e.pickPixel(0,0),null);
  return {bytes:b,summary:{sha256:sha(b),probes:colors}};
}
function sameFrame(a,b){same(a.bytes,b.bytes);same(a.summary,b.summary);}
function retained(f){
  const {e,s}=f,ids=s.ids();
  const {frame_count,...telemetry}=e.telemetry(); // Drawing a proof frame increments only this counter.
  return {ids,roots:s.children(),nodes:ids.map(id=>s.get(id)),scene:e.exportSceneJson(),
    mesh:e.geometries.readMesh(f.g),materials:[e.materials.get(f.red),e.materials.get(f.green)],telemetry};
}
function references(t,Engine){
  const f=fixture(t,Engine),r0=fixture(t,Engine),r1=fixture(t,Engine,NEXT);
  const before=frame(f,false),old=frame(r0,false),next=frame(r1,true);
  sameFrame(before,old);assert.notDeepEqual(before.bytes,next.bytes);
  function matrices(x,changed){
    const expected=changed?[1.5,0,0,0,0,-2.5,0,0,0,0,2,0,.5,.25,0,1]:
      [2,0,0,0,0,2,0,0,0,0,2,0,-1,0,0,1];
    near(x.s.worldMatrix(x.group),expected);near(x.s.worldMatrix(x.mesh),expected);
    same(x.s.getTransform(x.group),changed?NEXT:OLD);
    same(x.s.getParent(x.group),x.parent);same(x.s.children(x.group),[x.mesh]);
    same(x.s.getTransform(x.mesh),{position:[0,0,0],rotation:[0,0,0,1],scale:[1,1,1]});
    same(x.s.getGeometries(x.mesh),[x.g]);same(x.s.getMaterials(x.mesh),[x.red]);
    same(x.s.getMaterials(x.peer),[x.green]);same(x.s.getShadows(x.mesh),{cast:false,receive:true});
  }
  matrices(f,false);matrices(r0,false);matrices(r1,true);
  return {f,r0,r1,before,next,matrices};
}
function rawSpy(Raw,run){
  const original=Raw.prototype[RAW];assert.equal(typeof original,"function");
  const calls=[];let block=false;
  Raw.prototype[RAW]=function(...args){
    calls.push(args);if(block)throw Error("R64 unsafe raw call after owner disposal");
    return original.apply(this,args);
  };
  try{return run(calls,value=>{block=value;});}finally{Raw.prototype[RAW]=original;}
}
function projected(r){return {before:r.before.summary,next:r.next.summary,analyticHierarchy:true,independentFullReference:true};}
// Only classify the exact old unsupported snapshot argument. No missing raw
// method, arbitrary exception, fixture failure, crash or skip counts as red.
function applyFirst(entry,which,r,calls,snapshot=NEXT){
  const {f}=r,s=f.s,prior=retained(f),n=calls.length;
  let result;
  try{result=s[METHOD](f.group,snapshot);}
  catch(error){
    if(!(error instanceof TypeError)||!/^\x60position\x60 is .*expected 3 numbers$/.test(error.message))throw error;
    same(calls.length,n);same(retained(f),prior);sameFrame(frame(f,false),r.before);
    mark({entry,case:which+"-old-unsupported",...projected(r),existingMethod:typeof s[METHOD],
      nativeMethod:"function",errorClass:error.name,errorMessage:error.message,rawCalls:0,unchanged:true});
    assert.fail("R64_SNAPSHOT_OVERLOAD_REQUIRED");
  }
  same(result,s);same(calls.length,n+1);same(calls[n],[f.group,...flat(NEXT)]);
  r.matrices(f,true);sameFrame(frame(f,true),r.next);
  // Scene topology/transform/bindings/stable telemetry exact independent scene.
  same(retained(f),retained(r.r1));
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R64 legacy positional and raw validation control",t=>{
    const r=references(t,Engine),{f}=r,s=f.s;assert.equal(typeof s[METHOD],"function");
    rawSpy(Raw,calls=>{
      same(s[METHOD](f.group,NEXT.position,NEXT.rotation,NEXT.scale),s);
      same(calls,[[f.group,...flat(NEXT)]]);
      r.matrices(f,true);sameFrame(frame(f,true),r.next);same(retained(f),retained(r.r1));
      // Invalid later components must not partially move the node.
      const stable=retained(f);
      assert.throws(()=>s[METHOD](f.group,OLD.position,[0,0,0,0],OLD.scale),/rotation/);
      same(calls.length,2);same(retained(f),stable);sameFrame(frame(f,true),r.next);
      // Existing structural array-like positional support and default reset.
      const p=runInNewContext("({0:-.625,1:-.0625,2:0,length:3})");
      same(s[METHOD](f.group,p),s);same(calls.length,3);same(calls[2],[f.group,...flat(OLD)]);
      r.matrices(f,false);sameFrame(frame(f,false),r.before);
      // Keep the specifically documented old numeric tuple rejection behavior.
      let reads=0;const legacy=[0,0,0];Object.defineProperty(legacy,"0",{get:()=>reads++?"8":0});
      assert.throws(()=>s[METHOD](f.group,legacy),TypeError);same(calls.length,3);assert.equal(reads,2);
      r.matrices(f,false);
      same(s[METHOD](f.hidden,[2,0,0],[0,0,0,2],[1,0,-2]),s);
      same(s.getTransform(f.hidden),{position:[2,0,0],rotation:[0,0,0,2],scale:[1,0,-2]});
      mark({entry,case:"control",...projected(r),positionalRawCalls:4,legacyDefaultReset:true,
        legacyArrayLike:true,legacyGetterRejection:true,nativeAtomicRotationReject:true,authoredZeroNegativeScale:true});
    });
  });
  test(entry+": R64 snapshot setter restores complete local pose and resources",t=>{
    const r=references(t,Engine),{f}=r,s=f.s;
    const oldSnapshot=s.get(f.group).transform,newSnapshot=r.r1.s.getTransform(r.r1.group);
    rawSpy(Raw,calls=>{
      applyFirst(entry,"restore",r,calls,newSnapshot);
      same(s[METHOD](f.group,oldSnapshot),s);same(calls[1],[f.group,...flat(OLD)]);
      r.matrices(f,false);sameFrame(frame(f,false),r.before);same(retained(f),retained(r.r0));
      same(s[METHOD](f.group,newSnapshot),s);same(calls[2],[f.group,...flat(NEXT)]);
      newSnapshot.position[0]=88;newSnapshot.rotation[2]=0;newSnapshot.scale[0]=7;
      r.matrices(f,true);sameFrame(frame(f,true),r.next);same(retained(f),retained(r.r1));
      same(oldSnapshot,OLD);
      // Resource IDs/ownership were not recreated or rebound.
      assert.throws(()=>f.e.geometries.remove(f.g),/still used/);
      assert.throws(()=>f.e.materials.remove(f.red),/still used/);
      mark({entry,case:"restore",...projected(r),rawCalls:3,oldRoundTripExact:true,
        snapshotNonAliasing:true,stableResources:true,stableNodeIdentity:true});
    });
  });
  test(entry+": R64 structural readonly snapshot reads declared values once",t=>{
    const r=references(t,Engine),{f}=r,s=f.s;
    rawSpy(Raw,calls=>{
      // First verify actual literal support separately from custom getters.
      applyFirst(entry,"getters",r,calls);
      same(s[METHOD](f.group,OLD),s);
      const propertyReads=[0,0,0],lengthReads=[0,0,0],elementReads=[[],[],[]];
      class Structural {
        get position(){return tuple(NEXT.position,0);}
        get rotation(){return tuple(NEXT.rotation,1);}
        get scale(){return tuple(NEXT.scale,2);}
      }
      function tuple(values,at){
        if(++propertyReads[at]!==1)throw Error("declared property reread");
        // Actual Array (accepted structural readonly tuple), deliberately
        // poison iteration and later number reads. Proxy adds a length count.
        const array=Array.from(values);
        for(let i=0;i<values.length;i++){
          elementReads[at][i]=0;
          Object.defineProperty(array,i,{get:()=>++elementReads[at][i]===1?values[i]:"unchecked"});
        }
        Object.defineProperty(array,Symbol.iterator,{value:()=>{throw Error("unchecked tuple iterator");}});
        return new Proxy(array,{get(target,key,receiver){if(key==="length")lengthReads[at]++;return Reflect.get(target,key,receiver);}});
      }
      const ownReads={position:0,rotation:0,scale:0};
      const built=new Structural();
      // The declared properties exist only as non-enumerable prototype getters.
      same(Object.keys(built),[]);same(s[METHOD](f.group,built),s);
      same(propertyReads,[1,1,1]);same(lengthReads,[1,1,1]);same(elementReads,[[1,1,1],[1,1,1,1],[1,1,1]]);
      same(calls.length,3);same(calls[2],[f.group,...flat(NEXT)]);
      r.matrices(f,true);sameFrame(frame(f,true),r.next);
      const own={};for(const key of Object.keys(OLD))
        Object.defineProperty(own,key,{get:()=>{ownReads[key]++;return OLD[key];},enumerable:false});
      same(s[METHOD](f.group,own),s);same(ownReads,{position:1,rotation:1,scale:1});
      same(calls.length,4);same(calls[3],[f.group,...flat(OLD)]);r.matrices(f,false);sameFrame(frame(f,false),r.before);
      mark({entry,case:"getters",...projected(r),rawCalls:4,propertyReads,lengthReads,elementReads,ownReads,
        noIterator:true,ownedValidatedScalars:true});
    });
  });
  test(entry+": R64 snapshot validation remains atomic and disposal cannot reach raw",t=>{
    const r=references(t,Engine),{f}=r,s=f.s,e=f.e;
    rawSpy(Raw,(calls,block)=>{
      applyFirst(entry,"denials",r,calls);
      const stale=s.addGroup("retired");s.remove(stale);
      const baseline=retained(f),n=calls.length;
      const invalid=[
        ()=>s[METHOD](-1,NEXT),()=>s[METHOD](.5,NEXT),()=>s[METHOD](NaN,NEXT),
        ()=>s[METHOD](f.group,{rotation:NEXT.rotation,scale:NEXT.scale}),
        ()=>s[METHOD](f.group,{position:[1,2],rotation:NEXT.rotation,scale:NEXT.scale}),
        ()=>s[METHOD](f.group,{...NEXT,rotation:[0,0,1]}),
        ()=>s[METHOD](f.group,{...NEXT,scale:[1,2,3,4]}),
        ()=>s[METHOD](f.group,{...NEXT,position:["8",0,0]}),
        ()=>s[METHOD](f.group,{...NEXT,scale:[1,null,1]}),
        ()=>s[METHOD](f.group,{...NEXT,parent:null}),
        ()=>s[METHOD](f.group,{...NEXT,scale:undefined}),
        ()=>s[METHOD](f.group,NEXT,[0,0,0,1]),
      ];
      for(const apply of invalid){assert.throws(apply,TypeError);same(calls.length,n);same(retained(f),baseline);}
      assert.throws(()=>s[METHOD](f.group,{...OLD,rotation:[0,0,0,0]}),/rotation/);
      same(calls.length,n+1);same(retained(f),baseline);
      assert.throws(()=>s[METHOD](stale,OLD),/nodeId/);same(calls.length,n+2);same(retained(f),baseline);
      // The stale/dead guard intercepts only actual raw call attempts; no
      // invocation on an invalid wasm pointer, including a getter that disposes.
      const closed=fixture(t,Engine),closedScene=closed.s,closedId=closed.group;closed.e.dispose();
      const reentrant=fixture(t,Engine),live=reentrant.s,id=reentrant.group;
      const during={get position(){reentrant.e.dispose();return OLD.position;},rotation:OLD.rotation,scale:OLD.scale};
      block(true);
      assert.throws(()=>closedScene[METHOD](closedId,NEXT),/disposed/i);
      assert.throws(()=>live[METHOD](id,during),/disposed/i);
      block(false);same(calls.length,n+2);
      // Independent engine remains live and receives a genuine native edit.
      same(s[METHOD](f.group,OLD),s);same(calls.length,n+3);
      r.matrices(f,false);sameFrame(frame(f,false),r.before);
      same(s[METHOD](f.group,NEXT),s);same(calls.length,n+4);
      r.matrices(f,true);sameFrame(frame(f,true),r.next);
      const singular={position:[2,0,0],rotation:[0,0,0,2],scale:[1,0,-2]};
      same(s[METHOD](f.hidden,singular),s);same(s.getTransform(f.hidden),singular);
      same(calls.length,n+5);sameFrame(frame(f,true),r.next);
      mark({entry,case:"denials",...projected(r),invalidDenied:12,invalidRawCalls:0,
        nativeInvalidRotationCalls:1,staleNativeCalls:1,disposedRawCalls:0,reentrantDisposedRawCalls:0,
        independentOwnerHealthy:true,zeroNegativeScaleExact:true,rejectionsAtomic:true,totalRawCalls:6});
    });
  });
}
