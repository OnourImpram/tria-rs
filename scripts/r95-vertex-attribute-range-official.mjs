// Official r188 positive-only authored BufferAttribute range/getter and clone reference.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
const THREE=await import(pathToFileURL(resolve(process.argv[2],"build/three.module.js")).href);
assert.equal(THREE.REVISION,"188");
const P=[-.5,-.625,-0,-.25,-.625,0,-.375,-.375,0,.25,-.625,0,.5,-.625,0,.375,-.375,-0],I=[0,1,2,3,4,5];
const N=[-0,0,2,0,-0,3,0,0,4,0,0,5,0,0,6,-0,0,7];
const U=[-0,.125,.25,.375,.5,.625,.75,.875,1,.25,.125,-0],U1=[.875,.75,.625,.5,.375,.25,.125,-0,.25,.5,.75,1];
const T=[2,-0,0,1,3,0,0,1,4,0,0,-1,5,0,0,-1,6,0,-0,1,7,0,0,-1];
const RED=[1,0,0,1],GREEN=[0,1,0,1],BLUE=[0,0,1,1];
const repeat=(a,n)=>Array.from({length:n},()=>a).flat(),colors=c=>[...repeat(RED,3),...repeat(c,3)];
const streams=[["positions",0,3,P],["normals",1,3,N],["uvs",2,2,U],["uvs1",3,2,U1],["colors",5,4,colors(GREEN)],["tangents",6,4,T]];

function words(xs){const b=new Float32Array(xs);return Array.from(new Uint32Array(b.buffer));}
const geometry=new THREE.BufferGeometry();
const names=["position","normal","uv","uv1","color","tangent"];
const rows=[];
function range(attribute,width,first,count){
 const values=[];for(let i=first;i<first+count;i++)for(const axis of ["X","Y","Z","W"].slice(0,width))values.push(attribute["get"+axis](i));
 return words(values);
}
for(const [i,[_name,_code,w,v]]of streams.entries()){
 const name=names[i];geometry.setAttribute(name,new THREE.Float32BufferAttribute(v,w));
 const a=geometry.getAttribute(name);assert.equal(a.count,6);assert.equal(a.itemSize,w);
 const r=[range(a,w,0,1),range(a,w,1,2),range(a,w,5,1)];assert.deepEqual(r,[words(v.slice(0,w)),words(v.slice(w,w*3)),words(v.slice(w*5))]);rows.push({name,width:w,ranges:r});
}
geometry.setIndex(I);
const clone=geometry.clone(),a=geometry.getAttribute("color"),old=range(a,4,3,3),cl=clone.getAttribute("color");
for(let k=3;k<6;k++)a.setXYZW(k,...BLUE);
const edit=[old,range(a,4,3,3),range(cl,4,3,3)];assert.deepEqual(edit,[words(repeat(GREEN,3)),words(repeat(BLUE,3)),words(repeat(GREEN,3))]);assert.notEqual(a.array,cl.array);
const interleaved=new THREE.InterleavedBuffer(new Float32Array([99,-.5,-.625,-0,99,-.25,-.625,0,99,-.375,-.375,0]),4);
const attribute=new THREE.InterleavedBufferAttribute(interleaved,3,1,false);
const inter=range(attribute,3,0,3);assert.deepEqual(inter,words(P.slice(0,9)));
console.log(JSON.stringify({scope:"r188 ordinary stored BufferAttribute getters, clone and interleaved getters only",revision:THREE.REVISION,rows,edit,interleaved:inter,noRenderer:true,noTriaBudgetOrPacketParity:true,noArbitraryTriaInterleavingClaim:true}));
