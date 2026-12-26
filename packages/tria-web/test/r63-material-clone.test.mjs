// R63 test-first additive material clone. Actual native CPU in both SDK entries.
// Independent literal materials and baked glTF MR/AO texel references, no GPU draw.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { deflateSync } from "node:zlib";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const METHOD="clone", RAW="clone_material", ENTRY="GPU-capable CPU";
const W=112,H=88,EYE=4,FOV=.9;
const P=[-.375,-.375,0,.375,-.375,0,.375,.375,0,-.375,.375,0],I=[0,1,2,0,2,3];
const N=Array(4).fill([0,0,1]).flat(), U=Array(4).fill([1.25,.5]).flat();
const WHITE=[1,1,1,1],MAGENTA=[1,0,1,1],YELLOW=[1,1,0,1];
const BLACK=[0,0,0,255],RED=[255,0,0,255],CYAN=[0,255,255,255],BLUE=[0,0,255,255],GREEN=[0,255,0,255],YELLOW_PIXEL=[255,255,0,255];
const PIXELS=Uint8Array.from([...RED,...CYAN]), UPDATED=Uint8Array.from([...BLUE,...YELLOW_PIXEL]);
const SAMPLER={wrapU:"clamp",wrapV:"clamp",filter:"nearest"};
const XS=[-.9,.9];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R63_MATERIAL_CLONE "+JSON.stringify(o));
const summary=c=>({sha256:sha(c.rgba),probes:c.probes});
const pixel=(rgba,w,[x,y])=>[...rgba.subarray(4*(y*w+x),4*(y*w+x)+4)];
function owner(t,Engine,w=W,h=H,eye=EYE,fov=FOV){
  const e=new Engine(w,h);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,eye],target:[0,0,0],up:[0,1,0],fovY:fov});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  return e;
}
function geometry(e){
  return e.geometries.create({positions:P,indices:I,normals:N,uvs:U});
}
function pair(t,Engine,{shared=true,left={},right={},data=PIXELS,wrapU="clamp",onlyRight=false}={}){
  const e=owner(t,Engine),texture=e.textures.create({width:2,height:1,data},{...SAMPLER,wrapU});
  const ids=[e.materials.create({texture,unlit:true,baseColor:WHITE,...left})];
  ids.push(shared?ids[0]:e.materials.create({texture,unlit:true,baseColor:WHITE,...right}));
  const mesh=geometry(e);
  const nodes=[onlyRight?null:e.scene.addMesh("left",mesh,ids[0],{position:[XS[0],0,0]}),
    e.scene.addMesh("right",mesh,ids[1],{position:[XS[1],0,0]})];
  return {e,texture,ids,mesh,nodes};
}
function capture(e,nodes,coords,w,h,colors){
  const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,w*h*4);
  const probes=coords.map((p,i)=>{
    const hit=e.pickPixel(...p),c=pixel(rgba,w,p);
    if(nodes[i]===null)assert.equal(hit,null);
    else{
      assert.equal(hit?.nodeId,nodes[i]);
      assert.equal(hit?.primitive.kind,"triangle");
    }
    assert.equal(c[3],255);
    if(colors!==undefined)assert.deepEqual(c,colors[i]);
    return c;
  });
  assert.deepEqual(pixel(rgba,w,[0,0]),BLACK);assert.equal(e.pickPixel(0,0),null);
  return {rgba,probes};
}
const coreProbes=XS.map(x=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),H/2]);
const draw=(f,colors)=>capture(f.e,f.nodes,coreProbes,W,H,colors);
function reference(t,Engine,colors,options={}){
  // Each material is independently authored; no cloning or copied get() result.
  return draw(pair(t,Engine,{shared:false,...options}),colors);
}
function same(a,b){assert.deepEqual(a.rgba,b.rgba);assert.deepEqual(a.probes,b.probes);}
function distinct(a,b){assert.notDeepEqual(a.rgba,b.rgba);}
const glbBytes=e=>Buffer.from(e.exportGlb({camera:false}));
function document(bytes){
  const b=Buffer.from(bytes);
  assert.equal(b.toString("ascii",0,4),"glTF");assert.equal(b.readUInt32LE(4),2);
  assert.equal(b.readUInt32LE(8),b.length);
  const jn=b.readUInt32LE(12);assert.equal(jn%4,0);
  assert.equal(b.toString("ascii",16,20),"JSON");
  const json=JSON.parse(b.toString("utf8",20,20+jn));
  const at=20+jn;assert.equal(b.readUInt32LE(at)+at+8,b.length);
  assert.equal(b.toString("ascii",at+4,at+8),"BIN\0");
  assert.equal(json.asset.version,"2.0");
  return json;
}
function exported(e,name){
  const j=document(glbBytes(e)),matches=j.nodes.filter(n=>n.name===name);
  assert.equal(matches.length,1,name);const pr=j.meshes[matches[0].mesh].primitives;
  assert.equal(pr.length,1);assert.equal(pr[0].mode,4);
  const m=j.materials[pr[0].material],p=m.pbrMetallicRoughness;
  assert.ok(m&&p);
  return {index:pr[0].material,p,m,j};
}
function coreGlb(f,colors,offsets){
  const a=exported(f.e,"left"),b=exported(f.e,"right");
  for(const [i,row] of [a,b].entries()){
    assert.deepEqual(row.p.baseColorFactor,colors[i]);
    assert.deepEqual(row.m.extensions.KHR_materials_unlit,{});
    const tex=row.p.baseColorTexture;assert.ok(Number.isInteger(tex.index));
    assert.deepEqual(tex.extensions?.KHR_texture_transform?.offset??[0,0],offsets[i]);
    assert.equal(tex.texCoord??0,0);
  }
  assert.equal(a.p.baseColorTexture.index,b.p.baseColorTexture.index);
  if(JSON.stringify(colors[0])!==JSON.stringify(colors[1])||JSON.stringify(offsets[0])!==JSON.stringify(offsets[1]))assert.notEqual(a.index,b.index);
}
function state(e,materialIds,textureIds){
  return {scene:e.exportSceneJson(),glb:glbBytes(e),telemetry:e.telemetry(),nodes:e.scene.ids(),
    bindings:e.scene.ids().map(id=>[e.scene.getGeometries(id),e.scene.getMaterials(id)]),
    materials:materialIds.map(id=>[id,e.materials.get(id)]),
    textures:textureIds.map(id=>[id,e.textures.readPixels(id)])};
}
function requireApi(e,Raw,entry,which,source,materialIds,textureIds,prior,redraw){
  const publicType=typeof e.materials[METHOD],rawType=typeof Raw.prototype[RAW];
  if(publicType==="undefined"){
    assert.equal(rawType,"undefined");
    const before=state(e,materialIds,textureIds);
    assert.throws(()=>e.materials[METHOD](source),/is not a function/);
    assert.deepEqual(state(e,materialIds,textureIds),before);
    same(redraw(),prior);
    mark({entry,case:which+"-absent",publicType,rawType,before:summary(prior),unchanged:true});
    assert.equal(publicType,"function","R63_CLONE_REQUIRED: missing additive material clone");
  }
  assert.equal(publicType,"function");assert.equal(rawType,"function");
}
function priorCore(t,Engine,f){
  const before=draw(f,[CYAN,CYAN]);
  same(before,reference(t,Engine,[CYAN,CYAN]));
  coreGlb(f,[WHITE,WHITE],[[0,0],[0,0]]);
  const values=f.e.materials.get(f.ids[0]);
  assert.equal(values.texture,f.texture);
  assert.deepEqual(f.e.textures.readPixels(f.texture).data,PIXELS);
  return before;
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],[ENTRY,Asset,AssetRaw]]){
  test(entry+": R63 existing shared edit and independent authored material controls",t=>{
    const f=pair(t,Engine),before=priorCore(t,Engine,f);
    assert.equal(f.ids[0],f.ids[1]);assert.ok(f.nodes.every(id=>f.e.scene.getMaterials(id)[0]===f.ids[0]));
    f.e.materials.update(f.ids[0],{baseColor:MAGENTA});
    const both=draw(f,[BLUE,BLUE]);
    same(both,reference(t,Engine,[BLUE,BLUE],{left:{baseColor:MAGENTA},right:{baseColor:MAGENTA}}));
    distinct(before,both);coreGlb(f,[MAGENTA,MAGENTA],[[0,0],[0,0]]);
    const edited=reference(t,Engine,[CYAN,RED],{right:{baseColor:MAGENTA,baseColorUv:{offset:[-1,0]}}});
    const sourceEdit=reference(t,Engine,[GREEN,RED],{left:{baseColor:YELLOW},right:{baseColor:MAGENTA,baseColorUv:{offset:[-1,0]}}});
    const pixelEdit=reference(t,Engine,[YELLOW_PIXEL,YELLOW_PIXEL],{data:UPDATED});
    const samplerEdit=reference(t,Engine,[BLUE,BLUE],{data:UPDATED,wrapU:"repeat"});
    const onlyRight=reference(t,Engine,[BLACK,RED],{onlyRight:true,right:{baseColor:MAGENTA,baseColorUv:{offset:[-1,0]}}});
    distinct(before,edited);distinct(edited,sourceEdit);distinct(before,pixelEdit);distinct(pixelEdit,samplerEdit);
    mark({entry,case:"control",before:summary(before),sharedEdit:summary(both),independentEdit:summary(edited),sourceEdit:summary(sourceEdit),
      pixelEdit:summary(pixelEdit),samplerEdit:summary(samplerEdit),retiredSource:summary(onlyRight),fullReferenceExact:true,analyticPicks:true,sharedGlb:true});
  });
  test(entry+": R63 clone preserves state and supports independent material edits",t=>{
    const f=pair(t,Engine),{e}=f,m=e.materials,source=f.ids[0],before=priorCore(t,Engine,f);
    const values=m.get(source),nodes=e.scene.ids();
    requireApi(e,Raw,entry,"independent",source,[source],[f.texture],before,()=>draw(f,[CYAN,CYAN]));
    const clone=m[METHOD](source);assert.ok(Number.isInteger(clone));assert.notEqual(clone,source);
    assert.deepEqual(e.scene.ids(),nodes);assert.deepEqual(m.get(clone),values);
    assert.deepEqual(e.scene.getMaterials(f.nodes[1]),[source],"clone must not enroll or rebind nodes");
    e.scene.setMaterial(f.nodes[1],clone);
    assert.deepEqual(f.nodes.map(id=>e.scene.getMaterials(id)),[[source],[clone]]);
    same(draw(f,[CYAN,CYAN]),before);coreGlb(f,[WHITE,WHITE],[[0,0],[0,0]]);
    assert.throws(()=>e.textures.remove(f.texture),/2 materials/);
    m.update(clone,{baseColor:MAGENTA,baseColorUv:{offset:[-1,0]}});
    assert.deepEqual(m.get(source),values);
    const cloneValues=m.get(clone);assert.equal(cloneValues.texture,f.texture);
    assert.deepEqual(cloneValues.baseColor,MAGENTA);assert.deepEqual(cloneValues.baseColorUv.offset,[-1,0]);
    const edited=draw(f,[CYAN,RED]);
    same(edited,reference(t,Engine,[CYAN,RED],{right:{baseColor:MAGENTA,baseColorUv:{offset:[-1,0]}}}));
    coreGlb(f,[WHITE,MAGENTA],[[0,0],[-1,0]]);
    m.update(source,{baseColor:YELLOW});assert.deepEqual(m.get(clone),cloneValues);
    const sourceEdit=draw(f,[GREEN,RED]);
    same(sourceEdit,reference(t,Engine,[GREEN,RED],{left:{baseColor:YELLOW},right:{baseColor:MAGENTA,baseColorUv:{offset:[-1,0]}}}));
    coreGlb(f,[YELLOW,MAGENTA],[[0,0],[-1,0]]);
    assert.throws(()=>m.remove(source),/still used/);assert.throws(()=>m.remove(clone),/still used/);
    e.scene.remove(f.nodes[0]);f.nodes[0]=null;m.remove(source);
    assert.throws(()=>m.get(source),/materialId/);
    const retired=draw(f,[BLACK,RED]);
    same(retired,reference(t,Engine,[BLACK,RED],{onlyRight:true,right:{baseColor:MAGENTA,baseColorUv:{offset:[-1,0]}}}));
    assert.deepEqual(m.get(clone),cloneValues);
    assert.throws(()=>e.textures.remove(f.texture),/1 material/);
    e.scene.remove(f.nodes[1]);m.remove(clone);e.textures.remove(f.texture);
    assert.deepEqual(e.scene.ids(),[]);assert.throws(()=>e.textures.size(f.texture),/textureId/);
    e.geometries.remove(f.mesh);
    mark({entry,case:"independent",before:summary(before),afterCloneEdit:summary(edited),afterSourceEdit:summary(sourceEdit),retiredSource:summary(retired),
      independentIds:true,fullReferenceExact:true,glbIndependentMaterialSameTexture:true,noAutomaticRebind:true,lifetimeExact:true});
  });
  test(entry+": R63 cloned material shares actual texture pixels and sampler, not a deep copy",t=>{
    const f=pair(t,Engine),{e}=f,m=e.materials,source=f.ids[0],before=priorCore(t,Engine,f);
    requireApi(e,Raw,entry,"shared-texture",source,[source],[f.texture],before,()=>draw(f,[CYAN,CYAN]));
    const clone=m[METHOD](source);e.scene.setMaterial(f.nodes[1],clone);
    assert.equal(m.get(clone).texture,f.texture);assert.equal(m.get(source).texture,f.texture);
    const saved=e.textures.readPixels(f.texture),frame=e.telemetry().frame_count;
    e.textures.update(f.texture,{width:2,height:1,data:UPDATED});
    assert.equal(e.telemetry().frame_count,frame);assert.deepEqual(saved.data,PIXELS);
    const changed=draw(f,[YELLOW_PIXEL,YELLOW_PIXEL]);
    same(changed,reference(t,Engine,[YELLOW_PIXEL,YELLOW_PIXEL],{data:UPDATED}));
    e.textures.setSampling(f.texture,{wrapU:"repeat"});
    const sampled=draw(f,[BLUE,BLUE]);
    same(sampled,reference(t,Engine,[BLUE,BLUE],{data:UPDATED,wrapU:"repeat"}));
    const read=e.textures.readPixels(f.texture);assert.deepEqual(read.data,UPDATED);
    assert.equal(read.wrapU,"repeat");assert.equal(read.wrapV,"clamp");assert.equal(read.filter,"nearest");
    assert.equal(m.get(source).texture,f.texture);assert.equal(m.get(clone).texture,f.texture);
    coreGlb(f,[WHITE,WHITE],[[0,0],[0,0]]);
    assert.throws(()=>e.textures.remove(f.texture),/2 materials/);
    m.update(source,{texture:null});assert.equal(m.get(clone).texture,f.texture);
    assert.throws(()=>e.textures.remove(f.texture),/1 material/);
    e.scene.remove(f.nodes[1]);m.remove(clone);e.textures.remove(f.texture);
    assert.equal(m.get(source).texture,null);
    mark({entry,case:"shared-texture",before:summary(before),pixelEdit:summary(changed),samplerEdit:summary(sampled),
      sameTextureId:true,ownedOldPixels:true,detachIndependent:true,releaseAfterLastMaterial:true,fullReferenceExact:true});
  });
  test(entry+": R63 raw and public owner denials are atomic, including disposed owner",t=>{
    const f=pair(t,Engine),{e}=f,m=e.materials,source=f.ids[0],before=priorCore(t,Engine,f);
    const raw=new Raw(8,8);t.after(()=>raw.free());
    const rid=raw.set_material(undefined,"baseColor,roughness",Float64Array.of(.25,.5,.75,1,.5));
    const old=[...raw.material_values(rid,"baseColor,roughness")];
    assert.deepEqual(old,[.25,.5,.75,1,.5]);
    requireApi(e,Raw,entry,"denials",source,[source],[f.texture],before,()=>draw(f,[CYAN,CYAN]));
    const direct=raw[RAW](rid);assert.notEqual(direct,rid);
    assert.deepEqual([...raw.material_values(direct,"baseColor,roughness")],old);
    raw.set_material(direct,"roughness",Float64Array.of(.75));
    assert.deepEqual([...raw.material_values(rid,"baseColor,roughness")],old);
    raw.remove_material(rid);assert.throws(()=>raw[RAW](rid),/materialId/);
    assert.deepEqual([...raw.material_values(direct,"baseColor,roughness")],[.25,.5,.75,1,.75]);
    raw.remove_material(direct);
    const stale=m.create({unlit:true});m.remove(stale);
    const original=Raw.prototype[RAW];let calls=0,disposedProbe=false;
    // A regression must never enter WASM through a freed pointer. Intercept
    // the raw wrapper before forwarding, and fail the guard without calling it.
    Raw.prototype[RAW]=function(...args){calls++;if(disposedProbe)throw Error("unsafe disposed clone raw call");return original.apply(this,args);};
    try{
      const saved=state(e,[source],[f.texture]),invalid=[-1,.5,0x1_0000_0000,NaN,Infinity,"0",null,undefined,true,0n];
      for(const id of invalid){assert.throws(()=>m[METHOD](id),/materialId/i);assert.deepEqual(state(e,[source],[f.texture]),saved);}
      assert.equal(calls,0);assert.throws(()=>m[METHOD](stale),/materialId/);assert.equal(calls,1);
      assert.deepEqual(state(e,[source],[f.texture]),saved);
      const copied=m[METHOD](source);assert.equal(copied,stale+1);assert.equal(calls,2);m.remove(copied);
      const dead=owner(t,Engine),facade=dead.materials;dead.dispose();
      disposedProbe=true;
      assert.throws(()=>facade[METHOD](0),/disposed/i);
      disposedProbe=false;assert.equal(calls,2);
      const peer=owner(t,Engine),peerId=peer.materials.create({baseColor:MAGENTA,unlit:true}),peerClone=peer.materials[METHOD](peerId);
      assert.equal(calls,3);assert.deepEqual(peer.materials.get(peerClone),peer.materials.get(peerId));
      peer.materials.remove(peerId);peer.materials.remove(peerClone);
      same(draw(f,[CYAN,CYAN]),before);
    }finally{Raw.prototype[RAW]=original;}
    mark({entry,case:"denials",before:summary(before),invalidDenied:10,invalidRawCalls:0,staleNativeCalls:1,
      stalePointerCalls:0,noIdConsumption:true,rawIndependentValues:true,unrelatedOwnerHealthy:true,fullReferenceExact:true});
  });
}

