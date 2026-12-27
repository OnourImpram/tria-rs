// R79 test-first: complete independent stored static streams, not a live attribute alias.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {deflateSync} from "node:zlib";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const API="readAttributes",RAW="geometry_attributes_snapshot",CAP=64*1024*1024;
const P=[-0,0,0,1,0,0,0,1,0],I=[0,1,2],N=[0,0,1,0,0,1,0,0,1];
const U=[.125,.875,.5,.875,.125,.25],U1=[.25,.75,.75,.75,.25,.25];
const C=[1,0,0,1,0,.5,0,.5,0,0,1,.25],T=[1,0,0,1,1,0,0,1,1,0,0,-1];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R79_GEOMETRY_ATTRIBUTES "+JSON.stringify(o));
function literal(header,streams,indices) {
 const b=Buffer.alloc(4*(header.length+streams.flat().length+indices.length));let i=0;
 for(const x of header){b.writeUInt32LE(x,i);i+=4;}
 for(const s of streams)for(const x of s){b.writeFloatLE(x,i);i+=4;}
 for(const x of indices){b.writeUInt32LE(x,i);i+=4;}
 assert.equal(i,b.length);return b;
}
const oldWire=literal([0,3,3],[P],I),full=literal([1,0,3,3,13],[P,N,U,U1,C,T],I);
const hidden=literal([1,0,3,3,15],[P,N,U1,U1,U,C,T],I);
const line=literal([1,1,2,2,0],[P.slice(0,6),Array(6).fill(0),Array(4).fill(0)],[1,0]);
const points=literal([1,2,3,2,0],[P,Array(9).fill(0),Array(6).fill(0)],[2,0]);
const empty=literal([1,1,0,0,0],[],[]);
const gold={
 old:{bytes:60,sha256:"e6cf284103ac6adb0c244889527576732b864507a10d5c62d951235cecfd39cb"},
 full:{bytes:248,sha256:"e0a5faedd6e22afa89e2d72dfbde0a1ccedad76cbb4c11630e07d0d3dd3cef20"},
 hidden:{bytes:272,sha256:"b8ec34763a02b68821c17a6c7a8cfec9a42f80cb735a2642cb51900376f81b67"},
 line:{bytes:92,sha256:"14a37887612f644688f38b4a4872f1bd79326935b1304bba6531bcb2aba87b99"},
 points:{bytes:124,sha256:"d38a2cdde16640608b548ce5789d821a231f45398c7d190eac894a343efa4eaf"},
 empty:{bytes:20,sha256:"2443085e6d56c5a38e87a1a3153ea6e48d03f3e53aeb0a1b98c02f948493a8e8"}
};
for(const [k,b] of Object.entries({old:oldWire,full,hidden,line,points,empty}))assert.deepEqual({bytes:b.length,sha256:sha(b)},gold[k]);
function own(t,Engine){
 const e=new Engine(48,48);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
const options={positions:P,indices:I,normals:N,uvs:U,uvs1:U1,colors:C,tangents:T};
const create=e=>e.geometries.create(options);
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
const state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()});
const frame=e=>Buffer.from(e.renderCpu());
function readOld(e,g,p=P,i=I,topology="triangles"){
 const a=e.geometries.readMesh(g);assert.deepEqual(Object.keys(a).sort(),["indices","positions","topology"]);
 assert.deepEqual([...a.positions],p);assert.deepEqual([...a.indices],i);assert.equal(a.topology,topology);
 return a;
}
function rawControl(t,Raw){
 const r=new Raw(48,48);t.after(()=>r.free());
 const id=r.create_geometry(Float32Array.from(P),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(U),
 Float32Array.from(U1),Float32Array.from(C),Float32Array.from(T),undefined);
 assert.deepEqual(Buffer.from(r.geometry_mesh_snapshot(id,48)),oldWire);
 assert.throws(()=>r.geometry_mesh_snapshot(id,47));return {r,id};
}
function glbAccessors(bytes){
 assert.equal(bytes.readUInt32LE(0),0x46546c67);assert.equal(bytes.readUInt32LE(4),2);assert.equal(bytes.readUInt32LE(8),bytes.length);
 const n=bytes.readUInt32LE(12);assert.equal(bytes.readUInt32LE(16),0x4e4f534a);
 const d=JSON.parse(bytes.subarray(20,20+n));const k=20+n;
 assert.equal(bytes.readUInt32LE(k+4),0x004e4942);assert.equal(k+8+bytes.readUInt32LE(k),bytes.length);
 const primitive=d.meshes[0].primitives[0],bin=bytes.subarray(k+8);
 function values(aid,width){
  const a=d.accessors[aid],v=d.bufferViews[a.bufferView],size=a.componentType===5123?2:4;
  assert.ok([5123,5125,5126].includes(a.componentType));
  const at=(a.byteOffset??0)+(v.byteOffset??0),stride=v.byteStride??width*size;
  return Array.from({length:a.count*width},(_,i)=>{const j=at+Math.floor(i/width)*stride+(i%width)*size;
   return a.componentType===5126?bin.readFloatLE(j):a.componentType===5123?bin.readUInt16LE(j):bin.readUInt32LE(j);});
 }
 return {primitive,doc:d,read:(name,width)=>values(primitive.attributes[name],width),indices:()=>values(primitive.indices,1)};
}
function checkGlb(bytes,imported=false){
 const a=glbAccessors(bytes);
 assert.deepEqual(a.indices(),I);
 // GLB writer may canonicalize vector zero signs, unlike the stored-byte snapshot.
 for(const [name,width,want] of [["POSITION",3,P],["NORMAL",3,N],["TEXCOORD_0",2,U],["TEXCOORD_1",2,U1],["COLOR_0",4,C],["TANGENT",4,T]]){
  assert.deepEqual(a.read(name,width).map(x=>x===0?0:x),want.map(x=>x===0?0:x),name);
 }
 if(imported)assert.equal(a.doc.materials[a.primitive.material].pbrMetallicRoughness.baseColorTexture.texCoord,1);
}
function reference(t,Engine,Raw){
 const e=own(t,Engine),g=create(e),raw=rawControl(t,Raw);
 assert.deepEqual(e.scene.ids(),[]);const s=e.telemetry(),old=readOld(e,g);old.positions[0]=3;old.indices[0]=2;readOld(e,g);
 assert.equal(Object.is(readOld(e,g).positions[0],-0),true);assert.deepEqual(e.telemetry(),s);
 const mat=e.materials.create({unlit:true}),node=e.scene.addMesh("authored triangle",g,mat,{position:[.125,0,0]});
 const rgba=frame(e);assert.equal(rgba.length,48*48*4);assert.ok(rgba.some((v,i)=>i%4!==3&&v>0));
 const bytes=glb(e);checkGlb(bytes);const before=state(e);
 assert.throws(()=>e.geometries.readMesh(g,47));assert.deepEqual(state(e),before);
 assert.deepEqual(e.scene.getGeometries(node),[g]);assert.deepEqual(frame(e),rgba);assert.deepEqual(glb(e),bytes);
 return {e,g,raw,rgba,bytes};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"sole exact missing public/raw attribute bridge");
 const before=state(f.e);
 assert.throws(()=>f.e.geometries[API](f.g,CAP),TypeError);assert.deepEqual(state(f.e),before);
 readOld(f.e,f.g);assert.deepEqual(frame(f.e),f.rgba);assert.deepEqual(glb(f.e),f.bytes);
 mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});
 assert.fail("R79_GEOMETRY_ATTRIBUTES_REQUIRED");
}
const keys=["colors","indices","normals","positions","sourceUv0","tangents","topology","uvs","uvs1"];
function typed(s,name,ctor,want){
 const a=s[name];if(want===null){assert.equal(a,null,name);return;}
 assert.equal(Object.getPrototypeOf(a),ctor.prototype,name);assert.deepEqual([...a],want,name);
}
function snap(s,p=P,i=I,n=N,u=U,u1=U1,src=null,c=C,t=T,topology="triangles"){
 assert.deepEqual(Object.keys(s).sort(),keys);assert.equal(s.topology,topology);
 for(const [k,w] of Object.entries({positions:p,normals:n,uvs:u,uvs1:u1,sourceUv0:src,colors:c,tangents:t}))typed(s,k,Float32Array,w);
 typed(s,"indices",Uint32Array,i);return s;
}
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
 const attributes={POSITION:add(P,"VEC3",3,5126,true),NORMAL:add(N,"VEC3",3),TEXCOORD_0:add(U,"VEC2",2),TEXCOORD_1:add(U1,"VEC2",2),COLOR_0:add(C,"VEC4",4),TANGENT:add(T,"VEC4",4)};
 const delta=morph?add([.25,0,0,.25,0,0,.25,0,0],"VEC3",3,5126,true):null;
 const indices=add(I,"SCALAR",1,5123),binary=Buffer.concat(parts);
 return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],buffers:[{byteLength:binary.length,uri:"data:application/octet-stream;base64,"+binary.toString("base64")}],
 bufferViews,accessors,images:[{uri:"data:image/png;base64,"+png().toString("base64")}],samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],
 textures:[{source:0,sampler:0}],materials:[{pbrMetallicRoughness:{baseColorTexture:{index:0,texCoord:1}},extensions:{KHR_materials_unlit:{}}}],
 meshes:[{primitives:[{attributes,indices,material:0,...(morph?{targets:[{POSITION:delta}]}:{})}],...(morph?{weights:[0]}:{})}],
 nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
