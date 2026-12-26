// R65 test-first independently editable decoded texture view. Both real CPU entries;
// the GPU-capable entry uses renderCpu, not a GPU draw.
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
const METHOD="clone",RAW="clone_texture",ENTRY="GPU-capable CPU";
const W=104,H=84,EYE=3,FOV=.9;
const RED=[255,0,0,255],BLUE=[0,0,255,255],GREEN=[0,255,0,255],WHITE=[255,255,255,255];
const YELLOW=[255,255,0,255],CYAN=[0,255,255,255],MAGENTA=[255,0,255,255],BLACK=[0,0,0,255];
const PIXELS=Uint8Array.from([...RED,...BLUE,...GREEN,...WHITE]);
const NEW=Uint8Array.from([...YELLOW,...CYAN,...MAGENTA,...GREEN]);
const PEER=Uint8Array.from([...BLUE,...RED,...GREEN,...YELLOW]);
const SAMPLER={colorSpace:"srgb",wrapU:"mirror",wrapV:"clamp",filter:"nearest"};
const P=[-.25,-.25,0,.25,-.25,0,.25,.25,0,-.25,.25,0],I=[0,1,2,0,2,3];
const TILES=[[-.65,.48,.25,.25,0],[.65,.48,.25,.25,1],[-.65,-.48,.75,1.25,0],[.65,-.48,.75,1.25,1]];
const BEFORE=[RED,RED,WHITE,WHITE],SHARED=[YELLOW,YELLOW,GREEN,GREEN];
const SHARED_WRAP=[YELLOW,YELLOW,CYAN,CYAN],CLONE_ONLY=[RED,YELLOW,WHITE,GREEN];
const CLONE_WRAP=[RED,YELLOW,WHITE,CYAN],SOURCE_ONLY=[BLUE,YELLOW,YELLOW,CYAN],RETIRED=[BLACK,YELLOW,BLACK,CYAN];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R65_TEXTURE_CLONE "+JSON.stringify(o));
const summary=c=>({sha256:sha(c.rgba),probes:c.probes});
const pixel=(b,w,[x,y])=>[...b.subarray(4*(y*w+x),4*(y*w+x)+4)];
function owner(t,Engine,w=W,h=H,eye=EYE,fov=FOV){
  const e=new Engine(w,h);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,eye],target:[0,0,0],up:[0,1,0],fovY:fov});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function capture(e,nodes,coords,w,h,colors){
  const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,w*h*4);
  const probes=coords.map((p,i)=>{
    const hit=e.pickPixel(...p),c=pixel(rgba,w,p);
    if(nodes[i]===null)assert.equal(hit,null);
    else{assert.equal(hit?.nodeId,nodes[i]);assert.equal(hit?.primitive.kind,"triangle");}
    assert.equal(c[3],255);if(colors!==undefined)assert.deepEqual(c,colors[i],"analytic probe "+i);
    return c;
  });
  assert.deepEqual(pixel(rgba,w,[0,0]),BLACK);assert.equal(e.pickPixel(0,0),null);return {rgba,probes};
}
function same(a,b){assert.deepEqual(a.rgba,b.rgba);assert.deepEqual(a.probes,b.probes);}
function distinct(a,b){assert.notDeepEqual(a.rgba,b.rgba);}
const coords=TILES.map(([x,y])=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))]);
const draw=(f,c)=>capture(f.e,f.nodes,coords,W,H,c);
function texture(e,data=PIXELS,sampler=SAMPLER){return e.textures.create({width:2,height:2,data:data.slice()},sampler);}
function scene(t,Engine,{shared=true,left=PIXELS,right=PIXELS,leftSampler=SAMPLER,rightSampler=SAMPLER,retireLeft=false}={}){
  const e=owner(t,Engine),source=texture(e,left,leftSampler),other=shared?source:texture(e,right,rightSampler);
  const mats=[source,other].map(texture=>e.materials.create({texture,unlit:true}));
  const meshes=[],nodes=TILES.map(([x,y,u,v,slot],i)=>{
    const g=e.geometries.create({positions:P,indices:I,uvs:Array(4).fill([u,v]).flat()});meshes.push(g);
    return retireLeft&&slot===0?null:e.scene.addMesh("tile "+i,g,mats[slot],{position:[x,y,0]});
  });
  return {e,source,other,mats,meshes,nodes};
}
const reference=(t,Engine,colors,options={})=>draw(scene(t,Engine,{shared:false,...options}),colors);
function read(e,id,data=PIXELS,opts=SAMPLER,flag=false,w=2,h=2){
  const s=e.textures.readPixels(id);
  assert.deepEqual(s,{width:w,height:h,data,colorSpace:opts.colorSpace,wrapU:opts.wrapU,wrapV:opts.wrapV,filter:opts.filter,linearLevelZero:flag});
  return s;
}
const glbBytes=e=>Buffer.from(e.exportGlb({camera:false}));
function state(e,materialIds,textureIds){
  return {scene:e.exportSceneJson(),glb:glbBytes(e),telemetry:e.telemetry(),nodes:e.scene.ids(),
    bindings:e.scene.ids().map(id=>[e.scene.getGeometries(id),e.scene.getMaterials(id)]),
    materials:materialIds.map(id=>[id,e.materials.get(id)]),textures:textureIds.map(id=>[id,e.textures.readPixels(id)])};
}
function requireClone(e,Raw,entry,which,source,materialIds,textureIds,prior,redraw,baseRow){
  const publicType=typeof e.textures[METHOD],rawType=typeof Raw.prototype[RAW];
  if(publicType==="undefined"){
    assert.equal(rawType,"undefined");
    const before=state(e,materialIds,textureIds);
    assert.throws(()=>e.textures[METHOD](source),{name:"TypeError",message:/is not a function/});
    assert.deepEqual(state(e,materialIds,textureIds),before);same(redraw(),prior);
    mark({...baseRow,entry,case:which+"-absent",publicType,rawType,unchanged:true,errorClass:"TypeError"});
    assert.fail("R65_TEXTURE_CLONE_REQUIRED");
  }
  assert.equal(publicType,"function");assert.equal(rawType,"function");
}
function core(t,Engine,f){
  const before=draw(f,BEFORE);same(before,reference(t,Engine,BEFORE));
  const setter={...SAMPLER,wrapV:"repeat"};
  const captures={
    before,
    shared:reference(t,Engine,SHARED,{left:NEW,right:NEW}),
    sharedWrap:reference(t,Engine,SHARED_WRAP,{left:NEW,right:NEW,leftSampler:setter,rightSampler:setter}),
    cloneOnly:reference(t,Engine,CLONE_ONLY,{right:NEW}),
    cloneWrap:reference(t,Engine,CLONE_WRAP,{right:NEW,rightSampler:setter}),
    sourceOnly:reference(t,Engine,SOURCE_ONLY,{left:PEER,right:NEW,rightSampler:setter}),
    retired:reference(t,Engine,RETIRED,{right:NEW,rightSampler:setter,retireLeft:true}),
  };
  const gold=Object.fromEntries(Object.entries(captures).map(([name,frame])=>[name,summary(frame)]));
  assert.deepEqual(f.mats.map(id=>f.e.materials.get(id).texture),[f.source,f.source]);
  assert.throws(()=>f.e.textures.remove(f.source),/2 materials/);
  read(f.e,f.source);assert.equal(new Set(Object.values(gold).map(x=>x.sha256)).size,7);
  return {before,gold,captures};
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],[ENTRY,Asset,AssetRaw]]){
  test(entry+": R65 existing shared texture edit and independent authored controls",t=>{
    const f=scene(t,Engine),{before,gold,captures}=core(t,Engine,f),g=f.e.textures;
    const held=read(f.e,f.source);
    g.update(f.source,{width:2,height:2,data:NEW.slice()});
    same(draw(f,SHARED),captures.shared);
    g.setSampling(f.source,{wrapV:"repeat"});
    same(draw(f,SHARED_WRAP),captures.sharedWrap);
    assert.deepEqual(held.data,PIXELS);assert.deepEqual(summary(before),gold.before);
    const referenceSeparate=scene(t,Engine,{shared:false});
    assert.notEqual(referenceSeparate.source,referenceSeparate.other);
    referenceSeparate.e.textures.update(referenceSeparate.other,{width:2,height:2,data:NEW.slice()});
    same(draw(referenceSeparate,CLONE_ONLY),captures.cloneOnly);
    referenceSeparate.e.textures.setSampling(referenceSeparate.other,{wrapV:"repeat"});
    same(draw(referenceSeparate,CLONE_WRAP),captures.cloneWrap);
    mark({entry,case:"control",gold,sharedLegacy:true,independentAuthored:true,ownedReadback:true,fullReferenceExact:true});
  });
  test(entry+": R65 texture clone has independent pixels sampler and resource lifetime",t=>{
    const f=scene(t,Engine),{e}=f,g=e.textures,{before,gold,captures}=core(t,Engine,f);
    requireClone(e,Raw,entry,"independent",f.source,f.mats,[f.source],before,()=>draw(f,BEFORE),
      {gold,fullReferenceExact:true});
    const initial=state(e,f.mats,[f.source]),held=read(e,f.source);
    const clone=g[METHOD](f.source);assert.notEqual(clone,f.source);assert.equal(clone,f.source+1);
    assert.deepEqual(state(e,f.mats,[f.source]),initial);
    const copied=read(e,clone);assert.notEqual(copied.data.buffer,held.data.buffer);
    copied.data.fill(0);read(e,clone);read(e,f.source);
    same(draw(f,BEFORE),before);
    e.materials.update(f.mats[1],{texture:clone});
    assert.deepEqual(f.mats.map(id=>e.materials.get(id).texture),[f.source,clone]);
    same(draw(f,BEFORE),before);
    assert.throws(()=>g.remove(f.source),/1 material/);assert.throws(()=>g.remove(clone),/1 material/);
    g.update(clone,{width:2,height:2,data:NEW.slice()});read(e,clone,NEW);read(e,f.source);
    const changed=draw(f,CLONE_ONLY);same(changed,captures.cloneOnly);
    g.setSampling(clone,{wrapV:"repeat"});read(e,clone,NEW,{...SAMPLER,wrapV:"repeat"});read(e,f.source);
    const wrapped=draw(f,CLONE_WRAP);same(wrapped,captures.cloneWrap);
    g.update(f.source,{width:2,height:2,data:PEER.slice()});read(e,f.source,PEER);read(e,clone,NEW,{...SAMPLER,wrapV:"repeat"});
    const sourceChanged=draw(f,SOURCE_ONLY);same(sourceChanged,captures.sourceOnly);
    assert.deepEqual(f.mats.map(id=>e.materials.get(id).texture),[f.source,clone]);
    for(const i of [0,2]){e.scene.remove(f.nodes[i]);f.nodes[i]=null;}
    e.materials.remove(f.mats[0]);g.remove(f.source);assert.throws(()=>g.size(f.source),/textureId/);
    assert.deepEqual(held.data,PIXELS);same(draw(f,RETIRED),captures.retired);
    for(const i of [1,3])e.scene.remove(f.nodes[i]);
    e.materials.remove(f.mats[1]);g.remove(clone);assert.throws(()=>g.size(clone),/textureId/);
    for(const mesh of f.meshes)e.geometries.remove(mesh);
    mark({entry,case:"independent",gold,distinctIds:true,noAutomaticRebind:true,ownedReadback:true,
      isolatedPixels:true,isolatedSampler:true,releasePerOwner:true,fullReferenceExact:true});
  });
  test(entry+": R65 raw clone and public owner denials are atomic",t=>{
    const f=scene(t,Engine),{e}=f,g=e.textures,{before,gold}=core(t,Engine,f);
    const raw=new Raw(8,8);t.after(()=>raw.free());
    const rid=raw.create_texture_with_filter(2,2,PIXELS.slice(),"srgb","mirror","clamp","nearest");
    const packet=raw.texture_pixel_snapshot(rid,16);assert.equal(packet.length,44);assert.deepEqual(packet.slice(28),PIXELS);
    requireClone(e,Raw,entry,"denials",f.source,f.mats,[f.source],before,()=>draw(f,BEFORE),{gold,fullReferenceExact:true});
    const direct=raw[RAW](rid);assert.notEqual(direct,rid);assert.deepEqual(raw.texture_pixel_snapshot(direct,16),packet);
    raw.update_texture(direct,2,2,NEW.slice());assert.deepEqual(raw.texture_pixel_snapshot(rid,16),packet);
    assert.deepEqual(raw.texture_pixel_snapshot(direct,16).slice(28),NEW);raw.remove_texture(rid);
    assert.throws(()=>raw[RAW](rid),/textureId/);raw.remove_texture(direct);
    const stale=texture(e);g.remove(stale);
    const original=Raw.prototype[RAW];let calls=0,disposedProbe=false;
    try{
      Raw.prototype[RAW]=function(...args){calls++;if(disposedProbe)throw Error("unsafe disposed clone raw call");return original.apply(this,args);};
      const saved=state(e,f.mats,[f.source]);
      const invalid=[-1,.5,0x100000000,NaN,Infinity,"0",null,undefined,true,0n];
      for(const id of invalid){assert.throws(()=>g[METHOD](id),/textureId/i);assert.deepEqual(state(e,f.mats,[f.source]),saved);}
      assert.equal(calls,0);assert.throws(()=>g[METHOD](stale),/textureId/);
      assert.throws(()=>g[METHOD](0xffffffff),/textureId/);assert.equal(calls,2);
      assert.deepEqual(state(e,f.mats,[f.source]),saved);
      const unbound=g[METHOD](f.source);assert.equal(unbound,stale+1);assert.equal(calls,3);
      g.remove(unbound);read(e,f.source);assert.throws(()=>g.remove(f.source),/2 materials/);
      const dead=owner(t,Engine),facade=dead.textures;dead.dispose();disposedProbe=true;
      assert.throws(()=>facade[METHOD](0),/disposed/i);disposedProbe=false;assert.equal(calls,3);
      const peer=owner(t,Engine),peerId=texture(peer),peerCopy=peer.textures[METHOD](peerId);assert.equal(calls,4);
      peer.textures.remove(peerId);read(peer,peerCopy);peer.textures.remove(peerCopy);
      same(draw(f,BEFORE),before);
    }finally{Raw.prototype[RAW]=original;}
    mark({entry,case:"denials",gold,invalidDenied:10,invalidRawCalls:0,staleNativeCalls:2,disposedRawCalls:0,
      noIdConsumption:true,rawIndependentValues:true,unboundReleaseIndependent:true,unrelatedOwnerHealthy:true,fullReferenceExact:true});
  });
}

