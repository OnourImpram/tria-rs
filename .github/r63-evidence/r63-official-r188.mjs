// Genuine pinned official r188 closest triangle point, ordinary nondegenerate scope only.
import {readFileSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const [modulePath,phase,logPath,receiptPath]=process.argv.slice(2);
if(!receiptPath||!['legacy','desired'].includes(phase))throw Error('official module, phase, actual log, receipt');
const THREE=await import(pathToFileURL(resolve(modulePath)));
if(THREE.REVISION!=='188')throw Error('official r188 only');
const xy=[[0,0,0],[4,0,0],[0,4,0]],slant=[[0,0,0],[4,0,0],[0,3,4]];
const cases=[
 ['face-positive',xy,[1,1,3],[1,1,0],[.5,.25,.25],9],['face-negative',xy,[1,1,-2],[1,1,0],[.5,.25,.25],4],
 ['edge-ab',xy,[2,-1,0],[2,0,0],[.5,.5,0],1],['edge-ac',xy,[-1,2,0],[0,2,0],[.5,0,.5],1],['edge-bc',xy,[3,3,0],[2,2,0],[0,.5,.5],2],
 ['vertex-a',xy,[-3,-4,0],[0,0,0],[1,0,0],25],['vertex-b',xy,[6,-1,0],[4,0,0],[0,1,0],5],['vertex-c',xy,[-1,6,0],[0,4,0],[0,0,1],5],
 ['zero-face',xy,[1,1,0],[1,1,0],[.5,.25,.25],0],['zero-edge',xy,[.5,0,0],[.5,0,0],[.875,.125,0],0],
 ['slant-face',slant,[1,-3.25,4],[1,.75,1],[.5,.25,.25],25],['slant-edge',slant,[2,-3,-4],[2,0,0],[.5,.5,0],25],
 ['slant-vertex',slant,[0,6,8],[0,3,4],[0,0,1],25],
];
const word=x=>{const b=new DataView(new ArrayBuffer(4));b.setFloat32(0,x+0);return b.getUint32(0).toString(16).padStart(8,'0');};
const words=x=>x.map(word).join(',');
const marker=phase==='legacy'?'REFERENCE':'RESULT';
const native=[...readFileSync(logPath,'utf8').matchAll(new RegExp('R63_SURFACE_'+marker+' case=([a-z-]+) point=([0-9a-f,]+) bary=([0-9a-f,]+) distance=([0-9a-f]+) triangle=(\\d+)','g'))];
if(native.length!==13||new Set(native.map(m=>m[1])).size!==13)throw Error('exact native case inventory');
const rows=[];
for(const [name,vertices,q,expected,bary,d2] of cases){
 const v=x=>new THREE.Vector3(...x);
 const tri=new THREE.Triangle(...vertices.map(v)),query=v(q);
 const point=tri.closestPointToPoint(query,new THREE.Vector3()),weights=tri.getBarycoord(point,new THREE.Vector3());
 if(!weights||words(point.toArray())!==words(expected)||words(weights.toArray())!==words(bary)||word(query.distanceTo(point))!==word(Math.sqrt(d2)))throw Error('official/analytic mismatch '+name);
 const row={case:name,point:words(point.toArray()),bary:words(weights.toArray()),distance:word(query.distanceTo(point)),triangle:0};
 const prior=native.find(m=>m[1]===name);
 if(!prior||prior[2]!==row.point||prior[3]!==row.bary||prior[4]!==row.distance||prior[5]!=='0')throw Error('native/reference mismatch '+name);
 rows.push(row);
}
writeFileSync(receiptPath,JSON.stringify({revision:THREE.REVISION,scope:'ordinary nondegenerate local triangle closest point and barycentric data only',cases:13,exact_common_words:91,rows},null,2)+'\n');
