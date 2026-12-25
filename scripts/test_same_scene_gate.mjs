// Pure synthetic gate controls; no Chromium, WASM, reference archive or timings.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createHash} from 'node:crypto';
import {VISUAL_CONTRACT,workload,probes,srgbByte} from '../packages/tria-web/examples/same-scene.mjs';
import {NotComparable,assertCapture,assertComparableDevices,assertStableDevice,checkPicture,assertSamePicture,runGatedWorkload} from './same-scene-gate.mjs';
import {installSameSceneObservers} from './same-scene-observers.mjs';

const profile={requestedProfile:'software-vulkan',mode:'headless',args:['--use-vulkan=swiftshader'],browserVersion:'synthetic'};
const expected={width:800,height:600,samples:1,devicePixelRatio:1,profile};
const software={vendor:'google',architecture:'swiftshader',device:'',description:'',isFallbackAdapter:true};
const device=(changes={})=>({adapter:{...software},deviceId:1,configurationId:1,format:'rgba8unorm',features:[],canvasPhysical:[800,600],canvasCss:[800,600],devicePixelRatio:1,visible:true,profile:{...profile,args:[...profile.args]},...changes});
const capture=(changes={})=>({device:device(),sampleEvidence:{counts:[1],calls:3,unknown:0},screenshotPhysical:[800,600],...changes});
const rejected=(fn,code)=>assert.throws(fn,e=>e instanceof NotComparable&&e.code===code);
const reset=()=>{let calls=[];return {calls,preflight:async()=>{calls.push('pre');return 'pre';},measure:async()=>{calls.push('measure');return {raw:[1,2,3]};},postflight:async()=>{calls.push('post');return 'post';}};};

test('measure only after strict precheck and publish only after postcheck',async()=>{
  const good=reset();const accepted=await runGatedWorkload(good);
  assert.deepEqual(good.calls,['pre','measure','post']);assert.equal(accepted.status,'VERIFIED');
  assert.deepEqual(accepted.timing,{raw:[1,2,3]});
  const red=reset();red.preflight=async()=>{red.calls.push('pre');throw new NotComparable('visual_contract','pre rejected');};
  const before=await runGatedWorkload(red);
  assert.deepEqual(red.calls,['pre']);assert.equal(before.status,'NOT COMPARABLE');assert.equal(before.code,'visual_contract');assert.ok(!('timing' in before));
  const post=reset();post.postflight=async()=>{post.calls.push('post');throw new NotComparable('image_changed','post rejected');};
  const after=await runGatedWorkload(post);
  assert.deepEqual(post.calls,['pre','measure','post']);assert.equal(after.status,'NOT COMPARABLE');assert.ok(!('timing' in after));
  const during=reset();during.measure=async()=>{during.calls.push('measure');throw new NotComparable('device_changed','route changed during trial');};
  const middle=await runGatedWorkload(during);
  assert.deepEqual(during.calls,['pre','measure']);assert.equal(middle.status,'NOT COMPARABLE');assert.ok(!('timing' in middle));
  const unexpected=reset();unexpected.measure=async()=>{throw Error('unrelated runtime exception')};
  await assert.rejects(runGatedWorkload(unexpected),/unrelated runtime exception/);
});

test('actual device, viewport and pipeline sample evidence is strict',()=>{
  assert.doesNotThrow(()=>assertCapture(capture(),expected));
  rejected(()=>assertCapture(capture({device:device({canvasPhysical:[1600,1200]})}),expected),'physical_dimensions');
  rejected(()=>assertCapture(capture({device:device({canvasCss:[799,600]})}),expected),'physical_dimensions');
  rejected(()=>assertCapture(capture({device:device({devicePixelRatio:2})}),expected),'physical_dimensions');
  rejected(()=>assertCapture(capture({screenshotPhysical:[400,300]}),expected),'physical_dimensions');
  rejected(()=>assertCapture(capture({sampleEvidence:{counts:[4],calls:3,unknown:0}}),expected),'sample_count');
  rejected(()=>assertCapture(capture({sampleEvidence:{counts:[1,4],calls:3,unknown:0}}),expected),'sample_count');
  rejected(()=>assertCapture(capture({sampleEvidence:{counts:[1],calls:3,unknown:1}}),expected),'sample_count');
  rejected(()=>assertCapture(capture({sampleEvidence:{counts:[],calls:0,unknown:0}}),expected),'sample_count');
  rejected(()=>assertCapture(capture({device:device({adapter:null})}),expected),'adapter_unverified');
  rejected(()=>assertCapture(capture({device:device({adapter:{...software,isFallbackAdapter:false,device:'0042'}})}),expected),'profile_mismatch');
  rejected(()=>assertCapture(capture({device:device({profile:{...profile,mode:'headful-x11'}})}),expected),'profile_mismatch');
  rejected(()=>assertCapture(capture({device:device({format:null})}),expected),'configuration_unverified');
  rejected(()=>assertCapture(capture({device:device({configurationId:null})}),expected),'configuration_unverified');
  rejected(()=>assertCapture(capture({device:device({visible:false})}),expected),'physical_dimensions');
});

