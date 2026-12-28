// R85 genuine Three.js r188 OBJLoader positive controls only. No malformed-policy equivalence claim.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
const root=resolve(process.argv[2]??"");
const f=n=>readFileSync(resolve(root,n)),sha=b=>createHash("sha256").update(b).digest("hex");
const loader="examples/jsm/loaders/OBJLoader.js";
assert.equal(JSON.parse(f("package.json")).version,"0.188.0");
assert.equal(sha(f(loader)),"355484026ac163fdeceececaa943b0473a2e169444015cd2209cc7d27b5b894d");
assert.equal(sha(f("build/three.core.js")),"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7");
assert.equal(sha(f("build/three.module.js")),"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d");
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js")));
const {OBJLoader}=await import(pathToFileURL(resolve(root,loader)));
assert.equal(THREE.REVISION,"188");
const positions=[[0,0,0],[2,0,0],[2,1,0],[0,1,0]],uv=[[0,0],[1,0],[1,1],[0,1]];
const results=[];
for(const [name,count,order,area]of [["triangle",3,[0,1,2],2],["convex-quad",4,[0,1,2,0,2,3],4]]){
 const source=positions.slice(0,count).map(p=>"v "+p.join(" ")).join("\n")+"\n"+uv.slice(0,count).map(p=>"vt "+p.join(" ")).join("\n")+"\nvn 0 0 1\nf "+Array.from({length:count},(_,i)=>(i+1)+"/"+(i+1)+"/1").join(" ")+"\n";
 const obj=new OBJLoader().parse(source);assert.equal(obj.children.length,1);
 const mesh=obj.children[0],g=mesh.geometry;assert.ok(mesh.isMesh);assert.equal(g.index,null);
 const p=[...g.getAttribute("position").array],n=[...g.getAttribute("normal").array],u=[...g.getAttribute("uv").array];
 assert.deepEqual(p,order.flatMap(i=>positions[i]));assert.deepEqual(n,order.flatMap(()=>[0,0,1]));assert.deepEqual(u,order.flatMap(i=>uv[i]));
 let twice=0;for(let i=0;i<p.length;i+=9){const a=p.slice(i,i+3),b=p.slice(i+3,i+6),c=p.slice(i+6,i+9);const t=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);assert.ok(t>0);twice+=t;}
 assert.equal(twice,area);
 const raw=Buffer.from(source);
 results.push({name,source:raw.toString("hex"),sourceSha256:sha(raw),positions:p,normals:n,fileUV:u,twiceArea:twice,unindexed:true});
 g.dispose();mesh.material.dispose();
}
console.log("R85_OBJ_OFFICIAL "+JSON.stringify({revision:188,scope:"authored normal and file UV, positive triangle/convex planar fan; no malformed rejection claim",results}));
