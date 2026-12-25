// Independent static-vertex treatment; preserve prior scene, target, and sample gates.
import {NotComparable} from './same-scene-gate.mjs';
const reject=(code,message,diagnostic)=>{throw new NotComparable(code,message,diagnostic);};
const OUTPUTS=new Set(['rgba8unorm','bgra8unorm','rgba8unorm-srgb','bgra8unorm-srgb']);
const entries={
  baseline:['vs_main','fs_unlit_opaque_untextured','Tria untextured opaque unlit cull'],
  candidate:['vs_unlit_opaque_untextured_static','fs_unlit_opaque_untextured_static','Tria static untextured opaque unlit cull'],
};
export function assertStaticVertexDraws(variant,n,stats,evidence,device){
  if(!Object.hasOwn(entries,variant)||!Number.isSafeInteger(n)||n<=0||!Number.isSafeInteger(device?.deviceId)||device.deviceId<=0||!OUTPUTS.has(device.format))
    throw Error('invalid static-vertex A/B capture input');
  const [sceneVertexEntry,sceneEntry,sceneLabel]=entries[variant],sceneFormat=evidence?.draws?.[0]?.colorTargets?.[0];
  const postEntry=device.format.endsWith('-srgb')?'fs_post_linear_plain':'fs_post_linear_plain_encode';
  const common={topology:'triangle-list',samples:1,deviceId:device.deviceId,first:0,firstInstance:0};
  const expected=[
    {method:'drawIndexed',count:36,instances:n,baseVertex:0,...common,vertexEntry:sceneVertexEntry,fragmentEntry:sceneEntry,colorTargets:[sceneFormat]},
    {method:'draw',count:3,instances:1,...common,vertexEntry:'vs_fullscreen',fragmentEntry:postEntry,colorTargets:[device.format]},
  ];
  const exact=(row,ref,label)=>row&&Object.keys(row).length===Object.keys(ref).length+1&&Object.entries(ref).every(([k,v])=>
    k==='colorTargets'?Array.isArray(row[k])&&row[k].length===1&&row[k][0]===v[0]:row[k]===v)&&
    (row.pipelineLabel===null||row.pipelineLabel===label);
  if(stats?.instances!==n||stats?.triangles!==12*n||stats?.drawCalls!==1||stats?.shadowDrawCalls!==0||
    stats?.residentMeshes!==1||stats?.residentTextures!==0||evidence?.calls!==2||evidence?.unknown!==0||
    evidence?.counts?.length!==1||evidence.counts[0]!==1||evidence?.draws?.length!==2||
    !['rgba16float','rgba8unorm'].includes(sceneFormat)||
    !exact(evidence.draws[0],expected[0],sceneLabel)||!exact(evidence.draws[1],expected[1],'Tria Post plain linear -> target'))
    reject('native_static_vertex_draws','Actual scene static VS/FS treatment or unchanged plain post target/entry/draw contract failed',{variant,stats,evidence,expected});
  return {sceneVertexEntry,sceneEntry,postEntry,sceneFormat,outputFormat:device.format,
    sceneTriangles:12*n,outputTriangles:1,sceneDrawCalls:1,outputDrawCalls:1};
}
const commonKeys=['postEntry','sceneFormat','outputFormat','sceneTriangles','outputTriangles','sceneDrawCalls','outputDrawCalls'];
export function assertStaticVertexStable(a,b){
  if(!a||!b||[...commonKeys,'sceneVertexEntry','sceneEntry'].some(k=>a[k]!==b[k]))
    reject('static_vertex_changed','Native scene or post pipeline changed within a variant',{a,b});
}
export function assertStaticVertexPair(a,b){
  if(!a||!b||commonKeys.some(k=>a[k]!==b[k])||
    a.sceneVertexEntry!==entries.baseline[0]||a.sceneEntry!==entries.baseline[1]||
    b.sceneVertexEntry!==entries.candidate[0]||b.sceneEntry!==entries.candidate[1])
    reject('static_vertex_pair_mismatch','Intermediate/output format, unchanged post, or exact static scene treatment failed',{a,b});
}
// Compare complete actual Git delta (status+path) and exact old/new product
// pins. Any unrelated product, comparator, or example is an invalid causal arm.
export function assertStaticVertexSourceScope(rows,scope,hashFile){
  const invalid=detail=>reject('static_vertex_source_scope','Candidate is not the exact isolated static-vertex treatment',detail);
  const required=new Map(),optional=new Map();
  for(const p of scope.product)required.set(p.path,p.old===null?'A':'M');
  for(const p of scope.harness)required.set(p,'A');
  for(const p of [...scope.requiredGenerated,...scope.metadata])required.set(p,'M');
  for(const p of [...scope.optionalGenerated,...scope.optionalMetadata])optional.set(p,'M');
  const seen=new Map();
  for(const row of rows){
    const parts=row.split('\t'),[status,path]=parts;
    if(parts.length!==2||seen.has(path)||(required.get(path)??optional.get(path))!==status)invalid({unexpected:row});
    seen.set(path,status);
  }
  for(const [p,status] of required)if(seen.get(p)!==status)invalid({missing:p,status});
  for(const p of scope.product)if(hashFile('baseline',p.path)!==p.old||hashFile('candidate',p.path)!==p.new)
    invalid({wrongProduct:p.path});
  return {ownerCommit:scope.ownerCommit,ownerTree:scope.ownerTree,paths:rows.length};
}
