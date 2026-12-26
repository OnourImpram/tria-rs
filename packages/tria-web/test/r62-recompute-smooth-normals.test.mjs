// R62 additive native stored/base normal reconstruction. Real CPU/WASM in both
// public entries; explicit authored arrays and GLB accessors provide independent
// references. Nothing here requests a browser GPU, posed mesh or tangent rebuild.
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
const METHOD="recomputeSmoothNormals", RAW="recompute_geometry_smooth_normals";
const W=120,H=96,EYE=4,FOV=.9;
const P=[-.375,-.375,0,.375,-.375,0,.375,.375,0,-.375,.375,0,.0625,.0625,.125];
const I=[0,1,2,0,2,3];
const WRONG=[...Array(4).fill([1,0,0]).flat(),0,1,0];
const RIGHT=[...Array(4).fill([0,0,1]).flat(),0,1,0];
const U=[.125,.875,.875,.875,.875,.125,.125,.125,.375,.625];
const U1=[.75,.25,.25,.25,.25,.75,.75,.75,.625,.375];
const C=Array(5).fill([.75,.5,.25,1]).flat();
const BLACK=[0,0,0,255], names=["shared left","shared center","independent right"];
const xs=[-.95,0,.95];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R62_RECOMPUTE_NORMALS "+JSON.stringify(o));
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  e.lights.clearSun().clearHemisphere().clearIbl().setAmbient([.08,.08,.08])
    .setSun([0,0,1],[2,2,2]);
  return e;
}
function geometry(g,normal=WRONG,extra={}){
  return g.create({positions:P,indices:I,normals:normal,uvs:U,uvs1:U1,colors:C,...extra});
}
function fixture(t,Engine,{normal=WRONG,peerNormal=WRONG,clone=true}={}){
  const e=owner(t,Engine),g=e.geometries,a=geometry(g,normal);
  // Only the candidate case uses the existing static clone. The independent
  // references author distinct meshes directly, never invoking the new method.
  const b=clone?g.clone(a):geometry(g,peerNormal);
  const material=e.materials.create({baseColor:[.8,.8,.8],metallic:0,roughness:.8});
  const nodes=names.map((n,i)=>e.scene.addMesh(n,i===2?b:a,material,{position:[xs[i],0,0]}));
  return {e,g,a,b,nodes,material};
}
function pixel(r,x,y){return [...r.subarray(4*(y*W+x),4*(y*W+x)+4)];}
const probe=x=>Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2)));
function capture(f){
  const rgba=Buffer.from(f.e.renderCpu());assert.equal(rgba.length,W*H*4);
  const probes=xs.map((x,i)=>{
    const at=[probe(x),H/2],hit=f.e.pickPixel(...at);
    assert.equal(hit?.nodeId,f.nodes[i]);assert.equal(hit?.primitive.kind,"triangle");
    const color=pixel(rgba,...at);assert.equal(color[3],255);
    return color;
  });
  assert.deepEqual(pixel(rgba,0,0),BLACK);assert.equal(f.e.pickPixel(0,0),null);
  return {rgba,sha256:sha(rgba),probes};
}
function reference(t,Engine,normal,peerNormal=WRONG){
  return capture(fixture(t,Engine,{normal,peerNormal,clone:false}));
}
function state(f,ids=[f.a,f.b]){
  return {scene:f.e.exportSceneJson(),telemetry:f.e.telemetry(),nodes:f.e.scene.ids(),
    glb:Buffer.from(f.e.exportGlb({camera:false})),
    meshes:ids.map(id=>({id,info:f.g.info(id),snapshot:f.g.readMesh(id)}))};
}
function summary(c){return {sha256:c.sha256,probes:c.probes};}
function exactReference(c,ref){assert.deepEqual(c.rgba,ref.rgba);assert.deepEqual(c.probes,ref.probes);}
function assertContrast(before,after){
  // Authored +Z gets direct light from the front; authored +X cannot.
  // This independent inequality does not learn the desired image from the new API.
  for(const i of [0,1]) assert.ok(after.probes[i][0]>before.probes[i][0]+20,
    JSON.stringify({before:before.probes[i],after:after.probes[i]}));
  assert.deepEqual(after.probes[2],before.probes[2]);
  assert.notDeepEqual(after.rgba,before.rgba);
}
function readGlb(bytes){
  const b=Buffer.from(bytes);
  assert.equal(b.toString("ascii",0,4),"glTF");assert.equal(b.readUInt32LE(4),2);
  assert.equal(b.readUInt32LE(8),b.length);
  const jsonBytes=b.readUInt32LE(12);assert.equal(jsonBytes%4,0);
  assert.equal(b.toString("ascii",16,20),"JSON");
  const j=JSON.parse(b.toString("utf8",20,20+jsonBytes)),at=20+jsonBytes;
  assert.equal(b.readUInt32LE(at)+at+8,b.length);assert.equal(b.toString("ascii",at+4,at+8),"BIN\0");
  assert.equal(j.asset.version,"2.0");assert.equal(j.buffers.length,1);
  const bin=b.subarray(at+8);
  assert.ok(j.buffers[0].byteLength<=bin.length);
  function accessor(id,type,component,count){
    const a=j.accessors[id],v=j.bufferViews[a.bufferView],components={SCALAR:1,VEC2:2,VEC3:3,VEC4:4}[type];
    assert.equal(a.type,type);assert.equal(a.componentType,component);assert.equal(a.count,count);
    assert.equal(v.buffer,0);assert.equal(a.normalized??false,false);
    const bytes=component===5126?4:component===5123?2:4,start=(v.byteOffset??0)+(a.byteOffset??0);
    const stride=v.byteStride??bytes*components;
    assert.equal(stride,bytes*components);
    const end=start+stride*count;
    assert.ok(start>=(v.byteOffset??0)&&end<=(v.byteOffset??0)+v.byteLength&&end<=bin.length);
    const out=[];
    for(let i=0;i<count;i++)for(let k=0;k<components;k++){
      const at=start+i*stride+k*bytes;
      out.push(component===5126?bin.readFloatLE(at):component===5123?bin.readUInt16LE(at):bin.readUInt32LE(at));
    }
    return out;
  }
  return name=>{
    const matching=j.nodes.filter(n=>n.name===name);assert.equal(matching.length,1,name);
    const pr=j.meshes[matching[0].mesh].primitives;assert.equal(pr.length,1);
    const p=pr[0];assert.equal(p.mode,4);
    const a=p.attributes;
    assert.deepEqual(Object.keys(a).sort(),["COLOR_0","NORMAL","POSITION","TEXCOORD_0","TEXCOORD_1"]);
    return {p:accessor(a.POSITION,"VEC3",5126,5),n:accessor(a.NORMAL,"VEC3",5126,5),
      uv:accessor(a.TEXCOORD_0,"VEC2",5126,5),uv1:accessor(a.TEXCOORD_1,"VEC2",5126,5),
      color:accessor(a.COLOR_0,"VEC4",5126,5),indices:accessor(p.indices,"SCALAR",5123,6),
      material:p.material};
  };
}
function glbStreams(f,normal=WRONG,peerNormal=WRONG){
  const get=readGlb(f.e.exportGlb({camera:false})),rows=names.map(get);
  for(const [i,row] of rows.entries()){
    assert.deepEqual(row.p,P);assert.deepEqual(row.n,i===2?peerNormal:normal);
    assert.deepEqual(row.uv,U);assert.deepEqual(row.uv1,U1);assert.deepEqual(row.color,C);
    assert.deepEqual(row.indices,I);assert.equal(row.material,rows[0].material);
    assert.deepEqual(f.e.scene.getGeometries(f.nodes[i]),[i===2?f.b:f.a]);
    assert.deepEqual(f.e.scene.getMaterials(f.nodes[i]),[f.material]);
  }
  return rows;
}
function requireApi(f,Raw,entry,which,prior,ids=[f.a,f.b]){
  const publicType=typeof f.g[METHOD],rawType=typeof Raw.prototype[RAW];
  if(publicType==="undefined"){
    assert.equal(rawType,"undefined");
    const before=state(f,ids);
    assert.throws(()=>f.g[METHOD](f.a),/is not a function/);
    assert.deepEqual(state(f,ids),before);
    exactReference(capture(f),prior);
    mark({entry,case:which+"-absent",publicType,rawType,before:summary(prior),unchanged:true});
    assert.equal(publicType,"function","R62_NORMALS_REQUIRED: missing additive stored-base normal reconstruction");
  }
  assert.equal(publicType,"function");assert.equal(rawType,"function");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R62 independent authored normals and existing edit controls",t=>{
    const f=fixture(t,Engine),initial=capture(f),prior=glbStreams(f);
    exactReference(initial,reference(t,Engine,WRONG));
    f.g.update(f.a,{normals:RIGHT});
    const corrected=capture(f),after=glbStreams(f,RIGHT,WRONG);
    exactReference(corrected,reference(t,Engine,RIGHT));
    assertContrast(initial,corrected);assert.equal(prior[2].indices.length,6);assert.deepEqual(after[2],prior[2]);
    mark({entry,case:"control",before:summary(initial),explicit:summary(corrected),
      analyticPicks:3,fullGlbStreams:true,independentReferenceExact:true});
  });
  test(entry+": R62 recompute changes shared handles only with exact full normal streams",t=>{
    const f=fixture(t,Engine),initial=capture(f),beforeStreams=glbStreams(f);
    exactReference(initial,reference(t,Engine,WRONG));
    const desired=reference(t,Engine,RIGHT);assertContrast(initial,desired);
    requireApi(f,Raw,entry,"shared",initial);
    const nodes=f.e.scene.ids(),meshA=f.g.readMesh(f.a),meshB=f.g.readMesh(f.b),calls=[];
    const raw=Raw.prototype[RAW];
    Raw.prototype[RAW]=function(id){calls.push(id);return raw.call(this,id);};
    try{assert.equal(f.g[METHOD](f.a),f.g);}
    finally{Raw.prototype[RAW]=raw;}
    assert.deepEqual(calls,[f.a]);assert.deepEqual(f.e.scene.ids(),nodes);
    assert.deepEqual(f.g.readMesh(f.a),meshA);assert.deepEqual(f.g.readMesh(f.b),meshB);
    const after=capture(f),afterStreams=glbStreams(f,RIGHT,WRONG);
    exactReference(after,desired);assertContrast(initial,after);assert.deepEqual(afterStreams[2],beforeStreams[2]);
    assert.deepEqual(afterStreams[0].n,RIGHT);assert.deepEqual(afterStreams[1].n,RIGHT);
    f.g[METHOD](f.a);exactReference(capture(f),desired);
    assert.deepEqual(glbStreams(f,RIGHT,WRONG),afterStreams);
    mark({entry,case:"shared",before:summary(initial),after:summary(after),rawCalls:1,
      sharedIdsRetained:true,peerExact:true,allGlbStreams:true,unusedNormalRetained:true,
      idempotent:true,independentReferenceExact:true});
  });
  test(entry+": R62 malformed owner and dependent topology rejections are atomic",t=>{
    const f=fixture(t,Engine),initial=capture(f);glbStreams(f);
    exactReference(initial,reference(t,Engine,WRONG));
    const line=f.g.create({positions:[0,0,0,1,0,0],topology:"lines"});
    const point=f.g.primitive("point");
    const tangent=geometry(f.g,WRONG,{tangents:Array(5).fill([0,1,0,1]).flat()});
    const stale=geometry(f.g);f.g.remove(stale);
    const ids=[f.a,f.b,line,point,tangent];
    requireApi(f,Raw,entry,"denials",initial,ids);
    const before=state(f,ids),calls=[],raw=Raw.prototype[RAW];
    Raw.prototype[RAW]=function(id){calls.push(id);return raw.call(this,id);};
    try{
      for(const bad of [-1,.5,2**32,NaN,Infinity,"0",null,undefined,true,0n]){
        assert.throws(()=>f.g[METHOD](bad),/geometryId/i);
        assert.deepEqual(state(f,ids),before);
      }
      assert.deepEqual(calls,[]);
      for(const bad of [line,point,tangent]){
        assert.throws(()=>f.g[METHOD](bad),/triangle|index count|topology|tangent|dependent|primitive/i);
        assert.deepEqual(state(f,ids),before);
      }
      assert.throws(()=>f.g[METHOD](stale),/geometryId/i);
      assert.deepEqual(calls,[line,point,tangent,stale]);
      assert.equal(f.g.primitive("point"),point);assert.deepEqual(state(f,ids),before);
      exactReference(capture(f),initial);assert.equal(geometry(f.g),stale+1);
      const disposed=new Engine(8,8),dead=disposed.geometries,deadId=geometry(dead);
      disposed.dispose();
      // Sentinel prevents a stale native pointer call even if this guard regresses.
      const beforeCalls=calls.length;
      Raw.prototype[RAW]=function(){calls.push("stale pointer");throw Error("R62 unsafe raw call");};
      try{assert.throws(()=>dead[METHOD](deadId),/disposed/i);}
      finally{Raw.prototype[RAW]=function(id){calls.push(id);return raw.call(this,id);};}
      assert.equal(calls.length,beforeCalls);
      const unrelated=owner(t,Engine),other=geometry(unrelated.geometries);
      assert.equal(unrelated.geometries[METHOD](other),unrelated.geometries);
      assert.equal(calls.length,beforeCalls+1);
    } finally{Raw.prototype[RAW]=raw;}
    mark({entry,case:"denials",before:summary(initial),malformedDenied:10,rawRejections:4,
      stalePointerCalls:0,atomicSceneResourcesAndImage:true,noIdConsumption:true,
      unrelatedOwnerHealthy:true,rejectedPrimitiveStillCached:true});
  });
  test(entry+": R62 primitive cache and existing explicit versus computed update policy",t=>{
    const f=fixture(t,Engine),initial=capture(f);glbStreams(f);
    exactReference(initial,reference(t,Engine,WRONG));
    const box=f.g.primitive("plane"),p=f.g.primitive("point"),boxOld=f.g.readMesh(box);
    assert.equal(f.g.primitive("plane"),box);assert.equal(f.g.primitive("point"),p);
    requireApi(f,Raw,entry,"cache-policy",initial,[f.a,f.b,box,p]);
    assert.throws(()=>f.g[METHOD](p),/triangle|index count|topology/i);
    assert.equal(f.g.primitive("point"),p);assert.equal(f.g.primitive("plane"),box);
    assert.equal(f.g[METHOD](box),f.g);
    const replacement=f.g.primitive("plane");
    assert.notEqual(replacement,box);
    assert.deepEqual(f.g.readMesh(replacement),boxOld);assert.deepEqual(f.g.readMesh(box),boxOld);
    assert.equal(f.g.primitive("plane"),replacement);
    f.g[METHOD](f.a);const right=capture(f);exactReference(right,reference(t,Engine,RIGHT));
    // Existing authored-normal edits retain the current stored values; native
    // tests separately prove computed-on-edit remains enabled for auto normals.
    const tilted=P.map((v,i)=>i%3===2?P[i-2]:v);
    f.g.update(f.a,{positions:tilted});
    const read=readGlb(f.e.exportGlb({camera:false}));
    assert.deepEqual(read(names[0]).p,tilted);assert.deepEqual(read(names[0]).n,RIGHT);
    assert.deepEqual(read(names[1]).n,RIGHT);assert.deepEqual(read(names[2]).n,WRONG);
    mark({entry,case:"cache-policy",before:summary(initial),after:summary(right),
      successfulCacheRetired:true,rejectedCacheRetained:true,oldAndNewPlaneExact:true,
      authoredNormalPolicyRetained:true,peerExact:true});
  });
}
