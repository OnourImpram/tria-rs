// Independent official Three.js r188 comparison, using the caller's verified official package.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
const path=process.argv[2];assert.ok(path,"exact extracted Three package root required");
const {Matrix4,Vector3,REVISION}=await import(pathToFileURL(resolve(path,"build/three.core.js")).href);
assert.equal(REVISION,"188");
const identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
const mirror=[0,3,0,0,0,0,-8,0,1,0,0,0,3,4,-3,1];
// Independent authored f32-represented matrix columns from the old control.
const shear=[.56,3.84,0,0,-3.84,2.24,0,0,0,0,4,0,5,6,25,1].map(Math.fround);
const far=[.5,0,0,0,0,2,0,0,0,0,4,0,2**30,0,0,1];
const d=[1,2,3],unit=v=>{const n=Math.hypot(...v);assert.ok(n>0);return v.map(x=>x/n);};
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a];
const linear=(m,d)=>[0,1,2].map(i=>m[i]*d[0]+m[i+4]*d[1]+m[i+8]*d[2]);
function inverse(m,d){const a=m.slice(0,3),b=m.slice(4,7),c=m.slice(8,11),p=cross(b,c),q=cross(c,a),r=cross(a,b),det=dot(a,p);assert.notEqual(det,0);return [dot(p,d)/det,dot(q,d)/det,dot(r,d)/det];}
function exact(a,b){assert.equal(a.length,b.length);for(let i=0;i<a.length;i++)assert.ok(Math.abs(a[i]-b[i])<=2e-12,JSON.stringify([a,b,i]));}
for(const [name,values]of [["identity",identity],["mirror",mirror],["shear",shear],["far",far]]){
 const m=new Matrix4().fromArray(values),inv=m.clone().invert(),f=new Vector3(...d).transformDirection(m),r=new Vector3(...d).transformDirection(inv);
 exact(f.toArray(),unit(linear(values,d)));exact(r.toArray(),unit(inverse(values,d)));assert.equal(f.length()>0,true);
 exact(f.clone().transformDirection(inv).toArray(),unit(d));
 console.log("R105_DIRECTION_OFFICIAL "+JSON.stringify({name,revision:REVISION,forward:true,inverse:true,roundTrip:true}));
}
const collapsed=new Matrix4().makeScale(0,2,3);exact(new Vector3(1,1,0).transformDirection(collapsed).toArray(),[0,1,0]);
assert.deepEqual(new Vector3(1,0,0).transformDirection(collapsed).toArray(),[0,0,0]);
console.log("R105_DIRECTION_OFFICIAL "+JSON.stringify({name:"collapsed",revision:REVISION,nonzeroForward:true,zeroThreeResult:true,triaContractDeniesZero:true}));
