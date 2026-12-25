// R42 test-first: actual asset-capable WASM, both glTF JSON and standalone GLB.
// Stable structurally typed model placement options, plus documented URL-name
// default. CPU rendering only, no network, no browser, no stale raw pointer.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { initTriaSync, TriaEngine } from "@tria-rs/web/gpu";
import { TriaEngine as RawAsset } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

const savedFetch = globalThis.fetch;
let activeFetch;
before(() => {
  initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
  globalThis.fetch = (...args) => {
    assert.ok(activeFetch, "fixture never contacts a real network");
    return activeFetch(...args);
  };
});
after(() => { globalThis.fetch = savedFetch; });

const FOV = Math.PI / 3, SIZE = 32;
const RED = [255,0,0,255], BLACK = [0,0,0,255];
// At z=0, camera distance=4 and FOV=pi/3: projected xcenter=16 for
// origin, ~22.928 for world x=1. The scaled square spans ~3.46 pixels.
const SAMPLES = [[16,16],[23,16],[0,0]];
const VERTICES = [-.5,-.5,0, .5,-.5,0, .5,.5,0, -.5,-.5,0, .5,.5,0, -.5,.5,0];
const POS = Buffer.alloc(VERTICES.length*4);
VERTICES.forEach((v,i)=>POS.writeFloatLE(v,4*i));
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const doc = {
  asset:{version:"2.0"}, extensionsUsed:["KHR_materials_unlit"],
  buffers:[{byteLength:POS.length}],
  bufferViews:[{buffer:0,byteLength:POS.length,target:34962}],
  accessors:[{bufferView:0,componentType:5126,count:6,type:"VEC3",min:[-.5,-.5,0],max:[.5,.5,0]}],
  materials:[{name:"red",doubleSided:true,pbrMetallicRoughness:{baseColorFactor:[1,0,0,1],metallicFactor:0},extensions:{KHR_materials_unlit:{}}}],
  meshes:[{primitives:[{attributes:{POSITION:0},material:0}]}],
  nodes:[{name:"square",mesh:0}], scenes:[{nodes:[0]}], scene:0,
};
function makeGlb(document, bin) {
  const text=Buffer.from(JSON.stringify(document)), json=Buffer.concat([text,Buffer.alloc((4-text.length%4)%4,32)]);
  const binary=Buffer.concat([bin,Buffer.alloc((4-bin.length%4)%4)]);
  const bytes=Buffer.alloc(28+json.length+binary.length);
  bytes.write("glTF",0);bytes.writeUInt32LE(2,4);bytes.writeUInt32LE(bytes.length,8);
  bytes.writeUInt32LE(json.length,12);bytes.write("JSON",16);json.copy(bytes,20);
  bytes.writeUInt32LE(binary.length,20+json.length);bytes.write("BIN\0",24+json.length);binary.copy(bytes,28+json.length);
  return bytes;
}
const embedded=structuredClone(doc);
embedded.buffers[0].uri="data:application/octet-stream;base64,"+POS.toString("base64");
const FIXTURES={gltf:Buffer.from(JSON.stringify(embedded)),glb:makeGlb(doc,POS)};
const urlOf = kind => `https://fixture.invalid/requested/model.${kind}?rev=1`;
// This is a synthetic Response final URL, not a claim of a real HTTP redirect.
const finalOf = kind => `https://fixture.invalid/retrieved/other.${kind}`;
const basename = kind => `model.${kind}`;
const placementKeys=["lights","name","parent","position","rotation","scale","visible"];
const placed = (parent, visible=true) => ({name:"placed asset", parent, position:[.5,0,0], rotation:[0,0,0,1], scale:.5, visible, lights:false});
function getters(parent, visible=true) {
  // Standard prototype getters, not a Proxy, not mutable across the await;
  // direct and URL APIs accept the same structural ModelOptions interface.
  class Placement {
    get name() { return "placed asset"; }
    get parent() { return parent; }
    get position() { return [.5,0,0]; }
    get rotation() { return [0,0,0,1]; }
    get scale() { return .5; }
    get visible() { return visible; }
    get lights() { return false; }
  }
  const p=new Placement();assert.deepEqual(Object.keys(p),[]);
  assert.deepEqual(Object.getOwnPropertyNames(Placement.prototype).filter(k=>k!=="constructor").sort(),placementKeys);
  return p;
}
function options(mode,parent) {
  switch(mode) {
    case "plain-visible":return placed(parent);
    case "plain-hidden":return placed(parent,false);
    case "getter-visible":return getters(parent);
    case "getter-hidden":return getters(parent,false);
    case "absent":return {};
    case "undefined":return {name:undefined};
    case "empty":return {name:""};
    default:throw Error("unknown mode "+mode);
  }
}
function fixtureWitness(format, caseName, label, record) {
  // One bounded complete ASCII comment per capture. Encoding the entire JSON
  // as base64 avoids TAP reporter escaping/wrapping of raw scene JSON strings.
  const payload=Buffer.from(JSON.stringify({format,case:caseName,label,record}),"utf8").toString("base64");
  assert.ok(Buffer.byteLength(payload)+64<65536,"single exact TAP witness chunk");
  console.log("R42_MODEL_URL_OPTIONS_WITNESS "+payload);
}
function pixel(bytes,x,y) {return [...bytes.subarray(4*(y*SIZE+x),4*(y*SIZE+x+1))];}
function rawAdmission(kind,bytes) {
  // Spy only forwards live native imports and records exact real ABI arguments.
  // No native pointer manipulation, no interception of model creation itself.
  const method=kind==="gltf"?"load_gltf":"load_glb", proto=RawAsset.prototype;
  const saved=Object.getOwnPropertyDescriptor(proto,method);
  assert.equal(typeof saved?.value,"function");
  const calls=[];
  Object.defineProperty(proto,method,{...saved,value:function(...args){
    let input,name,lights,files;
    if(kind==="gltf") {
      assert.equal(args.length,4);assert.equal(typeof args[0],"string");
      assert.ok(args[1] instanceof Map);files=[...args[1].keys()];
      [input,,name,lights]=args;input=Buffer.from(input);
    } else {
      assert.equal(args.length,3);assert.ok(args[0] instanceof Uint8Array);
      [input,name,lights]=args;input=Buffer.from(input);files=[];
    }
    assert.deepEqual(input,bytes);assert.deepEqual(files,[]);
    calls.push({method,inputBytes:input.length,inputSha256:hash(input),name,lights,files});
    return Reflect.apply(saved.value,this,args);
  }});
  return {calls,restore:()=>Object.defineProperty(proto,method,saved)};
}
async function capture(format, route, mode) {
  const bytes=FIXTURES[format], e=new TriaEngine(SIZE,SIZE);
  const request=[], progress=[];let spy;
  try {
    e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:FOV,near:.1,far:100});
    e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
    const parent=e.scene.addGroup("parent",{position:[.5,0,0]});
    const input=options(mode,parent), keys=Object.keys(input).sort();
    const inherited=mode.startsWith("getter-")?Object.getOwnPropertyNames(Object.getPrototypeOf(input)).filter(k=>k!=="constructor").sort():[];
    assert.equal(activeFetch,undefined);
    activeFetch=async (url,init)=>{
      assert.equal(route,"url");assert.equal(String(url),urlOf(format));assert.ok(init?.signal instanceof AbortSignal);assert.equal(init.signal.aborted,false);
      request.push({requested:String(url),returned:finalOf(format),sourceBytes:bytes.length,sourceSha256:hash(bytes)});
      assert.equal(request.length,1,"embedded fixture has exactly one finite source request");
      const response=new Response(new Uint8Array(bytes),{status:200,headers:{"content-type":format==="gltf"?"model/gltf+json":"model/gltf-binary"}});
      Object.defineProperty(response,"url",{value:finalOf(format)});
      return response;
    };
    spy=rawAdmission(format,bytes);
    const transport={maxSourceBytes:bytes.length,maxDependencyBytes:0,maxResources:0,onProgress:p=>progress.push({...p})};
    const model=route==="url"?await e.models.load(urlOf(format),input,transport)
      :format==="gltf"?await e.models.loadGltf(bytes.toString("utf8"),undefined,input,transport)
      :e.models.loadGlb(new Uint8Array(bytes),input);
    const root=model.root, mesh=model.find("square");
    assert.equal(spy.calls.length,1,"exactly one actual raw asset import");
    assert.ok([root,mesh,parent].every(Number.isInteger)&&new Set([root,mesh,parent]).size===3);
    const geometry=e.scene.getGeometries(mesh), materials=e.scene.getMaterials(mesh);
    assert.equal(geometry.length,1);assert.equal(materials.length,1);
    const beforeScene=e.exportSceneJson(),before=e.telemetry();
    const local=e.scene.getTransform(root),bounds=e.scene.worldBounds(mesh),world=e.scene.worldPosition(mesh);
    const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,SIZE*SIZE*4);
    const picks=SAMPLES.map(([x,y])=>e.pickPixel(x,y)?.nodeId??null);
    const colors=SAMPLES.map(([x,y])=>pixel(rgba,x,y));
    const afterScene=e.exportSceneJson(),after=e.telemetry();
    return {route,mode,keys,inherited,request,progress,raw:spy.calls[0],parent,root,mesh,
      name:e.scene.getName(root),above:e.scene.getParent(root),meshAbove:e.scene.getParent(mesh),
      visible:e.scene.isVisible(root),meshVisible:e.scene.isVisible(mesh),local,world,bounds,
      geometry: e.geometries.info(geometry[0]),materials,ids:e.scene.ids(),
      parentChildren:e.scene.children(parent),rootChildren:e.scene.children(root),
      before:{frame:before.frame_count,nodes:before.nodes,width:before.width,height:before.height,sceneSha256:hash(Buffer.from(beforeScene))},
      after:{frame:after.frame_count,nodes:after.nodes,width:after.width,height:after.height,sceneSha256:hash(Buffer.from(afterScene))},
      scene:Buffer.from(afterScene).toString("base64"),rgba:rgba.toString("base64"),rgbaSha256:hash(rgba),rgbaBytes:rgba.length,colors,picks,
      red:rgba.reduce((n,v,i)=>n+(i%4===0&&v===255&&rgba[i+1]===0&&rgba[i+2]===0&&rgba[i+3]===255?1:0),0),
      black:rgba.reduce((n,v,i)=>n+(i%4===0&&v===0&&rgba[i+1]===0&&rgba[i+2]===0&&rgba[i+3]===255?1:0),0),
    };
  } finally { spy?.restore();activeFetch=undefined;e.dispose(); }
}
const box=(lo,hi)=>({min:lo,max:hi,center:lo.map((x,i)=>(x+hi[i])/2),size:lo.map((x,i)=>hi[i]-x)});
const baseBox=box([-.5,-.5,0],[.5,.5,0]), placedBox=box([.75,-.25,0],[1.25,.25,0]);
function shape(c, present, visible, name, lights) {
  assert.equal(c.name,name);assert.equal(c.raw.name,name);assert.equal(c.raw.lights,lights);
  assert.equal(c.above,present?c.parent:null);assert.equal(c.visible,visible);assert.equal(c.meshAbove,c.root);assert.equal(c.meshVisible,true);
  assert.deepEqual(c.local,{position:present?[.5,0,0]:[0,0,0],rotation:[0,0,0,1],scale:present?[.5,.5,.5]:[1,1,1]});
  assert.deepEqual(c.world,present?[1,0,0]:[0,0,0]);assert.deepEqual(c.bounds,present?placedBox:baseBox);
  assert.deepEqual(c.geometry,{vertices:6,indices:6,bounds:baseBox});
  assert.deepEqual(c.colors,visible?(present?[BLACK,RED,BLACK]:[RED,BLACK,BLACK]):[BLACK,BLACK,BLACK]);
  assert.deepEqual(c.picks,visible?(present?[null,c.mesh,null]:[c.mesh,null,null]):[null,null,null]);
  assert.equal(c.before.frame,0);assert.equal(c.after.frame,1);
  assert.equal(c.before.sceneSha256,c.after.sceneSha256);
  assert.equal(c.red+c.black,SIZE*SIZE);assert.ok(visible?c.red>0:c.red===0);
}
function sameScene(a,b) {
  // Exclude admission route/option storage/progress, not the entire observed
  // scene/resource state or actual frame. All fixture engines are independent.
  const select=({route,mode,keys,inherited,request,progress,...value})=>value;
  return JSON.stringify(select(a))===JSON.stringify(select(b));
}
for(const format of ["gltf","glb"]) {
  async function row(caseName,label,route,mode) {
    const c=await capture(format,route,mode);fixtureWitness(format,caseName,label,c);return c;
  }
  test(`R42 ${format}: direct and URL ModelOptions positive controls`,async()=>{
    const c="controls";
    const direct=await row(c,"direct-plain","direct","plain-visible");
    const inherited=await row(c,"direct-getter","direct","getter-visible");
    const url=await row(c,"url-plain","url","plain-visible");
    const hidden=await row(c,"direct-hidden","direct","getter-hidden");
    const urlHidden=await row(c,"url-hidden","url","plain-hidden");
    const unnamed=await row(c,"url-unnamed","url","absent");
    const empty=await row(c,"url-empty","url","empty");
    for(const x of [direct,inherited,url])shape(x,true,true,"placed asset",false);
    for(const x of [hidden,urlHidden])shape(x,true,false,"placed asset",false);
    shape(unnamed,false,true,basename(format),true);shape(empty,false,true,"",true);
    assert.ok(sameScene(direct,inherited)&&sameScene(direct,url)&&sameScene(hidden,urlHidden));
    assert.equal(unnamed.rgba,empty.rgba,"an explicit empty label does not alter geometry");
  });
  test(`R42 ${format}: URL retains stable prototype getters`,async()=>{
    const c="getters";
    const a=await row(c,"direct-visible","direct","getter-visible");
    const b=await row(c,"url-visible","url","getter-visible");
    const d=await row(c,"direct-hidden","direct","getter-hidden");
    const f=await row(c,"url-hidden","url","getter-hidden");
    shape(a,true,true,"placed asset",false);shape(d,true,false,"placed asset",false);
    const mismatches=Number(!sameScene(a,b))+Number(!sameScene(d,f));
    assert.equal(mismatches,0,"R42_URL_MODEL_OPTIONS_GETTERS_REQUIRED");
  });
  test(`R42 ${format}: URL undefined name adopts requested filename`,async()=>{
    const c="default";
    const a=await row(c,"url-absent","url","absent");
    const b=await row(c,"url-undefined","url","undefined");
    shape(a,false,true,basename(format),true);
    assert.equal(b.name,a.name,"R42_URL_MODEL_OPTIONAL_NAME_DEFAULT_REQUIRED");
    assert.ok(sameScene(a,b),"name default preserves entire scene and frame");
  });
}