test('pairing matches actual adapter and configurations; route tokens stable per pass',()=>{
  const a=device(),b=device({deviceId:2,configurationId:2});
  assert.doesNotThrow(()=>assertComparableDevices(a,b,expected));
  rejected(()=>assertComparableDevices(a,device({adapter:{...software,architecture:'llvmpipe'}}),expected),'adapter_mismatch');
  rejected(()=>assertComparableDevices(a,device({format:'bgra8unorm'}),expected),'configuration_mismatch');
  assert.doesNotThrow(()=>assertStableDevice(a,device(),expected));
  rejected(()=>assertStableDevice(a,b,expected),'device_changed');
  rejected(()=>assertStableDevice(a,device({configurationId:2}),expected),'device_changed');
  rejected(()=>assertStableDevice(a,device({canvasPhysical:[400,300]}),expected),'physical_dimensions');
  rejected(()=>assertStableDevice(a,device({physicalBefore:[400,300],dprBefore:1}),expected),'physical_dimensions');
  const hwProfile={...profile,requestedProfile:'default',args:[]};
  const hwExpected={...expected,profile:hwProfile};
  const unknownHardware=device({profile:hwProfile,adapter:{vendor:'intel',architecture:'test',device:'',description:'',isFallbackAdapter:false}});
  rejected(()=>assertCapture(capture({device:unknownHardware}),hwExpected),'adapter_unverified');
});

function synthetic(spec) {
  const rgba=new Uint8Array(spec.width*spec.height*4);
  for(let i=3;i<rgba.length;i+=4)rgba[i]=255;
  for(let j=0;j<4;j++){
    const rgb=spec.palette[j].map(srgbByte);
    for(let y=100;y<200;y++)for(let x=30+j*160;x<180+j*160;x++)rgba.set(rgb,4*(y*spec.width+x));
  }
  for(const p of probes(spec))rgba.set(p.rgb,4*(p.y*spec.width+p.x));
  return rgba;
}
test('strict existing image oracle gates CPU and comparator; post hash exact',async()=>{
  assert.equal(VISUAL_CONTRACT.maskIouMin,.97);assert.equal(VISUAL_CONTRACT.unionRgbMaeMax,5);
  const spec=workload(16),img=synthetic(spec);
  const result=checkPicture(spec,img,img,img);assert.equal(result.pairedCpu.maskIou,1);assert.equal(result.pairedTriaWebGpu.unionRgbMae,0);
  const changed=img.slice();
  for(let y=105;y<120;y++)for(let x=34;x<160;x++)changed.set([0,0,0],4*(y*spec.width+x));
  // Difference in one palette region is large enough for strict pairing to fail
  // even though the per-route coverage/probe/palette controls still pass.
  rejected(()=>checkPicture(spec,img,changed),'visual_contract');
  const blank=new Uint8Array(img.length);for(let i=3;i<blank.length;i+=4)blank[i]=255;
  rejected(()=>checkPicture(spec,img,blank),'visual_contract');
  rejected(()=>checkPicture(spec,img,img,changed),'visual_contract');
  let measured=0;
  const preRejected=await runGatedWorkload({
    preflight:async()=>checkPicture(spec,img,changed),measure:async()=>{measured++;return [1];},postflight:async()=>null,
  });
  assert.equal(preRejected.status,'NOT COMPARABLE');assert.equal(measured,0);assert.ok(!('timing' in preRejected));
  const tiny=img.slice(),pixel=4*(120*spec.width+50);tiny[pixel]++;
  assert.doesNotThrow(()=>checkPicture(spec,img,tiny)); // still inside the historic tolerant visual contract
  const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
  const postRejected=await runGatedWorkload({
    preflight:async()=>{checkPicture(spec,img,img);return hash(img);},
    measure:async()=>{measured++;return [1];},
    postflight:async before=>{checkPicture(spec,img,tiny);assertSamePicture(before,hash(tiny));},
  });
  assert.equal(postRejected.status,'NOT COMPARABLE');assert.equal(postRejected.code,'image_changed');assert.equal(measured,1);assert.ok(!('timing' in postRejected));
  assert.doesNotThrow(()=>assertSamePicture('a'.repeat(64),'a'.repeat(64)));
  rejected(()=>assertSamePicture('a'.repeat(64),'b'.repeat(64)),'image_changed');
});

