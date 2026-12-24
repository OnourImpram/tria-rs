// Pure controls for the exact init script. The separate native fence gate
// continues to test actual Chromium WebGPU/WebGL2 composited pixels.
const assert=require('node:assert/strict');
const {installStudioGpuFence,studioFailureDiagnostics}=require('./studio-gpu-fence.cjs');

(async()=>{
  let configureCalls=0,fenceCalls=0,noticeCallback;
  const originalFailure=new Error('original configure rejection');
  const elements={
    backend:{textContent:'WebGPU control'},no:{textContent:'SCENE 08 / 10'},
    name:{textContent:'Live Shader Graph'},engine:{value:'auto'},
    'shader-preset':{value:'6'},'shader-stage':{textContent:'VERT + FRAG'},
    notice:{textContent:'',hidden:true},
    gpu:{dataset:{renderedScene:'6',renderSerial:'19'},hidden:false,width:993,height:784}
  };
  let domReady;
  globalThis.document={hidden:false,getElementById:id=>elements[id]??null,
    addEventListener:(type,callback)=>{assert.equal(type,'DOMContentLoaded');domReady=callback;}};
  globalThis.MutationObserver=class {
    constructor(callback){noticeCallback=callback;}
    observe(target){assert.equal(target,elements.notice);}
  };
  globalThis.GPUCanvasContext=class {
    configure(config){
      configureCalls++;
      if(config.fail)throw originalFailure;
      this.config=config;
      return 'original result';
    }
    getConfiguration(){return this.config;}
  };
  function makeDevice(){
    const device=new EventTarget();
    device.queue={onSubmittedWorkDone:async()=>{fenceCalls++;}};
    let lose;
    device.lost=new Promise(resolve=>{lose=resolve;});
    device.lose=lose;
    return device;
  }
  const page={addInitScript:async fn=>fn(),evaluate:async fn=>fn()};
  await installStudioGpuFence(page);
  domReady();
  const context=new GPUCanvasContext(),device=makeDevice();
  elements.gpu.getContext=()=>context;
  assert.equal(context.configure({device,format:'bgra8unorm'}),'original result');
  assert.equal(context.configure({device,format:'bgra8unorm'}),'original result');
  assert.equal(configureCalls,2);
  assert.equal(fenceCalls,0);
  assert.throws(()=>context.configure({fail:true}),e=>e===originalFailure);
  const fence=await globalThis.__triaCaptureFence(elements.gpu,'WebGPU control');
  assert.deepEqual(fence,{kind:'webgpu'});
  assert.equal(configureCalls,3);
  assert.equal(fenceCalls,1);
  class GPUValidationError extends Error {}
  const uncaptured=new Event('uncapturederror',{cancelable:true});
  Object.defineProperty(uncaptured,'error',{value:new GPUValidationError('bad pipeline\u0000'+'x'.repeat(2000))});
  assert.equal(device.dispatchEvent(uncaptured),true);
  assert.equal(uncaptured.defaultPrevented,false);
  elements.notice.textContent='GPU frame error; switched to CPU/WASM fallback';
  elements.notice.hidden=false;
  noticeCallback();
  elements.notice.hidden=true;
  elements.backend.textContent='CPU control';
  elements.engine.value='cpu';
  device.lose({reason:'unknown',message:'native driver reset'});
  await Promise.resolve();
  let snapshot=await studioFailureDiagnostics(page);
  assert.equal(snapshot.deviceCount,1);
  assert.deepEqual(snapshot.events.map(e=>e.kind),['configured','configured','uncaptured-error','notice','device-lost']);
  assert.equal(snapshot.firstError.device,1);
  assert.equal(snapshot.firstError.errorType,'GPUValidationError');
  assert.equal(snapshot.firstError.message.length,1024);
  assert(!snapshot.firstError.message.includes('\u0000'));
  assert.equal(snapshot.firstError.state.preset,'6');
  assert.equal(snapshot.firstError.state.gpu.serial,19);
  assert.equal(snapshot.firstLoss.reason,'unknown');
  assert.equal(snapshot.firstLoss.message,'native driver reset');
  assert.equal(snapshot.state.backend,'CPU control');
  assert.equal(snapshot.state.noticeHidden,true);
  assert.match(snapshot.state.notice,/GPU frame error/);
  const replacement=makeDevice();
  context.configure({device:replacement,format:'bgra8unorm'});
  replacement.lose({reason:'destroyed',message:'explicit destroy control'});
  await Promise.resolve();
  snapshot=await studioFailureDiagnostics(page);
  assert.equal(snapshot.deviceCount,2);
  assert.deepEqual(snapshot.events.filter(e=>e.kind==='device-lost').map(e=>[e.device,e.reason]),[[1,'unknown'],[2,'destroyed']]);
  for(let i=0;i<80;i++)replacement.dispatchEvent(uncaptured);
  snapshot=await studioFailureDiagnostics(page);
  assert.equal(snapshot.events.length,64);
  assert(snapshot.dropped>0);
  assert.equal(snapshot.firstError.device,1);
  assert.equal(snapshot.firstLoss.device,1);
  assert.deepEqual(await studioFailureDiagnostics({evaluate:async()=>{throw Error('closed');}}),{unavailable:'diagnostic snapshot failed'});
  assert.deepEqual(await studioFailureDiagnostics({evaluate:()=>new Promise(()=>{})},10),{unavailable:'diagnostic snapshot timed out'});
  console.log('GPU diagnostic controls: native delegation/fence unchanged, uncaptured default unconsumed, loss reasons distinguished, notice retained, bounded cascade, failed/unresponsive snapshot.');
})().catch(e=>{console.error(e);process.exitCode=1;});
