// R60 test-first: exact decoded level-zero bytes and sampling metadata.
// renderCpu exercises the actual CPU renderer in both public entry modules, not a GPU draw.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { deflateSync } from "node:zlib";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const READ="readPixels", RAW="texture_pixel_snapshot", CAP=64*1024*1024;
const W=96,H=80,FOV=.9,EYE=4;
const RED=[255,0,0,255],BLUE=[0,0,255,255],GREEN=[0,255,0,255],WHITE=[255,255,255,255];
const YELLOW=[255,255,0,255],CYAN=[0,255,255,255],BLACK=[0,0,0,255];
const ORIGINAL=Uint8Array.from([...RED,...BLUE,...GREEN,...WHITE]);
const NEW=Uint8Array.from([...YELLOW,...CYAN]);
const ALPHA=Uint8Array.from([17,83,193,19,71,39,113,87,207,43,99,161,5,149,223,239]);
const SAMPLE={colorSpace:"srgb",wrapU:"mirror",wrapV:"clamp",filter:"nearest"};
const OTHER={colorSpace:"linear",wrapU:"repeat",wrapV:"mirror",filter:"linear"};
const P=[-.28,-.28,0,.28,-.28,0,.28,.28,0,-.28,.28,0],I=[0,1,2,0,2,3];
const arrangement=[
  {x:-.8,y:.55,uv:[.25,.25],slot:0},{x:0,y:.55,uv:[.75,.25],slot:1},
  {x:-.8,y:-.55,uv:[.25,.75],slot:0},{x:0,y:-.55,uv:[.75,.75],slot:1},
  {x:.8,y:0,uv:[.25,.25],slot:2},{x:.8,y:-.65,uv:[.25,1.25],slot:0},
];
const sha=x=>createHash("sha256").update(x).digest("hex");
const mark=row=>console.log("R60_TEXTURE_SNAPSHOT "+JSON.stringify(row));
const point=(x,y)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function fixture(t,Engine,{width=2,height=2,data=ORIGINAL,options=SAMPLE}={}){
  const e=owner(t,Engine),input=data.slice();
  const id=e.textures.create({width,height,data:input},options);
  const peer=e.textures.create({width:2,height:2,data:ORIGINAL.slice()},SAMPLE);
  const mats=[id,id,peer].map(texture=>e.materials.create({texture,unlit:true}));
  const nodes=arrangement.map(({x,y,uv,slot},i)=>{
    const g=e.geometries.create({positions:P,indices:I,uvs:Array(4).fill(uv).flat()});
    return e.scene.addMesh("tile "+i,g,mats[slot],{position:[x,y,0]});
  });
  const alpha=e.textures.create({width:2,height:2,data:ALPHA.slice()},OTHER);
  assert.deepEqual(mats.map(m=>e.materials.get(m).texture),[id,id,peer]);
  assert.equal(new Set([id,peer,alpha]).size,3);
  return {e,id,peer,alpha,mats,nodes,input};
}
function draw(f,colors){
  const rgba=Buffer.from(f.e.renderCpu());assert.equal(rgba.length,W*H*4);
  assert.deepEqual([...rgba.subarray(0,4)],BLACK);assert.equal(f.e.pickPixel(0,0),null);
  for(let i=0;i<arrangement.length;i++){
    const {x,y,uv}=arrangement[i],[px,py]=point(x,y),at=4*(py*W+px);
    assert.deepEqual([...rgba.subarray(at,at+4)],colors[i],"analytic probe "+i);
    const hit=f.e.pickPixel(px,py);assert.equal(hit?.nodeId,f.nodes[i]);
    assert.equal(hit?.primitive.kind,"triangle");
    assert.ok(hit.uv.every((v,k)=>Math.abs(v-uv[k])<1e-5),JSON.stringify(hit.uv));
  }
  return rgba;
}
const oldColors=[RED,BLUE,GREEN,WHITE,RED,GREEN],repeatColors=[RED,BLUE,GREEN,WHITE,RED,RED];
const newColors=[YELLOW,YELLOW,CYAN,CYAN,RED,CYAN];
function reference(t,Engine,opts,colors){
  const fresh=fixture(t,Engine,opts);return draw(fresh,colors);
}
function state(f){
  return {scene:f.e.exportSceneJson(),telemetry:f.e.telemetry(),nodes:f.e.scene.ids(),
    materials:f.mats.map(m=>f.e.materials.get(m)),
    sizes:[f.id,f.peer,f.alpha].map(id=>f.e.textures.size(id))};
}
function oldControl(t,Engine,f){
  const before=draw(f,oldColors);
  assert.deepEqual(before,reference(t,Engine,{},oldColors));
  f.input.fill(0);assert.deepEqual(draw(f,oldColors),before,"input bytes not retained as caller alias");
  assert.deepEqual(f.e.textures.size(f.id),[2,2]);assert.deepEqual(f.e.textures.size(f.alpha),[2,2]);
  assert.throws(()=>f.e.textures.remove(f.id),/material|used/);
  return before;
}
function requireRead(label,kind,e,Raw,id,prior,capture){
  const g=e.textures;
  if(typeof g[READ]==="undefined"){
    assert.equal(typeof Raw.prototype[RAW],"undefined");
    const before=capture();
    assert.throws(()=>g[READ](id),/is not a function/);
    assert.deepEqual(capture(),before);
    mark({entry:label,case:kind+"-absent",prior,publicType:typeof g[READ],rawType:typeof Raw.prototype[RAW],unchanged:true});
    assert.equal(typeof g[READ],"function","R60_TEXTURE_SNAPSHOT_REQUIRED: missing additive decoded texture snapshot");
  }
  assert.equal(typeof g[READ],"function");assert.equal(typeof Raw.prototype[RAW],"function");
}
function snapshot(g,id,width,height,data,options,linearLevelZero=false,cap=CAP){
  const a=g[READ](id,cap);assert.equal(a.width,width);assert.equal(a.height,height);
  assert.ok(a.data instanceof Uint8Array);assert.deepEqual(a.data,data);
  for(const [k,v] of Object.entries(options))assert.equal(a[k],v,k);
  assert.equal(a.linearLevelZero,linearLevelZero);return a;
}

