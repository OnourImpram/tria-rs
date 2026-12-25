// Independent optional-uniform treatment; preserve identical static scene, target, and sample gates.
import {NotComparable} from './same-scene-gate.mjs';
const reject=(code,message,diagnostic)=>{throw new NotComparable(code,message,diagnostic);};
const OUTPUTS=new Set(['rgba8unorm','bgra8unorm','rgba8unorm-srgb','bgra8unorm-srgb']);
const entries={
  baseline:['vs_unlit_opaque_untextured_static','fs_unlit_opaque_untextured_static','Tria static untextured opaque unlit cull'],
  candidate:['vs_unlit_opaque_untextured_static','fs_unlit_opaque_untextured_static','Tria static untextured opaque unlit cull'],
};
export function assertUnchangedStaticDraws(variant,n,stats,evidence,device){
  if(!Object.hasOwn(entries,variant)||!Number.isSafeInteger(n)||n<=0||!Number.isSafeInteger(device?.deviceId)||device.deviceId<=0||!OUTPUTS.has(device.format))
    throw Error('invalid optional-uniform A/B capture input');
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
    reject('native_optional_uniform_draws','Unchanged actual static scene and plain post target/entry/draw contract failed',{variant,stats,evidence,expected});
  return {sceneVertexEntry,sceneEntry,postEntry,sceneFormat,outputFormat:device.format,
    sceneTriangles:12*n,outputTriangles:1,sceneDrawCalls:1,outputDrawCalls:1};
}
const commonKeys=['postEntry','sceneFormat','outputFormat','sceneTriangles','outputTriangles','sceneDrawCalls','outputDrawCalls'];
export function assertUnchangedStaticStable(a,b){
  if(!a||!b||[...commonKeys,'sceneVertexEntry','sceneEntry'].some(k=>a[k]!==b[k]))
    reject('optional_uniform_changed','Native scene or post pipeline changed within a variant',{a,b});
}
export function assertUnchangedStaticPair(a,b){
  if(!a||!b||commonKeys.some(k=>a[k]!==b[k])||
    a.sceneVertexEntry!==entries.baseline[0]||a.sceneEntry!==entries.baseline[1]||
    b.sceneVertexEntry!==entries.candidate[0]||b.sceneEntry!==entries.candidate[1])
    reject('optional_uniform_pair_mismatch','Intermediate/output format, unchanged post, or unchanged exact static scene failed',{a,b});
}
// Compare complete actual Git delta (status+path) and exact old/new product
// pins. Any unrelated product, comparator, or example is an invalid causal arm.
export function assertOptionalUniformSourceScope(rows,scope,hashFile){
  const invalid=detail=>reject('optional_uniform_source_scope','Candidate is not the exact isolated optional-uniform treatment',detail);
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
  return {ownerPatchSha256:scope.ownerPatchSha256,ownerSourceBase:scope.ownerSourceBase,paths:rows.length};
}

