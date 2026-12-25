#!/usr/bin/env node
// Actual Chromium compatibility simulation: hide only the optional context getter.
// Native configure/destroy/lost, rendering, fences and screenshots remain real.
const {chromium}=require('playwright');
const {createServer}=require('node:http');
const {readFile}=require('node:fs/promises');
const {resolve,extname,sep}=require('node:path');
const root=resolve(process.env.TRIA_PACKAGE_DIR||resolve(__dirname,'../packages/tria-web'));
const baseline=process.argv.includes('--baseline');
const compareIndex=process.argv.indexOf('--compare');const comparison=compareIndex>=0?process.argv[compareIndex+1]:undefined;
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
async function setup({masked,auto,own=false,offscreen=false,locked=false}){
 const proto=GPUCanvasContext.prototype,original=proto.configure,getter=Object.getOwnPropertyDescriptor(proto,'getConfiguration');
 if(typeof getter?.value!=='function')throw Error('control getter absent in this browser');
 const devices=new WeakMap();let configureCount=0;const expectedOwn=new WeakMap();
 const equalDescriptor=(a,b)=>a===b||!!a&&!!b&&['value','get','set','configurable','enumerable','writable'].every(k=>a[k]===b[k]);
 const probeConfigure=function(config){
   if(!equalDescriptor(Object.getOwnPropertyDescriptor(this,'configure'),expectedOwn.get(this)))throw Error('observer not removed before native configure');
   const r=original.call(this,config);devices.set(this,config.device);configureCount++;return r;
 };proto.configure=probeConfigure;
 const invariant=ctx=>{if(proto.configure!==probeConfigure||!equalDescriptor(Object.getOwnPropertyDescriptor(ctx,'configure'),expectedOwn.get(ctx)))throw Error('configure descriptor/prototype changed')};
 if(masked)Object.defineProperty(proto,'getConfiguration',{...getter,value:undefined});
 const {initTria,TriaEngine,GpuRenderer}=await import('/dist/gpu.js');await initTria();
 const e=new TriaEngine(96,96);e.setClearColor([0,0,0,1]);e.scene.addPrimitive('sphere','sphere',e.materials.create({baseColor:[1,0,0,1]}));
 const visibleCanvas=document.querySelector('canvas');const canvas=offscreen?visibleCanvas.transferControlToOffscreen():visibleCanvas;const events=[];
 if(own||locked){
   const ctx=canvas.getContext('webgpu'),method=function(config){return probeConfigure.call(this,config)};
   const descriptor={value:method,writable:false,configurable:!locked,enumerable:true};Object.defineProperty(ctx,'configure',descriptor);expectedOwn.set(ctx,Object.getOwnPropertyDescriptor(ctx,'configure'));
   if(locked){
     const failures=[];for(let j=0;j<2;j++){try{const unexpected=await GpuRenderer.create(canvas,{backend:'webgpu'});unexpected.free();failures.push({code:'unexpected_success'})}catch(err){failures.push({code:err.code,message:err.message})}}
     invariant(ctx);const result={failures,configureCount,descriptorRestored:true};e.dispose();proto.configure=original;Object.defineProperty(proto,'getConfiguration',getter);return result;
   }
 }
 const renderer=await GpuRenderer.create(canvas,{backend:'webgpu',samples:1,autoRestore:auto,onLost:e=>events.push('lost:'+e.code),onRestored:()=>events.push('restored')});
 if(renderer.backend!=='webgpu')throw Error('not real WebGPU');
 const ctx=canvas.getContext('webgpu'),first=devices.get(ctx);
 if(!first||typeof ctx.getConfiguration!==(masked?'undefined':'function'))throw Error('native configure instrumentation failed');
 if(!masked&&ctx.getConfiguration().device!==first)throw Error('getter and configure observation differ');invariant(ctx);
 let fenced=0;
 const raf=()=>new Promise(r=>requestAnimationFrame(r));
 const pause=ms=>new Promise(r=>setTimeout(r,ms));
 const draw=async()=>{const d=devices.get(ctx),stats=renderer.render(e);if(stats?.triangles!==528||stats.drawCalls!==1)throw Error('sphere draw failed');await d.queue.onSubmittedWorkDone();fenced++;await raf();await raf();invariant(ctx);return stats};
 const renderResult=()=>{try{return {stats:renderer.render(e)}}catch(err){return{code:err.code,message:err.message}}};
 globalThis.audit={
   async first(){return{stats:await draw(),fenced,configureCount,events:[...events],getterType:typeof ctx.getConfiguration}},
   async lose(){
    first.destroy();const loss=await first.lost;await raf();await raf();await pause(50);
    const immediate=renderResult(),state=renderer.state;
    let restore=null;
    if(!auto){try{await renderer.restore();restore='resolved'}catch(err){restore=err.code||String(err)}}
    else{
      const deadline=performance.now()+10000;
      while(renderer.state==='restoring'&&performance.now()<deadline)await pause(16);
      // A ready renderer that never observed loss must not be silently declared recovered.
      await pause(200);
    }
    const sameDevice=devices.get(ctx)===first;
    const result={lossReason:loss.reason,lossMessage:loss.message,immediate,stateImmediately:state,stateAfter:renderer.state,restore,events:[...events],sameDevice,configureCount,fenced};
    if(!sameDevice&&renderer.state==='ready')result.recoveredStats=await draw();
    else{result.follow=renderResult();await pause(100);result.followState=renderer.state;result.events=[...events]}
    result.fenced=fenced;invariant(ctx);result.descriptorRestored=true;return result;
   },
   free(){renderer.free();e.dispose();proto.configure=original;Object.defineProperty(proto,'getConfiguration',getter)}
 };
 return renderer.label;
}
// A second live owner and a delayed same-canvas restore exercise the scoped
// observer where global configure hooks would be especially dangerous.
async function setupIsolation(kind){
 const proto=GPUCanvasContext.prototype,original=proto.configure,getter=Object.getOwnPropertyDescriptor(proto,'getConfiguration');
 if(typeof getter?.value!=='function')throw Error('control getter absent');
 const configured=new WeakMap(),counts=new WeakMap();
 const check=(ok,msg)=>{if(!ok)throw Error(msg)};
 const hook=function(config){
   check(!Object.hasOwn(this,'configure'),'observer not removed before native configure');
   const result=original.call(this,config);configured.set(this,config.device);counts.set(this,(counts.get(this)||0)+1);return result;
 };proto.configure=hook;Object.defineProperty(proto,'getConfiguration',{...getter,value:undefined});
 const {initTria,TriaEngine,GpuRenderer}=await import('/dist/gpu.js');await initTria();
 const e=new TriaEngine(96,96);e.setClearColor([0,0,0,1]);e.scene.addPrimitive('sphere','sphere',e.materials.create({baseColor:[1,0,0,1]}));
 const canvas=document.querySelector('canvas');canvas.id='a';let other,ctxA,ctxB,a,b,release,originalRequest,pending;const eventsA=[],eventsB=[];let fenced=0;
 const options=(events,auto=false)=>({backend:'webgpu',samples:1,autoRestore:auto,onLost:e=>events.push('lost:'+e.code),onRestored:()=>events.push('restored')});
 const invariant=ctx=>check(proto.configure===hook&&!Object.hasOwn(ctx,'configure'),'context or prototype was left instrumented');
 const delay=ms=>new Promise(r=>setTimeout(r,ms)),raf=()=>new Promise(r=>requestAnimationFrame(r));
 const wait=async(test,label)=>{const deadline=performance.now()+15000;while(!test()){check(performance.now()<deadline,'timeout '+label);await delay(16)}};
 const draw=async(renderer,ctx)=>{check(renderer.backend==='webgpu','backend changed');const d=configured.get(ctx);check(!!d,'no actual configured device');const stats=renderer.render(e);check(stats?.triangles===528&&stats.drawCalls===1,'draw did not complete');await d.queue.onSubmittedWorkDone();fenced++;await raf();await raf();invariant(ctx);return stats};
 const lose=async d=>{d.destroy();const info=await d.lost;check(info.reason==='destroyed','native loss missing');await raf();await raf();return info.reason};
 let firstA,firstB,countBeforeRelease;
 if(kind==='two_canvas'){
   canvas.width=0;canvas.height=0;
   other=document.createElement('canvas');other.id='b';other.width=96;other.height=96;document.body.append(other);
   a=await GpuRenderer.create(canvas,options(eventsA));ctxA=canvas.getContext('webgpu');invariant(ctxA);
   check(a.render(e)===null&&!configured.has(ctxA),'zero-size open configured the canvas');
   b=await GpuRenderer.create(other,options(eventsB));ctxB=other.getContext('webgpu');invariant(ctxB);
   await draw(b,ctxB);firstB=configured.get(ctxB);
   check(!configured.has(ctxA),'other canvas configured suspended owner');
   a.resize(96,96);firstA=configured.get(ctxA);check(firstA&&firstA!==firstB,'two owners unexpectedly share device');
   await draw(a,ctxA);await draw(b,ctxB);
 }else{
   a=await GpuRenderer.create(canvas,options(eventsA,true));ctxA=canvas.getContext('webgpu');firstA=configured.get(ctxA);await draw(a,ctxA);
 }
 globalThis.isolation={
   initial(){return{kind,fenced,countA:counts.get(ctxA)||0,countB:ctxB?counts.get(ctxB)||0:0,eventsA:[...eventsA],eventsB:[...eventsB]}},
   async recover(){
     const loss=await lose(firstA);
     if(kind==='two_canvas'){
       let code;try{a.render(e)}catch(err){code=err.code}check(code==='device_lost'&&a.state==='lost','manual loss missing');
       check(configured.get(ctxB)===firstB,'other canvas device changed');await draw(b,ctxB);
       await a.restore();check(configured.get(ctxA)!==firstA,'restored owner reused destroyed device');await draw(a,ctxA);await draw(b,ctxB);
       check(configured.get(ctxB)===firstB&&eventsB.length===0,'other canvas was affected');
       check(eventsA.join(',')==='lost:device_lost,restored','wrong callback order');
       return{kind,loss,fenced,countA:counts.get(ctxA),countB:counts.get(ctxB),eventsA:[...eventsA],eventsB:[...eventsB],otherDevicePreserved:true,descriptorRestored:true};
     }
     let entered=false;const gate=new Promise(r=>{release=r});originalRequest=GPUAdapter.prototype.requestDevice;
     GPUAdapter.prototype.requestDevice=async function(...args){GPUAdapter.prototype.requestDevice=originalRequest;entered=true;await gate;return originalRequest.apply(this,args)};
     check(a.render(e)===null,'expected auto restoration');pending=a.restore().then(()=> 'unexpected_success',err=>err.code);
     await wait(()=>entered,'delayed replacement request');const countBefore=counts.get(ctxA);a.free();
     b=await GpuRenderer.create(canvas,options(eventsB));firstB=configured.get(ctxA);check(firstB!==firstA,'replacement owner reused destroyed device');await draw(b,ctxA);countBeforeRelease=counts.get(ctxA);
     check(countBeforeRelease===countBefore+1,'delayed old owner configured unexpectedly');
     return{kind,loss,fenced,countBefore,countBeforeRelease,eventsA:[...eventsA],eventsB:[...eventsB],descriptorRestored:true};
   },
   async finishHandover(){release();const code=await pending;check(code==='freed','old owner resolved restoration');check(configured.get(ctxA)===firstB&&counts.get(ctxA)===countBeforeRelease,'old owner rebound shared canvas');await draw(b,ctxA);await draw(b,ctxA);return{code,fenced,countA:counts.get(ctxA),eventsA:[...eventsA],eventsB:[...eventsB],otherDevicePreserved:true,descriptorRestored:true}},
   cleanup(){release?.();if(originalRequest)GPUAdapter.prototype.requestDevice=originalRequest;b?.free();a?.free();e.dispose();proto.configure=original;Object.defineProperty(proto,'getConfiguration',getter)}
 };
}
async function picture(page,selector='canvas'){const png=await page.locator(selector).screenshot();return page.evaluate(async b64=>{
 const im=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:'image/png'}));const c=new OffscreenCanvas(im.width,im.height).getContext('2d');c.drawImage(im,0,0);im.close();const {width,height}=c.canvas;const x=c.getImageData(0,0,width,height).data;let covered=0,red=0;for(let i=0;i<x.length;i+=4){if(x[i]||x[i+1]||x[i+2])covered++;if(x[i]>x[i+1]+20&&x[i]>x[i+2]+20)red++}const sha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',x)),v=>v.toString(16).padStart(2,'0')).join('');return {width,height,covered,red,sha256};
 },png.toString('base64'))}
