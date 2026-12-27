import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
const T=await import(pathToFileURL(process.argv[2]).href);
assert.equal(T.REVISION,"188");
const init=(c,up=[0,1,0])=>{c.coordinateSystem=T.WebGPUCoordinateSystem;c.updateProjectionMatrix();c.position.set(0,0,8);c.up.set(...up);c.lookAt(0,0,0);c.updateMatrixWorld(true);return c;};
const p=init(new T.PerspectiveCamera(90,4/3,1,3)),wide=init(new T.PerspectiveCamera(90,2,1,3)),roll=init(new T.PerspectiveCamera(90,4/3,1,3),[1,0,0]);
const sym=init(new T.OrthographicCamera(-2,2,1.5,-1.5,.5,16.5)),asym=init(new T.OrthographicCamera(-1,3,2.5,-.5,.5,16.5));
const rows=[
 ["perspective-near",p,96,72,48,36,0],[ "perspective-quarter",p,96,72,24,18,.5],
 ["perspective-far",p,96,72,48,36,1],["perspective-resized",wide,144,72,36,18,.5],
 ["perspective-rolled",roll,96,72,24,18,.5],["symmetric-center",sym,96,72,48,36,.5],
 ["asymmetric-center",asym,96,72,48,36,.5],["asymmetric-offscreen",asym,96,72,-24,36,.5],
 ["asymmetric-resized-center",asym,144,72,72,36,.5],["asymmetric-resized-offscreen",asym,144,72,-36,36,.5]];
const actual=rows.map(([name,c,w,h,x,y,d])=>{const p=new T.Vector3(2*x/w-1,1-2*y/h,d).unproject(c),q=p.clone().project(c);return {case:name,viewport:[w,h],screen:[x,y,d],world:p.toArray(),roundTrip:[(q.x+1)*w/2,(1-q.y)*h/2,q.z]};});
console.log(JSON.stringify({scope:"Official r188 Vector3.unproject/project mathematical reference only, no renderer",revision:T.REVISION,coordinate:"WebGPU [0,1]",rows:actual}));