async function imported(t,morph=false){
 const e=own(t,Asset),m=await e.models.loadGltf(modelText(morph),()=>null,{lights:false});
 const node=m.find("Panel");assert.ok(Number.isInteger(node));const ids=e.scene.getGeometries(node);assert.equal(ids.length,1);
 return {e,g:ids[0],node,m};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R79 existing stored attributes and partial packet controls",async t=>{
  const f=reference(t,Engine,Raw);
  if(Engine===Asset){const a=await imported(t);checkGlb(glb(a.e),true);readOld(a.e,a.g);}
  mark({entry,case:"control",gold,oldPacketExact:true,oldOwned:true,unbound:true,glbAllAuthored:true,fullRgbaRetained:true,importedUv0Uv1:Engine===Asset});
 });
 test(entry+": R79 exact complete static readback and ownership",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"owned");const e=f.e,before=state(e);
  const first=snap(e.geometries[API](f.g,228)),second=snap(e.geometries[API](f.g));
  assert.deepEqual(Buffer.from(f.raw.r[RAW](f.raw.id,228)),full);
  assert.throws(()=>f.raw.r[RAW](f.raw.id,227));assert.throws(()=>e.geometries[API](f.g,227));
  for(const k of keys.filter(k=>k!=="topology"&&k!=="sourceUv0")){assert.notEqual(first[k].buffer,second[k].buffer);second[k].fill(0);}
  snap(first);snap(e.geometries[API](f.g,CAP));assert.deepEqual(state(e),before);
  assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);
  const copy=e.geometries.clone(f.g);e.geometries.updatePositionsRange(f.g,1,[1.25,0,0],CAP);
  const changed=P.slice();changed[3]=1.25;snap(e.geometries[API](f.g),changed);snap(e.geometries[API](copy));
  e.geometries.remove(copy);e.dispose();snap(first);
  mark({entry,case:"owned",gold,complete:true,signedZero:true,rawExact:true,allOwned:true,capExact:true,rangeClone:true,retiredOwned:true,noRender:true});
 });
 test(entry+": R79 topology optional streams and hidden authored UV0",async t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"topologies");const e=f.e;
  const l=e.geometries.create({positions:P.slice(0,6),indices:[1,0],topology:"lines"});
  const q=e.geometries.create({positions:P,indices:[2,0],topology:"points"});
  const b=e.geometries.primitive("box"),z=e.geometries.edges(b,Math.PI),before=state(e);
  snap(e.geometries[API](l,72),P.slice(0,6),[1,0],Array(6).fill(0),Array(4).fill(0),null,null,null,null,"lines");
  snap(e.geometries[API](q,104),P,[2,0],Array(9).fill(0),Array(6).fill(0),null,null,null,null,"points");
  snap(e.geometries[API](z,0),[],[],[],[],null,null,null,null,"lines");
  assert.throws(()=>e.geometries[API](l,71));assert.throws(()=>e.geometries[API](q,103));
  assert.deepEqual(state(e),before);assert.equal(e.geometries.primitive("box"),b);
  if(Engine===Asset){
   const a=await imported(t),stamp=state(a.e);checkGlb(stamp.glb,true);readOld(a.e,a.g);
   snap(a.e.geometries[API](a.g,252),P,I,N,U1,U1,U,C,T);
   assert.throws(()=>a.e.geometries[API](a.g,251));assert.deepEqual(state(a.e),stamp);
   const deform=await imported(t,true),prior=state(deform.e);
   assert.throws(()=>deform.e.geometries[API](deform.g,CAP));assert.deepEqual(state(deform.e),prior);
  }
  mark({entry,case:"topologies",gold,lines:true,points:true,empty:true,absentNull:true,capExact:true,primarySamplingUv1:Engine===Asset,hiddenSourceUv0:Engine===Asset,morphDenied:Engine===Asset,immutable:true});
 });
 test(entry+": R79 malformed arguments and packet validation",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"denials");
  const e=f.e,proto=Raw.prototype,original=proto[RAW];
  const retired=e.geometries.clone(f.g);e.geometries.remove(retired);
  const dead=own(t,Engine),deadId=create(dead);dead.dispose();
  let rawCalls=0,coercions=0,metadataReads=0;
  const poison={ [Symbol.toPrimitive](){coercions++;throw Error("coercion");} };
  const bad=[[-1,CAP],[.5,CAP],[2**32,CAP],[NaN,CAP],[Infinity,CAP],["0",CAP],[poison,CAP],[f.g,-1],[f.g,.5],[f.g,CAP+1],[f.g,NaN],[f.g,Infinity],[f.g,"228"],[f.g,poison]];
  const before=state(e);
  try {
   proto[RAW]=function(){rawCalls++;throw Error("unexpected raw");};
   for(const args of bad)assert.throws(()=>e.geometries[API](...args));
   assert.throws(()=>dead.geometries[API](deadId),/disposed/i);assert.equal(rawCalls,0);assert.equal(coercions,0);
   const alter=(offset,value,float=false)=>{const b=Buffer.from(full);float?b.writeFloatLE(value,offset):b.writeUInt32LE(value,offset);return new Uint8Array(b);};
   const invalid=[null,{},new Uint16Array(124),new Uint8Array(19),new Uint8Array(full.subarray(0,-1)),new Uint8Array(Buffer.concat([full,Buffer.from([0])])),
    alter(0,2),alter(4,3),alter(8,0xffffffff),alter(12,0xffffffff),alter(16,16),alter(16,0),alter(20,NaN,true),alter(56,Infinity,true),
    alter(236,3),new Uint8Array(literal([1,0,3,2,0],[P,N,U],[0,1]))];
   for(const p of invalid){proto[RAW]=()=>p;assert.throws(()=>e.geometries[API](f.g,CAP));}
   const storage=new Uint8Array(full.length+7),offsetView=storage.subarray(3,3+full.length);offsetView.set(full);
   for(const name of ["buffer","byteLength","byteOffset","length"])Object.defineProperty(offsetView,name,{get(){metadataReads++;throw Error("own metadata");}});
   proto[RAW]=()=>offsetView;const owned=snap(e.geometries[API](f.g,228));storage.fill(0);snap(owned);assert.equal(metadataReads,0);
  }finally{proto[RAW]=original;}
  assert.throws(()=>e.geometries[API](retired,CAP));assert.throws(()=>e.geometries[API](0xffffffff,CAP));assert.throws(()=>e.geometries[API](f.g,0));
  assert.deepEqual(state(e),before);snap(e.geometries[API](f.g,228));assert.deepEqual(state(e),before);
  assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);
  assert.equal(create(e),retired+1);
  mark({entry,case:"denials",gold,invalidArgs:bad.length,invalidJsRawCalls:rawCalls,poisonCoercions:coercions,malformedPackets:16,metadataReads,nonzeroOffset:true,stale:true,noIdConsumed:true,immutable:true});
 });
}
