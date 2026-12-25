// R46 additive sampler editing. Existing CPU pixels and independent fresh
// textures are the controls. Neither entry's renderCpu proves a GPU draw.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "../src/index.ts";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

before(() => {
  initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
});
const WIDTH=96, HEIGHT=80, FOV=.9, EYE=4;
const R=[255,0,0,255], B=[0,0,255,255], G=[0,255,0,255], W=[255,255,255,255];
const BLACK=[0,0,0,255], MIX=[218,0,149,255];
const PIXELS=Uint8Array.from([...R,...B,...G,...W]);
const DEFAULT={wrapU:"repeat",wrapV:"repeat",filter:"nearest"};
const MODES={
  repeat:{u:[R,R],v:[R,R]},
  mirror:{u:[B,R],v:[G,R]},
  clamp:{u:[B,B],v:[G,G]},
};
const sha=raw=>createHash("sha256").update(raw).digest("hex");
const quad=[-.3,-.3,0,.3,-.3,0,.3,.3,0,-.3,.3,0];
const probeDefs=[
  {position:[-1.5,.45,0],uv:[1.25,.25],slot:0},
  {position:[-.75,.45,0],uv:[2.25,.25],slot:0},
  {position:[0,.45,0],uv:[.25,1.25],slot:1},
  {position:[.75,.45,0],uv:[.25,2.25],slot:1},
  {position:[1.5,.45,0],uv:[.4,.25],slot:1},
  {position:[0,-.45,0],uv:[.4,.25],slot:2},
];
function engine(Engine,t) {
  const e=new Engine(WIDTH,HEIGHT);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  return e;
}
function fixture(Engine,t,sampling=DEFAULT) {
  const e=engine(Engine,t);
  const texture=e.textures.create({width:2,height:2,data:PIXELS},sampling);
  const peer=e.textures.create({width:2,height:2,data:PIXELS},DEFAULT);
  const materials=[texture,texture,peer].map(id=>e.materials.create({unlit:true,texture:id}));
  const probes=probeDefs.map(({position,uv,slot},i)=>{
    const geometry=e.geometries.create({positions:quad,indices:[0,1,2,0,2,3],uvs:Array(4).fill(uv).flat()});
    return {node:e.scene.addMesh("probe "+i,geometry,materials[slot],{position}),geometry,position};
  });
  return {e,texture,peer,materials,probes};
}
// Analytic fronto-parallel projection, independent of SDK camera projection.
function point(position) {
  const half=EYE*Math.tan(FOV/2);
  return [Math.floor(WIDTH/2+position[0]/(half*WIDTH/HEIGHT)*WIDTH/2),
    Math.floor(HEIGHT/2-position[1]/half*HEIGHT/2)];
}
const pixel=(rgba,[x,y])=>[...rgba.subarray((y*WIDTH+x)*4,(y*WIDTH+x+1)*4)];
function expected(sampling) {
  const u=MODES[sampling.wrapU].u,v=MODES[sampling.wrapV].v;
  return [...u,...v,sampling.filter==="nearest"?R:MIX,R];
}
function draw(f) {
  for(const probe of f.probes)assert.equal(f.e.pickPixel(...point(probe.position))?.nodeId,probe.node);
  const bytes=Buffer.from(f.e.renderCpu());
  assert.equal(bytes.length,WIDTH*HEIGHT*4);
  assert.deepEqual(pixel(bytes,[0,0]),BLACK);
  return bytes;
}
function checkPixels(f,rgba,wanted) {
  const actual=f.probes.map(p=>pixel(rgba,point(p.position)));
  for(let i=0;i<wanted.length;i++){
    if(wanted[i]===MIX)assert.ok(actual[i].every((x,k)=>Math.abs(x-MIX[k])<=(k===0||k===2?2:0)),JSON.stringify(actual[i]));
    else assert.deepEqual(actual[i],wanted[i],`probe ${i}`);
  }
  return actual;
}
function ids(f) {
  assert.deepEqual(f.e.scene.ids(),f.probes.map(p=>p.node));
  assert.deepEqual(f.e.textures.size(f.texture),[2,2]);
  assert.deepEqual(f.e.textures.size(f.peer),[2,2]);
  assert.deepEqual(f.materials.map(id=>f.e.materials.get(id).texture),[f.texture,f.texture,f.peer]);
  assert.deepEqual(f.probes.map(p=>f.e.scene.getGeometries(p.node)),f.probes.map(p=>[p.geometry]));
}
function control(f) {
  ids(f);
  const bytes=draw(f);checkPixels(f,bytes,expected(DEFAULT));
  assert.ok(bytes.some((x,i)=>i%4===0&&x===255));
  return bytes;
}
function requireSetter(f,Raw) {
  assert.deepEqual([typeof f.e.textures.setSampling,typeof Raw.prototype.set_texture_sampling],
    ["function","function"],"R46 public and raw texture sampling setters are required");
}
function compare(f,ref,sampling) {
  ids(f);const bytes=draw(f),reference=draw(ref);
  assert.deepEqual(bytes,reference,"edited sampler must reproduce an independently created texture scene");
  // Outside-range probes are a discrete nearest oracle. Linear texture
  // fixture uses fresh-reference equivalence there and an analytic mix at .4.
  if(sampling.filter==="nearest")checkPixels(f,bytes,expected(sampling));
  else {
    const actual=f.probes.map(p=>pixel(bytes,point(p.position)));
    assert.ok(actual[4].every((x,k)=>Math.abs(x-MIX[k])<=(k===0||k===2?2:0)),JSON.stringify(actual[4]));
    assert.deepEqual(actual[5],R,"independent peer keeps its initial sampler");
  }
  return bytes;
}
const state=f=>({scene:f.e.exportSceneJson(),telemetry:f.e.telemetry(),ids:f.e.scene.ids(),
  materials:f.materials.map(id=>f.e.materials.get(id)),size:f.e.textures.size(f.texture)});

