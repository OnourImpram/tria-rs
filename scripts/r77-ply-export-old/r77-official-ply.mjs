import assert from "node:assert/strict";
import {readFileSync,writeFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
const [ref,wire]=process.argv.slice(2);
const mod=p=>import(pathToFileURL(resolve(ref,p)).href);
const THREE=await mod("build/three.module.js"),{PLYExporter}=await mod("examples/jsm/exporters/PLYExporter.js"),{PLYLoader}=await mod("examples/jsm/loaders/PLYLoader.js");
assert.equal(THREE.REVISION,"188");
const sha=b=>createHash("sha256").update(b).digest("hex");
const ob=readFileSync(resolve(wire,"wire-oracle.json")),o=JSON.parse(ob);
const expected=o.positions,normal=o.normals,uv=o.fileUv,rgb=o.rgb;
function decode(buffer,point,color){
 const b=Buffer.from(buffer),end=b.indexOf("end_header\n")+11;assert.ok(end>11);
 const h=b.subarray(0,end).toString("ascii").split("\n");
 const prop=["x","y","z","nx","ny","nz",...(point?[]:["s","t"]),...(color?["red","green","blue"]:[])];
 const known=["ply","format binary_little_endian 1.0","element vertex 3",...prop.map(n=>"property float "+n),...(point?[]:["element face 1","property list uchar int vertex_index"]),"end_header",""];
 assert.deepEqual(h,known);
 const pos=[],norm=[],tex=[],colors=[];let at=end;
 for(let i=0;i<3;i++){
  for(const target of [pos,norm,...(point?[]:[tex]),...(color?[colors]:[])]){
   for(let j=0;j<(target===tex?2:3);j++){target.push(b.readFloatLE(at));at+=4;}
  }
 }
 const indices=[];
 if(!point){assert.equal(b[at++],3);for(let j=0;j<3;j++){indices.push(b.readInt32LE(at));at+=4;}}
 assert.equal(at,b.length);assert.deepEqual(pos,expected);assert.deepEqual(norm,normal);
 assert.deepEqual(tex,point?[]:uv);assert.deepEqual(indices,point?[]:o.indices);
 assert.equal(colors.length,color?9:0);
 assert.ok(colors.every((v,i)=>Math.abs(v-rgb[i])<=1e-6));
 return {positions:pos,normals:norm,fileUv:tex,rgb:colors,indices,bytes:b.length,sha256:sha(b)};
}
const rows=[];
for(const mode of ["triangle","point"]){
 for(const color of [false,true]){
  const point=mode==="point",g=new THREE.BufferGeometry();
  for(const [name,values,size] of [["position",expected,3],["normal",normal,3],["uv",uv,2]])g.setAttribute(name,new THREE.Float32BufferAttribute(values,size));
  if(color)g.setAttribute("color",new THREE.Float32BufferAttribute(rgb,3));
  if(!point)g.setIndex(o.indices);
  const obj=point?new THREE.Points(g,new THREE.PointsMaterial()):new THREE.Mesh(g,new THREE.MeshBasicMaterial());
  obj.updateMatrixWorld(true);
  const result=new PLYExporter().parse(obj,null,{binary:true,littleEndian:true});assert.ok(result instanceof ArrayBuffer);
  const r=decode(result,point,color),parsed=new PLYLoader().parse(result);
  assert.deepEqual([...parsed.getAttribute("position").array],expected);
  assert.deepEqual([...parsed.getAttribute("normal").array],normal);
  if(point)assert.equal(parsed.getAttribute("uv"),undefined);else assert.deepEqual([...parsed.getAttribute("uv").array],uv);
  if(point)assert.equal(parsed.index,null);else assert.deepEqual([...parsed.index.array],o.indices);
  if(color){const c=[...parsed.getAttribute("color").array];assert.ok(c.every((v,i)=>Math.abs(v-rgb[i])<=2e-6));}else assert.equal(parsed.getAttribute("color"),undefined);
  const name=mode+(color?"-rgb":"-plain");writeFileSync(resolve(wire,"r188-"+name+".ply"),Buffer.from(result));
  rows.push({name,...r,loaderExact:true});
  g.dispose();obj.material.dispose();parsed.dispose();
 }
}
console.log(JSON.stringify({classification:"genuine official r188 identity ordinary PLY",revision:THREE.REVISION,scope:o.scope,oracleSha256:sha(ob),rows}));
