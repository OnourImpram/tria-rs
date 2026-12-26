// R61 regression: validated indexed connectivity is a single-read snapshot.
// Each entry uses its actual WASM CPU renderer. "GPU-capable CPU" is not a GPU adapter.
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
const W=112,H=80,EYE=4,FOV=.9;
const P=[-.8,0,0,.8,0,0,0,.8,0,0,-.8,0];
const UP=[0,1,2],DOWN=[0,1,3],ALIAS=2**32+3;
const RED=[255,0,0,255],BLACK=[0,0,0,255];
const centers=[-1,1];
const sha=data=>createHash("sha256").update(data).digest("hex");
const mark=row=>console.log("R61_INDEX_SNAPSHOT "+JSON.stringify(row));
const point=(x,y)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
const same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);

function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function attached(e,id){
  const mat=e.materials.create({baseColor:[1,0,0,1],unlit:true,doubleSided:true});
  const nodes=centers.map((x,i)=>e.scene.addMesh("triangle "+i,id,mat,{position:[x,0,0]}));
  const f={e,g:e.geometries,id,nodes,mat};
  binding(f);return f;
}
function binding(f){
  assert.deepEqual(f.nodes.map(n=>f.e.scene.getGeometries(n)),[[f.id],[f.id]]);
  assert.deepEqual(f.nodes.map(n=>f.e.scene.getMaterials(n)),[[f.mat],[f.mat]]);
}
function fixture(t,Engine,indices){
  const e=owner(t,Engine);return attached(e,e.geometries.create({positions:P,indices}));
}
function stored(f,expected){
  const snapshot=f.g.readMesh(f.id);
  assert.ok(snapshot.positions instanceof Float32Array);
  assert.ok(snapshot.indices instanceof Uint32Array);
  assert.deepEqual(snapshot.positions,Float32Array.from(P));
  assert.equal(snapshot.topology,"triangles");
  assert.deepEqual([...snapshot.indices],expected);
  const info=f.g.info(f.id);assert.equal(info.vertices,4);assert.equal(info.indices,3);
  binding(f);return [...snapshot.indices];
}
function draw(f,upper){
  stored(f,upper?UP:DOWN);
  const rgba=Buffer.from(f.e.renderCpu());assert.equal(rgba.length,W*H*4);
  const probes=[];
  for(let n=0;n<centers.length;n++){
    for(const y of [.32,-.32]){
      const [px,py]=point(centers[n],y),at=4*(py*W+px);
      const visible=upper?y>0:y<0;
      const color=[...rgba.subarray(at,at+4)],hit=f.e.pickPixel(px,py);
      assert.deepEqual(color,visible?RED:BLACK);
      if(visible){
        assert.equal(hit?.nodeId,f.nodes[n]);
        assert.equal(hit?.primitive.kind,"triangle");
      }else assert.equal(hit,null);
      probes.push({at:[px,py],rgba:color,node:visible?n:null});
    }
  }
  assert.deepEqual([...rgba.subarray(0,4)],BLACK);assert.equal(f.e.pickPixel(0,0),null);
  return {rgba,probes};
}
function refs(t,Engine){
  // Literal reference geometry created independently with genuine typed u32 lists.
  // The fallback under test cannot influence these known native controls.
  const upper=draw(fixture(t,Engine,Uint32Array.from(UP)),true);
  const lower=draw(fixture(t,Engine,Uint32Array.from(DOWN)),false);
  assert.notDeepEqual(upper.rgba,lower.rgba);
  return {upper,lower,referenceUpper:sha(upper.rgba),referenceLower:sha(lower.rgba)};
}
function state(f){
  return {scene:f.e.exportSceneJson(),telemetry:f.e.telemetry(),nodes:f.e.scene.ids(),
    geometry:f.g.info(f.id),indices:[...f.g.readMesh(f.id).indices],
    materials:f.nodes.map(n=>f.e.scene.getMaterials(n)),
    geometries:f.nodes.map(n=>f.e.scene.getGeometries(n))};
}
function getterList(first=2,later=ALIAS){
  const list=[0,1,0];let reads=0;
  Object.defineProperty(list,"2",{get(){reads++;return reads===1?first:later;},enumerable:true});
  return {list,reads:()=>reads,iterators:()=>0};
}
function iteratorList(){
  const list=[0,1,2];let iterators=0;
  Object.defineProperty(list,Symbol.iterator,{value:function(){
    iterators++;return [0,1,ALIAS][Symbol.iterator]();
  }});
  return {list,reads:()=>0,iterators:()=>iterators};
}
function safeRawWitness(Raw,op,fn){
  const method=op==="create"?"create_geometry":"update_geometry";
  const original=Raw.prototype[method],calls=[];
  try{
    Raw.prototype[method]=function(...args){
      const indices=args[op==="create"?1:2];
      assert.ok(indices instanceof Uint32Array);
      const row=[...indices];calls.push(row);
      // Only the two independently proved native-valid triangles can cross
      // this diagnostic boundary. Never simulate a native result.
      assert.ok(same(row,UP)||same(row,DOWN),"R61 unexpected raw indices");
      return original.apply(this,args);
    };
    return {value:fn(),calls};
  }finally{Raw.prototype[method]=original;}
}
function target(t,Engine,Raw,entry,op,kind){
  const reference=refs(t,Engine);
  const source=kind==="getter"?getterList():iteratorList();
  let f,prior=null;
  if(op==="create"){
    const e=owner(t,Engine);
    const {value:id,calls}=safeRawWitness(Raw,op,()=>e.geometries.create({positions:P,indices:source.list}));
    assert.equal(calls.length,1);f=attached(e,id);
    const actual=[...f.g.readMesh(id).indices];assert.deepEqual(actual,calls[0]);
    return finish(entry,op,kind,f,source,reference,calls,actual,prior);
  }
  f=fixture(t,Engine,Uint32Array.from(DOWN));
  const old=draw(f,false);assert.deepEqual(old.rgba,reference.lower.rgba);prior=sha(old.rgba);
  const ids=f.e.scene.ids(),meshes=f.nodes.map(n=>f.e.scene.getGeometries(n));
  const materials=f.nodes.map(n=>f.e.scene.getMaterials(n)),id=f.id;
  const {value,calls}=safeRawWitness(Raw,op,()=>f.g.update(id,{indices:source.list}));
  assert.equal(value,f.g);assert.equal(calls.length,1);
  assert.equal(f.id,id);assert.deepEqual(f.e.scene.ids(),ids);
  assert.deepEqual(f.nodes.map(n=>f.e.scene.getGeometries(n)),meshes);
  assert.deepEqual(f.nodes.map(n=>f.e.scene.getMaterials(n)),materials);
  const actual=[...f.g.readMesh(id).indices];assert.deepEqual(actual,calls[0]);
  return finish(entry,op,kind,f,source,reference,calls,actual,prior);
}
function finish(entry,op,kind,f,source,reference,calls,actual,prior){
  const upper=same(actual,UP),lower=same(actual,DOWN);
  assert.notEqual(upper,lower);
  const observed=draw(f,upper),expected=upper?reference.upper:reference.lower;
  assert.deepEqual(observed.rgba,expected.rgba);assert.deepEqual(observed.probes,expected.probes);
  const reads=source.reads(),iteratorCalls=source.iterators();
  const mode=upper&&reads===(kind==="getter"?1:0)&&iteratorCalls===0?"validated_snapshot":
    lower&&reads===(kind==="getter"?2:0)&&iteratorCalls===(kind==="iterator"?1:0)?"old_alias":"unexpected";
  assert.notEqual(mode,"unexpected","R61 actual outcome outside exact baseline/correction discriminator");
  mark({entry,case:op+"-"+kind,mode,reads,iteratorCalls,rawCalls:calls,indices:actual,
    referenceUpper:reference.referenceUpper,referenceLower:reference.referenceLower,
    actualRgba:sha(observed.rgba),probes:observed.probes,prior,sharedBindings:true,
    exactNativeReference:true,firstValidated:UP,unvalidatedAlias:ALIAS});
  assert.equal(mode,"validated_snapshot","R61_INDEX_SNAPSHOT_REQUIRED: native connectivity must equal the values validated by index");
}

