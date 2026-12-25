// Pure post-only A/B acceptance: same already-specialized R44 scene pipeline,
// same two draws, actual native target descriptor determines output encoding.
import {NotComparable} from './same-scene-gate.mjs';
const reject=(code,message,diagnostic)=>{throw new NotComparable(code,message,diagnostic);};
const OUTPUTS=new Set(['rgba8unorm','bgra8unorm','rgba8unorm-srgb','bgra8unorm-srgb']);
export function assertPostABDraws(variant,n,stats,evidence,device){
  if(!['baseline','candidate'].includes(variant)||!Number.isSafeInteger(n)||n<=0||!Number.isSafeInteger(device?.deviceId)||device.deviceId<=0||!OUTPUTS.has(device.format))
    throw Error('invalid post-only A/B capture input');
  const sceneFormat=evidence?.draws?.[0]?.colorTargets?.[0];
  const postEntry=variant==='baseline'?'fs_main':(device.format.endsWith('-srgb')?'fs_post_linear_plain':'fs_post_linear_plain_encode');
  const postLabel=variant==='baseline'?'Tria Post -> target':'Tria Post plain linear -> target';
  const common={topology:'triangle-list',samples:1,deviceId:device.deviceId,first:0,firstInstance:0};
  const expected=[
    {method:'drawIndexed',count:36,instances:n,baseVertex:0,...common,vertexEntry:'vs_main',fragmentEntry:'fs_unlit_opaque_untextured',colorTargets:[sceneFormat]},
    {method:'draw',count:3,instances:1,...common,vertexEntry:'vs_fullscreen',fragmentEntry:postEntry,colorTargets:[device.format]},
  ];
  const exact=(row,ref,label)=>row&&Object.keys(row).length===Object.keys(ref).length+1&&Object.entries(ref).every(([k,v])=>
    k==='colorTargets'?Array.isArray(row[k])&&row[k].length===1&&row[k][0]===v[0]:row[k]===v)&&
    (row.pipelineLabel===null||row.pipelineLabel===label);
  if(stats?.instances!==n||stats?.triangles!==12*n||stats?.drawCalls!==1||stats?.shadowDrawCalls!==0||
    stats?.residentMeshes!==1||stats?.residentTextures!==0||evidence?.calls!==2||evidence?.unknown!==0||
    evidence?.counts?.length!==1||evidence.counts[0]!==1||evidence?.draws?.length!==2||
    !['rgba16float','rgba8unorm'].includes(sceneFormat)||
    !exact(evidence.draws[0],expected[0],'Tria untextured opaque unlit cull')||!exact(evidence.draws[1],expected[1],postLabel))
    reject('native_post_ab_draws','Actual unchanged R44 scene, specialized post target/entry or draw contract failed',{variant,stats,evidence,expected});
  return {sceneEntry:'fs_unlit_opaque_untextured',postEntry,sceneFormat,outputFormat:device.format,
    sceneTriangles:12*n,outputTriangles:1,sceneDrawCalls:1,outputDrawCalls:1};
}
export function assertPostTargetPair(a,b){
  if(!a||!b||a.sceneFormat!==b.sceneFormat||a.outputFormat!==b.outputFormat||a.sceneEntry!==b.sceneEntry)
    reject('post_target_mismatch','Intermediate or output format/scene pipeline changed between variants',{a,b});
}