for(const [label,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(label+": R60 prior authored RGBA, shared sampling, input ownership and independent reference",t=>{
    const f=fixture(t,Engine),before=oldControl(t,Engine,f);
    f.e.textures.setSampling(f.id,{wrapV:"repeat"});
    const repeat=draw(f,repeatColors);assert.notDeepEqual(repeat,before);
    assert.deepEqual(repeat,reference(t,Engine,{options:{...SAMPLE,wrapV:"repeat"}},repeatColors));
    f.e.textures.setSampling(f.id,{wrapV:"clamp"});
    assert.deepEqual(draw(f,oldColors),before);
    if(Engine===Base)assert.equal(f.e.models,undefined);
    mark({entry:label,case:"prior",original:sha(before),repeat:sha(repeat),inputOwnership:true,sharedBindings:true,exactReference:true});
  });
  test(label+": R60 exact stored top-first bytes and caller-owned sampling snapshot",t=>{
    const f=fixture(t,Engine),before=oldControl(t,Engine,f),g=f.e.textures;
    requireRead(label,"stored",f.e,Raw,f.id,sha(before),()=>state(f));
    const initial=state(f);
    const a=snapshot(g,f.id,2,2,ORIGINAL,SAMPLE,false,16),b=snapshot(g,f.id,2,2,ORIGINAL,SAMPLE);
    const alpha=snapshot(g,f.alpha,2,2,ALPHA,OTHER);
    assert.notEqual(a.data.buffer,b.data.buffer);assert.notEqual(a.data.buffer,alpha.data.buffer);
    a.data.fill(7);alpha.data[0]=255;
    assert.deepEqual(b.data,ORIGINAL);snapshot(g,f.id,2,2,ORIGINAL,SAMPLE);
    snapshot(g,f.alpha,2,2,ALPHA,OTHER);
    assert.deepEqual(state(f),initial);assert.deepEqual(draw(f,oldColors),before);
    mark({entry:label,case:"stored",prior:sha(before),rgba:sha(ORIGINAL),alpha:sha(ALPHA),nonAliasing:true,unchanged:true});
  });
  test(label+": R60 texture read/edit/update keeps shared binding and independent old copies",t=>{
    const f=fixture(t,Engine),before=oldControl(t,Engine,f),g=f.e.textures;
    requireRead(label,"edit",f.e,Raw,f.id,sha(before),()=>state(f));
    const held=snapshot(g,f.id,2,2,ORIGINAL,SAMPLE);
    const edited=g[READ](f.id);edited.data.fill(0);assert.deepEqual(draw(f,oldColors),before);
    g.setSampling(f.id,{wrapU:"clamp",filter:"linear"});
    const settings={...SAMPLE,wrapU:"clamp",filter:"linear"};
    snapshot(g,f.id,2,2,ORIGINAL,settings);
    g.update(f.id,{width:1,height:2,data:NEW.slice()});
    assert.deepEqual(g.size(f.id),[1,2]);snapshot(g,f.id,1,2,NEW,settings,false,8);
    assert.deepEqual(held.data,ORIGINAL);snapshot(g,f.peer,2,2,ORIGINAL,SAMPLE);
    assert.deepEqual(f.mats.map(m=>f.e.materials.get(m).texture),[f.id,f.id,f.peer]);
    const changed=draw(f,newColors);
    assert.deepEqual(changed,reference(t,Engine,{width:1,height:2,data:NEW,options:settings},newColors));
    assert.notDeepEqual(changed,before);
    mark({entry:label,case:"edit",prior:sha(before),changed:sha(changed),oldSnapshot:sha(held.data),newSnapshot:sha(NEW),sharedBindings:true,exactReference:true});
  });
  test(label+": R60 bounded reads reject without mutation; snapshots outlive disposal and removal",t=>{
    const f=fixture(t,Engine),before=oldControl(t,Engine,f),g=f.e.textures;
    requireRead(label,"denials",f.e,Raw,f.id,sha(before),()=>state(f));
    const initial=state(f),saved=snapshot(g,f.alpha,2,2,ALPHA,OTHER,false,16);
    for(const n of [0,15])assert.throws(()=>g[READ](f.id,n),/byte|budget|limit|exceeds/i);
    assert.deepEqual(state(f),initial);
    // Invalid conversion and dead owner must fail before raw. A valid live call
    // is controlled separately above; wrapper intercepts only unsafe negative paths.
    const method=Raw.prototype[RAW];let unsafeCalls=0;
    try{
      Raw.prototype[RAW]=function(){unsafeCalls++;throw Error("fixture stopped invalid raw call");};
      for(const n of [-1,.5,NaN,Infinity,CAP+1,0x100000000,"16"])assert.throws(()=>g[READ](f.id,n),/maxBytes|byte|range|budget/i);
      for(const id of [-1,.5,NaN,0x100000000,"0"])assert.throws(()=>g[READ](id),/textureId|expected an id/i);
      assert.deepEqual(state(f),initial);
    }finally{Raw.prototype[RAW]=method;}
    assert.equal(unsafeCalls,0);
    g.remove(f.alpha);assert.throws(()=>g[READ](f.alpha),/textureId|texture|stale/i);
    assert.deepEqual(saved.data,ALPHA);assert.deepEqual(draw(f,oldColors),before);
    f.e.dispose();
    try{
      Raw.prototype[RAW]=function(){unsafeCalls++;throw Error("fixture stopped disposed raw call");};
      assert.throws(()=>g[READ](f.id),/disposed/);
    }finally{Raw.prototype[RAW]=method;}
    assert.equal(unsafeCalls,0);assert.deepEqual(saved.data,ALPHA);
    const other=fixture(t,Engine);assert.deepEqual(draw(other,oldColors),before);
    mark({entry:label,case:"denials",prior:sha(before),boundaries:[0,15,16],unsafeCalls,retainedBytes:sha(saved.data),unrelatedOwnerHealthy:true});
  });
}

// Independently authored PNG of four texels (top row red, blue; bottom green,
// white). Explicit glTF LINEAR/LINEAR sampler distinguishes the stored view.
function crc32(input){
  let c=0xffffffff;
  for(const x of input){c^=x;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0);}
  return (c^0xffffffff)>>>0;
}
function chunk(name,body){
  const len=Buffer.alloc(4),type=Buffer.from(name),crc=Buffer.alloc(4);
  len.writeUInt32BE(body.length);crc.writeUInt32BE(crc32(Buffer.concat([type,body])));
  return Buffer.concat([len,type,body,crc]);
}
function png(){
  const hdr=Buffer.alloc(13);hdr.writeUInt32BE(2);hdr.writeUInt32BE(2,4);hdr[8]=8;hdr[9]=6;
  const pixels=Buffer.from([0,...ORIGINAL.slice(0,8),0,...ORIGINAL.slice(8)]);
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",hdr),
    chunk("IDAT",deflateSync(pixels)),chunk("IEND",Buffer.alloc(0))]);
}
function gltf(){
  const parts=[],views=[],accessors=[];let offset=0;
  function add(values,type,components,componentType=5126,bounds=false){
    const size=componentType===5126?4:2,buf=Buffer.alloc(values.length*size);
    values.forEach((v,i)=>componentType===5126?buf.writeFloatLE(v,4*i):buf.writeUInt16LE(v,2*i));
    views.push({buffer:0,byteOffset:offset,byteLength:buf.length});parts.push(buf);offset+=buf.length;
    const a={bufferView:views.length-1,componentType,type,count:values.length/components};
    if(bounds){a.min=Array.from({length:components},(_,k)=>Math.min(...values.filter((_,i)=>i%components===k)));
      a.max=Array.from({length:components},(_,k)=>Math.max(...values.filter((_,i)=>i%components===k)));}
    accessors.push(a);return accessors.length-1;
  }
  const pos=add(P,"VEC3",3,5126,true),uv=add(Array(4).fill([.75,.25]).flat(),"VEC2",2),ix=add(I,"SCALAR",1,5123);
  const raw=Buffer.concat(parts);
  return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
    buffers:[{byteLength:raw.length,uri:"data:application/octet-stream;base64,"+raw.toString("base64")}],bufferViews:views,accessors,
    images:[{uri:"data:image/png;base64,"+png().toString("base64")}],
    samplers:[{magFilter:9729,minFilter:9729,wrapS:33648,wrapT:33071}],
    textures:[{source:0,sampler:0}],materials:[{name:"Authored PNG",pbrMetallicRoughness:{baseColorTexture:{index:0}},
      extensions:{KHR_materials_unlit:{}}}],meshes:[{primitives:[{attributes:{POSITION:pos,TEXCOORD_0:uv},indices:ix,material:0}]}],
    nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
const importedOptions={colorSpace:"srgb",wrapU:"mirror",wrapV:"clamp",filter:"linear"};
function singleDraw(e,node,want){
  const bytes=Buffer.from(e.renderCpu());assert.equal(bytes.length,W*H*4);
  const [x,y]=point(0,0),at=4*(y*W+x);
  assert.deepEqual([...bytes.subarray(at,at+4)],want);
  assert.equal(e.pickPixel(x,y)?.nodeId,node);
  assert.deepEqual([...bytes.subarray(0,4)],BLACK);return bytes;
}
async function imported(t){
  const e=owner(t,Asset),m=await e.models.loadGltf(gltf(),()=>null,{lights:false});
  const node=m.find("Panel"),[mat]=e.scene.getMaterials(node),id=e.materials.get(mat).texture;
  assert.equal(typeof id,"number");assert.deepEqual(e.textures.size(id),[2,2]);assert.equal(e.scene.getMaterials(node).length,1);
  const reference=owner(t,Asset),g=reference.geometries.create({positions:P,indices:I,uvs:Array(4).fill([.75,.25]).flat()});
  const tex=reference.textures.create({width:2,height:2,data:ORIGINAL.slice()},importedOptions);
  const material=reference.materials.create({texture:tex,unlit:true}),r=reference.scene.addMesh("reference",g,material);
  const prior=singleDraw(e,node,BLUE);assert.deepEqual(prior,singleDraw(reference,r,BLUE));
  return {e,m,node,mat,id,prior};
}
const importedState=f=>({scene:f.e.exportSceneJson(),telemetry:f.e.telemetry(),nodes:f.e.scene.ids(),
  material:f.e.materials.get(f.mat),size:f.e.textures.size(f.id)});
test("GPU-capable CPU: R60 prior imported self-authored PNG and literal native reference",async t=>{
  const f=await imported(t);mark({entry:"GPU-capable CPU",case:"imported-prior",prior:sha(f.prior),png:sha(png()),gltf:sha(gltf()),exactReference:true});
});
test("GPU-capable CPU: R60 exact imported PNG bytes and explicit LINEAR/LINEAR metadata",async t=>{
  const f=await imported(t),g=f.e.textures;
  requireRead("GPU-capable CPU","imported",f.e,AssetRaw,f.id,sha(f.prior),()=>importedState(f));
  const saved=snapshot(g,f.id,2,2,ORIGINAL,importedOptions,true,16);
  g.setSampling(f.id,{wrapU:"clamp"});
  snapshot(g,f.id,2,2,ORIGINAL,{...importedOptions,wrapU:"clamp"},true);
  g.update(f.id,{width:2,height:2,data:ORIGINAL.slice()});
  snapshot(g,f.id,2,2,ORIGINAL,{...importedOptions,wrapU:"clamp"},true);
  g.setSampling(f.id,{filter:"linear"});
  snapshot(g,f.id,2,2,ORIGINAL,{...importedOptions,wrapU:"clamp"},false);
  assert.deepEqual(saved.data,ORIGINAL);assert.deepEqual(singleDraw(f.e,f.node,BLUE),f.prior);
  f.m.remove();assert.throws(()=>g[READ](f.id),/texture|stale/i);
  assert.deepEqual(saved.data,ORIGINAL);
  mark({entry:"GPU-capable CPU",case:"imported",prior:sha(f.prior),rgba:sha(saved.data),png:sha(png()),gltf:sha(gltf()),explicitLevelZeroPreserved:true,explicitLinearClears:true,retainedAfterModelRemoval:true});
});
