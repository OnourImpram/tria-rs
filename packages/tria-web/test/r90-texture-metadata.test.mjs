// R90 test-first: constant-size metadata of the authoritative stored texture,
// not a texture/pixel readback, GPU probe or compressed decoding operation.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {deflateSync} from "node:zlib";
import {test} from "node:test";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const API="getMetadata",RAW="texture_metadata_snapshot",W=96,H=72;
const PIXELS=Uint8Array.of(255,0,0,255,0,0,255,255,0,255,0,255,255,255,255,255);
const VARY=Uint8Array.of(17,83,193,19,71,39,113,87,207,43,99,161,5,149,223,239);
const ZERO=Uint8Array.of(1,2,3,0,4,5,6,0);
const SAMPLER={colorSpace:"srgb",wrapU:"mirror",wrapV:"clamp",filter:"nearest"};
const OTHER={colorSpace:"linear",wrapU:"repeat",wrapV:"mirror",filter:"linear"};
const A=[2,2,0,1,2,1,0,1,2,0,1,255],B=[2,2,1,0,1,0,0,1,2,0,0,0];
const WRAP=[2,2,0,2,0,1,0,1,2,0,1,255],
      EDIT=[2,1,0,2,0,1,0,1,2,0,1,0],LINEAR=[2,1,1,2,0,0,0,1,2,0,1,0];
const IMPORTED=[2,2,0,1,2,0,1,1,2,0,1,255],
      IMPORTED_WRAP=[2,2,0,2,2,0,1,1,2,0,1,255],
      IMPORTED_ORDINARY=[2,2,0,2,2,0,0,1,2,0,1,255];
const COMPRESSED=[
 [8,4,1,2,1,0,1,2,4,1,0,0],
 [8,4,0,2,1,0,1,3,4,2,0,0],
 [8,4,0,2,1,0,1,4,4,3,0,0],
],MIPPED=[3,5,0,0,0,1,0,3,3,0,1,37];
const P=[-1.25,-1.25,0,1.25,-1.25,0,1.25,1.25,0,-1.25,1.25,0],I=[0,1,2,0,2,3],UV=Array(4).fill([.25,.25]).flat();
const expectedFrame=Buffer.alloc(W*H*4);for(let i=3;i<expectedFrame.length;i+=4)expectedFrame[i]=255;
for(let y=30;y<42;y++)for(let x=42;x<54;x++)expectedFrame.set([255,0,0,255],4*(y*W+x));
const meta=b=>({bytes:b.length,sha256:createHash("sha256").update(b).digest("hex")});
const bytes=words=>{const b=Buffer.alloc(words.length*4);words.forEach((x,i)=>b.writeUInt32LE(x,i*4));return b;};
const pixelPacket=(words,rgba)=>Buffer.concat([bytes(words.slice(0,7)),Buffer.from(rgba)]);
const gold={rgba:meta(expectedFrame),basePacket:meta(pixelPacket(A,PIXELS)),varyPacket:meta(pixelPacket(B,VARY)),metadataWire:meta(bytes(A))};
const object=w=>{const [width,height,c,u,v,f,z,storedMipLevels,maxMipLevels,s,known,alpha]=w;
 const wraps=["repeat","mirror","clamp"],storage=["rgba8","bc7-rgba","etc2-rgba8","astc-4x4-rgba"];
 return {width,height,colorSpace:c?"linear":"srgb",wrapU:wraps[u],wrapV:wraps[v],filter:f?"nearest":"linear",
  linearLevelZero:!!z,storedMipLevels,maxMipLevels,storageFormat:storage[s],constantAlphaByte:known?alpha:null};};
const row=(name,words)=>({name,words});
const mark=o=>console.log("R90_TEXTURE_META_WEB "+JSON.stringify(o));
const legacy=(e,id,words,pixels)=>{const g=e.textures,p=g.readPixels(id,pixels.length);
 assert.deepEqual(g.size(id),words.slice(0,2));assert.deepEqual(p.data,pixels);
 const {width,height,colorSpace,wrapU,wrapV,filter,linearLevelZero}=object(words);
 assert.deepEqual({width:p.width,height:p.height,colorSpace:p.colorSpace,wrapU:p.wrapU,wrapV:p.wrapV,filter:p.filter,linearLevelZero:p.linearLevelZero},
  {width,height,colorSpace,wrapU,wrapV,filter,linearLevelZero});return meta(pixelPacket(words,p.data));};
