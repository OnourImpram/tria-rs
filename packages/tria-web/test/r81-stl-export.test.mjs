// R81 test-first: exact owned bounded local binary STL. No scene export or download.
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

const API="exportStl",RAW="export_geometry_stl",CAP=8*1024*1024,W=96,H=80;
const LIMIT=167770,LIMIT_BYTES=8388584;
const P=[1,2,3,3,2,3,1,5,3,1,2,7,10,11,12],I=[2,0,1,0,3,1,2,1,0];
const N=[1,0,0,1,0,0,1,0,0,1,0,0,1,0,0],U=[.125,.25,.875,.25,.25,.875,.5,.25,.75,.5];
const UPDATED=[1,2,3,4,2,3,1,5,3,1,2,7,10,11,12];
const COLORS=[1,0,0,1,1,0,0,1,1,0,0,1,1,0,0,1,1,0,0,1];
const TANGENTS=[1,0,0,1,1,0,0,1,1,0,0,1,1,0,0,1,1,0,0,1];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R81_STL_EXPORT_WEB "+JSON.stringify(o));
function rows(edited=false){
 const b=edited?[4,2,3]:[3,2,3];
 return [[[0,0,1],[1,5,3],[1,2,3],b],[[0,1,0],[1,2,3],[1,2,7],b],[[0,0,-1],[1,5,3],b,[1,2,3]]];
}
function literal(edited=false){
 const out=Buffer.alloc(234);out.write("Tria.rs binary",0,"ascii");out.writeUInt32LE(3,80);
 for(const [i,face] of rows(edited).entries())for(const [j,v] of face.flat().entries())out.writeFloatLE(v,84+i*50+j*4);
 return out;
}
const WIRE=literal(),EDITED=literal(true);
const GOLD={wire:sha(WIRE),edited:sha(EDITED),bytes:WIRE.length,facets:3,maxBytes:LIMIT_BYTES,maxFacets:LIMIT,maxSha256:"232b329476b4eddf2c0d1570064a4c6ef28c027e3b869726ba3c9cdb8e863e89"};
assert.equal(GOLD.wire,"4fcd29ac29a1ebef033bbced7f2d297ae9fa4c3b4fa0c8e537cafbbd82d7d598");
assert.equal(GOLD.edited,"6d228510f497d4ef915d809b4b035912b733014ca07bd82ffdf83f8937812f7f");
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[2,3,14],target:[2,3,3],up:[0,1,0],fovY:.9,near:.1,far:30});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function create(e,options={}){return e.geometries.create({positions:P,indices:I,normals:N,uvs:U,...options});}
function rawCreate(t,Raw){
 const e=new Raw(W,H);t.after(()=>e.free());
 const id=e.create_geometry(Float32Array.from(P),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(U),undefined,undefined,undefined,"triangles");return {e,id};
}
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
const state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()});
function frame(e){const b=Buffer.from(e.renderCpu());assert.equal(b.length,W*H*4);assert.ok(b.some((v,i)=>i%4!==3&&v>40));return b;}
function read(e,g,positions=P,indices=I){
 const s=e.geometries.readMesh(g);assert.deepEqual([...s.positions],positions);assert.deepEqual([...s.indices],indices);assert.equal(s.topology,"triangles");
}
function round(e,g,edited=false){
 const s=e.geometries.readAttributes(g),f=rows(edited);
 assert.equal(s.topology,"triangles");assert.deepEqual([...s.indices],[0,1,2,3,4,5,6,7,8]);
 assert.deepEqual([...s.positions],f.flatMap(a=>a.slice(1).flat()));
 assert.deepEqual([...s.normals].map(x=>x===0?0:x),f.flatMap(a=>[...a[0],...a[0],...a[0]]));
 assert.deepEqual([...s.uvs],Array(18).fill(0));assert.equal(s.colors,null);
}
function bind(e,id){return e.scene.addMesh("local facets",id,e.materials.create({unlit:true}),{position:[.125,0,0],scale:[1.25,.75,1]});}
function reference(t,Engine){
 const e=owner(t,Engine),g=create(e);assert.deepEqual(e.scene.ids(),[]);read(e,g);
 const imported=e.geometries.fromStl(WIRE);round(e,imported);
 const a=e.geometries.readAttributes(g);assert.deepEqual([...a.normals],N);assert.deepEqual([...a.uvs],U);assert.equal(a.colors,null);
 const ply=Buffer.from(e.geometries.exportPly(g));assert.ok(ply.subarray(0,40).toString("ascii").startsWith("ply\nformat binary_little_endian 1.0\n"));
 const prior=e.geometries.fromPly(ply);read(e,prior);const pa=e.geometries.readAttributes(prior);assert.deepEqual([...pa.normals],N);assert.deepEqual([...pa.uvs],U);
 e.geometries.remove(imported);e.geometries.remove(prior);
 const node=bind(e,g),rgba=frame(e),bytes=glb(e);assert.deepEqual(e.scene.getGeometries(node),[g]);
 return {e,g,rgba,bytes,gold:{...GOLD,ply:sha(ply),rgba:sha(rgba),rgbaBytes:rgba.length,glb:sha(bytes),glbBytes:bytes.length}};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"sole intended raw/public absence");
 const before=state(f.e);assert.throws(()=>f.e.geometries[API](f.g,CAP),TypeError);assert.deepEqual(state(f.e),before);
 read(f.e,f.g);assert.deepEqual(frame(f.e),f.rgba);assert.deepEqual(glb(f.e),f.bytes);
 mark({entry,case:kind+"-absent",gold:f.gold,types,errorClass:"TypeError",unchanged:true});assert.fail("R81_STL_EXPORT_REQUIRED");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R81 existing hard-normal STL reader, PLY export and range controls",t=>{
  const f=reference(t,Engine),e=f.e,clone=e.geometries.clone(f.g),prior=e.telemetry();
  e.geometries.updatePositionsRange(f.g,1,[4,2,3],1024);read(e,f.g,UPDATED);read(e,clone);assert.deepEqual(e.telemetry(),prior);
  const actual=frame(e);assert.notDeepEqual(glb(e),f.bytes);
  const edited=e.geometries.fromStl(EDITED);round(e,edited,true);
  mark({entry,case:"legacy-control",gold:f.gold,updatedGlb:sha(glb(e)),updatedRgba:sha(actual),priorStlPly:true,rangeExact:true,cloneIndependent:true});
 });
 test(entry+": R81 explicit local STL export with owned bytes and raw wire parity",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"owned");const e=f.e,stamp=state(e);
  const first=e.geometries[API](f.g);assert.equal(Object.getPrototypeOf(first),Uint8Array.prototype);assert.deepEqual(Buffer.from(first),WIRE);
  const second=e.geometries[API](f.g,234);assert.deepEqual(Buffer.from(second),WIRE);assert.notEqual(first.buffer,second.buffer);
  second.fill(0);assert.deepEqual(Buffer.from(first),WIRE);assert.deepEqual(Buffer.from(e.geometries[API](f.g,CAP)),WIRE);
  const raw=rawCreate(t,Raw);assert.deepEqual(Buffer.from(raw.e[RAW](raw.id,234)),WIRE);assert.throws(()=>raw.e[RAW](raw.id,233));
  assert.deepEqual(state(e),stamp);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);read(e,f.g);
  const id=e.geometries.fromStl(first);round(e,id);assert.deepEqual(Buffer.from(e.geometries[API](id)),WIRE);e.geometries.remove(id);
  const clone=e.geometries.clone(f.g);e.geometries.updatePositionsRange(f.g,1,[4,2,3],1024);
  assert.deepEqual(Buffer.from(e.geometries[API](f.g)),EDITED);assert.deepEqual(Buffer.from(e.geometries[API](clone)),WIRE);e.geometries.remove(clone);
  assert.deepEqual(Buffer.from(first),WIRE);assert.ok(second.every(x=>x===0));e.dispose();assert.deepEqual(Buffer.from(first),WIRE);
  mark({entry,case:"owned",gold:f.gold,exactWire:true,local:true,rawExact:true,independent:true,rangeExact:true,reimport:true,retiredCopy:true,noRender:true});
 });
 test(entry+": R81 checked exact facet and file budgets before output",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"caps");const e=f.e;
  function indices(n){const a=new Uint32Array(n*3);for(let i=0;i<a.length;i+=3){a[i]=2;a[i+1]=0;a[i+2]=1;}return a;}
  const good=create(e,{indices:indices(LIMIT)}),over=create(e,{indices:indices(LIMIT+1)});
  const before=state(e);assert.throws(()=>e.geometries[API](good,LIMIT_BYTES-1));assert.throws(()=>e.geometries[API](over,CAP));
  assert.deepEqual(state(e),before);
  const b=Buffer.from(e.geometries[API](good,LIMIT_BYTES));assert.equal(b.length,LIMIT_BYTES);assert.equal(b.readUInt32LE(80),LIMIT);
  assert.equal(sha(b),GOLD.maxSha256);assert.equal(Buffer.from(e.geometries[API](good,CAP)).compare(b),0);
  assert.deepEqual(state(e),before);assert.deepEqual(Buffer.from(e.geometries[API](f.g,234)),WIRE);
  mark({entry,case:"caps",gold:f.gold,faces:LIMIT,indices:503310,oneOverBytes:8388634,exactCap:true,wholeBytes:true,unchanged:true});
 });
 test(entry+": R81 malformed caps, stale IDs and unsupported stream denials",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"denials");const e=f.e;
  const lossy=[{topology:"lines",indices:[0,1]},{topology:"points",indices:[0,1,2]},{indices:[]},
   {colors:COLORS},{uvs1:U},{tangents:TANGENTS}].map(o=>create(e,o));
  const stale=e.geometries.clone(f.g);e.geometries.remove(stale);
  const stamp=state(e),proto=Raw.prototype,original=proto[RAW],bad=[[-1,CAP],[.5,CAP],[2**32,CAP],[NaN,CAP],["0",CAP],
   [f.g,-1],[f.g,.5],[f.g,NaN],[f.g,Infinity],[f.g,CAP+1],[f.g,"234"],[f.g,{}]];
  let calls=0;const disposed=owner(t,Engine),dead=create(disposed);disposed.dispose();
  try{proto[RAW]=function(){calls++;throw Error("unexpected raw");};
   for(const args of bad)assert.throws(()=>e.geometries[API](...args));
   assert.throws(()=>disposed.geometries[API](dead,CAP),/disposed/i);assert.equal(calls,0);
  }finally{proto[RAW]=original;}
  for(const id of [...lossy,stale,0xffffffff]){assert.throws(()=>e.geometries[API](id,CAP));assert.deepEqual(state(e),stamp);}
  for(const cap of [0,233]){assert.throws(()=>e.geometries[API](f.g,cap));assert.deepEqual(state(e),stamp);}
  const raw=rawCreate(t,Raw);assert.throws(()=>raw.e[RAW](raw.id,CAP+1));assert.throws(()=>raw.e[RAW](raw.id,0));assert.throws(()=>raw.e[RAW](0xffffffff,CAP));
  assert.deepEqual(Buffer.from(e.geometries[API](f.g,234)),WIRE);assert.deepEqual(state(e),stamp);
  assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);read(e,f.g);assert.equal(create(e),stale+1);
  mark({entry,case:"denials",gold:f.gold,invalidJs:bad.length,disposalRawCalls:calls,nativeDenials:lossy.length+4,extraRawDenials:3,unchanged:true,noIdConsumed:true});
 });
}
