// Genuine pinned r188 ordinary Mesh and Object3D/Layers positive concepts only.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
const {REVISION,Group,Mesh,BufferGeometry,MeshBasicMaterial}=await import(pathToFileURL(process.argv[2]));
assert.equal(REVISION,"188");
const group=new Group(),g=[new BufferGeometry(),new BufferGeometry()],m=[new MeshBasicMaterial(),new MeshBasicMaterial()];
const a=new Mesh(g[0],m[0]),b=new Mesh(g[1],m[1]);group.add(a,b);a.layers.set(0);b.layers.set(31);
const rows=[];
function observe(name,expected){
 const value=[];group.traverse(n=>{if(n.isMesh)value.push([value.length,g.indexOf(n.geometry),m.indexOf(n.material),n.layers.mask>>>0]);});
 assert.deepEqual(value,expected);rows.push({name,rows:value});
}
observe("initial",[[0,0,0,1],[1,1,1,2147483648]]);
group.visible=false;b.layers.disableAll();observe("hidden-zero",[[0,0,0,1],[1,1,1,0]]);
b.geometry=g[0];b.material=m[0];b.layers.enableAll();observe("rebound",[[0,0,0,1],[1,0,0,4294967295]]);
assert.deepEqual(rows[0].rows,[[0,0,0,1],[1,1,1,2147483648]]);
console.log(JSON.stringify({scope:"r188 ordinary explicitly authored Mesh geometry/material and Object3D traversal/layer masks only",revision:REVISION,rows,noRenderer:true,noMultipartOrBudgetParityClaim:true}));