test('native pipeline hooks record used samples only untimed and restore descriptors',async()=>{
  class Device { constructor(){this.lost=new Promise(()=>{});this.queue={onSubmittedWorkDone:async()=>{}};this.features=new Set();} addEventListener(){} createRenderPipeline(){return {};} async createRenderPipelineAsync(){return {};} }
  class Adapter { get info(){return software;} async requestDevice(){return new Device();} }
  class Context {configure(cfg){this.cfg=cfg;}unconfigure(){this.cfg=null;}getConfiguration(){return this.cfg;} }
  class Pass {setPipeline(p){this.last=p;}executeBundles(b){this.bundles=b;} }
  const ctx=new Context(),scope={GPUDevice:Device,GPUAdapter:Adapter,GPUCanvasContext:Context,GPURenderPassEncoder:Pass,
    devicePixelRatio:1,performance:{now:()=>1},document:{hidden:false,getElementById:()=>({width:800,height:600,hidden:false,getBoundingClientRect:()=>({width:800,height:600}),getContext:()=>ctx})},setTimeout,clearTimeout};
  const originals={create:Device.prototype.createRenderPipeline,asyncCreate:Device.prototype.createRenderPipelineAsync,set:Pass.prototype.setPipeline,bundles:Pass.prototype.executeBundles,request:Adapter.prototype.requestDevice,configure:Context.prototype.configure,unconfigure:Context.prototype.unconfigure};
  installSameSceneObservers(scope);
  try{
    const d=await new Adapter().requestDevice();ctx.configure({device:d,format:'rgba8unorm'});
    const p=d.createRenderPipeline({multisample:{count:1}}),q=await d.createRenderPipelineAsync({multisample:{count:4}}),pass=new Pass();
    assert.equal(Pass.prototype.setPipeline,originals.set);scope.sameSceneBeginSamples('gpu');pass.setPipeline(p);pass.setPipeline(q);
    assert.deepEqual(scope.sameSceneEndSamples(),{counts:[1,4],calls:2,unknown:0});
    assert.equal(Pass.prototype.setPipeline,originals.set);
    scope.sameSceneBeginSamples('gpu');pass.setPipeline(p);pass.executeBundles([{}]);
    assert.deepEqual(scope.sameSceneEndSamples(),{counts:[1],calls:1,unknown:1});
    assert.equal(Pass.prototype.executeBundles,originals.bundles);
    scope.sameSceneDisablePipelineObservers();
    assert.equal(Device.prototype.createRenderPipeline,originals.create);assert.equal(Device.prototype.createRenderPipelineAsync,originals.asyncCreate);
    const unknown=d.createRenderPipeline({});scope.sameSceneBeginSamples('gpu');pass.setPipeline(p);pass.setPipeline(unknown);
    assert.deepEqual(scope.sameSceneEndSamples(),{counts:[1],calls:2,unknown:1});assert.equal(Pass.prototype.setPipeline,originals.set);
    const first=await scope.sameSceneFence('gpu');assert.deepEqual(first.device.canvasPhysical,[800,600]);assert.deepEqual(first.device.adapter,software);
    ctx.unconfigure();await assert.rejects(scope.sameSceneFence('gpu'),/no actual configured WebGPU queue/);
  }finally{scope.sameSceneRestoreObservers();}
  assert.equal(Device.prototype.createRenderPipeline,originals.create);assert.equal(Device.prototype.createRenderPipelineAsync,originals.asyncCreate);
  assert.equal(Pass.prototype.setPipeline,originals.set);assert.equal(Pass.prototype.executeBundles,originals.bundles);assert.equal(Adapter.prototype.requestDevice,originals.request);assert.equal(Context.prototype.configure,originals.configure);assert.equal(Context.prototype.unconfigure,originals.unconfigure);
});

