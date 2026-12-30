// Pinned r188 positive world-space application reference, not atomic/cap/singular parity.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
const root=resolve(process.argv[2]),pins=[
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["src/core/Object3D.js",44065,"14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7"],
 ["src/math/Matrix4.js",34076,"895326cfefdfc4e5a48ed3b56b30da3bec8f080be44cbd2a1fa97f13fcbf8380"],
 ["src/math/Vector3.js",28286,"93b692a2f82c7d8cb32afa8c9ecee8ab37b3436718708fad100797bdfcba1ca7"],
 ["src/math/Quaternion.js",20496,"6c18e09a14f2d2fa7813e23bb257b3a9df542c5f7ad605f79ab8a99fa3bd8497"]];
for(const [n,size,digest]of pins){const b=readFileSync(resolve(root,n));assert.equal(b.length,size);assert.equal(createHash("sha256").update(b).digest("hex"),digest);}
const T=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);assert.equal(T.REVISION,"188");
const g=new T.BufferGeometry(),m=new T.MeshBasicMaterial(),parent=new T.Group(),node=new T.Mesh(g,m),child=new T.Group(),sibling=new T.Mesh(g,m);
parent.position.set(4,0,0);node.position.set(1,0,0);child.position.set(0,2,0);sibling.position.set(0,3,0);
parent.add(node,sibling);node.add(child);child.visible=false;
const pose=o=>[o.matrixWorld.elements[12],o.matrixWorld.elements[13],o.matrixWorld.elements[14]];
const close=(a,b)=>{assert.equal(a.length,b.length);for(let i=0;i<a.length;i++)assert.ok(Math.abs(a[i]-b[i])<1e-10);};
function worldEdit(o,desired){
 o.updateWorldMatrix(true,false);
 const local=o.parent?new T.Matrix4().copy(o.parent.matrixWorld).invert().multiply(desired):desired.clone();
 local.decompose(o.position,o.quaternion,o.scale);
 o.updateWorldMatrix(true,true);
 close(o.matrixWorld.elements,desired.elements);
}
parent.updateWorldMatrix(true,true);assert.deepEqual(pose(node),[5,0,0]);
worldEdit(node,new T.Matrix4().makeTranslation(2,0,0));
assert.deepEqual(node.position.toArray(),[-2,0,0]);assert.deepEqual(pose(node),[2,0,0]);assert.deepEqual(pose(child),[2,2,0]);assert.deepEqual(pose(sibling),[4,3,0]);assert.deepEqual(parent.children,[node,sibling]);assert.equal(node.parent,parent);assert.equal(node.geometry,sibling.geometry);assert.equal(node.material,sibling.material);assert.equal(child.visible,false);
const rootNode=new T.Group(),reflect=new T.Matrix4().makeScale(-2,3,4);worldEdit(rootNode,reflect);close(rootNode.matrixWorld.elements,reflect.elements);
const nonuniform=new T.Group(),turn=new T.Group();nonuniform.position.set(4,0,0);nonuniform.scale.set(2,3,1);nonuniform.add(turn);
const c=Math.SQRT1_2,desired=new T.Matrix4().fromArray([2*c,3*c,0,0,-2*c,3*c,0,0,0,0,1,0,8,6,0,1]);
assert.ok(Math.abs(desired.elements[0]*desired.elements[4]+desired.elements[1]*desired.elements[5])>2);
worldEdit(turn,desired);close(turn.position.toArray(),[2,2,0]);close(turn.scale.toArray(),[1,1,1]);assert.equal(turn.parent,nonuniform);
console.log(JSON.stringify({scope:"r188 Object3D updateWorldMatrix and Matrix4 inverse/local decompose conventional positive application",revision:"188",rows:[{name:"parent retained",initial:[5,0,0],local:[-2,0,0],world:[2,0,0],child:[2,2,0],peer:[4,3,0],identity:true},{name:"root reflection",basis:[-2,3,4]},{name:"inherited world shear",local:[2,2,0],world:[8,6,0],locallyTrs:true}],noRenderer:true,noAtomicBudgetOrSingularParityClaim:true}));
