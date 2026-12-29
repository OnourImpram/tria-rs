// R95 test-first stored vertex-attribute range: no live view, draw or arbitrary index stream.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {deflateSync} from "node:zlib";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const API="readAttributeRange",RAW="geometry_attribute_range",CAP=64*1024*1024,PAYLOAD=456,W=96,H=72;
const P=[-.5,-.625,-0,-.25,-.625,0,-.375,-.375,0,.25,-.625,0,.5,-.625,0,.375,-.375,-0],I=[0,1,2,3,4,5];
const N=[-0,0,2,0,-0,3,0,0,4,0,0,5,0,0,6,-0,0,7];
const U=[-0,.125,.25,.375,.5,.625,.75,.875,1,.25,.125,-0],U1=[.875,.75,.625,.5,.375,.25,.125,-0,.25,.5,.75,1];
const T=[2,-0,0,1,3,0,0,1,4,0,0,-1,5,0,0,-1,6,0,-0,1,7,0,0,-1];
const RED=[1,0,0,1],GREEN=[0,1,0,1],BLUE=[0,0,1,1];
const BLACK8=[0,0,0,255],RED8=[255,0,0,255],GREEN8=[0,255,0,255],BLUE8=[0,0,255,255],PAL=[BLACK8,RED8,GREEN8,BLUE8];
const repeat=(a,n)=>Array.from({length:n},()=>a).flat(),colors=c=>[...repeat(RED,3),...repeat(c,3)];
const streams=[["positions",0,3,P],["normals",1,3,N],["uvs",2,2,U],["uvs1",3,2,U1],["colors",5,4,colors(GREEN)],["tangents",6,4,T]];
const sha=b=>createHash("sha256").update(b).digest("hex"),hex=b=>Buffer.from(b).toString("hex");
const mark=o=>console.log("R95_VERTEX_RANGE_WEB "+JSON.stringify(o)),digest=o=>sha(Buffer.from(JSON.stringify(o)));
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
function words(xs){
 const b=Buffer.alloc(4*xs.length);
 Array.from(xs).forEach((x,i)=>b.writeFloatLE(x,4*i));
 return Array.from({length:xs.length},(_,i)=>b.readUInt32LE(4*i));
}
function wire(c){
 const b=Buffer.alloc(PAYLOAD+20);let at=0;
 for(const x of [1,0,6,6,13]){b.writeUInt32LE(x,at);at+=4;}
 for(const x of [...P,...N,...U,...U1,...colors(c),...T]){b.writeFloatLE(x,at);at+=4;}
 for(const x of I){b.writeUInt32LE(x,at);at+=4;}
 assert.equal(at,b.length);return b;
}
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
const authored=e=>e.geometries.create({positions:P,indices:I,normals:N,uvs:U,uvs1:U1,colors:colors(GREEN),tangents:T});
function setup(t,Engine){
 const e=owner(t,Engine),g=authored(e),copy=e.geometries.clone(g);
 const node=(name,id,x)=>e.scene.addMesh(name,id,e.materials.create({unlit:true,baseColor:[1,1,1,1],alphaCutoff:.5}),{position:[x,0,0]});
 return {e,g,copy,a:node("left",g,-1),b:node("right",g,1),d:node("clone",copy,0)};
}
function full(e,g,Raw,c){
 const proto=Raw.prototype,original=proto.geometry_attributes_snapshot;let observed,calls=0,snapshot;
 try{
  proto.geometry_attributes_snapshot=function(...args){calls++;const x=original.apply(this,args);observed=Buffer.from(x);return x;};
  snapshot=e.geometries.readAttributes(g,PAYLOAD);
 }finally{proto.geometry_attributes_snapshot=original;}
 assert.equal(calls,1);assert.deepEqual(observed,wire(c));
 for(const [key,,width,x]of streams){assert.ok(snapshot[key] instanceof Float32Array);assert.equal(snapshot[key].length,width*6);assert.deepEqual(words(snapshot[key]),words(key==="colors"?colors(c):x));}
 assert.equal(snapshot.sourceUv0,null);assert.deepEqual([...snapshot.indices],I);assert.equal(snapshot.topology,"triangles");
 return {observed,snapshot};
}
function expected(blue){
 const b=Buffer.from(repeat(BLACK8,W*H)),other=blue?BLUE8:GREEN8;
 for(const [shift,c]of [[-24,other],[0,GREEN8],[24,other]])for(const [left,col]of [[36,RED8],[54,c]])
  for(let y=45;y<51;y++)for(let x=left+shift;x<left+shift+6;x++)
   if(2*Math.abs(2*x+1-2*(left+shift+3))<2*y+1-90)b.set(col,(y*W+x)*4);
 return b;
}
function image(f,blue){
 const b=Buffer.from(f.e.renderCpu());assert.deepEqual(b,expected(blue));
 for(const [x,y,n]of [[15,48,f.a],[33,48,f.a],[63,48,f.b],[81,48,f.b],[39,48,f.d],[57,48,f.d],[57,30,null]]){
  const hit=f.e.pickPixel(x,y);assert.equal(hit?.nodeId??null,n);if(n!==null)assert.equal(hit.primitive.kind,"triangle");
 }
 return b;
}
function encodeFrame(b){
 const runs=[];
 for(let i=0;i<b.length;i+=4){const c=PAL.findIndex(p=>p.every((x,j)=>x===b[i+j]));assert.notEqual(c,-1);if(runs.length&&runs.at(-1)[0]===c)runs.at(-1)[1]++;else runs.push([c,1]);}
 return {bytes:b.length,sha256:sha(b),runs};
}
function state(f){
 return {telemetry:f.e.telemetry(),ids:f.e.scene.ids(),nodes:[f.a,f.b,f.d].map(n=>f.e.scene.get(n)),bindings:[f.a,f.b,f.d].map(n=>f.e.scene.getGeometries(n)),
  primary:f.e.geometries.readAttributes(f.g),copy:f.e.geometries.readAttributes(f.copy),glb:hex(glb(f.e))};
}
function rawFixture(t,Raw){
 const r=new Raw(W,H);t.after(()=>r.free());
 const id=r.create_geometry(Float32Array.from(P),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(U),Float32Array.from(U1),Float32Array.from(colors(GREEN)),Float32Array.from(T),undefined);
 assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(id,PAYLOAD)),wire(GREEN));return {r,id};
}
function reference(t,Engine,Raw){
 const f=setup(t,Engine),raw=rawFixture(t,Raw);
 const first=full(f.e,f.g,Raw,GREEN);full(f.e,f.copy,Raw,GREEN);
 const rgba=image(f,false),gold={packet:hex(first.observed),frame:encodeFrame(rgba),glb:hex(glb(f.e))};
 return {f,raw,first,gold};
}
function requireApi(x,Raw,entry,kind){
 const {f,raw,gold}=x,types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"only exact missing wrapper and raw method");
 const old=state(f),p=Buffer.from(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD));
 assert.throws(()=>f.e.geometries[API](f.g,"positions",0,1,12),TypeError);
 assert.throws(()=>raw.r[RAW](raw.id,0,0,1,12),TypeError);
 assert.deepEqual(state(f),old);assert.deepEqual(Buffer.from(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD)),p);
 mark({entry,case:kind+"-absent",goldDigest:digest(gold),types,errorClass:"TypeError",rawErrorClass:"TypeError",unchanged:true});
 assert.fail("R95_VERTEX_RANGE_REQUIRED");
}
function exactArray(v,want){
 assert.equal(Object.getPrototypeOf(v),Float32Array.prototype);assert.deepEqual(words(v),words(want));return v;
}

