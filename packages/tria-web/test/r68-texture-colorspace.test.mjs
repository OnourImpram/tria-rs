// R68 test-first metadata-only decoded texture reinterpretation.
// Both real CPU entries; the GPU-capable entry here uses renderCpu, not a GPU draw.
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

const API="setColorSpace",RAW="set_texture_color_space",ENTRY="GPU-capable CPU";
const W=150,H=96,EYE=3,FOV=.9,BLACK=[0,0,0,255];
const PIXELS=Uint8Array.from([128,64,192,255,32,160,96,255]);
const SRGB=[[128,64,192,255],[32,160,96,255]],LINEAR=[[188,137,225,255],[99,208,165,255]];
const encode=v=>Math.round(255*(v<=.0031308?12.92*v:1.055*v**(1/2.4)-.055));
assert.deepEqual(SRGB.map(c=>c.map((v,k)=>k===3?v:encode(v/255))),LINEAR);
const SAMPLER={wrapU:"mirror",wrapV:"clamp",filter:"nearest"};
const P=[-.31,-.26,0,.31,-.26,0,.31,.26,0,-.31,.26,0],I=[0,1,2,0,2,3];
const TILES=[-.92,0,.92].flatMap((x,i)=>[[x,.39,.25,.5,i],[x,-.39,.75,.5,i]]);
const coords=TILES.map(([x,y])=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))]);
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R68_TEXTURE_COLORSPACE "+JSON.stringify(row));
const key=c=>c==="linear"?LINEAR:SRGB;
const colors=(selected,peer,retired=false)=>[...(retired?[BLACK,BLACK,BLACK,BLACK]:[...key(selected),...key(selected)]),...key(peer)];
const same=(a,b)=>assert.deepEqual(a.rgba,b.rgba);
const summary=f=>({sha256:sha(f.rgba),probes:f.probes});
function owner(t,Engine,w=W,h=H,eye=EYE,fov=FOV){
  const e=new Engine(w,h);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,eye],target:[0,0,0],up:[0,1,0],fovY:fov});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