async function main(){const server=createServer(async(req,res)=>{const path=new URL(req.url,'http://localhost').pathname;if(path==='/')return res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><style>body{margin:0;display:flex}</style><canvas width=96 height=96></canvas>');const file=resolve(root,'.'+path);if(!['dist','wasm'].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();try{res.writeHead(200,{'Content-Type':({'.js':'text/javascript','.wasm':'application/wasm'})[extname(file)]||'application/octet-stream'}).end(await readFile(file))}catch{res.writeHead(404).end()}});await new Promise((r,fail)=>{server.once('error',fail);server.listen(0,'127.0.0.1',r)});let browser;const cases=[];const reference=comparison?JSON.parse(await readFile(comparison,'utf8')):null;
 try{browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan','--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface']});
 const lossCases=[[false,false],[false,true],[true,false],[true,true]];if(!baseline){lossCases.push([true,false,true,false],[true,false,false,true]);}
 for(const [masked,auto,own=false,offscreen=false] of lossCases){
   const context=await browser.newContext({viewport:{width:128,height:128},deviceScaleFactor:1});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));try{
     await page.goto('http://127.0.0.1:'+server.address().port);const label=await page.evaluate(setup,{masked,auto,own,offscreen});const first=await page.evaluate(()=>audit.first());const initial=await picture(page);check(initial.red>50&&initial.covered>50&&first.fenced===1,'positive visible sphere control failed');const loss=await page.evaluate(()=>audit.lose());const after=loss.recoveredStats?await picture(page):null;
     const item={masked,auto,own,offscreen,label,first,initial,loss,after,errors};cases.push(item);check(loss.lossReason==='destroyed','actual native device destruction not reported');
     if(!masked||!baseline){check(!loss.sameDevice&&loss.stateAfter==='ready'&&loss.events.join(',')==='lost:device_lost,restored'&&loss.fenced===2,'recovery control failed '+JSON.stringify(loss));check(after?.sha256===initial.sha256,'recovered screenshot differs');check(auto?loss.immediate.stats===null:loss.immediate.code==='device_lost','loss contract failed')}
     else{check(loss.sameDevice&&loss.stateAfter==='ready'&&loss.events.length===0,'getter-absent baseline does not reproduce expected defect '+JSON.stringify(loss));check(!loss.recoveredStats&&loss.fenced===1&&loss.immediate.stats?.triangles===528&&loss.follow.stats?.triangles===528,'masked false-success baseline differs');if(!auto)check(loss.restore==='resolved','masked restore no-op not reproduced')}
     if(reference&&!own&&!offscreen){const before=reference.cases.find(c=>c.masked===masked&&c.auto===auto);check(before?.initial.sha256===initial.sha256,'initial baseline image differs');}
     check(!errors.length,'browser page error: '+errors.join('; '));await page.evaluate(()=>audit.free());
   }finally{await context.close()}
 }
 if(!baseline){
   const context=await browser.newContext({viewport:{width:128,height:128},deviceScaleFactor:1});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
   try{await page.goto('http://127.0.0.1:'+server.address().port);const result=await page.evaluate(setup,{masked:true,auto:false,locked:true});cases.push({kind:'locked_configure',result,errors});check(result.configureCount===0&&result.descriptorRestored&&result.failures.length===2&&result.failures.every(e=>e.code==='gpu_error'&&e.message.includes('canvas configure method cannot be observed')),'locked descriptor failure not typed/retryable '+JSON.stringify(result));check(!errors.length,'locked page errors '+errors.join('; '))}finally{await context.close()}
   for(const kind of ['two_canvas','handover']){
     const context=await browser.newContext({viewport:{width:240,height:128},deviceScaleFactor:1});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
     try{await page.goto('http://127.0.0.1:'+server.address().port);await page.evaluate(setupIsolation,kind);const start=await page.evaluate(()=>isolation.initial());const initialA=await picture(page,'#a'),initialB=kind==='two_canvas'?await picture(page,'#b'):null;
       check(initialA.red>50&&(!initialB||initialB.red>50),'isolation initial image blank');const recovered=await page.evaluate(()=>isolation.recover());const afterA=await picture(page,'#a'),afterB=kind==='two_canvas'?await picture(page,'#b'):null;
       let finish=null,finalA=null;if(kind==='handover'){finish=await page.evaluate(()=>isolation.finishHandover());finalA=await picture(page,'#a');check(finish.code==='freed'&&finish.countA===recovered.countBeforeRelease&&finish.otherDevicePreserved&&finalA.sha256===initialA.sha256,'handover changed active owner')}
       else check(start.countA===1&&start.countB===1&&recovered.countA===2&&recovered.countB===1&&recovered.otherDevicePreserved&&afterB.sha256===initialB.sha256,'two canvas isolation failed');
       check(afterA.sha256===initialA.sha256,'isolation recovered image differs');check(!errors.length,'isolation page error '+errors.join('; '));cases.push({kind,start,initialA,initialB,recovered,afterA,afterB,finish,finalA,errors});await page.evaluate(()=>isolation.cleanup());
     }finally{await context.close()}
   }
 }
 console.log(JSON.stringify({pass:true,baseline,browser:browser.version(),profile:'software Vulkan WebGPU',cases},null,2));
 }catch(error){console.error(JSON.stringify({pass:false,baseline,browser:browser?.version(),error:error.message,cases},null,2));process.exitCode=1}finally{await browser?.close();await new Promise(r=>server.close(r))}
}main().catch(e=>{console.error(e);process.exitCode=1});
