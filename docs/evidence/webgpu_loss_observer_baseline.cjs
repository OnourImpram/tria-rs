#!/usr/bin/env node
// Actual Chromium compatibility simulation: hide only the optional context getter.
// Native configure/destroy/lost, rendering, fences and screenshots remain real.
const {chromium}=require('playwright');
const {createServer}=require('node:http');
const {readFile}=require('node:fs/promises');
const {resolve,extname,sep}=require('node:path');
const root=resolve(process.env.TRIA_PACKAGE_DIR||resolve(__dirname,'packages/tria-web'));
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
async function setup({masked,auto}){
 const proto=GPUCanvasContext.prototype,original=proto.configure,getter=Object.getOwnPropertyDescriptor(proto,'getConfiguration');
 if(typeof getter?.value!=='function')throw Error('control getter absent in this browser');
 const devices=new WeakMap();let configureCount=0;
 proto.configure=function(config){const r=original.call(this,config);devices.set(this,config.device);configureCount++;return r};
 if(masked)Object.defineProperty(proto,'getConfiguration',{...getter,value:undefined});
 const {initTria,TriaEngine,GpuRenderer}=await import('/dist/gpu.js');await initTria();
 const e=new TriaEngine(96,96);e.setClearColor([0,0,0,1]);e.scene.addPrimitive('sphere','sphere',e.materials.create({baseColor:[1,0,0,1]}));
 const canvas=document.querySelector('canvas');const events=[];
 const renderer=await GpuRenderer.create(canvas,{backend:'webgpu',samples:1,autoRestore:auto,onLost:e=>events.push('lost:'+e.code),onRestored:()=>events.push('restored')});
 if(renderer.backend!=='webgpu')throw Error('not real WebGPU');
 const ctx=canvas.getContext('webgpu'),first=devices.get(ctx);
 if(!first||typeof ctx.getConfiguration!==(masked?'undefined':'function'))throw Error('native configure instrumentation failed');
 if(!masked&&ctx.getConfiguration().device!==first)throw Error('getter and configure observation differ');
 let fenced=0;
 const raf=()=>new Promise(r=>requestAnimationFrame(r));
 const pause=ms=>new Promise(r=>setTimeout(r,ms));
 const draw=async()=>{const d=devices.get(ctx),stats=renderer.render(e);if(stats?.triangles!==528||stats.drawCalls!==1)throw Error('sphere draw failed');await d.queue.onSubmittedWorkDone();fenced++;await raf();await raf();return stats};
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
    result.fenced=fenced;return result;
   },
   free(){renderer.free();e.dispose();proto.configure=original;Object.defineProperty(proto,'getConfiguration',getter)}
 };
 return renderer.label;
}
async function picture(page){const png=await page.locator('canvas').screenshot();return page.evaluate(async b64=>{
 const im=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:'image/png'}));const c=new OffscreenCanvas(im.width,im.height).getContext('2d');c.drawImage(im,0,0);im.close();const {width,height}=c.canvas;const x=c.getImageData(0,0,width,height).data;let covered=0,red=0;for(let i=0;i<x.length;i+=4){if(x[i]||x[i+1]||x[i+2])covered++;if(x[i]>x[i+1]+20&&x[i]>x[i+2]+20)red++}const sha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',x)),v=>v.toString(16).padStart(2,'0')).join('');return {width,height,covered,red,sha256};
 },png.toString('base64'))}
async function main(){const server=createServer(async(req,res)=>{const path=new URL(req.url,'http://localhost').pathname;if(path==='/')return res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><style>body{margin:0}</style><canvas width=96 height=96></canvas>');const file=resolve(root,'.'+path);if(!['dist','wasm'].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();try{res.writeHead(200,{'Content-Type':({'.js':'text/javascript','.wasm':'application/wasm'})[extname(file)]||'application/octet-stream'}).end(await readFile(file))}catch{res.writeHead(404).end()}});await new Promise((r,fail)=>{server.once('error',fail);server.listen(0,'127.0.0.1',r)});let browser;const cases=[];
 try{browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan','--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface']});
 for(const [masked,auto] of [[false,false],[false,true],[true,false],[true,true]]){
   const context=await browser.newContext({viewport:{width:128,height:128},deviceScaleFactor:1});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));try{
     await page.goto('http://127.0.0.1:'+server.address().port);const label=await page.evaluate(setup,{masked,auto});const first=await page.evaluate(()=>audit.first());const initial=await picture(page);check(initial.red>50&&initial.covered>50&&first.fenced===1,'positive visible sphere control failed');const loss=await page.evaluate(()=>audit.lose());const after=loss.recoveredStats?await picture(page):null;
     const item={masked,auto,label,first,initial,loss,after,errors};cases.push(item);check(loss.lossReason==='destroyed','actual native device destruction not reported');
     if(!masked){check(!loss.sameDevice&&loss.stateAfter==='ready'&&loss.events.join(',')==='lost:device_lost,restored'&&loss.fenced===2,'unmasked recovery control failed '+JSON.stringify(loss));check(after?.sha256===initial.sha256,'unmasked recovered screenshot differs');check(auto?loss.immediate.stats===null:loss.immediate.code==='device_lost','unmasked loss contract failed')}
     else{check(loss.sameDevice&&loss.stateAfter==='ready'&&loss.events.length===0,'getter-absent baseline does not reproduce expected defect '+JSON.stringify(loss));check(!loss.recoveredStats&&loss.fenced===1,'masked device unexpectedly recovered')}
     await page.evaluate(()=>audit.free());
   }finally{await context.close()}
 }
 console.log(JSON.stringify({pass:true,browser:browser.version(),profile:'software Vulkan WebGPU',cases},null,2));
 }catch(error){console.error(JSON.stringify({pass:false,browser:browser?.version(),error:error.message,cases},null,2));process.exitCode=1}finally{await browser?.close();await new Promise(r=>server.close(r))}
}main().catch(e=>{console.error(e);process.exitCode=1});
