import test from 'node:test';
import assert from 'node:assert/strict';
import {hierarchyWorkload,groupPose,leafWorldMatrix} from '../packages/tria-web/examples/dynamic-hierarchy.mjs';
import {assertHierarchyState,assertHierarchyCounters,assertHierarchyDraws,groupWorldMatrix,leafLocalMatrix,assertFrameTiming,dynamicCycle} from '../packages/tria-web/examples/dynamic-hierarchy-state.mjs';
import {installDynamicHierarchyObservers} from './dynamic-hierarchy-observers.mjs';

function state(spec,phase,route){
  return {route,phase,nodeCount:route==='gpu'?spec.groups.length+spec.side**2:spec.groups.length*2,
    rootNames:spec.groups.map(g=>g.name),geometry:{vertices:8,indices:12},groups:spec.groups.map(g=>{
      const p=groupPose(spec,g,phase);return {name:g.name,parent:null,position:p.position,rotation:p.rotation,scale:p.scale,world:groupWorldMatrix(spec,g,phase),
        children:g.leaves.map(l=>l.name),leaves:g.leaves.map(l=>({name:l.name,parent:g.name,local:route==='gpu'?{position:l.center,rotation:[0,0,0,1],scale:[l.scale,l.scale,l.scale]}:leafLocalMatrix(l),
          world:leafWorldMatrix(spec,g,l,phase),...(route==='gpu'?{material:l.material}:{color:spec.palette[l.material]})}))};})};
}
test('both actual state shapes validate every parent and leaf; stale local/world, parent or material fails',()=>{
  const spec=hierarchyWorkload(16);
  for(const route of ['gpu','three']){
    const good=state(spec,1,route);assert.doesNotThrow(()=>assertHierarchyState(spec,1,good));
    assert.throws(()=>assertHierarchyState(spec,2,good));
    for(const edit of [
      s=>s.groups[0].world[12]+=.01,s=>s.groups[0].leaves[0].world[13]+=.01,s=>s.groups[0].leaves[0].parent='wrong',
      s=>s.groups[0].children.pop(),s=>s.groups[0].position[0]+=.02,s=>s.nodeCount++,s=>s.geometry.indices=36,
      s=>{if(route==='gpu')s.groups[0].leaves[0].material=2;else s.groups[0].leaves[0].color=[1,0,0];},
      s=>{if(route==='gpu')s.groups[0].leaves[0].local.scale[0]=1;else s.groups[0].leaves[0].local[0]=1;}
    ]){const bad=structuredClone(good);edit(bad);assert.throws(()=>assertHierarchyState(spec,1,bad));}
  }
});
function refStats(spec){const n=spec.side**2,g=spec.groups.length,delta={calls:2,frameCalls:2,drawCalls:g+1,triangles:n*4+1,points:0,lines:0};
  return {instances:n,triangles:n*4,drawCalls:g+1,sceneDrawCalls:g,outputDrawCalls:1,totalTriangles:n*4+1,outputTriangles:1,
    referenceCounters:{before:Object.fromEntries(Object.keys(delta).map(k=>[k,0])),after:{...delta},delta}};}
