#!/usr/bin/env node
// R20 diagnostic only, not a production hook. Distinguishes synchronous
// pre-observer loss timing from a sustained false-ready or unrecoverable device.
const { chromium } = require('playwright');
const { createServer } = require('node:http');
const { readFile } = require('node:fs/promises');
const { resolve, extname, sep } = require('node:path');
const root = resolve(process.env.TRIA_PACKAGE_DIR || resolve(__dirname, '../../packages/tria-web'));
const check = (ok, msg) => { if (!ok) throw Error(msg); };

async function setup({preconfigure, masked, auto}) {
  const gp = GPUAdapter.prototype, cp = GPUCanvasContext.prototype;
  const request = gp.requestDevice, configure = cp.configure;
  const getter = Object.getOwnPropertyDescriptor(cp, 'getConfiguration');
  const requested = [], configurations = [], devices = new WeakMap();
  gp.requestDevice = async function(...args) {
    const device = await request.apply(this, args);
    requested.push(device);
    return device;
  };
  cp.configure = function(config) {
    const result = configure.call(this, config);
    devices.set(this, config.device);
    configurations.push({device: config.device, width: this.canvas.width, height: this.canvas.height});
    return result;
  };
  if (masked) Object.defineProperty(cp, 'getConfiguration', {...getter, value: undefined});
  const { initTria, TriaEngine, GpuRenderer } = await import('/dist/gpu.js');
  await initTria();
  const e = new TriaEngine(96,96);
  e.setClearColor([0,0,0,1]);
  e.scene.addPrimitive('sphere','sphere',e.materials.create({baseColor:[1,0,0,1]}));
  const canvas = document.querySelector('canvas');
  canvas.width = preconfigure ? 0 : 96;
  canvas.height = preconfigure ? 0 : 96;
  const events = [];
  const renderer = await GpuRenderer.create(canvas, {backend:'webgpu', samples:1, autoRestore:auto, onLost:e=>events.push('lost:'+e.code), onRestored:()=>events.push('restored')});
  if (renderer.backend!=='webgpu' || requested.length!==1) throw Error('real WebGPU device not available');
  const ctx=canvas.getContext('webgpu'), originalDevice=requested[0];
  if(preconfigure ? configurations.length!==0 : devices.get(ctx)!==originalDevice) throw Error('unexpected initial configuration');
  const delay = ms => new Promise(r=>setTimeout(r,ms));
  const raf = () => new Promise(r=>requestAnimationFrame(r));
  const state = () => ({state:renderer.state, width:renderer.width,height:renderer.height,requests:requested.length,configs:configurations.map(c=>({device:requested.indexOf(c.device),width:c.width,height:c.height})),current:requested.indexOf(devices.get(ctx)),events:[...events]});
  const tryRender = () => {try{return {stats:renderer.render(e)}}catch(err){return {code:err.code,message:err.message}}};
  const tryResize = (w,h) => {try{renderer.resize(w,h);return {ok:true}}catch(err){return {ok:false,code:err.code,message:err.message}}};
  const tryRestore = async () => {try{await renderer.restore();return {ok:true}}catch(err){return {ok:false,code:err.code,message:err.message}}};
  let fenced=0;
  const draw = async () => {
    const device=devices.get(ctx);if(!device||device===originalDevice&&preconfigure)throw Error('not a recovered device');
    const stats=renderer.render(e);if(stats?.triangles!==528||stats.drawCalls!==1)throw Error('visible draw failed');
    await device.queue.onSubmittedWorkDone();fenced++;await raf();await raf();return stats;
  };
  globalThis.audit={
    async initial() {
      let result;
      if(preconfigure){result=tryRender();if(result.stats!==null)throw Error('suspended renderer drew')}
      else result={stats:await draw()};
      return{state:state(),result,fenced};
    },
    async destroyAndResume() {
      originalDevice.destroy();const loss=await originalDevice.lost;await raf();await raf();await delay(50);
      if(loss.reason!=='destroyed')throw Error('actual native device loss missing');
      const destroyed={reason:loss.reason,message:loss.message,state:state()};
      // A hidden owner has not configured anything and thus cannot have obtained
      // its device via the canvas. Document explicit restore before first resume.
      const hiddenRestore=preconfigure?{result:await tryRestore(),state:state()}:null;
      // No await between the positive resize and draw. The lost promise's Wasm
      // listener may legitimately be pending until the next JS microtask.
      const immediateResize=tryResize(preconfigure?96:128,96);
      const immediateRender=tryRender();
      const immediate={resize:immediateResize,render:immediateRender,state:state()};
      // Distinguish same-turn timing from actual sustained failure.
      await Promise.resolve();await raf();await raf();await delay(100);
      const settled=[];
      for(let i=0;i<3;i++){
        if(renderer.state==='restoring')break;
        const current=state();
        if(current.current>0&&renderer.state==='ready')break;
        const result=tryRender();settled.push({result,state:state()});
        if(renderer.state==='lost'||renderer.state==='restoring')break;
        if(renderer.width===0||!immediateResize.ok){const retry=tryResize(96,96);settled.push({resizeRetry:retry,state:state()})}
        await raf();await delay(75);
      }
      const sustainedFalseReady=settled.some(x=>x.state?.current===0&&x.state?.state==='ready'&&x.result?.stats?.triangles===528);
      let manualRestore=null;
      if(!auto) manualRestore=await tryRestore();
      const deadline=performance.now()+15000;
      while(renderer.state==='restoring'&&performance.now()<deadline)await delay(16);
      // Only actual newly configured native device and completed work count as recovery.
      const recovered=renderer.state==='ready'&&devices.get(ctx)&&devices.get(ctx)!==originalDevice;
      let recoveredStats=null;
      if(recovered){renderer.resize(96,96);recoveredStats=await draw()}
      const final=state();
      return{destroyed,hiddenRestore,immediate,settled,sustainedFalseReady,manualRestore,recovered:!!recovered,recoveredStats,final,fenced};
    },
    cleanup(){renderer.free();e.dispose();gp.requestDevice=request;cp.configure=configure;if(masked)Object.defineProperty(cp,'getConfiguration',getter)}
  };
  return renderer.label;
}

