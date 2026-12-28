// R88 test-only: stored tangent regeneration, not MikkTSpace or posed geometry.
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

const API="recomputeTangents", RAW="recompute_geometry_tangents", CAP=64*1024*1024, PAYLOAD=312;
const W=96,H=72,P=[-.25,-.25,0,.25,-.25,0,.25,.25,0,-.25,.25,0],I=[0,1,2,0,2,3],UV=[0,0,1,0,1,1,0,1];
const PX=[1,0,0,1],MX=[1,0,0,-1],MY=[0,1,0,-1],PY=[0,1,0,1],FALLBACK=[-1,0,0,1];
const BLACK=[0,0,0,255],RED=[255,0,0,255],GREEN=[0,255,0,255],BLUE=[0,0,255,255];
const repeat=(a,n)=>Array.from({length:n},()=>a).flat(),N=repeat([0,0,1],4),U1=repeat([.25,.75],4),C=repeat([1,1,1,1],4),T=repeat(PX,4),SMALL=2**-14;
const pinfo=b=>({bytes:b.length,sha256:createHash("sha256").update(b).digest("hex")});
const canon=a=>Array.from(a,v=>v===0?0:v);
const expectedFrame=Buffer.from(repeat(BLACK,W*H));
for(const [cx,rgba] of [[24,RED],[72,GREEN],[48,BLUE]])for(let y=30;y<42;y++)for(let x=cx-6;x<cx+6;x++)expectedFrame.set(rgba,(y*W+x)*4);
function wire(t){
 const streams=[P,N,UV,U1,C,...(t===null?[]:[t])],hdr=[1,0,4,6,t===null?5:13],b=Buffer.alloc(4*(hdr.length+streams.flat().length+I.length));
 let i=0;
 for(const x of hdr){b.writeUInt32LE(x,i);i+=4;}
 for(const x of streams.flat()){b.writeFloatLE(x,i);i+=4;}
 for(const x of I){b.writeUInt32LE(x,i);i+=4;}
 assert.equal(i,b.length);return b;
}
const oldWire=wire(null),newWire=wire(T),gold={rgba:pinfo(expectedFrame),before:pinfo(oldWire),after:pinfo(newWire)};
const mark=o=>console.log("R88_TANGENT_WEB "+JSON.stringify(o));
function owner(t,Engine,orthographic=true){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 if(orthographic)e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
 e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function authored(e,smooth=false){
 return e.geometries.create({positions:P,indices:I,...(smooth?{}:{normals:N}),uvs:UV,uvs1:U1,colors:C});
}
function setup(t,Engine,orthographic=true){
 const e=owner(t,Engine,orthographic),id=authored(e),copy=e.geometries.clone(id);
 const nodes=[e.scene.addMesh("left",id,e.materials.create({unlit:true,baseColor:[1,0,0,1]}),{position:[-1,0,0]}),
 e.scene.addMesh("right",id,e.materials.create({unlit:true,baseColor:[0,1,0,1]}),{position:[1,0,0]}),
 e.scene.addMesh("copy",copy,e.materials.create({unlit:true,baseColor:[0,0,1,1]}))];
 return {e,id,copy,nodes};
}
function frame(f){
 const b=Buffer.from(f.e.renderCpu());assert.deepEqual(b,expectedFrame);
 for(const [x,n] of [[24,f.nodes[0]],[72,f.nodes[1]],[48,f.nodes[2]]])assert.equal(f.e.pickPixel(x,36)?.nodeId,n);
 return b;
}
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
// Orthographic JSON export is deliberately unsupported. Snapshot the active
// camera and exact denial here; separate perspective fixtures check real JSON
// without switching the active projection or disturbing render history.
function state(f){
 const e=f.e,orthographic=e.camera.getOrthographicBounds();
 if(orthographic!==null)assert.throws(()=>e.exportSceneJson(),{name:"Error",message:"scene JSON export does not support an orthographic camera"});
 const camera=orthographic??e.camera.get(),json=orthographic===null?e.exportSceneJson():null;
 return {ids:e.scene.ids(),nodes:f.nodes.map(n=>e.scene.get(n)),bindings:f.nodes.map(n=>e.scene.getGeometries(n)),
 materials:f.nodes.map(n=>e.scene.getMaterials(n)),camera,cameraUp:e.camera.getUp(),json,glb:glb(e),telemetry:e.telemetry(),
 source:e.geometries.readAttributes(f.id),copy:e.geometries.readAttributes(f.copy)};
}
function snap(a,t){
 assert.deepEqual([...a.positions],P);assert.deepEqual([...a.indices],I);assert.deepEqual([...a.normals],N);
 assert.deepEqual([...a.uvs],UV);assert.deepEqual([...a.uvs1],U1);assert.equal(a.sourceUv0,null);assert.deepEqual([...a.colors],C);
 assert.equal(a.topology,"triangles");if(t===null)assert.equal(a.tangents,null);else{assert.ok(a.tangents instanceof Float32Array);assert.deepEqual(canon(a.tangents),t);}
 return a;
}
function glbTangents(b,t){
 assert.equal(b.readUInt32LE(0),0x46546c67);assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);
 const n=b.readUInt32LE(12);assert.equal(b.readUInt32LE(16),0x4e4f534a);const d=JSON.parse(b.subarray(20,20+n));const k=20+n;
 assert.equal(b.readUInt32LE(k+4),0x004e4942);assert.equal(k+8+b.readUInt32LE(k),b.length);const bin=b.subarray(k+8);
 for(const name of ["left","right","copy"]){
  const node=d.nodes.find(v=>v.name===name);assert.ok(node);const m=d.meshes[node.mesh];assert.equal(m.primitives.length,1);
  const a=m.primitives[0].attributes,want=name==="copy"?null:t;
  if(want===null){assert.equal(a.TANGENT,undefined);continue;}
  const q=d.accessors[a.TANGENT],v=d.bufferViews[q.bufferView];assert.equal(q.type,"VEC4");assert.equal(q.count,4);assert.equal(q.componentType,5126);
  const start=(q.byteOffset??0)+(v.byteOffset??0),stride=v.byteStride??16,vals=[];
  for(let i=0;i<4;i++)for(let j=0;j<4;j++)vals.push(bin.readFloatLE(start+i*stride+4*j));
  assert.deepEqual(canon(vals),want,name);
 }
}
function rawControl(t,Raw){
 const r=new Raw(W,H);t.after(()=>r.free());const id=r.create_geometry(Float32Array.from(P),Uint32Array.from(I),Float32Array.from(N),
 Float32Array.from(UV),Float32Array.from(U1),Float32Array.from(C),undefined,undefined);
 assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(id,PAYLOAD-64)),oldWire);return {r,id};
}
function manual(e,id,t=T){assert.equal(e.geometries.update(id,{tangents:t}),e.geometries);}
function reference(t,Engine,Raw){
 const f=setup(t,Engine),r=setup(t,Engine),raw=rawControl(t,Raw);
 assert.deepEqual(frame(f),frame(r));snap(f.e.geometries.readAttributes(f.id),null);snap(f.e.geometries.readAttributes(f.copy),null);
 const before=glb(f.e);glbTangents(before,null);manual(r.e,r.id);const after=glb(r.e);
 glbTangents(after,T);assert.notDeepEqual(before,after);assert.deepEqual(frame(r),expectedFrame);
 return {f,r,raw,before,after};
}
function requireApi(t,Engine,f,Raw,entry,k){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);
 const s=state(f);assert.throws(()=>f.e.geometries[API](f.id,PAYLOAD),TypeError);
 assert.deepEqual(state(f),s);assert.deepEqual(frame(f),expectedFrame);
 const p=setup(t,Engine,false),ps=state(p);assert.equal(p.e.camera.getOrthographicBounds(),null);assert.equal(typeof ps.json,"string");
 assert.throws(()=>p.e.geometries[API](p.id,PAYLOAD),TypeError);assert.deepEqual(state(p),ps);
 mark({entry,case:k+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});assert.fail("R88_TANGENT_REGENERATION_REQUIRED");
}
const A=[0,0,0,1,0,0,0,1,0],tri=[0,1,2];
const chart=(name,uv,want,p=A,i=tri)=>({name,uv,p,i,want});
const charts=[
 chart("ordinary",[0,0,1,0,0,1],repeat(PX,3)),
 chart("mirror",[0,0,1,0,0,-1],repeat(MX,3)),
 chart("swap",[0,0,0,1,1,0],repeat(MY,3)),
 chart("atlas",[0,0,0,SMALL,SMALL,0],repeat(MY,3)),
 chart("quad",UV,repeat(PX,4),[0,0,0,1,0,0,1,1,0,0,1,0],I),
 chart("mixed",[0,0,1,0,0,1,SMALL,0,0,SMALL],[Math.fround(.6),Math.fround(.8),0,1,...PX,...PX,...PY,...PY],
 [0,0,0,3,0,0,0,1,0,0,4*SMALL,0,-SMALL,0,0],[0,1,2,0,3,4]),
 chart("degenerate",[0,0,0,0,0,0],repeat(FALLBACK,3)),
 chart("unused",[0,0,1,0,0,1,.5,.5],[...repeat(PX,3),...FALLBACK],[...A,8,8,8]),
];
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R88 existing manual tangent stream and complete independent frame",t=>{
  const {f,r,raw,after}=reference(t,Engine,Raw);const stamp=f.e.telemetry(),owned=snap(f.e.geometries.readAttributes(f.id),null);
  manual(f.e,f.id);assert.deepEqual(f.e.telemetry(),stamp);snap(f.e.geometries.readAttributes(f.id),T);snap(owned,null);
  assert.deepEqual(f.e.scene.getGeometries(f.nodes[0]),[f.id]);assert.deepEqual(f.e.scene.getGeometries(f.nodes[1]),[f.id]);assert.deepEqual(f.e.scene.getGeometries(f.nodes[2]),[f.copy]);snap(f.e.geometries.readAttributes(f.copy),null);
  assert.deepEqual(glb(f.e),after);assert.deepEqual(glb(f.e),glb(r.e));assert.deepEqual(frame(f),expectedFrame);
  assert.deepEqual(Buffer.from(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD-64)),oldWire);
  mark({entry,case:"control",gold,manualExact:true,independentGlb:true,cloneIndependent:true,sharedUsers:true,fullRgba:true,noRender:true});
 });
 test(entry+": R88 same-ID tangent bridge exact byte cap and owned prior snapshots",t=>{
  const {f,raw,after,before}=reference(t,Engine,Raw);requireApi(t,Engine,f,Raw,entry,"bridge");
  const e=f.e,prior=state(f),stamp=e.telemetry(),owned=snap(e.geometries.readAttributes(f.id),null);
  const p=setup(t,Engine,false),pr=setup(t,Engine,false),ps=state(p);assert.equal(typeof ps.json,"string");
  assert.throws(()=>p.e.geometries[API](p.id,PAYLOAD-1));assert.deepEqual(state(p),ps);
  assert.throws(()=>e.geometries[API](f.id,PAYLOAD-1));assert.deepEqual(state(f),prior);
  assert.throws(()=>raw.r[RAW](raw.id,PAYLOAD-1));assert.deepEqual(Buffer.from(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD-64)),oldWire);
  assert.equal(e.geometries[API](f.id,PAYLOAD),e.geometries);raw.r[RAW](raw.id,PAYLOAD);
  assert.deepEqual(Buffer.from(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD)),newWire);
  snap(e.geometries.readAttributes(f.id),T);snap(owned,null);snap(e.geometries.readAttributes(f.copy),null);
  assert.deepEqual(e.scene.getGeometries(f.nodes[0]),[f.id]);assert.deepEqual(e.scene.getGeometries(f.nodes[1]),[f.id]);assert.deepEqual(e.scene.getGeometries(f.nodes[2]),[f.copy]);
  assert.deepEqual(e.telemetry(),stamp);assert.notDeepEqual(glb(e),before);assert.deepEqual(glb(e),after);glbTangents(glb(e),T);
  const s=state(f);e.geometries[API](f.id,PAYLOAD);assert.deepEqual(state(f),s);
  p.e.geometries[API](p.id,PAYLOAD);manual(pr.e,pr.id);
  assert.equal(p.e.exportSceneJson(),pr.e.exportSceneJson());
  const updated=state(p);p.e.geometries[API](p.id,PAYLOAD);assert.deepEqual(state(p),updated);
  const out=snap(e.geometries.readAttributes(f.id),T);out.tangents.fill(0);snap(e.geometries.readAttributes(f.id),T);
  assert.deepEqual(frame(f),expectedFrame);
  mark({entry,case:"bridge",gold,payload312:true,growthGuard:true,rawExact:true,ownedOldAndNew:true,sharedUsers:true,cloneIndependent:true,exactRepeat:true,independentGlb:true,fullRgba:true,noRender:true});
 });
 test(entry+": R88 indexed represented chart directions, handedness and primitive policy",t=>{
  const {f}=reference(t,Engine,Raw);requireApi(t,Engine,f,Raw,entry,"policy");const e=f.e,rows=[];
  for(const c of charts){
   const vc=c.p.length/3,id=e.geometries.create({positions:c.p,indices:c.i,normals:repeat([0,0,1],vc),uvs:c.uv,tangents:repeat([0,1,0,-1],vc)});
   const before=e.geometries.readAttributes(id),other=({...before,tangents:null});
   e.geometries[API](id,CAP);const a=e.geometries.readAttributes(id);
   assert.deepEqual(canon(a.tangents),c.want);assert.deepEqual({...a,tangents:null},other);
   e.geometries[API](id,CAP);assert.deepEqual(e.geometries.readAttributes(id),a);
   rows.push({name:c.name,xyzw:canon(a.tangents)});
  }
  const smooth=authored(e,true);e.geometries[API](smooth,PAYLOAD);const n=e.geometries.readAttributes(smooth).normals;
  e.geometries.updatePositionsRange(smooth,1,[.25,-.25,.5],PAYLOAD);
  assert.notDeepEqual(e.geometries.readAttributes(smooth).normals,n);
  const primitive=e.geometries.primitive("box");assert.equal(e.geometries.readAttributes(primitive).tangents,null);
  assert.throws(()=>e.geometries[API](primitive,0));assert.equal(e.geometries.primitive("box"),primitive);
  e.geometries[API](primitive,CAP);assert.notEqual(e.geometries.primitive("box"),primitive);assert.ok(e.geometries.readAttributes(primitive).tangents instanceof Float32Array);
  assert.deepEqual(frame(f),expectedFrame);
  mark({entry,case:"policy",gold,rows,overwrite:true,retainedOtherStreams:true,smoothPolicy:true,primitiveDenialRetains:true,primitiveChangedEvicts:true,fullRgba:true});
 });
 test(entry+": R88 strict primitive inputs, native atomic denials and disposed owner",t=>{
  const {f,raw}=reference(t,Engine,Raw);requireApi(t,Engine,f,Raw,entry,"denials");const e=f.e,proto=Raw.prototype,original=proto[RAW];
  let coercions=0,calls=0;const hostile={valueOf(){coercions++;throw Error("coercion");},[Symbol.toPrimitive](){coercions++;throw Error("coercion");}};
  const invalid=[-1,.5,2**32,NaN,Infinity,"1",true,null,undefined,1n,Symbol(),hostile],badCap=[-1,.5,CAP+1,NaN,Infinity,"312",false,null,undefined,1n,Symbol(),hostile];
  try{
   proto[RAW]=function(){calls++;throw Error("unexpected raw");};
   for(const id of invalid)assert.throws(()=>e.geometries[API](id,PAYLOAD));
   for(const cap of badCap)assert.throws(()=>e.geometries[API](f.id,cap));
   assert.equal(calls,0);assert.equal(coercions,0);
  }finally{proto[RAW]=original;}
  const line=e.geometries.create({positions:[0,0,0,1,0,0],topology:"lines"});
  const point=e.geometries.create({positions:[0,0,0],topology:"points"});
  const empty=e.geometries.create({positions:P,indices:[]});
  const stale=e.geometries.clone(f.id);e.geometries.remove(stale);const s=state(f);
  for(const [id,cap] of [[f.id,PAYLOAD-1],[f.id,0],[line,CAP],[point,CAP],[empty,CAP],[stale,CAP],[0xffffffff,CAP]]){
   assert.throws(()=>e.geometries[API](id,cap));assert.deepEqual(state(f),s);
  }
  const p=setup(t,Engine,false),pe=p.e;
  assert.equal(pe.geometries.create({positions:[0,0,0,1,0,0],topology:"lines"}),line);
  assert.equal(pe.geometries.create({positions:[0,0,0],topology:"points"}),point);
  assert.equal(pe.geometries.create({positions:P,indices:[]}),empty);
  assert.equal(pe.geometries.clone(p.id),stale);pe.geometries.remove(stale);
  const ps=state(p);assert.equal(typeof ps.json,"string");assert.equal(p.id,f.id);
  for(const [id,cap] of [[p.id,PAYLOAD-1],[p.id,0],[line,CAP],[point,CAP],[empty,CAP],[stale,CAP],[0xffffffff,CAP]]){
   assert.throws(()=>pe.geometries[API](id,cap));assert.deepEqual(state(p),ps);
  }
  assert.throws(()=>raw.r[RAW](raw.id,CAP+1));assert.deepEqual(Buffer.from(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD-64)),oldWire);
  assert.equal(e.geometries.clone(f.id),stale+1);assert.deepEqual(frame(f),expectedFrame);
  const doomed=owner(t,Engine),id=authored(doomed);doomed.dispose();let disposed=0;
  try{proto[RAW]=function(){disposed++;throw Error("disposed raw");};assert.throws(()=>doomed.geometries[API](id,PAYLOAD),/disposed/i);assert.equal(disposed,0);}finally{proto[RAW]=original;}
  mark({entry,case:"denials",gold,invalidJs:invalid.length+badCap.length,invalidJsRawCalls:0,coercions:0,nativeDenials:7,rawCapDenial:true,disposedRawCalls:0,nextIdExact:true,unchanged:true,fullRgba:true});
 });
}
