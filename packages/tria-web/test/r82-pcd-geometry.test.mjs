// Independent ordinary PCD wire/ownership, both real CPU-capable WASM entries.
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

const CAP=8*1024*1024,W=96,H=80,API="fromPcd",RAW="import_pcd",ENC=["ascii","binary","binary_compressed"];
const HEADER="VERSION 0.7\nFIELDS rgb z normal_y x normal_z y normal_x\nSIZE 4 4 4 4 4 4 4\nTYPE U F F F F F F\nCOUNT 1 1 1 1 1 1 1\nWIDTH 4\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 4\nDATA ";
const ASCII="16711680 0.5 0.0 -1.0 1.0 0.0 0.0\n65280 0.25 1.0 1.0 0.0 -0.0 0.0\n255 0.5 0.0 -1.0 0.0 0.0 1.0\n16777215 -0.5 0.0 0.25 0.0 0.75 -1.0\n";
const ROWS=[[0xff0000,.5,0,-1,1,0,0],[0x00ff00,.25,1,1,0,-0,0],[0x0000ff,.5,0,-1,0,0,1],[0xffffff,-.5,0,.25,0,.75,-1]];
const POS=[-1,0,.5,1,-0,.25,-1,0,.5,.25,.75,-.5],N=[0,0,1,0,1,0,1,0,0,-1,0,0],C=[1,0,0,1,0,1,0,1,0,0,1,1,1,1,1,1],U=Array(8).fill(0),I=[0,1,2,3];
const PLAIN=Buffer.from("VERSION .7\nFIELDS z x y\nSIZE 4 4 4\nTYPE F F F\nWIDTH 2\nHEIGHT 1\nPOINTS 2\nDATA ascii\n0.5 -1 0\n0.25 1 -0\n");
const PLY=Buffer.from("ply\nformat ascii 1.0\nelement vertex 2\nproperty float x\nproperty float y\nproperty float z\nend_header\n-1 0 0.5\n1 -0 0.25\n");
const sha=b=>createHash("sha256").update(b).digest("hex"),mark=o=>console.log("R82_PCD_WEB "+JSON.stringify(o));
function header(kind){return Buffer.from(HEADER+kind+"\n");}
function wire(kind){
 if(kind==="ascii")return Buffer.concat([header(kind),Buffer.from(ASCII)]);
 const aos=Buffer.alloc(112);
 for(let i=0;i<4;i++){aos.writeUInt32LE(ROWS[i][0],i*28);ROWS[i].slice(1).forEach((v,j)=>aos.writeFloatLE(v,i*28+4*(j+1)));}
 if(kind==="binary")return Buffer.concat([header(kind),aos]);
 assert.equal(kind,"binary_compressed");
 const field=Buffer.concat(Array.from({length:7},(_,j)=>Buffer.concat(Array.from({length:4},(_,i)=>aos.subarray(28*i+4*j,28*i+4*j+4)))));
 const tokens=[];for(let p=0;p<field.length;p+=32){const l=field.subarray(p,p+32);tokens.push(Buffer.from([l.length-1]),l);}
 const lzf=Buffer.concat(tokens),sizes=Buffer.alloc(8);sizes.writeUInt32LE(lzf.length,0);sizes.writeUInt32LE(field.length,4);
 assert.equal(lzf.length,116);assert.equal(field.length,112);return Buffer.concat([header(kind),sizes,lzf]);
}
function packet(plain=false,p=plain?POS.slice(0,6):POS){
 const n=p.length/3,normal=plain?Array(n*3).fill(0):N,uv=Array(n*2).fill(0),indices=Array.from({length:n},(_,i)=>i);
 const b=Buffer.alloc(20+4*(p.length+normal.length+uv.length+(plain?0:C.length)+n));let at=0;
 for(const x of [1,2,n,n,plain?0:4]){b.writeUInt32LE(x,at);at+=4;}
 for(const x of [...p,...normal,...uv,...(plain?[]:C)]){b.writeFloatLE(x,at);at+=4;}
 for(const x of indices){b.writeUInt32LE(x,at);at+=4;}assert.equal(at,b.length);return b;
}
const gold=Object.fromEntries([...ENC.map(k=>[k,wire(k)]),["plain",PLAIN],["attributes",packet()],["plainAttributes",packet(true)]].map(([k,b])=>[k,{bytes:b.length,sha256:sha(b)}]));
assert.deepEqual(gold.ascii,{bytes:307,sha256:"746aad52b3f52ff4e7934db6ce98618db5e230d7e0eba6066d534eba3aa774f3"});
assert.deepEqual(gold.binary,{bytes:288,sha256:"325aeacc246f95ce22d5b79d767f15543037cdff62ceeab87da3a325d2c4c7ad"});
assert.deepEqual(gold.binary_compressed,{bytes:311,sha256:"30afa53d89e32c7eec72c277fdd7e80739ef418374430a435ac7786996da67cc"});
function own(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function rawOwn(t,Raw){
 const e=new Raw(W,H);t.after(()=>e.free());e.set_camera_with_up(Float32Array.of(0,0,4),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.25,16);e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;
}
const create=e=>e.geometries.create({positions:POS,indices:I,normals:N,uvs:U,colors:C,topology:"points"});
const rawCreate=e=>e.create_geometry(Float32Array.from(POS),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(U),undefined,Float32Array.from(C),undefined,"points");
function bind(e,id){const material=e.materials.create({unlit:true});return {node:e.scene.addMesh("ordinary PCD",id,material),material};}
function rawBind(e,id){const m=e.set_material(undefined,"unlit",Float64Array.of(1));return e.add_node("ordinary PCD",undefined,id,m,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);}
const frame=e=>Buffer.from(e.renderCpu()),glb=e=>Buffer.from(e.exportGlb({camera:false}));
const state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()});
const rawState=e=>({json:e.export_scene_json(),glb:Buffer.from(e.export_scene_glb(false)),telemetry:e.telemetry_json()});
function attr(s,plain=false,p=plain?POS.slice(0,6):POS){
 const n=p.length/3;
 assert.deepEqual(Object.keys(s).sort(),["colors","indices","normals","positions","sourceUv0","tangents","topology","uvs","uvs1"]);assert.equal(s.topology,"points");
 for(const [k,v] of Object.entries({positions:p,normals:plain?Array(n*3).fill(0):N,uvs:Array(n*2).fill(0),colors:plain?null:C,uvs1:null,sourceUv0:null,tangents:null})){
  if(v===null){assert.equal(s[k],null,k);continue;}
  assert.equal(Object.getPrototypeOf(s[k]),Float32Array.prototype,k);assert.deepEqual([...s[k]],v,k);
 }
 assert.equal(Object.getPrototypeOf(s.indices),Uint32Array.prototype);assert.deepEqual([...s.indices],Array.from({length:n},(_,i)=>i));return s;
}
function glbProof(bytes){
 assert.equal(bytes.readUInt32LE(0),0x46546c67);assert.equal(bytes.readUInt32LE(4),2);assert.equal(bytes.readUInt32LE(8),bytes.length);
 const jl=bytes.readUInt32LE(12),at=20+jl;assert.equal(bytes.readUInt32LE(16),0x4e4f534a);assert.equal(bytes.readUInt32LE(at+4),0x004e4942);assert.equal(at+8+bytes.readUInt32LE(at),bytes.length);
 const doc=JSON.parse(bytes.subarray(20,at)),bin=bytes.subarray(at+8);const n=doc.nodes.find(v=>v.name==="ordinary PCD");assert.ok(n);const p=doc.meshes[n.mesh].primitives[0];assert.equal(p.mode,0);
 function values(access,width){
  const a=doc.accessors[access],v=doc.bufferViews[a.bufferView],size=a.componentType===5123?2:4,base=(v.byteOffset??0)+(a.byteOffset??0),stride=v.byteStride??width*size;
  assert.equal(v.buffer,0);assert.equal(a.count,4);assert.ok(base+3*stride+width*size<=(v.byteOffset??0)+v.byteLength);
  return Array.from({length:4*width},(_,i)=>{const j=base+Math.floor(i/width)*stride+(i%width)*size;if(a.componentType===5126)return bin.readFloatLE(j);if(a.componentType===5123)return bin.readUInt16LE(j);assert.equal(a.componentType,5125);return bin.readUInt32LE(j);});
 }
 for(const [name,width,want] of [["POSITION",3,POS],["NORMAL",3,N],["TEXCOORD_0",2,U],["COLOR_0",4,C]])assert.deepEqual(values(p.attributes[name],width).map(x=>x===0?0:x),want.map(x=>x===0?0:x),name);
 assert.deepEqual(values(p.indices,1),I);
}
function reference(t,Engine,Raw){
 const e=own(t,Engine),r=rawOwn(t,Raw),id=create(e),rid=rawCreate(r);
 attr(e.geometries.readAttributes(id));assert.equal(Object.is(e.geometries.readAttributes(id).positions[4],-0),true);
 assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(rid,CAP)),packet());
 assert.deepEqual(e.scene.ids(),[]);bind(e,id);rawBind(r,rid);
 const rgba=frame(e),g=glb(e);assert.equal(rgba.length,W*H*4);assert.ok(rgba.some((v,i)=>i%4!==3&&v>40));
 assert.deepEqual(rgba,Buffer.from(r.render_cpu()));assert.deepEqual(g,Buffer.from(r.export_scene_glb(false)));glbProof(g);return {e,r,id,rid,rgba,g};
}
const control=f=>({rgba:sha(f.rgba),glb:sha(f.g),glbBytes:f.g.length});
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];if(types.every(v=>v==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(f.e),rawBefore=rawState(f.r);
 assert.throws(()=>f.e.geometries[API](wire("ascii")),TypeError);assert.throws(()=>f.r[RAW](wire("binary")),TypeError);
 assert.deepEqual(state(f.e),before);assert.deepEqual(rawState(f.r),rawBefore);attr(f.e.geometries.readAttributes(f.id));assert.deepEqual(glb(f.e),f.g);
 mark({entry,case:kind+"-absent",types,unchanged:true,errorClass:"TypeError",gold,control:control(f)});assert.fail("R82_PCD_GEOMETRY_REQUIRED");
}
function subview(bytes){const b=new Uint8Array(bytes.length+11);b.fill(255);b.set(bytes,5);return b.subarray(5,5+bytes.length);}
function badFiles(){
 const a=wire("ascii").toString(),b=wire("binary"),c=wire("binary_compressed"),at=c.length-124;
 const d=Buffer.from(c),e=Buffer.from(c);d.writeUInt32LE(113,at+4);e.writeUInt32LE(117,at);
 const back=Buffer.concat([c.subarray(0,at),Buffer.from([2,0,0,0,112,0,0,0,32,0])]),extra=Buffer.concat([c,Buffer.from([0,0])]);extra.writeUInt32LE(118,at);
 const huge=header("ascii").toString().replace("WIDTH 4","WIDTH 250001").replace("POINTS 4","POINTS 250001");
 return [["not pcd\n","unsupported header"],[a.replace("HEIGHT 1","HEIGHT 2"),"unorganized"],[a.replace("WIDTH 4","WIDTH 5"),"unorganized"],[a.replace("VIEWPOINT 0 0 0 1 0 0 0","VIEWPOINT 1 0 0 1 0 0 0"),"VIEWPOINT"],[a.replace("normal_x","intensity"),"unsupported FIELDS"],[a.replace("normal_z ",""),"complete normal triples"],[a.replace("COUNT 1","COUNT 2"),"COUNT 1"],[a.replace("16777215 -0.5 0.0 0.25 0.0 0.75 -1.0\n",""),"ASCII point count"],[a.replace("-1.0","NaN"),"nonfinite float"],[a.replace("16711680","4278190080"),"low 24"],[b.subarray(0,b.length-1),"binary body size"],[d,"decoded size mismatch"],[e,"payload size mismatch"],[back,"available history"],[huge,"250000"],["#"+" ".repeat(16384)+"\n"+a,"header exceeds"],[c.subarray(0,at+7),"prefix is truncated"],[extra,"literal exceeds"]].map(([x,label])=>[Buffer.from(x),label]);
}
function error(fn,label){let message;assert.throws(fn,e=>{assert.ok(e instanceof Error);assert.ok(e.message.includes("PCD")&&e.message.includes(label),e.message);message=e.message;return true;});return message;}

for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R82 existing literal point geometry and ordinary PLY control",t=>{
  const f=reference(t,Engine,Raw),e=own(t,Engine);const pid=e.geometries.fromPly(PLY);attr(e.geometries.readAttributes(pid),true);
  assert.deepEqual(e.scene.ids(),[]);assert.equal(e.telemetry().splats,0);
  mark({entry,case:"control",gold,control:control(f),signedZero:true,manual:true,rawExact:true,ply:true});
 });
 test(entry+": R82 ordinary PCD all encodings, own byte views and literal render",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"forms");const e=own(t,Engine),r=rawOwn(t,Raw),before=state(e),rb=rawState(r),ids=[];
  const oldFetch=globalThis.fetch;let fetches=0;globalThis.fetch=()=>{fetches++;throw Error("unexpected fetch");};
  try{
   for(const kind of ENC){
    const input=subview(wire(kind)),id=e.geometries[API](input),rid=r[RAW](wire(kind));ids.push(id);
    attr(e.geometries.readAttributes(id));assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(rid,CAP)),packet());input.fill(0);attr(e.geometries.readAttributes(id));r.remove_geometry(rid);
   }
   const plain=e.geometries[API](new Uint8Array(PLAIN).buffer);attr(e.geometries.readAttributes(plain),true);e.geometries.remove(plain);
   const cross=runInNewContext("Uint8Array.from(bytes)",{bytes:[...wire("binary_compressed")]});
   const crossId=e.geometries[API](cross);attr(e.geometries.readAttributes(crossId));cross.fill(0);attr(e.geometries.readAttributes(crossId));e.geometries.remove(crossId);
   const poisoned=subview(wire("binary"));let traps=0;
   for(const prop of ["length","byteLength","buffer","byteOffset"])Object.defineProperty(poisoned,prop,{get(){traps++;throw Error("own metadata accessed");}});
   const poisonId=e.geometries[API](poisoned);assert.equal(traps,0);attr(e.geometries.readAttributes(poisonId));e.geometries.remove(poisonId);
   assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);for(const id of ids.slice(1))e.geometries.remove(id);
   const rawId=r[RAW](wire("binary_compressed"));bind(e,ids[0]);rawBind(r,rawId);
   assert.deepEqual(frame(e),f.rgba);assert.deepEqual(Buffer.from(r.render_cpu()),f.rgba);assert.deepEqual(glb(e),f.g);assert.deepEqual(Buffer.from(r.export_scene_glb(false)),f.g);assert.equal(fetches,0);
   mark({entry,case:"forms",gold,control:control(f),forms:4,exactAttributePacket:true,signedZero:true,offset:true,crossRealm:true,poisonedMetadata:true,sourceCopied:true,noImplicit:true,fetches});
  }finally{globalThis.fetch=oldFetch;}
 });
 test(entry+": R82 independent PCD geometry ownership, range and retirement",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"owned");const e=own(t,Engine),source=wire("ascii"),first=e.geometries[API](source),second=e.geometries[API](source),copy=e.geometries.clone(second);
  const before=state(e),snapshot=attr(e.geometries.readAttributes(first));source.fill(0);
  e.geometries.updatePositionsRange(second,1,[.75,-0,.25],CAP);const changed=POS.slice();changed[3]=.75;
  attr(e.geometries.readAttributes(second),false,changed);attr(e.geometries.readAttributes(first));attr(e.geometries.readAttributes(copy));assert.deepEqual(state(e),before);
  const {node,material}=bind(e,first);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.g);
  assert.throws(()=>e.geometries.remove(first));e.scene.remove(node);e.materials.remove(material);e.geometries.remove(first);e.geometries.remove(second);e.geometries.remove(copy);e.dispose();attr(snapshot);
  mark({entry,case:"owned",gold,control:control(f),independent:true,rangeClone:true,sourceCopied:true,retiredSnapshot:true,explicitBinding:true});
 });
 test(entry+": R82 PCD malformed data, exact source cap and atomic denial",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"denials");const {e,r,id,rid}=f,before=state(e),rawBefore=rawState(r);
  for(const [bytes,label] of badFiles()){assert.equal(error(()=>e.geometries[API](bytes),label),error(()=>r[RAW](bytes),label));attr(e.geometries.readAttributes(id));assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rawBefore);}
  const invalid=[null,undefined,"pcd",[],{},new Uint16Array(2),new Uint8ClampedArray(2),new DataView(new ArrayBuffer(2)),new SharedArrayBuffer(2)];
  let called=0;const native=Raw.prototype[RAW];Raw.prototype[RAW]=function(bytes){called++;return native.call(this,bytes);};
  try{
   for(const bad of invalid){assert.throws(()=>e.geometries[API](bad),TypeError);assert.deepEqual(state(e),before);}
   const max=new Uint8Array(CAP);max.fill(32);max.set(wire("ascii"));const valid=e.geometries[API](max);assert.equal(called,1);assert.equal(valid,id+1);attr(e.geometries.readAttributes(valid));
   const rawValid=r[RAW](max);assert.equal(rawValid,rid+1);assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(rawValid,CAP)),packet());r.remove_geometry(rawValid);
   const over=new Uint8Array(CAP+1);over.set(max);const callsBefore=called,admitted=state(e);
   assert.throws(()=>e.geometries[API](over),RangeError);assert.equal(called,callsBefore);assert.deepEqual(state(e),admitted);error(()=>r[RAW](over),"source file exceeds 8 MiB");assert.deepEqual(rawState(r),rawBefore);
   const next=e.geometries[API](wire("binary"));assert.equal(next,valid+1);e.geometries.remove(next);e.geometries.remove(valid);assert.deepEqual(state(e),before);
   assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.g);e.dispose();const n=called;assert.throws(()=>e.geometries[API](wire("ascii")));assert.equal(called,n);
  }finally{Raw.prototype[RAW]=native;}
  mark({entry,case:"denials",gold,control:control(f),malformed:18,invalidTypes:9,bytesExact:CAP,oneOver:true,rawNativeErrorExact:true,precopy:true,atomic:true,noIdConsumed:true,disposed:true});
 });
}