const pixel=(b,w,[x,y])=>[...b.subarray(4*(y*w+x),4*(y*w+x)+4)];
function capture(e,nodes,points,w,h,want){
  const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,w*h*4);
  const probes=points.map((p,i)=>{
    const v=pixel(rgba,w,p),pick=e.pickPixel(...p);
    assert.deepEqual(v,want[i],"analytic texture probe "+i);
    if(nodes[i]===null)assert.equal(pick,null);
    else{assert.equal(pick?.nodeId,nodes[i]);assert.equal(pick?.primitive.kind,"triangle");}
    return v;
  });
  assert.deepEqual(pixel(rgba,w,[0,0]),BLACK);assert.equal(e.pickPixel(0,0),null);
  return {rgba,probes};
}
function texture(e,space,options=SAMPLER,data=PIXELS){
  return e.textures.create({width:2,height:1,data:data.slice()},{...options,colorSpace:space});
}
function read(e,id,space,sampler=SAMPLER,flag=false,data=PIXELS){
  const s=e.textures.readPixels(id);
  assert.deepEqual(s,{width:2,height:1,colorSpace:space,...sampler,linearLevelZero:flag,data});
  return s;
}
function scene(t,Engine,selected="srgb",peerSpace="srgb",clone=true,retired=false){
  const e=owner(t,Engine),source=texture(e,selected),peer=clone?e.textures.clone(source):texture(e,peerSpace);
  assert.notEqual(source,peer);
  const mats=[source,source,peer].map(texture=>e.materials.create({texture,unlit:true}));
  const meshes=[],nodes=TILES.map(([x,y,u,v,slot],i)=>{
    const g=e.geometries.create({positions:P,indices:I,uvs:Array(4).fill([u,v]).flat()});meshes.push(g);
    return retired&&slot<2?null:e.scene.addMesh("tile "+i,g,mats[slot],{position:[x,y,0]});
  });
  return {e,source,peer,mats,meshes,nodes};
}
const draw=(f,selected,peer,retired=false)=>capture(f.e,f.nodes,coords,W,H,colors(selected,peer,retired));
const reference=(t,Engine,selected,peer,retired=false)=>draw(scene(t,Engine,selected,peer,false,retired),selected,peer,retired);
function state(e,materials,textures){
  return {scene:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry(),
    nodes:e.scene.ids(),bindings:e.scene.ids().map(id=>[e.scene.getGeometries(id),e.scene.getMaterials(id)]),
    materials:materials.map(id=>[id,e.materials.get(id)]),textures:textures.map(id=>[id,e.textures.readPixels(id)])};
}
function topology(e,f){return {nodes:e.scene.ids(),bindings:e.scene.ids().map(id=>[e.scene.getGeometries(id),e.scene.getMaterials(id)]),materials:f.mats.map(id=>[id,e.materials.get(id)])};}
function gold(t,Engine,f){
  const before=draw(f,"srgb","srgb");same(before,reference(t,Engine,"srgb","srgb"));
  const selected=reference(t,Engine,"linear","srgb"),peer=reference(t,Engine,"srgb","linear"),both=reference(t,Engine,"linear","linear"),retired=reference(t,Engine,"srgb","linear",true);
  const all={before,selected,peer,both,retired};
  const value=Object.fromEntries(Object.entries(all).map(([n,v])=>[n,summary(v)]));
  assert.equal(new Set(Object.values(value).map(v=>v.sha256)).size,5);
  assert.deepEqual(f.mats.map(id=>f.e.materials.get(id).texture),[f.source,f.source,f.peer]);
  read(f.e,f.source,"srgb");read(f.e,f.peer,"srgb");
  assert.throws(()=>f.e.textures.remove(f.source),/2 materials/);
  assert.throws(()=>f.e.textures.remove(f.peer),/1 material/);
  return {all,value};
}
function requireRetag(e,Raw,entry,kind,id,materials,textures,prior,redraw,fields){
  const publicType=typeof e.textures[API],rawType=typeof Raw.prototype[RAW];
  if(publicType==="undefined"){
    assert.equal(rawType,"undefined");
    const before=state(e,materials,textures);
    assert.throws(()=>e.textures[API](id,"linear"),{name:"TypeError",message:/is not a function/});
    assert.deepEqual(state(e,materials,textures),before);same(redraw(),prior);
    mark({entry,case:kind+"-absent",...fields,publicType,rawType,unchanged:true,errorClass:"TypeError"});
    assert.fail("R68_TEXTURE_COLORSPACE_REQUIRED");
  }
  assert.equal(publicType,"function");assert.equal(rawType,"function");
}
const DATA=["normalTexture","metallicRoughnessTexture","occlusionTexture"];
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],[ENTRY,Asset,AssetRaw]]){
  test(entry+": R68 existing color encoding clone and data-slot controls",t=>{
    const f=scene(t,Engine),{e}=f,g=e.textures,p=gold(t,Engine,f),held=read(e,f.source,"srgb");
    const n=texture(e,"linear");read(e,n,"linear");
    for(const slot of DATA){
      assert.throws(()=>e.materials.create({[slot]:f.source}),/holds numbers/);
      const m=e.materials.create({[slot]:n});assert.equal(e.materials.get(m)[slot],n);
      assert.throws(()=>g.remove(n),/material/);e.materials.remove(m);
    }
    g.setSampling(f.peer,{wrapU:"clamp"});read(e,f.peer,"srgb",{...SAMPLER,wrapU:"clamp"});
    g.update(f.peer,{width:2,height:1,data:PIXELS.slice()});read(e,f.peer,"srgb",{...SAMPLER,wrapU:"clamp"});
    assert.deepEqual(held.data,PIXELS);read(e,f.source,"srgb");
    g.setSampling(f.peer,{wrapU:"mirror"});same(draw(f,"srgb","srgb"),p.all.before);
    for(const mat of f.mats.slice(0,2))e.materials.update(mat,{texture:n});
    same(draw(f,"linear","srgb"),p.all.selected);
    for(const mat of f.mats.slice(0,2))e.materials.update(mat,{texture:f.source});
    same(draw(f,"srgb","srgb"),p.all.before);g.remove(n);
    mark({entry,case:"control",gold:p.value,legacyCloneUpdate:true,authoredColorReferences:true,dataSlotAdmission:3,explicitRebindHealthy:true,ownedReadback:true});
  });
  test(entry+": R68 same-ID reinterpretation keeps shared color slots and peer isolated",t=>{
    const f=scene(t,Engine),{e}=f,g=e.textures,p=gold(t,Engine,f),held=read(e,f.source,"srgb");
    requireRetag(e,Raw,entry,"independent",f.source,f.mats,[f.source,f.peer],p.all.before,()=>draw(f,"srgb","srgb"),{gold:p.value});
    const ids=topology(e,f);
    assert.equal(g[API](f.source,"srgb"),g);assert.deepEqual(topology(e,f),ids);
    assert.equal(g[API](f.source,"linear"),g);
    assert.deepEqual(topology(e,f),ids);
    const changed=read(e,f.source,"linear");read(e,f.peer,"srgb");
    assert.notEqual(changed.data.buffer,held.data.buffer);changed.data.fill(0);read(e,f.source,"linear");
    assert.deepEqual(held.data,PIXELS);same(draw(f,"linear","srgb"),p.all.selected);
    const noOp=state(e,f.mats,[f.source,f.peer]);assert.equal(g[API](f.source,"linear"),g);
    assert.deepEqual(state(e,f.mats,[f.source,f.peer]),noOp);same(draw(f,"linear","srgb"),p.all.selected);
    assert.equal(g[API](f.peer,"linear"),g);assert.deepEqual(topology(e,f),ids);
    same(draw(f,"linear","linear"),p.all.both);read(e,f.source,"linear");read(e,f.peer,"linear");
    assert.equal(g[API](f.source,"srgb"),g);same(draw(f,"srgb","linear"),p.all.peer);
    assert.deepEqual(topology(e,f),ids);read(e,f.source,"srgb");
    for(let i=0;i<4;i++){e.scene.remove(f.nodes[i]);f.nodes[i]=null;}
    assert.throws(()=>g.remove(f.source),/2 materials/);
    e.materials.remove(f.mats[0]);assert.throws(()=>g.remove(f.source),/1 material/);
    e.materials.remove(f.mats[1]);g.remove(f.source);assert.throws(()=>g.size(f.source),/textureId/);
    same(draw(f,"srgb","linear",true),p.all.retired);assert.deepEqual(held.data,PIXELS);
    for(let i=4;i<6;i++)e.scene.remove(f.nodes[i]);
    e.materials.remove(f.mats[2]);g.remove(f.peer);assert.throws(()=>g.size(f.peer),/textureId/);
    for(const id of f.meshes)e.geometries.remove(id);
    assert.deepEqual(held.data,PIXELS);
    mark({entry,case:"independent",gold:p.value,returnsThis:true,sameIdsAndBindings:true,unchangedPixelsAndMetadata:true,ownedReadback:true,peerIsolated:true,noOpExact:true,roundtripAndRelease:true});
  });
  test(entry+": R68 malformed raw and data-slot color admission is atomic",t=>{
    const f=scene(t,Engine),{e}=f,g=e.textures,p=gold(t,Engine,f),raw=new Raw(8,8);t.after(()=>raw.free());
    const rid=raw.create_texture_with_filter(2,1,PIXELS.slice(),"srgb","mirror","clamp","nearest");
    const packet=Buffer.from(raw.texture_pixel_snapshot(rid,8));
    assert.equal(packet.length,36);assert.deepEqual(Array.from({length:7},(_,i)=>packet.readUInt32LE(i*4)),[2,1,0,1,2,1,0]);
    assert.deepEqual([...packet.subarray(28)],[...PIXELS]);
    requireRetag(e,Raw,entry,"denials",f.source,f.mats,[f.source,f.peer],p.all.before,()=>draw(f,"srgb","srgb"),{gold:p.value});
    let conversions=0;
    const hostile={toString(){conversions++;throw Error("color coercion must not execute");},valueOf(){conversions++;throw Error("color coercion must not execute");}};
    const stale=texture(e,"srgb");g.remove(stale);
    const original=Raw.prototype[RAW];let calls=0;
    try{
      Raw.prototype[RAW]=function(...args){calls++;return original.apply(this,args);};
      const saved=state(e,f.mats,[f.source,f.peer]);
      for(const invalid of ["","SRGB","display-p3",null,undefined,0,true,hostile,new String("linear")]){
        assert.throws(()=>g[API](f.source,invalid));assert.deepEqual(state(e,f.mats,[f.source,f.peer]),saved);
      }
      for(const id of [-1,.5,NaN,Infinity,0x100000000,"0",null,undefined]){
        assert.throws(()=>g[API](id,"linear"));assert.deepEqual(state(e,f.mats,[f.source,f.peer]),saved);
      }
      assert.equal(calls,0);assert.equal(conversions,0);
      for(const id of [stale,0xffffffff])assert.throws(()=>g[API](id,"linear"),/textureId/);
      assert.equal(calls,2);assert.deepEqual(state(e,f.mats,[f.source,f.peer]),saved);
      const data=texture(e,"linear");assert.equal(data,stale+1);
      for(const slot of DATA){
        const m=e.materials.create({[slot]:data});const before=state(e,[...f.mats,m],[f.source,f.peer,data]);
        assert.equal(g[API](data,"linear"),g);
        assert.deepEqual(state(e,[...f.mats,m],[f.source,f.peer,data]),before);
        assert.throws(()=>g[API](data,"srgb"));
        assert.deepEqual(state(e,[...f.mats,m],[f.source,f.peer,data]),before);
        assert.equal(e.materials.get(m)[slot],data);e.materials.update(m,{[slot]:data});
        e.materials.remove(m);
      }
      assert.equal(calls,8);
      assert.equal(g[API](data,"srgb"),g);read(e,data,"srgb");
      for(const slot of DATA)assert.throws(()=>e.materials.create({[slot]:data}),/holds numbers/);
      assert.equal(calls,9);g.remove(data);
      const dead=owner(t,Engine),facade=dead.textures;dead.dispose();
      assert.throws(()=>facade[API](0,"linear"),/disposed/i);assert.equal(calls,9);
      const peer=owner(t,Engine),peerId=texture(peer,"srgb");
      assert.equal(peer.textures[API](peerId,"linear"),peer.textures);read(peer,peerId,"linear");
      assert.equal(calls,10);peer.textures.remove(peerId);
      same(draw(f,"srgb","srgb"),p.all.before);
    }finally{Raw.prototype[RAW]=original;}
    raw[RAW](rid,"linear");
    const expected=Buffer.from(packet);expected.writeUInt32LE(1,8);
    assert.deepEqual(Buffer.from(raw.texture_pixel_snapshot(rid,8)),expected);
    raw[RAW](rid,"linear");assert.deepEqual(Buffer.from(raw.texture_pixel_snapshot(rid,8)),expected);
    assert.throws(()=>raw[RAW](rid,"invalid"));assert.deepEqual(Buffer.from(raw.texture_pixel_snapshot(rid,8)),expected);
    raw[RAW](rid,"srgb");assert.deepEqual(Buffer.from(raw.texture_pixel_snapshot(rid,8)),packet);
    const next=raw.create_texture(2,1,PIXELS.slice(),"srgb","mirror","clamp");assert.equal(next,rid+1);
    raw.remove_texture(rid);assert.throws(()=>raw[RAW](rid,"linear"),/textureId/);raw.remove_texture(next);
    mark({entry,case:"denials",gold:p.value,invalidJs:17,invalidJsRawCalls:0,colorCoercions:0,staleNativeCalls:2,dataSlotDenials:3,unboundLinearNoops:3,postReleaseColorRetag:true,priorAdmissionRetained:true,rawPacketExact:true,noIdConsumption:true,disposedRawCalls:0,unrelatedOwnerHealthy:true});
  });
}

