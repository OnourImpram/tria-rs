// R100 regular-light authored binding: independent native/SDK oracles, no GPU device.
// The raw contract under test is Float64Array [hasNode,node,hasShadow,near,bias].
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {initTriaSync as initBase, TriaEngine as BaseEngine} from "../src/index.ts";
import {initTriaSync as initAssets, TriaEngine as AssetEngine} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const API="getBinding", RAW="light_binding";
const POS=[1,2,3], POINT={position:POS,color:[.25,.5,1],intensity:2,range:1};
const SPOT={...POINT,direction:[0,0,-1],innerAngle:.125,outerAngle:.5};
const DIR={direction:[0,0,1]}, RECT={position:POS,width:2,height:3};
const s=(near,bias)=>({near:Math.fround(near),bias:Math.fround(bias)});
const binding=(node=null,shadow=null)=>({node,shadow});
const own=(e,id)=>e.lights[API](id);
const required=(e,Raw)=>{assert.equal(typeof e.lights[API],"function","R100_REQUIRED_SDK_API");assert.equal(typeof Raw.prototype[RAW],"function","R100_REQUIRED_RAW_API");};
const sha=v=>createHash("sha256").update(v).digest("hex");
const mark=(entry,caseName,value)=>console.log("R100_LIGHT_BINDING "+JSON.stringify({entry,case:caseName,...value}));
const state=e=>({json:e.exportSceneJson(),ids:e.lights.ids(),nodes:e.scene.ids(),telemetry:e.telemetry()});
function make(Engine,t){const e=new Engine(32,32);t.after(()=>e.dispose());e.lights.clearSun();return e;}
function fix(e){
 const n0=e.scene.addGroup("carrier A",{position:POS});
 const n1=e.scene.addGroup("carrier B",{position:POS});
 const p0=e.lights.addPoint({...POINT,node:n0});
 const d=e.lights.addDirectional({...DIR,node:n1});
 const p1=e.lights.addPoint({...POINT,node:n1});
 const r=e.lights.addRect({...RECT,node:n0});
 const p2=e.lights.addPoint({...POINT});
 const sp0=e.lights.addSpot({...SPOT,node:n1});
 const sp1=e.lights.addSpot({...SPOT});
 // Insertion order differs from light ordinal; kinds interleave public ids.
 e.lights.updatePoint(p2,{castShadow:{near:3.3,bias:-0}});
 e.lights.updatePoint(p0,{castShadow:{near:.8,bias:.02}});
 e.lights.updateSpot(sp1,{castShadow:{near:.7,bias:.03}});
 e.lights.updateSpot(sp0,{castShadow:{near:.6,bias:.04}});
 assert.deepEqual([n0,n1],[0,1]);assert.deepEqual(e.lights.ids(),[p0,d,p1,r,p2,sp0,sp1]);
 return {n0,n1,p0,d,p1,r,p2,sp0,sp1};
}
function oldValues(e,f){
 const {p0,p1,p2,d,r,sp0,sp1}=f;
 const expectedPoint={kind:"point",...POINT};
 const expectedSpot={kind:"spot",...SPOT};
 assert.deepEqual(e.lights.get(p0),expectedPoint);
 assert.deepEqual(e.lights.get(p1),expectedPoint);
 assert.deepEqual(e.lights.get(p2),expectedPoint);
 assert.deepEqual(e.lights.get(sp0),{...expectedSpot,direction:[-0,-0,-1]});
 assert.deepEqual(e.lights.get(sp1),expectedSpot);
 assert.deepEqual(e.lights.get(d),{kind:"directional",direction:[0,0,1],color:[1,1,1],intensity:1});
 assert.deepEqual(e.lights.get(r),{kind:"rect",position:POS,rotation:[0,0,0,1],color:[1,1,1],intensity:1,width:2,height:3});
 // JSON records are serialized light properties, not binding/ownership.
 const doc=JSON.parse(e.exportSceneJson());
 assert.deepEqual(doc.points.map(x=>x.cast_shadow??null),[{near:.8,bias:.02},null,{near:3.3,bias:0}]);
 assert.deepEqual(doc.spots.map(x=>x.cast_shadow??null),[{near:.6,bias:.04},{near:.7,bias:.03}]);
 assert.equal(e.telemetry().frame_count,0);
}
function expected(f){
 return [[f.p0,binding(f.n0,s(.8,.02))],[f.d,binding(f.n1)],[f.p1,binding(f.n1)],
 [f.r,binding(f.n0)],[f.p2,binding(null,s(3.3,-0))],[f.sp0,binding(f.n1,s(.6,.04))],[f.sp1,binding(null,s(.7,.03))]];
}
function query(e,rows){
 let before=state(e);const result=rows.map(([id,v])=>{const actual=own(e,id);assert.deepEqual(actual,v);return actual;});
 assert.deepEqual(state(e),before,"no implicit rendering, scene edit or id allocation");
 return result;
}
function stateOnly(e){return {ids:e.lights.ids(),nodes:e.scene.ids(),telemetry:e.telemetry()};}
function override(Raw,names,fn){
 const descriptors=names.map(name=>[name,Object.getOwnPropertyDescriptor(Raw.prototype,name)]);
 try{
  for(const [name,desc] of descriptors){assert.equal(typeof desc?.value,"function",name);Object.defineProperty(Raw.prototype,name,{...desc,value:fn(name,desc.value)});}
  return ()=>{for(const [name,desc] of descriptors)Object.defineProperty(Raw.prototype,name,desc);};
 } catch(err){for(const [name,desc] of descriptors)if(desc)Object.defineProperty(Raw.prototype,name,desc);throw err;}
}
const PACK=(node,shadow)=>Float64Array.of(node===null?0:1,node??0,shadow===null?0:1,shadow?.near??0,shadow?.bias??0);
for(const [entry,Engine,Raw] of [["CPU",BaseEngine,BaseRaw],["GPU-capable CPU",AssetEngine,AssetRaw]]) {
 test(entry+": old co-located identity and authored shadow controls",t=>{
  const e=make(Engine,t),f=fix(e);oldValues(e,f);
  const initial=state(e);e.scene.setPosition(f.n1,7,8,9);
  assert.deepEqual(e.lights.get(f.p0).position,POS);
  assert.deepEqual(e.lights.get(f.p1).position,[7,8,9]);
  assert.deepEqual(e.lights.get(f.p2).position,POS);
  e.scene.remove(f.n0);assert.deepEqual(e.lights.ids(),[f.d,f.p1,f.p2,f.sp0,f.sp1]);
  assert.throws(()=>e.lights.get(f.p0),/light/i);
  assert.deepEqual(JSON.parse(e.exportSceneJson()).points.map(x=>x.cast_shadow??null),[null,{near:3.3,bias:0}]);
  mark(entry,"old",{json:sha(initial.json),ids:initial.ids,nodes:initial.nodes,frame:e.telemetry().frame_count,indistinguishable:true,movementDistinct:true,removeDistinct:true});
 });
 test(entry+": owned binding snapshots, exact authored f32 and raw single-call packet",t=>{
  const e=make(Engine,t),f=fix(e);oldValues(e,f);required(e,Raw);
  const rows=expected(f),before=state(e);
  const first=query(e,rows),second=query(e,rows);
  assert.notStrictEqual(first[0],second[0]);assert.notStrictEqual(first[0].shadow,second[0].shadow);
  assert.notStrictEqual(first[4],second[4]);assert(Object.is(second[4].shadow.bias,-0));
  try{first[0].node=999;first[0].shadow.near=999;}catch(err){assert(err instanceof TypeError);}
  assert.deepEqual(query(e,rows),second);
  let calls=0;const seen=[];
  const restore=override(Raw,[RAW,"light_kind","light_values","light_resolved_values","attach_light","set_light_shadow","render_cpu","render_cpu_ptr","export_scene_json"],(name,original)=>function(...args){
   assert.equal(name,RAW,"binding must not resolve pose, export, edit or draw");
   calls++;const v=original.apply(this,args);assert(v instanceof Float64Array);
   const expectedRow=rows.find(([id])=>id===args[0])[1];
   assert.deepEqual(v,PACK(expectedRow.node,expectedRow.shadow));
   seen.push([...v].map(x=>Object.is(x,-0)?"-0":x));return v;
  });
  try{for(const [id,v] of rows)assert.deepEqual(own(e,id),v);}finally{restore();}
  assert.equal(calls,7);assert.deepEqual(state(e),before);
  mark(entry,"identity",{nodeZero:second[0].node,free:second[4].node,near:second[4].shadow.near,bias:"-0",calls,raw:seen});
 });
 test(entry+": per-kind compaction, shadow insertion order, rejections and detach",t=>{
  const e=make(Engine,t),f=fix(e);required(e,Raw);query(e,expected(f));const old=own(e,f.p0);
  const before=state(e);
  assert.throws(()=>e.lights.updatePoint(f.p1,{castShadow:true}),/point.*shadow|shadow.*point/i);
  assert.throws(()=>e.lights.updatePoint(f.p0,{castShadow:{near:-1,bias:0}}),/near/i);
  assert.throws(()=>e.lights.updateSpot(f.sp0,{castShadow:false,node:9999}),/node/i);
  assert.deepEqual(state(e),before);query(e,expected(f));
  e.lights.remove(f.p1);query(e,expected(f).filter(([id])=>id!==f.p1));
  e.lights.remove(f.p0);query(e,expected(f).filter(([id])=>id!==f.p0&&id!==f.p1));
  e.lights.remove(f.sp0);assert.deepEqual(own(e,f.sp1),binding(null,s(.7,.03)));
  for(const id of [f.p0,f.p1,f.sp0])assert.throws(()=>own(e,id),/light/i);
  e.lights.updatePoint(f.p2,{castShadow:false});assert.deepEqual(own(e,f.p2),binding());
  e.lights.updatePoint(f.p2,{castShadow:true,node:f.n0});assert.deepEqual(own(e,f.p2),binding(f.n0,s(.1,0)));
  const container=e.scene.addGroup("parent",{position:[4,0,0]});
  e.scene.setParent(f.n0,container);assert.deepEqual(own(e,f.p2),binding(f.n0,s(.1,0)));
  assert.deepEqual(e.lights.get(f.p2).position,[5,2,3]);
  e.lights.updatePoint(f.p2,{node:null});assert.deepEqual(own(e,f.p2),binding(null,s(.1,0)));
  assert.deepEqual(e.lights.get(f.p2).position,[5,2,3]);
  e.scene.remove(container);assert.deepEqual(own(e,f.p2),binding(null,s(.1,0)));assert.throws(()=>own(e,f.r),/light/i);
  assert.deepEqual(old,binding(f.n0,s(.8,.02)));
  mark(entry,"compaction",{retired:4,scopedShadows:true,failedEditsUnchanged:true,reparented:true,detached:true,oldSnapshot:true});
 });
 test(entry+": JSON re-adoption creates fresh free ids but keeps authored shadow settings",t=>{
  const e=make(Engine,t),f=fix(e);required(e,Raw);query(e,expected(f));
  const before=state(e);const doc=JSON.parse(before.json);
  e.importSceneJson(before.json);
  for(const id of before.ids)assert.throws(()=>own(e,id),/light/i);
  for(const id of before.nodes)assert.throws(()=>e.scene.getName(id),/node/i);
  const counters={point:0,spot:0,directional:0,rect:0},plurals={point:"points",spot:"spots",directional:"directionals",rect:"rects"};
  const result=e.lights.ids().map(id=>{
    const kind=e.lights.get(id).kind,source=doc[plurals[kind]][counters[kind]++];
    const shadow=source.cast_shadow;return [id,binding(null,shadow?s(shadow.near,shadow.bias):null)];
  });
  assert.equal(result.length,7);assert.deepEqual(counters,{point:3,spot:2,directional:1,rect:1});query(e,result);
  assert.equal(e.telemetry().frame_count,0);
  assert.deepEqual(JSON.parse(e.exportSceneJson()),doc);
  mark(entry,"json",{freshIds:e.lights.ids(),allFree:true,shadows:result.filter(([,b])=>b.shadow!==null).length,frame:0});
 });
 test(entry+": binding remains readable through collapsed and overflowed world transforms",t=>{
  const e=make(Engine,t),f=fix(e);required(e,Raw);
  e.scene.setScale(f.n0,0);query(e,expected(f));
  const big=e.scene.addGroup("too big",{scale:1e30}),broken=e.scene.addGroup("overflow",{parent:big,position:[1e30,0,0]});
  e.lights.updatePoint(f.p1,{node:broken});assert.throws(()=>e.lights.get(f.p1),/invalid.*transform/i);
  assert.throws(()=>e.exportSceneJson(),/invalid.*transform/i);const before=stateOnly(e);
  assert.deepEqual(own(e,f.p1),binding(broken));assert.deepEqual(own(e,f.p2),binding(null,s(3.3,-0)));assert.deepEqual(stateOnly(e),before);
  e.lights.updatePoint(f.p1,{node:null,position:[6,7,8]});assert.deepEqual(own(e,f.p1),binding());assert.deepEqual(e.lights.get(f.p1).position,[6,7,8]);
  e.scene.remove(big);assert.deepEqual(own(e,f.p1),binding());
  mark(entry,"pose",{collapsed:true,overflowIndependent:true,explicitDetach:true,frame:e.telemetry().frame_count});
 });
 test(entry+": strict public id, raw packet and lifecycle boundary",t=>{
  const e=make(Engine,t),f=fix(e);required(e,Raw);const alternate=make(Engine,t),other=fix(alternate);
  const before=state(e);let touched=0,calls=0;
  const hostile={ [Symbol.toPrimitive](){touched++;throw Error("coercion");},toString(){touched++;throw Error("coercion");} };
  const badIds=[-1,.5,NaN,Infinity,0x100000000,"0",true,false,null,undefined,0n,Symbol("id"),{},[],new Number(0),hostile,new Proxy(hostile,{get(){touched++;throw Error("proxy get");}})];
  const restore=override(Raw,[RAW],(name,original)=>function(...args){calls++;return original.apply(this,args);});
  try{for(const id of badIds)assert.throws(()=>own(e,id),TypeError);assert.equal(calls,0);assert.equal(touched,0);}
  finally{restore();}
  assert.throws(()=>own(e,999999),/light/i);assert.deepEqual(state(e),before);
  const good=PACK(0,s(3.3,-0)),free=PACK(null,null),large=PACK(0xffffffff,null);
  const broken=[
   null,undefined,[],[1,0,1,1,0],new Float32Array(good),new BigInt64Array(5),Object.create(Float64Array.prototype),new Proxy(good,{}),
   new Float64Array(4),new Float64Array(6),Float64Array.of(2,0,0,0,0),Float64Array.of(0,1,0,0,0),
   Float64Array.of(1,-1,0,0,0),Float64Array.of(1,.5,0,0,0),Float64Array.of(1,0x100000000,0,0,0),Float64Array.of(1,NaN,0,0,0),
   Float64Array.of(1,Infinity,0,0,0),Float64Array.of(1,0,2,0,0),Float64Array.of(1,0,0,1,0),Float64Array.of(1,0,0,0,1),
   Float64Array.of(1,0,1,0,0),Float64Array.of(1,0,1,-1,0),Float64Array.of(1,0,1,NaN,0),
   Float64Array.of(1,0,1,Infinity,0),Float64Array.of(1,0,1,.3,0),Float64Array.of(1,0,1,1,-1),
   Float64Array.of(1,0,1,1,NaN),Float64Array.of(1,0,1,1,Infinity),Float64Array.of(1,0,1,1,.3),
   Float64Array.of(-0,0,0,0,0),Float64Array.of(0,-0,0,0,0),Float64Array.of(0,0,-0,0,0),
   Float64Array.of(0,0,0,-0,0),Float64Array.of(0,0,0,0,-0),
   new Float64Array(new SharedArrayBuffer(40)),
  ];
  const detached=new Float64Array(5);structuredClone(detached.buffer,{transfer:[detached.buffer]});broken.push(detached);
  // Fixed typed transport rejects foreign shape rather than coercing. High SDK
  // u32 is a synthetic wire control, not a claim that billions of nodes exist.
  let packet=good,transportCalls=0;
  const replace=override(Raw,[RAW],()=>function(){transportCalls++;return packet;});
  try{
   assert.deepEqual(own(e,f.p0),binding(0,s(3.3,-0)));
   packet=free;assert.deepEqual(own(e,f.p0),binding());
   packet=large;assert.deepEqual(own(e,f.p0),binding(0xffffffff));
   for(const bad of broken){packet=bad;assert.throws(()=>own(e,f.p0),/binding|packet/i);}
   assert.equal(transportCalls,broken.length+3);
  }finally{replace();}
  assert.deepEqual(state(e),before);
  e.lights.remove(f.p0);assert.throws(()=>own(e,f.p0),/light/i);
  let unsafe=0;const owner=e.lights;e.dispose();
  const stop=override(Raw,[RAW,"light_kind","light_values","light_resolved_values"],()=>function(){unsafe++;throw Error("stale native call");});
  try{assert.throws(()=>owner[API](f.p1),/disposed/i);assert.equal(unsafe,0);}finally{stop();}
  const during=make(Engine,t),fresh=fix(during);
  const post=override(Raw,[RAW],(name,original)=>function(...args){const value=original.apply(this,args);during.dispose();return value;});
  try{assert.throws(()=>own(during,fresh.p0),/disposed/i);}finally{post();}
  assert.deepEqual(own(alternate,other.p0),binding(other.n0,s(.8,.02)));
  mark(entry,"boundary",{invalidIds:badIds.length,hostileCoercions:touched,rawPacketsRejected:broken.length,syntheticHighId:true,staleNativeCalls:unsafe,postReturnGuard:true});
 });
}
const ext="KHR_lights_punctual";
const modelDoc={asset:{version:"2.0"},extensionsUsed:[ext],extensions:{[ext]:{lights:[
 {type:"directional"},{type:"directional",color:[.5,.25,1]},
 {type:"point",range:4,color:[.5,.5,1]},{type:"spot",range:5,spot:{innerConeAngle:.125,outerConeAngle:.5}}]}},
 nodes:["sun","directional","point","spot"].map((name,light)=>({name,translation:POS,extensions:{[ext]:{light}}})),
 scenes:[{nodes:[0,1,2,3]}],scene:0};
