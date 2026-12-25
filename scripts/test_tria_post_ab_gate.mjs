import test from 'node:test';
import assert from 'node:assert/strict';
import {assertPostABDraws,assertPostTargetPair} from './tria-post-ab-gate.mjs';
import {installSameSceneObservers} from './same-scene-observers.mjs';
const stats={instances:256,triangles:3072,drawCalls:1,shadowDrawCalls:0,residentMeshes:1,residentTextures:0};
const device={deviceId:7,format:'rgba8unorm'};
function trace(variant,format='rgba8unorm',sceneFormat='rgba16float'){
  const common={topology:'triangle-list',samples:1,deviceId:7,first:0,firstInstance:0};
  return {calls:2,counts:[1],unknown:0,draws:[
    {method:'drawIndexed',count:36,instances:256,baseVertex:0,...common,vertexEntry:'vs_main',fragmentEntry:'fs_unlit_opaque_untextured',pipelineLabel:'Tria untextured opaque unlit cull',colorTargets:[sceneFormat]},
    {method:'draw',count:3,instances:1,...common,vertexEntry:'vs_fullscreen',fragmentEntry:variant==='baseline'?'fs_main':(format.endsWith('-srgb')?'fs_post_linear_plain':'fs_post_linear_plain_encode'),pipelineLabel:variant==='baseline'?'Tria Post -> target':'Tria Post plain linear -> target',colorTargets:[format]},
  ]};
}
test('post-only A/B proves unchanged R44 scene pipeline and correct actual target color encoding',()=>{
  const a=assertPostABDraws('baseline',256,stats,trace('baseline'),device);
  const b=assertPostABDraws('candidate',256,stats,trace('candidate'),device);
  assert.equal(a.sceneEntry,b.sceneEntry);assert.equal(b.postEntry,'fs_post_linear_plain_encode');assert.doesNotThrow(()=>assertPostTargetPair(a,b));
  for(const format of ['rgba8unorm-srgb','bgra8unorm-srgb']){
    const d={...device,format};
    assert.equal(assertPostABDraws('candidate',256,stats,trace('candidate',format),d).postEntry,'fs_post_linear_plain');
  }
});
test('reject wrong entry/target/shape/native stats and hidden simultaneous scene treatment',()=>{
  for(const mutate of [
    e=>e.draws[0].fragmentEntry='fs_main', e=>e.draws[1].fragmentEntry='fs_main',
    e=>e.draws[1].fragmentEntry='fs_post_linear_plain', e=>e.draws[1].colorTargets=['rgba8unorm-srgb'],
    e=>e.draws[1].colorTargets=['rgba8unorm','rgba8unorm'], e=>delete e.draws[1].colorTargets,
    e=>e.draws[0].colorTargets=['r32float'], e=>e.draws[0].vertexEntry='vs_wrong',
    e=>e.draws[0].instances=255,e=>e.draws[1].count=4,e=>e.draws[1].deviceId=6,e=>e.unknown=1,
  ]){const e=trace('candidate');mutate(e);assert.throws(()=>assertPostABDraws('candidate',256,stats,e,device));}
  assert.throws(()=>assertPostABDraws('candidate',256,{...stats,drawCalls:2},trace('candidate'),device));
  const a=assertPostABDraws('baseline',256,stats,trace('baseline'),device);
  const b=assertPostABDraws('candidate',256,stats,trace('candidate','rgba8unorm','rgba8unorm'),device);
  assert.throws(()=>assertPostTargetPair(a,b));
});
test('target descriptor opt-in is exact and legacy entry receipt stays unchanged',async()=>{
  class Device{constructor(){this.lost=new Promise(()=>{});}addEventListener(){}createRenderPipeline(){return{};}async createRenderPipelineAsync(){return{};}}
  class Adapter{get info(){return {vendor:'test',architecture:'test',device:'test',description:'test',isFallbackAdapter:true};}async requestDevice(){return new Device();}}
  class Context{configure(cfg){this.cfg=cfg;}getConfiguration(){return this.cfg;}}
  class Pass{setPipeline(p){this.p=p;}draw(...args){this.args=args;}drawIndexed(){}}
  const ctx=new Context(),scope={GPUDevice:Device,GPUAdapter:Adapter,GPUCanvasContext:Context,GPURenderPassEncoder:Pass,document:{getElementById:()=>({getContext:()=>ctx})}};
  const original=[Device.prototype.createRenderPipeline,Device.prototype.createRenderPipelineAsync,Pass.prototype.setPipeline,Pass.prototype.draw,Pass.prototype.drawIndexed];
  installSameSceneObservers(scope);
  const d=await new Adapter().requestDevice();ctx.configure({device:d,format:'rgba8unorm'});
  const pipeline=await d.createRenderPipelineAsync({vertex:{entryPoint:'vs_fullscreen'},fragment:{entryPoint:'fs_post_linear_plain_encode',targets:[{format:'rgba8unorm'}]},label:'Tria Post plain linear -> target'});
  const pass=new Pass();
  scope.sameSceneBeginSamples('gpu',true,true);pass.setPipeline(pipeline);pass.draw(3,1,0,0);
  const old=scope.sameSceneEndSamples().draws[0];assert.equal('colorTargets' in old,false);
  scope.sameSceneBeginSamples('gpu',true,'target-format');pass.setPipeline(pipeline);pass.draw(3,1,0,0);
  assert.deepEqual(scope.sameSceneEndSamples().draws[0],{...old,colorTargets:['rgba8unorm']});
  assert.equal(scope.sameSceneDisablePipelineObservers(),true);scope.sameSceneRestoreObservers();
  assert.deepEqual([Device.prototype.createRenderPipeline,Device.prototype.createRenderPipelineAsync,Pass.prototype.setPipeline,Pass.prototype.draw,Pass.prototype.drawIndexed],original);
});
