import assert from 'node:assert/strict';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
const { REVISION, Triangle, Vector3 }=await import(pathToFileURL(join(process.argv[2],'build','three.module.js')).href);
assert.equal(REVISION,'188');
const xy=[[0,0,0],[4,0,0],[0,4,0]];
const cases=[
 ['face',xy,[1,1,0],[1,1,0],[.5,.25,.25],0],
 ['edge',xy,[1,0,0],[1,0,0],[.75,.25,0],0],
 ['vertex',xy,[0,0,0],[0,0,0],[1,0,0],0],
 ['positive',xy,[1,1,.25],[1,1,0],[.5,.25,.25],.0625],
 ['outside-nearest',xy,[3,3,0],[2,2,0],[0,.5,.5],2],
 ['face-reverse',[xy[0],xy[2],xy[1]],[1,1,0],[1,1,0],[.5,.25,.25],0],
];
const v=a=>new Vector3(...a);
const outputs=[];
for(const [name,vertices,q,want,bary,d2] of cases){
 const tri=new Triangle(...vertices.map(v));
 const query=v(q),p=tri.closestPointToPoint(query,new Vector3());
 const weights=tri.getBarycoord(p,new Vector3());
 assert.ok(weights);
 const actual={name,point:p.toArray(),barycentric:weights.toArray(),distanceSquared:query.distanceToSquared(p)};
 assert.deepEqual(actual,{name,point:want,barycentric:bary,distanceSquared:d2});
 outputs.push(actual);
}
console.log(JSON.stringify({revision:REVISION,scope:'ordinary finite nondegenerate triangle projection references; no extreme exact certificate or API parity claim',outputs}));
