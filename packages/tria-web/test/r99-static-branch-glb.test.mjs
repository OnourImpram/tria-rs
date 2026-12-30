// R99 test-first: explicit bounded static branch GLB export on both CPU entrypoints.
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
const API="exportGlbBranch",RAW="export_scene_glb_branch",CAP=64*1024*1024,W=64,H=48;
const sha=b=>createHash("sha256").update(b).digest("hex");
const P=[-.25,-.25,0,.25,-.25,0,0,.25,0],N=[0,0,1,0,0,1,0,0,1],UV=[0,0,1,0,.5,1];
const RED=[1,0,0,1],GREEN=[0,1,0,1],BLUE=[0,0,1,1],PIX=[255,0,0,255,0,255,0,255,0,0,255,255,255,255,255,255];
const whole=e=>Buffer.from(e.exportGlb({camera:false}));
function mark(entry,kind,fields,wires){
 const vals=Object.entries(wires).map(([label,bytes])=>({entry,kind,label,hex:Buffer.from(bytes).toString("hex")}));
 const lines=vals.map(x=>JSON.stringify(x));
 for(const line of lines){assert.ok(Buffer.byteLength(line)<32768);console.log("R99_BRANCH_WEB_BYTES "+line);}
 console.log("R99_BRANCH_WEB "+JSON.stringify({entry,kind,...fields,wireCount:vals.length,wireSha256:sha(lines.join("\n"))}));
}
function decode(b){
 assert.equal(b.toString("ascii",0,4),"glTF");assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);
 const n=b.readUInt32LE(12);assert.equal(b.toString("ascii",16,20),"JSON");
 const j=JSON.parse(b.toString("utf8",20,20+n));assert.equal(b.toString("ascii",24+n,28+n),"BIN\0");
 const bin=b.subarray(28+n);assert.equal(b.readUInt32LE(20+n),bin.length);return {j,bin};
}
function access(j,bin,i){
 const a=j.accessors[i],v=j.bufferViews[a.bufferView],w={SCALAR:1,VEC2:2,VEC3:3,VEC4:4}[a.type],s={5123:2,5125:4,5126:4}[a.componentType];
 assert.ok(w&&s);const off=(v.byteOffset??0)+(a.byteOffset??0),stride=v.byteStride??w*s;
 const rows=[];for(let k=0;k<a.count;k++)for(let q=0;q<w;q++){const p=off+k*stride+q*s;assert.ok(p+s<=bin.length);rows.push(a.componentType===5126?bin.readFloatLE(p):a.componentType===5123?bin.readUInt16LE(p):bin.readUInt32LE(p));}return rows;
}
function chartGlb(b,textured=false){
 const {j,bin}=decode(b);assert.deepEqual(j.scenes[j.scene].nodes,[0]);
 assert.deepEqual(j.nodes.map(n=>n.name),["ancestor","selected","red-a","red-b","green","masked"]);
 assert.deepEqual(j.nodes.map(n=>n.children??[]),[[1],[2,3,4,5],[],[],[],[]]);
 assert.deepEqual(j.nodes.map(n=>n.translation??[0,0,0]),[[1,0,0],[-.5,0,0],[-.5,-.5,0],[.5,-.5,0],[0,.5,0],[0,0,0]]);
 assert.deepEqual(j.nodes.map(n=>n.scale??[1,1,1]),[[2,1,1],...[1,2,3,4,5].map(()=>[1,1,1])]);
 assert.equal(j.nodes[2].mesh,j.nodes[3].mesh);assert.notEqual(j.nodes[2].mesh,j.nodes[4].mesh);
 for(const i of [0,1,5])assert.equal(j.nodes[i].mesh,undefined);
 assert.equal(j.meshes.length,2);assert.equal(j.materials.length,2);
 for(const [i,c]of [[2,RED],[4,textured?[1,1,1,1]:GREEN]]){
  const p=j.meshes[j.nodes[i].mesh].primitives;assert.equal(p.length,1);
  assert.equal(p[0].mode??4,4);assert.deepEqual(Object.keys(p[0].attributes).sort(),["NORMAL","POSITION","TEXCOORD_0"]);
  for(const [k,v]of [["POSITION",P],["NORMAL",N],["TEXCOORD_0",UV]])assert.deepEqual(access(j,bin,p[0].attributes[k]),v);
  assert.deepEqual(access(j,bin,p[0].indices),[0,1,2]);
  const m=j.materials[p[0].material];assert.deepEqual(m.pbrMetallicRoughness.baseColorFactor??[1,1,1,1],c);assert.ok(m.extensions.KHR_materials_unlit);
 }
 for(const k of ["skins","animations","cameras"])assert.equal(j[k],undefined);
 assert.equal(j.extensions?.KHR_lights_punctual,undefined);
 assert.equal(j.images?.length??0,textured?1:0);
 return j;
}
function make(t,Engine,reference=false,textured=false){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});e.scene.setActiveDrawLayerMask(1);
 if(reference)e.lights.clearSun();
 const g=e.geometries.create({positions:P,normals:N,uvs:UV,indices:[0,1,2]});
 const excluded=e.geometries.create({positions:P.map((v,i)=>i%3===0?v+7:v),normals:N,uvs:UV,indices:[0,1,2]});
 const red=e.materials.create({unlit:true,baseColor:RED});
 let green;if(textured){const tx=e.textures.create({width:2,height:2,data:Uint8Array.from(PIX)},{wrapU:"clamp",wrapV:"mirror",filter:"nearest"});green=e.materials.create({unlit:true,baseColor:[1,1,1,1],texture:tx});}
 else green=e.materials.create({unlit:true,baseColor:GREEN});
 const blue=e.materials.create({unlit:true,baseColor:BLUE});
 const a=reference?e.scene.addGroup("ancestor",{position:[1,0,0],scale:[2,1,1]}):e.scene.addMesh("ancestor",excluded,blue,{position:[1,0,0],scale:[2,1,1]});
 const s=e.scene.addGroup("selected",{parent:a,position:[-.5,0,0]});
 const redA=e.scene.addMesh("red-a",g,red,{parent:s,position:[-.5,-.5,0]});
 const redB=e.scene.addMesh("red-b",g,red,{parent:s,position:[.5,-.5,0]});
 const gr=e.scene.addMesh("green",g,green,{parent:s,position:[0,.5,0]});
 const masked=reference?e.scene.addGroup("masked",{parent:s}):e.scene.addMesh("masked",excluded,blue,{parent:s});
 let outside=null;
 if(!reference){
  e.scene.setDrawLayerMask(masked,2);
  const h=e.scene.addMesh("hidden",excluded,blue,{parent:s,visible:false});
  e.scene.addMesh("hidden-child",excluded,blue,{parent:h});
  e.scene.addMesh("sibling",excluded,blue,{parent:a});
  outside=e.scene.addMesh("outside",g,red,{position:[0,-1,0]});
 }
 return {e,a,s,redA,redB,gr,masked,outside,g,red,green,blue,excluded};
}
function stamp(f){
 const e=f.e,ids=e.scene.ids();
 return {ids,roots:e.scene.children(),nodes:ids.map(i=>e.scene.get(i)),parts:ids.map(i=>e.scene.partBindings(i,4,16)),
  attributes:[e.geometries.readAttributes(f.g,108),e.geometries.readAttributes(f.excluded,108)],
  layer:e.scene.getActiveDrawLayerMask(),telemetry:e.telemetry(),glb:whole(e).toString("hex")};
}
function ref(t,Engine,textured=false){const f=make(t,Engine,true,textured);const b=whole(f.e);chartGlb(b,textured);return {f,b,frame:Buffer.from(f.e.renderCpu())};}
function rawOwner(t,Raw){const r=new Raw(8,8);t.after(()=>r.free());const g=r.primitive_geometry("box"),m=r.set_material(undefined,"unlit",Float64Array.of(1)),n=r.add_node("raw",undefined,g,m,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);return {r,g,n};}
function absent(t,f,r,Raw,entry,kind){
 const types=[typeof f.e[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);
 f.e.renderCpu();
 const before=stamp(f);assert.throws(()=>f.e[API](f.s,CAP),TypeError);assert.deepEqual(stamp(f),before);
 const {r:raw,g,n}=rawOwner(t,Raw),old=Buffer.from(raw.export_scene_glb(false)),packet=Buffer.from(raw.geometry_attributes_snapshot(g,65536));
 assert.throws(()=>raw[RAW](n,CAP),TypeError);assert.deepEqual(Buffer.from(raw.export_scene_glb(false)),old);
 assert.deepEqual(Buffer.from(raw.geometry_attributes_snapshot(g,65536)),packet);
 mark(entry,kind,{absent:true,types,wrapperError:"TypeError",rawError:"TypeError",unchanged:true},{reference:r.b});
 assert.fail("R99_STATIC_BRANCH_REQUIRED");
}
const entries=[["CPU",Base,BaseRaw,false],["GPU-capable CPU",Asset,AssetRaw,true]];
for(const [entry,Engine,Raw,hasAssets]of entries){
 test(entry+": R99 existing whole export and manually isolated reference",t=>{
  const f=make(t,Engine),r=ref(t,Engine),beforeImg=Buffer.from(f.e.renderCpu()),before=stamp(f),all=whole(f.e);
  assert.notDeepEqual(all,r.b);assert.ok(decode(all).j.nodes.some(n=>n.name==="outside"));assert.ok(decode(all).j.nodes.some(n=>n.name==="sun"));
  assert.deepEqual(stamp(f),before);assert.deepEqual(Buffer.from(f.e.renderCpu()),beforeImg);
  mark(entry,"control",{wholeRetained:true,manualReference:true,unchanged:true},{reference:r.b,whole:all,rgba:r.frame});
 });
 test(entry+": R99 selected branch placement and owned result",t=>{
  const f=make(t,Engine),r=ref(t,Engine);absent(t,f,r,Raw,entry,"branch");
  const image=Buffer.from(f.e.renderCpu()),before=stamp(f),len=r.b.length;
  const got=f.e[API](f.s,len);assert.ok(got instanceof Uint8Array);assert.deepEqual(Buffer.from(got),r.b);got[0]^=255;
  assert.deepEqual(Buffer.from(f.e[API](f.s,len+1)),r.b);assert.deepEqual(stamp(f),before);assert.deepEqual(Buffer.from(f.e.renderCpu()),image);
  // The literal pre-export full scene intentionally differs; only the reconstructed reference equals the branch.
  const leaf=Buffer.from(f.e[API](f.redA,CAP)),leafDoc=decode(leaf).j;assert.deepEqual(leafDoc.nodes.map(n=>n.name),["ancestor","selected","red-a"]);
  f.e.scene.setParent(f.s,f.outside,false);const moved=Buffer.from(f.e[API](f.s,CAP));assert.deepEqual(decode(moved).j.nodes.map(n=>n.name),["outside","selected","red-a","red-b","green","masked"]);
  f.e.scene.setParent(f.s,f.a,false);assert.deepEqual(Buffer.from(f.e[API](f.s,CAP)),r.b);
  const textured=make(t,Engine,false,true),tr=ref(t,Engine,true),tb=Buffer.from(textured.e[API](textured.s,CAP));assert.deepEqual(tb,tr.b);chartGlb(tb,true);
  let reload=null;if(hasAssets){const copy=new Engine(W,H);t.after(()=>copy.dispose());copy.camera.setOrthographic({eye:[0,0,8],target:[0,0,0],up:[0,1,0],xMag:2,yMag:1.5,near:.25,far:32});copy.setClearColor([0,0,0,1]);copy.postProcess.set({toneMap:"linear"});copy.models.loadGlb(r.b,{name:"branch",lights:false});reload=Buffer.from(copy.renderCpu());assert.deepEqual(reload,r.frame);}
  const next=f.e.scene.addGroup("next");assert.equal(next,10);f.e.scene.remove(next);assert.throws(()=>f.e[API](next,CAP),/no such object/);
  mark(entry,"branch",{owned:true,unchanged:true,reparent:true,next,imported:hasAssets},{reference:r.b,leaf,moved,texture:tb,rgba:r.frame,...(reload?{reload}:{})});
 });
 test(entry+": R99 selected active denials and strict primitive bounds",t=>{
  const f=make(t,Engine),r=ref(t,Engine);absent(t,f,r,Raw,entry,"denials");const e=f.e;
  e.renderCpu();const before=stamp(f),orig=Raw.prototype[RAW];let calls=0,coercions=0;
  const hostile={valueOf(){coercions++;return 0;},toString(){coercions++;return "0";}};
  const ids=[-1,1.5,NaN,Infinity,2**32,"1",null,undefined,hostile,1n];
  const caps=[-1,1.5,NaN,Infinity,CAP+1,"100",null,undefined,hostile,1n];
  try{Raw.prototype[RAW]=function(...args){calls++;return orig.apply(this,args);};
   for(const id of ids)assert.throws(()=>e[API](id,CAP));
   for(const cap of caps)assert.throws(()=>e[API](f.s,cap));
   assert.equal(calls,0);assert.equal(coercions,0);
  }finally{Raw.prototype[RAW]=orig;}
  for(const cap of [0,r.b.length-1])assert.throws(()=>e[API](f.s,cap),/max_bytes/);
  assert.throws(()=>e[API](0xffffffff,CAP),/no such object/);
  assert.throws(()=>e[API](f.masked,CAP),/meshes/);assert.deepEqual(stamp(f),before);
  const g=e.geometries.create({positions:[0,0,0],indices:[0],topology:"points"}),n=e.scene.addMesh("point",g,f.red,{parent:f.s});
  const s=stamp(f);assert.throws(()=>e[API](f.s,CAP),/topology/);assert.deepEqual(stamp(f),s);
  e.scene.setDrawLayerMask(n,0);const mask=Buffer.from(e[API](f.s,CAP));assert.ok(decode(mask).j.nodes.some(q=>q.name==="point"&&q.mesh===undefined));
  e.scene.setVisible(n,false);assert.deepEqual(Buffer.from(e[API](f.s,CAP)),r.b);e.scene.setVisible(f.a,false);assert.throws(()=>e[API](f.s,CAP),/node/);
  const {r:raw,n:rawId}=rawOwner(t,Raw);const b=Buffer.from(raw[RAW](rawId,CAP));assert.throws(()=>raw[RAW](rawId,b.length-1),/max_bytes/);assert.throws(()=>raw[RAW](0xffffffff,CAP),/no such object/);
  assert.deepEqual(Buffer.from(raw[RAW](rawId,b.length)),b);
  mark(entry,"denials",{primitiveIds:ids.length,primitiveCaps:caps.length,coercions,calls,scope:true,raw:true,unchanged:true},{reference:r.b,masked:mask,raw:b});
 });
 test(entry+": R99 intrinsic result transport and liveness",t=>{
  const f=make(t,Engine),r=ref(t,Engine);absent(t,f,r,Raw,entry,"transport");
  f.e.renderCpu();const before=stamp(f),old=Raw.prototype[RAW];let calls=0,traps=0;
  const foreign=runInNewContext("(()=>{const a=new Uint8Array(incoming.length+4);a.set(incoming,2);return a.subarray(2,-2)})()",{incoming:[...r.b]});
  for(const k of ["buffer","byteOffset","byteLength","length"])Object.defineProperty(foreign,k,{get(){traps++;throw Error("poison");}});
  try{Raw.prototype[RAW]=function(id,cap){calls++;assert.equal(id,f.s);assert.equal(cap,r.b.length);return foreign;};
   const b=f.e[API](f.s,r.b.length);assert.ok(b instanceof Uint8Array);assert.deepEqual(Buffer.from(b),r.b);b[0]^=255;
   const clean=runInNewContext("(()=>{const a=new Uint8Array(incoming.length+4);a.set(incoming,2);return a.subarray(2,-2)})()",{incoming:[...r.b]});
   assert.deepEqual([...foreign],[...clean]);
   assert.equal(calls,1);assert.equal(traps,0);
  }finally{Raw.prototype[RAW]=old;}
  const detached=new Uint8Array(8);structuredClone(detached.buffer,{transfer:[detached.buffer]});
  const invalid=[new Uint16Array(8),Object.create(Uint8Array.prototype),new Proxy(new Uint8Array(3),{}),new Uint8Array(new SharedArrayBuffer(8)),detached,new Uint8Array(r.b.length+1)];
  try{for(const v of invalid){Raw.prototype[RAW]=()=>v;assert.throws(()=>f.e[API](f.s,r.b.length));}}
  finally{Raw.prototype[RAW]=old;}
  assert.deepEqual(stamp(f),before);
  const dead=new Engine(8,8);dead.dispose();let deadCalls=0;
  try{Raw.prototype[RAW]=()=>{deadCalls++;return r.b;};assert.throws(()=>dead[API](0,CAP),/disposed/);}finally{Raw.prototype[RAW]=old;}
  assert.equal(deadCalls,0);
  const late=new Engine(8,8);try{Raw.prototype[RAW]=()=>{late.dispose();return Uint8Array.from(r.b);};assert.throws(()=>late[API](0,CAP),/disposed/);}finally{Raw.prototype[RAW]=old;}
  mark(entry,"transport",{oneCall:calls===1,poisonTraps:traps,invalid:invalid.length,deadCalls,postLive:true,unchanged:true},{reference:r.b});
 });
}
