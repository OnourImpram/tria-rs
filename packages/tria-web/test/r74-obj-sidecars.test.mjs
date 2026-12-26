// Original caller-owned OBJ/MTL sidecar fixture, no URL or network input.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import vm from "node:vm";
import {TriaEngine as Base, initTriaSync as initBase} from "../src/index.ts";
import {Model, TriaEngine as Asset, initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const OBJ="mtllib ../materials/demo.mtl second.mtl absent.mtl\no Plate\nv -0.75 -0.5 0.25 1 0 0\nv 0.75 -0.5 0.25 0 1 0\nv -0.75 0.5 0.25 0 0 1\nvt 0.125 0.25\nvt 0.75 0.5\nvt 0.25 0.875\nvn 0 0 1\nusemtl Painted\nf 1/1/1 2/2/1 3/3/1\no Rail\nv -0.75 0.75 0.25 1 1 1\nv 0.75 0.75 0.25 1 1 1\nusemtl Plain\nl 4 5\no Marks\nv -0.5 -0.75 0.25 1 1 1\nv 0.5 -0.75 0.25 1 1 1\nusemtl Plain\np 6 7\n";
const MTL="newmtl Painted\nKd 0.75 0.5 0.25\nKe 0.25 0.125 0.0625\nd 1\nPr 0.5\nPm 0\nmap_Kd -s 2 0.5 1 -o 0.125 0.25 0 ./tile image.tga\nmap_Ke -o 0.25 0.125 0 emissive Ç.tga\nnorm -s 1 1 1 normal.tga\n";
const SECOND="newmtl Plain\nKd 0.25 0.5 0.75\nPr 0.5\nPm 0\nmap_Kd -clamp on not-present.tga\n";
const DIFFUSE=[[255,0,0],[0,255,0],[0,0,255],[255,255,255]],EMISSIVE=[[0,0,0],[64,128,255],[255,64,0],[32,255,128]],NORMAL=[[128,128,255],[160,128,250],[128,160,250],[96,128,250]];
const POS=[[-.75,-.5,.25,.75,-.5,.25,-.75,.5,.25],[-.75,.75,.25,.75,.75,.25],[-.5,-.75,.25,.5,-.75,.25]],NAMES=["Plate","Rail","Marks"],TOPO=["triangles","lines","points"];
const W=96,H=80,enc=s=>new TextEncoder().encode(s),hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R74_OBJ_WEB "+JSON.stringify(o));
function rgba(p){return p.flatMap(([r,g,b])=>[r,g,b,255]);}
function tga(p){return Uint8Array.from([0,0,2,0,0,0,0,0,0,0,0,0,2,0,2,0,24,0x20,...p.flatMap(([r,g,b])=>[b,g,r])]);}
function files(){return new Map([["../materials/demo.mtl",enc(MTL)],["second.mtl",enc(SECOND)],["./tile image.tga",tga(DIFFUSE)],["emissive Ç.tga",tga(EMISSIVE)],["normal.tga",tga(NORMAL)],["tile image.tga",tga([[0,0,0],[0,0,0],[0,0,0],[0,0,0]])]]);}
function make(t,Engine=Asset){const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;}
function rawMake(t){const e=new AssetRaw(W,H);t.after(()=>e.free());e.set_camera_with_up(Float32Array.of(0,0,3),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.25,32);e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;}
const frame=e=>Buffer.from(e.renderCpu()),glb=e=>Buffer.from(e.exportGlb({camera:false}));
const state=e=>({nodes:e.scene.ids(),lights:e.lights.ids(),stats:e.telemetry(),glb:glb(e)});
function subview(bytes){const a=new Uint8Array(bytes.length+9);a.fill(0xff);a.set(bytes,4);return a.subarray(4,4+bytes.length);}
function pack(map){let no=[0],dataOffsets=[0],ns=[],ds=[];for(const [n,b] of map){const q=enc(n);ns.push(...q);no.push(ns.length);ds.push(...new Uint8Array(b));dataOffsets.push(ds.length);}return [Uint8Array.from(ns),Uint32Array.from(no),Uint8Array.from(ds),Uint32Array.from(dataOffsets)];}
function requireApi(e,kind){
 const types=[typeof e.models.loadObj,typeof AssetRaw.prototype.load_obj];
 if(types.every(v=>v==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"only uniformly absent model OBJ bridge");
 const before=state(e);assert.throws(()=>e.models.loadObj(enc(OBJ),files()),TypeError);assert.deepEqual(state(e),before);
 mark({case:kind+"-absent",types,atomic:true,wire:hash(enc(OBJ))});assert.fail("R74_OBJ_SIDECARS_REQUIRED");
}
function readMesh(e,model,i){
 const id=model.find(NAMES[i]);assert.ok(Number.isInteger(id));const g=e.scene.getGeometries(id)[0];const m=e.scene.getMaterials(id)[0],q=e.geometries.readMesh(g);
 assert.deepEqual([...q.positions],POS[i]);assert.deepEqual([...q.indices],Array.from({length:POS[i].length/3},(_,j)=>j));assert.equal(q.topology,TOPO[i]);
 return {id,g,m};
}
function material(e,m){
 const a=e.materials.get(m);assert.deepEqual(a.baseColor,[.75,.5,.25,1]);assert.deepEqual(a.emissive,[.25,.125,.0625]);
 assert.deepEqual(a.baseColorUv,{scale:[2,.5],offset:[.125,.25],rotation:0});
 assert.deepEqual(a.emissiveUv,{scale:[1,1],offset:[.25,-.125],rotation:0});
 assert.deepEqual(a.normalUv,{scale:[1,1],offset:[0,0],rotation:0});
 const textures=[a.texture,a.emissiveTexture,a.normalTexture];assert.ok(textures.every(Number.isInteger));assert.equal(new Set(textures).size,3);
 for(const [id,pixels,space] of [[textures[0],DIFFUSE,"srgb"],[textures[1],EMISSIVE,"srgb"],[textures[2],NORMAL,"linear"]]){
   const t=e.textures.readPixels(id);assert.deepEqual([t.width,t.height],[2,2]);assert.deepEqual([...t.data],rgba(pixels));assert.equal(t.colorSpace,space);assert.equal(t.wrapU,"repeat");assert.equal(t.wrapV,"repeat");assert.equal(t.filter,"linear");assert.equal(t.linearLevelZero,false);
 }
 return textures;
}
function parseGlb(g){assert.equal(g.toString("ascii",0,4),"glTF");assert.equal(g.readUInt32LE(8),g.length);return JSON.parse(g.toString("utf8",20,20+g.readUInt32LE(12)));}
function glbTopology(g){const j=parseGlb(g);for(let i=0;i<3;i++){const n=j.nodes.find(n=>n.name===NAMES[i]);assert.ok(n);const p=j.meshes[n.mesh].primitives[0];assert.equal(p.mode??4,[4,1,0][i]);}assert.equal(j.animations?.length??0,0);return j;}
function checkWire(){const m=files();return {obj:hash(enc(OBJ)),mtl:hash(enc(MTL)),second:hash(enc(SECOND)),files:[...m].map(([k,v])=>[k,v.length,hash(v)])};}
function rawState(e){return {glb:Buffer.from(e.export_scene_glb(false)),lights:[...e.light_ids()]};}
test("R74 base entry remains model-free and ordinary CPU geometry",t=>{
 const e=make(t,Base);assert.equal(e.models,undefined);assert.equal(typeof BaseRaw.prototype.load_obj,"undefined");
 const g=e.geometries.create({positions:POS[0]}),m=e.materials.create({unlit:true,baseColor:[1,0,0,1]});e.scene.addMesh("base",g,m);
 const r=frame(e);assert.equal(r.length,W*H*4);assert.ok(r.some((v,i)=>i%4===0&&v===255));mark({case:"base",wire:checkWire(),rgba:hash(r),assetOnly:true});
});
test("R74 retained asset glTF local caller bytes and ownership control",async t=>{
 const e=make(t);const data=Buffer.alloc(36);POS[0].forEach((x,i)=>data.writeFloatLE(x,4*i));
 const doc={asset:{version:"2.0"},buffers:[{byteLength:36,uri:"old.bin"}],bufferViews:[{buffer:0,byteLength:36}],accessors:[{bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-.75,-.5,.25],max:[.75,.5,.25]}],meshes:[{primitives:[{attributes:{POSITION:0}}]}],nodes:[{name:"retained",mesh:0}],scenes:[{nodes:[0]}],scene:0};
 let reads=0;const m=await e.models.loadGltf(JSON.stringify(doc),uri=>{assert.equal(uri,"old.bin");reads++;return subview(data);},{name:"legacy",lights:false});
 assert.equal(reads,1);assert.ok(m instanceof Model);const id=m.find("retained"),g=e.scene.getGeometries(id)[0];assert.deepEqual([...e.geometries.readMesh(g).positions],POS[0]);
 const original=frame(e);assert.equal(original.length,W*H*4);assert.ok(original.some((v,i)=>i%4!==3&&v>0));m.remove();assert.throws(()=>e.geometries.readMesh(g));mark({case:"gltf-control",reads,rgba:hash(original),retired:true});
});
test("R74 caller-owned OBJ model, literal sidecars and actual CPU/GLB",t=>{
 const e=make(t);requireApi(e,"adopt");const raw=rawMake(t);const originalFetch=globalThis.fetch;let fetches=0;globalThis.fetch=()=>{fetches++;throw Error("unexpected OBJ fetch");};
 try{
  const bytes=subview(enc(OBJ)),map=files();for(const [k,v] of map)map.set(k,subview(v));
  Object.defineProperty(bytes,"byteLength",{value:1});
  const oldLights=e.lights.ids(),model=e.models.loadObj(bytes,map,{name:"Caller OBJ"});assert.ok(model instanceof Model);
  assert.deepEqual(model.clips,[]);assert.deepEqual(model.warnings,["unresolved material library: absent.mtl"]);assert.deepEqual(e.lights.ids(),oldLights);assert.equal(e.scene.get(model.root).name,"Caller OBJ");
  const ids=NAMES.map((_,i)=>readMesh(e,model,i));assert.equal(ids[0].m,model.material("Painted"));assert.equal(ids[1].m,ids[2].m);assert.equal(ids[1].m,model.material("Plain"));
  material(e,ids[0].m);
  const r=frame(e),g=glb(e);assert.equal(r.length,W*H*4);assert.ok(r.some((v,i)=>i%4!==3&&v>40));glbTopology(g);
  const rawId=raw.load_obj(enc(OBJ),...pack(files()),"Caller OBJ");
  assert.deepEqual([...raw.model_clips(rawId)],[]);assert.deepEqual(raw.model_material_names(rawId),["Painted","Plain"]);
  assert.deepEqual(Buffer.from(raw.render_cpu()),r);assert.deepEqual(Buffer.from(raw.export_scene_glb(false)),g);
  const re=make(t),roundtrip=re.models.loadGlb(g,{name:"roundtrip",lights:true});assert.deepEqual(roundtrip.clips,[]);glbTopology(glb(re));
  bytes.fill(0);for(const v of map.values())v.fill(0);map.clear();assert.deepEqual(frame(e),r);assert.deepEqual(glb(e),g);
  assert.equal(fetches,0);mark({case:"adopt",wire:checkWire(),rgba:hash(r),glb:hash(g),bytes:g.length,geometry:3,textures:3,owned:true,rawExact:true,fetches});
 }finally{globalThis.fetch=originalFetch;}
});
test("R74 caller input boundary and native invalid rows are atomic",t=>{
 const e=make(t);requireApi(e,"denials");const raw=rawMake(t);const before=state(e);const rawBefore=rawState(raw);const bytes=enc(OBJ);
 const original=AssetRaw.prototype.load_obj;let calls=0;AssetRaw.prototype.load_obj=function(...args){calls++;return original.apply(this,args);};
 try{
  const badKeys=[new Map([["",Uint8Array.of(0)]]),new Map([["\u0000",Uint8Array.of(0)]]),new Map([["\ud800",Uint8Array.of(0)]]),new Map([["x".repeat(4097),new Uint8Array()]]),new Map(Array.from({length:17},(_,i)=>[String(i).padStart(2,"0")+"q".repeat(4094),new Uint8Array()])),new Map(Array.from({length:257},(_,i)=>["k"+i,new Uint8Array()])),new Map([[1,new Uint8Array()]]),new Map([["x",{}]]),{get(){throw Error("map-like")}}];
  for(const m of badKeys){assert.throws(()=>e.models.loadObj(bytes,m));assert.deepEqual(state(e),before);}
  const detached=new ArrayBuffer(8);structuredClone(detached,{transfer:[detached]});
  for(const b of [null,{},new Uint16Array(2),detached,new Uint8Array((16<<20)+1)]){assert.throws(()=>e.models.loadObj(b,files()));assert.deepEqual(state(e),before);}
  const huge=new Map([["unused",new Uint8Array((32<<20)+1)]]);assert.throws(()=>e.models.loadObj(bytes,huge));assert.deepEqual(state(e),before);
  for(const options of [{lights:true},{materialVariant:0}]){assert.throws(()=>e.models.loadObj(bytes,files(),options));assert.deepEqual(state(e),before);}
  const stale=e.scene.addGroup("retired");e.scene.remove(stale);const afterRetired=state(e);assert.throws(()=>e.models.loadObj(bytes,files(),{parent:stale}));assert.equal(calls,0);assert.deepEqual(state(e),afterRetired);
  const packed=pack(files());let failures=0;
  for(const [source,params] of [[Uint8Array.of(255),packed],[bytes,[packed[0],Uint32Array.of(1),packed[2],packed[3]]]]){
   assert.throws(()=>raw.load_obj(source,...params,"invalid"));assert.deepEqual(rawState(raw),rawBefore);failures++;
  }
  const missing=files();missing.delete("./tile image.tga");
  assert.throws(()=>e.models.loadObj(bytes,missing));assert.deepEqual(state(e),afterRetired);
  const missingNative=pack(missing);assert.throws(()=>raw.load_obj(bytes,...missingNative,"missing"));assert.deepEqual(rawState(raw),rawBefore);failures++;
  const valid=e.models.loadObj(bytes,files());assert.ok(valid instanceof Model);mark({case:"denials",invalidMap:9,invalidSource:5,invalidCaps:1,invalidOptions:2,stale:true,rawDenials:failures,atomic:true,afterValid:true});
 }finally{AssetRaw.prototype.load_obj=original;}
});
test("R74 exact byte views, caller Map overrides, placement and model retirement",t=>{
 const e=make(t);requireApi(e,"lifetime");
 const parent=e.scene.addGroup("parent");const data=vm.runInNewContext("new Uint8Array("+JSON.stringify([...enc(OBJ)])+")");
 const map=vm.runInNewContext("new Map()");for(const [k,v] of files())Map.prototype.set.call(map,k,k==="second.mtl"?v.buffer.slice(v.byteOffset,v.byteOffset+v.byteLength):v);
 let overrides=0;map.get=()=>{overrides++;throw Error("caller get");};map[Symbol.iterator]=()=>{overrides++;throw Error("caller iterator");};map.forEach=()=>{overrides++;throw Error("caller callback");};
 const first=e.models.loadObj(data,map,{parent,name:"editable",position:[.125,0,0],visible:false});
 assert.equal(overrides,0);assert.equal(e.scene.get(first.root).parent,parent);assert.deepEqual(e.scene.get(first.root).transform.position,[.125,0,0]);assert.equal(e.scene.get(first.root).visible,false);e.scene.setVisible(first.root,true);
 const plate=readMesh(e,first,0);const textures=material(e,plate.m);const outside=e.scene.addMesh("outside",plate.g,plate.m);
 first.remove();assert.throws(()=>e.scene.get(first.root));assert.deepEqual(e.scene.getGeometries(outside),[plate.g]);for(const id of textures){assert.deepEqual(e.textures.size(id),[2,2]);assert.throws(()=>e.textures.remove(id));}
 e.scene.remove(outside);e.geometries.remove(plate.g);e.materials.remove(plate.m);for(const id of textures){e.textures.remove(id);assert.throws(()=>e.textures.size(id));}
 const next=e.models.loadObj(enc(OBJ),files());assert.notEqual(next.root,first.root);assert.throws(()=>first.material("Painted"));
 const doomed=make(t);let rawCalls=0;const original=AssetRaw.prototype.load_obj;AssetRaw.prototype.load_obj=function(...args){rawCalls++;return original.apply(this,args);};
 try{const opts={get name(){doomed.dispose();return "doomed";}};assert.throws(()=>doomed.models.loadObj(enc(OBJ),files(),opts));assert.equal(rawCalls,0);}finally{AssetRaw.prototype.load_obj=original;}
 mark({case:"lifetime",view:true,mapOverrides:overrides,placement:true,external:true,retired:true,disposedRawCalls:0});
});
