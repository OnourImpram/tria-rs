// Pinned r188 positive-only authored traversal, conventional represented matrices.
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
const roots=[],nodes=[];
function add(name,parent,p,visible=true,scale=[1,1,1]){
 const n=new T.Object3D();n.name=name;n.position.fromArray(p);n.scale.fromArray(scale);n.visible=visible;
 if(parent===null)roots.push(n);else nodes[parent].add(n);nodes.push(n);return n;
}
add("dup",null,[1,-.75,0]);add("\uFEFF雪\0😀",0,[-2,0,0]);add("",1,[0,2,0],false);
add("",2,[0,0,1]);add("dup",0,[0,3,0],false,[0,1,1]);add("dup",null,[1,.75,0]);
const index=new Map(nodes.map((n,i)=>[n,i]));
function inherited(n){for(let x=n;x;x=x.parent)if(!x.visible)return false;return true;}
function rows(list){
 const out=[];for(const root of list){root.updateWorldMatrix(true,true);root.traverse(n=>out.push({
  ordinal:index.get(n),parent:n.parent===null?null:index.get(n.parent),name:n.name,position:n.position.toArray(),scale:n.scale.toArray(),world:n.matrixWorld.elements.slice(12,15),visible:n.visible,effective:inherited(n)
 }));}return out;
}
const all=rows(roots),selected=rows([nodes[2]]);
assert.deepEqual(all.map(n=>n.ordinal),[0,1,2,3,4,5]);assert.deepEqual(all.map(n=>n.parent),[null,0,1,2,0,null]);
assert.deepEqual(all.map(n=>n.world),[[1,-.75,0],[-1,-.75,0],[-1,1.25,0],[-1,1.25,1],[1,2.25,0],[1,.75,0]]);
assert.deepEqual(all.map(n=>n.effective),[true,true,false,false,false,true]);assert.deepEqual(selected,all.slice(2,4));
const hidden=[];nodes[2].traverseVisible(n=>hidden.push(n));assert.deepEqual(hidden,[]);
const p=new T.Object3D(),n=new T.Object3D();p.position.set(4,0,0);p.scale.set(2,3,1);p.add(n);n.position.set(2,2,0);n.quaternion.setFromAxisAngle(new T.Vector3(0,0,1),Math.PI/4);p.updateWorldMatrix(true,true);
const c=Math.SQRT1_2,w=[2*c,3*c,0,0,-2*c,3*c,0,0,0,0,1,0,8,6,0,1];
for(let i=0;i<16;i++)assert.ok(Math.abs(n.matrixWorld.elements[i]-w[i])<1e-10);
assert.ok(Math.abs(w[0]*w[4]+w[1]*w[5])>2);
console.log(JSON.stringify({scope:"r188 authored Object3D preorder and updateWorldMatrix positive reference only",revision:T.REVISION,all,selected,worldShear:true,hiddenTraverseVisiblePrunes:true,noRenderer:true,noWireBudgetIdentityOrTimingParityClaim:true}));
