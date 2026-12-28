// Genuine Three.js r188 positive indexed tangent references only.
// The caller supplies the exact extracted official build/three.core.js.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
const {REVISION,BufferGeometry,BufferAttribute}=await import(pathToFileURL(process.argv[2]));
assert.equal(REVISION,"188");
const A=[0,0,0,1,0,0,0,1,0],I=[0,1,2],Q=[0,0,0,1,0,0,1,1,0,0,1,0],SI=[0,1,2,0,2,3],S=2**-14;
const PX=[1,0,0,1],MX=[1,0,0,-1],MY=[0,1,0,-1],PY=[0,1,0,1],rep=(a,n)=>Array.from({length:n},()=>a).flat();
const charts=[
 ["ordinary",A,I,[0,0,1,0,0,1],rep(PX,3)],
 ["mirror",A,I,[0,0,1,0,0,-1],rep(MX,3)],
 ["swap",A,I,[0,0,0,1,1,0],rep(MY,3)],
 ["atlas",A,I,[0,0,0,S,S,0],rep(MY,3)],
 ["quad",Q,SI,[0,0,1,0,1,1,0,1],rep(PX,4)],
 ["mixed",[0,0,0,3,0,0,0,1,0,0,4*S,0,-S,0,0],[0,1,2,0,3,4],
  [0,0,1,0,0,1,S,0,0,S],[Math.fround(.6),Math.fround(.8),0,1,...PX,...PX,...PY,...PY]],
];
const rows=[];
for(const [name,p,i,uv,want] of charts){
 const g=new BufferGeometry(),v=p.length/3;g.setAttribute("position",new BufferAttribute(Float32Array.from(p),3));
 g.setAttribute("normal",new BufferAttribute(Float32Array.from(rep([0,0,1],v)),3));g.setAttribute("uv",new BufferAttribute(Float32Array.from(uv),2));g.setIndex(i);
 const before=[...g.getAttribute("position").array];g.computeTangents();const t=Array.from(g.getAttribute("tangent").array,x=>x===0?0:x);
 assert.deepEqual(t,want);assert.deepEqual([...g.getAttribute("position").array],before);assert.deepEqual([...g.index.array],i);
 rows.push({name,xyzw:t});g.dispose();
}
console.log(JSON.stringify({scope:"r188 BufferGeometry.computeTangents; ordinary indexed nondegenerate all-used unit normals and represented numeric UV charts only",revision:REVISION,rows}));
