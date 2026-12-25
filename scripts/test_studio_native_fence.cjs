const {chromium}=require('playwright'),http=require('node:http'),assert=require('node:assert/strict');
const {installStudioGpuFence,awaitStudioGpuFence,studioFrameState,studioFailureDiagnostics}=require('./studio-gpu-fence.cjs');
const {nativeFenceLaunchOptions}=require('./browser-launch.cjs');
const {mkdirSync,writeFileSync}=require('node:fs');
const {resolve}=require('node:path');
(async()=>{const server=http.createServer((q,r)=>r.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><output id=backend></output><canvas id=gpu width=64 height=64></canvas>'));await new Promise(r=>server.listen(0,'127.0.0.1',r));try{
for(const mode of ['configured-device','configuration-observer','webgl2']){
 const launch=nativeFenceLaunchOptions(mode,process.platform,process.env);
 const launchEvidence={profile:launch.profile,browserMode:launch.mode,headless:launch.options.headless,args:launch.options.args};
 console.log('Native fence launch:',JSON.stringify({mode,...launchEvidence}));
 const b=await chromium.launch(launch.options);try{const p=await b.newPage({viewport:{width:120,height:120}});await installStudioGpuFence(p);
 if(mode==='configuration-observer')await p.addInitScript(()=>{Object.defineProperty(GPUCanvasContext.prototype,'getConfiguration',{value:undefined,configurable:true})});
 await p.goto('http://127.0.0.1:'+server.address().port);
 const backend=await p.evaluate(async mode=>{
  const c=document.getElementById('gpu');const glMode=mode==='webgl2';const backend=glMode?'WebGL2 control':'WebGPU control';
  if(glMode){const gl=c.getContext('webgl2');gl.clearColor(1,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT)}
  else {const a=await navigator.gpu.requestAdapter();const d=await a.requestDevice();globalThis.__nativeFenceControlDevice=d;const cctx=c.getContext('webgpu');cctx.configure({device:d,format:navigator.gpu.getPreferredCanvasFormat()});const en=d.createCommandEncoder();const pass=en.beginRenderPass({colorAttachments:[{view:cctx.getCurrentTexture().createView(),clearValue:{r:1,g:0,b:0,a:1},loadOp:'clear',storeOp:'store'}]});pass.end();d.queue.submit([en.finish()]);if(mode==='configuration-observer'&&typeof cctx.getConfiguration!=='undefined')throw Error('fallback not active')}
  c.dataset.renderedScene='0';c.dataset.renderSerial='1';document.getElementById('backend').textContent=backend;return backend
 },mode);
 const result=await awaitStudioGpuFence(p,'gpu',0,backend,1);assert.equal(result.kind,mode==='webgl2'?'webgl2':'webgpu');
 const bytes=await p.locator('#gpu').screenshot();const pixel=await p.evaluate(async s=>{const im=await createImageBitmap(new Blob([Uint8Array.from(atob(s),c=>c.charCodeAt(0))],{type:'image/png'}));const c=new OffscreenCanvas(64,64).getContext('2d');c.drawImage(im,0,0);return [...c.getImageData(32,32,1,1).data]},bytes.toString('base64'));
 // Preserve the exact screenshot and actual sampled pixel even on failure.
 // The positive pixel assertion remains mandatory before lifecycle injection.
 const evidence=process.env.TRIA_NATIVE_FENCE_EVIDENCE_DIR;
 if(evidence){
  mkdirSync(evidence,{recursive:true});
  writeFileSync(resolve(evidence,mode+'.png'),bytes);
 }
 console.log('Native fence positive pixel:',JSON.stringify({mode,browser:b.version(),...launchEvidence,result,pixel}));
 assert.deepEqual(pixel,[255,0,0,255]);
 const frameState=await studioFrameState(p,'gpu');
 let diagnostics=await studioFailureDiagnostics(p);
 assert.equal(diagnostics.deviceCount,mode==='webgl2'?0:1);
 assert.equal(diagnostics.firstError,null);
 assert.equal(diagnostics.firstLoss,null);
 if(mode!=='webgl2'){
  assert.equal(diagnostics.hooks.deviceDestroy,'installed');
  assert.equal(diagnostics.hooks.canvasConfigure,'installed');
  assert.equal(diagnostics.hooks.canvasUnconfigure,'installed');
  // Standalone negative controls AFTER the real fenced red screenshot.
  await p.evaluate(async()=>{
   const d=globalThis.__nativeFenceControlDevice;
   const invalid={size:4,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.VERTEX,label:'Tria diagnostic validation control'};
   d.pushErrorScope('validation');
   d.createBuffer(invalid);
   const scoped=await d.popErrorScope();
   if(!(scoped instanceof GPUValidationError))throw Error('invalid buffer control was not rejected');
   d.addEventListener('uncapturederror',event=>{
    globalThis.__nativeFenceUncapturedDefaultPrevented=event.defaultPrevented;
   },{once:true});
   d.createBuffer(invalid);
   d.queue.submit([]);
   await d.queue.onSubmittedWorkDone();
  });
  try{
   await p.waitForFunction(()=>globalThis.__triaStudioGpuDiagnostics().firstError!==null,undefined,{timeout:10000});
  }catch(error){
   console.error('Native negative control snapshot:',JSON.stringify(await studioFailureDiagnostics(p)));
   throw error;
  }
  assert.equal(await p.evaluate(()=>globalThis.__nativeFenceUncapturedDefaultPrevented),false);
  await p.evaluate(async()=>{
   const d=globalThis.__nativeFenceControlDevice;
   d.destroy();
   await d.lost;
  });
  await p.waitForFunction(()=>globalThis.__triaStudioGpuDiagnostics().firstLoss!==null,undefined,{timeout:10000});
  diagnostics=await studioFailureDiagnostics(p);
  assert.equal(diagnostics.firstError.device,1);
  assert.equal(diagnostics.firstError.errorType,'GPUValidationError');
  assert.equal(diagnostics.firstLoss.device,1);
  assert.equal(diagnostics.firstLoss.reason,'destroyed');
  const destroy=diagnostics.firstCalls['device-destroy-call'];
  assert.equal(destroy.device,1);
  assert.equal(destroy.state.gpu.serial,1);
  assert(destroy.index<diagnostics.firstLoss.index);
  assert.equal(diagnostics.callCounts['device-destroy-call'],1);
  // Only in this standalone explicit cleanup control, AFTER the real
  // fenced screenshot and native deliberate destruction.
  await p.evaluate(()=>document.getElementById('gpu').getContext('webgpu').unconfigure());
  diagnostics=await studioFailureDiagnostics(p);
  assert.equal(diagnostics.firstCalls['canvas-unconfigure-call'].device,1);
  assert.equal(diagnostics.callCounts['canvas-unconfigure-call'],1);
  assert(diagnostics.firstCalls['canvas-unconfigure-call'].index>diagnostics.firstLoss.index);
  assert(diagnostics.events.some(event=>event.kind==='canvas-unconfigure-returned'));
 }
 console.log(JSON.stringify({mode,browser:b.version(),...launchEvidence,result,pixel,frameState,diagnostics}));
 }finally{await b.close()}}
}finally{server.close()}})().catch(e=>{console.error(e);process.exitCode=1})
