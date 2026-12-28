// Genuine pinned Three.js r188 OBJExporter positive semantic controls, identity transforms only.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
const root=resolve(process.argv[2]??"");
const f=n=>readFileSync(resolve(root,n)),sha=b=>createHash("sha256").update(b).digest("hex");
const exp="examples/jsm/exporters/OBJExporter.js";
assert.equal(JSON.parse(f("package.json")).version,"0.188.0");
assert.equal(sha(f(exp)),"07ff71681b4aaba69561a6a272f20fd3e16c49ded3329fa361d1c93aa9fcc769");
assert.equal(sha(f("build/three.core.js")),"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7");
assert.equal(sha(f("build/three.module.js")),"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d");
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js")));
const {OBJExporter}=await import(pathToFileURL(resolve(root,exp)));
assert.equal(THREE.REVISION,"188");
const P=[0,0,0,2,0,0,0,1,0,3,3,0],N=[0,0,1,0,0,1,0,0,1,0,0,1];
// File-oriented UV values deliberately passed to Three's identity exporter.
const U=[0,.75,1,.5,.5,0,.25,1],TRI=[0,1,2,2,1,0],LINE=[0,1,1,0,1,2,1,2];
function geometry(indices,uvNormals=false){
 const g=new THREE.BufferGeometry();g.setAttribute("position",new THREE.Float32BufferAttribute(P,3));
 if(uvNormals){g.setAttribute("normal",new THREE.Float32BufferAttribute(N,3));g.setAttribute("uv",new THREE.Float32BufferAttribute(U,2));}
 if(indices)g.setIndex(indices);
 return g;
}
function rows(text,tag){return text.split("\n").filter(s=>s.startsWith(tag+" ")).map(s=>s.trim().split(/\s+/).slice(1));}
const triangle=new THREE.Mesh(geometry(TRI,true),new THREE.MeshBasicMaterial());
const line=new THREE.LineSegments(geometry(LINE),new THREE.LineBasicMaterial());
const point=new THREE.Points(geometry(null),new THREE.PointsMaterial());
const exporter=new OBJExporter();
const results=[];
for(const [name,obj]of [["triangles",triangle],["lines",line],["identity-points",point]]){
 obj.name=name;obj.updateMatrixWorld(true);const text=exporter.parse(obj),raw=Buffer.from(text);
 const v=rows(text,"v").flat().map(Number);assert.deepEqual(v,P);
 let semantic={positions:v};
 if(name==="triangles"){
  const uv=rows(text,"vt").flat().map(Number),normal=rows(text,"vn").flat().map(Number),faces=rows(text,"f");
  assert.deepEqual(uv,U);assert.deepEqual(normal,N);
  assert.deepEqual(faces,[["1/1/1","2/2/2","3/3/3"],["3/3/3","2/2/2","1/1/1"]]);
  assert.deepEqual(rows(text,"l"),[]);assert.deepEqual(rows(text,"p"),[]);
  semantic={...semantic,uv,normal,faces};
 }else if(name==="lines"){
  const pairs=rows(text,"l").map(a=>a.map(Number));
  assert.deepEqual(pairs,[[1,2],[2,1],[2,3],[2,3]]);
  for(const kind of ["vt","vn","f","p"])assert.deepEqual(rows(text,kind),[]);
  semantic={...semantic,pairs};
 }else{
  const ids=rows(text,"p").flat().map(Number);assert.deepEqual(ids,[1,2,3,4]);
  for(const kind of ["vt","vn","f","l"])assert.deepEqual(rows(text,kind),[]);
  semantic={...semantic,identityPoints:ids};
 }
 results.push({name,bytes:raw.length,sha256:sha(raw),hex:raw.toString("hex"),semantic});
 obj.geometry.dispose();obj.material.dispose();
}
console.log("R84_OBJ_OFFICIAL "+JSON.stringify({revision:188,scope:"identity mesh positions normals fileUV face refs, indexed line position refs only, identity point refs only",results}));