function owner(t,E){const e=new E(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:Math.PI/2,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;}
function frame(e,node){assert.equal(e.pickPixel(48,36)?.nodeId,node);const rgba=Buffer.from(e.renderCpu());assert.deepEqual(rgba,expectedFrame);return rgba;}
function fixture(t,E){const e=owner(t,E),g=e.textures;const data=PIXELS.slice();
 const id=g.create({width:2,height:2,data},SAMPLER),clone=g.clone(id),vary=g.create({width:2,height:2,data:VARY.slice()},OTHER);
 assert.deepEqual([id,clone,vary],[0,1,2]);data.fill(0);
 const geometry=e.geometries.create({positions:P,indices:I,uvs:UV});
 const mat=e.materials.create({texture:id,unlit:true});const node=e.scene.addMesh("texture panel",geometry,mat);
 frame(e,node);assert.equal(e.materials.get(mat).texture,id);return {e,id,clone,vary,mat,node};}
function rawFixture(t,Raw){const r=new Raw(W,H);t.after(()=>r.free());
 const id=r.create_texture_with_filter(2,2,PIXELS.slice(),"srgb","mirror","clamp","nearest");
 const clone=r.clone_texture(id),vary=r.create_texture_with_filter(2,2,VARY.slice(),"linear","repeat","mirror","linear");
 assert.deepEqual([id,clone,vary],[0,1,2]);assert.deepEqual(Buffer.from(r.texture_pixel_snapshot(0,16)),pixelPacket(A,PIXELS));
 assert.deepEqual(Buffer.from(r.texture_pixel_snapshot(2,16)),pixelPacket(B,VARY));return r;}
function state(f){const e=f.e;return {json:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),png:Buffer.from(e.exportPng()),
 telemetry:e.telemetry(),materials:e.materials.get(f.mat),ids:e.scene.ids(),pixels:[f.id,f.clone,f.vary].map(id=>e.textures.readPixels(id))};}
function requireApi(f,r,Raw,entry,kind){const g=f.e.textures,types=[typeof g[API],typeof Raw.prototype[RAW]];if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(f);
 assert.throws(()=>g[API](f.id),TypeError);assert.throws(()=>r[RAW](f.id),TypeError);
 assert.deepEqual(state(f),before);assert.deepEqual(Buffer.from(r.texture_pixel_snapshot(0,16)),pixelPacket(A,PIXELS));frame(f.e,f.node);
 mark({entry,case:kind+"-absent",gold,types,legacy:[legacy(f.e,0,A,PIXELS),legacy(f.e,2,B,VARY)],unchanged:true,errorClass:"TypeError"});
 assert.fail("R90_TEXTURE_METADATA_REQUIRED");}
function exact(f,r,id,words){const v=f.e.textures[API](id),p=r[RAW](id);
 assert.deepEqual(v,object(words));assert.equal(Object.getPrototypeOf(v),Object.prototype);
 assert.ok(p instanceof Uint32Array);assert.deepEqual([...p],words);return {v,p};}

