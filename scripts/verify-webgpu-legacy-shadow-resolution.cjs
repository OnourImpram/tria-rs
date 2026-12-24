#!/usr/bin/env node
// Actual legacy shadow map contract diagnostic. Native physical texture extents,
// exact packed CSM bytes and fenced visible screenshots; no simulated GPU calls.
const {chromium}=require('playwright');
const {createServer}=require('node:http');
const {readFile}=require('node:fs/promises');
const {resolve,extname,sep}=require('node:path');
const root=resolve(process.env.TRIA_PACKAGE_DIR||resolve(__dirname,'../packages/tria-web'));
const baseline=process.argv.includes('--baseline');
const compareIndex=process.argv.indexOf('--compare');
const comparison=compareIndex>=0?process.argv[compareIndex+1]:undefined;
const check=(ok,msg)=>{if(!ok)throw Error(msg)};

async function setup(shadowMapSize){
 const {initTria,TriaEngine,GpuRenderer}=await import('/dist/gpu.js');await initTria();
 const e=new TriaEngine(160,160);e.setClearColor([0,0,0,1]);
 e.camera.lookAt({eye:[0,0,-2],target:[0,0,0]});
 e.lights.setSun([.4,0,-1],[5,5,5]);e.lights.setAmbient([.06,.06,.06]);
 const plane=e.geometries.create({positions:[-1,-1,0,-1,1,0,1,1,0,1,-1,0],normals:[0,0,-1,0,0,-1,0,0,-1,0,0,-1],indices:[0,1,2,0,2,3]});
 const material=e.materials.create({baseColor:[1,1,1,1],doubleSided:true,roughness:1});
 const receiver=e.scene.addMesh('receive',plane,material,{position:[0,0,.85]});
 const caster=e.scene.addMesh('cast',plane,material,{position:[0,0,.1],scale:.17});
 e.scene.setShadows(receiver,{cast:false,receive:true});e.scene.setShadows(caster,{cast:true,receive:false});
 const canvas=document.querySelector('canvas');
 const create=GPUDevice.prototype.createTexture,write=GPUQueue.prototype.writeBuffer;
 let allocations=[],packed=[];
 GPUDevice.prototype.createTexture=function(desc){const tx=create.call(this,desc);if(desc.label?.startsWith('Tria RG slot')&&tx.format==='depth32float'&&tx.depthOrArrayLayers>=4)allocations.push({label:tx.label,width:tx.width,height:tx.height,layers:tx.depthOrArrayLayers,format:tx.format,samples:tx.sampleCount});return tx};
 GPUQueue.prototype.writeBuffer=function(buffer,offset,source,dataOffset=0,size){
   if(buffer.label==='Tria CsmUniformV5'){
     const isView=ArrayBuffer.isView(source),step=isView?source.BYTES_PER_ELEMENT||1:1;
     const b=isView?source.buffer:source,start=(isView?source.byteOffset:0)+dataOffset*step,n=size===undefined?source.byteLength-dataOffset*step:size*step;
     if(offset!==0||n<304)throw Error('unexpected CSM uniform write layout');
     const data=new DataView(b,start,n);
     // 4 mat4 = 256 bytes, 4 split depths = 16, then bias vec4 at 272.
     packed.push({bytes:n,split0:data.getFloat32(256,true),depthBias:data.getFloat32(272,true),normalBias:data.getFloat32(276,true),reciprocalResolution:data.getFloat32(280,true),cascades:data.getFloat32(284,true),worldTexelSize:data.getFloat32(288,true)});
   }
   return write.apply(this,arguments);
 };
 const renderer=await GpuRenderer.create(canvas,{backend:'webgpu',samples:1,shadowMapSize,autoRestore:false});if(renderer.backend!=='webgpu')throw Error('wrong backend');
 const device=canvas.getContext('webgpu').getConfiguration().device;
 const raf=()=>new Promise(r=>requestAnimationFrame(r));
 const toScreen=p=>{const s=e.camera.toScreen(p);return [Math.floor(s.x),Math.floor(s.y)]};
 globalThis.audit={
  async draw(cast){e.scene.setShadows(caster,{cast,receive:false});allocations=[];packed=[];const stats=renderer.render(e);await device.queue.onSubmittedWorkDone();await raf();await raf();return{stats,allocations,packed,samples:[toScreen([-.3,0,.85]),toScreen([-.3,.21,.85]),toScreen([.7,0,.85])]}},
  free(){renderer.free();e.dispose();GPUDevice.prototype.createTexture=create;GPUQueue.prototype.writeBuffer=write;}
 };return renderer.label;
}
async function picture(page,coords){const png=await page.locator('canvas').screenshot();return page.evaluate(async({b64,coords})=>{const bitmap=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:'image/png'}));const ctx=new OffscreenCanvas(bitmap.width,bitmap.height).getContext('2d');ctx.drawImage(bitmap,0,0);bitmap.close();const {width,height}=ctx.canvas,rgba=ctx.getImageData(0,0,width,height).data;let covered=0;for(let i=0;i<rgba.length;i+=4)if(rgba[i]||rgba[i+1]||rgba[i+2])covered++;return{width,height,covered,pixels:coords.map(([x,y])=>Array.from(ctx.getImageData(x,y,1,1).data)),sha256:Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',rgba)),v=>v.toString(16).padStart(2,'0')).join('')};},{b64:png.toString('base64'),coords})}
async function main(){const server=createServer(async(req,res)=>{const url=new URL(req.url,'http://localhost').pathname;if(url==='/')return res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><style>body{margin:0}</style><canvas width=160 height=160></canvas>');const file=resolve(root,'.'+url);if(!['dist','wasm'].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();try{const bytes=await readFile(file);res.writeHead(200,{'Content-Type':({'.js':'text/javascript','.wasm':'application/wasm'})[extname(file)]||'application/octet-stream'}).end(bytes)}catch{res.writeHead(404).end()}});await new Promise((r,fail)=>{server.once('error',fail);server.listen(0,'127.0.0.1',r)});let browser;const results=[];const reference=comparison?JSON.parse(await readFile(comparison,'utf8')):null;
 try{browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan','--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface']});
 for(const shadowMapSize of [0,8,16,32]){const context=await browser.newContext({viewport:{width:192,height:192},deviceScaleFactor:1});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));try{await page.goto('http://127.0.0.1:'+server.address().port);const label=await page.evaluate(setup,shadowMapSize);const cast=await page.evaluate(()=>audit.draw(true));const castImage=await picture(page,cast.samples);const bare=await page.evaluate(()=>audit.draw(false));const bareImage=await picture(page,bare.samples);check(cast.stats.instances===2&&bare.stats.instances===2&&castImage.covered>100,'no visible geometry control');check(cast.packed.length===1&&bare.packed.length===1,'missing exact packed CSM upload');check(bare.packed[0].cascades===0&&bare.stats.shadowDrawCalls===0,'cast-off negative control wrong');if(shadowMapSize===0)check(cast.allocations.length===0&&cast.packed[0].cascades===0&&cast.stats.shadowDrawCalls===0&&castImage.sha256===bareImage.sha256,'shadow off control differs');else check(cast.allocations.length===1&&cast.packed[0].cascades===1&&cast.stats.shadowDrawCalls>0,'no actual directional shadow map');check(!errors.length,errors.join('; '));results.push({shadowMapSize,label,cast,castImage,bare,bareImage,errors});await page.evaluate(()=>audit.free());}finally{await context.close()}}
 const [off,small,min,larger]=results;check(results.every(q=>q.bareImage.sha256===off.bareImage.sha256),'no-cast control differs among renderers');check(min.castImage.sha256!==min.bareImage.sha256&&larger.castImage.sha256!==larger.bareImage.sha256,'positive real shadow controls must affect rendered pixels');
 const mismatch=small.cast.allocations[0].width*small.cast.packed[0].reciprocalResolution!==1;
 check(small.cast.allocations[0].width===16&&small.cast.allocations[0].height===16&&min.cast.allocations[0].width===16&&larger.cast.allocations[0].width===32,'legacy physical sizes differ');
 check(min.cast.packed[0].reciprocalResolution===1/16&&larger.cast.packed[0].reciprocalResolution===1/32,'16/32 positive texel controls differ');
 if(baseline){check(mismatch&&small.cast.packed[0].reciprocalResolution===1/8&&small.castImage.sha256!==min.castImage.sha256,'baseline mismatch not reproduced')}
 else{check(!mismatch&&JSON.stringify(small.cast.packed)===JSON.stringify(min.cast.packed)&&small.castImage.sha256===min.castImage.sha256,'requested 8 and 16 should use identical physical map, packed uniforms and visible RGBA');}
 if(reference){for(const q of results){const prior=reference.results.find(r=>r.shadowMapSize===(q.shadowMapSize===8&&!baseline?16:q.shadowMapSize));check(prior&&JSON.stringify(q.cast.packed)===JSON.stringify(prior.cast.packed)&&JSON.stringify(q.cast.stats)===JSON.stringify(prior.cast.stats)&&q.castImage.sha256===prior.castImage.sha256&&q.bareImage.sha256===prior.bareImage.sha256,'exact baseline pixel/stat/uniform parity failed for '+q.shadowMapSize);}}
 console.log(JSON.stringify({pass:true,probeComplete:true,baseline,browser:browser.version(),physicalUniformMismatch:mismatch,smallAndMinPhysicalExtentEqual:small.cast.allocations[0].width===min.cast.allocations[0].width,smallAndMinImageEqual:small.castImage.sha256===min.castImage.sha256,results},null,2));
 }catch(error){console.error(JSON.stringify({pass:false,probeComplete:false,baseline,browser:browser?.version(),error:error.message,results},null,2));process.exitCode=1}finally{await browser?.close();await new Promise(r=>server.close(r))}}
main().catch(e=>{console.error(e);process.exitCode=1});
