// Actual pinned Three.js r188 Triangle closest-point and barycentric reference.
// Only nondegenerate represented dyadic triangles, explicit affine matrix,
// caller-side closed cutoff and original occurrence order; no Tria cap or pose parity claim.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {dirname,resolve} from "node:path";
import {pathToFileURL} from "node:url";
const core=process.argv[2],hash=b=>createHash("sha256").update(b).digest("hex");
const coreSha256=hash(readFileSync(core)),triangleSha256=hash(readFileSync(resolve(dirname(core),"../src/math/Triangle.js")));
assert.equal(coreSha256,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7");
assert.equal(triangleSha256,"c2303de584ceb9b594f691710bd3f22e66bb124e633159d8274733bd6a7c78fc");
const {REVISION,Triangle,Vector3,Matrix4}=await import(pathToFileURL(core).href);
assert.equal(REVISION,"188");
const P=[[1,-1,-1],[1,1,-1],[1,0,1],[-1,2,-1],[1,2,-1],[0,2,1]],I=[0,1,2,3,4,5],SWAP=[3,4,5,0,1,2],T=[0,1,2],B=[.25,.25,.5],Q=[0,0,0];
const S=(x,y,z)=>[x,0,0,0,0,y,0,0,0,0,z,0,0,0,0,1],ID=S(1,1,1);
const hit=(triangle,distance,position,vertices,barycentric)=>({triangle,distance,position,vertices,barycentric});
const rows=[];
function one(name,positions,indices,query,cutoff,matrix,expected){
  const q=new Vector3(...query),m=new Matrix4().fromArray(matrix);
  let nearest=null;
  for(let i=0;i<indices.length;i+=3){
    const vertices=indices.slice(i,i+3),[a,b,c]=vertices.map(j=>new Vector3(...positions[j]).applyMatrix4(m));
    const triangle=new Triangle(a,b,c),p=triangle.closestPointToPoint(q,new Vector3()),distance=p.distanceTo(q);
    assert(triangle.getArea()>0);const w=triangle.getBarycoord(p,new Vector3());assert(w);
    if(distance<=cutoff&&(nearest===null||distance<nearest.distance))nearest=hit(i/3,distance,p.toArray(),vertices,w.toArray());
  }
  assert.deepEqual(JSON.parse(JSON.stringify(nearest)),expected,name);
  rows.push({name,query,cutoff,nearest});
}
one("local",P,I,Q,1,ID,hit(0,1,[1,0,0],T,B));
one("local-below",P,I,Q,0.9999999403953552,ID,null);
one("world-nonuniform",P,I,Q,2,S(4,1,2),hit(1,2,[0,2,0],[3,4,5],B));
one("world-below",P,I,Q,1.9999998807907104,S(4,1,2),null);
one("world-tie",P,I,Q,2,S(2,1,1),hit(0,2,[2,0,0],T,B));
one("reordered-tie",P,SWAP,Q,2,S(2,1,1),hit(0,2,[0,2,0],[3,4,5],B));
one("reflected",P,I,[8,-3,1],2,[0,4,0,0,1,0,0,0,0,0,2,0,8,-3,1,1],hit(1,2,[10,-3,1],[3,4,5],B));
one("shear",[[0,0,0],[2,0,0],[0,2,0]],T,[1.5,.5,3],3,[1,0,0,0,2,1,0,0,0,0,1,0,0,0,0,1],hit(0,3,[1.5,.5,0],T,[.5,.25,.25]));
console.log(JSON.stringify({scope:"Official Three.js r188 Triangle.closestPointToPoint/getBarycoord with explicit represented matrix, caller-side inclusive cutoff and original occurrence tie; no degenerate/posed/renderer parity",revision:REVISION,coreSha256,triangleSha256,rows}));
