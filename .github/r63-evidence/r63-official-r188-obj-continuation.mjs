// Independent actual r188 OBJLoader comparison on self-authored fixture bytes.
// Run only from the approved hosted evidence helper after exact archive pin.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const root=resolve(process.argv[2] ?? '');
const sha=b=>createHash('sha256').update(b).digest('hex');
const pins={
  'package.json':'6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196',
  'build/three.module.js':'39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d',
  'build/three.core.js':'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7',
  'examples/jsm/loaders/OBJLoader.js':'355484026ac163fdeceececaa943b0473a2e169444015cd2209cc7d27b5b894d'
};
for(const [file,digest] of Object.entries(pins)) assert.equal(sha(readFileSync(resolve(root,file))),digest);
assert.equal(JSON.parse(readFileSync(resolve(root,'package.json'),'utf8')).version,'0.188.0');
const {OBJLoader}=await import(pathToFileURL(resolve(root,'examples/jsm/loaders/OBJLoader.js')).href);
const h="o shape\nv -0.75 -0.5 0.25 1 0 0\nv -0.25 -0.5 0.25 0 1 0\nv -0.25 0.5 0.25 0 0 1\nv -0.75 0.5 0.25 1 1 1\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\n";
const a=[-.75,-.5,.25], b=[-.25,-.5,.25], c=[-.25,.5,.25], d=[-.75,.5,.25];
const cases=[
  {name:'face',plain:'f 1/1/1 2/2/1 3/3/1\n',joined:'f 1/1/1 2/2/1 \\\n 3/3/1\n',type:'Mesh',positions:[a,b,c].flat(),uv:[0,1,1,1,1,0]},
  {name:'line',plain:'l -4/-4 -3/-3 -2/-2\n',joined:'l -4/-4 \\\n -3/-3 \\\n -2/-2\n',type:'LineSegments',positions:[a,b,b,c].flat()},
  {name:'point',plain:'p -3 -1 -3\n',joined:'p -3 \\\n -1 -3\n',type:'Points',positions:[b,d,b].flat()},
];
function inspect(source,q){
  const group=new OBJLoader().parse(source);
  assert.equal(group.children.length,1);
  const child=group.children[0];
  assert.equal(child.type,q.type);
  const positions=Array.from(child.geometry.getAttribute('position').array);
  assert.deepEqual(positions,q.positions);
  let uv=null;
  if(q.uv){
    uv=Array.from(child.geometry.getAttribute('uv').array).map((v,i)=>i%2===1?1-v:v);
    assert.deepEqual(uv,q.uv);
  }
  return {type:child.type,positionOccurrences:positions,triangleUvTopLeft:uv};
}
const rows=[];
for(const q of cases){
  const x=h+q.plain, y=h+q.joined, z=y.replaceAll('\n','\r\n');
  const plain=inspect(x,q), lf=inspect(y,q), crlf=inspect(z,q);
  assert.deepEqual(plain,lf);assert.deepEqual(lf,crlf);
  rows.push({name:q.name,plainSha256:sha(x),lfSha256:sha(y),crlfSha256:sha(z),plain,lf,crlf});
}
const face=cases[0], numeric= h.replace('v -0.75 -0.5 0.25 1 0 0\n','v -0.\\\n75 -0.5 0.25 1 0 0\n') + face.plain;
const numericResult=inspect(numeric,face);
const mtl=h+'mtllib folder/long\\\nname.mtl\n'+face.plain;
assert.deepEqual(new OBJLoader().parse(mtl).materialLibraries,['folder/longname.mtl']);
const report={classification:'official_r188_scoped_reference_exact',package:'three@0.188.0',sourcePins:pins,rows,numeric:{sha256:sha(numeric),result:numericResult},materialLibraries:['folder/longname.mtl'],limitations:'Ordered position occurrences and converted triangle UV only; not line UV, materials, full renderer, or broad format parity.'};
console.log(JSON.stringify(report,null,2));
