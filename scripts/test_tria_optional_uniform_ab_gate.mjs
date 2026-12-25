import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {assertUnchangedStaticDraws,assertUnchangedStaticStable,assertUnchangedStaticPair,
  assertOptionalUniformSourceScope,installOptionalUniformTrace,assertOptionalUniformTrace,assertOptionalUniformStable,assertOptionalUniformPair}
  from './tria-optional-uniform-ab-gate.mjs';
const stats=n=>({instances:n,triangles:12*n,drawCalls:1,shadowDrawCalls:0,residentMeshes:1,residentTextures:0});
const d=format=>({deviceId:7,format});
function drawTrace(n=256,format='rgba8unorm',sceneFormat='rgba16float'){
 const c={topology:'triangle-list',samples:1,deviceId:7,first:0,firstInstance:0};
 return {calls:2,counts:[1],unknown:0,draws:[
   {method:'drawIndexed',count:36,instances:n,baseVertex:0,...c,vertexEntry:'vs_unlit_opaque_untextured_static',fragmentEntry:'fs_unlit_opaque_untextured_static',pipelineLabel:'Tria static untextured opaque unlit cull',colorTargets:[sceneFormat]},
   {method:'draw',count:3,instances:1,...c,vertexEntry:'vs_fullscreen',fragmentEntry:format.endsWith('-srgb')?'fs_post_linear_plain':'fs_post_linear_plain_encode',pipelineLabel:'Tria Post plain linear -> target',colorTargets:[format]}
 ]};
}
test('both variants must use the same actual static scene VS/FS and plain post entries, targets and draw accounting',()=>{
 for(const n of [256,1024])for(const scene of ['rgba16float','rgba8unorm'])for(const format of ['rgba8unorm','bgra8unorm','rgba8unorm-srgb','bgra8unorm-srgb']){
  const a=assertUnchangedStaticDraws('baseline',n,stats(n),drawTrace(n,format,scene),d(format));
  const b=assertUnchangedStaticDraws('candidate',n,stats(n),drawTrace(n,format,scene),d(format));
  assert.equal(a.sceneVertexEntry,'vs_unlit_opaque_untextured_static');assert.equal(a.sceneEntry,'fs_unlit_opaque_untextured_static');
  assert.deepEqual(a,b);assert.doesNotThrow(()=>assertUnchangedStaticPair(a,b));assert.doesNotThrow(()=>assertUnchangedStaticStable(a,b));
 }
 for(const change of [
  e=>e.draws[0].vertexEntry='vs_main',e=>e.draws[0].fragmentEntry='fs_unlit_opaque_untextured',
  e=>e.draws[0].vertexEntry=null,e=>e.draws[0].fragmentEntry='fs_main',
  e=>e.draws[0].pipelineLabel='Tria untextured opaque unlit cull',
  e=>e.draws[1].fragmentEntry='fs_main',e=>e.draws[1].fragmentEntry='fs_post_linear_plain',
  e=>e.draws[1].vertexEntry='vs_main',e=>e.draws[1].pipelineLabel='Tria Post -> target',
  e=>e.draws[0].colorTargets=['r32float'],e=>e.draws[1].colorTargets=['rgba8unorm-srgb'],
  e=>e.draws[1].colorTargets=['rgba8unorm','rgba8unorm'],e=>delete e.draws[1].colorTargets,
  e=>e.draws[0].count=35,e=>e.draws[0].instances=255,e=>e.draws[1].count=4,e=>e.draws[1].deviceId=6,
  e=>e.draws[0].samples=4,e=>e.counts=[1,4],e=>e.draws.push(e.draws[1]),e=>e.calls=3,e=>e.unknown=1,
 ])for(const arm of ['baseline','candidate']){const x=drawTrace();change(x);assert.throws(()=>assertUnchangedStaticDraws(arm,256,stats(256),x,d('rgba8unorm')))}
 assert.throws(()=>assertUnchangedStaticDraws('candidate',256,{...stats(256),drawCalls:2},drawTrace(),d('rgba8unorm')));
 const a=assertUnchangedStaticDraws('baseline',256,stats(256),drawTrace(),d('rgba8unorm'));
 const b=assertUnchangedStaticDraws('candidate',256,stats(256),drawTrace(256,'rgba8unorm','rgba8unorm'),d('rgba8unorm'));
 assert.throws(()=>assertUnchangedStaticPair(a,b));
 for(const k of ['postEntry','outputFormat','sceneTriangles','outputDrawCalls','sceneVertexEntry','sceneEntry'])assert.throws(()=>assertUnchangedStaticPair(a,{...a,[k]:null}));
});
function uniform(label,size,fields=[]){
 const a=new Uint8Array(size),v=new DataView(a.buffer);
 for(const [offset,x,type]of fields)type==='u'?v.setUint32(offset,x,true):v.setFloat32(offset,x,true);
 return {kind:'write',label,bufferSize:size,usage:72,offset:0,dataOffset:0,sourceBytes:size,bytes:size,data:[...a]};
}
function queueTrace(arm){
 const essential=[uniform('Tria GlobalsV5',272,[[136,3],[248,800],[252,600]]),uniform('Tria CsmUniformV5',1600),uniform('Tria IblUniformV5',192)];
 const optional=[uniform('Tria CustomFrameUniformV5',112,[[72,3]]),uniform('Tria SplatViewportV5',16,[[0,800],[4,600]]),
  uniform('Tria ParticleCamera plain',96),uniform('Tria ParticleCamera textured',96,[[76,1,'u']]),uniform('Tria SsaoUniformV4',160,[[128,.5],[144,800],[148,600]])];
 return {actualNativeContext:true,sameConfiguredDevice:true,restored:true,errors:[],events:[{kind:'write',label:'Tria materials',bufferSize:960,usage:136,offset:0,dataOffset:0,sourceBytes:960,bytes:960},
   ...essential,...(arm==='baseline'?optional:[]),{kind:'submit',commands:1}]};
}
test('exact five actual optional tuples/480 bytes versus none, all essential and other native writes unchanged',()=>{
 const a=assertOptionalUniformTrace('baseline',queueTrace('baseline')),b=assertOptionalUniformTrace('candidate',queueTrace('candidate'));
 assert.equal(a.optionalCalls,5);assert.equal(a.optionalBytes,480);assert.equal(b.optionalCalls,0);
 assert.doesNotThrow(()=>assertOptionalUniformStable(a,structuredClone(a)));assert.doesNotThrow(()=>assertOptionalUniformPair(a,b));
 assert.throws(()=>assertOptionalUniformPair(b,a));
 const other=queueTrace('candidate');other.events[0].label='changed material buffer';
 assert.throws(()=>assertOptionalUniformPair(a,assertOptionalUniformTrace('candidate',other)));
 assert.throws(()=>assertOptionalUniformStable(a,{...a,optionalBytes:479}));
});
test('reject wrong queue/device/restoration/extra submit, missing or duplicate labels, stale current payload and malformed actual write arguments',()=>{
 for(const change of [
  x=>x.actualNativeContext=false,x=>x.sameConfiguredDevice=false,x=>x.restored=false,x=>x.errors.push('native observer failed'),
  x=>x.events.pop(),x=>x.events.unshift({kind:'submit',commands:1}),x=>x.events.at(-1).commands=2,
  x=>x.events.splice(3,1),x=>x.events.splice(4,1),x=>x.events.splice(4,0,x.events[4]),
  x=>x.events[4].label='unknown',x=>x.events[4].bufferSize=116,x=>x.events[4].offset=4,x=>x.events[4].bytes=108,
  x=>x.events[4].usage=8,x=>x.events[4].dataOffset=4,x=>x.events[4].sourceBytes=113,
  x=>x.events[4].data[76]=1,x=>x.events[5].data[0]=1,x=>x.events[7].data[76]=0,
  x=>x.events[8].data[144]=1,x=>x.events[4].data[0]=256,x=>x.events[6].data[0]=1,
  x=>x.events[4].data.push(0),x=>x.events[0].data=[0],x=>x.events[1].data[136]=1,
 ]){const t=queueTrace('baseline');change(t);assert.throws(()=>assertOptionalUniformTrace('baseline',t),String(change))}
 assert.throws(()=>assertOptionalUniformTrace('candidate',queueTrace('baseline')));
 assert.throws(()=>assertOptionalUniformTrace('baseline',queueTrace('candidate')));
});
test('pure fake prototype control: delegates once, scopes only configured queue, records only after real call, restores exact descriptors, rejects changed context',()=>{
 class BufferLike{constructor(){this.label='Tria CustomFrameUniformV5';this.size=112;this.usage=72}}
 class Command{}
 const calls=[];
 class Queue{writeBuffer(...args){calls.push([this,'write',args]);return 'native write'}submit(...args){calls.push([this,'submit',args]);return 'native submit'}}
 class Device{constructor(){this.queue=new Queue()}}
 class Context{constructor(canvas,device){this.canvas=canvas;this.device=device}getConfiguration(){return {device:this.device,format:'rgba8unorm'}}}
 const canvas={getContext(){return context}},device=new Device(),context=new Context(canvas,device),scope={document:{getElementById(){return canvas}},
   GPUCanvasContext:Context,GPUDevice:Device,GPUQueue:Queue,GPUBuffer:BufferLike,GPUCommandBuffer:Command,GPUBufferUsage:{COPY_DST:8},ArrayBuffer,Uint8Array};
 const q=device.queue,foreign=new Queue(),buffer=new BufferLike(),body=new ArrayBuffer(112);
 const wd=Object.getOwnPropertyDescriptor(Queue.prototype,'writeBuffer'),sd=Object.getOwnPropertyDescriptor(Queue.prototype,'submit');
 assert.equal(installOptionalUniformTrace(scope),true);
 assert.equal(q.writeBuffer(buffer,0,body,0,112),'native write');
 assert.equal(foreign.writeBuffer(buffer,0,body,0,112),'native write');
 assert.equal(q.submit([new Command()]),'native submit');
 assert.equal(calls.length,3);
 const result=scope.r48EndOptionalUniformTrace();assert.equal(result.events.length,2);assert.equal(result.errors.length,0);
 assert.equal(result.actualNativeContext,result.restored);assert.equal(result.sameConfiguredDevice,true);
 assert.deepEqual(Object.getOwnPropertyDescriptor(Queue.prototype,'writeBuffer'),wd);assert.deepEqual(Object.getOwnPropertyDescriptor(Queue.prototype,'submit'),sd);
 assert.equal(scope.r48EndOptionalUniformTrace,undefined);
 installOptionalUniformTrace(scope);q.writeBuffer(buffer,4,body,0,112);const failed=scope.r48EndOptionalUniformTrace();
 assert.equal(failed.events.length,0);assert.equal(failed.errors.length,1);assert.equal(calls.length,4);assert.equal(failed.restored,true);
 installOptionalUniformTrace(scope);context.device=new Device();assert.equal(scope.r48EndOptionalUniformTrace().sameConfiguredDevice,false);
 assert.deepEqual(Object.getOwnPropertyDescriptor(Queue.prototype,'writeBuffer'),wd);
});
test('causal source scope pins exactly three owner paths and rejects unrelated, missing, duplicate, wrong-content or mode changes',()=>{
 const raw=readFileSync(new URL('./tria-optional-uniform-ab-scope.json',import.meta.url));
 assert.equal(createHash('sha256').update(raw).digest('hex'),'395170c7089a58233cf47aa0956f6b00bb6c19b68c855672edd8da065905333a');
 const scope=JSON.parse(raw),hash=(v,p)=>{const x=scope.product.find(x=>x.path===p);return v==='baseline'?x.old:x.new;};
 const rows=[...scope.product.map(x=>(x.old===null?'A':'M')+'\t'+x.path),...scope.harness.map(p=>'A\t'+p),
  ...[...scope.requiredGenerated,...scope.metadata].map(p=>'M\t'+p)].sort();
 assert.equal(scope.product.length,3);
 assert.deepEqual(assertOptionalUniformSourceScope(rows,scope,hash),{ownerPatchSha256:'e701ac13e70bcc44a4900a8f67f0ebb0022ebce05e11abd7f1a6b7f1635be533',ownerSourceBase:'9f192996f0be6eb342a5d69b93b8b70eb24334bb',paths:rows.length});
 assert.equal(assertOptionalUniformSourceScope([...rows,'M\t'+scope.optionalGenerated[0]],scope,hash).paths,rows.length+1);
 for(const bad of [rows.slice(1),[...rows,rows[0]],[...rows,'M\tcrates/tria-wgpu/shaders/post_v4.wgsl'],[...rows,'M\tpackages/tria-web/src/engine.ts'],
  [...rows,'A\tdocs/unrelated.md'],rows.map((x,i)=>i===0?'D'+x.slice(1):x),[...rows,'M\tpath\textra'],[...rows,'A\t'+scope.optionalGenerated[0]]])
  assert.throws(()=>assertOptionalUniformSourceScope(bad,scope,hash));
 for(const v of ['baseline','candidate'])assert.throws(()=>assertOptionalUniformSourceScope(rows,scope,(side,p)=>v===side&&p===scope.product[0].path?'bad':hash(side,p)));
});
