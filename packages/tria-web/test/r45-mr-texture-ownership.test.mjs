// R45 supplemental SDK/actual raw ownership witness. Self-authored 2x1 images
// and triangles, independent factor-only MR reference. No browser GPU draw.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { deflateSync } from "node:zlib";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "../src/index.ts";
import { initTriaSync as initAssets, TriaEngine as Engine } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as Raw } from "../wasm/tria_wasm_gpu.js";

before(()=>{
  initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
  initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
});
const WIDTH=81,HEIGHT=63,FOV=.95,EYE=2,Z=.25;
const POS=[-.875,-.625,Z,-.125,-.625,Z,-.125,.625,Z,-.875,.625,Z,
  .125,-.625,Z,.875,-.625,Z,.875,.625,Z,.125,.625,Z];
const IND=[0,1,2,0,2,3,4,5,6,4,6,7], NORMAL=Array(8).fill([0,0,1]).flat();
const PRIMARY=[...Array(4).fill([.25,.25]).flat(),...Array(4).fill([.75,.75]).flat()];
const OTHER=[...Array(4).fill([.75,.75]).flat(),...Array(4).fill([.25,.25]).flat()];
const BASE=Uint8Array.from([230,80,70,255,70,180,230,255]);
const ORM=Uint8Array.from([64,64,0,255,192,204,255,255]);
const UPDATED=Uint8Array.from([...ORM.subarray(4),...ORM.subarray(0,4)]);
const FACTOR=[.8,.9,1,1], METAL=.75,ROUGH=.8;
const OPTIONS={wrapU:"clamp",wrapV:"clamp",filter:"nearest"};
const LINEAR={...OPTIONS,colorSpace:"linear"}, BLACK=[0,0,0,255];
const SHA=x=>createHash("sha256").update(x).digest("hex");
const names="texture,metallicRoughnessTexture,occlusionTexture,metallic,roughness";
const prior={label:"primary",primary:0,mrOther:false,aoOther:false,route:"JSON"};
const alias={label:"alias",primary:0,mrOther:true,aoOther:true,route:"JSON"};
const split={label:"split",primary:1,mrOther:true,aoOther:false,route:"GLB"};

