// Frozen R101 PLY face RGB(A) unsigned-short admission on both real CPU-capable WASM entries.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { TriaEngine as Base, initTriaSync as initBase } from "../src/index.ts";
import { TriaEngine as Asset, initTriaSync as initAsset } from "../src/gpu.ts";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const W=96,H=80;
const POS=[[0,-.625,0],[0,.625,0],[-.75,0,0],[.75,0,0],[.9375,.9375,0]];
const FACES=[[0,1,2],[0,3,1],[0,3,1]], OLD_IDS=FACES.flat();
const SEAM_IDS=[0,1,2,5,3,6,5,3,6], SEAM_POS=[...POS,POS[0],POS[1]];
const WIDE=[[65535,1024,32768,65535],[12345,40001,65535,4097],[12345,40001,65535,4097]];
const BYTE=[[255,4,127,255],[48,156,255,16],[48,156,255,16]];
const XYZ="property float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\n";
const INDEX="property list uchar int vertex_indices\n";
const schema=(depth,alpha)=>{
 const [long,short]=depth==="wide"?["uint16","ushort"]:["uint8","uchar"];
 return `property ${long} blue\nproperty ${short} red\n${alpha?`property ${long} alpha\n`:""}property ${short} green\n`;
};
const vertexRows=POS.map(p=>[...p,0,0,1].join(" ")+"\n").join("");
const plain=Buffer.from(`ply\nformat ascii 1.0\nelement vertex 5\n${XYZ}element face 3\n${INDEX}end_header\n${vertexRows}${FACES.map(f=>"3 "+f.join(" ")+"\n").join("")}`);
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R101_PLY_FACE_U16 "+JSON.stringify(o));

function wire(enc,order,alpha,depth="wide"){
 const form=({ascii:"ascii",le:"binary_little_endian",be:"binary_big_endian"})[enc];
 const face=order?schema(depth,alpha)+INDEX:INDEX+schema(depth,alpha);
 const head=`ply\nformat ${form} 1.0\nelement vertex 5\n${XYZ}element face 3\n${face}end_header\n`;
 const channels=(depth==="wide"?WIDE:BYTE).map(([r,g,b,a])=>alpha?[b,r,a,g]:[b,r,g]);
 if(enc==="ascii"){
  const rows=channels.map((c,i)=>{const a="3 "+FACES[i].join(" "),b=c.join(" ");return (order?b+" "+a:a+" "+b)+"\n";}).join("");
  return Buffer.from(head+vertexRows+rows);
 }
 const stride=depth==="wide"?2:1, bytes=Buffer.alloc(POS.length*24+3*(13+channels[0].length*stride));
 let p=0;
 const f=v=>{enc==="le"?bytes.writeFloatLE(v,p):bytes.writeFloatBE(v,p);p+=4;};
 const i=v=>{enc==="le"?bytes.writeInt32LE(v,p):bytes.writeInt32BE(v,p);p+=4;};
 const c=v=>{if(depth==="wide"){enc==="le"?bytes.writeUInt16LE(v,p):bytes.writeUInt16BE(v,p);p+=2;}else bytes[p++]=v;};
 for(const v of POS)for(const n of [...v,0,0,1])f(n);
 for(let j=0;j<FACES.length;j++){if(order)channels[j].forEach(c);bytes[p++]=3;FACES[j].forEach(i);if(!order)channels[j].forEach(c);}
 assert.equal(p,bytes.length);
 return Buffer.concat([Buffer.from(head),bytes]);
}

function baked(depth,alpha){
 const full=depth==="wide"?65535:255,typ=depth==="wide"?"ushort":"uchar",rows=depth==="wide"?WIDE:BYTE;
 const a=[...rows[0]],b=[...rows[1]];if(!alpha){a[3]=full;b[3]=full;}
 const cols=[a,a,a,b,[full,full,full,full],b,b];
 const header=`ply\nformat ascii 1.0\nelement vertex 7\n${XYZ}${["red","green","blue","alpha"].map(n=>"property "+typ+" "+n+"\n").join("")}element face 3\n${INDEX}end_header\n`;
 const body=SEAM_POS.map((p,i)=>[...p,0,0,1,...cols[i]].join(" ")+"\n").join("");
 const faces=["3 0 1 2","3 5 3 6","3 5 3 6"].join("\n")+"\n";
 return Buffer.from(header+body+faces);
}

