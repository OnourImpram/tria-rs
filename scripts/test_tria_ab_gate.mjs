import test from 'node:test';
import assert from 'node:assert/strict';
import {balancedSlots,assertABDraws,assertExactVariantPictures,assertSampleRow,pairedSummary} from './tria-ab-gate.mjs';

test('ABBA and BAAB balance each variant at every within-block position',()=>{
  const slots=balancedSlots(2);
  assert.deepEqual(slots.map(s=>s.variant),['baseline','candidate','candidate','baseline','candidate','baseline','baseline','candidate']);
  assert.deepEqual(slots.map(s=>[s.block,s.position]),[[0,0],[0,1],[0,2],[0,3],[1,0],[1,1],[1,2],[1,3]]);
  for(const bad of [0,1,3,-2,2.5,Infinity])assert.throws(()=>balancedSlots(bad));
});
function drawEvidence(variant='baseline'){
  const common={topology:'triangle-list',samples:1,deviceId:7,first:0,firstInstance:0};
  const scene={method:'drawIndexed',count:36,instances:256,baseVertex:0,...common,vertexEntry:'vs_main',fragmentEntry:variant==='baseline'?'fs_main':'fs_unlit_opaque_untextured',pipelineLabel:variant==='baseline'?'Tria PBR opaque cull':'Tria untextured opaque unlit cull'};
  const post={method:'draw',count:3,instances:1,...common,vertexEntry:'vs_fullscreen',fragmentEntry:'fs_main',pipelineLabel:'Tria Post -> target'};
  return {calls:2,counts:[1],unknown:0,draws:[scene,post]};
}
const stats={instances:256,triangles:3072,drawCalls:1,shadowDrawCalls:0,residentMeshes:1,residentTextures:0};
test('prove actual specialized entry and same native geometry+output, not just a pipeline label or SDK counter',()=>{
  for(const variant of ['baseline','candidate'])assert.deepEqual(assertABDraws(variant,256,stats,drawEvidence(variant),7),{sceneTriangles:3072,outputTriangles:1,sceneDrawCalls:1,outputDrawCalls:1});
  for(const change of [
    e=>e.draws[0].fragmentEntry='fs_main',e=>e.draws[0].instances=255,
    e=>e.draws[0].deviceId=8,e=>e.draws[0].samples=4,e=>e.draws[1].count=4,
    e=>e.draws.push(e.draws[1]),e=>e.calls=3,e=>e.unknown=1,
    e=>e.draws[0].pipelineLabel='Tria PBR opaque cull',e=>e.draws[0].vertexEntry='vs_wrong',
  ]){const e=drawEvidence('candidate');change(e);assert.throws(()=>assertABDraws('candidate',256,stats,e,7));}
  assert.throws(()=>assertABDraws('baseline',256,{...stats,drawCalls:2},drawEvidence(),7));
});
test('strict byte-identical baseline/candidate visual, including pre and post captures',()=>{
  const a='a'.repeat(64),b='b'.repeat(64);
  assert.doesNotThrow(()=>assertExactVariantPictures({baseline:a,candidate:a}));
  assert.throws(()=>assertExactVariantPictures({baseline:a,candidate:b}));
  assert.throws(()=>assertExactVariantPictures({baseline:a,candidate:null}));
});
function row(n=3,value=2){return {submission:Array(n).fill(.5),fenceWait:Array(n).fill(value-.5),completion:Array(n).fill(value),devices:Array(n).fill({}),stats};}
test('reject missing, nonfinite, inconsistent or invalid samples and produce paired summaries',()=>{
  assert.doesNotThrow(()=>assertSampleRow(row(),3));
  for(const change of [r=>r.devices.pop(),r=>r.completion.pop(),r=>r.completion[0]=NaN,r=>r.fenceWait[0]=-1,r=>r.completion[0]=.25,r=>r.completion[0]=1.9]){const r=row();change(r);assert.throws(()=>assertSampleRow(r,3));}
  const slots=balancedSlots(2).map(s=>({...s,row:row(3,s.variant==='baseline'?4:2)}));
  const r=pairedSummary(slots,3);
  assert.deepEqual(r.blocks.map(b=>b.baselineOverCandidateCompletion),[2,2]);
  assert.equal(r.baseline.completion.samples,12);assert.equal(r.candidate.completion.medianMs,2);
  assert.equal(r.baselineOverCandidateCompletion,2);assert.equal(r.baseline.completion.madMs,0);
  assert.throws(()=>pairedSummary(slots.slice(1),3));
  assert.throws(()=>pairedSummary(slots.map((s,i)=>i===1?{...s,variant:'baseline'}:s),3));
});

