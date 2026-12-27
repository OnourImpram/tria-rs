// Genuine pinned Three.js r188 positive projection/pose reference only.
// Use exact extracted npm package root as argv[2], no npm install or network.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
const root=resolve(process.argv[2]??"");
const file=p=>readFileSync(resolve(root,p));
const hash=b=>createHash("sha256").update(b).digest("hex");
const loader="examples/jsm/loaders/GLTFLoader.js";
assert.equal(JSON.parse(file("package.json")).version,"0.188.0");
assert.equal(hash(file(loader)),"717f702725ebd3b22b5af22f89695b6389b4e0d9c8b5c30ac2a1031f1ed4a671");
assert.equal(hash(file("examples/jsm/utils/BufferGeometryUtils.js")),"fd5a27dce7880979e264b79395d35f123a86835a9ef5b90dc5b4db697abc40c6");
assert.equal(hash(file("examples/jsm/utils/SkeletonUtils.js")),"b1632a703206c3d830de9fcbe515696770d04b71a15ee6b50afa6d2c3298c86f");
const {GLTFLoader}=await import(pathToFileURL(resolve(root,loader)));
const source="{\"asset\":{\"version\":\"2.0\"},\"cameras\":[{\"name\":\"duplicate\",\"type\":\"perspective\",\"perspective\":{\"aspectRatio\":1.5,\"yfov\":0.75,\"znear\":0.25,\"zfar\":16}},{\"name\":\"duplicate\",\"type\":\"orthographic\",\"orthographic\":{\"xmag\":2,\"ymag\":1,\"znear\":0,\"zfar\":20}},{\"type\":\"perspective\",\"perspective\":{\"yfov\":1,\"znear\":0.5}},{\"name\":\"\",\"type\":\"orthographic\",\"orthographic\":{\"xmag\":-2,\"ymag\":1,\"znear\":-0.0,\"zfar\":12}}],\"nodes\":[{\"name\":\"rig\",\"translation\":[3,0,0],\"children\":[1,2]},{\"name\":\"front\",\"camera\":0,\"translation\":[0,0,4]},{\"name\":\"shared\",\"camera\":0,\"translation\":[1,0,4]},{\"name\":\"ortho\",\"camera\":1,\"translation\":[0,2,5]},{\"name\":\"infinite\",\"camera\":2},{\"name\":\"excluded\",\"camera\":0}],\"scenes\":[{\"nodes\":[0,3,4]},{\"nodes\":[5]}],\"scene\":0}",doc=JSON.parse(source);
const g=await new GLTFLoader().parseAsync(source,"");
assert.equal(g.cameras.length,4);assert.equal(g.scenes.length,2);
assert.deepEqual(g.cameras.map(c=>c.type),["PerspectiveCamera","OrthographicCamera","PerspectiveCamera","OrthographicCamera"]);
g.scene.updateMatrixWorld(true);
const byName=new Map();
g.scene.traverse(n=>{if(n.userData.name){assert.ok(!byName.has(n.userData.name));byName.set(n.userData.name,n);}});
assert.ok(!byName.has("excluded"));
const rows=[];
for(const [name,world,kind] of [["front",[3,0,4],"perspective"],["shared",[4,0,4],"perspective"],["ortho",[0,2,5],"orthographic"]]){
 const n=byName.get(name);assert.ok(n);
 const position=n.matrixWorld.elements.slice(12,15);assert.deepEqual(position,world);
 let projection;
 if(kind==="perspective"){
  assert.equal(n.isPerspectiveCamera,true);assert.ok(Math.abs(n.fov*Math.PI/180-.75)<1e-14);
  assert.equal(n.aspect,1.5);assert.equal(n.near,.25);assert.equal(n.far,16);
  projection={kind,yfov:.75,aspectRatio:n.aspect,znear:n.near,zfar:n.far};
 }else{
  assert.equal(n.isOrthographicCamera,true);assert.deepEqual([n.left,n.right,n.bottom,n.top,n.near,n.far],[-2,2,-1,1,0,20]);
  projection={kind,xmag:2,ymag:1,znear:n.near,zfar:n.far};
 }
 rows.push({name,position,projection});
}
assert.equal(g.cameras[0].isPerspectiveCamera,true);assert.equal(g.cameras[1].isOrthographicCamera,true);
assert.ok(doc.cameras[2].perspective.aspectRatio===undefined&&doc.cameras[2].perspective.zfar===undefined);
console.log("R83_CAM_OFFICIAL "+JSON.stringify({revision:188,sourceBytes:Buffer.byteLength(source),sourceSha256:hash(Buffer.from(source)),definitions:g.cameras.length,selectedScene:g.scene===g.scenes[0],excludedAbsent:true,rows,scope:"explicit finite positive projections and live world translation only"}));
