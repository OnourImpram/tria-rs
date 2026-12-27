// Original ordinary PLY geometry adoption; both real WASM entries, no external model.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const CAP=8*1024*1024,W=96,H=80;
const POS=[[-.75,-.5,0],[.75,-.5,0],[-.25,.75,0]],RAW_UV=[[.125,.25],[.75,.5],[.25,.875]],UV=[[.125,.75],[.75,.5],[.25,.125]],RGB=[[255,0,0],[0,255,0],[0,0,255]],RGBA=[[1,0,0,1],[0,1,0,1],[0,0,1,1]];
const TRI=[0,1,2],EDGE=[0,1,1,2,1,0,0,1],NORMAL=[0,0,1],MODES={triangles:4,lines:1,points:0};
const SEAM=Buffer.from("ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nelement face 2\nproperty list uchar int vertex_indices\nproperty list uchar float texcoord\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nend_header\n-0.75 -0.5 0 0 0 1\n0.75 -0.5 0 0 0 1\n0.75 0.5 0 0 0 1\n-0.75 0.5 0 0 0 1\n3 0 1 2 6 0 0 1 0 1 1 255 0 0 255\n3 0 2 3 6 0.25 0 1 1 0 1 0 255 0 128\n");
const SPLAT=Buffer.from("ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nproperty float f_dc_0\nproperty float f_dc_1\nproperty float f_dc_2\nproperty float opacity\nproperty float scale_0\nproperty float scale_1\nproperty float scale_2\nproperty float rot_0\nproperty float rot_1\nproperty float rot_2\nproperty float rot_3\nend_header\n0 0 0 0 0 0 1 -2 -2 -2 1 0 0 0\n");
const STL=Buffer.from("solid prior\nfacet normal 0 0 1\nouter loop\nvertex -0.75 -0.5 0\nvertex 0.75 -0.5 0\nvertex -0.25 0.75 0\nendloop\nendfacet\nendsolid prior\n");
function wire(enc,mode,aliases=true){
 const format=({ascii:"ascii",le:"binary_little_endian",be:"binary_big_endian"})[enc];
 const names=aliases?["px","py","pz","normalx","normaly","normalz","tx","ty"]:["x","y","z","nx","ny","nz","u","v"];
 const colors=aliases?["diffuse_r","diffuse_g","diffuse_b"]:["red","green","blue"];
 let h=`ply\nformat ${format} 1.0\nelement vertex 3\n`;
 for(const n of names)h+=`property float ${n}\n`;
 for(const n of colors)h+=`property uchar ${n}\n`;
 if(mode==="triangles")h+="element face 1\nproperty list uchar int vertex_indices\n";
 if(mode==="lines")h+="element edge 4\nproperty int vertex1\nproperty int vertex2\n";
 h+="end_header\n";
 if(enc==="ascii"){
  let body="-0.75 -0.5 0 0 0 1 0.125 0.25 255 0 0\n0.75 -0.5 0 0 0 1 0.75 0.5 0 255 0\n-0.25 0.75 0 0 0 1 0.25 0.875 0 0 255\n";
  if(mode==="triangles")body+="3 0 1 2\n";
  if(mode==="lines")body+="0 1\n1 2\n1 0\n0 1\n";
  return Buffer.from(h+body);
 }
 const records=Buffer.alloc(3*35+(mode==="triangles"?13:mode==="lines"?32:0));
 for(let i=0;i<3;i++){[...POS[i],...NORMAL,...RAW_UV[i]].forEach((v,j)=>enc==="le"?records.writeFloatLE(v,35*i+4*j):records.writeFloatBE(v,35*i+4*j));records.set(RGB[i],35*i+32);}
 let at=105;
 if(mode==="triangles")records[at++]=3;
 const ids=mode==="triangles"?TRI:mode==="lines"?EDGE:[];
 ids.forEach((v,i)=>enc==="le"?records.writeUInt32LE(v,at+4*i):records.writeUInt32BE(v,at+4*i));
 return Buffer.concat([Buffer.from(h),records]);
}
function expected(mode){
 return {positions:POS.flat(),normals:Array.from({length:3},()=>NORMAL).flat(),uvs:UV.flat(),colors:RGBA.flat(),indices:mode==="lines"?EDGE:TRI,topology:mode};
}
function seamExpected(){
 const a=[-.75,-.5,0],b=[.75,-.5,0],c=[.75,.5,0],d=[-.75,.5,0],red=[1,0,0,1],green=[0,1,0,Math.fround(128/255)];
 return {positions:[a,b,c,d,a,c].flat(),normals:Array.from({length:6},()=>NORMAL).flat(),uvs:[[0,1],[1,1],[1,0],[0,0],[.25,1],[1,0]].flat(),colors:[red,red,red,green,green,green].flat(),indices:[0,1,2,4,5,3],topology:"triangles"};
}
const hash=b=>createHash("sha256").update(b).digest("hex"),mark=o=>console.log("R75_PLY_WEB "+JSON.stringify(o));
function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.1,far:20});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function rawOwner(t,Raw){
 const e=new Raw(W,H);t.after(()=>e.free());e.set_camera_with_up(Float32Array.of(0,0,3),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.1,20);e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;
}
function bind(e,id,name="ordinary PLY"){const m=e.materials.create({unlit:true});return e.scene.addMesh(name,id,m);}
function rawBind(e,id,name="ordinary PLY"){const m=e.set_material(undefined,"unlit",Float64Array.of(1));return e.add_node(name,undefined,id,m,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);}
const frame=e=>Buffer.from(e.renderCpu()),glb=e=>Buffer.from(e.exportGlb({camera:false}));
const state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()});
const rawState=e=>({json:e.export_scene_json(),glb:Buffer.from(e.export_scene_glb(false))});
function read(e,id,want){
 const r=e.geometries.readMesh(id);assert.deepEqual([...r.positions],want.positions);assert.deepEqual([...r.indices],want.indices);assert.equal(r.topology,want.topology);return r;
}
function decodeGlb(bytes,name,want){
 assert.equal(bytes.readUInt32LE(0),0x46546c67);assert.equal(bytes.readUInt32LE(4),2);assert.equal(bytes.readUInt32LE(8),bytes.length);
 const jl=bytes.readUInt32LE(12);assert.equal(bytes.readUInt32LE(16),0x4e4f534a);
 const d=JSON.parse(bytes.subarray(20,20+jl).toString("utf8"));const at=20+jl,bl=bytes.readUInt32LE(at);
 assert.equal(bytes.readUInt32LE(at+4),0x004e4942);assert.equal(at+8+bl,bytes.length);
 const bank=bytes.subarray(at+8);const node=d.nodes.find(n=>n.name===name);assert.ok(node);const p=d.meshes[node.mesh].primitives[0];assert.equal(p.mode??4,MODES[want.topology]);
 function accessor(i,width,type,n){
  const a=d.accessors[i],v=d.bufferViews[a.bufferView];assert.equal(v.buffer,0);assert.equal(a.type,type);assert.equal(a.count,n);
  const size=a.componentType===5123?2:4,base=(v.byteOffset??0)+(a.byteOffset??0),stride=v.byteStride??width*size;
  assert.ok(base+(n-1)*stride+width*size<=(v.byteOffset??0)+v.byteLength);
  return Array.from({length:n},(_,k)=>Array.from({length:width},(_,j)=>{
   const off=base+k*stride+j*size;if(a.componentType===5126)return bank.readFloatLE(off);if(a.componentType===5123)return bank.readUInt16LE(off);assert.equal(a.componentType,5125);return bank.readUInt32LE(off);
  })).flat();
 }
 const n=want.positions.length/3,attrs=p.attributes;
 assert.deepEqual(accessor(attrs.POSITION,3,"VEC3",n),want.positions);
 // Unit authored normals are retained by the existing GLB writer on all three modes.
 assert.deepEqual(accessor(attrs.NORMAL,3,"VEC3",n),want.normals);
 assert.deepEqual(accessor(attrs.TEXCOORD_0,2,"VEC2",n),want.uvs);assert.deepEqual(accessor(attrs.COLOR_0,4,"VEC4",n),want.colors);
 assert.deepEqual(accessor(p.indices,1,"SCALAR",want.indices.length),want.indices);
 assert.notEqual(d.materials[p.material].alphaMode,"BLEND");
}
function subview(bytes){const whole=new Uint8Array(bytes.length+9);whole.fill(0xff);whole.set(bytes,4);return whole.subarray(4,4+bytes.length);}
function wireHashes(){
 const rows=[];for(const enc of ["ascii","le","be"])for(const mode of Object.keys(MODES)){const b=wire(enc,mode);rows.push([enc,mode,b.length,hash(b)]);}
 const plain=wire("ascii","triangles",false);rows.push(["canonical","triangles",plain.length,hash(plain)],["seam","triangles",SEAM.length,hash(SEAM)]);
 return rows;
}
function requireApi(e,Raw,entry,kind){
 const types=[typeof e.geometries.fromPly,typeof Raw.prototype.import_ply];if(types.every(v=>v==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(e);assert.throws(()=>e.geometries.fromPly(wire("ascii","triangles")),TypeError);assert.deepEqual(state(e),before);
 mark({entry,case:kind+"-absent",types,atomic:true,wire:hash(wire("ascii","triangles"))});assert.fail("R75_PLY_GEOMETRY_REQUIRED");
}
function badFiles(){
 const le=wire("le","triangles"),badEdge=wire("ascii","lines").toString().replace("1 2\n1 0\n","1 3\n1 0\n"),badColor=wire("ascii","triangles").toString().replace("255 0 0\n","256 0 0\n");
 return [Buffer.from("not ply\n"),le.subarray(0,le.length-1),Buffer.from(badEdge),Buffer.from(badColor),Buffer.from("ply\nformat ascii 1.0\nelement vertex 1\nproperty float px\nproperty float py\nend_header\n0 0\n")];
}
function capped(){
 const s="ply\nformat ascii 1.0\n",xyz="property float x\nproperty float y\nproperty float z\n";
 const rows=[
 [s+"element vertex 250001\n"+xyz+"end_header\n","source vertex"],
 [s+"element vertex 3\n"+xyz+"element junk 1000000\nproperty uchar x\nend_header\n","record"],
 [s+"element vertex 3\n"+xyz+"element edge 375001\nproperty int vertex1\nproperty int vertex2\nend_header\n","index"],
 [s+"comment "+" ".repeat(65536)+"\nelement vertex 1\n"+xyz+"end_header\n","header"],
 [s+"element vertex 1\n"+xyz+Array.from({length:64},(_,i)=>`element element${i} 0\nproperty uchar p\n`).join("")+"end_header\n","element"],
 [s+"element vertex 1\n"+xyz+Array.from({length:510},(_,i)=>`property uchar p${i}\n`).join("")+"end_header\n","propert"],
 [s+"element vertex 3\n"+xyz+"element face 1\nproperty list uint int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n1025\n","polygon corner"]
 ];
 return rows.map(([a,b])=>[Buffer.from(a),b]);
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R75 retained STL, existing Gaussian PLY and baked ordinary geometry",t=>{
  const e=owner(t,Engine),want=expected("triangles"),id=e.geometries.create(want);read(e,id,want);bind(e,id);const im=frame(e),gl=glb(e);
  assert.equal(im.length,W*H*4);assert.ok(im.some((v,i)=>i%4!==3&&v>40));decodeGlb(gl,"ordinary PLY",want);
  const separate=owner(t,Engine),stl=separate.geometries.fromStl(STL),s=separate.geometries.readMesh(stl);assert.deepEqual([...s.positions],POS.flat());assert.deepEqual([...s.indices],TRI);
  assert.equal(separate.splats.loadPly(SPLAT,1),1);assert.equal(separate.splats.shDegree(),0);assert.equal(separate.splats.project(),1);const prior=frame(separate),before=state(separate);
  assert.throws(()=>separate.splats.loadPly(wire("ascii","triangles"),1));assert.deepEqual(state(separate),before);assert.deepEqual(frame(separate),prior);assert.deepEqual(state(separate),{...before,telemetry:{...before.telemetry,frame_count:before.telemetry.frame_count+1}});
  mark({entry,case:"control",wire:wireHashes(),rgba:hash(im),glb:hash(gl),stl:true,gaussian:true,separate:true});
 });
 test(entry+": R75 ordinary PLY all encodings and explicit geometry modes",t=>{
  const e=owner(t,Engine);requireApi(e,Raw,entry,"adopt");const oldFetch=globalThis.fetch;let fetches=0;globalThis.fetch=()=>{fetches++;throw Error("unexpected fetch");};
  try{
   const before=state(e),cases=[];
   for(const enc of ["ascii","le","be"])for(const mode of Object.keys(MODES)){
    const b=subview(wire(enc,mode));const id=e.geometries.fromPly(b);read(e,id,expected(mode));b.fill(0);read(e,id,expected(mode));e.geometries.remove(id);
   }
   const ordinary=e.geometries.fromPly(wire("ascii","triangles",false));read(e,ordinary,expected("triangles"));e.geometries.remove(ordinary);assert.deepEqual(state(e),before);
   for(const mode of Object.keys(MODES)){
    const one=owner(t,Engine),oracle=owner(t,Engine),raw=rawOwner(t,Raw),want=expected(mode),bytes=wire("be",mode);
    const id=one.geometries.fromPly(bytes),gold=oracle.geometries.create(want),rid=raw.import_ply(bytes);
    read(one,id,want);bind(one,id);bind(oracle,gold);rawBind(raw,rid);
    const rgba=frame(one),g=glb(one);assert.deepEqual(rgba,frame(oracle));assert.deepEqual(rgba,Buffer.from(raw.render_cpu()));assert.deepEqual(g,glb(oracle));assert.deepEqual(g,Buffer.from(raw.export_scene_glb(false)));decodeGlb(g,"ordinary PLY",want);
    assert.ok(rgba.some((v,i)=>i%4!==3&&v>40));cases.push({mode,vertices:3,indices:want.indices.length,rgba:hash(rgba),glb:hash(g),glbBytes:g.length});
   }
   const one=owner(t,Engine),oracle=owner(t,Engine),want=seamExpected(),id=one.geometries.fromPly(SEAM),lit=oracle.geometries.create(want);
   read(one,id,want);bind(one,id);bind(oracle,lit);const rgba=frame(one),g=glb(one);assert.deepEqual(rgba,frame(oracle));assert.deepEqual(g,glb(oracle));decodeGlb(g,"ordinary PLY",want);assert.equal(fetches,0);
   mark({entry,case:"adopt",forms:11,cases,seam:{vertices:6,indices:6,rgba:hash(rgba),glb:hash(g),glbBytes:g.length},noImplicitScene:true,owned:true,fetches});
  }finally{globalThis.fetch=oldFetch;}
 });
 test(entry+": R75 bounded PLY malformed input and exact transport atomicity",t=>{
  const e=owner(t,Engine);requireApi(e,Raw,entry,"denials");const raw=rawOwner(t,Raw),bytes=wire("ascii","triangles");
  const id=e.geometries.create(expected("triangles")),rid=raw.create_geometry(Float32Array.from(POS.flat()),Uint32Array.from(TRI),Float32Array.from(NORMAL.concat(NORMAL,NORMAL)),Float32Array.from(UV.flat()),undefined,Float32Array.from(RGBA.flat()),undefined,"triangles");
  const before=state(e),rb=rawState(raw),orig=Raw.prototype.import_ply;let calls=0;Raw.prototype.import_ply=function(...a){calls++;return orig.apply(this,a);};
  try{
   const detached=new ArrayBuffer(8);structuredClone(detached,{transfer:[detached]});
   for(const bad of [null,{},new Uint16Array(2),"ply",detached,new Uint8Array(CAP+1)]){assert.throws(()=>e.geometries.fromPly(bad));assert.deepEqual(state(e),before);}
   assert.equal(calls,0);
   for(const b of badFiles()){assert.throws(()=>e.geometries.fromPly(b));assert.deepEqual(state(e),before);assert.throws(()=>raw.import_ply(b));assert.deepEqual(rawState(raw),rb);}
   for(const [b,kind] of capped()){const check=err=>{const s=String(err.message).toLowerCase();return s.includes("ply")&&s.includes(kind)&&s.includes("limit");};assert.throws(()=>e.geometries.fromPly(b),check);assert.deepEqual(state(e),before);assert.throws(()=>raw.import_ply(b),check);assert.deepEqual(rawState(raw),rb);}
   const good=e.geometries.fromPly(bytes),r=raw.import_ply(bytes);assert.equal(good,id+1);assert.equal(r,rid+1);read(e,good,expected("triangles"));
   mark({entry,case:"denials",invalidJs:6,invalidJsRawCalls:0,malformed:5,earlyCaps:7,atomic:true,noIdConsumed:true,afterValid:true});
  }finally{Raw.prototype.import_ply=orig;}
 });
 test(entry+": R75 exact views, independent geometry edits, release and disposal",t=>{
  const e=owner(t,Engine);requireApi(e,Raw,entry,"lifetime");const b=subview(wire("le","triangles"));Object.defineProperty(b,"byteLength",{value:1});
  const cross=runInNewContext("new Uint8Array("+JSON.stringify([...wire("be","triangles")])+")");
  const a=e.geometries.fromPly(b),peer=e.geometries.fromPly(cross.buffer);assert.notEqual(a,peer);const want=expected("triangles");read(e,a,want);read(e,peer,want);
  b.fill(0);cross.fill(0);const snapshot=read(e,a,want);snapshot.positions.fill(99);snapshot.indices.fill(99);read(e,a,want);
  const n=bind(e,a),old=frame(e),oldGlb=glb(e);e.geometries.update(peer,{positions:POS.flatMap(([x,y,z])=>[x+.125,y,z])});assert.notDeepEqual([...e.geometries.readMesh(peer).positions],want.positions);assert.deepEqual(frame(e),old);assert.deepEqual(glb(e),oldGlb);
  assert.throws(()=>e.geometries.remove(a));e.geometries.remove(peer);e.scene.remove(n);e.geometries.remove(a);assert.throws(()=>e.geometries.readMesh(a));
  const dead=owner(t,Engine),orig=Raw.prototype.import_ply;let calls=0;Raw.prototype.import_ply=function(...args){calls++;return orig.apply(this,args);};
  try{const g=dead.geometries;dead.dispose();assert.throws(()=>g.fromPly(wire("ascii","triangles")));assert.equal(calls,0);}finally{Raw.prototype.import_ply=orig;}
  mark({entry,case:"lifetime",crossRealm:true,view:true,owned:true,independent:true,retired:true,disposedRawCalls:0});
 });
}
