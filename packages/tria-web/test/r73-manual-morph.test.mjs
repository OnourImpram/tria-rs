// R73 prospective authored model morph sliders; no external model download.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base, initTriaSync as initBase} from "../src/index.ts";
import {Model, TriaEngine as Asset, initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const DOC='{"asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_unlit"],"buffers":[{"byteLength":132,"uri":"morph.bin"}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":36},{"buffer":0,"byteOffset":108,"byteLength":8},{"buffer":0,"byteOffset":116,"byteLength":16}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.25,0],"max":[0.375,0.375,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3","min":[0.5,0,0],"max":[0.5,0,0]},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC3","min":[0,0.5,0],"max":[0,0.5,0]},{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":4,"type":"SCALAR"}],"materials":[{"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"extensions":{"KHR_materials_unlit":{}}}],"meshes":[{"weights":[0.25,0.75],"primitives":[{"attributes":{"POSITION":0},"material":0,"targets":[{"POSITION":1},{"POSITION":2}]}]}],"nodes":[{"name":"A","mesh":0,"translation":[-1,0,0]},{"name":"B","mesh":0,"translation":[1,0,0],"weights":[0.75,0.25]}],"scenes":[{"nodes":[0,1]}],"scene":0,"animations":[{"name":"Shape","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"weights"}}]}]}';
const VALUES=[-0.375,-0.25,0,0.375,-0.25,0,-0.125,0.375,0,0.5,0,0,0.5,0,0,0.5,0,0,0,0.5,0,0,0.5,0,0,0.5,0,0,1,0,0,1,1];
const bytes=Buffer.alloc(VALUES.length*4);VALUES.forEach((v,i)=>bytes.writeFloatLE(v,4*i));
const W=96,H=72,A=[.25,.75],B=[.75,.25],EDIT=[.875,.125],HALF=[.5,.5];
const RAW=["model_morph_weights","set_model_morph_weights"],PUBLIC=["getMorphWeights","setMorphWeights"];
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R73_MANUAL_MORPH "+JSON.stringify(o));
const capture=e=>Buffer.from(e.renderCpu());
function make(t,Engine=Asset){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
async function load(e,name="ours"){
 let reads=0;const m=await e.models.loadGltf(DOC,uri=>{reads++;assert.equal(uri,"morph.bin");return new Uint8Array(bytes);},{name,lights:false});
 assert.equal(reads,1);assert.ok(m instanceof Model);assert.deepEqual(m.clips,[{name:"Shape",duration:1}]);
 const a=m.find("A"),b=m.find("B");assert.ok(Number.isInteger(a)&&Number.isInteger(b));return {m,a,b};
}
function baked(t,wa,wb){
 const e=make(t,Base),mat=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
 for(const [x,w] of [[-1,wa],[1,wb]]){
  const dx=x+.5*w[0],dy=.5*w[1];
  const g=e.geometries.create({positions:[dx-.375,dy-.25,0,dx+.375,dy-.25,0,dx-.125,dy+.375,0],indices:[0,1,2]});
  e.scene.addMesh("baked",g,mat);
 }
 return capture(e);
}
function expected(x,w){const dx=x+.5*w[0],dy=.5*w[1];return [dx-.375,dy-.25,0,dx+.375,dy+.375,0];}
function near(a,b){assert.equal(a.length,b.length);a.forEach((v,i)=>assert.ok(Number.isFinite(v)&&Math.abs(v-b[i])<2e-5,`${a} != ${b}`));}
function pose(t,e,a,b,wa,wb){
 assert.deepEqual(e.scene.getGeometries(a),e.scene.getGeometries(b));
 for(const [n,x,w] of [[a,-1,wa],[b,1,wb]]){
  const box=e.scene.worldBounds(n);near([...box.min,...box.max],expected(x,w));
  const px=x+.5*w[0]-.125/3,py=.5*w[1]-.125/3,f=4*Math.tan(.9/2);
  assert.equal(e.pick(px/(f*W/H),py/f)?.nodeId,n);
 }
 const rgba=capture(e);assert.equal(rgba.length,W*H*4);assert.deepEqual([...rgba.subarray(0,4)],[0,0,0,255]);
 assert.ok(rgba.some((v,i)=>i%4===0&&v===255));assert.deepEqual(rgba,baked(t,wa,wb));return rgba;
}
function exported(e,wa,wb){
 const glb=Buffer.from(e.exportGlb({camera:false,animations:true}));
 assert.equal(glb.toString("ascii",0,4),"glTF");assert.equal(glb.readUInt32LE(8),glb.length);
 const n=glb.readUInt32LE(12),doc=JSON.parse(glb.toString("utf8",20,20+n)),bin=glb.subarray(28+n);
 for(const [name,w] of [["A",wa],["B",wb]])assert.deepEqual(doc.nodes.find(n=>n.name===name).weights,w);
 assert.equal(doc.animations.length,1);const clip=doc.animations[0];assert.equal(clip.name,"Shape");assert.equal(clip.channels.length,1);
 assert.equal(doc.nodes[clip.channels[0].target.node].name,"A");assert.equal(clip.channels[0].target.path,"weights");
 const s=clip.samplers[clip.channels[0].sampler];assert.equal(s.interpolation,"LINEAR");
 const read=i=>{const a=doc.accessors[i],v=doc.bufferViews[a.bufferView];assert.equal(a.componentType,5126);assert.equal(a.type,"SCALAR");return Array.from({length:a.count},(_,j)=>bin.readFloatLE((v.byteOffset??0)+(a.byteOffset??0)+4*j));};
 assert.deepEqual(read(s.input),[0,1]);assert.deepEqual(read(s.output),[0,0,1,1]);return glb;
}
function state(e,m){return {ids:e.scene.ids(),stats:e.telemetry(),clock:m.time,playing:m.playing,glb:Buffer.from(e.exportGlb({camera:false,animations:true}))};}
async function control(t){
 const e=make(t),{m,a,b}=await load(e),rest=pose(t,e,a,b,A,B);exported(e,A,B);
 m.play(0,{loop:"once",time:.5,speed:0});const half=pose(t,e,a,b,HALF,B);assert.notDeepEqual(half,rest);exported(e,HALF,B);
 m.stop();assert.deepEqual(pose(t,e,a,b,A,B),rest);
 return {e,m,a,b,rest,gold:{restA:A,restB:B,half:HALF,restBounds:[expected(-1,A),expected(1,B)],halfBounds:[expected(-1,HALF),expected(1,B)],restRgba:hash(rest),halfRgba:hash(half),bytes:rest.length}};
}
function requireApi(f,kind){
 const {e,m,a,gold}=f,types=[...PUBLIC.map(n=>typeof m[n]),...RAW.map(n=>typeof AssetRaw.prototype[n])];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,Array(4).fill("undefined"),"only uniformly absent Model morph bridge");
 const before=state(e,m);assert.throws(()=>m[PUBLIC[0]](a),TypeError);assert.deepEqual(state(e,m),before);assert.deepEqual(capture(e),f.rest);
 mark({case:kind+"-absent",gold,types,unchanged:true});assert.fail("R73_MANUAL_MORPH_REQUIRED");
}
test("R73 base ordinary CPU and no asset Model methods",t=>{
 const e=make(t,Base);assert.equal(e.models,undefined);assert.deepEqual(RAW.map(n=>typeof BaseRaw.prototype[n]),["undefined","undefined"]);
 const b=baked(t,A,B);assert.equal(b.length,W*H*4);mark({case:"base",rgba:hash(b),bytes:b.length,assetOnly:true});
});
test("R73 existing model rest, clip, baked pose and GLB controls",async t=>{
 const f=await control(t);mark({case:"control",gold:f.gold,shared:true,clips:true,baked:true});
});
test("R73 manual Model morph edit ownership, peer and playback",async t=>{
 const f=await control(t),{e,m,a,b}=f;requireApi(f,"edit");
 const snapshot=m.getMorphWeights(a);assert.ok(snapshot instanceof Float32Array);assert.deepEqual([...snapshot],A);
 snapshot[0]=0;assert.deepEqual([...m.getMorphWeights(a)],A);
 const before=state(e,m),input=[...EDIT];assert.equal(m.setMorphWeights(a,input),m);input[0]=0;
 assert.deepEqual([...m.getMorphWeights(a)],EDIT);assert.deepEqual([...m.getMorphWeights(b)],B);
 const after=state(e,m);assert.deepEqual(after.stats,before.stats);assert.deepEqual(after.ids,before.ids);assert.equal(after.clock,before.clock);
 const edited=pose(t,e,a,b,EDIT,B);assert.notDeepEqual(edited,f.rest);exported(e,EDIT,B);
 m.stop();assert.deepEqual([...m.getMorphWeights(a)],EDIT);
 m.play(0,{loop:"once",time:.5,speed:0});assert.deepEqual([...m.getMorphWeights(a)],HALF);pose(t,e,a,b,HALF,B);
 m.stop();assert.deepEqual([...m.getMorphWeights(a)],A);assert.deepEqual(pose(t,e,a,b,A,B),f.rest);
 mark({case:"edit",gold:f.gold,editedRgba:hash(edited),owned:true,peer:true,noRender:true,glb:true,handoff:true});
});
test("R73 Model morph boundary rejects atomic incompatible edits",async t=>{
 const f=await control(t),{e,m,a,b}=f;requireApi(f,"denials");
 const other=await load(e,"other");e.scene.setVisible(other.m.root,false);
 const stale=e.scene.addGroup("retired",{parent:m.root});e.scene.remove(stale);assert.deepEqual(pose(t,e,a,b,A,B),f.rest);
 const before=state(e,m),bad=[[],[0],[0,0,0],[NaN,0],[Infinity,0],[-.125,0],[1.125,0]];
 for(const w of bad)assert.throws(()=>m.setMorphWeights(a,w));
 for(const n of [m.root,stale,other.a]){assert.throws(()=>m.getMorphWeights(n));assert.throws(()=>m.setMorphWeights(n,EDIT));}
 assert.deepEqual(state(e,m),before);assert.deepEqual(pose(t,e,a,b,A,B),f.rest);
 m.play(0,{loop:"once",speed:0,time:.5});assert.throws(()=>m.setMorphWeights(a,EDIT));assert.deepEqual([...m.getMorphWeights(a)],HALF);
 m.stop(.25);assert.equal(m.playing,null);assert.throws(()=>m.setMorphWeights(a,EDIT));assert.deepEqual([...m.getMorphWeights(a)],HALF);
 e.update(.25);assert.equal(m.setMorphWeights(a,new Float32Array(EDIT)),m);assert.deepEqual([...m.getMorphWeights(a)],EDIT);
 const g=e.geometries.create({positions:[-.1,-.1,0,.1,-.1,0,0,.1,0]});
 e.scene.setMesh(a,g,e.scene.getMaterials(a)[0]);assert.throws(()=>m.getMorphWeights(a));assert.throws(()=>m.setMorphWeights(a,EDIT));
 mark({case:"denials",gold:f.gold,invalidWeights:7,invalidOwner:3,activeAndFading:true,replaced:true,noPartialCommit:true});
});
test("R73 Model morph caller arrays are checked once and disposal is guarded",async t=>{
 const f=await control(t),{m,a}=f;requireApi(f,"boundary");
 let calls=0,reads=[0,0],iterator=0;
 const original=AssetRaw.prototype[RAW[1]];AssetRaw.prototype[RAW[1]]=function(...args){calls++;return original.apply(this,args);};
 try{
  const bad=[null,{},[0,".5"],[0,1e100],[1n,0],{length:2,0:0}];
  for(const v of bad)assert.throws(()=>m.setMorphWeights(a,v),TypeError);assert.equal(calls,0);
  const v=[0,0];for(let i=0;i<2;i++)Object.defineProperty(v,i,{get(){reads[i]++;return reads[i]===1?EDIT[i]:-1;}});
  v[Symbol.iterator]=function(){iterator++;throw Error("caller iterator used");};
  m.setMorphWeights(a,v);assert.deepEqual(reads,[1,1]);assert.equal(iterator,0);assert.deepEqual([...m.getMorphWeights(a)],EDIT);assert.equal(calls,1);
  const owned=await control(t);const doom=[0,0];Object.defineProperty(doom,0,{get(){owned.e.dispose();return .5;}});
  assert.throws(()=>owned.m.setMorphWeights(owned.a,doom),/disposed/);assert.equal(calls,1);assert.throws(()=>owned.m.getMorphWeights(owned.a),/disposed/);
 }finally{AssetRaw.prototype[RAW[1]]=original;}
 mark({case:"boundary",gold:f.gold,invalidJs:6,invalidRawCalls:0,readOnce:true,iteratorRead:0,reentrantDisposeRawCalls:0});
});
