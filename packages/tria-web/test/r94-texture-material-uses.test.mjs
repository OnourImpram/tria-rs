// R94 test-first: authored live material texture references, not draw visibility, GPU or disposal parity.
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

const API="materialUses",RAW="texture_material_uses",W=96,H=72;
const SLOTS=["texture","normalTexture","metallicRoughnessTexture","occlusionTexture","emissiveTexture","matcapTexture"];
const names=SLOTS.join(","),red=Uint8Array.of(255,0,0,255),green=Uint8Array.of(0,255,0,255);
const sampler={colorSpace:"linear",wrapU:"clamp",wrapV:"clamp",filter:"nearest"};
const all=Object.fromEntries(SLOTS.map(n=>[n,0]));
const ids=[0,1,2,3,5],initial=[[0,0,0,0,0,0],[0,0,0,0,0,0],[0,-1,-1,-1,-1,-1],[1,-1,-1,-1,-1,-1],[2,-1,-1,-1,-1,-1]];
const t0=[0,63,1,63,2,1],t1=[3,1],t2=[5,1],rebound=[0,63,1,52,2,1],peerEdit=[1,1,3,1],afterRemove=[1,52,2,1];
const positions=[-1.25,-1.25,0,1.25,-1.25,0,1.25,1.25,0,-1.25,1.25,0],indices=[0,1,2,0,2,3],uvs=Array(4).fill([.5,.5]).flat();
const marker=x=>console.log("R94_TEXTURE_USES_WEB "+JSON.stringify(x));
const digest=x=>createHash("sha256").update(JSON.stringify(x)).digest("hex");
const buf=x=>Buffer.from(x);
const b64=x=>buf(x).toString("base64");
const wordBytes=w=>{const v=Buffer.alloc(w.length*4);w.forEach((x,i)=>v.writeUInt32LE(x,i*4));return v;};
const packet=(color,space=1)=>Buffer.concat([wordBytes([1,1,space,2,2,1,0]),buf(color)]);
const expected=color=>{const b=Buffer.alloc(W*H*4);for(let i=3;i<b.length;i+=4)b[i]=255;
 for(const l of [24,60])for(let y=30;y<42;y++)for(let x=l;x<l+12;x++)b.set(color,(y*W+x)*4);
 return b;};