test('opt-in used entry-point evidence is from actual descriptors and legacy draw output remains unchanged',async()=>{
  const {installSameSceneObservers}=await import('./same-scene-observers.mjs');
  class Device{constructor(){this.lost=new Promise(()=>{});}addEventListener(){}createRenderPipeline(){return{};}async createRenderPipelineAsync(){return{};}}
  class Adapter{get info(){return {vendor:'test',architecture:'test',device:'test',description:'test',isFallbackAdapter:true};}async requestDevice(){return new Device();}}
  class Context{configure(cfg){this.cfg=cfg;}getConfiguration(){return this.cfg;}}
  class Pass{setPipeline(p){this.p=p;}drawIndexed(...args){this.indices=args;return 'drawn';}draw(...args){this.direct=args;}}
  const ctx=new Context(),scope={GPUDevice:Device,GPUAdapter:Adapter,GPUCanvasContext:Context,GPURenderPassEncoder:Pass,document:{getElementById:()=>({getContext:()=>ctx})}};
  const old=[Device.prototype.createRenderPipeline,Device.prototype.createRenderPipelineAsync,Pass.prototype.setPipeline,Pass.prototype.draw,Pass.prototype.drawIndexed];
  installSameSceneObservers(scope);
  const d=await new Adapter().requestDevice();ctx.configure({device:d,format:'rgba8unorm'});
  const pipeline=d.createRenderPipeline({vertex:{entryPoint:'vs_main'},fragment:{entryPoint:'fs_unlit_opaque_untextured'},label:'Tria untextured opaque unlit cull'});
  const post=await d.createRenderPipelineAsync({vertex:{entryPoint:'vs_fullscreen'},fragment:{entryPoint:'fs_main'}});
  const pass=new Pass();
  assert.throws(()=>scope.sameSceneBeginSamples('gpu',false,true));
  scope.sameSceneBeginSamples('gpu',true);pass.setPipeline(pipeline);pass.drawIndexed(36,256,0,0,0);
  assert.equal('fragmentEntry' in scope.sameSceneEndSamples().draws[0],false);
  scope.sameSceneBeginSamples('gpu',true,true);pass.setPipeline(pipeline);assert.equal(pass.drawIndexed(36,256,0,0,0),'drawn');pass.setPipeline(post);pass.draw(3,1,0,0);
  const receipt=scope.sameSceneEndSamples();
  assert.doesNotThrow(()=>assertABDraws('candidate',256,stats,receipt,1));
  // A correct-looking label never substitutes for missing descriptor entry.
  const missing=d.createRenderPipeline({label:'Tria untextured opaque unlit cull'});
  scope.sameSceneBeginSamples('gpu',true,true);pass.setPipeline(missing);pass.drawIndexed(36,256,0,0,0);pass.setPipeline(post);pass.draw(3,1,0,0);
  assert.throws(()=>assertABDraws('candidate',256,stats,scope.sameSceneEndSamples(),1));
  assert.equal(scope.sameSceneDisablePipelineObservers(),true);
  scope.sameSceneRestoreObservers();
  assert.deepEqual([Device.prototype.createRenderPipeline,Device.prototype.createRenderPipelineAsync,Pass.prototype.setPipeline,Pass.prototype.draw,Pass.prototype.drawIndexed],old);
});
