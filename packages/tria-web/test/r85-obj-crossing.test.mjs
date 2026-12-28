// Existing asset-capable Web OBJ path: test-first narrow proper crossing rejection.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {Model,TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const GOOD="mtllib palette.mtl\no Patch\nv 0 0 0 1 0 0\nv 2 0 0 0 1 0\nv 2 1 0 0 0 1\nv 0 1 0 1 1 1\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1 4/4/1\nl 1/1 3/3 2/2\np 2 4 2\n";
const MTL="newmtl Ink\nKd 0.25 0.5 0.75\nmap_Kd ./tile name.tga\n";
const TGA=Uint8Array.of(0,0,2,0,0,0,0,0,0,0,0,0,1,0,1,0,24,32,16,32,64);
const BAD="v 0 0 0\nv 1 1 0\nv 0 1 0\nv 1 0 0\nv 2 3 0\nf 1 2 3 4 5\n";
const LATE="mtllib palette.mtl\no Before\nv 0 0 0\nv 2 0 0\nv 0 1 0\nusemtl Ink\nf 1 2 3\no Cross\nv 0 0 0\nv 1 1 0\nv 0 1 0\nv 1 0 0\nv 2 3 0\nvt 0 0\nvt 0.25 0.25\nvt 0.5 0.5\nvt 0.75 0.75\nvt 1 1\nvn 0 0 1\nf -5/-5/1 -4/-4/1 \\\n -3/-3/1 -2/-2/1 -1/-1/1\n";
const CASES=[["plain",BAD,"OBJ",6],["late",LATE,"Cross",20]];
const CROSS=[0,0,0,1,1,0,0,1,0,1,0,0,2,3,0],IX=[4,0,1,1,2,3,1,3,4];
const W=48,H=40,enc=s=>new TextEncoder().encode(s),hex=b=>Buffer.from(b).toString("hex"),mark=o=>console.log("R85_OBJ_WEB "+JSON.stringify(o));
const files=()=>new Map([["palette.mtl",enc(MTL)],["./tile name.tga",TGA.slice()]]);
function pack(map){
 const names=[],nameOffsets=[0],data=[],dataOffsets=[0];
 for(const [key,value]of map){names.push(...enc(key));nameOffsets.push(names.length);data.push(...value);dataOffsets.push(data.length);}
 return [Uint8Array.from(names),Uint32Array.from(nameOffsets),Uint8Array.from(data),Uint32Array.from(dataOffsets)];
}
function make(t,Engine=Asset){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[1,.5,5],target:[1,.5,0],up:[0,1,0],fovY:.9,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function rawMake(t){
 const e=new AssetRaw(W,H);t.after(()=>e.free());
 e.set_camera_with_up(Float32Array.of(1,.5,5),Float32Array.of(1,.5,0),Float32Array.of(0,1,0),.9,.25,32);
 e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;
}
const glb=e=>hex(e.exportGlb({camera:false}));
const rawGlb=e=>hex(e.export_scene_glb(false));
function frame(e){const r=e.renderCpu();assert.equal(r.length,W*H*4);assert.ok(r.some((v,i)=>i%4!==3&&v>0));return hex(r);}
function rawFrame(e){const r=e.render_cpu();assert.equal(r.length,W*H*4);assert.ok(r.some((v,i)=>i%4!==3&&v>0));return hex(r);}
const state=e=>({ids:e.scene.ids(),lights:e.lights.ids(),telemetry:e.telemetry(),glb:glb(e)});
const rstate=e=>({nodes:[...e.find_nodes(undefined,undefined)],lights:[...e.light_ids()],glb:rawGlb(e)});
function wrappedLoad(e,source,name){return e.models.loadObj(enc(source),files(),{name});}
function rawLoad(e,source,name){return e.load_obj(enc(source),...pack(files()),name);}
function read(e,model){
 assert.ok(model instanceof Model);assert.deepEqual(model.warnings,[]);assert.deepEqual(model.clips,[]);
 const id=model.find("Patch");assert.ok(Number.isInteger(id));
 const gs=e.scene.getGeometries(id),ms=e.scene.getMaterials(id);assert.equal(gs.length,3);assert.equal(ms.length,3);
 // Direct authored wire and independent occurrence order. Preserve all three
 // topologies, not a broad repair of polygon or scene semantics.
 const p=[[0,0,0],[2,0,0],[2,1,0],[0,1,0]],uv=[[0,1],[1,1],[1,0],[0,0]],colors=[[1,0,0,1],[0,1,0,1],[0,0,1,1],[1,1,1,1]];
 const rows=[["triangles",[0,1,2,3],[3,0,1,1,2,3]],["lines",[0,2,1],[0,1,1,2]],["points",[1,3],[0,1,0]]];
 const data=gs.map((g,i)=>{
  const [topology,ids,indices]=rows[i],q=e.geometries.readAttributes(g);
  const positions=[...q.positions],normals=[...q.normals],uvs=[...q.uvs],rgba=[...q.colors],ix=[...q.indices];
  assert.equal(q.topology,topology);assert.deepEqual(positions,ids.flatMap(j=>p[j]));assert.deepEqual(ix,indices);
  assert.deepEqual(normals,ids.flatMap(()=>i===0?[0,0,1]:[0,0,0]));
  assert.deepEqual(uvs,ids.flatMap(j=>i===2?[0,0]:uv[j]));assert.deepEqual(rgba,ids.flatMap(j=>colors[j]));
  return {topology,positions,normals,uvs,rgba,indices:ix};
 });
 const material=e.materials.get(model.material("Ink"));assert.deepEqual(material.baseColor,[.25,.5,.75,1]);
 const pixels=e.textures.readPixels(material.texture);assert.deepEqual([pixels.width,pixels.height],[1,1]);assert.equal(pixels.colorSpace,"srgb");assert.deepEqual([...pixels.data],[64,32,16,255]);
 return {node:id,gs,ms,rows:data,pixels:[...pixels.data]};
}
function identity(e,model){const id=model.find("Patch");return {root:model.root,node:id,geometries:e.scene.getGeometries(id),materials:e.scene.getMaterials(id)};}
function rawIdentity(e,model){const root=e.model_root(model),nodes=[...e.find_nodes("Patch",root)];assert.equal(nodes.length,1);return {model,root,node:nodes[0],geometries:[...e.node_geometries(nodes[0])],materials:[...e.node_materials(nodes[0])]};}
function snapshot(e,raw,id){
 if(raw){
  const bytes=Buffer.from(e.geometry_mesh_snapshot(id,1024));assert.equal(bytes.length,108);assert.equal(bytes.readUInt32LE(0),0);assert.equal(bytes.readUInt32LE(4),5);assert.equal(bytes.readUInt32LE(8),9);
  const p=Array.from({length:15},(_,i)=>bytes.readFloatLE(12+4*i)),ix=Array.from({length:9},(_,i)=>bytes.readUInt32LE(72+4*i));
  assert.deepEqual(p,CROSS);assert.deepEqual(ix,IX);return {positions:p,indices:ix};
 }
 const q=e.geometries.readMesh(id);assert.equal(q.topology,"triangles");assert.deepEqual([...q.positions],CROSS);assert.deepEqual([...q.indices],IX);return {positions:[...q.positions],indices:[...q.indices]};
}

test("R85 base entry remains model-free and local geometry healthy",t=>{
 const e=make(t,Base);assert.equal(e.models,undefined);assert.equal(typeof BaseRaw.prototype.load_obj,"undefined");
 const g=e.geometries.create({positions:[0,0,0,2,0,0,0,1,0]}),m=e.materials.create({unlit:true,baseColor:[1,0,0,1]});e.scene.addMesh("base",g,m);
 const r=frame(e);mark({case:"base",rgba:r,glb:glb(e),assetOnly:true});
});
test("R85 existing caller-owned sidecars topology and raw exactness",t=>{
 const e=make(t),raw=rawMake(t),source=enc(GOOD),side=files();
 const model=e.models.loadObj(source,side,{name:"Retained"}),owned=read(e,model),r=frame(e),g=glb(e);
 const rawModel=rawLoad(raw,GOOD,"Retained");assert.deepEqual([...raw.model_material_names(rawModel)],["Ink"]);
 assert.equal(rawFrame(raw),r);assert.equal(rawGlb(raw),g);
 source.fill(0);for(const value of side.values())value.fill(0);side.clear();
 assert.deepEqual(read(e,model),owned);assert.equal(frame(e),r);assert.equal(glb(e),g);
 mark({case:"healthy",wire:{source:hex(enc(GOOD)),mtl:hex(enc(MTL)),tga:hex(TGA)},owned,rgba:r,glb:g,rawExact:true});
});
for(const isRaw of [false,true]){
 test("R85 "+(isRaw?"raw":"wrapper")+" proper crossings deny before adoption",t=>{
  let denied=0;
  for(const [name,source,nodeName,line]of CASES){
   const e=isRaw?rawMake(t):make(t),ref=isRaw?rawMake(t):make(t);
   const load=isRaw?rawLoad:wrappedLoad,draw=isRaw?rawFrame:frame,stat=isRaw?rstate:state,id=isRaw?rawIdentity:identity;
   const seed=load(e,GOOD,"Retained"),seedRef=load(ref,GOOD,"Retained");assert.deepEqual(id(e,seed),id(ref,seedRef));
   const rgba=draw(e);assert.equal(draw(ref),rgba);const before=stat(e);assert.deepEqual(stat(ref),before);
   let observed,err;
   try{observed=load(e,source,"Bad");}catch(error){err=error;}
   if(err!==undefined){
    assert.ok(err instanceof Error);assert.equal(err.message,"Wavefront line "+line+": self-intersecting polygon");
    assert.deepEqual(stat(e),before);assert.equal(draw(e),rgba);assert.equal(draw(ref),rgba);
    const next=id(e,load(e,GOOD,"Next"));assert.deepEqual(next,id(ref,load(ref,GOOD,"Next")));assert.deepEqual(stat(e),stat(ref));
    denied++;mark({case:(isRaw?"raw":"wrapper")+"-"+name,outcome:"denied",line,wire:hex(enc(source)),before,next,rgba,atomic:true});
   }else{
    const root=isRaw?e.model_root(observed):observed.root;
    const node=isRaw?e.find_nodes(nodeName,root)[0]:observed.find(nodeName);assert.ok(Number.isInteger(node));
    const gs=isRaw?[...e.node_geometries(node)]:e.scene.getGeometries(node);assert.equal(gs.length,1);
    const mesh=snapshot(e,isRaw,gs[0]),after=stat(e);assert.notDeepEqual(after,before);
    mark({case:(isRaw?"raw":"wrapper")+"-"+name,outcome:"accepted",wire:hex(enc(source)),root,node,geometry:gs[0],mesh,before,after,rgba});
   }
  }
  if(denied!==2)assert.fail("R85_OBJ_CROSSING_REQUIRED "+(isRaw?"raw":"wrapper"));
 });
}