for(const [label,Engine,Raw] of [["CPU",BaseEngine,BaseRaw],["GPU-capable CPU",AssetEngine,AssetRaw]]) {
  test(`${label}: R46 prior actual nearest, linear and independent wrap-pair controls`,t=>{
    const f=fixture(Engine,t),before=control(f);
    const images=[sha(before)];
    for(const [wrapU,wrapV] of [["mirror","clamp"],["clamp","mirror"]]){
      const spec={...DEFAULT,wrapU,wrapV},other=fixture(Engine,t,spec),img=draw(other);
      checkPixels(other,img,expected(spec));images.push(sha(img));
    }
    const spec={...DEFAULT,filter:"linear"},linear=fixture(Engine,t,spec),img=draw(linear);
    const actual=linear.probes.map(p=>pixel(img,point(p.position)));
    assert.ok(actual[4].every((x,k)=>Math.abs(x-MIX[k])<=(k===0||k===2?2:0)),JSON.stringify(actual[4]));
    assert.deepEqual(actual[5],R);
    images.push(sha(img));assert.equal(new Set(images).size,4);
    console.log(`R46_SAMPLER_CONTROL ${label} ${typeof f.e.textures.setSampling} ${typeof Raw.prototype.set_texture_sampling} ${images.join(" ")}`);
  });
  test(`${label}: R46 sampling edits keep shared IDs and independently change both wrap axes`,t=>{
    const f=fixture(Engine,t),before=control(f);
    requireSetter(f,Raw);
    let last;
    for(const [wrapU,wrapV] of [["mirror","clamp"],["clamp","mirror"],["repeat","repeat"]]){
      const spec={...DEFAULT,wrapU,wrapV},ref=fixture(Engine,t,spec);
      const frame=f.e.telemetry().frame_count;
      assert.equal(f.e.textures.setSampling(f.texture,{wrapU,wrapV}),f.e.textures);
      assert.equal(f.e.telemetry().frame_count,frame,"setter must not draw");
      const rgba=compare(f,ref,spec);
      assert.notDeepEqual(rgba,last??before);last=rgba;
    }
    assert.deepEqual(last,before,"returning to original sampler reproduces all pixels");
    assert.throws(()=>f.e.textures.remove(f.texture),/2 material/);
    for(const id of f.materials.slice(0,2))f.e.materials.update(id,{texture:null});
    f.e.textures.remove(f.texture);
    assert.throws(()=>f.e.textures.setSampling(f.texture,{}),/texture/i);
    assert.deepEqual(f.e.textures.size(f.peer),[2,2]);
  });
  test(`${label}: R46 filter edits match independent texture and persist through pixel updates`,t=>{
    const f=fixture(Engine,t),before=control(f);
    requireSetter(f,Raw);
    const spec={...DEFAULT,filter:"linear",wrapU:"mirror",wrapV:"clamp"},ref=fixture(Engine,t,spec);
    assert.equal(f.e.textures.setSampling(f.texture,spec),f.e.textures);
    const linear=compare(f,ref,spec);assert.notDeepEqual(linear,before);
    // New pixels use the edited filter and wrapping, not defaults.
    for(const item of [f,ref])item.e.textures.update(item.texture,{width:2,height:2,data:Uint8Array.from([...B,...R,...W,...G])});
    ids(f);const after=draw(f);assert.deepEqual(after,draw(ref));
    const actual=pixel(after,point(f.probes[4].position));assert.ok(actual[0]>140&&actual[0]<158&&actual[2]>210&&actual[2]<226);
    assert.deepEqual(pixel(after,point(f.probes[5].position)),R);
    f.e.textures.setSampling(f.texture,{filter:"nearest"});
    checkPixels(f,draw(f),[R,B,W,W,B,R]);
  });
  test(`${label}: R46 rejected, omitted and identical sampling edits preserve live pixels and owner`,t=>{
    const f=fixture(Engine,t),before=control(f),other=fixture(Engine,t),peer=control(other);
    requireSetter(f,Raw);
    const snapshot=state(f);
    for(const [input,diagnostic] of [
      [{wrapU:"mirror",filter:"bad"},/filter/],
      [{wrapU:"clamp",wrapV:"bad"},/wrapV/],
      [{filter:null},/filter/],
      [{wrapU:null},/wrapU/],
      [{colorSpace:"linear"},/colorSpace/],
      [{wrapS:"clamp"},/wrapS/],
    ]){
      assert.throws(()=>f.e.textures.setSampling(f.texture,input),diagnostic);
      assert.deepEqual(state(f),snapshot);
    }
    for(const bad of [-1,NaN,.5,0x100000000,"0",99999]){
      assert.throws(()=>f.e.textures.setSampling(bad,{filter:"linear"}),/texture|expected an id/i);
      assert.deepEqual(state(f),snapshot);
    }
    for(const input of [{},{filter:undefined},{wrapU:"repeat",wrapV:"repeat",filter:"nearest"}]){
      assert.equal(f.e.textures.setSampling(f.texture,input),f.e.textures);
      assert.deepEqual(state(f),snapshot);
    }
    assert.deepEqual(draw(f),before);
    // No actual freed native pointer invocation: intercept the new raw seam.
    const retained=f.e.textures;f.e.dispose();
    const nested=fixture(Engine,t);control(nested);
    const method=Raw.prototype.set_texture_sampling;let calls=0;
    try{
      Raw.prototype.set_texture_sampling=()=>{calls++;throw Error("guard fixture blocked stale raw sampling call");};
      assert.throws(()=>retained.setSampling(f.texture,{filter:"linear"}),/disposed/);
      assert.equal(calls,0);
      // A legal structural options getter can synchronously retire this
      // owner during validation. Recheck before entering raw WASM.
      const options={get filter(){nested.e.dispose();return "linear";}};
      assert.throws(()=>nested.e.textures.setSampling(nested.texture,options),/disposed/);
      assert.equal(calls,0);
    }finally{Raw.prototype.set_texture_sampling=method;}
    assert.deepEqual(draw(other),peer);
  });
}