async function loaded(t){
 const e=make(AssetEngine,t);let sidecars=0;
 const m=await e.models.loadGltf(modelDoc,()=>{sidecars++;throw Error("no sidecars");},{name:"binding fixture"});
 const ids=e.lights.ids(),nodes=["directional","point","spot"].map(name=>m.find(name));
 assert.equal(ids.length,3);assert.equal(new Set(nodes).size,3);assert.ok(nodes.every(Number.isInteger));
 assert.ok(JSON.parse(e.exportSceneJson()).sun);assert.equal(sidecars,0);
 assert.deepEqual(ids.map(id=>e.lights.get(id).kind),["directional","point","spot"]);
 return {e,m,ids,nodes};
}
test("GPU-capable CPU: old glTF light owner and special sun controls",async t=>{
 const {e,m,ids,nodes}=await loaded(t);
 const initial=state(e);e.scene.setParent(nodes[1],null,true);m.remove();
 assert.deepEqual(e.lights.ids(),[ids[1]]);assert.equal(JSON.parse(e.exportSceneJson()).sun,null);
 assert.equal(e.scene.getName(nodes[1]),"point");e.scene.remove(nodes[1]);assert.deepEqual(e.lights.ids(),[]);
 await e.models.loadGltf(modelDoc,undefined,{lights:false});assert.deepEqual(e.lights.ids(),[]);
 mark("GPU-capable CPU","old-model",{json:sha(initial.json),nodes,ids,specialSun:true,escapedNode:true,lightsFalse:true,frame:e.telemetry().frame_count});
});
test("GPU-capable CPU: imported binding follows live source node, not model root or sun",async t=>{
 const {e,m,ids,nodes}=await loaded(t);required(e,AssetRaw);
 query(e,ids.map((id,i)=>[id,binding(nodes[i])]));
 assert.notStrictEqual(m.find("sun"),nodes[0]);assert(!ids.includes(m.find("sun"))||own(e,m.find("sun")).node!==m.find("sun"));
 e.lights.updatePoint(ids[1],{castShadow:{near:3.3,bias:-0}});assert.deepEqual(own(e,ids[1]),binding(nodes[1],s(3.3,-0)));
 e.scene.setParent(nodes[1],null,true);m.remove();assert.deepEqual(e.lights.ids(),[ids[1]]);
 assert.deepEqual(own(e,ids[1]),binding(nodes[1],s(3.3,-0)));assert.throws(()=>own(e,ids[0]),/light/i);assert.throws(()=>own(e,ids[2]),/light/i);
 e.scene.remove(nodes[1]);assert.throws(()=>own(e,ids[1]),/light/i);
 await e.models.loadGltf(modelDoc,undefined,{lights:false});assert.deepEqual(e.lights.ids(),[]);
 assert.equal(e.telemetry().frame_count,0);
 mark("GPU-capable CPU","model",{sourceNodes:nodes,regularIds:ids,specialSunExcluded:true,survivedReparent:true,removedNodeRetired:true,lightsFalse:true,frame:0});
});