test('official untimed native draw hooks preserve actual calls, device and pipeline and restore every descriptor',async()=>{
  class Device { constructor(){this.lost=new Promise(()=>{});this.queue={onSubmittedWorkDone:async()=>{}};this.features=new Set();} addEventListener(){} createRenderPipeline(){return {};} async createRenderPipelineAsync(){return {};} }
  class Adapter { get info(){return software;} async requestDevice(){return new Device();} }
  class Context {configure(cfg){this.cfg=cfg;}unconfigure(){this.cfg=null;}getConfiguration(){return this.cfg;} }
  class Pass {setPipeline(p){this.p=p;}drawIndexed(...args){this.indexed=args;return 'indexed';}draw(...args){this.direct=args;return 'direct';}drawIndirect(){return 'indirect';}drawIndexedIndirect(){return 'indexed-indirect';}executeBundles(){} }
  const context=new Context(),canvas={getContext:()=>context};
  const methods=['setPipeline','drawIndexed','draw','drawIndirect','drawIndexedIndirect','executeBundles'];
  const originals=Object.fromEntries(methods.map(k=>[k,Object.getOwnPropertyDescriptor(Pass.prototype,k)]));
  const scope={GPUAdapter:Adapter,GPUDevice:Device,GPUCanvasContext:Context,GPURenderPassEncoder:Pass,document:{getElementById:()=>canvas}};
  installSameSceneObservers(scope);const adapter=new Adapter(),device=await adapter.requestDevice();context.configure({device,format:'rgba8unorm'});
  const pipeline=device.createRenderPipeline({primitive:{topology:'triangle-list'}}),pass=new Pass();
  scope.sameSceneBeginSamples('three',true);pass.setPipeline(pipeline);assert.equal(pass.drawIndexed(36,256,0,0,0),'indexed');assert.equal(pass.draw(3,1,0,0),'direct');
  assert.deepEqual(pass.indexed,[36,256,0,0,0]);assert.deepEqual(pass.direct,[3,1,0,0]);
  const receipt=scope.sameSceneEndSamples();assert.deepEqual(receipt,{counts:[1],calls:1,unknown:0,draws:[{method:'drawIndexed',count:36,instances:256,first:0,baseVertex:0,firstInstance:0,topology:'triangle-list',samples:1,deviceId:1},{method:'draw',count:3,instances:1,first:0,firstInstance:0,topology:'triangle-list',samples:1,deviceId:1}]});
  for(const k of methods)assert.deepEqual(Object.getOwnPropertyDescriptor(Pass.prototype,k),originals[k]);
  scope.sameSceneBeginSamples('three',true);pass.setPipeline(pipeline);assert.equal(pass.drawIndirect(),'indirect');assert.ok(scope.sameSceneEndSamples().unknown>0);
  scope.sameSceneBeginSamples('three',true);pass.setPipeline(pipeline);assert.equal(pass.draw(3,null,0,0),'direct');assert.ok(scope.sameSceneEndSamples().unknown>0);
  scope.sameSceneBeginSamples('three',true);pass.setPipeline(pipeline);pass.draw(3);assert.ok(scope.sameSceneEndSamples().unknown>0);
  scope.sameSceneBeginSamples('three',true);const other=await adapter.requestDevice();const otherPipeline=other.createRenderPipeline({});pass.setPipeline(otherPipeline);pass.draw(3,1,0,0);assert.ok(scope.sameSceneEndSamples().unknown>0);
  for(const k of methods)assert.deepEqual(Object.getOwnPropertyDescriptor(Pass.prototype,k),originals[k]);
  scope.sameSceneRestoreObservers();
});