async function picture(page) {
  const png=await page.locator('canvas').screenshot();
  return page.evaluate(async b64=>{
    const bitmap=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:'image/png'}));
    const c=new OffscreenCanvas(bitmap.width,bitmap.height).getContext('2d');c.drawImage(bitmap,0,0);bitmap.close();
    const {width,height}=c.canvas,rgba=c.getImageData(0,0,width,height).data;let red=0;
    for(let i=0;i<rgba.length;i+=4)if(rgba[i]>rgba[i+1]+20&&rgba[i]>rgba[i+2]+20)red++;
    return {width,height,red,sha256:Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',rgba)),v=>v.toString(16).padStart(2,'0')).join('')};
  },png.toString('base64'));
}
async function main(){
  const server=createServer(async(req,res)=>{
    const url=new URL(req.url,'http://localhost').pathname;
    if(url==='/')return res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><style>body{margin:0}</style><canvas width=96 height=96></canvas>');
    const file=resolve(root,'.'+url);if(!['dist','wasm'].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
    try{const bytes=await readFile(file);res.writeHead(200,{'Content-Type':({'.js':'text/javascript','.wasm':'application/wasm'})[extname(file)]||'application/octet-stream'}).end(bytes)}catch{res.writeHead(404).end()}
  });await new Promise((r,fail)=>{server.once('error',fail);server.listen(0,'127.0.0.1',r)});
  let browser;const cases=[];let reference=null;
  try{
    browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan','--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface']});
    for(const [preconfigure,masked,auto] of [[false,false,false],[false,false,true],[true,false,false],[true,false,true],[true,true,false],[true,true,true]]){
      const context=await browser.newContext({viewport:{width:160,height:128},deviceScaleFactor:1});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
      try{
        await page.goto('http://127.0.0.1:'+server.address().port);const label=await page.evaluate(setup,{preconfigure,masked,auto});
        const initial=await page.evaluate(()=>audit.initial());const first=preconfigure?null:await picture(page);
        if(first){check(first.red>50,'normal positive visible control blank');reference??=first.sha256;check(first.sha256===reference,'normal controls differ')}
        const result=await page.evaluate(()=>audit.destroyAndResume());const after=result.recovered?await picture(page):null;
        if(after)check(after.red>50&&after.sha256===reference,'recovered image differs from positive control');
        cases.push({preconfigure,masked,auto,label,initial,first,result,after,errors});await page.evaluate(()=>audit.cleanup());
      }finally{await context.close()}
    }
    // Report evidence instead of asserting an unproven bug. A transient
    // same-turn status is not treated as equivalent to sustained failure.
    const sustained=cases.filter(c=>c.result.sustainedFalseReady||!c.result.recovered||!c.after||c.errors.length).map(c=>({preconfigure:c.preconfigure,masked:c.masked,auto:c.auto}));
    console.log(JSON.stringify({probeComplete:true,browser:browser.version(),referenceHash:reference,sustained, cases},null,2));
  }catch(error){console.error(JSON.stringify({probeComplete:false,browser:browser?.version(),error:error.message,cases},null,2));process.exitCode=1}finally{await browser?.close();await new Promise(r=>server.close(r))}
}main().catch(e=>{console.error(e);process.exitCode=1});