// Independent literal PNG/glTF for the genuine asset-capable ordinary import.
function crc32(input){let c=0xffffffff;for(const x of input){c^=x;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0);}return(c^0xffffffff)>>>0;}
function chunk(name,body){const len=Buffer.alloc(4),type=Buffer.from(name),crc=Buffer.alloc(4);len.writeUInt32BE(body.length);crc.writeUInt32BE(crc32(Buffer.concat([type,body])));return Buffer.concat([len,type,body,crc]);}
function png(){const hdr=Buffer.alloc(13);hdr.writeUInt32BE(2);hdr.writeUInt32BE(2,4);hdr[8]=8;hdr[9]=6;
 return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",hdr),chunk("IDAT",deflateSync(Buffer.from([0,...PIXELS.slice(0,8),0,...PIXELS.slice(8)]))),chunk("IEND",Buffer.alloc(0))]);}
function gltf(){const parts=[],views=[],accessors=[];let offset=0;
 function add(values,type,n,componentType=5126,bounds=false){const size=componentType===5126?4:2,b=Buffer.alloc(values.length*size);
  values.forEach((v,i)=>componentType===5126?b.writeFloatLE(v,4*i):b.writeUInt16LE(v,2*i));
  views.push({buffer:0,byteOffset:offset,byteLength:b.length});parts.push(b);offset+=b.length;
  const a={bufferView:views.length-1,componentType,type,count:values.length/n};
  if(bounds){a.min=[-1.25,-1.25,0];a.max=[1.25,1.25,0];}accessors.push(a);return accessors.length-1;}
 const pos=add(P,"VEC3",3,5126,true),uv=add(UV,"VEC2",2),ix=add(I,"SCALAR",1,5123),raw=Buffer.concat(parts);
 return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
  buffers:[{byteLength:raw.length,uri:"data:application/octet-stream;base64,"+raw.toString("base64")}],bufferViews:views,accessors,
  images:[{uri:"data:image/png;base64,"+png().toString("base64")}],samplers:[{magFilter:9729,minFilter:9729,wrapS:33648,wrapT:33071}],
  textures:[{source:0,sampler:0}],materials:[{name:"authored",pbrMetallicRoughness:{baseColorTexture:{index:0}},extensions:{KHR_materials_unlit:{}}}],
  meshes:[{primitives:[{attributes:{POSITION:pos,TEXCOORD_0:uv},indices:ix,material:0}]}],nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});}
async function imported(t){const e=owner(t,Asset),model=await e.models.loadGltf(gltf(),()=>null,{lights:false});
 const node=model.find("Panel");assert.equal(typeof node,"number");const [m]=e.scene.getMaterials(node),id=e.materials.get(m).texture;assert.equal(typeof id,"number");
 legacy(e,id,IMPORTED,PIXELS);frame(e,node);return {e,model,node,id};}

