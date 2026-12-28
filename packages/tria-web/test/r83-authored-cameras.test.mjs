// Original camera-only wire, literal snapshot oracle and live source-node ownership.
// Native ordinary glTF handles are used by the asset-capable CPU entry on Node.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,Model,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const SOURCE="{\"asset\":{\"version\":\"2.0\"},\"cameras\":[{\"name\":\"duplicate\",\"type\":\"perspective\",\"perspective\":{\"aspectRatio\":1.5,\"yfov\":0.75,\"znear\":0.25,\"zfar\":16}},{\"name\":\"duplicate\",\"type\":\"orthographic\",\"orthographic\":{\"xmag\":2,\"ymag\":1,\"znear\":0,\"zfar\":20}},{\"type\":\"perspective\",\"perspective\":{\"yfov\":1,\"znear\":0.5}},{\"name\":\"\",\"type\":\"orthographic\",\"orthographic\":{\"xmag\":-2,\"ymag\":1,\"znear\":-0.0,\"zfar\":12}}],\"nodes\":[{\"name\":\"rig\",\"translation\":[3,0,0],\"children\":[1,2]},{\"name\":\"front\",\"camera\":0,\"translation\":[0,0,4]},{\"name\":\"shared\",\"camera\":0,\"translation\":[1,0,4]},{\"name\":\"ortho\",\"camera\":1,\"translation\":[0,2,5]},{\"name\":\"infinite\",\"camera\":2},{\"name\":\"excluded\",\"camera\":0}],\"scenes\":[{\"nodes\":[0,3,4]},{\"nodes\":[5]}],\"scene\":0}", CAP=2<<20, RECORDS=16384, NAMELIMIT=1<<20;
const API="getAuthoredCameras", RAW="model_authored_camera_snapshot";
const SPECIAL="\ufeffΚαμέρα Ç📷\"\u0000\n";
const NAMES=["front","shared","ortho","infinite"], XYZ=[[3,0,4],[4,0,4],[0,2,5],[0,0,0]];
const ORDINALS=[1,2,3,4,5], CAMERAS=[0,0,1,2,0];
const DEFS=[
 {index:0,name:"duplicate",projection:{kind:"perspective",yfov:.75,znear:.25,aspectRatio:1.5,zfar:16}},
 {index:1,name:"duplicate",projection:{kind:"orthographic",xmag:2,ymag:1,znear:0,zfar:20}},
 {index:2,name:null,projection:{kind:"perspective",yfov:1,znear:.5,aspectRatio:null,zfar:null}},
 {index:3,name:"",projection:{kind:"orthographic",xmag:-2,ymag:1,znear:-0,zfar:12}},
];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R83_CAM_WEB "+JSON.stringify(row));
function glb(source=SOURCE){
 const text=Buffer.from(source),n=Math.ceil(text.length/4)*4,b=Buffer.alloc(20+n,32);
 b.write("glTF",0);b.writeUInt32LE(2,4);b.writeUInt32LE(b.length,8);b.writeUInt32LE(n,12);b.write("JSON",16);text.copy(b,20);return b;
}
function namedSource(name){return '{"asset":{"version":"2.0"},"cameras":[{"name":'+JSON.stringify(name)+',"type":"perspective","perspective":{"yfov":1,"znear":0.5}}],"scenes":[{}]}';}
function manySource(n,bound=false){
 const def='{"type":"perspective","perspective":{"yfov":1,"znear":0.5}}';
 return '{"asset":{"version":"2.0"},"cameras":['+Array(n).fill(def).join(",")+']'+(bound?',"nodes":[{"name":"cap-bound","camera":0}],"scenes":[{"nodes":[0]}]}':',"scenes":[{}]}');
}
function make(t,Type=Asset){
 const e=new Type(48,40);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
 const geometry=e.geometries.create({positions:[-1,-1,0,1,-1,0,0,1,0],indices:[0,1,2]});
 const material=e.materials.create({unlit:true});
 e.scene.addMesh("ordinary visible",geometry,material);return e;
}
function rawMake(t){
 const e=new AssetRaw(48,40);t.after(()=>e.free());
 e.set_camera_with_up(Float32Array.of(0,0,4),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.25,32);
 e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));
 const g=e.primitive_geometry("box"),m=e.set_material(undefined,"unlit",Float64Array.of(1));
 e.add_node("ordinary visible",undefined,g,m,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);return e;
}
const frame=e=>{const r=Buffer.from(e.renderCpu());assert.equal(r.length,48*40*4);assert.ok(r.some((v,i)=>i%4===0&&v>40));return r;};
const state=e=>({camera:e.camera.get(),ids:e.scene.ids(),json:e.exportSceneJson(),plain:Buffer.from(e.exportGlb({camera:false})),active:Buffer.from(e.exportGlb({camera:true})),telemetry:e.telemetry()});
const rawState=e=>({camera:[...e.camera_values()],json:e.export_scene_json(),plain:Buffer.from(e.export_scene_glb(false)),active:Buffer.from(e.export_scene_glb(true)),telemetry:e.telemetry_json()});
function jsonGlb(b){assert.equal(b.toString("ascii",0,4),"glTF");assert.equal(b.readUInt32LE(8),b.length);return JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));}
function ids(e,m){
 const out=NAMES.map((n,i)=>{const id=m.find(n);assert.notEqual(id,undefined,n);assert.deepEqual([...e.scene.worldMatrix(id)].slice(12,15),XYZ[i]);return id;});
 assert.equal(m.find("excluded"),undefined);return [...out,null];
}
function rawIds(e,m){
 const root=e.model_root(m),out=NAMES.map((n,i)=>{const found=e.find_nodes(n,root);assert.equal(found.length,1);assert.deepEqual([...e.node_local_to_world(found[0],Float32Array.of(0,0,0))],XYZ[i]);return found[0];});
 assert.equal(e.find_nodes("excluded",root).length,0);return [...out,null];
}
function expected(ids){return {definitions:structuredClone(DEFS),bindings:ORDINALS.map((sourceNode,i)=>({sourceNode,cameraIndex:CAMERAS[i],nodeId:ids[i]}))};}
function packet(ids){
 const b=Buffer.alloc(242);let at=0;
 const u=v=>{b.writeUInt32LE(v,at);at+=4;};const f=v=>{b.writeFloatLE(v,at);at+=4;};
 [1,4,5,18].forEach(u);
 for(const [head,values] of [[[0,7,0,9],[.75,.25,1.5,16]],[[1,1,9,9],[2,1,0,20]],[[0,0,18,0],[1,.5,0,0]],[[1,1,18,0],[-2,1,-0,12]]]){head.forEach(u);values.forEach(f);}
 for(let i=0;i<5;i++){[ORDINALS[i],CAMERAS[i],ids[i]===null?0:1,ids[i]??0].forEach(u);}
 b.write("duplicateduplicate",at);assert.equal(at+18,b.length);return b;
}
function requireApi(m,label){
 assert.equal(typeof m[API],"function","R83_AUTHORED_CAMERAS_OLD_GAP "+label);
}
function requireRaw(label){assert.equal(typeof AssetRaw.prototype[RAW],"function","R83_AUTHORED_CAMERAS_RAW_OLD_GAP "+label);}
test("R83 retained source scene and active frame",t=>{
 const e=make(t),prior=frame(e),camera=e.camera.get(),source=glb(),m=e.models.loadGlb(source,{name:"camera rig",lights:false});
 assert.ok(m instanceof Model);const live=ids(e,m);assert.equal(live.filter(x=>x!==null).length,4);
 assert.deepEqual(m.clips,[]);assert.deepEqual(e.camera.get(),camera);assert.deepEqual(frame(e),prior);
 const plain=jsonGlb(Buffer.from(e.exportGlb({camera:false}))),active=jsonGlb(Buffer.from(e.exportGlb({camera:true})));
 assert.equal((plain.cameras??[]).length,0);assert.equal(active.cameras.length,1);
 const base=make(t,Base);assert.equal(base.models,undefined);assert.equal(typeof BaseRaw.prototype[RAW],"undefined");
 const raw=rawMake(t),rm=raw.load_glb(source,"camera rig",false);assert.equal(rawIds(raw,rm).filter(x=>x!==null).length,4);
 const wireHash={bytes:Buffer.byteLength(SOURCE),sha256:sha(Buffer.from(SOURCE))},glbHash={bytes:source.length,sha256:sha(source)};
 assert.deepEqual(wireHash,{bytes:731,sha256:"81689579d69564cf33539419c82254ca377e8fc0bd54da9d57e0a5bb7ad66146"});
 assert.deepEqual(glbHash,{bytes:752,sha256:"d68758564b4170276eeec0318222b465b3ea8a70f2029e0f24c9bb2ea3f181e6"});
 mark({case:"healthy-scene",selected:4,excluded:1,frameExact:true,activeCamera:true,ordinaryExport:true,baseNotAssets:true,wire:wireHash,glb:glbHash});
});
test("R83 retained ordinary glTF resolver and OBJ loading",async t=>{
 const e=make(t);let resolves=0;
 const m=await e.models.loadGltf(SOURCE,()=>{resolves++;throw Error("unexpected resource");},{lights:false});
 assert.equal(resolves,0);assert.equal(ids(e,m).filter(x=>x!==null).length,4);
 const obj=e.models.loadObj(Buffer.from("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"));
 assert.ok(obj instanceof Model);assert.deepEqual(obj.clips,[]);mark({case:"healthy-load",resolverCalls:resolves,obj:true,selected:4});
});
test("R83 literal packet and no camera or scene mutation",t=>{
 const e=make(t),source=glb(),beforeFrame=frame(e),m=e.models.loadGlb(source,{lights:false});
 requireApi(m,"packet");requireRaw("packet");
 const live=ids(e,m),before=state(e),gold=expected(live),bytes=packet(live);
 assert.equal(bytes.length,242);assert.deepEqual(m[API](bytes.length),gold);assert.deepEqual(state(e),before);
 const raw=rawMake(t),rid=raw.load_glb(source,"camera rig",false),rawBefore=rawState(raw),rawLive=rawIds(raw,rid),rawGold=packet(rawLive);
 const out=raw[RAW](rid,rawGold.length);assert.ok(out instanceof Uint8Array);assert.deepEqual(Buffer.from(out),rawGold);
 const rawHex=Buffer.from(out).toString("hex");out.fill(0);
 const zeroIds=[0,...live.slice(1)],original=AssetRaw.prototype[RAW];
 try{AssetRaw.prototype[RAW]=()=>new Uint8Array(packet(zeroIds));assert.deepEqual(m[API](),expected(zeroIds));assert.equal(m[API]().bindings[0].nodeId,0);assert.equal(m[API]().bindings[4].nodeId,null);}
 finally{AssetRaw.prototype[RAW]=original;}
 console.log("R83_CAM_WEB_PACKET "+JSON.stringify({wrapperIds:live,rawIds:rawLive,rawHex,mockZero:true,zeroIds,zeroHex:packet(zeroIds).toString("hex")}));
 assert.deepEqual(Buffer.from(raw[RAW](rid,CAP)),rawGold);assert.deepEqual(rawState(raw),rawBefore);
 source.fill(0);const mutable=m[API]();try{mutable.definitions[0].projection.yfov=999;mutable.bindings[0].nodeId=null;}catch{/* frozen detached snapshot also valid */}
 assert.deepEqual(m[API](),gold);assert.deepEqual(state(e),before);assert.deepEqual(frame(e),beforeFrame);
 mark({case:"packet",bytes:242,rawExact:true,owned:true,frameExact:true,stateExact:true,mockZeroDistinct:true});
});
test("R83 live source association is not a name lookup or clone binding",t=>{
 const e=make(t),source=glb(),first=e.models.loadGlb(source,{name:"first",lights:false});
 requireApi(first,"lifetime");
 const second=e.models.loadGlb(source,{name:"second",lights:false}),a=ids(e,first),b=ids(e,second);
 assert.notDeepEqual(a,b);const [front,shared]=a,copy=e.scene.duplicateSubtree(front);
 assert.notEqual(copy.root,front);assert.deepEqual(first[API](),expected(a));
 e.scene.setParent(front,null,true);e.scene.setPosition(front,2,3,4);
 assert.deepEqual([...e.scene.worldMatrix(front)].slice(12,15),[2,3,4]);assert.deepEqual(first[API](),expected(a));
 e.scene.remove(shared);const replacement=e.scene.addGroup("shared",{parent:first.root});assert.notEqual(replacement,shared);a[1]=null;
 assert.deepEqual(first[API](),expected(a));assert.deepEqual(second[API](),expected(b));
 first.remove();assert.equal(e.scene.get(front).name,"front");assert.equal(e.scene.get(copy.root).name,"front");assert.throws(()=>first[API]());
 e.importSceneJson(e.exportSceneJson());assert.throws(()=>second[API]());
 mark({case:"lifetime",twins:true,reparent:true,duplicateUnbound:true,retiredNull:true,replacementNotRebound:true,stale:true,sceneReplaced:true});
});
test("R83 names Unicode and absent vs empty, JSON route",async t=>{
 const e=make(t),m=e.models.loadGlb(glb(),{lights:false});requireApi(m,"names");
 let calls=0;const special=await e.models.loadGltf(namedSource(SPECIAL),()=>{calls++;throw Error("unexpected fetch");},{lights:false});
 assert.equal(calls,0);assert.deepEqual(special[API](),{definitions:[{index:0,name:SPECIAL,projection:{kind:"perspective",yfov:1,znear:.5,aspectRatio:null,zfar:null}}],bindings:[]});
 const packetLength=48+Buffer.byteLength(SPECIAL);assert.deepEqual(special[API](packetLength),special[API]());assert.throws(()=>special[API](packetLength-1));
 assert.equal(m[API]().definitions[2].name,null);assert.equal(m[API]().definitions[3].name,"");assert.ok(Object.is(m[API]().definitions[3].projection.znear,-0));
 mark({case:"names",nameBytes:Buffer.byteLength(SPECIAL),bom:true,nul:true,emptyDistinct:true,signedZero:true,resolverCalls:calls});
});
test("R83 strict cap boundary, invalid values before raw and ABI parser denial",t=>{
 const e=make(t),m=e.models.loadGlb(glb(),{lights:false});requireApi(m,"denials");requireRaw("denials");
 const live=ids(e,m),gold=packet(live),before=state(e),original=AssetRaw.prototype[RAW];let calls=0,coercions=0;
 AssetRaw.prototype[RAW]=function(...a){calls++;return original.apply(this,a);};
 try{
  const hostile={valueOf(){coercions++;return CAP;},toString(){coercions++;return "cap";}};
  for(const invalid of [null,"242",false,NaN,Infinity,-1,1.5,CAP+1,hostile])assert.throws(()=>m[API](invalid));
  assert.equal(calls,0);assert.equal(coercions,0);
  for(const valid of [0,241])assert.throws(()=>m[API](valid));assert.equal(calls,2);
  assert.deepEqual(m[API](242),expected(live));assert.equal(calls,3);
 }finally{AssetRaw.prototype[RAW]=original;}
 const bad=[],word=(at,n)=>{const v=Buffer.from(gold);v.writeUInt32LE(n,at);return new Uint8Array(v);};
 bad.push(new Uint8Array(gold.subarray(0,15)),new Uint8Array(gold.subarray(0,-1)),new Uint8Array(Buffer.concat([gold,Buffer.from([0])])),word(0,2),word(4,0xffffffff),word(8,0xffffffff),word(12,0xffffffff),word(16,2),word(20,8),word(24,1),word(28,19),word(32,0x7fc00000),word(16+2*32+4,2),word(16+2*32+24,0x80000000),word(144+16,1),word(144+4,4),word(144+8,2),word(144+4*16+12,17));
 const badUtf8=Buffer.from(gold);badUtf8[224]=255;bad.push(new Uint8Array(badUtf8),new Uint16Array(gold.length),new Uint8Array(new SharedArrayBuffer(gold.length)));
 try{for(const value of bad){AssetRaw.prototype[RAW]=()=>value;assert.throws(()=>m[API]());assert.deepEqual(state(e),before);}}
 finally{AssetRaw.prototype[RAW]=original;}
 assert.deepEqual(m[API](),expected(live));mark({case:"denials",invalidCaps:9,coercions:0,nativeCaps:2,badPackets:bad.length,stateExact:true});
});
test("R83 additive retention budget exact boundary does not invalidate legacy imported models",t=>{
 const e=make(t),probe=e.models.loadGlb(glb(),{lights:false});requireApi(probe,"retention");
 for(const [n,bound] of [[RECORDS,false],[RECORDS+1,false],[RECORDS-1,true],[RECORDS,true]]){
  const m=e.models.loadGlb(glb(manySource(n,bound)),{lights:false});
  assert.ok(m instanceof Model);
  if(n+Number(bound)<=RECORDS){const result=m[API]();assert.equal(result.definitions.length,n);assert.equal(result.bindings.length,Number(bound));
   for(let i=0;i<n;i++){const d=result.definitions[i];assert.equal(d.index,i);assert.equal(d.name,null);assert.deepEqual(d.projection,{kind:"perspective",yfov:1,znear:.5,aspectRatio:null,zfar:null});}
   if(bound)assert.deepEqual(result.bindings,[{sourceNode:0,cameraIndex:0,nodeId:m.find("cap-bound")}]);
  }else assert.throws(()=>m[API]());
  m.remove();
 }
 for(const n of [NAMELIMIT,NAMELIMIT+1]){
  const name="q".repeat(n),m=e.models.loadGlb(glb(namedSource(name)),{lights:false});assert.ok(m instanceof Model);
  if(n===NAMELIMIT){const v=m[API]();assert.equal(v.definitions[0].name,name);assert.deepEqual(v.bindings,[]);}
  else assert.throws(()=>m[API]());
  m.remove();
 }
 mark({case:"retention",recordBoundary:true,combinedBoundary:true,nameBoundary:true,legacyLoadValid:true});
});
test("R83 OBJ empty snapshot and disposed owner no raw call",t=>{
 const e=make(t),m=e.models.loadObj(Buffer.from("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"));
 requireApi(m,"empty-disposed");assert.deepEqual(m[API](16),{definitions:[],bindings:[]});assert.throws(()=>m[API](15));
 const doomed=new Asset(8,8),loaded=doomed.models.loadGlb(glb(),{lights:false});doomed.dispose();
 const original=AssetRaw.prototype[RAW];let calls=0;
 try{AssetRaw.prototype[RAW]=()=>{calls++;throw Error("not called");};assert.throws(()=>loaded[API]());assert.equal(calls,0);}
 finally{AssetRaw.prototype[RAW]=original;}
 mark({case:"empty-disposed",empty:true,cap:true,disposedRawCalls:0});
});