// Self-authored complementary emissive map: base UV0 and opposite UV1.
// Emissive retains an explicit LINEAR/LINEAR level-zero view. A dark, unlit
// environment means an independent authored emissive reference has an analytic
// color and deliberately wrong primary-UV reference has the opposite probes.
const AW=84,AH=64,AE=2,AF=.95,AZ=.25;
const AP=[-.875,-.625,AZ,-.125,-.625,AZ,-.125,.625,AZ,-.875,.625,AZ,.125,-.625,AZ,.875,-.625,AZ,.875,.625,AZ,.125,.625,AZ];
const AI=[0,1,2,0,2,3,4,5,6,4,6,7],AN=Array(8).fill([0,0,1]).flat();
const U0=[...Array(4).fill([.25,.5]).flat(),...Array(4).fill([.75,.5]).flat()];
const U1=[...Array(4).fill([.75,.5]).flat(),...Array(4).fill([.25,.5]).flat()];
const assetSampler={wrapU:"clamp",wrapV:"clamp",filter:"linear"};
const assetCoords=[-.5,.5].map(x=>[Math.floor(AW/2+x*AH/(2*(AE-AZ)*Math.tan(AF/2))),Math.floor(AH/2)]);
function crc32(bytes){let crc=0xffffffff;for(const v of bytes){crc^=v;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}return (crc^0xffffffff)>>>0;}
function chunk(name,body){const size=Buffer.alloc(4),type=Buffer.from(name),crc=Buffer.alloc(4);size.writeUInt32BE(body.length);crc.writeUInt32BE(crc32(Buffer.concat([type,body])));return Buffer.concat([size,type,body,crc]);}
function png(bytes){const header=Buffer.alloc(13);header.writeUInt32BE(2,0);header.writeUInt32BE(1,4);header[8]=8;header[9]=6;
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",header),chunk("IDAT",deflateSync(Buffer.from([0,...bytes]))),chunk("IEND",Buffer.alloc(0))]);}
const uri=(mime,b)=>"data:"+mime+";base64,"+b.toString("base64");
function assetText(){
  const bin=Buffer.alloc(344);let at=0;
  for(const v of [...AP,...AN,...U0,...U1]){bin.writeFloatLE(v,at);at+=4;}
  for(const i of AI){bin.writeUInt16LE(i,at);at+=2;}assert.equal(at,bin.length);
  return JSON.stringify({asset:{version:"2.0"},buffers:[{byteLength:at,uri:uri("application/octet-stream",bin)}],
    bufferViews:[{buffer:0,byteOffset:0,byteLength:96},{buffer:0,byteOffset:96,byteLength:96},{buffer:0,byteOffset:192,byteLength:64},{buffer:0,byteOffset:256,byteLength:64},{buffer:0,byteOffset:320,byteLength:24}],
    accessors:[{bufferView:0,componentType:5126,count:8,type:"VEC3",min:[-.875,-.625,AZ],max:[.875,.625,AZ]},
      {bufferView:1,componentType:5126,count:8,type:"VEC3"},{bufferView:2,componentType:5126,count:8,type:"VEC2"},
      {bufferView:3,componentType:5126,count:8,type:"VEC2"},{bufferView:4,componentType:5123,count:12,type:"SCALAR"}],
    images:[{uri:uri("image/png",png(Uint8Array.from([...BLACK,...BLACK])))},{uri:uri("image/png",png(PIXELS))}],
    samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071},{magFilter:9729,minFilter:9729,wrapS:33071,wrapT:33071}],
    textures:[{source:0,sampler:0},{source:1,sampler:1}],
    materials:[{name:"Painted glow",pbrMetallicRoughness:{baseColorFactor:[0,0,0,1],baseColorTexture:{index:0,texCoord:0},metallicFactor:0,roughnessFactor:1},
      emissiveFactor:[1,1,1],emissiveTexture:{index:1,texCoord:1}}],
    meshes:[{primitives:[{attributes:{POSITION:0,NORMAL:1,TEXCOORD_0:2,TEXCOORD_1:3},indices:4,material:0}]}],
    nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
function assetOwner(t){
  const e=owner(t,Asset,AW,AH,AE,AF);
  e.lights.clearIbl().clearHemisphere().clearFog().setSunShadow(false).clearSun().setAmbient([0,0,0]);
  return e;
}
const assetWant=(space,wrong=false)=>wrong?key(space):[...key(space)].reverse();
const assetDraw=(e,node,space,wrong=false)=>capture(e,[node,node],assetCoords,AW,AH,assetWant(space,wrong));
function assetReference(t,space,wrong=false){
  const e=assetOwner(t),image=texture(e,space,assetSampler);
  const mat=e.materials.create({baseColor:[0,0,0,1],metallic:0,roughness:1,emissive:[1,1,1],emissiveTexture:image});
  const geo=e.geometries.create({positions:AP,indices:AI,normals:AN,uvs:wrong?U0:U1});
  const node=e.scene.addMesh("Literal probe",geo,mat);
  return assetDraw(e,node,space,wrong);
}
function selector(e){
  const b=Buffer.from(e.exportGlb({camera:false}));assert.equal(b.readUInt32LE(0),0x46546c67);
  assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);
  const len=b.readUInt32LE(12);assert.equal(b.readUInt32LE(16),0x4e4f534a);const j=JSON.parse(b.subarray(20,20+len).toString("utf8"));
  const at=20+len;assert.equal(b.readUInt32LE(at+4),0x004e4942);assert.equal(at+8+b.readUInt32LE(at),b.length);
  const n=j.nodes.filter(n=>n.name==="Panel");assert.equal(n.length,1);const p=j.meshes[n[0].mesh].primitives;assert.equal(p.length,1);
  const m=j.materials[p[0].material],v=m.emissiveTexture,base=m.pbrMetallicRoughness.baseColorTexture;
  assert.equal(v.texCoord,1);assert.equal(base.texCoord??0,0);
  const sampler=j.samplers[j.textures[v.index].sampler];
  assert.deepEqual({magFilter:sampler.magFilter,minFilter:sampler.minFilter,wrapS:sampler.wrapS,wrapT:sampler.wrapT},{magFilter:9729,minFilter:9729,wrapS:33071,wrapT:33071});
}
async function imported(t){
  const e=assetOwner(t),model=await e.models.loadGltf(assetText(),()=>{throw Error("unexpected external dependency");},{lights:false});
  assert.deepEqual(model.warnings,[]);const node=model.find("Panel"),mat=model.material("Painted glow");
  assert.ok(Number.isInteger(node)&&Number.isInteger(mat));assert.deepEqual(e.scene.getMaterials(node),[mat]);
  const m=e.materials.get(mat),id=m.emissiveTexture,base=m.texture,geo=e.scene.getGeometries(node)[0];
  assert.ok(Number.isInteger(id)&&Number.isInteger(base)&&Number.isInteger(geo));assert.notEqual(id,base);
  read(e,id,"srgb",assetSampler,true);selector(e);
  const before=assetDraw(e,node,"srgb"),linear=assetReference(t,"linear"),wrong=assetReference(t,"linear",true);
  same(before,assetReference(t,"srgb"));assert.notDeepEqual(before.rgba,linear.rgba);assert.notDeepEqual(linear.rgba,wrong.rgba);
  return {e,model,node,mat,id,base,geo,before,linear,wrong,gold:{before:summary(before),linear:summary(linear),wrong:summary(wrong)}};
}
test(ENTRY+": R68 existing imported complementary emissive sampler reference",async t=>{
  const f=await imported(t),g=f.e.textures,s=read(f.e,f.id,"srgb",assetSampler,true);
  const copy=g.clone(f.id);read(f.e,copy,"srgb",assetSampler,true);g.remove(copy);
  const thin=texture(f.e,"srgb",assetSampler);read(f.e,thin,"srgb",assetSampler,false);g.remove(thin);
  assert.deepEqual(s.data,PIXELS);same(assetDraw(f.e,f.node,"srgb"),f.before);selector(f.e);
  mark({entry:ENTRY,case:"imported-control",gold:f.gold,complementarySelector:true,explicitLevelZero:true,legacyCloneHealthy:true,ordinaryRecreationLosesExplicitLevelZero:true,bakedReferencesExact:true});
});
test(ENTRY+": R68 imported emissive retag preserves sampler selector and live owner",async t=>{
  const f=await imported(t),{e}=f,g=e.textures;
  requireRetag(e,AssetRaw,ENTRY,"imported",f.id,[f.mat],[f.id,f.base],f.before,()=>assetDraw(e,f.node,"srgb"),{gold:f.gold});
  const hold=read(e,f.id,"srgb",assetSampler,true),copy=g.clone(f.id),mat=e.materials.clone(f.mat);
  e.materials.update(mat,{emissiveTexture:copy});
  const old=e.materials.get(f.mat),peer=e.materials.get(mat);
  assert.equal(g[API](f.id,"linear"),g);read(e,f.id,"linear",assetSampler,true);read(e,copy,"srgb",assetSampler,true);
  assert.deepEqual(e.materials.get(f.mat),old);assert.deepEqual(e.materials.get(mat),peer);
  same(assetDraw(e,f.node,"linear"),f.linear);selector(e);assert.deepEqual(hold.data,PIXELS);
  e.scene.setMaterial(f.node,mat);same(assetDraw(e,f.node,"srgb"),f.before);selector(e);
  assert.equal(g[API](copy,"linear"),g);same(assetDraw(e,f.node,"linear"),f.linear);selector(e);
  f.model.remove();assert.throws(()=>e.materials.get(f.mat),/materialId/);assert.throws(()=>e.geometries.info(f.geo),/geometryId/);
  assert.throws(()=>g.size(f.id),/textureId/);assert.deepEqual(e.scene.ids(),[]);
  read(e,copy,"linear",assetSampler,true);assert.throws(()=>g.remove(copy),/material/);
  const mesh=e.geometries.create({positions:AP,indices:AI,normals:AN,uvs:U0,uvs1:U1});
  const node=e.scene.addMesh("Panel",mesh,mat);same(assetDraw(e,node,"linear"),f.linear);selector(e);
  e.scene.remove(node);e.geometries.remove(mesh);e.materials.remove(mat);g.remove(copy);g.remove(f.base);
  assert.deepEqual(hold.data,PIXELS);
  mark({entry:ENTRY,case:"imported",gold:f.gold,hiddenComplementarySelector:true,explicitLevelZeroPreserved:true,sourcePixelsExact:true,noAutomaticRebind:true,peerIsolated:true,modelRetiredOriginal:true,retainedCloneLifetime:true,fullReferenceExact:true});
});