// Small self-authored model, same immutable PNG and distinct imported sampler
// views as our R35 exact nearest fixture. No network or original pixel access.
const ASSET_PNG="iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAEUlEQVR4nGP4z8AAQv8ZYAwAQ84H+VjtZqAAAAAASUVORK5CYII=";
function importedJson() {
  const values=[-.5,-.5,0,.5,-.5,0,0,.5,0,...Array(3).fill([0,0,1]).flat(),...Array(3).fill([.4,.25]).flat()];
  const bytes=Buffer.alloc(values.length*4);values.forEach((v,i)=>bytes.writeFloatLE(v,i*4));
  const material=(name,index)=>({name,pbrMetallicRoughness:{baseColorTexture:{index}},extensions:{KHR_materials_unlit:{}}});
  const mesh=material=>({primitives:[{attributes:{POSITION:0,NORMAL:1,TEXCOORD_0:2},material}]});
  return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
    buffers:[{byteLength:bytes.length,uri:"data:application/octet-stream;base64,"+bytes.toString("base64")}],
    bufferViews:[{buffer:0,byteOffset:0,byteLength:36},{buffer:0,byteOffset:36,byteLength:36},{buffer:0,byteOffset:72,byteLength:24}],
    accessors:[{bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-.5,-.5,0],max:[.5,.5,0]},
      {bufferView:1,componentType:5126,count:3,type:"VEC3"},{bufferView:2,componentType:5126,count:3,type:"VEC2"}],
    images:[{uri:"data:image/png;base64,"+ASSET_PNG}],
    samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071},{magFilter:9729,minFilter:9987,wrapS:33071,wrapT:33071}],
    textures:[{source:0,sampler:0},{source:0,sampler:1}],
    materials:[material("Nearest",0),material("Linear",1)],meshes:[mesh(0),mesh(1)],
    nodes:[{name:"Nearest",mesh:0,translation:[-1,0,0]},{name:"Linear",mesh:1,translation:[1,0,0]}],scenes:[{nodes:[0,1]}],scene:0});
}
async function assetFixture(t) {
  const e=engine(AssetEngine,t),model=await e.models.loadGltf(importedJson(),uri=>{throw Error("unexpected dependency "+uri);});
  const mats=[model.material("Nearest"),model.material("Linear")];
  assert.ok(mats.every(Number.isInteger)&&mats[0]!==mats[1]);
  const textures=mats.map(id=>e.materials.get(id).texture);
  assert.ok(textures.every(Number.isInteger)&&textures[0]!==textures[1]);
  const nodes=[model.find("Nearest"),model.find("Linear")];
  assert.ok(nodes.every(Number.isInteger)&&nodes[0]!==nodes[1]);
  const probes=[point([-1,0,0]),point([1,0,0])];
  for(let i=0;i<2;i++)assert.equal(e.pickPixel(...probes[i])?.nodeId,nodes[i]);
  const draw=()=>Buffer.from(e.renderCpu()),image=draw(),actual=probes.map(p=>pixel(image,p));
  assert.deepEqual(actual[0],R);
  assert.ok(actual[1].every((x,k)=>Math.abs(x-MIX[k])<=(k===0||k===2?2:0)));
  return {e,model,mats,textures,nodes,probes,draw,image};
}
test("GPU-capable CPU: R46 prior imported distinct sampler and picked pixel controls",async t=>{
  const f=await assetFixture(t);
  console.log(`R46_IMPORTED_CONTROL ${sha(f.image)}`);
});
test("GPU-capable CPU: R46 imported texture sampling changes without original pixels or rebinding",async t=>{
  const f=await assetFixture(t);
  requireSetter(f,AssetRaw);
  const oldIds=f.e.scene.ids(),oldGeometries=f.nodes.map(id=>f.e.scene.getGeometries(id));
  f.e.textures.setSampling(f.textures[0],{filter:"linear"});
  const after=f.draw(),samples=f.probes.map(p=>pixel(after,p));
  assert.deepEqual(samples[0],samples[1]);
  assert.deepEqual(samples, [pixel(f.image,f.probes[1]),pixel(f.image,f.probes[1])]);
  assert.notDeepEqual(after,f.image);
  assert.deepEqual(f.e.scene.ids(),oldIds);
  assert.deepEqual(f.nodes.map(id=>f.e.scene.getGeometries(id)),oldGeometries);
  assert.deepEqual(f.mats.map(id=>f.e.materials.get(id).texture),f.textures);
  f.e.textures.setSampling(f.textures[0],{filter:"nearest"});
  assert.deepEqual(f.draw(),f.image);
  f.model.remove();
  assert.throws(()=>f.e.textures.size(f.textures[0]),/texture/i);
  assert.throws(()=>f.e.textures.size(f.textures[1]),/texture/i);
});
