// Frozen R110 ordinary PLY complete header terminator line on both WASM entries.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { TriaEngine as Base, initTriaSync as initBase } from "../src/index.ts";
import { TriaEngine as Asset, initTriaSync as initAsset } from "../src/gpu.ts";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const POS=[[-.75,-.5,0],[.75,-.5,0],[-.25,.75,0]], UV=[[.125,.25],[.75,.5],[.25,.875]], RGB=[[255,0,0],[0,255,0],[0,0,255]];
const XYZ="element vertex 3\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float u\nproperty float v\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement face 1\nproperty list uchar int vertex_indices\n";
const ASCII="-0.75 -0.5 0 0 0 1 0.125 0.25 255 0 0\n0.75 -0.5 0 0 0 1 0.75 0.5 0 255 0\n-0.25 0.75 0 0 0 1 0.25 0.875 0 0 255\n3 0 1 2\n";
const ENCODINGS=["ascii","binary_little_endian","binary_big_endian"], NEWLINES=["\n","\r\n"];
const FALSE="`end_header` must end its line", MISSING="not a PLY file: expected `ply` at the start and an `end_header` line", CAP="PLY header byte limit exceeded";
const expected={positions:POS.flat(),normals:[0,0,1,0,0,1,0,0,1],uvs:UV.flatMap(([x,y])=>[x,1-y]),colors:[1,0,0,1,0,1,0,1,0,0,1,1],indices:[0,1,2],topology:"triangles"};
function wire(enc,nl,early="",late="",terminator="end_header\n"){
 const head=Buffer.from(`ply\nformat ${enc} 1.0\n${early}${XYZ}${late}${terminator}`.replaceAll("\n",nl));
 let body;
 if(enc==="ascii") body=Buffer.from(ASCII.replaceAll("\n",nl));
 else {
  body=Buffer.alloc(3*35+13);const le=enc==="binary_little_endian";
  for(let i=0;i<3;i++){[...POS[i],0,0,1,...UV[i]].forEach((x,j)=>le?body.writeFloatLE(x,35*i+4*j):body.writeFloatBE(x,35*i+4*j));body.set(RGB[i],35*i+32);}
  body[105]=3;[0,1,2].forEach((x,i)=>le?body.writeInt32LE(x,106+4*i):body.writeInt32BE(x,106+4*i));
 }
 return {bytes:Buffer.concat([head,body]),header:head.length};
}
function verify(e,id){const a=e.geometries.readAttributes(id);assert.deepEqual({positions:[...a.positions],normals:[...a.normals],uvs:[...a.uvs],colors:[...a.colors],indices:[...a.indices],topology:a.topology},expected);}
const errorText=e=>String(e?.message??e);
const match=(e,text)=>assert.ok(errorText(e).includes(text),errorText(e));
function mark(entry,name,enc,nl,wire,got){console.log("R110_PLY_HEADER "+JSON.stringify({entry,case:name,enc,nl:nl==="\n"?"lf":"crlf",header:wire.header,bytes:wire.bytes.length,sha:createHash("sha256").update(wire.bytes).digest("hex"),got}));}
function owner(t,Engine){const e=new Engine(32,32);t.after(()=>e.dispose());return e;}
const plain=wire("ascii","\n");
// Reserve the expected next geometry ID only after actual successful admissions.
// An expected denial must leave allocation unchanged, even in the OLD witness.
function observe(e,w,mode,oldMessage){
 const before=e.geometries.fromPly(plain.bytes);verify(e,before);
 let id,error;
 try{id=e.geometries.fromPly(w.bytes);}catch(e){error=e;}
 let got;
 if(mode==="valid"){
  if(error!==undefined){match(error,oldMessage);got="old-false-marker";}else{verify(e,id);got="mesh";}
 }else if(mode==="missing"){
  if(error!==undefined){match(error,MISSING);got="denied";}else{verify(e,id);got="old-admitted";}
 }else if(mode==="cap"){
  assert.notEqual(error,undefined);if(errorText(error).includes(CAP))got="denied";else{match(error,FALSE);got="old-false-marker";}
 }else{
  assert.notEqual(error,undefined);if(oldMessage)match(error,oldMessage);got="denied";
 }
 if(id!==undefined)assert.equal(id,before+1);
 const after=e.geometries.fromPly(plain.bytes);verify(e,after);assert.equal(after,before+(id===undefined?1:2));
 return got;
}
for(const [entry,Engine] of [["base",Base],["asset",Asset]]){
 test(`R110 ${entry} real terminators and malformed controls`,t=>{
  const e=owner(t,Engine);
  for(const enc of ENCODINGS)for(const nl of NEWLINES){
   const w=wire(enc,nl,"comment harmless\nobj_info ordinary\n");verify(e,e.geometries.fromPly(w.bytes));mark(entry,"plain",enc,nl,w,"mesh");
   const missing=wire(enc,nl,"","","");mark(entry,"missing",enc,nl,missing,observe(e,missing,"deny",MISSING));
   const extra=wire(enc,nl,"","","end_header extra\n");mark(entry,"extra",enc,nl,extra,observe(e,extra,"deny"));
  }
  for(const nl of NEWLINES){
   const h=wire("ascii",nl,"","comment \n").header;
   for(const size of [65536,65537]){
    const w=wire("ascii",nl,"",`comment ${"x".repeat(size-h)}\n`);assert.equal(w.header,size);
    if(size===65536){verify(e,e.geometries.fromPly(w.bytes));mark(entry,"exact-cap","ascii",nl,w,"mesh");}else mark(entry,"oversize","ascii",nl,w,observe(e,w,"deny",CAP));
   }
  }
 });
 test(`R110 ${entry} literal marker in comment and obj_info`,t=>{
  const e=owner(t,Engine);let old=0;
  for(const enc of ENCODINGS)for(const nl of NEWLINES)for(const [name,s] of [["comment","comment literal end_header marker\n"],["obj-info","obj_info literal end_header marker\n"]]){
   const w=wire(enc,nl,s),got=observe(e,w,"valid",FALSE);old+=Number(got!=="mesh");mark(entry,name,enc,nl,w,got);
  }
  for(const nl of NEWLINES){const w=wire("ascii",nl,"","comment end_header\n"),got=observe(e,w,"valid","`end_header` in the PLY data is not a number");old+=Number(got!=="mesh");mark(entry,"comment-tail","ascii",nl,w,got);}
  assert.equal(old,0,"R110_PLY_HEADER_METADATA_REQUIRED");
 });
 test(`R110 ${entry} fake marker cannot admit missing terminator`,t=>{
  const e=owner(t,Engine);let old=0;
  for(const enc of ENCODINGS)for(const nl of NEWLINES)for(const [name,s] of [["fake-comment","comment end_header\n"],["fake-obj-info","obj_info end_header\n"]]){
   const w=wire(enc,nl,"",s,""),got=observe(e,w,"missing");old+=Number(got!=="denied");mark(entry,name,enc,nl,w,got);
  }
  assert.equal(old,0,"R110_PLY_HEADER_STANDALONE_REQUIRED");
 });
 test(`R110 ${entry} bounded scan counts real terminator`,t=>{
  const e=owner(t,Engine);let old=0;
  const early="comment literal end_header marker\n";
  for(const nl of NEWLINES){
   const h=wire("ascii",nl,early,"comment \n").header;
   for(const size of [65536,65537]){
    const w=wire("ascii",nl,early,`comment ${"x".repeat(size-h)}\n`);assert.equal(w.header,size);
    const got=observe(e,w,size===65536?"valid":"cap",FALSE);old+=Number(got==="old-false-marker");mark(entry,size===65536?"decoy-exact-cap":"decoy-oversize","ascii",nl,w,got);
   }
  }
  assert.equal(old,0,"R110_PLY_HEADER_CAP_REQUIRED");
 });
}
