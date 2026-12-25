// R57 additive Web KHR_materials_variants: actual CPU WASM, original tiny in-memory fixture.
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
const W=96,H=96,EYE=4,FOV=.9,EXT="KHR_materials_variants";
const NAMES=["Colorway","Colorway",""], CORE=[255,0,0,255], GREEN=[0,255,0,255], BLUE=[0,0,255,255], YELLOW=[255,255,0,255], BLACK=[0,0,0,255];
const BIN="mesh%20data  A.bin", IMAGE="../tile%20A  B.png";
const RAW=["gltf_material_variant_names","gltf_variant_dependency_names","glb_variant_dependency_names","load_gltf_variant","load_glb_variant"];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R57_MATERIAL_VARIANTS "+JSON.stringify(row));
const state=e=>({scene:e.exportSceneJson(),telemetry:e.telemetry(),nodes:e.scene.ids()});
const point=(x,y)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
function png(){
  const crc=bytes=>{let c=0xffffffff;for(const b of bytes){c^=b;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0);}return (c^0xffffffff)>>>0;};
  const chunk=(tag,data)=>{const n=Buffer.alloc(4),k=Buffer.from(tag),c=Buffer.alloc(4);n.writeUInt32BE(data.length);c.writeUInt32BE(crc(Buffer.concat([k,data])));return Buffer.concat([n,k,data,c]);};
  const head=Buffer.alloc(13);head.writeUInt32BE(2,0);head.writeUInt32BE(1,4);head[8]=8;head[9]=6;
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",head),chunk("IDAT",deflateSync(Buffer.from([0,255,0,0,255,0,255,0,255]))),chunk("IEND",Buffer.alloc(0))]);
}
function glb(doc,binary){
  const text=Buffer.from(JSON.stringify(doc)),json=Buffer.alloc(Math.ceil(text.length/4)*4,32);
  text.copy(json);const bytes=Buffer.alloc(28+json.length+binary.length);
  bytes.write("glTF");bytes.writeUInt32LE(2,4);bytes.writeUInt32LE(bytes.length,8);bytes.writeUInt32LE(json.length,12);bytes.write("JSON",16);json.copy(bytes,20);
  const at=20+json.length;bytes.writeUInt32LE(binary.length,at);bytes.write("BIN\0",at+4);binary.copy(bytes,at+8);return bytes;
}
function fixture({storage="glb",manual=null,required=false,malformed=false}={}){
  const views=[],accessors=[],chunks=[];let offset=0;
  function append(data){
    views.push({buffer:0,byteOffset:offset,byteLength:data.length});chunks.push(data);
    const pad=(4-data.length%4)%4;if(pad)chunks.push(Buffer.alloc(pad));offset+=data.length+pad;return views.length-1;
  }
  function add(values,type,width,componentType=5126,bounded=false){
    const data=Buffer.alloc(values.length*(componentType===5126?4:2));
    values.forEach((v,i)=>componentType===5126?data.writeFloatLE(v,4*i):data.writeUInt16LE(v,2*i));
    const a={bufferView:append(data),componentType,count:values.length/width,type};
    if(bounded){a.min=Array.from({length:width},(_,i)=>Math.min(...values.filter((_,j)=>j%width===i)));a.max=Array.from({length:width},(_,i)=>Math.max(...values.filter((_,j)=>j%width===i)));}
    accessors.push(a);return accessors.length-1;
  }
  const uv0=add([.25,.5,.25,.5,.25,.5],"VEC2",2),uv1=add([.75,.5,.75,.5,.75,.5],"VEC2",2),indices=add([0,1,2],"SCALAR",1,5123);
  const material=manual===null||manual===2?0:manual+1;
  const primitives=[-.75,0,.75].map((x,i)=>{
    const p=add([x-.25,-.25,0,x+.25,-.25,0,x,.25,0],"VEC3",3,5126,true);
    return {attributes:{POSITION:p,TEXCOORD_0:uv0,TEXCOORD_1:uv1},indices,
      ...(i===0?{material,...(manual===null?{extensions:{[EXT]:{mappings:[{material:1,variants:[0]},{material:malformed?99:2,variants:[1]}]}}}:{})}:i===1?{material:3}:{})};
  });
  const image=png(),embedded=storage==="glb",sidecar=storage==="external"||storage==="glbExternal";
  const imageDef=embedded?{bufferView:append(image),mimeType:"image/png"}:sidecar?{uri:IMAGE}:{uri:"data:image/png;base64,"+image.toString("base64")};
  const binary=Buffer.concat(chunks),isGlb=storage==="glb"||storage==="glbExternal";
  const buffer={byteLength:binary.length,...(isGlb?{}:storage==="external"?{uri:BIN}:{uri:"data:application/octet-stream;base64,"+binary.toString("base64")})};
  const unlit={KHR_materials_unlit:{}};
  const doc={asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit",...(manual===null?[EXT]:[])],
    ...(manual===null?{extensions:{[EXT]:{variants:NAMES.map(name=>({name}))}},...(required?{extensionsRequired:[EXT]}:{})}:{}),
    buffers:[buffer],bufferViews:views,accessors,images:[imageDef],samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],textures:[{source:0,sampler:0}],
    materials:[{name:"Core red",pbrMetallicRoughness:{baseColorTexture:{index:0,texCoord:0}},extensions:unlit},
      {name:"Alternate green",pbrMetallicRoughness:{baseColorTexture:{index:0,texCoord:1}},extensions:unlit},
      {name:"Alternate blue",pbrMetallicRoughness:{baseColorFactor:[0,0,1,1]},extensions:unlit},
      {name:"Unmapped yellow",pbrMetallicRoughness:{baseColorFactor:[1,1,0,1]},extensions:unlit}],
    meshes:[{primitives}],nodes:[{name:"Lower",mesh:0,translation:[0,-.625,0]},{name:"Upper",mesh:0,translation:[0,.625,0]}],scenes:[{nodes:[0,1]}],scene:0};
  return {doc,text:JSON.stringify(doc),bytes:isGlb?glb(doc,binary):Buffer.from(JSON.stringify(doc)),binary,image,
    files:new Map(storage==="external"?[[BIN,binary],[IMAGE,image]]:storage==="glbExternal"?[[IMAGE,image]]:[])};
}
function owner(t,Engine=Asset){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  e.lights.clearIbl();e.lights.setAmbient([.5,.5,.5]);e.lights.setSun([0,0,-1],[1,1,1]);
  return e;
}
function read(e,model,variant=null){
  const lower=model.find("Lower"),upper=model.find("Upper");
  assert.ok(Number.isInteger(lower)&&Number.isInteger(upper)&&lower!==upper);
  const geos=e.scene.getGeometries(lower),mats=e.scene.getMaterials(lower);
  assert.equal(geos.length,3);assert.equal(new Set(geos).size,3);
  assert.equal(mats.length,3);assert.equal(new Set(mats).size,3);
  assert.deepEqual(e.scene.getGeometries(upper),geos);assert.deepEqual(e.scene.getMaterials(upper),mats);
  assert.equal(model.material(variant===0?"Alternate green":variant===1?"Alternate blue":"Core red"),mats[0]);
  assert.equal(model.material("Unmapped yellow"),mats[1]);
  const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,W*H*4);
  const samples=[],uvs=[];
  for(const [node,y] of [[lower,-.625],[upper,.625]]){
    for(const [i,x] of [-.75,0,.75].entries()){
      const [px,py]=point(x,y-.08),at=4*(py*W+px),color=[...rgba.subarray(at,at+4)],hit=e.pickPixel(px,py);
      assert.equal(hit?.nodeId,node);assert.equal(hit?.primitive.kind,"triangle");assert.equal(hit?.primitive.index,0);
      if(i===0){
        assert.deepEqual(color,variant===0?GREEN:variant===1?BLUE:CORE);
        const expected=variant===0?.75:.25;
        if(variant!==1){assert.ok(Math.abs(hit.uv[0]-expected)<1e-5);assert.ok(Math.abs(hit.uv[1]-.5)<1e-5);}
      }else if(i===1)assert.deepEqual(color,YELLOW);
      else{assert.equal(color[3],255);assert.notDeepEqual(color,BLACK);}
      samples.push(color);uvs.push(hit.uv.map(v=>Math.round(v*1e6)/1e6));
    }
  }
  assert.deepEqual(samples.slice(0,3),samples.slice(3));assert.deepEqual([...rgba.subarray(0,4)],BLACK);assert.equal(e.pickPixel(0,0),null);
  return {rgba,samples,uvs,geos,mats,nodes:[lower,upper]};
}
function manual(t,variant=null){
  const e=owner(t),wire=fixture({manual:variant??2});return read(e,e.models.loadGlb(wire.bytes,{lights:false}),variant);
}
function defaultCase(t,e=owner(t)){
  const f=fixture({required:true}),model=e.models.loadGlb(f.bytes,{lights:false}),old=read(e,model);
  assert.deepEqual(old.rgba,manual(t).rgba);return {e,model,old,f};
}
function absent(e,label,old,details={}){
  const method=typeof e.models.inspectMaterialVariants,raw=RAW.map(n=>typeof AssetRaw.prototype[n]);
  assert.equal(method,"undefined");assert.deepEqual(raw,Array(5).fill("undefined"));
  mark({case:label+"-absent",method,raw,prior:sha(old),...details});
  assert.equal(method,"function","R57_VARIANT_REQUIRED: additive Web selector and metadata absent");
}
const unknown=/^unknown model option `materialVariant`/;
function oldUnknown(err){assert.ok(err instanceof TypeError&&unknown.test(err.message),String(err));return true;}
function same(a,b){assert.deepEqual(a.rgba,b.rgba);assert.deepEqual(a.samples,b.samples);assert.deepEqual(a.uvs,b.uvs);}
function parseGLB(bytes){return JSON.parse(Buffer.from(bytes).subarray(20,20+Buffer.from(bytes).readUInt32LE(12)).toString());}
test("R57 asset CPU independent default/material-choice/UV/picking controls",async t=>{
  const f=defaultCase(t),green=manual(t,0),blue=manual(t,1),fallback=manual(t,2),old=f.old;
  same(old,fallback);assert.notDeepEqual(old.rgba,green.rgba);assert.notDeepEqual(old.rgba,blue.rgba);assert.notDeepEqual(green.rgba,blue.rgba);
  for(const r of [green,blue])assert.deepEqual(r.samples.slice(1,3),old.samples.slice(1,3));
  const e=owner(t),json=fixture({storage:"external",required:true}),calls=[];
  const imported=await e.models.loadGltf(json.text,uri=>{calls.push(uri);return json.files.get(uri)??null;},{lights:false});
  assert.deepEqual(calls,[BIN,IMAGE]);same(read(e,imported),old);
  assert.equal(e.models.loadGlb(fixture({required:false}).bytes,{lights:false}).warnings.some(w=>w.includes(EXT)),false);
  mark({case:"control",core:sha(old.rgba),green:sha(green.rgba),blue:sha(blue.rgba),unmapped:old.samples.slice(1,3),primaryUvs:[old.uvs[0],green.uvs[0]],sidecars:calls});
});
test("R57 asset CPU metadata-only discovery, exact duplicate and empty names",t=>{
  const {e,old,f}=defaultCase(t),before=state(e);
  if(typeof e.models.inspectMaterialVariants==="undefined"){
    assert.throws(()=>e.models.inspectMaterialVariants(f.bytes),/inspectMaterialVariants is not a function/);
    assert.deepEqual(state(e),before);absent(e,"metadata",old.rgba);
  }
  assert.deepEqual(e.models.inspectMaterialVariants(f.bytes),NAMES);
  const external=fixture({storage:"external"}),outer=Buffer.concat([Buffer.from([1,2,3]),external.bytes,Buffer.from([4,5])]);
  assert.deepEqual(e.models.inspectMaterialVariants(outer.subarray(3,3+external.bytes.length)),NAMES);
  assert.deepEqual(e.models.inspectMaterialVariants(fixture({manual:0}).bytes),[]);
  assert.throws(()=>e.models.inspectMaterialVariants(fixture({malformed:true}).bytes),/material variant/i);
  assert.deepEqual(state(e),before);
  const live=new Asset(8,8),retired=live.models;live.dispose();let calls=0;
  const saved=AssetRaw.prototype.gltf_material_variant_names;
  AssetRaw.prototype.gltf_material_variant_names=function(){calls++;throw Error("R57 unsafe native entry");};
  try{assert.throws(()=>retired.inspectMaterialVariants(f.bytes),/disposed/);assert.equal(calls,0);}
  finally{AssetRaw.prototype.gltf_material_variant_names=saved;}
  assert.deepEqual(e.models.inspectMaterialVariants(f.bytes),NAMES);
  mark({case:"metadata",prior:sha(old.rgba),names:NAMES,ownerRawCalls:calls,unchanged:true});
});
test("R57 asset CPU standalone GLB ordinal choice and shared resource retirement",t=>{
  const {e,old,f}=defaultCase(t),before=state(e);
  if(typeof e.models.inspectMaterialVariants==="undefined"){
    assert.throws(()=>e.models.loadGlb(f.bytes,{materialVariant:0}),oldUnknown);
    assert.deepEqual(state(e),before);absent(e,"standalone",old.rgba);
  }
  const variants=[];
  for(const ordinal of [0,1,2]){
    const next=owner(t),m=next.models.loadGlb(f.bytes,{materialVariant:ordinal,lights:false}),r=read(next,m,ordinal);
    same(r,manual(t,ordinal));assert.deepEqual(r.samples.slice(1,3),old.samples.slice(1,3));
    const chosen=r.mats[0],geom=r.geos[0],alias=next.scene.addMesh("external shared",geom,chosen,{position:[100,0,0]});
    const texture=next.materials.get(chosen).texture;
    assert.throws(()=>next.geometries.remove(geom),/still used/);assert.throws(()=>next.materials.remove(chosen),/still used/);
    m.remove();assert.deepEqual(next.scene.getGeometries(alias),[geom]);assert.deepEqual(next.scene.getMaterials(alias),[chosen]);
    if(texture!==undefined&&texture!==null)assert.throws(()=>next.textures.remove(texture),/still used/);
    next.scene.remove(alias);next.geometries.remove(geom);next.materials.remove(chosen);
    if(texture!==undefined&&texture!==null)next.textures.remove(texture);
    variants.push(sha(r.rgba));
  }
  assert.deepEqual(state(e),before);
  mark({case:"standalone",prior:sha(old.rgba),variants,sharedResourceLifetime:true,primaryUvChanged:true});
});
test("R57 asset CPU JSON external sidecars, numeric choice once and literal names",async t=>{
  const {e,old}=defaultCase(t),before=state(e),f=fixture({storage:"external",required:true});
  const dest=owner(t),prior=state(dest);let reads=0,getters=0,chosen=0;const calls=[];
  const options=Object.create({get materialVariant(){getters++;return chosen;},get lights(){return false;}});
  const resolve=async uri=>{reads++;calls.push(uri);chosen=1;await Promise.resolve();return f.files.get(uri)??null;};
  if(typeof e.models.inspectMaterialVariants==="undefined"){
    await assert.rejects(()=>dest.models.loadGltf(f.text,resolve,{materialVariant:0,lights:false}),oldUnknown);
    assert.equal(reads,0);assert.deepEqual(state(dest),prior);absent(e,"json",old.rgba,{reads});
  }
  const m=await dest.models.loadGltf(f.text,resolve,options),r=read(dest,m,0);
  same(r,manual(t,0));assert.deepEqual(calls,[BIN,IMAGE]);assert.equal(reads,2);assert.equal(getters,1);
  assert.deepEqual(state(e),before);mark({case:"json",prior:sha(old.rgba),chosen:sha(r.rgba),calls,getters});
});
test("R57 asset CPU URL redirected JSON and GLB sidecars plus standalone route",async t=>{
  const {e,old}=defaultCase(t),before=state(e);let fetchCalls=[];
  const initial="https://initial.invalid/original.gltf",final="https://cdn.invalid/dir/model.gltf";
  let current={initial,final,f:fixture({storage:"external"})};
  const originalFetch=globalThis.fetch;
  globalThis.fetch=async target=>{
    const url=String(target);fetchCalls.push(url);let bytes;
    if(url===current.initial)bytes=current.f.bytes;
    else if(url===new URL(BIN,current.final).href&&current.f.files.has(BIN))bytes=current.f.binary;
    else if(url===new URL(IMAGE,current.final).href&&current.f.files.has(IMAGE))bytes=current.f.image;
    else throw Error("unexpected URL "+url);
    const response=new Response(bytes);Object.defineProperty(response,"url",{value:url===current.initial?current.final:url});return response;
  };
  try{
    if(typeof e.models.inspectMaterialVariants==="undefined"){
      await assert.rejects(()=>e.models.load(initial,{materialVariant:0,lights:false}),oldUnknown);
      assert.deepEqual(fetchCalls,[]);assert.deepEqual(state(e),before);absent(e,"url",old.rgba,{requests:0});
    }
    const outcomes=[];
    for(const [storage,ordinal,suffix] of [["external",0,"gltf"],["glbExternal",1,"glb"],["glb",2,"glb"]]){
      current={initial:"https://initial.invalid/request."+suffix,final:"https://cdn.invalid/path/model."+suffix,f:fixture({storage})};
      fetchCalls=[];let getter=0;
      const dest=owner(t),options=Object.create({get materialVariant(){getter++;return ordinal;},get lights(){return false;}});
      const m=await dest.models.load(current.initial,options),r=read(dest,m,ordinal);same(r,manual(t,ordinal));
      assert.equal(dest.scene.get(m.root).name,"request."+suffix);assert.equal(getter,1);
      const wanted=[current.initial,...(storage==="external"?[new URL(BIN,current.final).href,new URL(IMAGE,current.final).href]:storage==="glbExternal"?[new URL(IMAGE,current.final).href]:[])];
      assert.deepEqual(fetchCalls,wanted);
      outcomes.push({storage,ordinal,rgba:sha(r.rgba),requests:fetchCalls.slice(),getter});
    }
    assert.deepEqual(state(e),before);mark({case:"url",prior:sha(old.rgba),outcomes});
  }finally{globalThis.fetch=originalFetch;}
});
test("R57 asset CPU preflight rejects invalid ordinals/metadata before sidecars and owner admission",async t=>{
  const {e,old}=defaultCase(t),before=state(e),f=fixture({storage:"external"});let reads=0;
  const resolver=uri=>{reads++;return f.files.get(uri)??null;};
  if(typeof e.models.inspectMaterialVariants==="undefined"){
    await assert.rejects(()=>e.models.loadGltf(f.text,resolver,{materialVariant:0}),oldUnknown);
    assert.equal(reads,0);assert.deepEqual(state(e),before);absent(e,"preflight",old.rgba,{reads});
  }
  const bad=[-1,.5,NaN,Infinity,2**32,"0",null],saved=AssetRaw.prototype.gltf_variant_dependency_names;
  let rawCalls=0;AssetRaw.prototype.gltf_variant_dependency_names=function(){rawCalls++;throw Error("R57 unsafe native preflight");};
  try{
    for(const v of bad)await assert.rejects(()=>e.models.loadGltf(f.text,resolver,{materialVariant:v}),/materialVariant/);
    const doomed=new Asset(8,8),m=doomed.models,opts={get materialVariant(){doomed.dispose();return 0;}};
    await assert.rejects(()=>m.loadGltf(f.text,resolver,opts),/disposed/);assert.equal(rawCalls,0);
  }finally{AssetRaw.prototype.gltf_variant_dependency_names=saved;}
  for(const badCase of [f,fixture({storage:"external",malformed:true}),fixture({storage:"external",manual:0})]){
    await assert.rejects(()=>e.models.loadGltf(badCase.text,resolver,{materialVariant:badCase===f?3:0}),/material variant/i);
  }
  const ac=new AbortController();ac.abort(new Error("R57 pre-abort"));
  await assert.rejects(()=>e.models.loadGltf(f.text,resolver,{materialVariant:0},{signal:ac.signal}),err=>err instanceof DOMException&&err.name==="AbortError"&&err.message==="asset transport aborted");
  const stop=new AbortController();let start,finish;
  const started=new Promise(r=>{start=r;});const late=new Promise(r=>{finish=r;});
  const pending=e.models.loadGltf(f.text,uri=>{start();return late;},{materialVariant:0},{signal:stop.signal,concurrency:1});
  const rejected=assert.rejects(pending,err=>err instanceof DOMException&&err.name==="AbortError"&&err.message==="asset transport aborted");await started;stop.abort(new Error("R57 cancel"));finish(f.binary);await rejected;
  assert.equal(reads,0);assert.deepEqual(state(e),before);
  const fresh=owner(t),m=fresh.models.loadGlb(fixture().bytes,{materialVariant:0,lights:false});same(read(fresh,m,0),manual(t,0));
  mark({case:"preflight",prior:sha(old.rgba),badNumeric:bad.length,invalidMetadata:3,reads,rawCalls,abortAtomic:true});
});
test("R57 actual raw ABI: metadata, manifest ordinal admission and selected ordinary GLB flatten",t=>{
  const raw=new AssetRaw(W,H);t.after(()=>raw.free());raw.set_camera(0,0,EYE,0,0,0,FOV,.1,100);
  const f=fixture({required:true}),first=raw.load_glb(f.bytes,"old",false),old=Buffer.from(raw.render_cpu());
  const scene=raw.export_scene_json(),telemetry=raw.telemetry_json();
  assert.ok(Number.isInteger(first));assert.equal(old.length,W*H*4);assert.ok([...old].filter((v,i)=>i%4===0&&v===255).length>40);
  if(typeof raw.gltf_material_variant_names==="undefined"){
    assert.throws(()=>raw.gltf_material_variant_names(f.bytes),/gltf_material_variant_names is not a function/);
    assert.equal(raw.export_scene_json(),scene);assert.equal(raw.telemetry_json(),telemetry);assert.deepEqual(RAW.map(n=>typeof raw[n]),Array(5).fill("undefined"));
    mark({case:"raw-absent",prior:sha(old),unchanged:true});
    assert.equal(typeof raw.gltf_material_variant_names,"function","R57_VARIANT_REQUIRED: additive raw selector and metadata absent");
  }
  assert.deepEqual(raw.gltf_material_variant_names(f.bytes),NAMES);assert.deepEqual(raw.glb_variant_dependency_names(f.bytes,0),[]);
  const side=fixture({storage:"external"}),bin=fixture({storage:"glbExternal"});
  assert.deepEqual(raw.gltf_variant_dependency_names(side.text,0),[BIN,IMAGE]);assert.deepEqual(raw.glb_variant_dependency_names(bin.bytes,1),[IMAGE]);
  assert.throws(()=>raw.gltf_variant_dependency_names(side.text,3),/material variant/i);assert.throws(()=>raw.glb_variant_dependency_names(bin.bytes,3),/material variant/i);
  assert.throws(()=>raw.load_glb_variant(side.bytes,new Map(),"bad",false,0),/GLB magic/);assert.throws(()=>raw.load_glb_variant(f.bytes,new Map(),"bad",false,3),/material variant/i);
  assert.equal(raw.export_scene_json(),scene);assert.equal(raw.telemetry_json(),telemetry);
  const receipts=[];
  for(const [ordinal,wire,format] of [[0,f,"glb"],[1,side,"json"],[2,bin,"glb"]]){
    const select=new AssetRaw(W,H),reference=new AssetRaw(W,H),reopened=new AssetRaw(W,H);
    for(const r of [select,reference,reopened]){t.after(()=>r.free());r.set_camera(0,0,EYE,0,0,0,FOV,.1,100);}
    const id=format==="json"?select.load_gltf_variant(wire.text,wire.files,"selected",false,ordinal):select.load_glb_variant(wire.bytes,wire.files,"selected",false,ordinal);
    assert.ok(Number.isInteger(id));reference.load_glb(fixture({manual:ordinal}).bytes,"reference",false);
    const actual=Buffer.from(select.render_cpu());assert.deepEqual(actual,Buffer.from(reference.render_cpu()));
    const flat=select.export_scene_glb(false);assert.ok(!JSON.stringify(parseGLB(flat)).includes(EXT));
    reopened.load_glb(flat,"back",false);assert.deepEqual(Buffer.from(reopened.render_cpu()),actual);receipts.push({ordinal,format,sha256:sha(actual)});
  }
  mark({case:"raw",prior:sha(old),receipts,flatten:true,unchanged:true});
});
test("R57 base CPU remains asset-free, positive ordinary CPU control",t=>{
  const e=owner(t,Base);assert.equal(e.models,undefined);assert.deepEqual(RAW.map(n=>typeof BaseRaw.prototype[n]),Array(5).fill("undefined"));
  const mat=e.materials.create({baseColor:[1,0,0,1],unlit:true}),node=e.scene.addPrimitive("base","box",mat);
  const rgba=Buffer.from(e.renderCpu()),[x,y]=point(0,0);assert.equal(e.pickPixel(x,y)?.nodeId,node);
  assert.deepEqual([...rgba.subarray(4*(y*W+x),4*(y*W+x+1))],CORE);mark({case:"base-control",rgba:sha(rgba),assetFree:true});
});