const records=w=>Array.from({length:w.length/2},(_,i)=>({materialId:w[2*i],slots:SLOTS.filter((_,k)=>(w[2*i+1]&(1<<k))!==0)}));
function imageId(e){return e.textures.create({width:1,height:1,data:red.slice()},sampler);}
function owner(t,E){
 const e=new E(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:Math.PI/2,near:.25,far:32});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function fixture(t,E){
 const e=owner(t,E),g=e.textures,m=e.materials;
 assert.deepEqual([imageId(e),g.clone(0),imageId(e),imageId(e)],[0,1,2,3]);
 assert.deepEqual([m.create(all),m.clone(0),m.create({unlit:true,texture:0}),m.create({unlit:true,texture:1}),m.create(),m.create({texture:2})], [0,1,2,3,4,5]);m.remove(4);
 const geom=e.geometries.create({positions,indices,uvs});
 const a=e.scene.addMesh("left",geom,2,{position:[-4,0,0]}),b=e.scene.addMesh("right",geom,2,{position:[4,0,0]}),hidden=e.scene.addMesh("hidden",geom,3,{visible:false});
 assert.deepEqual([a,b,hidden],[0,1,2]);return {e,a,b,hidden};
}
function rawImage(r){return r.create_texture_with_filter(1,1,red.slice(),"linear","clamp","clamp","nearest");}
function rawFixture(t,Raw){
 const r=new Raw(W,H);t.after(()=>r.free());
 assert.deepEqual([rawImage(r),r.clone_texture(0),rawImage(r),rawImage(r)],[0,1,2,3]);
 const create=(n,v)=>r.set_material(undefined,n,Float64Array.from(v));
 assert.deepEqual([create(names,[0,0,0,0,0,0]),r.clone_material(0),create("unlit,texture",[1,0]),create("unlit,texture",[1,1]),create("",[]),create("texture",[2])],[0,1,2,3,4,5]);r.remove_material(4);return r;
}
const slots=(e,id)=>SLOTS.map(n=>e.materials.get(id)[n]??-1);
function frame(f,color){
 const e=f.e;assert.equal(e.pickPixel(30,36)?.nodeId,f.a);assert.equal(e.pickPixel(66,36)?.nodeId,f.b);
 assert.equal(e.pickPixel(48,36),null);assert.equal(e.scene.isVisible(f.hidden),false);
 const rgba=buf(e.renderCpu());assert.deepEqual(rgba,expected(color));return rgba;
}
function state(f,materials=ids,tex=[0,1,2,3]){
 const e=f.e;return {json:e.exportSceneJson(),glb:b64(e.exportGlb({camera:false})),telemetry:e.telemetry(),
  materials:materials.map(id=>slots(e,id)),textures:tex.map(id=>{const p=e.textures.readPixels(id);return {width:p.width,height:p.height,colorSpace:p.colorSpace,wrapU:p.wrapU,wrapV:p.wrapV,filter:p.filter,linearLevelZero:p.linearLevelZero,data:[...p.data]};})};
}
function existing(f,r){
 const e=f.e,g=e.textures;assert.deepEqual(ids.map(id=>slots(e,id)),initial);
 assert.deepEqual(ids.map(id=>[...r.material_values(id,names)]),initial);
 for(let id=0;id<4;id++){assert.deepEqual(g.readPixels(id).data,red);assert.deepEqual(buf(r.texture_pixel_snapshot(id,4)),packet(red));}
 assert.deepEqual(e.scene.getMaterials(f.a),[2]);assert.deepEqual(e.scene.getMaterials(f.b),[2]);assert.deepEqual(e.scene.getMaterials(f.hidden),[3]);
 assert.throws(()=>e.materials.get(4));assert.throws(()=>r.material_values(4,names));
 const rgba=frame(f,red),s=state(f);
 assert.throws(()=>g.remove(0),/texture 0 is still used by 3 materials/);assert.throws(()=>r.remove_texture(0),/texture 0 is still used by 3 materials/);
 assert.throws(()=>g.setColorSpace(0,"srgb"),/must stay linear/);assert.throws(()=>r.set_texture_color_space(0,"srgb"),/must stay linear/);
 assert.deepEqual(state(f),s);
 return {ids,slots:initial,packets:Array(4).fill(packet(red).toString("hex")),rgba:b64(rgba),glb:s.glb,json:s.json,oldRemoveCount:3,oldLinearRequired:true};
}
function requireApi(f,r,Raw,entry,kind,gold){
 const g=f.e.textures,types=[typeof g[API],typeof Raw.prototype[RAW]];if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(f);
 assert.throws(()=>g[API](0,5),TypeError);assert.throws(()=>r[RAW](0,5),TypeError);
 assert.deepEqual(state(f),before);assert.deepEqual(buf(r.texture_pixel_snapshot(0,4)),packet(red));
 marker({entry,case:kind+"-absent",goldDigest:digest(gold),types,errorClass:"TypeError",unchanged:true});assert.fail("R94_TEXTURE_MATERIAL_USES_REQUIRED");
}
function exact(f,r,id,cap,w){
 const a=f.e.textures[API](id,cap),b=r[RAW](id,cap);assert.ok(Array.isArray(a));assert.ok(b instanceof Uint32Array);
 assert.deepEqual(a,records(w));assert.deepEqual([...b],w);
 for(const x of a){assert.equal(Object.getPrototypeOf(x),Object.prototype);assert.ok(Array.isArray(x.slots));}
 return {a,b};
}
function rebind(e,r){e.materials.update(1,{texture:1,normalTexture:null,occlusionTexture:null});r.set_material(1,"texture,normalTexture,occlusionTexture",Float64Array.of(1,-1,-1));assert.deepEqual(slots(e,1),[1,-1,0,-1,0,0]);}
function detach(e,r){e.materials.update(1,{metallicRoughnessTexture:null,emissiveTexture:null,matcapTexture:null});r.set_material(1,"metallicRoughnessTexture,emissiveTexture,matcapTexture",Float64Array.of(-1,-1,-1));assert.deepEqual(slots(e,1),[1,-1,-1,-1,-1,-1]);}