function trace(spec,route='three',deviceId=1){
 const common={first:0,firstInstance:0,topology:'triangle-list',samples:1,deviceId};
 const scene={method:'drawIndexed',count:12,instances:route==='gpu'?spec.side**2:16,baseVertex:0,...common};
 const n=route==='gpu'?1:spec.groups.length,output=route==='gpu'?[]:[{method:'draw',count:3,instances:1,...common}];
 return {calls:n+output.length,counts:[1],unknown:0,draws:[...Array.from({length:n},()=>({...scene})),...output]};
}
test('native hierarchy counts are exact for 16/64 reference groups and single Tria batch; no arithmetic-only acceptance',()=>{
 for(const side of [16,32]){
  const s=hierarchyWorkload(side),n=side**2,stats={instances:n,triangles:n*4,drawCalls:1,shadowDrawCalls:0,residentMeshes:1,residentTextures:0};
  assert.doesNotThrow(()=>assertHierarchyCounters(s,'gpu',stats));assert.doesNotThrow(()=>assertHierarchyCounters(s,'three',refStats(s)));
  assert.doesNotThrow(()=>assertHierarchyDraws(s,'gpu',stats,trace(s,'gpu'),1));assert.doesNotThrow(()=>assertHierarchyDraws(s,'three',refStats(s),trace(s),1));
  for(const change of [x=>x.draws.pop(),x=>x.draws[0].instances=15,x=>x.draws[0].count=36,x=>x.draws[0].deviceId=2,x=>x.unknown=1]){
    const bad=trace(s);change(bad);assert.throws(()=>assertHierarchyDraws(s,'three',refStats(s),bad,1));
  }
  // Tria draws to the canvas itself: a second draw is as wrong as none, whatever it draws.
  for(const change of [x=>x.draws.pop(),x=>x.draws.push(x.draws[0]),x=>x.draws.push(trace(s).draws.at(-1)),x=>x.calls=2,x=>x.draws[0].instances=15]){
    const bad=trace(s,'gpu');change(bad);assert.throws(()=>assertHierarchyDraws(s,'gpu',stats,bad,1));
  }
  const wrong=refStats(s);wrong.referenceCounters.delta.triangles--;assert.throws(()=>assertHierarchyCounters(s,'three',wrong));
 }
});
test('actual four-phase cycle and separate nonnegative timing accounting reject frame omissions or inconsistent totals',()=>{
 assert.deepEqual(dynamicCycle(),[1,2,3,0]);
 const row={updateMs:1,submitMs:2,nativeFenceWaitMs:3,submitToFenceMs:5.2,updateToFenceMs:6.2};
 assert.doesNotThrow(()=>assertFrameTiming(row));
 for(const patch of [{updateMs:-1},{nativeFenceWaitMs:NaN},{submitToFenceMs:4.9},{updateToFenceMs:5.2}])
   assert.throws(()=>assertFrameTiming({...row,...patch}));
});
test('dynamic observer independently admits exactly bounded 65 native draws and restores methods',async()=>{
 class Device{constructor(){this.lost=new Promise(()=>{});}addEventListener(){}createRenderPipeline(){return{};}async createRenderPipelineAsync(){return{};}}
 class Adapter{get info(){return {vendor:'test',architecture:'test',device:'test',description:'test',isFallbackAdapter:true};}async requestDevice(){return new Device();}}
 class Context{configure(c){this.cfg=c;}getConfiguration(){return this.cfg;}}
 class Pass{setPipeline(p){this.p=p;}drawIndexed(){}draw(){}}
 const c=new Context(),scope={GPUDevice:Device,GPUAdapter:Adapter,GPUCanvasContext:Context,GPURenderPassEncoder:Pass,document:{getElementById:()=>({getContext:()=>c})}};
 const old=[Device.prototype.createRenderPipeline,Pass.prototype.setPipeline,Pass.prototype.draw,Pass.prototype.drawIndexed];installDynamicHierarchyObservers(scope);
 const d=await new Adapter().requestDevice();c.configure({device:d,format:'rgba8unorm'});const p=d.createRenderPipeline({}),pass=new Pass();
 assert.throws(()=>scope.sameSceneBeginSamples('gpu',true,false,66));
 scope.sameSceneBeginSamples('gpu',true,false,65);pass.setPipeline(p);
 for(let i=0;i<64;i++)pass.drawIndexed(12,16,0,0,0);pass.draw(3,1,0,0);
 assert.equal(scope.sameSceneEndSamples().draws.length,65);
 scope.sameSceneBeginSamples('gpu',true,false,65);pass.setPipeline(p);
 for(let i=0;i<66;i++)pass.draw(3,1,0,0);
 const bad=scope.sameSceneEndSamples();assert.equal(bad.draws.length,65);assert.equal(bad.unknown,1);
 scope.sameSceneRestoreObservers();assert.deepEqual([Device.prototype.createRenderPipeline,Pass.prototype.setPipeline,Pass.prototype.draw,Pass.prototype.drawIndexed],old);
});