// Tiny PNG encoder solely for these synthetic 2x1 opaque RGBA fixtures.
function crc32(bytes) {
  let crc=0xffffffff;
  for(const v of bytes){
    crc^=v;
    for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);
  }
  return (crc^0xffffffff)>>>0;
}
function chunk(name,body) {
  const size=Buffer.alloc(4),type=Buffer.from(name),crc=Buffer.alloc(4);
  size.writeUInt32BE(body.length);crc.writeUInt32BE(crc32(Buffer.concat([type,body])));
  return Buffer.concat([size,type,body,crc]);
}
function png(rgba) {
  assert.equal(rgba.length,8);
  const ihdr=Buffer.alloc(13);ihdr.writeUInt32BE(2,0);ihdr.writeUInt32BE(1,4);ihdr[8]=8;ihdr[9]=6;
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",ihdr),
    chunk("IDAT",deflateSync(Buffer.from([0,...rgba]))),chunk("IEND",Buffer.alloc(0))]);
}
function dataUri(mime,body){return `data:${mime};base64,${body.toString("base64")}`;}
function document(spec) {
  const uv=[PRIMARY,OTHER];if(spec.primary===1)uv.reverse();
  const binary=Buffer.alloc(24*4+24*4+16*4+16*4+12*2);
  let at=0;
  for(const n of [...POS,...NORMAL,...uv[0],...uv[1]]){binary.writeFloatLE(n,at);at+=4;}
  for(const n of IND){binary.writeUInt16LE(n,at);at+=2;}
  assert.equal(at,binary.length);
  const tex=(index,other)=>({index,texCoord:other?1-spec.primary:spec.primary});
  return JSON.stringify({asset:{version:"2.0"},buffers:[{byteLength:binary.length,
    uri:dataUri("application/octet-stream",binary)}],
    bufferViews:[{buffer:0,byteOffset:0,byteLength:96},{buffer:0,byteOffset:96,byteLength:96},
      {buffer:0,byteOffset:192,byteLength:64},{buffer:0,byteOffset:256,byteLength:64},
      {buffer:0,byteOffset:320,byteLength:24}],
    accessors:[{bufferView:0,componentType:5126,count:8,type:"VEC3",min:[-.875,-.625,Z],max:[.875,.625,Z]},
      {bufferView:1,componentType:5126,count:8,type:"VEC3"},
      {bufferView:2,componentType:5126,count:8,type:"VEC2"},{bufferView:3,componentType:5126,count:8,type:"VEC2"},
      {bufferView:4,componentType:5123,count:12,type:"SCALAR"}],
    images:[{uri:dataUri("image/png",png(BASE))},{uri:dataUri("image/png",png(ORM))}],
    samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],
    textures:[{source:0,sampler:0},{source:1,sampler:0}],
    materials:[{name:"PackedMR",pbrMetallicRoughness:{baseColorFactor:FACTOR,metallicFactor:METAL,roughnessFactor:ROUGH,
      baseColorTexture:tex(0,false),metallicRoughnessTexture:tex(1,spec.mrOther)},
      occlusionTexture:{...tex(1,spec.aoOther),strength:.5}}],
    meshes:[{primitives:[{attributes:{POSITION:0,NORMAL:1,TEXCOORD_0:2,TEXCOORD_1:3},indices:4,material:0}]}],
    nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
function glb(json) {
  const body=Buffer.from(json),length=Math.ceil(body.length/4)*4,bytes=Buffer.alloc(20+length,0x20);
  bytes.write("glTF",0,"ascii");bytes.writeUInt32LE(2,4);bytes.writeUInt32LE(bytes.length,8);
  bytes.writeUInt32LE(length,12);bytes.write("JSON",16,"ascii");body.copy(bytes,20);return bytes;
}
function setup(EngineType,t) {
  const e=new EngineType(WIDTH,HEIGHT);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  e.lights.clearIbl().clearHemisphere().clearFog().setSunShadow(false)
    .setAmbient([.18,.18,.18]).setSun([.2,.15,1],[.8,.8,.8]);
  return e;
}
// Independent analytic fronto-parallel camera projection.
function point(x,y=0){
  const half=(EYE-Z)*Math.tan(FOV/2);
  return [Math.floor(WIDTH/2+x/(half*WIDTH/HEIGHT)*WIDTH/2),Math.floor(HEIGHT/2-y/half*HEIGHT/2)];
}
const probes=[point(-.5),point(.5)];
function rgba(e) {
  const bytes=Buffer.from(e.renderCpu());
  assert.equal(bytes.length,WIDTH*HEIGHT*4);
  assert.deepEqual([...bytes.subarray(0,4)],BLACK);
  return bytes;
}
function pixel(bytes,[x,y]){return [...bytes.subarray((y*WIDTH+x)*4,(y*WIDTH+x+1)*4)];}
function diff(a,b){
  assert.equal(a.length,b.length);let pixels=0;
  for(let i=0;i<a.length;i+=4)pixels+=Number(a[i]!==b[i]||a[i+1]!==b[i+1]||a[i+2]!==b[i+2]||a[i+3]!==b[i+3]);
  return pixels;
}
function footprint(bytes) {
  let count=0;
  for(let i=0;i<bytes.length;i+=4){
    assert.equal(bytes[i+3],255);
    count+=Number(bytes[i]!==0||bytes[i+1]!==0||bytes[i+2]!==0);
  }
  assert.ok(count>500&&count<WIDTH*HEIGHT);return count;
}
const col=(q,other)=>other?1-q:q;
const texel=(data,i)=>data.slice(4*i,4*i+4);
const f32mul=(a,b)=>Math.fround(Math.fround(a)*Math.fround(b));

// Independent reference does NOT use imported MR or secondary UV metadata:
// direct texel selection and factor multiplication, ordinary one-pixel AO.
function reference(t,spec,{keep=true,mrData=ORM,aoData=ORM}={}) {
  const e=setup(Engine,t);
  const base=e.textures.create({width:2,height:1,data:BASE},OPTIONS);
  const nodes=[];
  for(let q=0;q<2;q++){
    const mr=texel(mrData,col(q,spec.mrOther));
    const ao=e.textures.create({width:1,height:1,data:texel(aoData,col(q,spec.aoOther))},LINEAR);
    const g=e.geometries.create({positions:POS.slice(12*q,12*q+12),indices:[0,1,2,0,2,3],
      normals:NORMAL.slice(12*q,12*q+12),uvs:PRIMARY.slice(8*q,8*q+8)});
    const m=e.materials.create({baseColor:FACTOR,texture:base,roughness:keep?f32mul(ROUGH,mr[1]/255):ROUGH,
      metallic:keep?f32mul(METAL,mr[2]/255):0,occlusionTexture:ao,occlusionStrength:.5});
    nodes.push(e.scene.addMesh("baked "+q,g,m));
  }
  for(let q=0;q<2;q++)assert.equal(e.pickPixel(...probes[q])?.nodeId,nodes[q]);
  const image=rgba(e);footprint(image);return image;
}
function rawModel(t,spec,json) {
  const raw=new Raw(WIDTH,HEIGHT);t.after(()=>raw.free());
  const model=spec.route==="GLB"?raw.load_glb(glb(json),"Raw MR",false):
    raw.load_gltf(json,new Map(),"Raw MR",false);
  assert.deepEqual(raw.model_material_names(model),["PackedMR"]);
  const [material]=raw.model_materials(model);assert.equal(raw.model_materials(model).length,1);
  assert.equal(raw.node_children(raw.model_root(model)).length,1);
  const values=[...raw.material_values(material,names)];
  assert.ok(Number.isInteger(values[0])&&values[0]>=0&&Number.isInteger(values[2])&&values[2]>=0);
  assert.deepEqual([...raw.texture_size(values[0])],[2,1]);assert.deepEqual([...raw.texture_size(values[2])],[2,1]);
  return {raw,model,material,values,warnings:raw.model_warnings(model)};
}
async function importModel(t,spec) {
  const json=document(spec),e=setup(Engine,t);
  const model=spec.route==="GLB"?e.models.loadGlb(glb(json),{name:"MR witness",lights:false}):
    await e.models.loadGltf(json,uri=>{throw Error("unexpected dependency "+uri);},{name:"MR witness",lights:false});
  const material=model.material("PackedMR"),node=model.find("Panel");
  assert.ok(Number.isInteger(material)&&Number.isInteger(node));
  assert.deepEqual(e.scene.getMaterials(node),[material]);
  const [geometry]=e.scene.getGeometries(node);
  assert.equal(e.scene.getGeometries(node).length,1);
  assert.equal(e.geometries.info(geometry).vertices,8);
  assert.equal(e.geometries.info(geometry).indices,12);
  assert.deepEqual(e.scene.children(model.root),[node]);
  for(const xy of probes)assert.equal(e.pickPixel(...xy)?.nodeId,node);
  const values=e.materials.get(material);
  for(const id of [values.texture,values.occlusionTexture]){
    assert.ok(Number.isInteger(id));assert.deepEqual(e.textures.size(id),[2,1]);
  }
  const image=rgba(e),covered=footprint(image);
  const direct=rawModel(t,spec,json);
  assert.deepEqual(direct.warnings,model.warnings);
  assert.equal(direct.values[3],values.metallic);assert.equal(direct.values[4],values.roughness);
  return {e,model,material,node,geometry,values,image,covered,raw:direct.raw,
    rawModel:direct.model,rawMaterial:direct.material};
}
test("R45 MR ownership: prior base entry feature gate and actual CPU control",t=>{
  const e=setup(BaseEngine,t);
  assert.equal(e.models,undefined);assert.equal(typeof BaseRaw.prototype.load_gltf,"undefined");
  const material=e.materials.create({baseColor:[1,0,0,1],unlit:true});
  e.scene.addMesh("base CPU",e.geometries.create({positions:POS.slice(0,12),indices:[0,1,2,0,2,3]}),material);
  assert.deepEqual(pixel(rgba(e),probes[0]),[255,0,0,255]);
});
test("R45 MR ownership: prior primary ORM view alias, raw IDs and independent CPU factors",async t=>{
  const f=await importModel(t,prior);
  const rawValues=[...f.raw.material_values(f.rawMaterial,names)];
  assert.equal(f.values.metallicRoughnessTexture,f.values.occlusionTexture);
  assert.ok(Number.isInteger(f.values.metallicRoughnessTexture));
  assert.equal(rawValues[1],rawValues[2]);assert.ok(rawValues[1]>=0);
  assert.equal(f.values.metallic,METAL);assert.equal(f.values.roughness,Math.fround(ROUGH));
  assert.deepEqual(f.model.warnings,[]);
  assert.deepEqual(f.image,reference(t,prior));
  console.log(`R45_MR_PRIMARY_CONTROL ${SHA(f.image)} ${f.covered}`);
});

function requireComplement(f,spec,t) {
  const mr=f.values.metallicRoughnessTexture,ao=f.values.occlusionTexture;
  const valuesRaw=[...f.raw.material_values(f.rawMaterial,names)];
  const want=reference(t,spec),old=reference(t,spec,{keep:false});
  const effect=diff(want,old),desiredDiff=diff(f.image,want),oldDiff=diff(f.image,old);
  assert.ok(effect>100,"independent MR factors must materially change the rendered output");
  const available=Number.isInteger(mr)&&mr>=0&&valuesRaw[1]>=0;
  if(!available){
    assert.equal(mr,null);assert.equal(valuesRaw[1],-1);assert.equal(f.values.metallic,0);
    assert.equal(f.model.warnings.length,1);assert.match(f.model.warnings[0],/metallic-roughness texture is ignored/);
    assert.equal(oldDiff,0);assert.equal(desiredDiff,effect);
  } else {
    assert.equal(f.values.metallic,METAL);assert.equal(f.values.roughness,Math.fround(ROUGH));
    assert.deepEqual(f.model.warnings,[]);assert.equal(desiredDiff,0);assert.equal(oldDiff,effect);
    assert.equal(mr===ao,spec.aoOther);assert.equal(valuesRaw[1]===valuesRaw[2],spec.aoOther);
  }
  console.log(`R45_MR_OWNERSHIP ${spec.label} ${available} ${mr===null?"null":"id"} ${valuesRaw[1]<0?"missing":"id"} ${oldDiff} ${desiredDiff} ${effect} ${SHA(f.image)} ${SHA(old)} ${SHA(want)}`);
  assert.equal(available,true,"R45 complementary MR texture must be available through public and raw material IDs");
  return mr;
}
test("R45 MR ownership: complementary same-selector ORM shares one ID and retires by surviving users",async t=>{
  const f=await importModel(t,alias),id=requireComplement(f,alias,t);
  const {e,raw,model}=f;
  const rawId=raw.material_values(f.rawMaterial,names)[1];
  assert.equal(id,f.values.occlusionTexture);
  assert.throws(()=>e.textures.remove(id),/1 material/);
  e.textures.update(id,{width:2,height:1,data:UPDATED});
  raw.update_texture(rawId,2,1,UPDATED);
  assert.deepEqual([...raw.material_values(f.rawMaterial,names)].slice(1,3),[rawId,rawId]);
  assert.throws(()=>raw.remove_texture(rawId),/1 material/);
  const values=e.materials.get(f.material);assert.equal(values.metallicRoughnessTexture,id);assert.equal(values.occlusionTexture,id);
  const after=rgba(e);
  assert.deepEqual(after,reference(t,alias,{mrData:UPDATED,aoData:UPDATED}));
  assert.ok(diff(after,f.image)>100);
  // A material is a texture user even while not attached to a node.
  const external=e.materials.create({metallicRoughnessTexture:id});
  const rawExternal=raw.set_material(undefined,"metallicRoughnessTexture",Float64Array.of(rawId));
  assert.throws(()=>e.textures.remove(id),/2 material/);
  assert.throws(()=>raw.remove_texture(rawId),/2 material/);
  model.remove();
  raw.remove_node(raw.model_root(f.rawModel));
  assert.deepEqual([...raw.texture_size(rawId)],[2,1]);
  assert.deepEqual([...raw.material_values(rawExternal,"metallicRoughnessTexture")],[rawId]);
  assert.throws(()=>raw.remove_texture(rawId),/1 material/);
  assert.deepEqual(e.scene.ids(),[]);assert.deepEqual(e.textures.size(id),[2,1]);
  assert.equal(e.materials.get(external).metallicRoughnessTexture,id);
  assert.throws(()=>e.textures.size(f.values.texture),/textureId/);
  assert.throws(()=>e.textures.remove(id),/1 material/);
  e.materials.update(external,{metallicRoughnessTexture:null});
  e.textures.remove(id);e.materials.remove(external);
  raw.set_material(rawExternal,"metallicRoughnessTexture",Float64Array.of(-1));
  raw.remove_texture(rawId);raw.remove_material(rawExternal);
  assert.throws(()=>e.textures.size(id),/textureId/);
  assert.throws(()=>raw.texture_size(rawId),/textureId/);
});
test("R45 MR ownership: complementary split ORM update preserves peer and hidden-source geometry guard",async t=>{
  const f=await importModel(t,split),id=requireComplement(f,split,t);
  const {e,raw}=f,ao=f.values.occlusionTexture;
  const rawValues=[...raw.material_values(f.rawMaterial,names)];
  assert.notEqual(id,ao);assert.notEqual(rawValues[1],rawValues[2]);
  e.textures.update(id,{width:2,height:1,data:UPDATED});
  raw.update_texture(rawValues[1],2,1,UPDATED);
  assert.deepEqual([...raw.material_values(f.rawMaterial,names)].slice(1,3),rawValues.slice(1,3));
  assert.deepEqual(e.textures.size(ao),[2,1]);
  const want=reference(t,split,{mrData:UPDATED,aoData:ORM}),after=rgba(e);
  assert.deepEqual(after,want);assert.ok(diff(after,f.image)>100);
  // With primary UV1 the native importer keeps hidden authored UV0. Same
  // cardinality app edits preserve it; the next cardinality change cannot.
  e.geometries.update(f.geometry,{positions:POS});
  assert.deepEqual(rgba(e),want);
  const info=e.geometries.info(f.geometry),material=e.materials.get(f.material),nodes=e.scene.ids();
  const frame=e.telemetry().frame_count;
  const change={positions:POS.slice(0,9),indices:[0,1,2],normals:NORMAL.slice(0,9),
    uvs:PRIMARY.slice(0,6),uvs1:PRIMARY.slice(0,6)};
  assert.throws(()=>e.geometries.update(f.geometry,change),/secondary_uv/);
  assert.deepEqual(e.geometries.info(f.geometry),info);assert.deepEqual(e.materials.get(f.material),material);
  assert.deepEqual(e.scene.ids(),nodes);assert.equal(e.telemetry().frame_count,frame);
  assert.deepEqual(rgba(e),want);
  e.materials.update(f.material,{metallicRoughnessTexture:null});
  e.geometries.update(f.geometry,change);
  assert.equal(e.geometries.info(f.geometry).vertices,3);
  assert.equal(e.pickPixel(...probes[1]),null);
  assert.equal(e.materials.get(f.material).occlusionTexture,ao);
  f.model.remove();
  for(const texture of [f.values.texture,id,ao])assert.throws(()=>e.textures.size(texture),/textureId/);
});
