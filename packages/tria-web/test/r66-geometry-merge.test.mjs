// R66 test-first: checked static mesh composition in one local coordinate space.
// Actual CPU module plus GPU-capable module using renderCpu; no GPU timing claim.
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
const API="mergeCompatible",RAW="merge_compatible_geometries",W=112,H=88,EYE=3,FOV=.9;
const RED=[255,0,0,255],BLUE=[0,0,255,255],WHITE=[255,255,255,255],BLACK=[0,0,0,255],GREEN=[0,255,0,255];
const PA=[-.95,-.30,0,-.35,-.30,0,-.35,.30,0,-.95,.30,0,-1,.4,.05];
const PB=[.35,-.30,0,.95,-.30,0,.95,.30,0,.35,.30,0,1,.4,.05];
const I=[0,1,2,0,2,3],IAB=[0,1,2,0,2,3,5,6,7,5,7,8];
const N=Array(5).fill([0,0,1]).flat(),UA=[0,0,1,0,1,1,0,1,.25,.75],UB=[1,0,0,0,0,1,1,1,.75,.25];
const SA=[.25,.25,.75,.25,.75,.75,.25,.75,.5,.5],SB=[.75,.75,.25,.75,.25,.25,.75,.25,.5,.5];
const TA=Array(5).fill([1,0,0,1]).flat(),TB=Array(5).fill([1,0,0,-1]).flat();
const rgba=c=>Array(5).fill(c.map(v=>v/255)).flat();
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R66_GEOMETRY_MERGE "+JSON.stringify(row));
const position=(x,y=0)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
function authored(which,color=which==="A"?RED:BLUE){
  const a=which==="A";return {positions:a?PA:PB,indices:I,normals:N,uvs:a?UA:UB,uvs1:a?SA:SB,colors:rgba(color),tangents:a?TA:TB};
}
function literal(ca=RED,cb=BLUE){
  return {positions:[...PA,...PB],indices:IAB,normals:[...N,...N],uvs:[...UA,...UB],uvs1:[...SA,...SB],colors:[...rgba(ca),...rgba(cb)],tangents:[...TA,...TB]};
}
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function capture(e,nodes,expected){
  const b=Buffer.from(e.renderCpu());assert.equal(b.length,W*H*4);
  const probes=[-.65,.65].map((x,i)=>{
    const [px,py]=position(x),at=4*(py*W+px),c=[...b.subarray(at,at+4)],h=e.pickPixel(px,py);
    assert.deepEqual(c,expected[i]);assert.equal(h?.nodeId,nodes[i]);assert.equal(h?.primitive.kind,"triangle");
    return c;
  });
  assert.deepEqual([...b.subarray(0,4)],BLACK);assert.equal(e.pickPixel(0,0),null);
  return {b,probes};
}
const summary=x=>({sha256:hash(x.b),probes:x.probes});
function mesh(e,id){const s=e.geometries.readMesh(id);return {positions:[...s.positions],indices:[...s.indices],topology:s.topology,info:e.geometries.info(id)};}
function frame(t,Engine,combined=false,ca=RED,cb=BLUE){
  const e=owner(t,Engine),g=e.geometries,material=e.materials.create({unlit:true});
  if(combined){
    const id=g.create(literal(ca,cb));const node=e.scene.addMesh("combined",id,material);
    return {e,g,a:id,b:id,nodes:[node,node],material};
  }
  const a=g.create(authored("A",ca)),b=g.create(authored("B",cb));
  return {e,g,a,b,nodes:[e.scene.addMesh("left",a,material),e.scene.addMesh("right",b,material)],material};
}
function state(f){
  return {scene:f.e.exportSceneJson(),nodes:f.e.scene.ids(),telemetry:f.e.telemetry(),
    meshes:[mesh(f.e,f.a),mesh(f.e,f.b)],bindings:f.e.scene.ids().map(n=>f.e.scene.getGeometries(n))};
}
// A simple, independent GLB accessor decoder: exact bytes from current engine,
// never an importer or native merge implementation. Read the writer's represented streams.
function glbPrimitive(e){
  const b=Buffer.from(e.exportGlb({camera:false}));
  assert.equal(b.readUInt32LE(0),0x46546c67);assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);
  const jl=b.readUInt32LE(12);assert.equal(b.readUInt32LE(16),0x4e4f534a);
  const j=JSON.parse(b.subarray(20,20+jl).toString("utf8"));const start=20+jl,bl=b.readUInt32LE(start);
  assert.equal(b.readUInt32LE(start+4),0x004e4942);assert.equal(start+8+bl,b.length);
  const bin=b.subarray(start+8),part=j.meshes[0].primitives[0];assert.equal(j.meshes.length,1);assert.equal(j.meshes[0].primitives.length,1);
  const read=i=>{
    const a=j.accessors[i],v=j.bufferViews[a.bufferView];assert.equal(v.buffer,0);assert.ok(!a.sparse);
    const width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4}[a.type],bytes={5121:1,5123:2,5125:4,5126:4}[a.componentType];
    assert.ok(width&&bytes);assert.ok(!a.normalized);const at=(a.byteOffset??0)+(v.byteOffset??0),stride=v.byteStride??width*bytes;
    assert.ok(at+(a.count-1)*stride+width*bytes<=bin.length);
    const xs=[];
    for(let k=0;k<a.count;k++)for(let l=0;l<width;l++){
      const o=at+k*stride+l*bytes;xs.push(a.componentType===5126?bin.readFloatLE(o):a.componentType===5125?bin.readUInt32LE(o):a.componentType===5123?bin.readUInt16LE(o):bin.readUInt8(o));
    }
    return {type:a.type,values:xs};
  };
  return {mode:part.mode??4,indices:read(part.indices),attributes:Object.fromEntries(Object.entries(part.attributes).sort().map(([n,i])=>[n,read(i)]))};
}
function references(t,Engine,f){
  const a=capture(f.e,f.nodes,[RED,BLUE]),r=frame(t,Engine,true);
  const b=capture(r.e,r.nodes,[RED,BLUE]);assert.deepEqual(a.b,b.b);
  const m=mesh(r.e,r.a);assert.deepEqual(m.positions,Array.from(Float32Array.from([...PA,...PB])));assert.deepEqual(m.indices,IAB);
  assert.equal(m.info.vertices,10);assert.equal(m.info.indices,12);
  const changed=frame(t,Engine,true,GREEN,BLUE),green=capture(changed.e,changed.nodes,[GREEN,BLUE]);assert.notDeepEqual(green.b,a.b);
  const primitive=glbPrimitive(r.e),values=literal();
  const expectedAttributes={
    POSITION:{type:"VEC3",values:[...values.positions]},
    NORMAL:{type:"VEC3",values:[...values.normals]},
    TANGENT:{type:"VEC4",values:[...values.tangents]},
    TEXCOORD_0:{type:"VEC2",values:[...values.uvs]},
    TEXCOORD_1:{type:"VEC2",values:[...values.uvs1]},
    COLOR_0:{type:"VEC4",values:[...values.colors]}
  };
  for(const field of Object.values(expectedAttributes))field.values=Array.from(Float32Array.from(field.values));
  assert.deepEqual(primitive,{mode:4,indices:{type:"SCALAR",values:IAB},attributes:expectedAttributes});
  return {original:a,merged:b,green,m,reference:r,primitive,gold:{original:summary(a),edited:summary(green),primitiveSha256:hash(Buffer.from(JSON.stringify(primitive)))}};
}
function absent(f,Raw,entry,which,prior){
  const publicType=typeof f.g[API],rawType=typeof Raw.prototype[RAW];
  if(publicType==="undefined"){
    assert.equal(rawType,"undefined");const before=state(f);
    assert.throws(()=>f.g[API]([f.a,f.b],10,12),{name:"TypeError",message:/is not a function/});
    assert.deepEqual(state(f),before);assert.deepEqual(capture(f.e,f.nodes,[RED,BLUE]).b,prior.original.b);
    mark({entry,case:which+"-absent",gold:prior.gold,publicType,rawType,unchanged:true,errorClass:"TypeError"});
    assert.fail("R66_GEOMETRY_MERGE_REQUIRED");
  }
  assert.equal(publicType,"function");assert.equal(rawType,"function");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R66 existing independently authored separate and merged control",t=>{
    const f=frame(t,Engine),p=references(t,Engine,f);
    const partial=f.g.create(f.g.readMesh(f.a));assert.deepEqual(mesh(f.e,partial),mesh(f.e,f.a));
    // Manual xyz/index readback alone loses the authored color/UV/normal streams.
    f.e.scene.setMesh(f.nodes[0],partial,f.material);
    const lossy=capture(f.e,f.nodes,[WHITE,BLUE]);assert.notDeepEqual(lossy.b,p.original.b);
    f.e.scene.setMesh(f.nodes[0],f.a,f.material);f.g.remove(partial);
    const copy=f.g.clone(f.a);assert.deepEqual(mesh(f.e,copy),mesh(f.e,f.a));f.g.remove(copy);
    assert.deepEqual(capture(f.e,f.nodes,[RED,BLUE]).b,p.original.b);
    mark({entry,case:"control",gold:p.gold,lossy:summary(lossy),exactAuthoredMerge:true,partialReadbackLosesColor:true,legacyCloneHealthy:true});
  });
  test(entry+": R66 compatible merge preserves streams and creates independent resources",t=>{
    const f=frame(t,Engine),p=references(t,Engine,f);absent(f,Raw,entry,"independent",p);
    const old=state(f),id=f.g[API](new Uint32Array([f.a,f.b]),10,12);assert.notEqual(id,f.a);assert.notEqual(id,f.b);
    assert.deepEqual(state(f),old);assert.deepEqual(mesh(f.e,id),p.m);
    // Explicit binding only, not automatic replacement of any source node.
    f.e.scene.setMesh(f.nodes[0],id,f.material);f.e.scene.remove(f.nodes[1]);
    const nodes=[f.nodes[0],f.nodes[0]];assert.deepEqual(capture(f.e,nodes,[RED,BLUE]).b,p.original.b);
    assert.deepEqual(glbPrimitive(f.e),p.primitive);
    assert.throws(()=>f.g.remove(id),/node/);
    f.g.update(id,{colors:[...rgba(GREEN),...rgba(BLUE)]});assert.deepEqual(capture(f.e,nodes,[GREEN,BLUE]).b,p.green.b);
    f.g.update(f.a,{colors:rgba(WHITE)});assert.deepEqual(capture(f.e,nodes,[GREEN,BLUE]).b,p.green.b);
    f.g.remove(f.a);f.g.remove(f.b);assert.deepEqual(capture(f.e,nodes,[GREEN,BLUE]).b,p.green.b);
    f.e.scene.remove(f.nodes[0]);f.g.remove(id);assert.throws(()=>f.g.info(id),/geometryId/);
    mark({entry,case:"independent",gold:p.gold,distinctId:true,sourceUnchangedBeforeBinding:true,fullGlbStreams:true,explicitRebindOnly:true,independentEditRemove:true,boundRemovalDenied:true});
  });
  test(entry+": R66 merge rejects incompatible or invalid inputs atomically",t=>{
    const f=frame(t,Engine),p=references(t,Engine,f);absent(f,Raw,entry,"denials",p);
    const e=f.e,g=f.g;
    const line=g.create({positions:[0,0,0,1,0,0],topology:"lines"}),point=g.create({positions:[0,0,0],topology:"points"});
    const missing=g.create({positions:PA,indices:I,normals:N,uvs:UA,uvs1:SA,tangents:TA});
    const smooth=g.create({positions:PA,indices:I,uvs:UA,uvs1:SA,colors:rgba(RED),tangents:TA});
    const stale=g.clone(f.a);g.remove(stale);
    const empty=g.edges(g.primitive("box"),Math.PI);
    assert.deepEqual(g.readMesh(empty),{positions:new Float32Array(),indices:new Uint32Array(),topology:"lines"});
    // Make the most recent allocated ID retired, to prove no rejection consumes the next ID.
    const last=g.clone(f.a);g.remove(last);
    const before=state(f);
    const rawA=Raw.prototype[RAW];let calls=0;Raw.prototype[RAW]=function(...args){calls++;return rawA.apply(this,args);};
    try{
      let oversizeRead=0;
      const oversized=[];oversized.length=64*1024*1024/4+1;Object.defineProperty(oversized,0,{get(){oversizeRead++;return f.a;}});
      const malformed=[[oversized,10,12],[[f.a,-1],10,12],[[f.a,.5],10,12],[[f.a,"0"],10,12],[[f.a,0x1_0000_0000],10,12],[[f.a],NaN,12],[[f.a],1.5,12],[[f.a],10,-1],[[f.a],10,"12"],[new Int32Array([f.a]),10,12],[null,10,12]];
      for(const args of malformed){assert.throws(()=>g[API](...args));assert.deepEqual(state(f),before);}
      assert.equal(oversizeRead,0,"oversize list must be denied before reading or allocating its payload");
      assert.equal(calls,0);
      const invalid=[[[],10,12],[[f.a,stale],10,12],[[f.a,line],10,12],[[f.a,point],10,12],[[f.a,missing],10,12],[[f.a,smooth],10,12],[[f.a,f.b],9,12],[[f.a,f.b],10,11]];
      for(const args of invalid){assert.throws(()=>g[API](...args));assert.deepEqual(state(f),before);}
      assert.equal(calls,invalid.length);
      const count=[0,0],ids=[f.b,f.a];Object.defineProperty(ids,0,{get(){count[0]++;return f.b;}});Object.defineProperty(ids,1,{get(){count[1]++;return f.a;}});
      ids[Symbol.iterator]=()=>{throw Error("unchecked iterator must not execute");};
      const reverse=g[API](ids,10,12);assert.equal(reverse,last+1,"rejections did not consume an ID");assert.deepEqual(count,[1,1]);
      assert.deepEqual(mesh(e,reverse).positions,Array.from(Float32Array.from([...PB,...PA])));assert.deepEqual(mesh(e,reverse).indices,IAB);g.remove(reverse);
      const repeat=g[API]([f.b,f.a,f.b],15,18),repeated=mesh(e,repeat);
      assert.deepEqual(repeated.positions,Array.from(Float32Array.from([...PB,...PA,...PB])));
      assert.deepEqual(repeated.indices,[...IAB,10,11,12,10,12,13]);g.remove(repeat);
      for(const [x,topology,expected] of [[line,"lines",[0,1,2,3]],[point,"points",[0,1]]]){
        const fresh=g[API]([x,x],4,4),read=mesh(e,fresh);assert.equal(read.topology,topology);assert.deepEqual(read.indices,expected);g.remove(fresh);
      }
      const emp=g[API]([empty,empty],0,0);
      assert.deepEqual(g.readMesh(emp),{positions:new Float32Array(),indices:new Uint32Array(),topology:"lines"});g.remove(emp);
      // Direct generated raw route independent of public facade; literal offsets and stale denial.
      const raw=new Raw(8,8);t.after(()=>raw.free());
      const aRaw=raw.create_geometry(Float32Array.from(PA),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(UA),Float32Array.from(SA),Float32Array.from(rgba(RED)),Float32Array.from(TA),undefined);
      const bRaw=raw.create_geometry(Float32Array.from(PB),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(UB),Float32Array.from(SB),Float32Array.from(rgba(BLUE)),Float32Array.from(TB),undefined);
      const rawBefore=raw.geometry_mesh_snapshot(aRaw,1024),rawId=raw[RAW](new Uint32Array([aRaw,bRaw]),10,12),packet=Buffer.from(raw.geometry_mesh_snapshot(rawId,1024));
      assert.equal(packet.length,12+30*4+12*4);
      assert.deepEqual([packet.readUInt32LE(0),packet.readUInt32LE(4),packet.readUInt32LE(8)],[0,10,12]);
      assert.deepEqual(Array.from({length:30},(_,i)=>packet.readFloatLE(12+4*i)),Array.from(Float32Array.from([...PA,...PB])));
      assert.deepEqual(Array.from({length:12},(_,i)=>packet.readUInt32LE(132+4*i)),IAB);
      raw.remove_geometry(aRaw);assert.throws(()=>raw[RAW](new Uint32Array([aRaw,bRaw]),10,12),/geometryId/);
      assert.deepEqual(Buffer.from(raw.geometry_mesh_snapshot(rawId,1024)),packet);
      assert.equal(rawBefore.byteLength,12+15*4+6*4);raw.remove_geometry(bRaw);raw.remove_geometry(rawId);
      const d=owner(t,Engine),dead=d.geometries,deadId=dead.create(authored("A"));
      const reentrant=[deadId];Object.defineProperty(reentrant,0,{get(){d.dispose();return deadId;}});
      const priorCalls=calls;assert.throws(()=>dead[API](reentrant,5,6));assert.equal(calls,priorCalls);
      assert.throws(()=>dead[API]([deadId],5,6));assert.equal(calls,priorCalls);
      assert.deepEqual(capture(e,f.nodes,[RED,BLUE]).b,p.original.b);
      mark({entry,case:"denials",gold:p.gold,invalidJs:malformed.length,invalidRaw:invalid.length,invalidJsRawCalls:0,oversizeReads:oversizeRead,readOnce:count,uncheckedIterator:false,noIdConsumption:true,repeatOrder:true,topologies:["lines","points","empty-lines"],rawPacketExact:true,disposedRawCalls:0,unrelatedOwnerHealthy:true});
    }finally{Raw.prototype[RAW]=rawA;}
  });
}