// r188 lazily configures its canvas on first access to Renderer.getContext.
// Reproduce the first-frame targetId-null evidence without a real renderer.
test('prepare the actual reference canvas before the first native observation, without rendering',async()=>{
 const {prepareReferenceContext}=await import('../packages/tria-web/examples/dynamic-hierarchy-state.mjs');
 class Device{constructor(){this.lost=new Promise(()=>{});}addEventListener(){}createRenderPipeline(){return{};}}
 class Adapter{get info(){return {vendor:'test',architecture:'test'};}async requestDevice(){return new Device();}}
 class Context{constructor(){this.cfg=null;this.configures=0;}configure(c){this.cfg=c;this.configures++;}getConfiguration(){return this.cfg;}}
 class Pass{setPipeline(){}drawIndexed(){}draw(){}}
 const old=new Context(),fresh=new Context(),canvas=c=>({getContext:kind=>kind==='webgpu'?c:null});
 let target=old;
 const scope={GPUDevice:Device,GPUAdapter:Adapter,GPUCanvasContext:Context,GPURenderPassEncoder:Pass,document:{getElementById:()=>canvas(target)}};
 installDynamicHierarchyObservers(scope);
 try{
  const d=await new Adapter().requestDevice(),foreign=await new Adapter().requestDevice(),spec=hierarchyWorkload(16);
  const renderContext=c=>({backend:{device:d,isWebGPUBackend:true},getContext(){if(!c.getConfiguration())c.configure({device:d,format:'rgba8unorm'});return c;},render(){throw Error('no added render permitted');}});
  const scene=d.createRenderPipeline({multisample:{count:1}}),output=d.createRenderPipeline({multisample:{count:1}}),four=d.createRenderPipeline({multisample:{count:4}});
  const draw=(renderer,p=scene)=>{const a=new Pass(),b=new Pass();a.setPipeline(p);for(let i=0;i<16;i++)a.drawIndexed(12,16,0,0,0);renderer.getContext();b.setPipeline(output);b.draw(3,1,0,0);};
  scope.sameSceneBeginSamples('three',true,false,17);draw(renderContext(old));
  assert.deepEqual(scope.sameSceneEndSamples(),{counts:[],calls:2,unknown:20,draws:[]});
  target=fresh;const renderer=renderContext(fresh);
  assert.equal(fresh.getConfiguration(),null);
  assert.equal(prepareReferenceContext(renderer,canvas(fresh)),'rgba8unorm');
  assert.equal(fresh.configures,1);
  scope.sameSceneBeginSamples('three',true,false,17);draw(renderer);
  const actual=scope.sameSceneEndSamples();assert.equal(actual.calls,2);
  assert.doesNotThrow(()=>assertHierarchyDraws(spec,'three',refStats(spec),actual,1));
  assert.equal(fresh.configures,1);
  assert.throws(()=>prepareReferenceContext(renderer,canvas(old)),/actual reference canvas configuration/);
  const alien=new Context();alien.configure({device:foreign,format:'rgba8unorm'});
  assert.throws(()=>prepareReferenceContext(renderContext(alien),canvas(alien)),/actual reference canvas configuration/);
  const empty=new Context();assert.throws(()=>prepareReferenceContext({backend:{device:d,isWebGPUBackend:true},getContext:()=>empty},canvas(empty)),/actual reference canvas configuration/);
  scope.sameSceneBeginSamples('three',true,false,17);draw(renderer,four);
  const bad=scope.sameSceneEndSamples();assert.deepEqual(bad.counts,[1,4]);assert.throws(()=>assertHierarchyDraws(spec,'three',refStats(spec),bad,1));
 }finally{scope.sameSceneRestoreObservers();}
});