// Tiny supported local asset with primary sampling UV1 and distinct retained source UV0.
const IP=[-0,0,0,1,0,0,0,1,0],IN=[0,0,1,0,0,1,0,0,1],IU=[.125,.875,.5,.875,.125,.25],IU1=[.25,.75,.75,.75,.25,.25];
const IC=[1,0,0,1,0,.5,0,.5,0,0,1,.25],IT=[1,0,0,1,1,0,0,1,1,0,0,-1];
function crc32(bytes){let c=0xffffffff;for(const v of bytes){c^=v;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0);}return(c^0xffffffff)>>>0;}
function chunk(name,body){
 const h=Buffer.alloc(8);h.writeUInt32BE(body.length);h.write(name,4);const c=Buffer.alloc(4);
 c.writeUInt32BE(crc32(Buffer.concat([h.subarray(4),body])));return Buffer.concat([h,body,c]);
}
function png(){
 const h=Buffer.alloc(13);h.writeUInt32BE(1,0);h.writeUInt32BE(1,4);h[8]=8;h[9]=6;
 return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",h),chunk("IDAT",deflateSync(Buffer.from([0,255,255,255,255]))),chunk("IEND",Buffer.alloc(0))]);
}
function modelText(morph=false){
 const parts=[],bufferViews=[],accessors=[];let offset=0;
 function add(xs,type,width,componentType=5126,bounds=false){
  const size=componentType===5126?4:2,b=Buffer.alloc(xs.length*size);
  xs.forEach((x,i)=>componentType===5126?b.writeFloatLE(x,4*i):b.writeUInt16LE(x,2*i));
  parts.push(b);bufferViews.push({buffer:0,byteOffset:offset,byteLength:b.length});offset+=b.length;
  const a={bufferView:bufferViews.length-1,componentType,count:xs.length/width,type};
  if(bounds){a.min=Array.from({length:width},(_,i)=>Math.min(...xs.filter((_,j)=>j%width===i)));a.max=Array.from({length:width},(_,i)=>Math.max(...xs.filter((_,j)=>j%width===i)));}
  accessors.push(a);return accessors.length-1;
 }
 const attributes={POSITION:add(IP,"VEC3",3,5126,true),NORMAL:add(IN,"VEC3",3),TEXCOORD_0:add(IU,"VEC2",2),TEXCOORD_1:add(IU1,"VEC2",2),COLOR_0:add(IC,"VEC4",4),TANGENT:add(IT,"VEC4",4)};
 const delta=morph?add([.25,0,0,.25,0,0,.25,0,0],"VEC3",3,5126,true):null;
 const indices=add([0,1,2],"SCALAR",1,5123),binary=Buffer.concat(parts);
 return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],buffers:[{byteLength:binary.length,uri:"data:application/octet-stream;base64,"+binary.toString("base64")}],
 bufferViews,accessors,images:[{uri:"data:image/png;base64,"+png().toString("base64")}],samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],
 textures:[{source:0,sampler:0}],materials:[{pbrMetallicRoughness:{baseColorTexture:{index:0,texCoord:1}},extensions:{KHR_materials_unlit:{}}}],
 meshes:[{primitives:[{attributes,indices,material:0,...(morph?{targets:[{POSITION:delta}]}:{})}],...(morph?{weights:[0]}:{})}],
 nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