for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R61 literal and typed connectivity remain correct",t=>{
    const reference=refs(t,Engine);
    const supplied=[
      {kind:"literal",list:[...UP]},
      {kind:"Uint32Array",list:Uint32Array.from(UP)},
      {kind:"Uint16Array",list:Uint16Array.from(UP)},
      {kind:"Float32Array",list:Float32Array.from(UP)},
    ];
    const rows=[];
    for(const {kind,list} of supplied){
      // Genuine typed views retain their intrinsic byte semantics, not an
      // application-defined iterator; existing view normalization is retained.
      let iteratorCalls=0;
      if(kind!=="literal")Object.defineProperty(list,Symbol.iterator,{value:function(){
        iteratorCalls++;throw Error("typed-view custom iterator must not be read");
      }});
      const f=fixture(t,Engine,list),before=draw(f,true);
      assert.deepEqual(before.rgba,reference.upper.rgba);
      const lower=kind==="literal"?[...DOWN]:new list.constructor(DOWN);
      assert.equal(f.g.update(f.id,{indices:lower}),f.g);
      const after=draw(f,false);assert.deepEqual(after.rgba,reference.lower.rgba);
      assert.equal(iteratorCalls,0);rows.push({kind,create:sha(before.rgba),update:sha(after.rgba),iteratorCalls});
    }
    mark({entry,case:"control",referenceUpper:reference.referenceUpper,referenceLower:reference.referenceLower,rows,
      upperProbes:reference.upper.probes,lowerProbes:reference.lower.probes});
  });
  test(entry+": R61 invalid first indexed value and native range reject atomically",t=>{
    const f=fixture(t,Engine,Uint32Array.from(UP)),reference=refs(t,Engine),drawn=draw(f,true);
    assert.deepEqual(drawn.rgba,reference.upper.rgba);
    const before=state(f),create=Raw.prototype.create_geometry,update=Raw.prototype.update_geometry;
    let unsafeCalls=0;
    const invalid=[];
    try{
      Raw.prototype.create_geometry=Raw.prototype.update_geometry=function(){
        unsafeCalls++;throw Error("fixture intercepted invalid raw index");
      };
      for(const op of ["create","update"]){
        for(const [label,value] of [["high",ALIAS],["fraction",2.5],["nan",NaN],["negative",-1],["infinite",Infinity]]){
          const s=getterList(value,2);
          const invoke=()=>op==="create"?f.g.create({positions:P,indices:s.list}):f.g.update(f.id,{indices:s.list});
          assert.throws(invoke,/indices\[2\].*expected the number of a vertex/);
          assert.equal(s.reads(),1);assert.equal(s.iterators(),0);invalid.push({op,label,reads:1});
        }
      }
    }finally{Raw.prototype.create_geometry=create;Raw.prototype.update_geometry=update;}
    assert.equal(unsafeCalls,0);assert.deepEqual(state(f),before);
    // Integral 4 is a valid u32 but out of range for the four supplied
    // positions. Native validation, not a forged wrapper error, must reject.
    const nativeCalls=[];
    try{
      Raw.prototype.create_geometry=function(...args){
        assert.deepEqual([...args[1]],[0,1,4]);nativeCalls.push("create");return create.apply(this,args);
      };
      Raw.prototype.update_geometry=function(...args){
        assert.deepEqual([...args[2]],[0,1,4]);nativeCalls.push("update");return update.apply(this,args);
      };
      assert.throws(()=>f.g.create({positions:P,indices:[0,1,4]}),/^Error: `indices` has 4, but the geometry has 4 vertices, counted from 0$/);
      assert.throws(()=>f.g.update(f.id,{indices:[0,1,4]}),/^Error: `indices` has 4, but the geometry has 4 vertices, counted from 0$/);
    }finally{Raw.prototype.create_geometry=create;Raw.prototype.update_geometry=update;}
    assert.deepEqual(nativeCalls,["create","update"]);
    assert.deepEqual(state(f),before);assert.deepEqual(draw(f,true).rgba,drawn.rgba);
    assert.equal(f.g.create({positions:P,indices:UP}),f.id+1,"rejections consumed no geometry ID");
    mark({entry,case:"denials",invalid,unsafeCalls,nativeCalls,sceneAndResourcesUnchanged:true,
      noIdConsumption:true,referenceUpper:reference.referenceUpper,referenceLower:reference.referenceLower,
      actualRgba:sha(drawn.rgba),probes:drawn.probes});
  });
  for(const op of ["create","update"])for(const kind of ["getter","iterator"]){
    test(entry+": R61 "+op+" "+kind+" uploads only validated indices",t=>target(t,Engine,Raw,entry,op,kind));
  }
}
