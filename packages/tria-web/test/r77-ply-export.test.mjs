// R77 test first: explicit owned ordinary local PLY export; no scene/download API.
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

const API="exportPly",RAW="export_geometry_ply",CAP=8*1024*1024,W=96,H=80;
const P=[-.75,-.5,0,.75,-.5,0,.25,.75,0],N=[0,0,1,0,0,1,0,0,1];
const UV=[.125,.25,.875,.25,.25,.875],I=[0,1,2],UPDATED=[...P.slice(0,3),.625,-.5,0,...P.slice(6)];
const RGBA=[1,0,0,.25,0,1,0,.5,0,0,1,1];
const OTHER=[.25,.5,.75,0,.003125,.125,.875,.5,.0625,.375,.625,1];
const rows=[[-.75,-.5,0,0,0,1,.125,.75],[.75,-.5,0,0,0,1,.875,.75],[.25,.75,0,0,0,1,.25,.125]];
const start="ply\nformat binary_little_endian 1.0\ncomment Tria.rs\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float s\nproperty float t\n";
const colorHeader="property float red\nproperty float green\nproperty float blue\nproperty float alpha\n";
const faceHeader="element face 1\nproperty list uchar uint vertex_indices\n",end="end_header\n";
const faceBytes=Buffer.from("03000000000100000002000000","hex");
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R77_PLY_EXPORT_WEB "+JSON.stringify(o));
function literal(points=false,edited=false){
 const h=Buffer.from(start+(points?"":faceHeader)+end),b=Buffer.alloc(96);
 for(let i=0;i<3;i++)for(let j=0;j<8;j++)b.writeFloatLE(edited&&i===1&&j===0?.625:rows[i][j],32*i+4*j);
 return Buffer.concat([h,b,...(points?[]:[faceBytes])]);
}
const TRI=literal(),POINT=literal(true),EDITED=literal(false,true);
const GOLD={triangle:sha(TRI),point:sha(POINT),edited:sha(EDITED),triangleBytes:383,pointBytes:315,coloredBytes:512};
function checkWire(){
 assert.equal(TRI.length,GOLD.triangleBytes);assert.equal(POINT.length,GOLD.pointBytes);
 assert.equal(GOLD.triangle,"840cfbb74e433c1a3d595f3d0fb980a986b0265529b331642811bbfabf093776");
 assert.equal(GOLD.point,"0595c08ef32ceb94b7dbe5fbc8927a99e9f882c30a6fc4fbb3897eee1ea0d7f5");
 assert.notDeepEqual(EDITED,TRI);
}
function checkColor(b,colors){
 const header=Buffer.from(start+colorHeader+faceHeader+end);assert.equal(header.length,355);
 assert.equal(b.length,512);assert.deepEqual(b.subarray(0,355),header);
 for(let i=0;i<3;i++){
  const at=355+48*i;
  assert.deepEqual(Array.from({length:8},(_,j)=>b.readFloatLE(at+j*4)),rows[i]);
  for(let j=0;j<3;j++){const x=Math.fround(colors[i*4+j]),v=x<=.0031308?12.92*x:1.055*x**(1/2.4)-.055;
   assert.ok(Math.abs(b.readFloatLE(at+32+j*4)-v)<=1e-6);}
  assert.equal(b.readFloatLE(at+44),colors[i*4+3]);
 }
 assert.deepEqual(b.subarray(499),faceBytes);
}
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.1,far:20});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function create(e,options={}){return e.geometries.create({positions:P,indices:I,normals:N,uvs:UV,...options});}
function rawCreate(t,Raw,topology="triangles",colors=undefined){
 const e=new Raw(W,H);t.after(()=>e.free());
 const id=e.create_geometry(Float32Array.from(P),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(UV),undefined,
  colors===undefined?undefined:Float32Array.from(colors),undefined,topology);
 return {e,id};
}
function bind(e,id){return e.scene.addMesh("local triangle",id,e.materials.create({unlit:true}),{position:[.125,0,0],scale:[1.25,.75,1]});}
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
const state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()});
function frame(e){const b=Buffer.from(e.renderCpu());assert.equal(b.length,W*H*4);assert.ok(b.some((v,i)=>i%4!==3&&v>40));return b;}
function read(e,id,positions=P,topology="triangles"){
 const snap=e.geometries.readMesh(id);assert.deepEqual([...snap.positions],positions);assert.deepEqual([...snap.indices],I);assert.equal(snap.topology,topology);
}
function reference(t,Engine){
 checkWire();
 const e=owner(t,Engine),g=create(e),r=owner(t,Engine),id=r.geometries.fromPly(TRI);
 read(e,g);read(r,id);bind(e,g);bind(r,id);
 const rgba=frame(e),bytes=glb(e);assert.deepEqual(frame(r),rgba);assert.deepEqual(glb(r),bytes);
 return {e,g,r,id,rgba,bytes,gold:{...GOLD,rgba:sha(rgba),rgbaBytes:rgba.length,glb:sha(bytes),glbBytes:bytes.length}};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"sole intended raw/public absence");
 const before=state(f.e);
 assert.throws(()=>f.e.geometries[API](f.g,CAP),TypeError);
 assert.deepEqual(state(f.e),before);read(f.e,f.g);assert.deepEqual(frame(f.e),f.rgba);assert.deepEqual(glb(f.e),f.bytes);
 mark({entry,case:kind+"-absent",gold:f.gold,types,unchanged:true});assert.fail("R77_PLY_EXPORT_REQUIRED");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R77 existing ordinary PLY import, local scene and range reference",t=>{
  const f=reference(t,Engine),p=f.e.geometries.fromPly(POINT);read(f.e,p,P,"points");
  const copy=f.e.geometries.clone(f.g);const s=f.e.telemetry();
  f.e.geometries.updatePositionsRange(f.g,1,[.625,-.5,0],1024);read(f.e,f.g,UPDATED);read(f.e,copy);
  assert.deepEqual(f.e.telemetry(),s);f.r.geometries.update(f.id,{positions:UPDATED});
  assert.deepEqual(glb(f.e),glb(f.r));assert.deepEqual(frame(f.e),frame(f.r));
  assert.notDeepEqual(glb(f.e),f.bytes);
  mark({entry,case:"legacy-control",gold:f.gold,updatedGlb:sha(glb(f.e)),priorReadImport:true,rangeExact:true,cloneIndependent:true});
 });
 test(entry+": R77 explicit local owned export, range edit and retirement",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"owned");const e=f.e,stamp=state(e);
  const first=e.geometries[API](f.g);assert.equal(Object.getPrototypeOf(first),Uint8Array.prototype);
  assert.deepEqual(Buffer.from(first),TRI);assert.deepEqual(Buffer.from(e.geometries[API](f.g,383)),TRI);
  const next=e.geometries[API](f.g,CAP);assert.notEqual(first.buffer,next.buffer);
  next.fill(0);assert.deepEqual(Buffer.from(first),TRI);
  assert.deepEqual(Buffer.from(e.geometries[API](f.g)),TRI);
  assert.deepEqual(state(e),stamp);
  const own=owner(t,Engine),id=create(own);assert.deepEqual(Buffer.from(own.geometries[API](id)),TRI);
  const round=e.geometries.fromPly(first);assert.equal(round,f.g+1);read(e,round);
  assert.deepEqual(Buffer.from(e.geometries[API](round)),TRI);
  e.geometries.remove(round);
  const copy=e.geometries.clone(f.g);e.geometries.updatePositionsRange(f.g,1,[.625,-.5,0],1024);
  assert.deepEqual(Buffer.from(e.geometries[API](f.g)),EDITED);
  assert.deepEqual(Buffer.from(e.geometries[API](copy)),TRI);
  e.geometries.remove(copy);assert.deepEqual(Buffer.from(first),TRI);
  assert.deepEqual([...next],Array(TRI.length).fill(0));e.dispose();assert.deepEqual(Buffer.from(first),TRI);
  mark({entry,case:"owned",gold:f.gold,exactWire:true,local:true,independent:true,rangeExact:true,retiredCopy:true,noRender:true});
 });
 test(entry+": R77 triangle/point/color exact cap and raw parity",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"wire");const e=f.e;
  const p=create(e,{topology:"points"}),c=create(e,{colors:RGBA}),o=create(e,{colors:OTHER});
  const stamp=state(e),point=Buffer.from(e.geometries[API](p,315));
  assert.deepEqual(point,POINT);assert.throws(()=>e.geometries[API](p,314));
  const color=Buffer.from(e.geometries[API](c,512)),other=Buffer.from(e.geometries[API](o,512));checkColor(color,RGBA);checkColor(other,OTHER);
  assert.throws(()=>e.geometries[API](c,511));assert.throws(()=>e.geometries[API](o,511));
  const raw=rawCreate(t,Raw),rp=rawCreate(t,Raw,"points"),rc=rawCreate(t,Raw,"triangles",RGBA),ro=rawCreate(t,Raw,"triangles",OTHER);
  assert.deepEqual(Buffer.from(raw.e[RAW](raw.id,383)),TRI);
  assert.deepEqual(Buffer.from(rp.e[RAW](rp.id,315)),POINT);
  assert.deepEqual(Buffer.from(rc.e[RAW](rc.id,512)),color);
  assert.deepEqual(Buffer.from(ro.e[RAW](ro.id,512)),other);
  assert.throws(()=>raw.e[RAW](raw.id,382));assert.throws(()=>rp.e[RAW](rp.id,314));assert.throws(()=>rc.e[RAW](rc.id,511));
  assert.deepEqual(state(e),stamp);
  // Legal bounded importer accepts the output and preserves ordered local topology.
  const tId=e.geometries.fromPly(TRI),pId=e.geometries.fromPly(POINT),cId=e.geometries.fromPly(color);
  read(e,tId);read(e,pId,P,"points");read(e,cId);
  mark({entry,case:"wire",gold:f.gold,color:sha(color),other:sha(other),rawExact:true,exactCaps:true,reimport:true,noMutation:true});
 });
 test(entry+": R77 malformed caps, stale IDs and lossy stream denials",t=>{
  const f=reference(t,Engine);requireApi(f,Raw,entry,"denials");const e=f.e;
  const lossy=[
   {topology:"lines",indices:[0,1]},{indices:[]},{topology:"points",indices:[2,0,2]},
   {topology:"points",indices:[0,1]},{topology:"points",indices:[2,1,0]},{topology:"points",indices:[]},
   {uvs1:[.25,.5,.25,.5,.25,.5]},{tangents:[1,0,0,1,1,0,0,1,1,0,0,1]},
   {colors:[1.125,0,0,1,1,0,0,1,1,0,0,1]},{colors:[1,0,0,-.125,1,0,0,1,1,0,0,1]},
  ].map(options=>create(e,options));
  const stale=e.geometries.clone(f.g);e.geometries.remove(stale);
  const s=state(e),proto=Raw.prototype,original=proto[RAW],bad=[[-1,CAP],[.5,CAP],[2**32,CAP],[NaN,CAP],["0",CAP],
   [f.g,-1],[f.g,.5],[f.g,NaN],[f.g,Infinity],[f.g,CAP+1],[f.g,"383"],[f.g,{}]];
  let calls=0;
  const doomed=owner(t,Engine),doomedId=create(doomed);doomed.dispose();
  try{
   proto[RAW]=function(){calls++;throw Error("unexpected raw");};
   for(const args of bad)assert.throws(()=>e.geometries[API](...args));
   assert.throws(()=>doomed.geometries[API](doomedId,CAP),/disposed/i);assert.equal(calls,0);
  }finally{proto[RAW]=original;}
  const before=state(e);assert.deepEqual(before,s);
  for(const id of [...lossy,stale,0xffffffff]){assert.throws(()=>e.geometries[API](id,CAP));assert.deepEqual(state(e),s);}
  for(const cap of [0,382]){assert.throws(()=>e.geometries[API](f.g,cap));assert.deepEqual(state(e),s);}
  assert.deepEqual(Buffer.from(e.geometries[API](f.g,383)),TRI);assert.deepEqual(state(e),s);
  assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);read(e,f.g);
  const next=create(e);assert.equal(next,stale+1);
  mark({entry,case:"denials",gold:f.gold,invalidJs:bad.length,disposalRawCalls:calls,nativeDenials:lossy.length+4,unchanged:true,noIdConsumed:true});
 });
}