function owner(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.1,far:20});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
 return e;
}
function attrs(e,id){
 const a=e.geometries.readAttributes(id);
 return {positions:[...a.positions],normals:[...a.normals],uvs:[...a.uvs],indices:[...a.indices],topology:a.topology,
  colors:a.colors===null?null:[...a.colors],uvs1:a.uvs1,sourceUv0:a.sourceUv0,tangents:a.tangents};
}
function draw(t,Engine,bytes){
 const e=owner(t,Engine),id=e.geometries.fromPly(bytes),a=attrs(e,id);
 const m=e.materials.create({unlit:true,doubleSided:true});e.scene.addMesh("PLY face color",id,m);
 const rgba=Buffer.from(e.renderCpu()),glb=Buffer.from(e.exportGlb({camera:false}));
 assert.equal(rgba.length,W*H*4);assert.ok(rgba.some((v,i)=>i%4!==3&&v>40));
 return {e,id,a,rgba,glb};
}
const cornerPositions=a=>a.indices.flatMap(i=>a.positions.slice(i*3,i*3+3));
const srgb=x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4;
function expectedColor(depth,alpha){
 const full=depth==="wide"?65535:255,rows=depth==="wide"?WIDE:BYTE;
 const linear=v=>[srgb(v[0]/full),srgb(v[1]/full),srgb(v[2]/full),Math.fround(alpha?v[3]/full:1)];
 const a=linear(rows[0]),b=linear(rows[1]);return [a,a,a,b,[1,1,1,1],b,b].flat();
}
function checkOracle(a,depth,alpha){
 assert.deepEqual(a.positions,SEAM_POS.flat());assert.deepEqual(a.indices,SEAM_IDS);assert.equal(a.topology,"triangles");
 assert.deepEqual(a.normals,Array.from({length:7},()=>[0,0,1]).flat());
 assert.ok(a.colors&&a.colors.length===28);
 const want=expectedColor(depth,alpha);
 for(let i=0;i<want.length;i++){
  if(i%4===3)assert.equal(a.colors[i],want[i],"alpha must preserve the exact unsigned fraction");
  else assert.ok(Math.abs(a.colors[i]-want[i])<2e-6,`sRGB/linear channel ${i}: ${a.colors[i]} != ${want[i]}`);
 }
}
function equal(a,b){return JSON.stringify(a)===JSON.stringify(b);}
function physical(a,b){return equal(a.a,b.a)&&a.rgba.equals(b.rgba)&&a.glb.equals(b.glb);}
function sealView(b){const owned=new Uint8Array(b.length+8);owned.fill(255);owned.set(b,3);return owned.subarray(3,3+b.length);}
function uniformVertex(){
 const rows=POS.map(p=>[...p,0,0,1,0,40001,0,32769].join(" ")+"\n").join("");
 return `ply\nformat ascii 1.0\nelement vertex 5\n${XYZ}property ushort red\nproperty uint16 green\nproperty ushort blue\nproperty uint16 alpha\nelement face 3\n${INDEX}end_header\n${rows}${FACES.map(f=>"3 "+f.join(" ")+"\n").join("")}`;
}
function withMixed(base,schema,values){
 return base.replace(`element face 3\n${INDEX}`,`element face 3\n${INDEX}${schema}`).replaceAll("3 0 1 2\n","3 0 1 2 "+values+"\n").replaceAll("3 0 3 1\n","3 0 3 1 "+values+"\n");
}
function domains(){
 const text=wire("ascii",false,true).toString(),row="3 0 1 2 32768 65535 65535 1024\n",wide="PLY face color must be an integer of its declared unsigned-short type";
 assert.ok(text.includes(row));
 return [
  ["negative",text.replace(row,"3 0 1 2 -1 65535 65535 1024\n"),wide],
  ["overflow",text.replace(row,"3 0 1 2 65536 65535 65535 1024\n"),wide],
  ["fraction",text.replace(row,"3 0 1 2 1.5 65535 65535 1024\n"),wide],
  ["nonfinite",text.replace(row,"3 0 1 2 NaN 65535 65535 1024\n"),wide],
  ["alpha",text.replace(row,"3 0 1 2 32768 65535 65536 1024\n"),wide],
  ["duplicate_rgb",text.replace("property ushort red\n","property ushort red\nproperty ushort red\n").replace(row,"3 0 1 2 32768 65535 0 65535 1024\n").replaceAll("3 0 3 1 65535 12345 4097 40001\n","3 0 3 1 65535 12345 0 4097 40001\n"),"PLY face color needs one scalar ushort red, green and blue"],
  ["duplicate_alpha",text.replace("property uint16 alpha\n","property uint16 alpha\nproperty ushort alpha\n").replace(row,"3 0 1 2 32768 65535 65535 1 1024\n").replaceAll("3 0 3 1 65535 12345 4097 40001\n","3 0 3 1 65535 12345 4097 1 40001\n"),"PLY face color needs at most one scalar ushort alpha"],
 ];
}
for(const [entry,Engine] of [["CPU",Base],["GPU-capable CPU",Asset]]){
 test(entry+": R101 prior U8 face, U16 vertex and unsupported-schema controls",t=>{
  const rows=[];
  for(const enc of ["ascii","le","be"])for(const order of [false,true])for(const alpha of [false,true]){
   const b=wire(enc,order,alpha,"byte"),a=draw(t,Engine,b),gold=draw(t,Engine,baked("byte",alpha));
   checkOracle(gold.a,"byte",alpha);assert.ok(physical(a,gold),"U8 path must be unchanged");
   rows.push({enc,order,alpha,wire:hash(b),rgba:hash(a.rgba),glb:hash(a.glb)});
  }
  const base=uniformVertex(),gold=draw(t,Engine,Buffer.from(base));
  assert.ok(gold.a.colors);for(let i=0;i<5;i++)assert.equal(gold.a.colors[4*i+3],Math.fround(32769/65535));
  for(const [label,schema,x]of [
   ["mixed_rgb","property ushort red\nproperty uchar green\nproperty ushort blue\n","65535 255 0"],
   ["mixed_alpha","property ushort red\nproperty ushort green\nproperty ushort blue\nproperty uchar alpha\n","65535 0 0 128"],
   ["partial","property ushort red\nproperty ushort green\n","65535 0"],
   ["float","property float red\nproperty float green\nproperty float blue\n","1 0 0"],
   ["alias","property ushort diffuse_red\nproperty ushort diffuse_green\nproperty ushort diffuse_blue\n","65535 0 0"],
  ]){
   const m=draw(t,Engine,Buffer.from(withMixed(base,schema,x)));assert.ok(physical(m,gold),label);
  }
  mark({entry,case:"control",forms:12,rows,vertexRgba:hash(gold.glb),mixedFallback:5});
 });
 for(const enc of ["ascii","le","be"])for(const order of [false,true])for(const alpha of [false,true]){
  test(entry+`: R101 U16 face ${enc} colorFirst=${order} alpha=${alpha}`,t=>{
   const b=wire(enc,order,alpha),input=sealView(b),actual=draw(t,Engine,input);
   input.fill(0);assert.deepEqual(attrs(actual.e,actual.id),actual.a,"input must be owned");
   const reference=draw(t,Engine,baked("wide",alpha)),before=draw(t,Engine,plain);
   checkOracle(reference.a,"wide",alpha);
   assert.deepEqual(cornerPositions(actual.a),cornerPositions(before.a));
   assert.deepEqual(cornerPositions(actual.a),cornerPositions(reference.a));
   assert.notDeepEqual(reference.rgba,before.rgba,"face-color loss must change actual render");
   const old=physical(actual,before),desired=physical(actual,reference);
   assert.ok(old!==desired,"expected exact old loss or desired baked behavior");
   mark({entry,case:"u16",enc,order,alpha,wireBytes:b.length,wire:hash(b),old,desired,
    vertices:actual.a.positions.length/3,indices:actual.a.indices,
    rgba:hash(actual.rgba),glb:hash(actual.glb),goldRgba:hash(reference.rgba),goldGlb:hash(reference.glb),
    oldRgba:hash(before.rgba),oldGlb:hash(before.glb),owned:true,geometryExact:true});
   assert.ok(desired,"R101 homogeneous U16 face RGB(A) must match complete baked oracle");
  });
 }
 test(entry+": R101 U16 selected domain rejection atomic",t=>{
  const e=owner(t,Engine),sentinel=e.geometries.fromPly(plain);
  e.scene.addMesh("stable",sentinel,e.materials.create({unlit:true,doubleSided:true}));
  const state=()=>({ids:e.scene.ids(),glb:hash(Buffer.from(e.exportGlb({camera:false}))),geometry:attrs(e,sentinel)});
  const before=state(),rows=[];
  for(const [name,text,error]of domains()){
   let staged=null,actualError=null;
   try{staged=e.geometries.fromPly(Buffer.from(text));}catch(ex){actualError=String(ex);}
   const old=staged!==null,desired=actualError!==null&&actualError.includes(error);
   if(old){assert.deepEqual(attrs(e,staged),attrs(e,sentinel));e.geometries.remove(staged);}
   assert.equal(old!==desired,true,`unexpected ${name}: ${actualError}`);
   assert.deepEqual(state(),before,`failed or cleaned import must not mutate sentinel: ${name}`);
   rows.push({name,wire:hash(Buffer.from(text)),old,desired,atomic:true});
  }
  mark({entry,case:"domain",rows});
  assert.ok(rows.every(r=>r.desired),"R101 selected unsigned-short face scalar and duplicate domains must be rejected");
 });
}
