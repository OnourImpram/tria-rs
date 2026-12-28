// Test-only R87 asset-entry bounded mixer-action introspection.
// GLB independently authored; existing primary getters are not changed.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import vm from "node:vm";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,Model,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const SOURCE="{\"asset\":{\"version\":\"2.0\",\"generator\":\"Tria R87 literal action clocks\"},\"buffers\":[{\"byteLength\":72}],\"bufferViews\":[{\"buffer\":0,\"byteOffset\":0,\"byteLength\":8},{\"buffer\":0,\"byteOffset\":8,\"byteLength\":24},{\"buffer\":0,\"byteOffset\":32,\"byteLength\":24},{\"buffer\":0,\"byteOffset\":56,\"byteLength\":4},{\"buffer\":0,\"byteOffset\":60,\"byteLength\":12}],\"accessors\":[{\"bufferView\":0,\"componentType\":5126,\"count\":2,\"type\":\"SCALAR\",\"min\":[0],\"max\":[2]},{\"bufferView\":1,\"componentType\":5126,\"count\":2,\"type\":\"VEC3\"},{\"bufferView\":2,\"componentType\":5126,\"count\":2,\"type\":\"VEC3\"},{\"bufferView\":3,\"componentType\":5126,\"count\":1,\"type\":\"SCALAR\",\"min\":[0],\"max\":[0]},{\"bufferView\":4,\"componentType\":5126,\"count\":1,\"type\":\"VEC3\"}],\"nodes\":[{\"name\":\"Panel\"}],\"scenes\":[{\"nodes\":[0]}],\"scene\":0,\"animations\":[{\"name\":\"A\",\"samplers\":[{\"input\":0,\"output\":1,\"interpolation\":\"LINEAR\"}],\"channels\":[{\"sampler\":0,\"target\":{\"node\":0,\"path\":\"translation\"}}]},{\"name\":\"B\",\"samplers\":[{\"input\":0,\"output\":2,\"interpolation\":\"LINEAR\"}],\"channels\":[{\"sampler\":0,\"target\":{\"node\":0,\"path\":\"translation\"}}]},{\"name\":\"C\",\"samplers\":[{\"input\":3,\"output\":4,\"interpolation\":\"LINEAR\"}],\"channels\":[{\"sampler\":0,\"target\":{\"node\":0,\"path\":\"translation\"}}]}]}";
const WORDS=[0,2,0,0,0,8,0,0,0,0,0,0,4,0,0,0,0,1];
const API="getAnimationActions",RAW="model_action_snapshot",W=96,H=72,CAP=4096;
const MAX=Math.fround(3.4028234663852886e38);
const pair=b=>({bytes:b.length,sha256:createHash("sha256").update(b).digest("hex")});
const mark=x=>console.log("R87_ACTION_WEB "+JSON.stringify(x));
const wire=()=>{
  const j=Buffer.from(SOURCE),p=Buffer.alloc(Math.ceil(j.length/4)*4,32);j.copy(p);
  const b=Buffer.alloc(WORDS.length*4);WORDS.forEach((v,i)=>b.writeFloatLE(v,i*4));
  const out=Buffer.alloc(28+p.length+b.length);out.write("glTF");out.writeUInt32LE(2,4);out.writeUInt32LE(out.length,8);
  out.writeUInt32LE(p.length,12);out.write("JSON",16);p.copy(out,20);
  out.writeUInt32LE(b.length,20+p.length);out.write("BIN\0",24+p.length);b.copy(out,28+p.length);
  assert.deepEqual(pair(j),{bytes:1210,sha256:"66ed5c5263f86a7965fd3dee118aca1b93661e7df2e46d159b091133d4bb6d7e"});
  assert.deepEqual(pair(out),{bytes:1312,sha256:"0dbc67ec02281f85f40d57ef2225ee0c1c885f08f021115dae298a75c5e8857f"});
  return out;
};
const literal=()=>{const b=Buffer.alloc(W*H*4);for(let i=3;i<b.length;i+=4)b[i]=255;b[(H/2*W+W/2)*4]=255;return b;};
const GOLD={wire:{bytes:1312,sha256:"0dbc67ec02281f85f40d57ef2225ee0c1c885f08f021115dae298a75c5e8857f"},rgba:{bytes:27648,sha256:"f567ef966b721e38ad56298dbf38bab39d7344a50b8429ad31a5927257f63540"}};
function marker(e){
  e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  const g=e.geometries.create({positions:[0,0,0],indices:[0],normals:[0,0,1],topology:"points"}),m=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  e.scene.addMesh("visible red marker",g,m);assert.deepEqual(Buffer.from(e.renderCpu()),literal());
}
function make(t){
  const e=new Asset(W,H);t.after(()=>e.dispose());marker(e);const src=wire(),m=e.models.loadGlb(src,{name:"R87 action fixture",lights:false});src.fill(0);
  const n=m.find("Panel");assert.notEqual(n,undefined);assert.ok(m instanceof Model);assert.deepEqual(m.clips,[{name:"A",duration:2},{name:"B",duration:2},{name:"C",duration:0}]);
  const state=()=>({json:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),active:Buffer.from(e.exportGlb({camera:true})),telemetry:e.telemetry(),camera:e.camera.get(),ids:e.scene.ids()});
  const primary=()=>{const p=m.playing;if(p===null){assert.equal(m.time,0);assert.equal(m.speed,0);return [];}return [["A","B","C"].indexOf(p.name),m.time,m.speed];};
  return {e,m,n,state,primary,pose:()=>[...e.scene.getTransform(n).position],frame:()=>Buffer.from(e.renderCpu()),play:(...args)=>m.play(...args),stop:f=>m.stop(f),tick:d=>e.update(d),pause:()=>{m.speed=-0;}};
}
function rawMake(t){
 const e=new AssetRaw(W,H);t.after(()=>e.free());e.set_camera_with_up(Float32Array.of(0,0,8),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.25,32);
 e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));
 const g=e.create_geometry(Float32Array.of(0,0,0),Uint32Array.of(0),Float32Array.of(0,0,1),undefined,undefined,undefined,undefined,"points");
 const mat=e.set_material(undefined,"unlit,baseColor",Float64Array.of(1,1,0,0,1));
 e.add_node("visible red marker",undefined,g,mat,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);
 const m=e.load_glb(wire(),"R87 action fixture",false),n=e.find_nodes("Panel",e.model_root(m))[0];assert.notEqual(n,undefined);
 assert.deepEqual(e.model_clips(m),["A","B","C"]);assert.deepEqual([...e.model_durations(m)],[2,2,0]);
 return {e,m,n,state:()=>({json:e.export_scene_json(),glb:Buffer.from(e.export_scene_glb(false)),active:Buffer.from(e.export_scene_glb(true)),telemetry:e.telemetry_json(),camera:[...e.camera_values()]}),
  primary:()=>[...e.clip_state(m)],pose:()=>[...e.node_local_to_world(n,Float32Array.of(0,0,0))],frame:()=>Buffer.from(e.render_cpu()),
  play:(id,{loop="repeat",speed=1,time=0,fade=0}={})=>e.play_clip_at(m,id,loop,speed,time,fade),stop:f=>e.stop_clips(m,f),tick:d=>e.update(d),pause:()=>e.set_clip_state(m,2.75,-0)};
}
const A=(weight,goal,moving,primary,loop=1,time=.25,sample=.25,speed=0)=>[0,time,sample,2,speed,loop,weight,goal,moving,primary];
const B=(weight,goal,moving,primary)=>[1,.5,.5,2,0,0,weight,goal,moving,primary];
const C=[2,0,0,0,MAX,1,1,1,0,1];
function drive(f,visit=()=>{}){
 const actual=[];
 const at=(name,pose,words)=>{
   const primary=[];for(let i=0;i<words.length;i+=10)if(words[i+9]===1)primary.push(words[i],words[i+1],words[i+4]);
   const p=f.primary(),v=f.pose();assert.deepEqual(p,primary,name);assert.deepEqual(v,pose,name);assert.deepEqual(f.frame(),literal(),name);
   actual.push({name,primary:p,pose:v});visit(name,words);
 };
 const tick=(dt,move)=>assert.equal(f.tick(dt),move);
 at("idle",[0,0,0],[]);
 f.play(0,{loop:"repeat",speed:0,time:.25});at("a",[1,0,0],A(1,1,0,1));
 f.play(1,{loop:"once",speed:0,time:.5,fade:1});at("cross",[1,0,0],[...A(1,0,1,0),...B(0,1,1,1)]);
 tick(.25,true);at("quarter",[.75,.25,0],[...A(.75,0,1,0),...B(.25,1,1,1)]);
 f.stop(1);at("stop",[.75,.25,0],[...A(.75,0,1,0),...B(.25,0,1,0)]);
 tick(.25,true);at("stop-quarter",[.5,0,0],A(.5,0,1,0));tick(.5,false);at("drain",[0,0,0],[]);
 f.play(0,{speed:0,time:.25,fade:1});at("zero-in",[0,0,0],A(0,1,1,1));f.stop(1);at("zero-out",[0,0,0],A(0,0,0,0));tick(0,false);at("zero-pruned",[0,0,0],[]);
 f.play(0,{loop:"pingpong",speed:-1,time:2**24+3.25});at("ping",[3,0,0],A(1,1,1,1,2,3.25,.75,-1));tick(.5,true);at("ping-step",[5,0,0],A(1,1,1,1,2,2.75,1.25,-1));
 f.pause();at("paused",[5,0,0],A(1,1,0,1,2,2.75,1.25,-0));
 f.play(0,{loop:"once",speed:1,time:2});tick(0,false);at("once-end",[8,0,0],A(1,1,0,1,0,2,2,1));
 f.play(0,{loop:"once",speed:-1,time:0});tick(0,false);at("once-start",[0,0,0],A(1,1,0,1,0,0,0,-1));
 f.play(2,{speed:MAX,time:1e100});at("zero-duration",[0,0,1],C);tick(MAX,false);at("zero-duration-tick",[0,0,1],C);
 f.stop(0);at("reset",[0,0,0],[]);
 f.play(0,{loop:"once",speed:0,time:.25});f.play(1,{loop:"once",speed:0,time:.5,fade:1});tick(.25,true);at("interrupt",[.75,.25,0],[...A(.75,0,1,0,0),...B(.25,1,1,1)]);
 f.play(0,{speed:0,time:.5,fade:1});at("replay-a",[1.5,.25,0],[...B(.25,0,1,0),...A(.75,1,1,1,1,.5,.5)]);
 tick(.125,true);at("replay-step",[1.75,.125,0],[...B(.125,0,1,0),...A(.875,1,1,1,1,.5,.5)]);
 assert.equal(actual.length,21);return actual;
}
const objects=words=>{
 const out=[];
 for(let i=0;i<words.length;i+=10){const [clipIndex,time,sampleTime,duration,speed,loop,weight,targetWeight,moving,primary]=words.slice(i,i+10);out.push({clipIndex,time,sampleTime,duration,speed,loop:["once","repeat","pingpong"][loop],weight,targetWeight,moving:!!moving,primary:!!primary});}
 return out;
};
function required(f,kind){
 const types=[typeof f.m[API],typeof AssetRaw.prototype[RAW]];
 if(types.every(v=>v==="function"))return;
 assert.deepEqual(types,["undefined","undefined"],"sole missing public/raw asset API");
 const prior=f.state();assert.throws(()=>f.m[API](CAP),TypeError);assert.deepEqual(f.state(),prior);assert.deepEqual(f.frame(),literal());
 mark({case:kind+"-absent",gold:GOLD,types,unchanged:true,errorClass:"TypeError"});assert.fail("R87_MODEL_ACTIONS_REQUIRED");
}
const rawQuery=(f,cap)=>f.e[RAW](f.m,cap);
const check=(f,words,raw=false)=>{
 const prior=f.state(),cap=words.length/10,actual=raw?rawQuery(f,cap):f.m[API](cap);
 assert.deepEqual(raw?[...actual]:actual,raw?words:objects(words));
 assert.deepEqual(raw?[...rawQuery(f,CAP)]:f.m[API](CAP),raw?words:objects(words));if(cap)assert.throws(()=>raw?rawQuery(f,cap-1):f.m[API](cap-1));
 assert.deepEqual(f.state(),prior);return actual;
};
test("R87 retained primary-only getters and all actual fade poses",t=>{
 const f=make(t),actual=drive(f);assert.equal(Object.is(actual.find(x=>x.name==="paused").primary[2],-0),true);
 mark({case:"control",gold:GOLD,rows:actual,pausedSignedZero:true,frameExact:true,primaryGetterOriginal:true});
});
test("R87 retained model identity and base entry absent assets",t=>{
 const f=make(t),other=f.e.models.loadGlb(wire(),{lights:false});assert.notEqual(other.root,f.m.root);
 f.m.play(0,{speed:0,time:.25});assert.deepEqual(f.pose(),[1,0,0]);assert.equal(other.playing,null);assert.equal(other.time,0);assert.equal(other.speed,0);
 f.m.remove();assert.throws(()=>f.m.playing);assert.equal(other.playing,null);assert.deepEqual(f.frame(),literal());
 const base=new Base(W,H);t.after(()=>base.dispose());assert.equal(base.models,undefined);assert.equal(typeof BaseRaw.prototype[RAW],"undefined");
 mark({case:"control-identity",gold:GOLD,baseNotAssets:true,independentModels:true,stalePrimaryDenied:true,frameExact:true});
});
test("R87 crossfade, stopped retained actions and clocks through raw plus wrapper",t=>{
 const f=make(t);required(f,"timeline");const w=[],wr=drive(f,(name,words)=>{const actual=check(f,words);w.push({name,actions:actual});});
 const raw=rawMake(t),pack=[],rr=drive(raw,(name,words)=>{const actual=check(raw,words,true);pack.push({name,words:[...actual]});actual.fill(123);assert.deepEqual([...rawQuery(raw,CAP)],words);});
 assert.deepEqual(wr,rr);assert.equal(Object.is(pack.find(x=>x.name==="paused").words[4],-0),true);assert.equal(Object.is(w.find(x=>x.name==="paused").actions[0].speed,-0),true);
 assert.deepEqual(w.map(x=>({name:x.name,actions:x.actions})),pack.map(x=>({name:x.name,actions:objects(x.words)})));
 mark({case:"timeline",gold:GOLD,packetWords:10,packets:pack,wrapperRows:21,pausedSignedZero:true,ownedRaw:true,noRenderQuery:true,frameExact:true});
});
test("R87 exact explicit cap, idle zero and stale model denials",t=>{
 const f=make(t);required(f,"caps");assert.deepEqual(f.m[API](0),[]);assert.deepEqual(f.m[API](CAP),[]);const old=f.state();
 for(const cap of [CAP+1,0xffffffff])assert.throws(()=>f.m[API](cap));assert.deepEqual(f.state(),old);
 f.m.play(0,{speed:0,time:.25});assert.deepEqual(f.m[API](1),objects(A(1,1,0,1)));assert.throws(()=>f.m[API](0));f.m.play(1,{loop:"once",speed:0,time:.5,fade:1});
 const prior=f.state();for(const cap of [0,1])assert.throws(()=>f.m[API](cap));assert.deepEqual(f.m[API](2),objects([...A(1,0,1,0),...B(0,1,1,1)]));assert.deepEqual(f.state(),prior);
 const raw=rawMake(t);assert.deepEqual([...rawQuery(raw,0)],[]);assert.throws(()=>rawQuery(raw,CAP+1));assert.throws(()=>raw.e[RAW](0xffffffff,CAP));raw.e.remove_node(raw.e.model_root(raw.m));assert.throws(()=>rawQuery(raw,CAP));
 const other=f.e.models.loadGlb(wire(),{lights:false});assert.deepEqual(other[API](0),[]);f.m.remove();assert.throws(()=>f.m[API](CAP));assert.deepEqual(other[API](0),[]);assert.deepEqual(f.frame(),literal());
 mark({case:"caps",gold:GOLD,zeroIdle:true,capInclusive:true,nonemptyZeroDenied:true,twoCapOneDenied:true,upperDenied:true,rawStale:true,independentModel:true,frameExact:true});
});
test("R87 genuinely owned action objects and no cached clip authority",t=>{
 const f=make(t);required(f,"ownership");f.m.play(0,{speed:0,time:.25});
 const prior=f.state(),got=f.m[API](1),before=structuredClone(got);assert.deepEqual(got,objects(A(1,1,0,1)));
 try{got[0].weight=.125;got[0].duration=999;got.push({});}catch{/* frozen plain owned result also valid */}
 f.m.clips[0].duration=777;f.m.clips[0].name="tampered cached label";assert.equal(f.m.clips[0].duration,777);
 assert.deepEqual(f.m[API](1),before);assert.deepEqual(f.state(),prior);
 const retained=f.m[API](1);f.m.play(1,{loop:"once",speed:0,time:.5,fade:1});f.e.update(.25);assert.deepEqual(retained,before);
 f.e.dispose();assert.deepEqual(retained,before);
 mark({case:"ownership",gold:GOLD,cacheIgnored:true,ownedRecords:true,retainedAcrossTickAndDispose:true});
});
test("R87 hostile primitive cap validation before raw",t=>{
 const f=make(t);required(f,"inputs");f.m.play(0,{speed:0,time:.25});const prior=f.state(),original=AssetRaw.prototype[RAW];let calls=0,coercions=0;
 const hostile={valueOf(){coercions++;throw Error("coercion")},toString(){coercions++;throw Error("coercion")},[Symbol.toPrimitive](){coercions++;throw Error("coercion")}};
 const invalid=[undefined,null,-1,4097,1.5,NaN,Infinity,-Infinity,"1","",true,false,1n,Symbol("cap"),{},[],new Number(1),hostile,new Proxy({}, {get(){coercions++;throw Error("get")}})];
 try{AssetRaw.prototype[RAW]=function(...a){calls++;return original.apply(this,a);};for(const v of invalid){assert.throws(()=>f.m[API](v),Error);assert.deepEqual(f.state(),prior);}assert.equal(calls,0);assert.equal(coercions,0);assert.deepEqual(f.m[API](1),objects(A(1,1,0,1)));assert.equal(calls,1);}
 finally{AssetRaw.prototype[RAW]=original;}
 mark({case:"inputs",gold:GOLD,invalidJs:invalid.length,invalidRawCalls:0,coercions:0,validRawCalls:1});
});
test("R87 intrinsic nonshared Float64 packet and represented domain denials",t=>{
 const f=make(t);required(f,"packets");f.m.play(0,{speed:0,time:.25});const prior=f.state(),original=AssetRaw.prototype[RAW],a=A(1,1,0,1);
 const set=(i,v)=>{const b=Float64Array.from(a);b[i]=v;return b};
 const detached=Float64Array.from(a);structuredClone(detached.buffer,{transfer:[detached.buffer]});
 const invalid=[null,undefined,Array.from(a),Float32Array.from(a),new DataView(new ArrayBuffer(80)),new Proxy(Float64Array.from(a),{}),new Float64Array(new SharedArrayBuffer(80)),detached,new Float64Array(9),new Float64Array(11),new Float64Array(20),
  set(0,-1),set(0,1.5),set(0,2**32),set(1,NaN),set(1,-.25),set(1,2.5),set(2,-.25),set(2,2.5),set(3,-1),set(3,Infinity),set(4,Infinity),set(5,3),set(5,.5),set(6,-.5),set(6,1.1),set(6,NaN),set(7,.5),set(8,2),set(9,.5),
  Float64Array.from([...A(.5,0,1,0),...A(.5,1,1,1)]),Float64Array.from([...A(.5,1,1,1),...B(.5,1,1,1)]),Float64Array.from(A(1,0,1,1)),Float64Array.from(A(1,1,0,0))];
 try{
  for(const v of invalid){AssetRaw.prototype[RAW]=()=>v;assert.throws(()=>f.m[API](2));assert.deepEqual(f.state(),prior);}
  AssetRaw.prototype[RAW]=()=>Float64Array.from([...A(.75,0,1,0),...B(.25,1,1,1)]);assert.throws(()=>f.m[API](1));assert.deepEqual(f.state(),prior);
  const foreign=vm.runInNewContext("new Float64Array([123,0,.25,.25,2,-0,1,1,1,0,1,456]).subarray(1,11)");let reads=0;
  for(const k of ["length","buffer","byteOffset","byteLength","slice","map","constructor",Symbol.toStringTag])Object.defineProperty(foreign,k,{get(){reads++;throw Error("hostile own metadata")}});
  AssetRaw.prototype[RAW]=()=>foreign;const x=f.m[API](1);assert.deepEqual(x,objects(A(1,1,0,1,1,.25,.25,-0)));assert.equal(Object.is(x[0].speed,-0),true);assert.equal(reads,0);
  AssetRaw.prototype[RAW]=()=>new Float64Array(0);assert.deepEqual(f.m[API](0),[]);
 }finally{AssetRaw.prototype[RAW]=original;}
 assert.deepEqual(f.state(),prior);assert.deepEqual(f.frame(),literal());
 mark({case:"packets",gold:GOLD,malformed:invalid.length+1,foreignOffsetOwned:true,signedZeroSpeed:true,hostileMetadataReads:0,emptyAllowed:true,atomic:true,frameExact:true});
});
test("R87 disposed owner and reentrant raw return stop before publication",t=>{
 const f=make(t);required(f,"lifetime");const original=AssetRaw.prototype[RAW];let calls=0;
 try{AssetRaw.prototype[RAW]=()=>{calls++;f.e.dispose();return Float64Array.from(A(1,1,0,1));};assert.throws(()=>f.m[API](1));assert.equal(calls,1);assert.throws(()=>f.m[API](1));assert.equal(calls,1);}
 finally{AssetRaw.prototype[RAW]=original;}
 mark({case:"lifetime",gold:GOLD,reentrantDisposedDenied:true,disposedRawCalls:0,rawReturnCalls:1});
});
