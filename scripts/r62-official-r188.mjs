// Genuine official r188 indexed BufferGeometryUtils.mergeGeometries reference.
// Exact common data streams only: native names, empty targets, raw topology, budgets and skin policy are not claimed.
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [modulePath,utilsPath,logPath,receiptPath]=process.argv.slice(2);
if(!receiptPath)throw Error('three.module.js, BufferGeometryUtils.js, actual native log, receipt');
const THREE=await import(pathToFileURL(resolve(modulePath)));
const {mergeGeometries}=await import(pathToFileURL(resolve(utilsPath)));
if(THREE.REVISION!=='188')throw Error('genuine official r188 required');
const word=x=>{const b=new DataView(new ArrayBuffer(4));b.setFloat32(0,x);return b.getUint32(0).toString(16).padStart(8,'0');};
const indexWord=x=>x.toString(16).padStart(8,'0');
const make=right=>{
 const p=right?[[.25,-.25,.25],[.75,-.25,.25],[.25,.25,.25]]:[[-.75,-.25,.25],[-.25,-.25,.25],[-.75,.25,.25],[-.875,.75,.5]];
 const n=p.length,arr=Array.from({length:n},(_,i)=>i);
 const attr=(rows,size)=>new THREE.BufferAttribute(Float32Array.from(rows.flat()),size);
 const g=new THREE.BufferGeometry();
 const attrs={
  position:[p,3],normal:[arr.map(()=>[0,0,1]),3],
  uv:[arr.map(i=>[i/8,right?.75:-0]),2],
  tangent:[arr.map(()=>[1,-0,0,right?-1:1]),4],
  uv1:[arr.map(i=>[i/16,.5]),2],source_uv0:[arr.map(i=>[.25,i/8]),2],
  color:[arr.map(i=>[right?.5:.25,i/8,.75,right?.5:1]),4],
 };
 for(const [k,[rows,size]] of Object.entries(attrs))g.setAttribute(k,attr(rows,size));
 g.setIndex(right?[2,0,1]:[0,1,2]);g.morphTargetsRelative=true;
 g.morphAttributes.position=[attr(arr.map(()=>[right?-.125:.125,0,0]),3),attr(arr.map(i=>[0,i%2*.0625,right?.0625:.125]),3)];
 g.morphAttributes.normal=[attr(arr.map(()=>right?[0,-.125,0]:[.125,0,0]),3)];
 g.morphAttributes.tangent=[attr(arr.map(()=>[0,right?-.125:.125,0]),3)];
 return g;
};
const streams=g=>{
 const rows={};
 for(const [name,a] of Object.entries(g.attributes))rows[name]=Array.from(a.array,word);
 rows.index=Array.from(g.index.array,indexWord);
 for(const [name,attrs] of Object.entries(g.morphAttributes))for(let i=0;i<attrs.length;i++)rows['morph'+i+'.'+name]=Array.from(attrs[i].array,word);
 return rows;
};
const left=make(false),right=make(true);
const prior=[JSON.stringify(streams(left)),JSON.stringify(streams(right))];
const merged=mergeGeometries([left,right],false);
if(!merged||merged.morphTargetsRelative!==true)throw Error('official compatible merge rejected');
if(prior[0]!==JSON.stringify(streams(left))||prior[1]!==JSON.stringify(streams(right)))throw Error('official inputs changed');
const native=readFileSync(logPath,'utf8');
const actual=[...native.matchAll(/R62_MERGE_STREAM name=([a-zA-Z0-9_.]+) words=([0-9a-f,]+)/g)];
const expected=streams(merged);
if(actual.length!==12||new Set(actual.map(x=>x[1])).size!==12||Object.keys(expected).length!==12)throw Error('exact native/common stream inventory');
for(const [,key,words] of actual){
 if(!expected[key]||expected[key].join(',')!==words)throw Error('native/common mismatch '+key);
}
const total=Object.values(expected).reduce((n,x)=>n+x.length,0);
if(total!==230||expected.index.join(',')!=='00000000,00000001,00000002,00000006,00000004,00000005')throw Error('unexpected merge count or index order');
writeFileSync(receiptPath,JSON.stringify({revision:THREE.REVISION,scope:'official indexed common base attributes and relative morph array concatenation only',streams:expected,exactStreams:12,exactWords:total,sourceUnchanged:true},null,2)+'\n');
