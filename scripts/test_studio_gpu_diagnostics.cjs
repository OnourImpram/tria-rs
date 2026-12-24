// Pure controls for the exact init script. The separate native fence gate
// continues to test actual Chromium WebGPU/WebGL2 composited pixels.
const assert=require('node:assert/strict');
const {installStudioGpuFence,studioFailureDiagnostics,installStudioFreeTracing}=require('./studio-gpu-fence.cjs');

(async()=>{
  let configureCalls=0,unconfigureCalls=0,destroyCalls=0,studioFreeCalls=0,gpuCanvasFreeCalls=0,fenceCalls=0,noticeCallback;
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
    unconfigure(token){
      assert(this instanceof GPUCanvasContext);
      unconfigureCalls++;
      if(token==='fail')throw originalFailure;
      this.config=undefined;
      return token;
    }
  };
  globalThis.GPUDevice=class extends EventTarget {
    constructor(){
      super();
      this.queue={onSubmittedWorkDone:async()=>{fenceCalls++;}};
      this.lost=new Promise(resolve=>{this.lose=resolve;});
    }
    destroy(token){
      assert(this instanceof GPUDevice);
      destroyCalls++;
      if(token==='fail')throw originalFailure;
      this.lose({reason:'destroyed',message:'explicit destroy control'});
      return token;
    }
  };
  const makeDevice=()=>new GPUDevice();
  const descriptorFlags=(proto,method)=>{
    const {writable,configurable,enumerable}=Object.getOwnPropertyDescriptor(proto,method);
    return {writable,configurable,enumerable};
  };
  const beforeConfigure=descriptorFlags(GPUCanvasContext.prototype,'configure');
  const beforeDestroy=descriptorFlags(GPUDevice.prototype,'destroy');
  const page={addInitScript:async fn=>fn(),evaluate:async fn=>fn()};
  await installStudioGpuFence(page);
  domReady();
  assert.deepEqual(descriptorFlags(GPUCanvasContext.prototype,'configure'),beforeConfigure);
  assert.deepEqual(descriptorFlags(GPUDevice.prototype,'destroy'),beforeDestroy);
  const absent=await installStudioFreeTracing(page);
  assert.equal(absent.studioFree,'unavailable');
  assert.equal(absent.gpuCanvasFree,'unavailable');
  globalThis.wasm_bindgen={
    Studio:class {
      free(a,b){
        assert(this instanceof wasm_bindgen.Studio);
        studioFreeCalls++;
        if(a==='fail')throw originalFailure;
        return [a,b];
      }
    },
    GpuCanvas:class {
      free(a,b){
        assert(this instanceof wasm_bindgen.GpuCanvas);
        gpuCanvasFreeCalls++;
        if(a==='fail')throw originalFailure;
        return [a,b];
      }
    }
  };
  const installed=await installStudioFreeTracing(page);
  assert.deepEqual(installed,{deviceDestroy:'installed',canvasConfigure:'installed',
    canvasUnconfigure:'installed',studioFree:'installed',gpuCanvasFree:'installed'});
  const once=wasm_bindgen.GpuCanvas.prototype.free;
  assert.deepEqual(await installStudioFreeTracing(page),installed);
  assert.equal(wasm_bindgen.GpuCanvas.prototype.free,once);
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
  assert.deepEqual(snapshot.events.map(e=>e.kind),['canvas-configure-call','configured',
    'canvas-configure-call','configured','canvas-configure-call','uncaptured-error','notice','device-lost']);
  assert.equal(snapshot.contextCount,1);
  assert.equal(snapshot.callCounts['canvas-configure-call'],3);
  assert.equal(snapshot.firstCalls['canvas-configure-call'].context,1);
  assert.equal(snapshot.firstCalls['canvas-configure-call'].previousDevice,null);
  assert.equal(snapshot.events[2].previousDevice,1);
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
  // Exact delegation, including the original thrown object and extra arguments.
  const studio=new wasm_bindgen.Studio(),canvas=new wasm_bindgen.GpuCanvas();
  assert.deepEqual(studio.free('old scene',17),['old scene',17]);
  assert.throws(()=>studio.free('fail'),e=>e===originalFailure);
  assert.deepEqual(canvas.free('old renderer',19),['old renderer',19]);
  assert.throws(()=>canvas.free('fail'),e=>e===originalFailure);
  assert.equal(studioFreeCalls,2);
  assert.equal(gpuCanvasFreeCalls,2);
  assert.throws(()=>context.unconfigure('fail'),e=>e===originalFailure);
  assert.equal(context.unconfigure('unconfigure result'),'unconfigure result');
  assert.equal(unconfigureCalls,2);
  const replacement=makeDevice();
  context.configure({device:replacement,format:'bgra8unorm'});
  assert.throws(()=>replacement.destroy('fail'),e=>e===originalFailure);
  assert.equal(replacement.destroy('destroy result'),'destroy result');
  await Promise.resolve();
  snapshot=await studioFailureDiagnostics(page);
  assert.equal(destroyCalls,2);
  assert.equal(snapshot.callCounts['device-destroy-call'],2);
  assert.equal(snapshot.callCounts['canvas-unconfigure-call'],2);
  assert.equal(snapshot.callCounts['studio-free-call'],2);
  assert.equal(snapshot.callCounts['gpu-canvas-free-call'],2);
  for(const kind of ['studio-free-returned','gpu-canvas-free-returned','canvas-unconfigure-returned','device-destroy-returned']){
    assert.equal(snapshot.events.filter(e=>e.kind===kind).length,1);
  }
  const destroy=snapshot.events.filter(e=>e.kind==='device-destroy-call').at(-1);
  const destroyed=snapshot.events.filter(e=>e.kind==='device-lost').at(-1);
  assert.equal(destroy.device,2);
  assert.equal(destroy.state.preset,'6');
  assert.equal(destroy.state.gpu.serial,19);
  assert.equal(destroy.state.engine,'cpu');
  assert.equal(typeof destroy.stack,'string');
  assert(destroy.index<destroyed.index);
  assert.deepEqual(snapshot.hooks,installed);
  assert.equal(snapshot.deviceCount,2);
  assert.deepEqual(snapshot.events.filter(e=>e.kind==='device-lost').map(e=>[e.device,e.reason]),[[1,'unknown'],[2,'destroyed']]);
  for(let i=0;i<80;i++)replacement.dispatchEvent(uncaptured);
  snapshot=await studioFailureDiagnostics(page);
  assert.equal(snapshot.events.length,64);
  assert(snapshot.dropped>0);
  assert.equal(snapshot.firstError.device,1);
  assert.equal(snapshot.firstLoss.device,1);
  assert.equal(snapshot.firstCalls['device-destroy-call'].device,2);
  assert.equal(snapshot.firstCalls['studio-free-call'].state.gpu.serial,19);
  assert.deepEqual(await installStudioFreeTracing({evaluate:async()=>{throw Error('closed');}}),{unavailable:'free trace setup failed'});
  assert.deepEqual(await installStudioFreeTracing({evaluate:()=>new Promise(()=>{})},10),{unavailable:'free trace setup timed out'});
  assert.deepEqual(await studioFailureDiagnostics({evaluate:async()=>{throw Error('closed');}}),{unavailable:'diagnostic snapshot failed'});
  assert.deepEqual(await studioFailureDiagnostics({evaluate:()=>new Promise(()=>{})},10),{unavailable:'diagnostic snapshot timed out'});
  console.log('GPU diagnostic controls: native delegation/fence unchanged, uncaptured default unconsumed, loss and JS lifecycle calls ordered, descriptor and thrown errors preserved, notice/first calls retained, bounded cascade, failed/unresponsive snapshot.');
})().catch(e=>{console.error(e);process.exitCode=1;});
