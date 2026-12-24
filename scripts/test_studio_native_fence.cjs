const {chromium}=require('playwright'),http=require('node:http'),assert=require('node:assert/strict');
const {installStudioGpuFence,awaitStudioGpuFence,studioFrameState}=require('./studio-gpu-fence.cjs');
(async()=>{const server=http.createServer((q,r)=>r.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><output id=backend></output><canvas id=gpu width=64 height=64></canvas>'));await new Promise(r=>server.listen(0,'127.0.0.1',r));try{
for(const mode of ['configured-device','configuration-observer','webgl2']){
 const flags=mode==='webgl2'?['--ignore-gpu-blocklist','--use-gl=angle','--use-angle=swiftshader']:['--use-angle=vulkan','--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface'];
 const b=await chromium.launch({executablePath:process.env.CHROME_BIN,args:['--enable-unsafe-webgpu','--enable-unsafe-swiftshader',...flags]});try{const p=await b.newPage({viewport:{width:120,height:120}});await installStudioGpuFence(p);
 if(mode==='configuration-observer')await p.addInitScript(()=>{Object.defineProperty(GPUCanvasContext.prototype,'getConfiguration',{value:undefined,configurable:true})});
 await p.goto('http://127.0.0.1:'+server.address().port);
 const backend=await p.evaluate(async mode=>{
  const c=document.getElementById('gpu');const glMode=mode==='webgl2';const backend=glMode?'WebGL2 control':'WebGPU control';
  if(glMode){const gl=c.getContext('webgl2');gl.clearColor(1,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT)}
  else {const a=await navigator.gpu.requestAdapter();const d=await a.requestDevice();const cctx=c.getContext('webgpu');cctx.configure({device:d,format:navigator.gpu.getPreferredCanvasFormat()});const en=d.createCommandEncoder();const pass=en.beginRenderPass({colorAttachments:[{view:cctx.getCurrentTexture().createView(),clearValue:{r:1,g:0,b:0,a:1},loadOp:'clear',storeOp:'store'}]});pass.end();d.queue.submit([en.finish()]);if(mode==='configuration-observer'&&typeof cctx.getConfiguration!=='undefined')throw Error('fallback not active')}
  c.dataset.renderedScene='0';c.dataset.renderSerial='1';document.getElementById('backend').textContent=backend;return backend
 },mode);
 const result=await awaitStudioGpuFence(p,'gpu',0,backend,1);assert.equal(result.kind,mode==='webgl2'?'webgl2':'webgpu');
 const bytes=await p.locator('#gpu').screenshot();const pixel=await p.evaluate(async s=>{const im=await createImageBitmap(new Blob([Uint8Array.from(atob(s),c=>c.charCodeAt(0))],{type:'image/png'}));const c=new OffscreenCanvas(64,64).getContext('2d');c.drawImage(im,0,0);return [...c.getImageData(32,32,1,1).data]},bytes.toString('base64'));
 assert.deepEqual(pixel,[255,0,0,255]);console.log(JSON.stringify({mode,browser:b.version(),result,pixel,state:await studioFrameState(p,'gpu')}));
 }finally{await b.close()}}
}finally{server.close()}})().catch(e=>{console.error(e);process.exitCode=1})
