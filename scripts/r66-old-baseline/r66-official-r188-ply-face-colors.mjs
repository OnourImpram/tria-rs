// Genuine Three.js r188 face-color endpoint reference on original fixture.
// No source implementation copied, alpha or visual cross-engine parity asserted.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
assert.equal(process.argv.length,4,"usage: reference.mjs VERIFIED_PACKAGE_ROOT VERIFIED_ARCHIVE");
const root=resolve(process.argv[2]),archive=readFileSync(resolve(process.argv[3]));
const H=b=>createHash("sha256").update(b).digest("hex");
assert.equal(archive.length,4490394);assert.equal(H(archive),"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9");
const pins={
 "examples/jsm/loaders/PLYLoader.js":"f6890c15fd623e7aa5130ddff91694771600499225a87f3c45541be6744fcf9f",
 "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
 "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
 "package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
 "LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc"
};
for(const [n,h]of Object.entries(pins))assert.equal(H(readFileSync(resolve(root,n))),h,n);
assert.equal(readFileSync(resolve(root,"examples/jsm/loaders/PLYLoader.js")).length,22857);
assert.equal(JSON.parse(readFileSync(resolve(root,"package.json"),"utf8")).version,"0.188.0");
const {REVISION}=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);assert.equal(REVISION,"188");
const {PLYLoader}=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/PLYLoader.js")).href);
const pos=[[-.75,-.5,.25],[.75,-.5,.25],[.75,.5,.25],[-.75,.5,.25]],faces=[[0,1,2],[0,2,3]],colors=[[255,0,0],[0,0,255]];
const desiredPos=faces.flatMap(f=>f.map(i=>pos[i])),desiredRgb=colors.flatMap(c=>Array.from({length:3},()=>c.map(x=>x/255)));
const rows=[];
for(const encoding of ["ascii","binary_little_endian","binary_big_endian"]){
 for(const colorFirst of [false,true]){
  const index="property list uchar int vertex_indices\n",color="property uchar red\nproperty uchar green\nproperty uchar blue\n";
  const header="ply\nformat "+encoding+" 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nelement face 2\n"+(colorFirst?color+index:index+color)+"end_header\n";
  let input,bytes;
  if(encoding==="ascii"){
   input=header+pos.map(v=>v.join(" ")).join("\n")+"\n"+faces.map((f,i)=>(colorFirst?[...colors[i],3,...f]:[3,...f,...colors[i]]).join(" ")).join("\n")+"\n";
   bytes=Buffer.from(input);
  }else{
   const little=encoding==="binary_little_endian";
   const d=new ArrayBuffer(48+2*16),view=new DataView(d);let o=0;
   for(const value of pos.flat()){view.setFloat32(o,value,little);o+=4;}
   for(let i=0;i<2;i++){
    if(colorFirst){for(const c of colors[i])view.setUint8(o++,c);}
    view.setUint8(o++,3);
    for(const id of faces[i]){view.setInt32(o,id,little);o+=4;}
    if(!colorFirst){for(const c of colors[i])view.setUint8(o++,c);}
   }
   assert.equal(o,d.byteLength);bytes=Buffer.concat([Buffer.from(header),Buffer.from(d)]);
   input=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
  }
  const geo=new PLYLoader().parse(input);
  assert.equal(geo.index,null);
  const p=geo.getAttribute("position"),c=geo.getAttribute("color");
  assert.equal(p.count,6);assert.equal(c.count,6);assert.equal(c.itemSize,3);assert.equal(c.normalized,true);
  const actualPos=Array.from({length:p.count},(_,i)=>[p.getX(i),p.getY(i),p.getZ(i)]);
  const actualRgb=Array.from({length:c.count},(_,i)=>[c.getX(i),c.getY(i),c.getZ(i)]);
  assert.deepEqual(actualPos,desiredPos);assert.deepEqual(actualRgb,desiredRgb);
  rows.push({encoding,colorFirst,inputBytes:bytes.length,inputSha256:H(bytes),position:actualPos,rgb:actualRgb});
  geo.dispose();
 }
}
console.log(JSON.stringify({classification:"official_r188_scoped_ply_face_rgb_endpoints",archiveSha256:H(archive),loaderSha256:pins["examples/jsm/loaders/PLYLoader.js"],revision:REVISION,scope:"Six actual loader RGB endpoint cases, ordered expanded triangles, ASCII and both binary byte orders. No alpha, intermediate-precision, render, or full PLY parity claim.",cases:rows},null,2));
