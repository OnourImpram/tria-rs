// R84 test-first: ordinary bounded UTF-8 local OBJ, not scene/MTL export.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const CAP=8*1024*1024,API="exportObj",RAW="export_geometry_obj",W=80,H=64;
const P=[0,0,0,2,0,0,0,1,0,3,3,0],N=[0,0,1,0,0,1,0,0,1,0,0,1],U=[0,.25,1,.5,.5,1,.25,0];
const TRI=[0,1,2,2,1,0],LINE=[0,1,1,0,1,2,1,2],POINT=[2,0,2];
const UPDATED=[0,0,0,3,0,0,0,1,0,3,3,0];
const COLORS=[1,0,0,1,0,1,0,1,.25,.5,1,1,0,0,1,1];
const TANGENTS=[1,0,0,1,1,0,0,1,1,0,0,1,1,0,0,1];
const WIRE={
 triangles:Buffer.from("# Tria.rs\nv 0 0 0\nv 2 0 0\nv 0 1 0\nv 3 3 0\nvt 0 0.75\nvt 1 0.5\nvt 0.5 0\nvt 0.25 1\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nf 1/1/1 2/2/2 3/3/3\nf 3/3/3 2/2/2 1/1/1\n"),
 lines:Buffer.from("# Tria.rs\nv 0 0 0\nv 2 0 0\nv 0 1 0\nv 3 3 0\nvt 0 0.75\nvt 1 0.5\nvt 0.5 0\nvt 0.25 1\nl 1/1 2/2\nl 2/2 1/1\nl 2/2 3/3\nl 2/2 3/3\n"),
 points:Buffer.from("# Tria.rs\nv 0 0 0\nv 2 0 0\nv 0 1 0\nv 3 3 0\np 3\np 1\np 3\n"),
 edited:Buffer.from("# Tria.rs\nv 0 0 0\nv 3 0 0\nv 0 1 0\nv 3 3 0\nvt 0 0.75\nvt 1 0.5\nvt 0.5 0\nvt 0.25 1\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nvn 0 0 1\nf 1/1/1 2/2/2 3/3/3\nf 3/3/3 2/2/2 1/1/1\n")
};
const sha=b=>createHash("sha256").update(b).digest("hex");
const GOLD={
 triangles:{bytes:156,sha256:"7570c92f3fd98359c83f8d2cca397b655d49de39feb2628daf10239f5f488c35"},
 lines:{bytes:120,sha256:"8023c286536f863d9b5974d695d49c4f8cb0e60560a04c87aa7385b7dcbed8c2"},
 points:{bytes:54,sha256:"2817893374ea6a6697ac0ab7a7a002ffdc3b2a204922661cab3b2a3ce0a5ee99"},
 edited:{bytes:156,sha256:"21ac028d6356e28787ef3029d9c1999041e615a453ac89bc3734400bb831daae"},
 capped:{bytes:8388608,sha256:"1278a40975056daa9a55e63cef91ef6b94a23c64d914ebb25977c08fa72b092e"},
 over:{bytes:8388609,sha256:"13c8c85984a0226645d9ef465f7bf2012aa85c0753cec67b62293fbb10111f5c"}
};
for(const [k,v]of Object.entries(WIRE))assert.deepEqual({bytes:v.length,sha256:sha(v)},GOLD[k]);
const mark=o=>console.log("R84_OBJ_WEB "+JSON.stringify(o));
const cases=[["triangles",TRI],["lines",LINE],["points",POINT]];
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[1,.5,8],target:[1,.5,0],up:[0,1,0],fovY:.9,near:.1,far:30});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function create(e,opts={}){return e.geometries.create({positions:P,indices:TRI,normals:N,uvs:U,...opts});}
function rawCreate(t,Raw){
 const e=new Raw(W,H);t.after(()=>e.free());
 return {e,make:(topology,ix,color)=>e.create_geometry(Float32Array.from(P),Uint32Array.from(ix),Float32Array.from(N),Float32Array.from(U),undefined,color?Float32Array.from(color):undefined,undefined,topology)};
}
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
const state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()});
function frame(e){const b=Buffer.from(e.renderCpu());assert.equal(b.length,W*H*4);assert.ok(b.some((v,i)=>i%4!==3&&v>40));return b;}
function read(e,g,topology="triangles",indices=TRI,positions=P){
 const a=e.geometries.readAttributes(g);assert.equal(a.topology,topology);
 assert.deepEqual([...a.positions],positions);assert.deepEqual([...a.indices],indices);
 assert.deepEqual([...a.normals],N);assert.deepEqual([...a.uvs],U);assert.equal(a.colors,null);
}
function bind(e,g){return e.scene.addMesh("local OBJ",g,e.materials.create({unlit:true}),{position:[.25,0,0],scale:[1.25,.75,1]});}
function reference(t,Engine){
 const e=owner(t,Engine),g=create(e);read(e,g);
 const ply=Buffer.from(e.geometries.exportPly(g));assert.ok(ply.subarray(0,40).toString("ascii").startsWith("ply\nformat binary_little_endian 1.0\n"));
 const stl=Buffer.from(e.geometries.exportStl(g));assert.equal(stl.length,184);assert.equal(stl.readUInt32LE(80),2);
 // Exact behavior of existing importers remains a healthy separate control.
 const p=e.geometries.fromPly(ply),s=e.geometries.fromStl(stl);
 assert.equal(e.geometries.readAttributes(p).topology,"triangles");assert.deepEqual([...e.geometries.readAttributes(p).positions],P);
 assert.equal(e.geometries.readAttributes(s).topology,"triangles");assert.deepEqual([...e.geometries.readAttributes(s).positions],[0,0,0,2,0,0,0,1,0,0,1,0,2,0,0,0,0,0]);
 e.geometries.remove(p);e.geometries.remove(s);
 const node=bind(e,g),rgba=frame(e),bytes=glb(e);assert.deepEqual(e.scene.getGeometries(node),[g]);
 return {e,g,rgba,bytes,gold:{...GOLD,ply:sha(ply),stl:sha(stl),rgba:sha(rgba),rgbaBytes:rgba.length,glb:sha(bytes),glbBytes:bytes.length}};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"sole intended public and raw absence");
 const before=state(f.e);assert.throws(()=>f.e.geometries[API](f.g,CAP),TypeError);
 assert.deepEqual(state(f.e),before);read(f.e,f.g);
 assert.deepEqual(frame(f.e),f.rgba);assert.deepEqual(glb(f.e),f.bytes);
 mark({entry,case:kind+"-absent",gold:f.gold,types,errorClass:"TypeError",unchanged:true});
 assert.fail("R84_OBJ_EXPORT_REQUIRED "+kind);
}
function rgb(text){
 const rows=text.split("\n").filter(x=>x.startsWith("v "));
 assert.equal(rows.length,4);
 for(let i=0;i<4;i++){
  const f=rows[i].split(" ").slice(1).map(Number);assert.equal(f.length,6);assert.deepEqual(f.slice(0,3),P.slice(i*3,i*3+3));
  for(let j=0;j<3;j++){const c=COLORS[i*4+j],expected=c<=.0031308?12.92*c:1.055*Math.pow(c,1/2.4)-.055;assert.ok(Math.abs(f[j+3]-expected)<1e-5);}
 }
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R84 existing PLY STL and local geometry controls",t=>{
  const f=reference(t,Engine),e=f.e,clone=e.geometries.clone(f.g),prior=e.telemetry();
  for(const [topology,indices]of cases)read(e,create(e,{topology,indices}),topology,indices);
  e.geometries.updatePositionsRange(f.g,1,[3,0,0],1024);read(e,f.g,"triangles",TRI,UPDATED);read(e,clone);
  assert.deepEqual(e.telemetry(),prior);
  assert.notDeepEqual(glb(e),f.bytes);
  mark({entry,case:"healthy",gold:f.gold,existingPlyStl:true,threeTopology:true,range:true,cloneIndependent:true});
 });
 test(entry+": R84 owned exact local indexed OBJ for all topologies",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"owned");const e=f.e,raw=rawCreate(t,Raw);
  for(const [topology,indices]of cases){
   const g=create(e,{topology,indices}),a=raw.make(topology,indices),wire=WIRE[topology];
   assert.deepEqual(Buffer.from(e.geometries[API](g,wire.length)),wire);
   assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),wire);
   assert.deepEqual(Buffer.from(raw.e[RAW](a,wire.length)),wire);
   assert.throws(()=>e.geometries[API](g,wire.length-1));assert.throws(()=>raw.e[RAW](a,wire.length-1));
   const colored=create(e,{topology,indices,colors:COLORS}),c=raw.make(topology,indices,COLORS);
   const b=Buffer.from(e.geometries[API](colored));rgb(b.toString("utf8"));
   assert.deepEqual(Buffer.from(raw.e[RAW](c,CAP)),b);
  }
  const stamp=state(e),first=e.geometries[API](f.g),second=e.geometries[API](f.g,156);
  assert.equal(Object.getPrototypeOf(first),Uint8Array.prototype);assert.notEqual(first.buffer,second.buffer);
  assert.deepEqual(Buffer.from(first),WIRE.triangles);assert.deepEqual(Buffer.from(second),WIRE.triangles);
  second.fill(0);assert.deepEqual(Buffer.from(first),WIRE.triangles);assert.deepEqual(Buffer.from(e.geometries[API](f.g)),WIRE.triangles);
  assert.deepEqual(state(e),stamp);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);read(e,f.g);
  const clone=e.geometries.clone(f.g);e.geometries.updatePositionsRange(f.g,1,[3,0,0],1024);
  assert.deepEqual(Buffer.from(e.geometries[API](f.g)),WIRE.edited);assert.deepEqual(Buffer.from(e.geometries[API](clone)),WIRE.triangles);
  assert.deepEqual(Buffer.from(first),WIRE.triangles);assert.ok(second.every(x=>x===0));e.dispose();assert.deepEqual(Buffer.from(first),WIRE.triangles);
  mark({entry,case:"owned",gold:f.gold,allTopology:3,opaqueRgb:3,exactLocal:true,rawExact:true,independent:true,rangeExact:true,retiredCopy:true,noRender:true,
   wire:{triangles:WIRE.triangles.toString("hex"),lines:WIRE.lines.toString("hex"),points:WIRE.points.toString("hex"),edited:WIRE.edited.toString("hex")}});
 });
 test(entry+": R84 exact complete 8 MiB and source count boundaries",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"caps");const e=f.e;
  const V=250000,I=750000,SIX=388598;
  const points=(n,indices)=>e.geometries.create({positions:new Float32Array(n*3),indices,topology:"points"});
  const ix=new Uint32Array(I);ix.fill(9999);ix.fill(249999,0,SIX);
  const g=points(V,ix);ix[SIX]=249999;const over=points(V,ix);
  const vOk=points(V,[0]),vOver=points(V+1,[0]),iOk=points(1,new Uint32Array(I)),iOver=points(1,new Uint32Array(I+1));
  const stamp=state(e);
  assert.throws(()=>e.geometries[API](g,CAP-1));
  for(const id of [over,vOver,iOver]){assert.throws(()=>e.geometries[API](id,CAP));assert.deepEqual(state(e),stamp);}
  const bytes=e.geometries[API](g,CAP);
  assert.equal(bytes.length,CAP);assert.equal(sha(bytes),GOLD.capped.sha256);
  assert.equal(e.geometries[API](vOk,CAP).length,2000014);assert.equal(e.geometries[API](iOk,CAP).length,3000018);
  assert.deepEqual(state(e),stamp);assert.deepEqual(Buffer.from(e.geometries[API](f.g,156)),WIRE.triangles);
  mark({entry,case:"caps",gold:f.gold,vertices:V,indices:I,sixDigit:SIX,fiveDigit:I-SIX,exactCap:CAP,oneOver:CAP+1,vertexOver:V+1,indexOver:I+1,unchanged:true});
 });
 test(entry+": R84 invalid caps and lossy stream denials remain atomic",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"denials");const e=f.e;
  const colors=c=>Array.from({length:4},()=>c).flat();
  const lossy=[{indices:[]},{topology:"lines",indices:[]},{topology:"points",indices:[]},
   {colors:colors([1,0,0,.5])},{colors:colors([1,0,0,1.25])},{colors:colors([-0.125,0,1,1])},{colors:colors([1.25,0,1,1])},{uvs1:U},{tangents:TANGENTS}].map(o=>create(e,o));
  const stale=e.geometries.clone(f.g);e.geometries.remove(stale);
  const stamp=state(e),proto=Raw.prototype,original=proto[RAW];
  let coercions=0,calls=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const bad=[[-1,CAP],[.5,CAP],[2**32,CAP],[NaN,CAP],["0",CAP],[f.g,-1],[f.g,.5],[f.g,NaN],[f.g,Infinity],[f.g,CAP+1],[f.g,"156"],[f.g,{}],[f.g,hostile]];
  const disposed=owner(t,Engine),dead=create(disposed);disposed.dispose();
  try{proto[RAW]=function(){calls++;throw Error("unexpected raw");};
   for(const a of bad)assert.throws(()=>e.geometries[API](...a));
   assert.throws(()=>disposed.geometries[API](dead,CAP),/disposed/i);assert.equal(calls,0);assert.equal(coercions,0);
  }finally{proto[RAW]=original;}
  for(const id of [...lossy,stale,0xffffffff]){assert.throws(()=>e.geometries[API](id,CAP));assert.deepEqual(state(e),stamp);}
  for(const cap of [0,155]){assert.throws(()=>e.geometries[API](f.g,cap));assert.deepEqual(state(e),stamp);}
  const raw=rawCreate(t,Raw),id=raw.make("triangles",TRI);
  for(const [g,cap]of [[id,CAP+1],[id,0],[0xffffffff,CAP]])assert.throws(()=>raw.e[RAW](g,cap));
  assert.deepEqual(Buffer.from(e.geometries[API](f.g)),WIRE.triangles);assert.deepEqual(state(e),stamp);
  assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);read(e,f.g);assert.equal(create(e),stale+1);
  mark({entry,case:"denials",gold:f.gold,invalidJs:bad.length,coercions,disposalRawCalls:calls,lossy:lossy.length,staleOrUnknown:2,rawDenials:3,unchanged:true,noIdConsumed:true});
 });
}
