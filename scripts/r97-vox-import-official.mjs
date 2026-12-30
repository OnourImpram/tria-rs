// Genuine pinned r188 VOXLoader valid selected single-model exposed surfaces only.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),sha=b=>createHash("sha256").update(b).digest("hex");
const files=[
 ["examples/jsm/loaders/VOXLoader.js",21957,"7721a42e6c3e69a820c944e9b554a625bcc33f883c200d97261ee28b9a46060a"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]];
for(const [n,l,h]of files){const b=readFileSync(resolve(root,n));assert.equal(b.length,l);assert.equal(sha(b),h);}
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js"))),{VOXLoader,buildMesh}=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/VOXLoader.js")));
assert.equal(THREE.REVISION,"188");
const Q=JSON.parse(readFileSync(new URL("./r97-vox-import-expected.json",import.meta.url),"utf8"));
const bits=a=>{const b=Buffer.alloc(a.length*4);a.forEach((v,i)=>b.writeFloatLE(v,4*i));return b.toString("hex");};
const ibits=a=>{const b=Buffer.alloc(a.length*4);a.forEach((v,i)=>b.writeUInt32LE(v,4*i));return b.toString("hex");};
const lin=v=>{const x=v/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4;};
const scope="valid selected single-model voxel exposed oriented unit-cell surfaces, normals, centered bounds and palette RGB only; no greedy mesh order, malformed policy, alpha, scene, renderer or performance parity";
const results=[];
for(const tag of Q.official){
 const v=Q.positives[tag],wire=Buffer.from(v.wire.hex,"hex");assert.equal(sha(wire),v.wire.sha256);
 const actual=new VOXLoader().parse(wire.buffer.slice(wire.byteOffset,wire.byteOffset+wire.length));assert.equal(actual.scene,null);assert.equal(actual.chunks.length,1);
 const chunk=actual.chunks[0],dim=v.dims;assert.deepEqual([chunk.size.x,chunk.size.y,chunk.size.z],dim);assert.deepEqual([...chunk.data],v.rows.flat());
 const mesh=buildMesh(chunk),g=mesh.geometry,p=g.getAttribute("position"),n=g.getAttribute("normal"),c=g.getAttribute("color"),ix=g.index;assert.ok(p&&n&&c&&ix);assert.equal(g.getAttribute("uv"),undefined);
 assert.equal(p.count%4,0);assert.equal(n.count,p.count);assert.equal(c.count,p.count);assert.equal(ix.count,p.count*6/4);
 const wanted=new Map(v.faces.map(f=>[f.slice(0,5).join(","),f.slice(5)]));const got=new Set();
 for(let k=0;k<p.count;k+=4){
  const ps=Array.from({length:4},(_,i)=>[p.getX(k+i)+dim[0]/2,dim[1]/2-p.getZ(k+i),p.getY(k+i)+dim[2]/2]);
  const nn=[n.getX(k),-n.getZ(k),n.getY(k)],d=nn.findIndex(x=>Math.abs(x)===1),sign=nn[d];assert.ok(d>=0&&nn.every((x,j)=>j===d||x===0));
  for(let j=1;j<4;j++)assert.deepEqual([n.getX(k+j),n.getY(k+j),n.getZ(k+j)],[n.getX(k),n.getY(k),n.getZ(k)]);
  const mins=dim.map((_,j)=>Math.min(...ps.map(x=>x[j]))),maxs=dim.map((_,j)=>Math.max(...ps.map(x=>x[j])));
  assert.equal(mins[d],maxs[d]);assert.ok(ps.flat().every(Number.isInteger));assert.equal(new Set(ps.map(x=>x.join(","))).size,4);
  assert.deepEqual([...ix.array.slice(k*6/4,k*6/4+6)],[k,k+1,k+2,k,k+2,k+3]);
  const du=ps[1].map((x,j)=>x-ps[0][j]),dv=ps[2].map((x,j)=>x-ps[0][j]);const cross=[du[1]*dv[2]-du[2]*dv[1],du[2]*dv[0]-du[0]*dv[2],du[0]*dv[1]-du[1]*dv[0]];
  assert.ok(cross[d]*sign>0);assert.ok(cross.every((x,j)=>j===d||x===0));
  const axes=[(d+1)%3,(d+2)%3],rgb=[c.getX(k),c.getY(k),c.getZ(k)];
  for(let j=1;j<4;j++)assert.deepEqual([c.getX(k+j),c.getY(k+j),c.getZ(k+j)],rgb);
  for(let u=mins[axes[0]];u<maxs[axes[0]];u++)for(let w=mins[axes[1]];w<maxs[axes[1]];w++){
   const cell=mins.slice();cell[d]-=sign===1?1:0;cell[axes[0]]=u;cell[axes[1]]=w;const key=[...cell,d,sign].join(",");assert.ok(!got.has(key)&&wanted.has(key));got.add(key);
   const color=wanted.get(key);for(let j=0;j<3;j++){assert.ok(Math.abs(rgb[j]-lin(color[j]))<2e-7);if(color[j]===0||color[j]===255)assert.equal(rgb[j],color[j]/255);}
  }
 }
 assert.deepEqual([...got].sort(),[...wanted.keys()].sort());
 results.push({case:tag,wire:v.wire.hex,dims:dim,rows:[...chunk.data],positions:bits([...p.array]),normals:bits([...n.array]),rgb:bits([...c.array]),indices:ibits([...ix.array]),faces:[...got].sort(),vertices:p.count,quads:p.count/4});
 g.dispose();mesh.material.dispose();
}
console.log("R97_VOX_OFFICIAL "+JSON.stringify({revision:188,scope,results}));