// Two self-authored asset routes. These reuse the accepted independent R63
// MR/AO baked fixture construction with explicit LINEAR/LINEAR ORM view.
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
const AW=81,AH=63,AE=2,AF=.95,AZ=.25;
const AP=[-.875,-.625,AZ,-.125,-.625,AZ,-.125,.625,AZ,-.875,.625,AZ,.125,-.625,AZ,.875,-.625,AZ,.875,.625,AZ,.125,.625,AZ];
const AI=[0,1,2,0,2,3,4,5,6,4,6,7],AN=Array(8).fill([0,0,1]).flat();
const U0=[...Array(4).fill([.25,.25]).flat(),...Array(4).fill([.75,.75]).flat()];
const U1=[...Array(4).fill([.75,.75]).flat(),...Array(4).fill([.25,.25]).flat()];
const ASSET_SAMPLER={wrapU:"clamp",wrapV:"clamp",filter:"nearest"};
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
    samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071},{magFilter:9729,minFilter:9729,wrapS:33071,wrapT:33071}],textures:[{source:0,sampler:0},{source:1,sampler:1}],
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
  const e=assetOwner(t),texture=e.textures.create({width:2,height:1,data:BASE_PIXELS},ASSET_SAMPLER),nodes=[];
  for(let q=0;q<2;q++){
    const raw=texel(mr,1-q),ambient=e.textures.create({width:1,height:1,data:texel(ao,alias?1-q:q)},{...ASSET_SAMPLER,colorSpace:"linear"});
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
// Source MR is complementary. JSON aliases AO; GLB splits AO onto primary.
function samplerOf(row,info,flag){
  assert.ok(Number.isInteger(info.index));const texture=row.j.textures[info.index],sampler=row.j.samplers[texture.sampler];
  assert.equal(sampler.magFilter,9729);
  if(flag)assert.equal(sampler.minFilter,9729);else assert.equal(sampler.minFilter,9987);
  return sampler;
}
const assetSampler={colorSpace:"linear",wrapU:"clamp",wrapV:"clamp",filter:"linear"};
function assetView(f,which,alias,flag=true){
  const row=exported(f.e,"Panel"),mr=row.p.metallicRoughnessTexture,ao=row.m.occlusionTexture;
  assert.equal(mr.texCoord,1);assert.equal(ao.texCoord??0,alias?1:0);
  const sm=samplerOf(row,mr,flag);const sa=samplerOf(row,ao,alias?flag:true);
  assert.equal(sm.wrapS,which==="wrapped"?33648:33071);assert.equal(sm.wrapT,33071);
  assert.equal(sa.wrapS,which==="wrapped"&&alias?33648:33071);
  return row;
}
for(const [route,alias] of [["JSON",true],["GLB",false]]){
  test(ENTRY+": R65 "+route+" existing complementary sampler and baked reference control",async t=>{
    const f=await imported(t,route,alias),{e}=f,g=e.textures,id=f.v.metallicRoughnessTexture;
    read(e,id,ORM,assetSampler,true,2,1);
    assetView(f,"initial",alias);
    // Existing readPixels->create preserves public RGB/size but cannot recreate
    // imported level-zero view or complementary UV selector.
    const snap=g.readPixels(id),recreated=g.create({width:snap.width,height:snap.height,data:snap.data},assetSampler);
    read(e,recreated,ORM,assetSampler,false,2,1);
    g.remove(recreated);
    assert.throws(()=>g.remove(id),/1 material/);
    same(drawAsset(e,[f.node,f.node]),f.prior);
    mark({entry:ENTRY,case:route+"-control",before:summary(f.prior),updated:summary(f.updated),aliased:alias,
      exactLevelZero:true,complementaryGlb:true,ordinaryRecreationLosesExplicitLevelZero:true,bakedReferencesExact:true});
  });
  test(ENTRY+": R65 "+route+" texture clone preserves imported view through independent edits and model removal",async t=>{
    const f=await imported(t,route,alias),{e}=f,g=e.textures,m=e.materials,source=f.v.metallicRoughnessTexture;
    read(e,source,ORM,assetSampler,true,2,1);assetView(f,"initial",alias);
    const baseRow={before:summary(f.prior),updated:summary(f.updated),aliased:alias,bakedReferencesExact:true};
    requireClone(e,AssetRaw,ENTRY,route+"-imported",source,[f.source],f.ids,f.prior,()=>drawAsset(e,[f.node,f.node]),baseRow);
    const copied=g[METHOD](source);assert.notEqual(copied,source);read(e,copied,ORM,assetSampler,true,2,1);
    const material=m.clone(f.source);
    m.update(material,{metallicRoughnessTexture:copied,...(alias?{occlusionTexture:copied}:{})});
    assert.equal(m.get(f.source).metallicRoughnessTexture,source);
    assert.equal(m.get(material).metallicRoughnessTexture,copied);
    assert.equal(m.get(material).occlusionTexture,alias?copied:f.v.occlusionTexture);
    assert.deepEqual(e.scene.getMaterials(f.node),[f.source]);same(drawAsset(e,[f.node,f.node]),f.prior);
    e.scene.setMaterial(f.node,material);same(drawAsset(e,[f.node,f.node]),f.prior);assetView(f,"initial",alias);
    g.setSampling(copied,{wrapU:"mirror"});read(e,copied,ORM,{...assetSampler,wrapU:"mirror"},true,2,1);
    read(e,source,ORM,assetSampler,true,2,1);assetView(f,"wrapped",alias);
    g.update(copied,{width:2,height:1,data:SWAP.slice()});
    read(e,copied,SWAP,{...assetSampler,wrapU:"mirror"},true,2,1);read(e,source,ORM,assetSampler,true,2,1);
    same(drawAsset(e,[f.node,f.node]),f.updated);assetView(f,"wrapped",alias);
    g.setSampling(copied,{filter:"linear"});read(e,copied,SWAP,{...assetSampler,wrapU:"mirror"},false,2,1);
    read(e,source,ORM,assetSampler,true,2,1);assetView(f,"wrapped",alias,false);
    assert.throws(()=>g.remove(copied),/1 material/);assert.throws(()=>g.remove(source),/1 material/);
    f.model.remove();
    assert.throws(()=>m.get(f.source),/materialId/);assert.throws(()=>e.geometries.info(f.geometry),/geometryId/);
    assert.throws(()=>g.size(source),/textureId/);assert.deepEqual(e.scene.ids(),[]);
    assert.equal(m.get(material).metallicRoughnessTexture,copied);read(e,copied,SWAP,{...assetSampler,wrapU:"mirror"},false,2,1);
    assert.throws(()=>g.remove(copied),/1 material/);
    const mesh=e.geometries.create({positions:AP,indices:AI,normals:AN,uvs:U0,uvs1:U1});
    const node=e.scene.addMesh("Panel",mesh,material);
    same(drawAsset(e,[node,node]),f.updated);assetView(f,"wrapped",alias,false);
    e.scene.remove(node);e.geometries.remove(mesh);m.remove(material);
    for(const id of new Set([f.v.texture,copied,...(alias?[]:[f.v.occlusionTexture])])){g.remove(id);assert.throws(()=>g.size(id),/textureId/);}
    mark({entry:ENTRY,case:route+"-imported",...baseRow,distinctTextureId:true,explicitLevelZeroClone:true,
      hiddenSelectorExact:true,explicitLinearOverrideLocal:true,sourcePixelsUnchanged:true,modelRetiredSource:true,independentLifetime:true,
      noAutomaticRebind:true,allTexturesRelease:true});
  });
}
