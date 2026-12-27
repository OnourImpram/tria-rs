// Exact pinned r188 ShapeUtils comparison; validity is independently checked.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {dirname,join} from 'node:path';
const [modulePath,oraclePath,outPath]=process.argv.slice(2);
const sha=b=>createHash('sha256').update(b).digest('hex');
const raw=readFileSync(oraclePath);
const oracle=JSON.parse(raw);
const source=readFileSync(modulePath);
const core=readFileSync(join(dirname(modulePath),'three.core.js'));
const THREE=await import(pathToFileURL(modulePath));
if(THREE.REVISION!=='188'||sha(source)!=='39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d'||sha(core)!=='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7')throw Error('official source pin');
const value=word=>Buffer.from(word,'hex').readFloatBE(0);
const points=words=>Array.from({length:words.length/2},(_,i)=>[value(words[2*i]),value(words[2*i+1])]);
const area=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
const bits=n=>{const b=Buffer.alloc(8);b.writeDoubleBE(n);return b.toString('hex');};
const cases=[];
function run(name,c,valid){
 const outer=points(c.outer),holes=c.holes.map(points),p=outer.concat(...holes);
 const vectors=r=>r.map(x=>new THREE.Vector2(...x));
 const indices=THREE.ShapeUtils.triangulateShape(vectors(outer),holes.map(vectors));
 const areas=indices.map(tri=>area(...tri.map(i=>p[i])));
 const signed=areas.reduce((a,b)=>a+b,0);
 if(areas.some(a=>!(a>0))||valid&&(bits(signed)!==c.area2Bits||indices.length!==c.triangles))throw Error('official indexed valid area '+name);
 // The invalid case is descriptive, not a supported validity contract.
 if(!valid&&(bits(signed)!==bits(21)||bits(signed)===c.area2Bits))throw Error('exact observed official invalid counterexample '+name);
 cases.push({case:name,validInput:valid,indices,triangleArea2Bits:areas.map(bits),sumArea2Bits:bits(signed),inputWindingArea2Bits:c.area2Bits});
}
for(const [name,c] of Object.entries(oracle.prior))run(name,c,true);
for(const name of ['cross-base','cross-reversed'])run(name,oracle.desired[name],false);
writeFileSync(outPath,JSON.stringify({revision:THREE.REVISION,moduleSHA256:sha(source),coreSHA256:sha(core),oracleSHA256:sha(raw),validCases:7,invalidObservedCases:2,cases},null,2)+'\n');
console.log('Actual Three.js r188 seven valid area controls; two invalid input observations (not supported validity claims)');
