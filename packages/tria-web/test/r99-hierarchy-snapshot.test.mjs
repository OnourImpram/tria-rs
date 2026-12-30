// R99 regression-first: bounded owned authored tree inspection, both CPU-capable entries.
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

const API="hierarchySnapshot", RAW="node_hierarchy_snapshot", MARK="R99_HIERARCHY_WEB", CAP=16384, BYTES=16777216, W=96,H=72,ALL=0xffffffff;
const BLACK=[0,0,0,255], RED=[255,0,0,255], GREEN=[0,255,0,255], NAME="\uFEFF雪\0😀";
const sha=b=>createHash("sha256").update(b).digest("hex");
const order=v=>Array.isArray(v)?v.map(order):v!==null&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,order(v[k])])):v;
const gd=g=>sha(Buffer.from(JSON.stringify(order(g))));
const mark=v=>console.log(MARK+" "+JSON.stringify(v));
const local=(p=[0,0,0],scale=[1,1,1],q=[0,0,0,1])=>({position:p,rotation:q,scale});
const world=(x=0,y=0,z=0,sx=1)=>new Float32Array([sx,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1]);
const row=(id,parent,visible,visibleInHierarchy,name,transform,worldMatrix)=>({id,parent,children:[],name,transform,worldMatrix,visible,visibleInHierarchy});
function derived(rows){
 const a=structuredClone(rows),by=new Map(a.map(r=>[r.id,r]));
 for(const r of a){r.children=[];}
 for(const r of a){if(r.parent!==null&&by.has(r.parent))by.get(r.parent).children.push(r.id);}
 return a;
}
const want=()=>derived([
 row(0,null,true,true,"dup",local([1,-.75,-0]),world(1,-.75,-0)),
 row(2,0,true,true,NAME,local([-2,0,0]),world(-1,-.75,0)),
 row(3,2,false,false,"",local([0,2,0]),world(-1,1.25,0)),
 row(4,3,true,false,"",local([0,0,1]),world(-1,1.25,1)),
 row(5,0,false,false,"dup",local([0,3,0],[0,1,1]),world(1,2.25,0,0)),
 row(6,null,true,true,"dup",local([1,.75,0]),world(1,.75,0))
]);
function wire(rows,visited){
 const names=rows.map(r=>Buffer.from(r.name,"utf8")),nb=names.reduce((n,b)=>n+b.length,0),b=Buffer.alloc(16+124*rows.length+nb);
 b.write("THS1",0,"ascii");b.writeUInt32LE(rows.length,4);b.writeUInt32LE(nb,8);b.writeUInt32LE(visited,12);
 let o=16,off=0;
 for(let i=0;i<rows.length;i++){
  const r=rows[i],flags=(r.parent!==null?1:0)|(r.visible?2:0)|(r.visibleInHierarchy?4:0);
  for(const v of [r.id,r.parent??0,flags,off,names[i].length]){b.writeUInt32LE(v,o);o+=4;}
  for(const f of [...r.transform.position,...r.transform.rotation,...r.transform.scale,...r.worldMatrix]){b.writeFloatLE(f,o);o+=4;}
  off+=names[i].length;
 }for(const n of names){n.copy(b,o);o+=n.length;}assert.equal(o,b.length);return b;
}
const triangle=[-.25,-.25,0,.25,-.25,0,0,.25,0];
function literal(peer=true){
 const b=Buffer.alloc(W*H*4);for(let i=3;i<b.length;i+=4)b[i]=255;
 for(const [cx,cy,color]of [[24,54,RED],...(peer?[[72,18,GREEN]]:[])]){
  let count=0;
  for(let y=cy-6;y<cy+6;y++)for(let x=cx-6;x<cx+6;x++){
   if(2*Math.abs(2*x+1-2*cx)<2*y+1-2*cy+12){b.set(color,(y*W+x)*4);count++;}
  }assert.equal(count,72);
 }return b;
}
function frame(e,peer=true){
 const b=Buffer.from(e.renderCpu());assert.deepEqual(b,literal(peer));
 const runs=[];for(let i=0;i<b.length;i+=4){const c=b[i]===255?1:b[i+1]===255?2:0;if(runs.length&&runs.at(-1)[0]===c)runs.at(-1)[1]++;else runs.push([c,1]);}
 return {bytes:b.length,sha256:sha(b),runs};
}
function setup(e){
 e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
 e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});e.scene.setActiveDrawLayerMask(ALL);
}
const glb=e=>Buffer.from(e.exportGlb({camera:false})).toString("hex");
function manual(e,cap,under){
 return derived(e.scene.visibilitySnapshot(cap,under).map(v=>row(v.id,v.parent,v.visible,v.visibleInHierarchy,e.scene.getName(v.id),e.scene.getTransform(v.id),e.scene.worldMatrix(v.id))));
}
function observedManual(e,Raw,cap,under){
 const names=["node_visibility_snapshot","node_name","node_values","node_world"],old=names.map(n=>Raw.prototype[n]);let calls=0;
 try{for(let i=0;i<names.length;i++)Raw.prototype[names[i]]=function(...args){calls++;return old[i].apply(this,args);};
  return {rows:manual(e,cap,under),calls};
 }finally{for(let i=0;i<names.length;i++)Raw.prototype[names[i]]=old[i];}
}
function state(e){
 const ids=e.scene.ids();return {ids,roots:e.scene.children(),nodes:ids.map(n=>e.scene.get(n)),parts:ids.map(n=>e.scene.partBindings(n,2,4)),camera:e.camera.getOrthographicBounds(),mask:e.scene.getActiveDrawLayerMask(),telemetry:e.telemetry(),glb:glb(e)};
}
function fixture(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());setup(e);
 const g=[e.geometries.create({positions:triangle}),e.geometries.create({positions:triangle})],m=[e.materials.create({unlit:true,baseColor:[1,0,0,1]}),e.materials.create({unlit:true,baseColor:[0,1,0,1]})];
 const p=e.scene.addGroup("dup",{position:[1,-.75,-0]}),ret=e.scene.addGroup("retired",{visible:false});
 assert.equal(ret,1);e.scene.remove(ret);
 const n=e.scene.addMesh(NAME,g[0],m[0],{parent:p,position:[-2,0,0]});
 const h=e.scene.addGroup("",{parent:n,position:[0,2,0],visible:false});
 const leaf=e.scene.addGroup("",{parent:h,position:[0,0,1]});
 const side=e.scene.addGroup("dup",{parent:p,position:[0,3,0],scale:[0,1,1],visible:false});
 const peer=e.scene.addMesh("dup",g[1],m[1],{position:[1,.75,0]});
 assert.deepEqual([p,n,h,leaf,side,peer],[0,2,3,4,5,6]);assert.deepEqual(g,[0,1]);assert.deepEqual(m,[0,1]);
 e.scene.setDrawLayerMask(n,1);e.scene.setDrawLayerMask(peer,2);e.scene.setShadows(n,{cast:false,receive:true});
 const rgba=frame(e);assert.equal(e.pickPixel(24,54)?.nodeId,n);assert.equal(e.pickPixel(72,18)?.nodeId,peer);
 const rows=manual(e,6);assert.deepEqual(rows,want());assert.deepEqual(e.scene.ids(),[0,2,3,4,5,6]);assert.equal(Object.is(rows[0].worldMatrix[14],-0),true);
 const gold={reference:wire(rows,6).toString("hex"),rgba,glb:glb(e)};
 return {e,gold};
}
function importedDoc(){
 const b=Buffer.alloc(triangle.length*4);triangle.forEach((v,i)=>b.writeFloatLE(v,i*4));
 return {asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],buffers:[{byteLength:b.length,uri:"data:application/octet-stream;base64,"+b.toString("base64")}],bufferViews:[{buffer:0,byteLength:b.length}],accessors:[{bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-.25,-.25,0],max:[.25,.25,0]}],materials:[{pbrMetallicRoughness:{baseColorFactor:[1,0,0,1]},extensions:{KHR_materials_unlit:{}}}],meshes:[{primitives:[{attributes:{POSITION:0},material:0}]}],nodes:[{name:"import-parent",translation:[1,-.75,0],children:[1]},{name:"dup",translation:[-2,0,0],mesh:0,children:[2]},{name:"dup",translation:[0,2,0],children:[3]},{name:"leaf",translation:[0,0,1]}],scenes:[{nodes:[0]}],scene:0};
}
async function imported(t,Engine,useNew){
 const e=new Engine(W,H);t.after(()=>e.dispose());setup(e);let sidecars=0;
 const m=await e.models.loadGltf(importedDoc(),()=>{sidecars++;throw Error("embedded only");},{name:"import-root"});
 assert.equal(m.root,0);assert.deepEqual(e.scene.ids(),[0,1,2,3,4]);assert.equal(sidecars,0);
 e.scene.setVisible(3,false);
 const rgba=frame(e,false);assert.equal(e.pickPixel(24,54)?.nodeId,2);
 const before=state(e),rows=derived([
  row(3,2,false,false,"dup",local([0,2,0]),world(-1,1.25,0)),
  row(4,3,true,false,"leaf",local([0,0,1]),world(-1,1.25,1))
 ]);
 assert.deepEqual(manual(e,5,3),rows);
 if(useNew)assert.deepEqual(e.scene[API](5,BYTES,3),rows);
 assert.deepEqual(state(e),before);
 return {reference:wire(rows,5).toString("hex"),ids:[0,1,2,3,4],rgba,glb:before.glb,sidecars:0,hiddenAncestor:true,noRender:true};
}
function absent(f,Raw,entry,which){
 const types=[typeof f.e.scene[API],typeof Raw.prototype[RAW]];
 if(types.every(t=>t==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);
 const saved=state(f.e);assert.throws(()=>f.e.scene[API](6,BYTES),TypeError);assert.deepEqual(state(f.e),saved);
 const raw=new Raw(8,8);try{
  const id=raw.add_node("raw",undefined,undefined,undefined,Float32Array.from([0,0,0,0,0,0,1,1,1,1]),true),before=raw.node_values(id);
  assert.throws(()=>raw[RAW](1,140,id),TypeError);assert.deepEqual(raw.node_values(id),before);
 }finally{raw.free();}
 mark({entry,case:which+"-absent",goldDigest:gd(f.gold),types,unchanged:true,errorClass:"TypeError",rawErrorClass:"TypeError"});
 assert.fail("R99_HIERARCHY_SNAPSHOT_REQUIRED");
}
function scopes(rows){return [
 ["root0",0,5,derived(rows.slice(0,5))],["child",2,4,derived(rows.slice(1,4))],["hidden",3,4,derived(rows.slice(2,4))],
 ["leaf",4,4,derived(rows.slice(3,4))],["side",5,2,derived(rows.slice(4,5))],["peer",6,1,derived(rows.slice(5))]
];}
const entries=[["CPU",Base,BaseRaw,false],["GPU-capable CPU",Asset,AssetRaw,true]];
for(const [entry,Engine,Raw,hasAssets]of entries){
 test(entry+": R99 existing equivalent manual authored hierarchy",async t=>{
  const f=fixture(t,Engine),e=f.e,saved=state(e),m=observedManual(e,Raw,6);
  assert.equal(m.calls,19);assert.deepEqual(m.rows,want());
  const small=manual(e,4,4);assert.deepEqual(small,derived(want().slice(3,4)));
  assert.deepEqual(state(e),saved);
  const importControl=hasAssets?await imported(t,Engine,false):null;if(!hasAssets)assert.equal(typeof e.models,"undefined");
  mark({entry,case:"control",gold:f.gold,oldRawCalls:m.calls,manualReferenceNotNewWire:true,leaf:wire(small,4).toString("hex"),importControl,noRender:true});
 });
 test(entry+": R99 full and selected owned hierarchy and exact raw packet",async t=>{
  const f=fixture(t,Engine),e=f.e;absent(f,Raw,entry,"owned");const rows=want(),expected=wire(rows,6),saved=state(e),old=Raw.prototype[RAW];let calls=0,actual;
  try{Raw.prototype[RAW]=function(v,b,u){calls++;assert.equal(v,6);assert.equal(b,expected.length);assert.equal(u,undefined);const r=old.call(this,v,b,u);actual=Buffer.from(r);return r;};
   const owned=e.scene[API](6,expected.length);assert.deepEqual(owned,rows);assert.equal(calls,1);assert.deepEqual(actual,expected);
  }finally{Raw.prototype[RAW]=old;}
  const selected=[];
  for(const [name,id,visited,w]of scopes(rows)){
   const ref=wire(w,visited);
   assert.deepEqual(e.scene[API](visited,ref.length,id),w);
   assert.throws(()=>e.scene[API](visited,ref.length-1,id),Error);
   selected.push({name,wire:ref.toString("hex")});
  }
  assert.deepEqual(state(e),saved);
  const owned=e.scene[API](CAP,BYTES),held=e.scene[API](6,BYTES);
  owned[0].name="local copy";owned[0].children.push(ALL);owned[0].transform.position[0]=999;owned[0].worldMatrix[14]=1;
  assert.deepEqual(e.scene[API](6,BYTES),rows);assert.deepEqual(state(e),saved);
  e.scene.setName(4,"renamed");e.scene.setParent(4,6,false);
  const later=derived([rows[5],row(4,6,true,true,"renamed",local([0,0,1]),world(1,.75,1))]);
  const pre=state(e);assert.deepEqual(e.scene[API](2,BYTES,6),later);assert.deepEqual(state(e),pre);
  e.scene.remove(4);assert.throws(()=>e.scene[API](6,BYTES,4),Error);assert.deepEqual(held,rows);
  const importCurrent=hasAssets?await imported(t,Engine,true):null;
  if(hasAssets)assert.deepEqual(importCurrent,await imported(t,Engine,false));
  e.dispose();assert.deepEqual(held,rows);
  mark({entry,case:"owned",goldDigest:gd(f.gold),actual:actual.toString("hex"),selected,after:wire(later,2).toString("hex"),rawCalls:calls,oldEquivalent:true,ownedAfterEditDeleteDispose:true,noRender:true,importCurrent});
 });
 test(entry+": R99 visited and byte limits and isolated invalid authored world",t=>{
  const f=fixture(t,Engine),e=f.e;absent(f,Raw,entry,"denials");const saved=state(e),rows=want(),expected=wire(rows,6);
  let wrapperDenials=0,rawDenials=0;
  for(const args of [[5,BYTES],[3,BYTES,4],[6,expected.length-1],[6,BYTES,1],[6,BYTES,ALL],[1,16,6]]){
   assert.throws(()=>e.scene[API](...args),Error);wrapperDenials++;assert.deepEqual(state(e),saved);
  }
  const raw=new Raw(8,8);let empty;try{
   empty=Buffer.from(raw[RAW](1,16,undefined));assert.deepEqual(empty,wire([],0));
   const trs=[0,0,0,0,0,0,1,1,1,1],p=raw.add_node("",undefined,undefined,undefined,Float32Array.from(trs),true);
   const child=raw.add_node("",p,undefined,undefined,Float32Array.from(trs),true);
   assert.equal(p,0);assert.equal(child,1);
   for(const args of [[0,BYTES],[CAP+1,BYTES],[1,15],[1,BYTES+1],[1,139,p],[1,BYTES,child],[1,BYTES,ALL]]){
    assert.throws(()=>raw[RAW](...args),Error);rawDenials++;
   }
   assert.deepEqual(Buffer.from(raw[RAW](2,264,undefined)),wire([row(0,null,true,true,"",local(),world()),row(1,0,true,true,"",local(),world())],2));
  }finally{raw.free();}
  const bad=e.scene.addGroup("bad",{scale:[Math.fround(3.4028234663852886e38/4),1,1],visible:false});
  const child=e.scene.addGroup("overflow",{parent:bad,scale:[8,1,1]});assert.deepEqual([bad,child],[7,8]);
  const tele=e.telemetry(),ids=e.scene.ids(),vis=e.scene.visibilitySnapshot(2,child);
  assert.throws(()=>e.scene.worldMatrix(child),Error);assert.throws(()=>e.scene[API](CAP,BYTES),Error);assert.throws(()=>e.scene[API](2,BYTES,child),Error);
  assert.deepEqual(e.scene[API](1,BYTES,6),derived(rows.slice(5)));assert.deepEqual(e.scene.visibilitySnapshot(2,child),vis);assert.deepEqual(e.scene.ids(),ids);assert.deepEqual(e.telemetry(),tele);
  mark({entry,case:"denials",goldDigest:gd(f.gold),wrapperDenials,rawDenials,empty:empty.toString("hex"),actualRawPositive:true,isolatedInvalidWorld:true,legacyVisibility:true,nextId:true,noReadMutation:true});
 });
 test(entry+": R99 intrinsic packet validation and liveness boundaries",t=>{
  const f=fixture(t,Engine),e=f.e;absent(f,Raw,entry,"transport");const saved=state(e),rows=want(),gold=wire(rows,6),old=Raw.prototype[RAW];let calls=0,coercions=0,reads=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const bad=[undefined,null,true,false,0n,Symbol(),{},hostile,"1",NaN,Infinity,-Infinity,-1,.5,2**32];
  let invalidArgs=0;
  try{
   Raw.prototype[RAW]=()=>{calls++;throw Error("unexpected raw call");};
   for(const v of [...bad,0,CAP+1]){assert.throws(()=>e.scene[API](v,BYTES),TypeError);invalidArgs++;}
   for(const b of [...bad,0,15,BYTES+1]){assert.throws(()=>e.scene[API](6,b),TypeError);invalidArgs++;}
   for(const u of bad.filter(v=>v!==undefined)){assert.throws(()=>e.scene[API](6,BYTES,u),TypeError);invalidArgs++;}
   assert.equal(invalidArgs,49);assert.equal(calls,0);assert.equal(coercions,0);
  }finally{Raw.prototype[RAW]=old;}
  const alter=(offset,value)=>{const b=Buffer.from(gold);b.writeUInt32LE(value,offset);return b;};
  const base=i=>16+124*i, table=16+124*6;
  const detached=Uint8Array.from(gold);structuredClone(detached.buffer,{transfer:[detached.buffer]});
  const sab=new Uint8Array(new SharedArrayBuffer(gold.length));sab.set(gold);
  const split=wire([row(7,null,true,true,"a",local(),world()),row(8,null,true,true,"b",local(),world())],2);split.set([0xc2,0xa2],split.length-2);
  const invalidUtf=Buffer.from(gold);invalidUtf[table]=0xf5;
  const overlong=Buffer.from(gold);overlong.set([0xc0,0x80],table);
  const badPackets=[
   null,undefined,[],new Int8Array(gold),new Uint8ClampedArray(gold),new DataView(gold.buffer,gold.byteOffset,gold.byteLength),new Proxy(Uint8Array.from(gold),{}),{length:gold.length,[Symbol.toStringTag]:"Uint8Array"},sab,detached,
   gold.subarray(0,15),Buffer.concat([gold,Buffer.of(0)]),alter(0,0),alter(4,0),alter(4,7),alter(12,7),alter(base(0)+8,8),alter(base(0)+4,9),alter(base(0)+8,2),alter(base(1)+4,2),alter(base(1),0),alter(base(1)+4,4),alter(base(4)+4,3),alter(base(2)+8,5),alter(base(0)+8,7),
   alter(base(0)+20,0x7fc00000),alter(base(0)+60,0x7f800000),alter(base(0)+72,0x3f800000),
   alter(base(0)+12,1),alter(base(1)+12,1),alter(base(0)+16,0xffffffff),alter(8,0),invalidUtf,split,overlong
  ];
  const leaf=wire(derived(rows.slice(3,4)),4),leafSmall=Buffer.from(leaf);leafSmall.writeUInt32LE(1,12);
  const root0bad=wire(derived(rows.slice(0,5)),6),outside=wire([rows[3],row(3,4,true,false,"",local(),world())],3),extraRoot=wire([rows[5],row(7,null,true,true,"",local(),world())],2);
  let malformed=0;
  try{
   for(const b of badPackets){Raw.prototype[RAW]=()=>{calls++;return b;};assert.throws(()=>e.scene[API](6,BYTES),Error);malformed++;}
   for(const [b,args] of [[gold,[6,BYTES,4]],[root0bad,[6,BYTES,0]],[leafSmall,[4,BYTES,4]],[outside,[4,BYTES,4]],[extraRoot,[2,BYTES,6]],[gold,[6,gold.length-1]],[gold,[5,BYTES]]]){
    Raw.prototype[RAW]=()=>{calls++;return b;};assert.throws(()=>e.scene[API](...args),Error);malformed++;
   }
   assert.equal(malformed,42);assert.equal(calls,42);assert.deepEqual(state(e),saved);
  }finally{Raw.prototype[RAW]=old;}
  const foreign=runInNewContext("new Uint8Array(new ArrayBuffer("+String(gold.length+13)+"),5,"+String(gold.length)+")");foreign.set(gold);
  for(const k of ["length","byteLength","buffer","byteOffset",Symbol.toStringTag])Object.defineProperty(foreign,k,{get(){reads++;throw Error("metadata read");}});
  let accepted;
  try{Raw.prototype[RAW]=()=>{calls++;return foreign;};accepted=e.scene[API](6,BYTES);assert.deepEqual(accepted,rows);assert.equal(reads,0);assert.equal(calls,43);}finally{Raw.prototype[RAW]=old;}
  foreign[0]=0;assert.deepEqual(accepted,rows);assert.deepEqual(state(e),saved);
  assert.deepEqual(e.scene[API](5,BYTES,-0),derived(rows.slice(0,5)));
  const before=new Engine(8,8),beforeScene=before.scene;before.dispose();let livenessCalls=0;
  try{Raw.prototype[RAW]=()=>{livenessCalls++;return gold;};assert.throws(()=>beforeScene[API](6,BYTES),/disposed/i);assert.equal(livenessCalls,0);}finally{Raw.prototype[RAW]=old;}
  const after=new Engine(8,8),afterScene=after.scene;
  try{Raw.prototype[RAW]=()=>{livenessCalls++;after.dispose();return gold;};assert.throws(()=>afterScene[API](6,BYTES),/disposed/i);assert.equal(livenessCalls,1);}finally{Raw.prototype[RAW]=old;}
  mark({entry,case:"transport",goldDigest:gd(f.gold),invalidArgs,invalidRawCalls:0,coercions,malformed,malformedStubCalls:42,metadataReads:reads,foreignOffsetOwned:true,parentZeroAlias:true,prePostDispose:true,unchanged:true});
 });
}