// Self-authored two-quad glTF with complementary UV1 metallic/roughness.
// Two routes: JSON same-selector AO alias; GLB primary AO split. These differ
// in resource ownership but both have a native baked-factor image oracle.
const AW=81,AH=63,AE=2,AF=.95,AZ=.25;
const AP=[-.875,-.625,AZ,-.125,-.625,AZ,-.125,.625,AZ,-.875,.625,AZ,.125,-.625,AZ,.875,-.625,AZ,.875,.625,AZ,.125,.625,AZ];
const AI=[0,1,2,0,2,3,4,5,6,4,6,7],AN=Array(8).fill([0,0,1]).flat();
const U0=[...Array(4).fill([.25,.25]).flat(),...Array(4).fill([.75,.75]).flat()];
const U1=[...Array(4).fill([.75,.75]).flat(),...Array(4).fill([.25,.25]).flat()];
const BASE_PIXELS=Uint8Array.from([230,80,70,255,70,180,230,255]);
const ORM=Uint8Array.from([64,64,0,255,192,204,255,255]), SWAP=Uint8Array.from([...ORM.subarray(4),...ORM.subarray(0,4)]);
const FACTOR=[.8,.9,1,1],METAL=.75,ROUGH=.8;
const assetProbes=[-.5,.5].map(x=>[Math.floor(AW/2+x*AH/(2*(AE-AZ)*Math.tan(AF/2))),Math.floor(AH/2)]);
function crc32(bytes){
  let crc=0xffffffff;for(const byte of bytes){crc^=byte;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}
  return (crc^0xffffffff)>>>0;
}
function chunk(name,body){
  const size=Buffer.alloc(4),type=Buffer.from(name),crc=Buffer.alloc(4);
  size.writeUInt32BE(body.length);crc.writeUInt32BE(crc32(Buffer.concat([type,body])));
  return Buffer.concat([size,type,body,crc]);
}
function png(bytes){
  assert.equal(bytes.length,8);const h=Buffer.alloc(13);h.writeUInt32BE(2,0);h.writeUInt32BE(1,4);h[8]=8;h[9]=6;
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",h),chunk("IDAT",deflateSync(Buffer.from([0,...bytes]))),chunk("IEND",Buffer.alloc(0))]);
}
const uri=(mime,bytes)=>"data:"+mime+";base64,"+bytes.toString("base64");
function assetDocument(alias){
  const binary=Buffer.alloc(344);let at=0;
  for(const n of [...AP,...AN,...U0,...U1]){binary.writeFloatLE(n,at);at+=4;}
  for(const n of AI){binary.writeUInt16LE(n,at);at+=2;}assert.equal(at,binary.length);
  return JSON.stringify({asset:{version:"2.0"},buffers:[{byteLength:at,uri:uri("application/octet-stream",binary)}],
    bufferViews:[{buffer:0,byteOffset:0,byteLength:96},{buffer:0,byteOffset:96,byteLength:96},{buffer:0,byteOffset:192,byteLength:64},
      {buffer:0,byteOffset:256,byteLength:64},{buffer:0,byteOffset:320,byteLength:24}],
    accessors:[{bufferView:0,componentType:5126,count:8,type:"VEC3",min:[-.875,-.625,AZ],max:[.875,.625,AZ]},
      {bufferView:1,componentType:5126,count:8,type:"VEC3"},{bufferView:2,componentType:5126,count:8,type:"VEC2"},
      {bufferView:3,componentType:5126,count:8,type:"VEC2"},{bufferView:4,componentType:5123,count:12,type:"SCALAR"}],
    images:[{uri:uri("image/png",png(BASE_PIXELS))},{uri:uri("image/png",png(ORM))}],
    samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],textures:[{source:0,sampler:0},{source:1,sampler:0}],
    materials:[{name:"Packed MR",pbrMetallicRoughness:{baseColorFactor:FACTOR,metallicFactor:METAL,roughnessFactor:ROUGH,
      baseColorTexture:{index:0},metallicRoughnessTexture:{index:1,texCoord:1}},
      occlusionTexture:{index:1,texCoord:alias?1:0,strength:.5}}],meshes:[{primitives:[{attributes:{POSITION:0,NORMAL:1,TEXCOORD_0:2,TEXCOORD_1:3},indices:4,material:0}]}],
    nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
function jsonGlb(text){
  const b=Buffer.from(text),length=Math.ceil(b.length/4)*4,out=Buffer.alloc(20+length,0x20);
  out.write("glTF",0,"ascii");out.writeUInt32LE(2,4);out.writeUInt32LE(out.length,8);
  out.writeUInt32LE(length,12);out.write("JSON",16,"ascii");b.copy(out,20);return out;
}
function assetOwner(t){
  const e=owner(t,Asset,AW,AH,AE,AF);
  e.lights.clearIbl().clearHemisphere().clearFog().setSunShadow(false).setAmbient([.18,.18,.18]).setSun([.2,.15,1],[.8,.8,.8]);
  return e;
}
const drawAsset=(e,nodes)=>capture(e,nodes,assetProbes,AW,AH);
const texel=(data,q)=>data.slice(q*4,q*4+4);
const mul=(a,b)=>Math.fround(Math.fround(a)*Math.fround(b));
function assetReference(t,alias,mr=ORM,ao=ORM){
  const e=assetOwner(t),texture=e.textures.create({width:2,height:1,data:BASE_PIXELS},SAMPLER),nodes=[];
  for(let q=0;q<2;q++){
    const raw=texel(mr,1-q),ambient=e.textures.create({width:1,height:1,data:texel(ao,alias?1-q:q)},{...SAMPLER,colorSpace:"linear"});
    const g=e.geometries.create({positions:AP.slice(q*12,q*12+12),indices:I,normals:AN.slice(q*12,q*12+12),uvs:U0.slice(q*8,q*8+8)});
    const material=e.materials.create({baseColor:FACTOR,texture,metallic:mul(METAL,raw[2]/255),roughness:mul(ROUGH,raw[1]/255),
      occlusionTexture:ambient,occlusionStrength:.5});
    nodes.push(e.scene.addMesh("literal baked "+q,g,material));
  }
  return drawAsset(e,nodes);
}
async function imported(t,route,alias){
  const e=assetOwner(t),text=assetDocument(alias);
  const model=route==="JSON"?await e.models.loadGltf(text,()=>{throw Error("unexpected dependency");},{lights:false}):
    e.models.loadGlb(jsonGlb(text),{lights:false});
  const node=model.find("Panel"),source=model.material("Packed MR");
  assert.ok(Number.isInteger(node)&&Number.isInteger(source));assert.deepEqual(model.warnings,[]);
  assert.deepEqual(e.scene.getMaterials(node),[source]);
  assert.deepEqual(e.scene.children(model.root),[node]);
  const [geometry]=e.scene.getGeometries(node);assert.equal(e.geometries.info(geometry).vertices,8);
  const v=e.materials.get(source),ids=[v.texture,v.metallicRoughnessTexture,v.occlusionTexture];
  assert.ok(ids.every(Number.isInteger));assert.equal(ids[1]===ids[2],alias);assert.notEqual(ids[0],ids[1]);
  assert.deepEqual(e.textures.readPixels(ids[0]).data,BASE_PIXELS);
  for(const id of ids.slice(1))assert.deepEqual(e.textures.readPixels(id).data,ORM);
  const prior=drawAsset(e,[node,node]);same(prior,assetReference(t,alias));
  const updated=assetReference(t,alias,SWAP,alias?SWAP:ORM);distinct(prior,updated);
  const row=exported(e,"Panel");
  assert.equal(row.p.metallicRoughnessTexture.texCoord,1);assert.equal(row.m.occlusionTexture.texCoord??0,alias?1:0);
  assert.equal(row.p.baseColorTexture.texCoord??0,0);
  return {e,model,node,source,geometry,v,ids:[...new Set(ids)],prior,updated};
}
for(const [route,alias] of [["JSON",true],["GLB",false]]){
  test(ENTRY+": R63 "+route+" existing imported complementary sampling and texture ownership",async t=>{
    const f=await imported(t,route,alias),{e}=f,m=e.materials;
    const distinctIds=f.ids;
    assert.throws(()=>e.textures.remove(f.v.metallicRoughnessTexture),/1 material/);
    const manual=m.create({metallicRoughnessTexture:f.v.metallicRoughnessTexture});
    assert.throws(()=>e.textures.remove(f.v.metallicRoughnessTexture),/2 materials/);
    m.remove(manual);same(drawAsset(e,[f.node,f.node]),f.prior);
    mark({entry:ENTRY,case:route+"-control",before:summary(f.prior),updated:summary(f.updated),aliased:alias,textureCount:distinctIds.length,
      importedTextureLifetime:true,complementaryGlb:true,bakedReferencesExact:true});
  });
  test(ENTRY+": R63 "+route+" unattached clone retains imported textures after model removal",async t=>{
    const f=await imported(t,route,alias),{e}=f,m=e.materials;
    requireApi(e,AssetRaw,ENTRY,route+"-imported",f.source,[f.source],f.ids,f.prior,()=>drawAsset(e,[f.node,f.node]));
    const clone=m[METHOD](f.source);
    assert.notEqual(clone,f.source);assert.deepEqual(m.get(clone),f.v);
    assert.deepEqual(e.scene.getMaterials(f.node),[f.source]);
    for(const id of f.ids)assert.throws(()=>e.textures.remove(id),/2 materials/);
    // The new material is still unattached at model removal. It must keep all
    // texture views alive independently of model-owned material and geometry.
    f.model.remove();
    assert.throws(()=>m.get(f.source),/materialId/);
    assert.throws(()=>e.geometries.info(f.geometry),/geometryId/);
    assert.deepEqual(e.scene.ids(),[]);
    for(const id of f.ids){assert.deepEqual(e.textures.size(id),[2,1]);assert.throws(()=>e.textures.remove(id),/1 material/);}
    assert.deepEqual(m.get(clone),f.v);
    const g=e.geometries.create({positions:AP,indices:AI,normals:AN,uvs:U0,uvs1:U1});
    const node=e.scene.addMesh("Panel",g,clone);
    same(drawAsset(e,[node,node]),f.prior);
    e.textures.update(f.v.metallicRoughnessTexture,{width:2,height:1,data:SWAP});
    const updated=drawAsset(e,[node,node]);same(updated,f.updated);
    assert.deepEqual(m.get(clone),f.v);
    const row=exported(e,"Panel");
    assert.equal(row.p.metallicRoughnessTexture.texCoord,1);assert.equal(row.m.occlusionTexture.texCoord??0,alias?1:0);
    assert.equal(row.p.baseColorTexture.texCoord??0,0);
    e.scene.remove(node);e.geometries.remove(g);m.remove(clone);
    for(const id of f.ids){e.textures.remove(id);assert.throws(()=>e.textures.size(id),/textureId/);}
    assert.deepEqual(e.scene.ids(),[]);
    mark({entry:ENTRY,case:route+"-imported",before:summary(f.prior),updated:summary(updated),aliased:alias,textureCount:f.ids.length,
      originalMaterialAndGeometryRetired:true,unattachedCloneRetainedViews:true,complementaryGlb:true,bakedReferencesExact:true,allTexturesRelease:true});
  });
}