// Genuine existing asset-capable route with one explicitly authored 1px PNG, no GPU configuration.
function crc32(input){let c=0xffffffff;for(const x of input){c^=x;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0);}return(c^0xffffffff)>>>0;}
function chunk(name,body){const l=Buffer.alloc(4),c=Buffer.alloc(4),type=Buffer.from(name);l.writeUInt32BE(body.length);c.writeUInt32BE(crc32(Buffer.concat([type,body])));return Buffer.concat([l,type,body,c]);}
function gltf(){
 const pngHead=Buffer.alloc(13);pngHead.writeUInt32BE(1,0);pngHead.writeUInt32BE(1,4);pngHead[8]=8;pngHead[9]=6;
 const png=Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",pngHead),chunk("IDAT",deflateSync(Buffer.from([0,...red]))),chunk("IEND",Buffer.alloc(0))]);
 const pos=positions.slice(0,9),uv=uvs.slice(0,6),b=Buffer.alloc(66);let at=0;
 for(const v of [...pos,...uv]){b.writeFloatLE(v,at);at+=4;}for(const v of [0,1,2]){b.writeUInt16LE(v,at);at+=2;}assert.equal(at,b.length);
 return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],buffers:[{byteLength:b.length,uri:"data:application/octet-stream;base64,"+b64(b)}],
  bufferViews:[{buffer:0,byteOffset:0,byteLength:36},{buffer:0,byteOffset:36,byteLength:24},{buffer:0,byteOffset:60,byteLength:6}],
  accessors:[{bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-1.25,-1.25,0],max:[1.25,1.25,0]},
   {bufferView:1,componentType:5126,count:3,type:"VEC2"},{bufferView:2,componentType:5123,count:3,type:"SCALAR"}],
  images:[{uri:"data:image/png;base64,"+b64(png)}],samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],textures:[{source:0,sampler:0}],
  materials:[{name:"authored",pbrMetallicRoughness:{baseColorTexture:{index:0}},extensions:{KHR_materials_unlit:{}}}],meshes:[{primitives:[{attributes:{POSITION:0,TEXCOORD_0:1},indices:2,material:0}]}],nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
