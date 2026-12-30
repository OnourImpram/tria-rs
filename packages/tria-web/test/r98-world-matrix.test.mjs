// R98 test-first: authored world-space transform while retaining the parent.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {initTriaSync as initBase,TriaEngine as Base} from "../src/index.ts";
import {initTriaSync as initAsset,TriaEngine as Asset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const API="setWorldMatrix",RAW="set_node_world_matrix",MARK="R98_WORLD_MATRIX_WEB",W=96,H=72,ALL=0xffffffff;
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const sha=b=>createHash("sha256").update(b).digest("hex");
const ordered=v=>Array.isArray(v)?v.map(ordered):v!==null&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,ordered(v[k])])):v;
const gd=g=>sha(Buffer.from(JSON.stringify(ordered(g))));
const mark=x=>console.log(MARK+" "+JSON.stringify(x));
const trs=[0,0,0,0,0,0,1,1,1,1];
const world=(x=0,y=0,z=0)=>[1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1];
const triangle=[-.25,-.25,0,.25,-.25,0,0,.25,0];

function literal(moved,peer=true){
 const b=Buffer.alloc(W*H*4);for(let i=3;i<b.length;i+=4)b[i]=255;
 const rows=[[moved?72:24,54,RED],...(peer?[[72,18,GREEN]]:[])];
 for(const [cx,cy,color]of rows){let count=0;
  for(let y=cy-6;y<cy+6;y++)for(let x=cx-6;x<cx+6;x++){
   const dx=2*x+1-2*cx,dy=2*y+1-2*cy;
   if(2*Math.abs(dx)<dy+12){b.set(color,(y*W+x)*4);count++;}
  }assert.equal(count,72);
 }return b;
}
function frame(e,moved,peer=true){
 const b=Buffer.from(e.renderCpu());assert.deepEqual(b,literal(moved,peer));
 const runs=[];for(let i=0;i<b.length;i+=4){const color=b[i]===255?1:b[i+1]===255?2:0;if(runs.length&&runs.at(-1)[0]===color)runs.at(-1)[1]++;else runs.push([color,1]);}
 return {bytes:b.length,sha256:sha(b),runs};
}
function configure(e){
 e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
 e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});e.scene.setActiveDrawLayerMask(ALL);
}
const glb=e=>Buffer.from(e.exportGlb({camera:false})).toString("hex");
const mat=(e,n)=>[...e.scene.worldMatrix(n)];
function snapshot(f){
 const e=f.e,ids=e.scene.ids();
 return {ids,roots:e.scene.children(),nodes:ids.map(n=>e.scene.get(n)),parts:ids.map(n=>e.scene.partBindings(n,2,4)),
  uses:[e.scene.resourceUses("geometry",f.g[0],5,4),e.scene.resourceUses("material",f.m[0],5,4)],
  camera:e.camera.getOrthographicBounds(),active:e.scene.getActiveDrawLayerMask(),telemetry:e.telemetry(),glb:glb(e)};
}
function fixture(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());configure(e);
 const g=[e.geometries.create({positions:triangle}),e.geometries.create({positions:triangle})];
 const m=[e.materials.create({unlit:true,baseColor:[1,0,0,1]}),e.materials.create({unlit:true,baseColor:[0,1,0,1]})];
 const p=e.scene.addGroup("parent",{position:[1,-.75,0]});
 const n=e.scene.addMesh("target",g[0],m[0],{parent:p,position:[-2,0,0]});
 const h=e.scene.addGroup("hidden",{parent:n,position:[0,2,0],visible:false});
 const s=e.scene.addGroup("sibling",{parent:p,position:[0,3,0],visible:false});
 const peer=e.scene.addMesh("peer",g[1],m[1],{position:[1,.75,0]});
 assert.deepEqual([p,n,h,s,peer],[0,1,2,3,4]);assert.deepEqual(g,[0,1]);assert.deepEqual(m,[0,1]);
 e.scene.setDrawLayerMask(n,1);e.scene.setDrawLayerMask(peer,2);e.scene.setShadows(n,{cast:false,receive:true});
 assert.deepEqual(mat(e,n),world(-1,-.75,0));assert.deepEqual(e.scene.children(p),[n,s]);assert.equal(e.scene.getParent(n),p);
 const gold={ids:[p,n,h,s,peer],world:mat(e,n),rgba:frame(e,false),glb:glb(e),parts:e.scene.partBindings(n,1,4)};
 assert.equal(e.pickPixel(24,54)?.nodeId,n);
 const f={e,p,n,h,s,peer,g,m,gold};return f;
}
function importedDoc(){
 const b=Buffer.alloc(triangle.length*4);triangle.forEach((v,i)=>b.writeFloatLE(v,i*4));
 return {asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],buffers:[{byteLength:b.length,uri:"data:application/octet-stream;base64,"+b.toString("base64")}],
  bufferViews:[{buffer:0,byteLength:b.length}],accessors:[{bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-.25,-.25,0],max:[.25,.25,0]}],
  materials:[{pbrMetallicRoughness:{baseColorFactor:[1,0,0,1]},extensions:{KHR_materials_unlit:{}}}],meshes:[{primitives:[{attributes:{POSITION:0},material:0}]}],
  nodes:[{name:"import-parent",translation:[1,-.75,0],children:[1]},{name:"import-target",translation:[-2,0,0],mesh:0,children:[2]},{name:"import-child",translation:[0,2,0]}],scenes:[{nodes:[0]}],scene:0};
}
async function imported(t,Engine,useNew){
 const e=new Engine(W,H);t.after(()=>e.dispose());configure(e);
 const model=await e.models.loadGltf(importedDoc(),()=>{throw Error("embedded only");});
 const n=model.find("import-target"),p=model.find("import-parent"),h=model.find("import-child");
 assert.deepEqual([model.root,p,n,h],[0,1,2,3]);assert.equal(e.scene.getParent(n),p);assert.equal(e.scene.getParent(p),model.root);
 const ids=e.scene.ids(),parts=e.scene.partBindings(n,1,2),child=e.scene.getTransform(h),before=mat(e,n);
 assert.deepEqual(before,world(-1,-.75,0));const initial=frame(e,false,false);assert.equal(e.pickPixel(24,54)?.nodeId,n);
 const stamp=e.telemetry(),target=world(1,-.75,0);
 if(useNew)assert.equal(e.scene[API](n,target,4),e.scene);else e.scene.setPosition(n,0,0,0);
 assert.deepEqual(e.telemetry(),stamp);assert.deepEqual(mat(e,n),target);assert.deepEqual(mat(e,h),world(1,1.25,0));assert.deepEqual(e.scene.getTransform(h),child);
 assert.deepEqual(e.scene.ids(),ids);assert.deepEqual(e.scene.partBindings(n,1,2),parts);assert.equal(e.scene.getParent(n),p);
 const finalGlb=glb(e),finalFrame=frame(e,true,false);assert.equal(e.pickPixel(72,54)?.nodeId,n);assert.equal(e.pickPixel(24,54),null);
 return {ids,parts,initial,finalFrame,before,after:target,childWorld:mat(e,h),glb:finalGlb,parent:true,owned:true};
}
function absent(f,Raw,entry,which){
 const types=[typeof f.e.scene[API],typeof Raw.prototype[RAW]];
 if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);
 const saved=snapshot(f);assert.throws(()=>f.e.scene[API](f.n,world(1,-.75),3),TypeError);assert.deepEqual(snapshot(f),saved);
 const r=new Raw(8,8);try{
  const n=r.add_node("raw",undefined,undefined,undefined,Float32Array.from(trs),true),saved=[...r.node_world(n)];
  assert.throws(()=>r[RAW](n,Float32Array.from(world()),1),TypeError);assert.deepEqual([...r.node_world(n)],saved);
 }finally{r.free();}
 mark({entry,case:which+"-absent",goldDigest:gd(f.gold),types,unchanged:true,errorClass:"TypeError",rawErrorClass:"TypeError"});
 assert.fail("R98_WORLD_MATRIX_REQUIRED");
}
const entries=[["CPU",Base,BaseRaw,false],["GPU-capable CPU",Asset,AssetRaw,true]];
for(const [entry,Engine,Raw,hasAssets]of entries){
 test(entry+": R98 existing local matrix route is not a world edit",async t=>{
  const f=fixture(t,Engine),{e,n,h,p,s}=f,before=snapshot(f),desired=world(1,-.75,0);
  assert.equal(e.scene.updateInstancesBatch([n],desired),1);const wrong=mat(e,n);assert.deepEqual(wrong,world(2,-1.5,0));
  e.scene.setPosition(n,-2,0,0);assert.deepEqual(snapshot(f),before);
  e.scene.setPosition(n,0,0,0);assert.deepEqual(mat(e,n),desired);assert.deepEqual(mat(e,h),world(1,1.25,0));assert.deepEqual(e.scene.children(p),[n,s]);
  const manualGlb=glb(e),manualFrame=frame(e,true);assert.equal(e.pickPixel(72,54)?.nodeId,n);assert.equal(e.pickPixel(24,54),null);
  const importControl=hasAssets?await imported(t,Engine,false):null;
  if(!hasAssets)assert.equal(typeof e.models,"undefined");
  mark({entry,case:"control",gold:f.gold,wrong,desired,childWorld:mat(e,h),manualGlb,manualFrame,importControl,localGap:true,manualReference:true,oldIdentity:true});
 });
 test(entry+": R98 atomic desired world and complete retained authored state",async t=>{
  const f=fixture(t,Engine),r=fixture(t,Engine),{e,n,h,p,s,peer}=f;absent(f,Raw,entry,"atomic");
  const held=e.scene.worldMatrix(n),parts=e.scene.partBindings(n,1,4),uses=e.scene.resourceUses("geometry",0,5,4),saved=snapshot(f),raw=Raw.prototype[RAW],packet=Float32Array.from(world(1,-.75,0));let calls=0;
  try{Raw.prototype[RAW]=function(id,m,cap){calls++;assert.equal(id,n);assert.equal(cap,3);assert.ok(m instanceof Float32Array);assert.notEqual(m,packet);assert.notEqual(m.buffer,packet.buffer);assert.deepEqual([...m],[...packet]);return raw.call(this,id,m,cap);};assert.equal(e.scene[API](n,packet,3),e.scene);assert.equal(calls,1);}finally{Raw.prototype[RAW]=raw;}
  r.e.scene.setPosition(r.n,0,0,0);
  const after=snapshot(f),manual=snapshot(r);
  assert.deepEqual(after.nodes,manual.nodes);assert.deepEqual(after.parts,manual.parts);assert.deepEqual(after.uses,manual.uses);assert.equal(after.glb,manual.glb);
  assert.deepEqual(after.ids,saved.ids);assert.deepEqual(after.roots,saved.roots);assert.deepEqual(e.telemetry(),saved.telemetry);
  assert.deepEqual(e.scene.getTransform(h),saved.nodes.find(q=>q.id===h).transform);assert.deepEqual(e.scene.get(peer),saved.nodes.find(q=>q.id===peer));
  assert.deepEqual(e.scene.children(p),[n,s]);assert.equal(e.scene.getParent(n),p);assert.equal(e.scene.isVisible(h),false);
  assert.deepEqual(e.scene.partBindings(n,1,4),parts);assert.deepEqual(e.scene.resourceUses("geometry",0,5,4),uses);
  packet.fill(0);assert.deepEqual([...held],world(-1,-.75,0));assert.deepEqual(mat(e,n),world(1,-.75,0));
  const stable=snapshot(f);assert.equal(e.scene[API](n,e.scene.worldMatrix(n),16384),e.scene);assert.deepEqual(snapshot(f),stable);
  const desiredFrame=frame(e,true);assert.deepEqual(desiredFrame,frame(r.e,true));assert.equal(e.pickPixel(72,54)?.nodeId,n);assert.equal(e.pickPixel(24,54),null);
  const signed=e.scene.addGroup("signed-root",{position:[-0,0,-0],rotation:[0,0,0,-1],scale:[-2,-3,4],visible:false});
  const signedOld=e.scene.getTransform(signed),signedWorld=e.scene.worldMatrix(signed);
  assert.equal(Object.is(signedWorld[12],-0),true);assert.equal(e.scene[API](signed,signedWorld,1),e.scene);
  assert.deepEqual(e.scene.getTransform(signed),signedOld);assert.deepEqual(e.scene.worldMatrix(signed),signedWorld);
  const importCurrent=hasAssets?await imported(t,Engine,true):null;if(hasAssets)assert.deepEqual(importCurrent,await imported(t,Engine,false));
  mark({entry,case:"atomic",goldDigest:gd(f.gold),updated:mat(e,n),childWorld:mat(e,h),glb:after.glb,desiredFrame,importCurrent,rawCalls:1,returnThis:true,owned:true,oldIdentity:true,unchangedPeer:true,noRender:true,noOp:true,signedRoot:true});
 });
 test(entry+": R98 native budget and represented transform denials are atomic",async t=>{
  const f=fixture(t,Engine),{e,n}=f;absent(f,Raw,entry,"denials");
  const stale=e.scene.addGroup("retired");e.scene.remove(stale);const saved=snapshot(f),desired=world(1,-.75,0),same=mat(e,n);
  const shear=[...desired];shear[4]=1;const zero=[...desired];zero[0]=0;const projective=[...desired];projective[3]=1;
  const denied=[[n,desired,2],[n,same,2],[n,shear,3],[n,zero,3],[n,projective,3],[ALL,desired,3],[stale,desired,3]];
  for(const [id,m,c]of denied){assert.throws(()=>e.scene[API](id,m,c),Error);assert.deepEqual(snapshot(f),saved);}
  assert.equal(e.scene.addGroup("next",{visible:false}),stale+1);
  const far=e.scene.addGroup("far",{position:[1e20,0,0],visible:false}),near=e.scene.addGroup("near",{parent:far});const old=mat(e,near);
  assert.throws(()=>e.scene[API](near,world(1,0,0),2),Error);assert.deepEqual(mat(e,near),old);
  const root=e.scene.addGroup("wide",{visible:false}),hidden=e.scene.addGroup("huge",{parent:root,scale:[Math.fround(3.4028234663852886e38/4),1,1],visible:false});
  const oldHidden=mat(e,hidden),big=world();big[0]=8;
  assert.throws(()=>e.scene[API](root,big,2),Error);assert.deepEqual(mat(e,hidden),oldHidden);assert.deepEqual(mat(e,root),world());
  // Separate genuine raw call: native validates extent, finite, affine, cap
  // and stale ID independently of the newly checked wrapper.
  const r=new Raw(8,8);try{
   const root=r.add_node("raw",undefined,undefined,undefined,Float32Array.from(trs),true),before=[...r.node_world(root)],nan=world();nan[12]=NaN;
   for(const [id,m,c]of [[root,world().slice(0,15),1],[root,[...world(),0],1],[root,nan,1],[root,projective,1],[root,zero,1],[root,shear,1],[root,world(),0],[root,world(),16385],[ALL,world(),1]]){
    assert.throws(()=>r[RAW](id,Float32Array.from(m),c),Error);assert.deepEqual([...r.node_world(root)],before);
   }
   assert.equal(r[RAW](root,Float32Array.from(world(2,0,0)),1),undefined);assert.deepEqual([...r.node_world(root)],world(2,0,0));
  }finally{r.free();}
  mark({entry,case:"denials",goldDigest:gd(f.gold),wrapperDenials:9,rawDenials:9,atomic:true,nextId:true,hiddenOverflow:true,largeCancellation:true,rawPositive:true});
 });
 test(entry+": R98 bounded intrinsic owned transport and disposal gates",async t=>{
  const f=fixture(t,Engine),{e,n}=f;absent(f,Raw,entry,"transport");
  const input=mat(e,n),saved=snapshot(f),raw=Raw.prototype[RAW];let calls=0,coercions=0,reads=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const invalid=[-1,.5,NaN,Infinity,2**32,"0",true,0n,{},hostile,null,undefined,Symbol()];
  const detached=Float32Array.from(input);structuredClone(detached.buffer,{transfer:[detached.buffer]});
  const shared=new Float32Array(new SharedArrayBuffer(64));shared.set(input);
  const fake={length:16,[Symbol.toStringTag]:"Float32Array"};
  const hole=[...input];delete hole[0];
  const oversized=Array(17).fill(0);Object.defineProperty(oversized,0,{get(){reads++;throw Error("oversized index read");}});
  const badPackets=[null,undefined,"0",{},fake,new Uint32Array(16),new Float64Array(16),new DataView(new ArrayBuffer(64)),new Proxy(Float32Array.from(input),{}),shared,detached,[],input.slice(0,15),hole,oversized];
  const badValues=[NaN,Infinity,-Infinity,"0",true,0n,{},hostile,null,undefined,Symbol(),Number.MAX_VALUE,Number.MIN_VALUE];
  let denied=0;
  try{
   Raw.prototype[RAW]=()=>{calls++;throw Error("unexpected raw call");};
   for(const v of invalid){assert.throws(()=>e.scene[API](v,input,3),TypeError);denied++;}
   for(const v of [...invalid,0,16385]){assert.throws(()=>e.scene[API](n,input,v),TypeError);denied++;}
   for(const v of badPackets){assert.throws(()=>e.scene[API](n,v,3),Error);denied++;}
   for(const v of badValues){const q=[...input];q[0]=v;assert.throws(()=>e.scene[API](n,q,3),Error);denied++;}
   assert.equal(denied,56);assert.equal(calls,0);assert.equal(coercions,0);assert.equal(reads,0);assert.deepEqual(snapshot(f),saved);
  }finally{Raw.prototype[RAW]=raw;}
  const foreign=runInNewContext("new Float32Array(new ArrayBuffer(72),4,16)");foreign.set(input);const backing=foreign.buffer;
  for(const k of ["length","buffer","byteOffset"])Object.defineProperty(foreign,k,{get(){reads++;throw Error("metadata read");}});
  let captured;
  try{Raw.prototype[RAW]=function(id,m,c){calls++;assert.equal(id,n);assert.equal(c,3);assert.ok(m instanceof Float32Array);assert.notEqual(m.buffer,backing);assert.deepEqual([...m],input);captured=m;return raw.call(this,id,m,c);};assert.equal(e.scene[API](n,foreign,3),e.scene);assert.equal(calls,1);assert.equal(reads,0);}finally{Raw.prototype[RAW]=raw;}
  foreign[12]=100;assert.deepEqual([...captured],input);
  const arr=[...input];let once=0;Object.defineProperty(arr,0,{get(){once++;return input[0];}});
  assert.equal(e.scene[API](n,arr,3),e.scene);assert.equal(once,1);assert.deepEqual(snapshot(f),saved);
  let maxCalls=0;try{Raw.prototype[RAW]=function(id,m,c){maxCalls++;assert.equal(id,n);assert.equal(c,16384);assert.ok(m instanceof Float32Array);assert.deepEqual([...m],input);};assert.equal(e.scene[API](n,input,16384),e.scene);assert.equal(maxCalls,1);}finally{Raw.prototype[RAW]=raw;}

  // Liveness after each observable property trap, before consulting another
  // caller property or invoking raw. Track exact trap visits.
  let trapReads=0,rawAfterDispose=0;
  const a=new Engine(8,8),aScene=a.scene;a.dispose();
  const b=new Engine(8,8),bScene=b.scene,bProxy=new Proxy([...input],{get(target,key,receiver){if(key==="length"){b.dispose();return 16;}trapReads++;return Reflect.get(target,key,receiver);}});
  const c=new Engine(8,8),cScene=c.scene,cProxy=new Proxy([...input],{getOwnPropertyDescriptor(target,key){if(key==="0"){c.dispose();return Reflect.getOwnPropertyDescriptor(target,key);}trapReads++;return Reflect.getOwnPropertyDescriptor(target,key);},get(target,key,receiver){if(key!=="length")trapReads++;return Reflect.get(target,key,receiver);}});
  const d=new Engine(8,8),dScene=d.scene,dArr=[...input];Object.defineProperty(dArr,0,{get(){d.dispose();return input[0];}});Object.defineProperty(dArr,1,{get(){trapReads++;return input[1];}});
  try{Raw.prototype[RAW]=()=>{rawAfterDispose++;};
   assert.throws(()=>aScene[API](0,input,1),/disposed/i);assert.throws(()=>bScene[API](0,bProxy,1),/disposed/i);assert.throws(()=>cScene[API](0,cProxy,1),/disposed/i);assert.throws(()=>dScene[API](0,dArr,1),/disposed/i);
   assert.equal(trapReads,0);assert.equal(rawAfterDispose,0);
  }finally{Raw.prototype[RAW]=raw;}
  const post=new Engine(8,8),postScene=post.scene;let postCalls=0;
  try{Raw.prototype[RAW]=()=>{postCalls++;post.dispose();};assert.throws(()=>postScene[API](0,input,1),/disposed/i);assert.equal(postCalls,1);}finally{Raw.prototype[RAW]=raw;}
  mark({entry,case:"transport",goldDigest:gd(f.gold),invalidJs:56,invalidRawCalls:0,coercions:0,metadataReads:0,offsetOwned:true,arrayReadOnce:true,maxTransportCalls:1,noPostDisposeReads:true,disposedPreLengthOwnValuePost:true,unchanged:true});
 });
}
