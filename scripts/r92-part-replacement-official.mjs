// Genuine pinned r188 ordinary Mesh replacement concepts only, not atomic/multipart parity.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
const {REVISION,Group,Mesh,BufferGeometry,MeshBasicMaterial}=await import(pathToFileURL(process.argv[2]));
assert.equal(REVISION,"188");
const root=new Group(),g=[new BufferGeometry(),new BufferGeometry()],m=[new MeshBasicMaterial(),new MeshBasicMaterial()];
const a=new Mesh(g[0],m[0]),b=new Mesh(g[1],m[1]);root.add(a,b);a.layers.set(0);b.layers.set(31);
const rows=[];
function observe(name,expected){
 const current=[];root.traverse(o=>{if(o.isMesh)current.push([current.length,g.indexOf(o.geometry),m.indexOf(o.material),o.layers.mask>>>0]);});
 assert.deepEqual(current,expected);rows.push({name,rows:current});
}
observe("initial",[[0,0,0,1],[1,1,1,2147483648]]);
a.geometry=g[1];a.material=m[1];a.layers.disableAll();
observe("selected-rebound-zero",[[0,1,1,0],[1,1,1,2147483648]]);
root.visible=false;a.geometry=g[0];a.material=m[0];a.layers.set(31);
observe("hidden-restored-high",[[0,0,0,2147483648],[1,1,1,2147483648]]);
assert.deepEqual(rows[0].rows,[[0,0,0,1],[1,1,1,2147483648]]);
console.log(JSON.stringify({scope:"r188 ordinary selected Mesh geometry/material and Layers assignments only",revision:REVISION,rows,noRenderer:true,noAtomicMultipartBudgetParityClaim:true}));
