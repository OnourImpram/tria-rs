// Independent raw WebGPU clear/queue/readback/canvas compositor diagnostic.
// The native texture readback is diagnostic only: screenshots of visible pixels
// remain mandatory, both here and separately in all Studio scene gates.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const http=require('node:http');
const {mkdirSync,writeFileSync}=require('node:fs');
const {resolve}=require('node:path');
const {browserLaunchOptions}=require('./browser-launch.cjs');
const out=resolve(process.argv[2]||'dist/raw-webgpu-compositor');
const launch=browserLaunchOptions('chromium',process.platform,process.env);
const html='<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#fff}canvas{display:block}</style><canvas id="raw" width="160" height="120"></canvas>';
function listening(){
  return new Promise((yes,no)=>{
    const server=http.createServer((req,res)=>{res.writeHead(200,{'Content-Type':'text/html'});res.end(html);});
    server.on('error',no);server.listen(0,'127.0.0.1',()=>yes(server));
  });
}
async function bounded(promise,ms=30000){
  let id;try{return await Promise.race([promise,new Promise((_,reject)=>{id=setTimeout(()=>reject(new Error('Raw WebGPU operation timed out')),ms);})]);}
  finally{clearTimeout(id);}
}
(async()=>{
  mkdirSync(out,{recursive:true});
  const report={profile:launch.profile,mode:launch.mode,headless:launch.options.headless,args:launch.options.args||[],status:'failed'};
  let server,browser;
  try{
    server=await listening();
    browser=await chromium.launch(launch.options);
    report.browserVersion=browser.version();
    const page=await browser.newPage({viewport:{width:320,height:240}});
    await page.goto('http://127.0.0.1:'+server.address().port);
    report.native=await bounded(page.evaluate(async()=>{
      if(!navigator.gpu)throw new Error('Raw page has no WebGPU');
      const adapter=await navigator.gpu.requestAdapter();
      if(!adapter)throw new Error('Raw page has no WebGPU adapter');
      const device=await adapter.requestDevice();
      const canvas=document.getElementById('raw'),ctx=canvas.getContext('webgpu');
      if(!ctx)throw new Error('No raw WebGPU canvas context');
      const format=navigator.gpu.getPreferredCanvasFormat();
      ctx.configure({device,format,alphaMode:'opaque',usage:GPUTextureUsage.RENDER_ATTACHMENT|GPUTextureUsage.COPY_SRC});
      const buffer=device.createBuffer({size:256,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
      // Clear the actual canvas swapchain and copy one pixel before presenting.
      const texture=ctx.getCurrentTexture();
      const encoder=device.createCommandEncoder();
      const pass=encoder.beginRenderPass({colorAttachments:[{view:texture.createView(),loadOp:'clear',storeOp:'store',
        clearValue:{r:1,g:0,b:0,a:1}}]});
      pass.end();
      encoder.copyTextureToBuffer({texture},{buffer,bytesPerRow:256,rowsPerImage:1},{width:1,height:1,depthOrArrayLayers:1});
      const started=performance.now();
      device.queue.submit([encoder.finish()]);
      await device.queue.onSubmittedWorkDone();
      const queueMs=performance.now()-started;
      await buffer.mapAsync(GPUMapMode.READ);
      const bytes=Array.from(new Uint8Array(buffer.getMappedRange()).slice(0,4));
      buffer.unmap();buffer.destroy();
      const rgba=format.startsWith('bgra')?[bytes[2],bytes[1],bytes[0],bytes[3]]:bytes;
      await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
      const info=adapter.info||{};
      // Retain this native device and context until after the actual screenshot.
      globalThis.rawDiagnosticDevice=device;
      globalThis.rawDiagnosticContext=ctx;
      return {format,rgba,queueMs,adapter:{vendor:info.vendor||'',architecture:info.architecture||'',description:info.description||''}};
    }));
    if(process.env.TRIA_RAW_FLAT_CONTROL==='1')await page.locator('#raw').evaluate(canvas=>{canvas.style.opacity='0';});
    const png=await page.locator('#raw').screenshot({path:resolve(out,'raw-red.png')});
    report.composited=await bounded(page.evaluate(async b64=>{
      const image=new Image();image.src='data:image/png;base64,'+b64;await image.decode();
      const canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;
      const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(image,0,0);
      const rgba=ctx.getImageData(0,0,canvas.width,canvas.height).data;
      let red=0;for(let i=0;i<rgba.length;i+=4)if(rgba[i]>=245&&rgba[i+1]<=10&&rgba[i+2]<=10&&rgba[i+3]>=245)red++;
      return {width:canvas.width,height:canvas.height,redFraction:red/(rgba.length/4),pixel:[...rgba.subarray(0,4)]};
    },png.toString('base64')));
    assert.deepEqual(report.native.rgba,[255,0,0,255],'Native canvas texture clear/readback did not return red');
    assert(report.composited.redFraction>=.99,'Raw visible WebGPU canvas is not red: '+JSON.stringify(report.composited));
    report.status='passed';
  }catch(error){report.error=String(error);process.exitCode=1;}
  finally{
    try{
      writeFileSync(resolve(out,'raw-webgpu-report.json'),JSON.stringify(report,null,2)+'\n');
      console.log(JSON.stringify(report,null,2));
    }finally{
      try{if(browser)await browser.close();}
      finally{if(server)server.close();}
    }
  }
})().catch(error=>{console.error(error);process.exitCode=1});