async function imported(t,morph=false){
 const e=owner(t,Asset),m=await e.models.loadGltf(modelText(morph),()=>null,{lights:false});
 const n=m.find("Panel");assert.ok(Number.isInteger(n));const ids=e.scene.getGeometries(n);assert.equal(ids.length,1);
 return {e,g:ids[0],n};
}
const importedState=x=>({telemetry:x.e.telemetry(),nodes:x.e.scene.ids(),geometry:x.e.scene.getGeometries(x.n),glb:hex(glb(x.e))});
function importedOld(x){
 const a=x.e.geometries.readAttributes(x.g,252);
 for(const [key,want]of Object.entries({positions:IP,normals:IN,uvs:IU1,uvs1:IU1,sourceUv0:IU,colors:IC,tangents:IT}))assert.deepEqual(words(a[key]),words(want));
 assert.deepEqual([...a.indices],[0,1,2]);assert.throws(()=>x.e.geometries.readAttributes(x.g,251));
 return [words(a.uvs),words(a.uvs1),words(a.sourceUv0)];
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R95 existing whole attributes and independent small-range reference",async t=>{
  const {f,raw,first,gold}=reference(t,Engine,Raw),initial=state(f);
  for(const cap of [0,8,12,16,PAYLOAD-1])assert.throws(()=>f.e.geometries.readAttributes(f.g,cap));
  assert.throws(()=>f.e.geometries.readMesh(f.g,12));
  const owned=f.e.geometries.readAttributes(f.g);owned.normals.fill(99);owned.positions.fill(99);
  assert.deepEqual(state(f),initial);
  f.e.geometries.update(f.g,{colors:colors(BLUE)});assert.deepEqual(f.e.telemetry(),initial.telemetry);
  const blue=full(f.e,f.g,Raw,BLUE);full(f.e,f.copy,Raw,GREEN);
  assert.deepEqual(words(first.snapshot.colors),words(colors(GREEN)));
  raw.r.update_geometry(raw.id,undefined,undefined,undefined,undefined,undefined,Float32Array.from(colors(BLUE)),undefined,undefined);
  const rawBlue=hex(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD));assert.equal(rawBlue,hex(blue.observed));
  const after={packet:hex(blue.observed),frame:encodeFrame(image(f,true)),glb:hex(glb(f.e))};
  let imp=null;if(Engine===Asset){const x=await imported(t),s=importedState(x);imp=importedOld(x);assert.deepEqual(importedState(x),s);}
  mark({entry,case:"control",gold,after,rawBlue,importedControl:imp,wholeBudget:PAYLOAD,wholeSmallCapDenied:true,owned:true,noReadMutation:true});
 });
 test(entry+": R95 exact bounded selected vertex streams and owned bits",t=>{
  const x=reference(t,Engine,Raw);requireApi(x,Raw,entry,"ranges");const {f,raw,gold}=x,e=f.e,proto=Raw.prototype,original=proto[RAW],legacy=proto.geometry_attributes_snapshot,initial=state(f);
  let calls=0,legacyCalls=0,expectedArgs=null;const result=[];
  try{
   proto.geometry_attributes_snapshot=function(){legacyCalls++;throw Error("unexpected whole read");};
   proto[RAW]=function(...a){calls++;assert.deepEqual(a,expectedArgs);return original.apply(this,a);};
   function query(name,code,width,first,count){
    const cap=width*count*4;expectedArgs=[f.g,code,first,count,cap];return e.geometries[API](f.g,name,first,count,cap);
   }
   for(const [name,code,w,values]of streams){
    const a=exactArray(query(name,code,w,0,1),values.slice(0,w));
    const b=exactArray(query(name,code,w,1,2),values.slice(w,3*w));
    const c=exactArray(query(name,code,w,5,1),values.slice(5*w));
    exactArray(query(name,code,w,6,0),[]);exactArray(query(name,code,w,3,0),[]);
    const before=words(b);result.push([words(a),before,words(c)]);b.fill(999);
    exactArray(query(name,code,w,1,2),values.slice(w,3*w));assert.notEqual(a.buffer,c.buffer);
   }
  }finally{proto[RAW]=original;proto.geometry_attributes_snapshot=legacy;}
  assert.equal(calls,36);assert.equal(legacyCalls,0);
  for(const [,code,w,v]of streams)exactArray(raw.r[RAW](raw.id,code,1,2,w*8),v.slice(w,3*w));
  assert.deepEqual(state(f),initial);mark({entry,case:"ranges",goldDigest:digest(gold),ranges:result,rawEqual:true,oneRawPerQuery:calls,wholeCalls:legacyCalls,owned:true,unchanged:true});
 });
 test(entry+": R95 small topologies optional streams and live shared lifetime",async t=>{
  const x=reference(t,Engine,Raw);requireApi(x,Raw,entry,"lifetime");const {f,gold}=x,e=f.e;
  const line=e.geometries.create({positions:P.slice(0,6),indices:[1,0],topology:"lines"});
  const points=e.geometries.create({positions:P.slice(0,9),indices:[2,0],topology:"points"});
  const box=e.geometries.primitive("box"),empty=e.geometries.edges(box,Math.PI);
  const wide=e.geometries.create({positions:Array.from({length:4097},(_,i)=>[i,0,-0]).flat(),indices:[0],topology:"points"});
  const retired=e.geometries.clone(f.g),old=state(f);
  const l=exactArray(e.geometries[API](line,"positions",1,1,12),P.slice(3,6));
  const p=exactArray(e.geometries[API](points,"positions",2,1,12),P.slice(6,9));
  const w=exactArray(e.geometries[API](wide,"positions",4096,1,12),[4096,0,-0]);
  exactArray(e.geometries[API](line,"normals",0,2,24),Array(6).fill(0));
  exactArray(e.geometries[API](points,"uvs",1,2,16),Array(4).fill(0));
  for(const a of ["positions","normals","uvs"])exactArray(e.geometries[API](empty,a,0,0,0),[]);
  for(const a of ["uvs1","sourceUv0","colors","tangents"])assert.throws(()=>e.geometries[API](empty,a,0,0,0));
  assert.throws(()=>e.geometries[API](f.g,"sourceUv0",0,1,8));
  assert.throws(()=>e.geometries.readAttributes(wide,12));
  const first=exactArray(e.geometries[API](f.g,"colors",3,3,48),repeat(GREEN,3));
  const clone=exactArray(e.geometries[API](f.copy,"colors",3,3,48),repeat(GREEN,3));
  const prior=exactArray(e.geometries[API](retired,"colors",3,3,48),repeat(GREEN,3));
  assert.deepEqual(state(f),old);
  e.geometries.update(f.g,{colors:colors(BLUE)});
  const changed=exactArray(e.geometries[API](f.g,"colors",3,3,48),repeat(BLUE,3));
  const copy=exactArray(e.geometries[API](f.copy,"colors",3,3,48),repeat(GREEN,3));
  assert.deepEqual(words(first),words(clone));assert.deepEqual(words(copy),words(prior));
  assert.deepEqual(e.scene.getGeometries(f.a),[f.g]);assert.deepEqual(e.scene.getGeometries(f.b),[f.g]);assert.deepEqual(e.scene.getGeometries(f.d),[f.copy]);
  e.geometries.remove(retired);assert.throws(()=>e.geometries[API](retired,"colors",3,3,48));
  assert.equal(e.geometries.primitive("box"),box);const updated=encodeFrame(image(f,true));
  let imp=null;if(Engine===Asset){
   const asset=await imported(t),s=importedState(asset);const legacy=importedOld(asset);
   imp=[words(exactArray(asset.e.geometries[API](asset.g,"uvs",1,2,16),IU1.slice(2))),words(exactArray(asset.e.geometries[API](asset.g,"uvs1",1,2,16),IU1.slice(2))),words(exactArray(asset.e.geometries[API](asset.g,"sourceUv0",1,2,16),IU.slice(2)))];
   assert.deepEqual(legacy[2],words(IU));assert.deepEqual(importedState(asset),s);
   const m=await imported(t,true),m0=importedState(m);assert.throws(()=>m.e.geometries[API](m.g,"positions",0,1,12));assert.deepEqual(importedState(m),m0);
  }
  e.dispose();assert.deepEqual(words(first),words(repeat(GREEN,3)));assert.deepEqual(words(prior),words(repeat(GREEN,3)));assert.deepEqual(words(changed),words(repeat(BLUE,3)));
  mark({entry,case:"lifetime",goldDigest:digest(gold),topologies:[words(l),words(p),words(w)],edit:[words(first),words(changed),words(copy),words(prior)],updated,importedRanges:imp,morphDenied:Engine===Asset,presentEmpty:true,optionalAbsent:true,wideVertices:4097,ownedAfterDispose:true});
 });
 test(entry+": R95 strict primitive selected cap and intrinsic transport denials",t=>{
  const x=reference(t,Engine,Raw);requireApi(x,Raw,entry,"denials");const {f,raw,gold}=x,e=f.e,proto=Raw.prototype,original=proto[RAW];
  const retired=e.geometries.clone(f.g);e.geometries.remove(retired);
  const dead=owner(t,Engine),deadId=authored(dead);dead.dispose();
  const doomed=owner(t,Engine),doomedId=authored(doomed);
  let calls=0,coercions=0,metadataReads=0;
  const poison={[Symbol.toPrimitive](){coercions++;throw Error("coercion");}};
  const base=[f.g,"positions",0,1,12],bad=[],nums=[-1,.5,2**32,NaN,Infinity,"0",poison,null,undefined,true,1n,Symbol("bad")];
  for(const i of [0,2,3,4])for(const n of nums){const a=base.slice();a[i]=n;bad.push(a);}
  for(const n of ["indices","Positions","",null,undefined,0,poison,true,1n,Symbol("bad")]){const a=base.slice();a[1]=n;bad.push(a);}
  bad.push([f.g,"positions",0,1,CAP+1],[f.g,"positions",0xffffffff,1,CAP],[f.g,"positions",0,2,23],[f.g,"positions",0,0xffffffff,CAP]);
  const initial=state(f);
  try{
   proto[RAW]=()=>{calls++;throw Error("unexpected raw");};
   for(const a of bad)assert.throws(()=>e.geometries[API](...a));
   assert.throws(()=>dead.geometries[API](deadId,"positions",0,1,12),/disposed/i);assert.equal(calls,0);assert.equal(coercions,0);
   const detached=new Float32Array(3);structuredClone(detached.buffer,{transfer:[detached.buffer]});
   const invalid=[null,{},[0,0,0],new Uint32Array(3),new Uint8Array(12),new Float64Array(3),new DataView(new ArrayBuffer(12)),
    new Float32Array(2),new Float32Array(4),Float32Array.from([NaN,0,0]),Float32Array.from([0,Infinity,0]),new Float32Array(new SharedArrayBuffer(12)),detached,
    new Proxy(new Float32Array(3),{}),Object.create(Float32Array.prototype)];
   for(const p of invalid){proto[RAW]=()=>p;assert.throws(()=>e.geometries[API](...base));}
   const foreign=runInNewContext("new Float32Array([99,-.5,-.625,-0,99])"),view=foreign.subarray(1,4);
   for(const n of ["buffer","byteLength","byteOffset","length"])Object.defineProperty(view,n,{get(){metadataReads++;throw Error("own view metadata");}});
   proto[RAW]=()=>view;const owned=exactArray(e.geometries[API](...base),P.slice(0,3));foreign.fill(1);exactArray(owned,P.slice(0,3));assert.equal(metadataReads,0);
   proto[RAW]=()=>{doomed.dispose();return Float32Array.from(P.slice(0,3));};
   assert.throws(()=>doomed.geometries[API](doomedId,"positions",0,1,12),/disposed/i);
  }finally{proto[RAW]=original;}
  assert.throws(()=>e.geometries[API](retired,"positions",0,0,0));
  assert.throws(()=>e.geometries[API](0xffffffff,"positions",0,0,0));
  assert.throws(()=>e.geometries[API](f.g,"positions",7,0,0));
  assert.throws(()=>e.geometries[API](f.g,"positions",5,2,24));
  assert.throws(()=>e.geometries[API](f.g,"sourceUv0",0,1,8));
  const rawBefore=hex(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD)),rr=raw.r.clone_geometry(raw.id);raw.r.remove_geometry(rr);
  const rawBad=[[raw.id,7,0,1,12],[raw.id,0,7,0,0],[raw.id,0,5,2,24],[raw.id,0,0xffffffff,1,CAP],[raw.id,0,0,1,11],[raw.id,0,0,0,CAP+1],[raw.id,4,0,1,8],[rr,0,0,0,0],[0xffffffff,0,0,0,0]];
  for(const args of rawBad)assert.throws(()=>raw.r[RAW](...args));
  assert.equal(hex(raw.r.geometry_attributes_snapshot(raw.id,PAYLOAD)),rawBefore);
  assert.deepEqual(state(f),initial);assert.equal(authored(e),retired+1);assert.equal(raw.r.clone_geometry(raw.id),rr+1);
  mark({entry,case:"denials",goldDigest:digest(gold),invalidJs:bad.length,rawCalls:calls,coercions,malformedPackets:15,metadataReads,offsetCrossRealmOwned:true,rawDenials:rawBad.length,wrapperNativeDenials:5,disposedPrePost:true,noIdConsumed:true,unchanged:true});
 });
}