for(const [entry,E,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R90 existing stored pixels current sampler clone and imported controls",async t=>{
  const f=fixture(t,E),r=rawFixture(t,Raw),g=f.e.textures;
  const before=state(f),old=[legacy(f.e,0,A,PIXELS),legacy(f.e,1,A,PIXELS),legacy(f.e,2,B,VARY)];
  assert.deepEqual(state(f),before);g.setSampling(0,{wrapU:"clamp",wrapV:"repeat"});
  r.set_texture_sampling(0,"clamp","repeat",undefined);legacy(f.e,0,WRAP,PIXELS);
  assert.deepEqual(Buffer.from(r.texture_pixel_snapshot(0,16)),pixelPacket(WRAP,PIXELS));
  g.setSampling(0,{wrapU:"mirror",wrapV:"clamp"});r.set_texture_sampling(0,"mirror","clamp",undefined);
  legacy(f.e,0,A,PIXELS);legacy(f.e,1,A,PIXELS);assert.throws(()=>g.remove(0));
  const update=[2,1,1,0,1,0,0,1,2,0,1,0];g.update(2,{width:2,height:1,data:ZERO.slice()});r.update_texture(2,2,1,ZERO.slice());
  legacy(f.e,2,update,ZERO);assert.deepEqual(Buffer.from(r.texture_pixel_snapshot(2,8)),pixelPacket(update,ZERO));
  g.remove(2);r.remove_texture(2);assert.throws(()=>g.size(2));assert.throws(()=>r.texture_size(2));
  assert.equal(g.create({width:2,height:1,data:ZERO.slice()},OTHER),3);assert.equal(r.create_texture_with_filter(2,1,ZERO.slice(),"linear","repeat","mirror","linear"),3);
  let assetPrior=null;if(E===Asset){const imp=await imported(t);assetPrior=legacy(imp.e,imp.id,IMPORTED,PIXELS);}else assert.equal(f.e.models,undefined);
  frame(f.e,f.node);mark({entry,case:"control",gold,old,updated:meta(pixelPacket(update,ZERO)),assetPrior,ownedClone:true,liveBinding:true,retiredDenied:true,nextId:3,fullRgba:true,noMetadataRuntime:true});
 });
 test(entry+": R90 fixed twelve word current metadata without copying pixels",t=>{
  const f=fixture(t,E),r=rawFixture(t,Raw);requireApi(f,r,Raw,entry,"bridge");
  const before=state(f),g=f.e.textures,proto=Raw.prototype,raw=proto[RAW],priorMethods=["texture_pixel_snapshot","texture_size"],saved=priorMethods.map(n=>proto[n]);let calls=0,legacyCalls=0;
  try{proto[RAW]=function(id){calls++;return raw.call(this,id);};for(const n of priorMethods)proto[n]=function(){legacyCalls++;throw Error("unwanted copied-pixel or legacy size route");};
   for(const [id,w]of [[0,A],[1,A],[2,B]])assert.deepEqual(g[API](id),object(w));
   assert.equal(calls,3);assert.equal(legacyCalls,0);
  }finally{proto[RAW]=raw;priorMethods.forEach((n,i)=>{proto[n]=saved[i];});}
  const a=exact(f,r,0,A),b=exact(f,r,0,A);exact(f,r,1,A);exact(f,r,2,B);
  assert.notStrictEqual(a.v,b.v);assert.notStrictEqual(a.p.buffer,b.p.buffer);
  a.p.fill(0xffffffff);try{a.v.width=999;a.v.constantAlphaByte=null;}catch(error){assert(error instanceof TypeError);}
  assert.deepEqual(b.v,object(A));assert.deepEqual([...b.p],A);assert.deepEqual(g[API](0),object(A));
  assert.deepEqual(state(f),before);frame(f.e,f.node);
  mark({entry,case:"bridge",gold,rows:[row("initial",A),row("clone",A),row("vary",B)],oneRawPerQuery:calls,legacyPixelOrSizeCalls:legacyCalls,ownedRecord:true,rawExact:true,fullRgba:true,noRender:true});
 });
 test(entry+": R90 metadata follows current edits and previous copies survive",async t=>{
  const f=fixture(t,E),r=rawFixture(t,Raw);requireApi(f,r,Raw,entry,"edits");const g=f.e.textures;
  const held=exact(f,r,2,B),old=exact(f,r,0,A);
  g.setSampling(0,{wrapU:"clamp",wrapV:"repeat"});r.set_texture_sampling(0,"clamp","repeat",undefined);exact(f,r,0,WRAP);
  // Update the non-displayed texture; carry existing independent record to prove no alias.
  g.setSampling(2,{wrapU:"clamp",wrapV:"repeat",filter:"nearest"});r.set_texture_sampling(2,"clamp","repeat","nearest");
  g.setColorSpace(2,"srgb");r.set_texture_color_space(2,"srgb");
  g.update(2,{width:2,height:1,data:ZERO.slice()});r.update_texture(2,2,1,ZERO.slice());exact(f,r,2,EDIT);legacy(f.e,2,EDIT,ZERO);
  g.setColorSpace(2,"linear");r.set_texture_color_space(2,"linear");g.setSampling(2,{filter:"linear"});r.set_texture_sampling(2,undefined,undefined,"linear");exact(f,r,2,LINEAR);
  assert.deepEqual(held.v,object(B));assert.deepEqual([...held.p],B);assert.deepEqual(old.v,object(A));exact(f,r,1,A);
  g.remove(2);r.remove_texture(2);assert.throws(()=>g[API](2));assert.throws(()=>r[RAW](2));assert.deepEqual(held.v,object(B));assert.equal(f.e.materials.get(f.mat).texture,0);
  let importedRows=null;
  if(E===Asset){const imp=await imported(t),texture=imp.e.textures,a=texture[API](imp.id);assert.deepEqual(a,object(IMPORTED));
   texture.setSampling(imp.id,{wrapU:"clamp"});assert.deepEqual(texture[API](imp.id),object(IMPORTED_WRAP));
   texture.update(imp.id,{width:2,height:2,data:PIXELS.slice()});assert.deepEqual(texture[API](imp.id),object(IMPORTED_WRAP));
   texture.setSampling(imp.id,{filter:"linear"});assert.deepEqual(texture[API](imp.id),object(IMPORTED_ORDINARY));
   frame(imp.e,imp.node);imp.model.remove();assert.throws(()=>texture[API](imp.id));assert.deepEqual(a,object(IMPORTED));
   importedRows=[row("imported",IMPORTED),row("imported-wrap",IMPORTED_WRAP),row("imported-ordinary",IMPORTED_ORDINARY)];}
  frame(f.e,f.node);mark({entry,case:"edits",gold,rows:[row("wrap",WRAP),row("uniform-zero",EDIT),row("linear",LINEAR),row("clone",A)],importedRows,currentAlpha:true,oldOwned:true,retiredDenied:true,unchangedBindings:true,fullRgba:true});
 });
 test(entry+": R90 strict primitive liveness and malformed fixed raw metadata denials",t=>{
  const f=fixture(t,E),r=rawFixture(t,Raw);requireApi(f,r,Raw,entry,"denials");const g=f.e.textures;
  const proto=Raw.prototype,original=proto[RAW],before=state(f);let invalidCalls=0,coercions=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");},[Symbol.toPrimitive](){coercions++;throw Error("coercion");}};
  const bad=[-1,.5,2**32,NaN,Infinity,"0",true,null,undefined,0n,Symbol(),hostile];
  try{proto[RAW]=function(){invalidCalls++;throw Error("unwanted raw");};for(const id of bad)assert.throws(()=>g[API](id),TypeError);assert.equal(invalidCalls,0);assert.equal(coercions,0);}
  finally{proto[RAW]=original;}
  for(const id of [3,0xffffffff]){assert.throws(()=>g[API](id));assert.throws(()=>r[RAW](id));}
  const U=w=>Uint32Array.from(w),put=(i,v,w=A)=>U(w.map((x,j)=>j===i?v:x));
  const detached=U(A);structuredClone(detached,{transfer:[detached.buffer]});
  const shared=new Uint32Array(new SharedArrayBuffer(48));shared.set(A);
  const malformed=[null,A,Float32Array.from(A),Uint16Array.from(A),new DataView(bytes(A).buffer),Object.create(Uint32Array.prototype),new Proxy(U(A),{}),shared,detached,U(A.slice(1)),U([...A,0]),
   put(0,0),put(1,0),put(0,0xffffffff),put(2,2),put(3,3),put(4,3),put(5,2),put(6,2),put(6,1),
   put(7,0),put(7,3),put(8,0),put(8,3),put(9,4),put(10,2),put(11,256),put(10,0),put(0,7,COMPRESSED[0]),put(10,1,COMPRESSED[0])];
  let packetCalls=0,metadataReads=0;
  try{for(const p of malformed){proto[RAW]=function(){packetCalls++;return p;};assert.throws(()=>g[API](0));}assert.equal(packetCalls,malformed.length);
   const storage=Uint32Array.of(77,...A,88),view=storage.subarray(1,-1);
   for(const prop of ["length","buffer","byteOffset"])Object.defineProperty(view,prop,{get(){metadataReads++;throw Error("hostile metadata");}});
   proto[RAW]=function(id){assert.equal(id,0xffffffff);return view;};const held=g[API](0xffffffff);assert.deepEqual(held,object(A));storage.fill(0);assert.deepEqual(held,object(A));assert.equal(metadataReads,0);
   for(const w of [...COMPRESSED,MIPPED]){proto[RAW]=function(id){assert.equal(id,0);return U(w);};assert.deepEqual(g[API](0),object(w));}
  }finally{proto[RAW]=original;}
  const doomed=owner(t,E);doomed.dispose();let disposedCalls=0;try{proto[RAW]=function(){disposedCalls++;throw Error("disposed raw");};assert.throws(()=>doomed.textures[API](0),/disposed/i);assert.equal(disposedCalls,0);}finally{proto[RAW]=original;}
  const late=owner(t,E);let lateCalls=0;try{proto[RAW]=function(){lateCalls++;late.dispose();return U(A);};assert.throws(()=>late.textures[API](0),/disposed/i);assert.equal(lateCalls,1);}finally{proto[RAW]=original;}
  assert.deepEqual(state(f),before);frame(f.e,f.node);
  mark({entry,case:"denials",gold,invalidJs:bad.length,invalidJsRawCalls:invalidCalls,coercions,nativeDenials:2,malformedPackets:malformed.length,metadataReads,offsetOwned:true,maxUint32Id:true,
   representedStorageMocks:[...COMPRESSED,MIPPED],disposedRawCalls:disposedCalls,postRawDisposal:true,unchanged:true,fullRgba:true,noCompressedRuntimeClaim:true});
 });
}
