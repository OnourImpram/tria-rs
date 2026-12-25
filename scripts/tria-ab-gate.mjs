// Pure acceptance policy for a fixed Tria baseline/candidate experiment.
// A correct but slower candidate is still comparable. No timing threshold.
import {NotComparable,assertSamePicture} from './same-scene-gate.mjs';
const reject=(code,message,diagnostic)=>{throw new NotComparable(code,message,diagnostic);};
const variants=['baseline','candidate'];
export function balancedSlots(blocks){
  if(!Number.isSafeInteger(blocks)||blocks<2||blocks>20||blocks%2)
    throw Error('balanced ABBA/BAAB requires 2..20 even blocks');
  return Array.from({length:blocks},(_,block)=>
    (block%2?['candidate','baseline','baseline','candidate']:['baseline','candidate','candidate','baseline'])
    .map((variant,position)=>({block,position,variant}))).flat();
}
export function assertABDraws(variant,n,stats,evidence,deviceId){
  if(!variants.includes(variant)||!Number.isSafeInteger(n)||n<=0||!Number.isSafeInteger(deviceId)||deviceId<=0)throw Error('invalid A/B capture input');
  const sceneEntry=variant==='baseline'?'fs_main':'fs_unlit_opaque_untextured';
  const label=variant==='baseline'?'Tria PBR opaque cull':'Tria untextured opaque unlit cull';
  const common={topology:'triangle-list',samples:1,deviceId,first:0,firstInstance:0};
  const expected=[
    {method:'drawIndexed',count:36,instances:n,baseVertex:0,...common,vertexEntry:'vs_main',fragmentEntry:sceneEntry},
    {method:'draw',count:3,instances:1,...common,vertexEntry:'vs_fullscreen',fragmentEntry:'fs_main'},
  ];
  const exact=(row,ref,expectedLabel)=>row&&Object.keys(row).length===Object.keys(ref).length+1&&
    Object.entries(ref).every(([k,v])=>row[k]===v)&&(row.pipelineLabel===null||row.pipelineLabel===expectedLabel);
  if(stats?.instances!==n||stats?.triangles!==12*n||stats?.drawCalls!==1||stats?.shadowDrawCalls!==0||
    stats?.residentMeshes!==1||stats?.residentTextures!==0||evidence?.calls!==2||evidence?.unknown!==0||
    evidence?.counts?.length!==1||evidence.counts[0]!==1||evidence?.draws?.length!==2||
    !exact(evidence.draws[0],expected[0],label)||!exact(evidence.draws[1],expected[1],'Tria Post -> target'))
    reject('native_ab_draws','Actual authored geometry, specialized pipeline or output draw contract failed',{variant,stats,evidence,expected});
  return {sceneTriangles:12*n,outputTriangles:1,sceneDrawCalls:1,outputDrawCalls:1};
}
export function assertExactVariantPictures(hashes){
  assertSamePicture(hashes?.baseline,hashes?.candidate);
}
export function assertSampleRow(row,passes){
  if(!Number.isSafeInteger(passes)||passes<=0||!row?.stats)throw Error('invalid sample input');
  const keys=['submission','fenceWait','completion','devices'];
  if(keys.some(k=>!Array.isArray(row[k])||row[k].length!==passes))reject('sample_inventory','Missing per-pass timing or device observation',row);
  for(let i=0;i<passes;i++){
    const [s,f,c]=keys.slice(0,3).map(k=>row[k][i]);
    // Time between submit and fence start is intentionally retained in total,
    // but is not incorrectly attributed to either component.
    if(![s,f,c].every(Number.isFinite)||s<0||f<0||c<=0||c+1e-6<s+f||!row.devices[i])
      reject('invalid_samples','Invalid timing, fence accounting or device observation',{i,s,f,c});
  }
}
function median(sorted){const m=sorted.length>>1;return sorted.length%2?sorted[m]:(sorted[m-1]+sorted[m])/2;}
function describe(values){
  const sorted=[...values].sort((a,b)=>a-b),m=median(sorted);
  return {samples:sorted.length,medianMs:m,p95Ms:sorted[Math.ceil(.95*sorted.length)-1],minMs:sorted[0],maxMs:sorted.at(-1),
    madMs:median(sorted.map(v=>Math.abs(v-m)).sort((a,b)=>a-b))};
}
function summaries(slots){
  return Object.fromEntries(variants.map(variant=>{
    const rows=slots.filter(s=>s.variant===variant).map(s=>s.row);
    return [variant,Object.fromEntries(['submission','fenceWait','completion'].map(k=>[k,describe(rows.flatMap(r=>r[k]))]))];
  }));
}
export function pairedSummary(slots,passes){
  const schedule=balancedSlots(slots.length/4);
  for(let i=0;i<schedule.length;i++){
    if(Object.entries(schedule[i]).some(([k,v])=>slots[i]?.[k]!==v))reject('unbalanced_order','Actual execution order differs from balanced schedule',{i});
    assertSampleRow(slots[i].row,passes);
  }
  const result=summaries(slots),ratio=r=>r.baseline.completion.medianMs/r.candidate.completion.medianMs;
  return {...result,baselineOverCandidateCompletion:ratio(result),blocks:Array.from({length:slots.length/4},(_,block)=>{
    const r=summaries(slots.filter(s=>s.block===block));
    return {block,...r,baselineOverCandidateCompletion:ratio(r)};
  })};
}