async function imported(t,E,current){
 if(E===Base)return null;
 const e=owner(t,E),model=await e.models.loadGltf(gltf(),()=>{throw Error("unexpected external file");},{lights:false});
 const node=model.find("Panel"),m=e.scene.getMaterials(node)[0],id=e.materials.get(m).texture;
 assert.ok(Number.isInteger(node));assert.deepEqual([id,m],[0,0]);assert.deepEqual(e.textures.readPixels(id).data,red);
 const clone=e.materials.clone(m);assert.equal(clone,1);assert.throws(()=>e.textures.remove(id),/2 materials/);
 let before=null,after=null;
 if(current){before=e.textures[API](id,2);assert.deepEqual(before,records([0,1,1,1]));}
 model.remove();assert.throws(()=>e.materials.get(m));assert.equal(e.materials.get(clone).texture,id);
 assert.throws(()=>e.textures.remove(id),/1 material/);
 if(current){after=e.textures[API](id,1);assert.deepEqual(after,records([1,1]));assert.deepEqual(before,records([0,1,1,1]));}
 e.materials.remove(clone);if(current)assert.deepEqual(e.textures[API](id,0),[]);
 e.textures.remove(id);assert.throws(()=>e.textures.size(id));if(current)assert.throws(()=>e.textures[API](id,0));
 return {texture:id,material:m,clone,oldSourceRemoved:true,cloneProtectedTexture:true,released:true,...(current?{before,after}: {})};
}
const TITLES=["existing material texture identities and removal controls","ordered bounded material-use rows without draw or pixel access","live material rebinding imported ownership and retirement","strict primitive cap and packet transport atomic denials"];
for(const [entry,E,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R94 "+TITLES[0],async t=>{
  const f=fixture(t,E),r=rawFixture(t,Raw),e=f.e,g=e.textures,gold=existing(f,r);
  rebind(e,r);assert.throws(()=>g.remove(0),/3 materials/);assert.throws(()=>g.remove(1),/2 materials/);
  e.materials.remove(0);r.remove_material(0);assert.throws(()=>g.remove(0),/2 materials/);
  g.update(0,{width:1,height:1,data:green.slice()});r.update_texture(0,1,1,green.slice());assert.deepEqual(buf(r.texture_pixel_snapshot(0,4)),packet(green));
  assert.deepEqual(g.readPixels(1).data,red);const updated=frame(f,green);
  detach(e,r);g.setColorSpace(0,"srgb");r.set_texture_color_space(0,"srgb");assert.deepEqual(buf(r.texture_pixel_snapshot(0,4)),packet(green,0));
  assert.throws(()=>g.remove(0),/1 material/);e.scene.remove(f.a);e.scene.remove(f.b);e.materials.remove(2);r.remove_material(2);
  g.remove(0);r.remove_texture(0);assert.throws(()=>g.size(0));assert.throws(()=>r.texture_size(0));assert.equal(imageId(e),4);assert.equal(rawImage(r),4);
  const importedControl=await imported(t,E,false);
  marker({entry,case:"control",gold,updatedDeflate:b64(deflateSync(updated)),importedControl,legacyRebind:true,clonePixels:true,retiredDenied:true,nextId:4});
 });
 test(entry+": R94 "+TITLES[1],t=>{
  const f=fixture(t,E),r=rawFixture(t,Raw),gold=existing(f,r);requireApi(f,r,Raw,entry,"ordered",gold);
  const e=f.e,g=e.textures,s=state(f),p=Raw.prototype,original=p[RAW],forbidden=["material_values","texture_pixel_snapshot","texture_metadata_snapshot","texture_size"],saved=forbidden.map(n=>p[n]);
  let calls=0,legacyCalls=0;
  try{
   p[RAW]=function(id,cap){calls++;return original.call(this,id,cap);};
   forbidden.forEach(n=>{p[n]=function(){legacyCalls++;throw Error("unexpected old readback");};});
   for(const [id,w]of [[0,t0],[1,t1],[2,t2],[3,[]]])assert.deepEqual(g[API](id,5),records(w));
  }finally{p[RAW]=original;forbidden.forEach((n,i)=>{p[n]=saved[i];});}
  assert.equal(calls,4);assert.equal(legacyCalls,0);
  const first=exact(f,r,0,5,t0),held=exact(f,r,0,65536,t0);exact(f,r,1,5,t1);exact(f,r,2,5,t2);exact(f,r,3,5,[]);
  assert.notStrictEqual(first.a,held.a);assert.notStrictEqual(first.a[0],held.a[0]);assert.notStrictEqual(first.a[0].slots,held.a[0].slots);assert.notStrictEqual(first.b.buffer,held.b.buffer);
  first.b.fill(0xffffffff);try{first.a[0].materialId=99;first.a[0].slots.length=0;}catch(error){assert(error instanceof TypeError);}
  assert.deepEqual(held.a,records(t0));assert.deepEqual([...held.b],t0);assert.deepEqual(g[API](0,5),records(t0));
  assert.deepEqual(state(f),s);frame(f,red);
  marker({entry,case:"ordered",goldDigest:digest(gold),rows:[t0,t1,t2,[]],oneRawPerQuery:calls,legacyCalls,owned:true,noRender:true,unchanged:true});
 });
 test(entry+": R94 "+TITLES[2],async t=>{
  const f=fixture(t,E),r=rawFixture(t,Raw),gold=existing(f,r);requireApi(f,r,Raw,entry,"edit",gold);
  const e=f.e,g=e.textures,old=exact(f,r,0,5,t0);
  rebind(e,r);exact(f,r,0,5,rebound);exact(f,r,1,5,peerEdit);e.materials.remove(0);r.remove_material(0);exact(f,r,0,4,afterRemove);exact(f,r,1,4,peerEdit);
  g.setSampling(0,{wrapU:"repeat"});r.set_texture_sampling(0,"repeat",undefined,undefined);exact(f,r,0,4,afterRemove);
  g.update(0,{width:1,height:1,data:green.slice()});r.update_texture(0,1,1,green.slice());exact(f,r,0,4,afterRemove);assert.deepEqual(g.readPixels(1).data,red);
  const updated=frame(f,green);detach(e,r);g.setColorSpace(0,"srgb");r.set_texture_color_space(0,"srgb");exact(f,r,0,4,[2,1]);exact(f,r,1,4,peerEdit);
  assert.throws(()=>g.remove(0));e.scene.remove(f.a);e.scene.remove(f.b);e.materials.remove(2);r.remove_material(2);exact(f,r,0,3,[]);
  g.remove(0);r.remove_texture(0);assert.throws(()=>g[API](0,3));assert.throws(()=>r[RAW](0,3));
  g.remove(3);r.remove_texture(3);assert.throws(()=>g[API](3,3));assert.throws(()=>r[RAW](3,3));
  assert.equal(imageId(e),4);assert.equal(rawImage(r),4);exact(f,r,4,3,[]);exact(f,r,1,3,peerEdit);
  assert.deepEqual(old.a,records(t0));assert.deepEqual([...old.b],t0);const importedCurrent=await imported(t,E,true);
  marker({entry,case:"edit",goldDigest:digest(gold),rows:[rebound,peerEdit,afterRemove,[2,1],[],peerEdit],updated:b64(updated),importedCurrent,sameId:true,oldOwned:true,clonePixels:true,retiredDenied:true,nextId:4});
 });
 test(entry+": R94 "+TITLES[3],t=>{
  const f=fixture(t,E),r=rawFixture(t,Raw),gold=existing(f,r);requireApi(f,r,Raw,entry,"deny",gold);
  const e=f.e,g=e.textures,p=Raw.prototype,original=p[RAW],s=state(f);let reads=0,invalidCalls=0,malformedCalls=0,metadataReads=0;
  const hostile={valueOf(){reads++;throw Error("valueOf");},toString(){reads++;throw Error("toString");}};
  const primitive=[undefined,null,false,true,"0","5",0n,Symbol("id"),NaN,Infinity,-Infinity,-1,.5,Number.MAX_SAFE_INTEGER,{},[],hostile];
  const bad=[...primitive.map(v=>[v,5]),[0x100000000,5],...primitive.map(v=>[0,v]),[0,65537],[0,0xffffffff]];
  try{p[RAW]=function(){invalidCalls++;throw Error("unexpected raw");};for(const x of bad)assert.throws(()=>g[API](...x));assert.equal(invalidCalls,0);assert.equal(reads,0);}finally{p[RAW]=original;}
  const nativeBad=[[0,0],[0,4],[3,0],[3,4],[0,65537],[0,0xffffffff],[4,5],[0xffffffff,5]];
  for(const [id,cap]of nativeBad){assert.throws(()=>g[API](id,cap));assert.throws(()=>r[RAW](id,cap));}
  const U=x=>Uint32Array.from(x),detached=U(t0);structuredClone(detached,{transfer:[detached.buffer]});
  const shared=new Uint32Array(new SharedArrayBuffer(t0.length*4));shared.set(t0);
  const malformed=[null,t0,Float32Array.from(t0),Uint16Array.from(t0),new DataView(wordBytes(t0).buffer),Object.create(Uint32Array.prototype),new Proxy(U(t0),{}),shared,detached,U([0]),U([0,0]),U([0,64]),U([0,0xffffffff]),U([1,1,1,2]),U([2,1,1,2]),U([0,1,1,1,2,1,3,1,4,1,5,1])];
  try{
   for(const x of malformed){p[RAW]=function(){malformedCalls++;return x;};assert.throws(()=>g[API](0,5));}
   assert.equal(malformedCalls,malformed.length);
   const backing=U([77,0xffffffff,63,88]),v=backing.subarray(1,3);
   for(const n of ["length","buffer","byteOffset"])Object.defineProperty(v,n,{get(){metadataReads++;throw Error("metadata");}});
   p[RAW]=function(id,cap){assert.equal(id,0xffffffff);assert.equal(cap,5);return v;};
   const held=g[API](0xffffffff,5);assert.deepEqual(held,records([0xffffffff,63]));backing.fill(0);assert.deepEqual(held,records([0xffffffff,63]));assert.equal(metadataReads,0);
  }finally{p[RAW]=original;}
  const doomed=owner(t,E);doomed.dispose();let disposed=0;try{p[RAW]=function(){disposed++;throw Error("disposed raw");};assert.throws(()=>doomed.textures[API](0,0),/disposed/i);assert.equal(disposed,0);}finally{p[RAW]=original;}
  const late=owner(t,E);let lateCalls=0;try{p[RAW]=function(){lateCalls++;late.dispose();return U([]);};assert.throws(()=>late.textures[API](0,0),/disposed/i);assert.equal(lateCalls,1);}finally{p[RAW]=original;}
  assert.deepEqual(state(f),s);
  const empty=owner(t,E);const id=imageId(empty);assert.deepEqual(empty.textures[API](id,0),[]);assert.deepEqual(empty.textures[API](id,65536),[]);
  for(let i=0;i<257;i++)assert.equal(empty.materials.create(),i);
  assert.throws(()=>empty.textures[API](id,256));assert.deepEqual(empty.textures[API](id,257),[]);empty.materials.update(256,{texture:id});
  assert.deepEqual(empty.textures[API](id,257),records([256,1]));assert.throws(()=>empty.textures[API](id,256));assert.equal(empty.materials.create(),257);
  assert.equal(imageId(e),4);assert.equal(rawImage(r),4);frame(f,red);
  marker({entry,case:"deny",goldDigest:digest(gold),invalidJs:bad.length,invalidJsRawCalls:invalidCalls,coercions:reads,nativeDenials:nativeBad.length,malformedPackets:malformed.length,metadataReads,offsetOwned:true,fullLiveCap:true,emptyZero:true,staleRejected:true,disposedRawCalls:disposed,postRawDisposal:true,nextId:4,unchanged:true});
 });
}
