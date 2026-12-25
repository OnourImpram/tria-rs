#!/usr/bin/env node
// Actual Chromium software-WebGPU probe. WeakRef tracks wrapper reachability,
// not physical GPU allocation bytes. GC controls prove released handles can die.
const {chromium}=require('playwright');
const {createServer}=require('node:http');
const {readFile}=require('node:fs/promises');
const {resolve,extname,sep}=require('node:path');
const root=resolve(process.env.TRIA_PACKAGE_DIR||resolve(__dirname,'../packages/tria-web'));
const baseline=process.argv.includes('--baseline');
const compareIndex=process.argv.indexOf('--compare');
const comparison=compareIndex>=0?process.argv[compareIndex+1]:undefined;
const inactiveLimit=256,active=64,maxLive=active+inactiveLimit;
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
async function setup(){
 const {initTria,TriaEngine,GpuRenderer}=await import('/dist/gpu.js');await initTria();
 const e=new TriaEngine(128,128);e.camera.lookAt({eye:[0,0,10],target:[0,0,0]});e.setClearColor([0,0,0,1]);
 const canvas=document.querySelector('canvas'); const renderer=await GpuRenderer.create(canvas,{backend:'webgpu',samples:1,autoRestore:false});
 if(renderer.backend!=='webgpu')throw Error('not WebGPU');
 if(typeof globalThis.gc!=='function')throw Error('explicit GC unavailable');
 const device=canvas.getContext('webgpu').getConfiguration().device;
 const create=GPUDevice.prototype.createBindGroup,weak=[],rawWeak=[];let newGroups=0,uploads=0;
 const createTexture=GPUDevice.prototype.createTexture;
 GPUDevice.prototype.createTexture=function(desc){if(desc.label==='Tria sRGB texture')uploads++;return createTexture.apply(this,arguments)};
 GPUDevice.prototype.createBindGroup=function(desc){
    const group=create.call(this,desc);
    if(desc.label==='Tria 5-slot PBR textures'){newGroups++;weak.push(new WeakRef(group))}
    return group;
 };
 // GC positive/negative control: a strongly held and an immediately dropped
 // raw native bind-group wrapper on the same actual renderer device.
 let strongControl;
 {
   const layout=device.createBindGroupLayout({entries:[]});
   for(let j=0;j<64;j++){
      const group=device.createBindGroup({layout,entries:[]});rawWeak.push(new WeakRef(group));
      if(!j)strongControl=group;
   }
 }
 const image=(r,g,b)=>({width:1,height:1,data:new Uint8Array([r,g,b,255])});
 const n=64,base=[],cap=[],materials=[],positions=[];
 const geometry=e.geometries.create({positions:[-1,-1,0,1,-1,0,0,1,0],uvs:[0,0,1,0,.5,1]});
 const color=i=>32+3*i;
 for(let j=0;j<n;j++){
   base.push(e.textures.create(image(color(j),255,128),{filter:'nearest'}));
   cap.push(e.textures.create(image(255,color(j),255),{filter:'nearest'}));
 }
 for(let j=0;j<n;j++){
  const p=[j%8*.85-2.975,Math.floor(j/8)*.85-2.975,0];positions.push(p);
  materials.push(e.materials.create({texture:base[j],matcapTexture:cap[j],shadingModel:'matcap'}));
  e.scene.addMesh('mesh-'+j,geometry,materials[j],{position:p,scale:.35});
 }
 const collect=async refs=>{for(let j=0;j<4;j++){await new Promise(r=>setTimeout(r,0));gc()}await new Promise(r=>setTimeout(r,0));return refs.filter(ref=>ref.deref()!==undefined).length};
 let freed=false;
 globalThis.audit={
  async control(){const alive=await collect(rawWeak);if(!strongControl)throw Error('control strongly held object missing');return {created:rawWeak.length,alive,strongAlive:rawWeak[0].deref()===strongControl}},
  async frame(shift,{retire=false,resize=false,gcNow=false}={}){
    if(retire)e.textures.update(base[0],image(240,255,128));
    if(resize)renderer.resize(160,128);
    for(let j=0;j<n;j++)e.materials.update(materials[j],{matcapTexture:cap[(j+shift)%n]});
    newGroups=0;uploads=0;
    const stats=renderer.render(e);await device.queue.onSubmittedWorkDone();await new Promise(r=>requestAnimationFrame(r));
    const coords=positions.map(p=>{const screen=e.camera.toScreen(p);return [Math.floor(screen.x),Math.floor(screen.y)]});
    const expected=positions.map((_,j)=>[retire&&j===0?240:color(j),color((j+shift)%n),128,255]);
    return {stats,newGroups,uploads,created:weak.length,live:gcNow?await collect(weak):undefined,coords,expected};
  },
  async free(){if(!freed){renderer.free();e.dispose();freed=true}strongControl=null;await device.queue.onSubmittedWorkDone().catch(()=>{});const alive=await collect(weak),rawAlive=await collect(rawWeak);return{created:weak.length,alive,rawAlive}},
  restore(){GPUDevice.prototype.createBindGroup=create;GPUDevice.prototype.createTexture=createTexture;}
 };
 return renderer.label;
}
async function sample(page,coords){
 const png=await page.locator('canvas').screenshot();return page.evaluate(async({b64,coords})=>{
  const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:'image/png'}));
  const ctx=new OffscreenCanvas(image.width,image.height).getContext('2d');ctx.drawImage(image,0,0);image.close();
  const {width,height}=ctx.canvas,rgba=ctx.getImageData(0,0,width,height).data;
  const sha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',rgba)),x=>x.toString(16).padStart(2,'0')).join('');
  return{width,height,sha256,pixels:coords.map(([x,y])=>Array.from(ctx.getImageData(x,y,1,1).data))};
 },{b64:png.toString('base64'),coords});
}
async function main(){
 const server=createServer(async(req,res)=>{const name=new URL(req.url,'http://localhost').pathname;
   if(name==='/')return res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><style>body{margin:0}</style><canvas width=128 height=128></canvas>');
   const file=resolve(root,'.'+name);if(!['dist','wasm'].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
   try{const bytes=await readFile(file);res.writeHead(200,{'Content-Type':({'.js':'text/javascript','.wasm':'application/wasm'})[extname(file)]||'application/octet-stream'}).end(bytes)}catch{res.writeHead(404).end()}
 });await new Promise((r,fail)=>{server.once('error',fail);server.listen(0,'127.0.0.1',r)});
 let browser,control,release,label;const frames=[];const errors=[];
 const reference=comparison?JSON.parse(await readFile(comparison,'utf8')):null;
 try{
 browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--use-angle=vulkan','--enable-features=Vulkan','--use-vulkan=swiftshader','--disable-vulkan-surface','--js-flags=--expose-gc']});
 const page=await browser.newPage({viewport:{width:200,height:200},deviceScaleFactor:1});page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:'+server.address().port);label=await page.evaluate(setup);
 control=await page.evaluate(()=>audit.control());check(control.alive===1&&control.strongAlive,'raw WeakRef GC control failed '+JSON.stringify(control));
 const phases=Array.from({length:64},(_,shift)=>({phase:'churn',shift,gcNow:[0,7,15,31,63].includes(shift)}));
 phases.push({phase:'revisit-first',shift:0,gcNow:true},{phase:'revisit-last',shift:63,gcNow:true},{phase:'resize',shift:63,resize:true,gcNow:true},{phase:'replace-base',shift:63,retire:true,gcNow:true});
 let first,last;
 for(const {phase,shift,...opts} of phases){
   const data=await page.evaluate(({shift,opts})=>audit.frame(shift,opts),{shift,opts});
   const {coords,expected,...stats}=data;const image=await sample(page,coords);
   frames.push({phase,shift,...stats,image:{...image,pixels:image.pixels.slice(0,4)}});
   check(stats.stats.instances===64&&stats.stats.residentTextures===128&&stats.stats.residentMeshes===1,'wrong scene residency '+phase);
   for(let j=0;j<expected.length;j++)check(image.pixels[j].every((v,i)=>Math.abs(v-expected[j][i])<=3),`wrong texture combination pixel ${phase} ${shift} ${j}: ${image.pixels[j]} expected ${expected[j]}`);
   if(phase==='churn'){
     check(stats.newGroups===64,`expected 64 new combinations at shift ${shift}`);
     check(stats.uploads===(!shift?128:0),`unexpected texture upload ${shift}`);
     if(!shift)first=image.sha256;if(shift===63)last=image.sha256;
     if(opts.gcNow){
       const want=baseline?stats.created:Math.min(stats.created,maxLive);
       check(stats.live===want,`live historical groups at ${shift}: ${stats.live}/${want}`);
     }
   }else if(phase.startsWith('revisit')){
     const misses=baseline||phase==='revisit-last'?0:active;
     check(stats.newGroups===misses&&stats.uploads===0,`unexpected revisit misses ${phase}: ${stats.newGroups}/${misses}`);
     check(stats.live===(baseline?4096:maxLive),`unexpected revisit retention ${phase}: ${stats.live}`);
     check(image.sha256===(phase==='revisit-first'?first:last),`revisited image differs ${phase}`);
   }else if(phase==='resize')check(stats.newGroups===0&&stats.uploads===0&&stats.live===(baseline?4096:maxLive),'resize invalidated combos');
   else if(phase==='replace-base'){
     // Five retained rotations after the cap; one old base group per rotation.
     const want=baseline?4096-64+1:maxLive-maxLive/active+1;
     check(stats.newGroups===1&&stats.uploads===1&&stats.live===want,'retiring texture did not release precisely affected groups '+JSON.stringify(stats));
   }
   if(reference){
     const prior=reference.frames[frames.length-1];
     check(prior?.phase===phase&&prior.shift===shift&&JSON.stringify(prior.stats)===JSON.stringify(stats.stats)&&prior.image.sha256===image.sha256,`reference frame mismatch ${phase} ${shift}`);
   }
 }
 release=await page.evaluate(()=>audit.free());check(release.alive===0&&release.rawAlive===0,'released bind-group handles still reachable '+JSON.stringify(release));
 check(!errors.length,errors.join('; '));await page.evaluate(()=>audit.restore());
 console.log(JSON.stringify({pass:true,baseline,browser:browser.version(),label,control,release,frames},null,2));
 }catch(error){console.error(JSON.stringify({pass:false,baseline,browser:browser?.version(),label,control,release,error:error.message,errors,frames},null,2));process.exitCode=1}
 finally{await browser?.close();await new Promise(r=>server.close(r))}
}main().catch(e=>{console.error(e);process.exitCode=1});
