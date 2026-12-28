// Actual pinned Three.js r188 Object3D positive authoring semantics only.
// No renderer, matrix update, Tria packet, cap or same-parent ordering parity.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
const {REVISION,Object3D}=await import(pathToFileURL(process.argv[2]));
assert.equal(REVISION,"188");
const root=new Object3D(),nodes=[],ids=new Map();
const parents=[null,null,0,1,0,3,4,0,null,2,3],local=[true,false,true,true,false,true,true,true,true,true,false];
for(let i=0;i<parents.length;i++){
 const n=new Object3D();nodes.push(n);ids.set(n,i);n.name=i<2?"duplicate":"node "+i;n.visible=local[i];
 (parents[i]===null?root:nodes[parents[i]]).add(n);
}
const BASE=[[0,0,0,1,1],[2,1,0,1,1],[9,1,2,1,1],[4,1,0,0,0],[6,1,4,1,0],[7,1,0,1,1],[1,0,0,0,0],[3,1,1,1,0],[5,1,3,1,0],[10,1,3,0,0],[8,0,0,1,1]];
const HIDDEN=[[0,0,0,0,0],[2,1,0,1,0],[9,1,2,1,0],[4,1,0,0,0],[6,1,4,1,0],[7,1,0,1,0],[1,0,0,0,0],[3,1,1,1,0],[5,1,3,1,0],[10,1,3,0,0],[8,0,0,1,1]];
const MOVED=[[0,0,0,1,1],[2,1,0,1,1],[9,1,2,1,1],[4,1,0,0,0],[6,1,4,1,0],[7,1,0,1,1],[3,1,0,1,1],[5,1,3,1,1],[10,1,3,0,0],[1,0,0,0,0],[8,0,0,1,1]];
const PROMOTED=[[0,0,0,1,1],[2,1,0,1,1],[9,1,2,1,1],[4,1,0,0,0],[6,1,4,1,0],[7,1,0,1,1],[1,0,0,0,0],[8,0,0,1,1],[3,0,0,1,1],[5,1,3,1,1],[10,1,3,0,0]];
const rows=[];
function observe(name,under,want){
 const active=new Set();root.traverseVisible(n=>{if(n!==root)active.add(n);});
 const found=[];(under===undefined?root:nodes[under]).traverse(n=>{
  if(n===root)return;
  const p=n.parent===root?null:ids.get(n.parent);let effective=n.visible;
  n.traverseAncestors(a=>{effective=effective&&a.visible;});
  assert.equal(active.has(n),effective);
  found.push([ids.get(n),Number(p!==null),p??0,Number(n.visible),Number(effective)]);
 });
 assert.deepEqual(found,want);rows.push({name,words:found.flat()});
}
observe("base",undefined,BASE);observe("root0",0,BASE.slice(0,6));observe("child2",2,BASE.slice(1,3));
observe("branch3",3,BASE.slice(7,10));observe("leaf5",5,BASE.slice(8,9));observe("offscreen8",8,BASE.slice(10));
const localOnly=[],ancestors=[];
nodes[3].traverseVisible(n=>localOnly.push(ids.get(n)));
nodes[5].traverseAncestors(n=>{if(n!==root)ancestors.push(ids.get(n));});
assert.deepEqual(localOnly,[3,5]);assert.deepEqual(ancestors,[3,1]);
nodes[0].visible=false;observe("hidden",undefined,HIDDEN);nodes[0].visible=true;
nodes[0].add(nodes[3]);observe("moved",undefined,MOVED);
root.add(nodes[3]);observe("promoted",undefined,PROMOTED);
nodes[1].add(nodes[3]);observe("restored",undefined,BASE);
nodes[3].remove(nodes[10]);const fresh=new Object3D();fresh.visible=false;nodes[3].add(fresh);ids.set(fresh,11);
observe("retired",undefined,BASE.map(r=>r[0]===10?[11,...r.slice(1)]:r));
console.log(JSON.stringify({scope:"r188 Object3D traverse, traverseVisible and traverseAncestors; ordinary authored hierarchy only",revision:REVISION,rows,subtreeLocalOnly:localOnly,leafAncestors:ancestors,noRenderer:true,noCapParityClaim:true,noSameParentOrderParityClaim:true}));