// Run only in an untimed capture, on the exact configured native canvas queue.
// Self-contained for Playwright serialization. No additional draw/device/queue command.
export function installOptionalUniformTrace(scope=globalThis){
  const canvas=scope.document?.getElementById('gpu');
  const context=canvas?.getContext('webgpu'),config=context?.getConfiguration?.(),device=config?.device;
  if(!(context instanceof scope.GPUCanvasContext)||!(device instanceof scope.GPUDevice)||
     !(device.queue instanceof scope.GPUQueue)||context.canvas!==canvas||scope.r48EndOptionalUniformTrace)
    throw Error('actual configured native WebGPU canvas/queue required');
  const queue=device.queue,proto=scope.GPUQueue.prototype,events=[],errors=[],restores=[];
  const captureLabels=new Set(['Tria GlobalsV5','Tria CsmUniformV5','Tria IblUniformV5',
    'Tria CustomFrameUniformV5','Tria SplatViewportV5','Tria ParticleCamera plain',
    'Tria ParticleCamera textured','Tria SsaoUniformV4']);
  const check=(p,m)=>{if(!p)throw Error(m);};
  const descEqual=(a,b)=>!!a&&a.value===b.value&&a.writable===b.writable&&
    a.enumerable===b.enumerable&&a.configurable===b.configurable;
  function hook(key,observation){
    const original=Object.getOwnPropertyDescriptor(proto,key);
    check(typeof original?.value==='function','native queue method unavailable:'+key);
    const wrapper=function(...args){
      let row;
      if(this===queue){try{row=observation(args)}catch(e){errors.push(String(e?.message??e));}}
      const result=Reflect.apply(original.value,this,args);
      if(row)events.push(row); // only after the actual native call succeeds
      return result;
    };
    Object.defineProperty(proto,key,{...original,value:wrapper});
    restores.push({key,original,wrapper});
  }
  function restore(){
    let ok=true;
    for(const rec of restores.slice().reverse()){
      try{
        if(Object.getOwnPropertyDescriptor(proto,rec.key)?.value!==rec.wrapper){ok=false;continue;}
        Object.defineProperty(proto,rec.key,rec.original);
        ok=descEqual(Object.getOwnPropertyDescriptor(proto,rec.key),rec.original)&&ok;
      }catch{ok=false;}
    }
    return ok;
  }
  try{
    hook('writeBuffer',args=>{
      const [buffer,offset,source,dataOffset,bytes]=args;
      // Exact pinned wgpu24.0.5 WebGPU backend marshals an owned ArrayBuffer,
      // explicitly with dataOffset=0 and size=data.length (no inferred units).
      check(args.length===5&&buffer instanceof scope.GPUBuffer&&
        source instanceof scope.ArrayBuffer&&Number.isSafeInteger(offset)&&offset>=0&&offset%4===0&&
        dataOffset===0&&Number.isSafeInteger(bytes)&&bytes>0&&bytes%4===0&&
        bytes===source.byteLength&&offset+bytes<=buffer.size&&
        (buffer.usage&scope.GPUBufferUsage.COPY_DST)!==0,'unexpected actual native writeBuffer tuple');
      const label=buffer.label;
      check(typeof label==='string','actual buffer label unavailable');
      const row={kind:'write',label,bufferSize:buffer.size,usage:buffer.usage,offset,dataOffset,
        sourceBytes:source.byteLength,bytes};
      if(captureLabels.has(label))row.data=Array.from(new scope.Uint8Array(source));
      return row;
    });
    hook('submit',args=>{
      check(args.length===1&&Array.isArray(args[0])&&args[0].length===1&&
        args[0][0] instanceof scope.GPUCommandBuffer,'unexpected actual native submitted command sequence');
      return {kind:'submit',commands:args[0].length};
    });
  }catch(e){restore();throw e;}
  scope.r48EndOptionalUniformTrace=()=>{
    let same=false,restored=false;
    try{
      same=canvas.getContext('webgpu')===context&&context.getConfiguration()?.device===device&&
        context.getConfiguration()?.format===config.format&&device.queue===queue;
    }finally{
      restored=restore();
      delete scope.r48EndOptionalUniformTrace;
    }
    return {actualNativeContext:true,sameConfiguredDevice:same,restored,events,errors};
  };
  return true;
}
const OPTIONAL=Object.freeze([
  ['Tria CustomFrameUniformV5',112],['Tria SplatViewportV5',16],
  ['Tria ParticleCamera plain',96],['Tria ParticleCamera textured',96],
  ['Tria SsaoUniformV4',160],
]);
const REQUIRED=Object.freeze([['Tria GlobalsV5',272],['Tria CsmUniformV5',1600],['Tria IblUniformV5',192]]);
const equalJson=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
export function assertOptionalUniformTrace(variant,trace){
  const fail=(message,diagnostic)=>reject('optional_uniform_trace',message,diagnostic);
  if(!['baseline','candidate'].includes(variant)||trace?.actualNativeContext!==true||
      trace.sameConfiguredDevice!==true||trace.restored!==true||
      !Array.isArray(trace.errors)||trace.errors.length!==0||!Array.isArray(trace.events))
    fail('Actual configured queue observation/restoration failed',trace);
  const wanted=new Map([...OPTIONAL,...REQUIRED]),optionalSet=new Set(OPTIONAL.map(([k])=>k));
  const writes=trace.events.slice(0,-1),last=trace.events.at(-1);
  if(!equalJson(last,{kind:'submit',commands:1})||writes.length<3||!writes.every(x=>x.kind==='write'))
    fail('Exactly one actual native submit after all observed writes is required',trace);
  for(const w of writes){
    const keys=['kind','label','bufferSize','usage','offset','dataOffset','sourceBytes','bytes',...(wanted.has(w.label)?['data']:[])];
    if(Object.keys(w).length!==keys.length||keys.some(k=>!Object.hasOwn(w,k))||typeof w.label!=='string'||
      !Number.isSafeInteger(w.bufferSize)||!Number.isSafeInteger(w.usage)||(w.usage&8)===0||
      !Number.isSafeInteger(w.offset)||w.offset<0||w.offset%4!==0||
      w.dataOffset!==0||!Number.isSafeInteger(w.bytes)||w.bytes<=0||w.bytes%4!==0||
      w.sourceBytes!==w.bytes||w.offset+w.bytes>w.bufferSize)
      fail('Malformed actual native upload tuple',w);
    if(wanted.has(w.label)&&
      (w.bufferSize!==wanted.get(w.label)||w.bytes!==wanted.get(w.label)||w.offset!==0||w.usage!==72||
       !Array.isArray(w.data)||w.data.length!==w.bytes||w.data.some(x=>!Number.isInteger(x)||x<0||x>255)))
      fail('Exact native labeled uniform allocation/payload differs',w);
  }
  const optional=writes.filter(w=>optionalSet.has(w.label)),required=writes.filter(w=>REQUIRED.some(([k])=>k===w.label));
  if(!equalJson(required.map(w=>w.label),REQUIRED.map(([k])=>k))||
     !equalJson(optional.map(w=>[w.label,w.bytes]),variant==='baseline'?OPTIONAL:[]))
    fail('Missing/duplicate/extra actual optional or essential uniform writes',{variant,optional,required});
  const globals=required[0].data,dv=a=>new DataView(Uint8Array.from(a).buffer),
    gf=dv(globals),eye=[128,132,136,140].map(k=>gf.getFloat32(k,true));
  if(!equalJson(eye,[0,0,3,0])||gf.getFloat32(248,true)!==800||gf.getFloat32(252,true)!==600)
    fail('Actual global camera, clock or viewport changed',required[0]);
  if(variant==='baseline'){
    const [c,s,p,t,a]=optional.map(x=>dv(x.data)),f=(d,o)=>d.getFloat32(o,true);
    if(!equalJson([64,68,72,76].map(o=>f(c,o)),[0,0,3,0])||
       !equalJson([f(s,0),f(s,4)],[800,600])||
       p.getUint32(76,true)!==0||t.getUint32(76,true)!==1||
       !equalJson([f(a,128),f(a,144),f(a,148)],[.5,800,600])||
       ![optional[0],optional[2],optional[3],optional[4]].every(w=>equalJson(w.data.slice(0,64),globals.slice(0,64))))
      fail('Actual optional payload camera/viewport/type/clock does not match authored plain frame',optional);
  }
  return {optionalCalls:optional.length,optionalBytes:optional.reduce((sum,x)=>sum+x.bytes,0),
    nativeWriteCalls:writes.length,nativeWriteBytes:writes.reduce((sum,x)=>sum+x.bytes,0),
    otherWrites:writes.filter(w=>!optionalSet.has(w.label))};
}
export function assertOptionalUniformStable(a,b){
  if(!equalJson(a,b))reject('optional_uniform_changed','Untimed native write witness changed within a fixed arm',{a,b});
}
export function assertOptionalUniformPair(a,b){
  if(a?.optionalCalls!==5||a.optionalBytes!==480||b?.optionalCalls!==0||b.optionalBytes!==0||
     a.nativeWriteCalls-b.nativeWriteCalls!==5||a.nativeWriteBytes-b.nativeWriteBytes!==480||
     !equalJson(a.otherWrites,b.otherWrites))
    reject('optional_uniform_pair','Only the five optional uploads may differ; all other native write metadata and essential payloads must match',{a,b});
}
