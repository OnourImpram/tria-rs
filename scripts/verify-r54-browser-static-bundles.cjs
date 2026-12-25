#!/usr/bin/env node
// R54 actual, untimed browser bundle observation. Test-only hooks, exact installed package.
const assert=require('node:assert/strict');
const {readFile,writeFile,readdir,mkdir}=require('node:fs/promises');
const {resolve,relative,sep,extname}=require('node:path');
const {createHash}=require('node:crypto');
const {createServer}=require('node:http');
const D=b=>createHash('sha256').update(b).digest('hex');
const PLANS=[
 ['cold','cold',128],['record','record',128],['replay','replay',128],['color','replay',128],
 ['replace','cold',128],['replace-record','record',128],['replace-replay','replay',128],
 ['resize','cold',128],['resize-record','record',128],['resize-replay','replay',128],
 ['below','fallback',127],['below-again','fallback',127],
 ['return','cold',128],['return-record','record',128],['return-replay','replay',128],
];
async function inventory(root,reportPath,ref,arm){
  const data=await readFile(reportPath);assert.equal(D(data),ref.reportSha256);
  const report=JSON.parse(data);assert.equal(report.name,'@tria-rs/web');assert.equal(report.version,'1.0.0');
  for(const name of ['archiveSha256','archiveBytes','unpackedBytes'])assert.equal(report[name],ref[name]);
  assert.equal(report.files.length,ref.memberCount);assert.ok(Number.isInteger(ref.memberCount)&&ref.memberCount>=70&&ref.memberCount<=100);
  const actual={};async function visit(dir){for(const d of await readdir(dir,{withFileTypes:true})){const p=resolve(dir,d.name);assert.ok(!d.isSymbolicLink());if(d.isDirectory())await visit(p);else{assert.ok(d.isFile());const b=await readFile(p);actual[relative(root,p).split(sep).join('/')]={bytes:b.length,sha256:D(b)};}}}
  await visit(root);const expected={};for(const {path,bytes,sha256} of report.files){assert.ok(!Object.hasOwn(expected,path)&&!path.startsWith('/')&&!path.split('/').includes('..'));expected[path]={bytes,sha256};}
  assert.deepEqual(actual,expected);assert.deepEqual(actual,ref.memberHashes);assert.equal(Object.values(actual).reduce((n,x)=>n+x.bytes,0),ref.unpackedBytes);
  assert.equal(actual['wasm/BUILD_BINDING.json'].sha256,ref.bindingSha256);
  const binding=JSON.parse(await readFile(resolve(root,'wasm/BUILD_BINDING.json')));assert.equal(binding.schema,'tria-build-input-binding-v1');assert.equal(binding.kind,'web');assert.equal(binding.mode,'fresh_build');
  assert.equal(Object.keys(binding.inputs.files).length,ref.inputCount);assert.equal(binding.inputs.sha256,ref.inputSha256);
  assert.equal(D(Buffer.from(JSON.stringify(Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0))))),ref.inputSha256);
  assert.equal(Object.keys(binding.outputs).length,11);for(const [p,h] of Object.entries(binding.outputs)){assert.ok(p.startsWith('packages/tria-web/'));assert.equal(actual[p.slice('packages/tria-web/'.length)].sha256,h);}
  const paths=['crates/tria-wgpu/src/cache.rs','crates/tria-wgpu/src/gpu.rs'],added='crates/tria-wgpu/src/static_opaque_bundle.rs';
  if(arm==='corrected')paths.push(added);else assert.ok(!Object.hasOwn(binding.inputs.files,added));
  assert.deepEqual(Object.keys(ref.sourceInputs).sort(),paths.sort());for(const p of paths)assert.equal(binding.inputs.files[p],ref.sourceInputs[p]);
  return actual;
}
async function setup({backend}){
  const check=(x,m)=>{if(!x)throw Error(m)};
  const originals=[],hooks=[];
  function hook(proto,name,after){const d=Object.getOwnPropertyDescriptor(proto,name);check(typeof d?.value==='function','missing native method '+name);
    Object.defineProperty(proto,name,{...d,value:function(...args){const value=Reflect.apply(d.value,this,args);after(this,args,value);return value}});
    originals.push([proto,name,d]);hooks.push(name);
  }
  const adapterByDevice=new WeakMap();let adapterIdentity;
  if(backend==='webgpu'){
    const proto=GPUAdapter.prototype,d=Object.getOwnPropertyDescriptor(proto,'requestDevice');
    Object.defineProperty(proto,'requestDevice',{...d,value:async function(...args){const result=await Reflect.apply(d.value,this,args),info=this.info;adapterByDevice.set(result,{vendor:String(info.vendor??''),architecture:String(info.architecture??''),device:String(info.device??''),description:String(info.description??''),isFallbackAdapter:info.isFallbackAdapter??null});return result;}});
    originals.push([proto,'requestDevice',d]);hooks.push('requestDevice');
  }
  const {initTria,TriaEngine,GpuRenderer}=await import('/dist/gpu.js');await initTria();
  const canvas=document.querySelector('canvas'),e=new TriaEngine(192,128);
  e.camera.lookAt({eye:[0,0,10],target:[0,0,0],fovY:Math.PI/3,near:.1,far:50});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:'linear',exposure:1});
  const palette=[[1,0,0,1],[0,1,0,1],[0,0,1,1],[1,1,0,1]],materials=palette.map(baseColor=>e.materials.create({baseColor,unlit:true,doubleSided:true}));
  const quads=(s=.29)=>({positions:[-s,-s,0,s,-s,0,s,s,0,-s,s,0],indices:[0,1,2,0,2,3]});
  const positions=[],ids=[],geometries=[];
  for(let j=0;j<128;j++){const p=[(j%16-7.5)*.75,(Math.floor(j/16)-3.5)*.75,0],g=e.geometries.create(quads());geometries.push(g);positions.push(p);ids.push(e.scene.addMesh('bundle-'+j,g,materials[j%4],{position:p}));}
  const renderer=await GpuRenderer.create(canvas,{backend,samples:1,autoRestore:false});
  check(renderer.backend===backend&&renderer.state==='ready'&&!renderer.error,'wrong renderer backend/state');
  const context=canvas.getContext(backend==='webgpu'?'webgpu':'webgl2'),device=backend==='webgpu'?context.getConfiguration()?.device:null;
  const errors=[],losses=[];let events=[],glCalls=0;
  const resourceIds=new WeakMap(),knownCommands=new WeakSet(),scenePasses=new WeakMap(),bundleEncoders=new WeakMap(),bundles=new WeakMap();let serial=0;
  const rid=x=>{if(!x)return null;if(!resourceIds.has(x))resourceIds.set(x,++serial);return resourceIds.get(x)};
  let targetDescriptor=null;
  if(backend==='webgpu'){
    check(context instanceof GPUCanvasContext&&context.canvas===canvas&&device instanceof GPUDevice,'not configured native device');
    adapterIdentity=adapterByDevice.get(device);check(adapterIdentity,'configured device adapter not observed');check(/llvmpipe|swiftshader|lavapipe|software/i.test(Object.values(adapterIdentity).join(' ')),'not observed software adapter');
    device.addEventListener('uncapturederror',ev=>errors.push(String(ev.error?.message??ev.error)));device.lost.then(x=>losses.push({reason:x.reason,message:x.message}));
    targetDescriptor={format:context.getConfiguration().format};
    const fresh=()=>({pipeline:null,groups:{},vertices:{},index:null,draws:[],executed:[],otherDraws:0});
    const observe=(proto,map)=>{
      hook(proto,'setPipeline',(o,a)=>{const s=map.get(o);if(s)s.pipeline={id:rid(a[0]),label:a[0].label}});
      hook(proto,'setBindGroup',(o,a)=>{const s=map.get(o);if(s)s.groups[a[0]]=[rid(a[1]),...a.slice(2).map(x=>ArrayBuffer.isView(x)?Array.from(x):x)]});
      hook(proto,'setVertexBuffer',(o,a)=>{const s=map.get(o);if(s)s.vertices[a[0]]=[rid(a[1]),...a.slice(2)]});
      hook(proto,'setIndexBuffer',(o,a)=>{const s=map.get(o);if(s)s.index=[rid(a[0]),...a.slice(1)]});
      hook(proto,'drawIndexed',(o,a)=>{const s=map.get(o);if(s)s.draws.push(JSON.parse(JSON.stringify({pipeline:s.pipeline,groups:s.groups,vertices:s.vertices,index:s.index,args:a})))});
      for(const n of ['draw','drawIndirect','drawIndexedIndirect'])hook(proto,n,o=>{const s=map.get(o);if(s)s.otherDraws++});
    };
    hook(GPUDevice.prototype,'createCommandEncoder',(o,a,v)=>{if(o===device)knownCommands.add(v)});
    hook(GPUCommandEncoder.prototype,'beginRenderPass',(o,[d],v)=>{if(knownCommands.has(o)&&d.label==='Tria Passes 2-6: Scene HDR'){const s=fresh();s.kind='scene';scenePasses.set(v,s);events.push(s)}});
    observe(GPURenderPassEncoder.prototype,scenePasses);
    hook(GPUDevice.prototype,'createRenderBundleEncoder',(o,[d],v)=>{if(o===device){const s=fresh();s.kind='bundle';s.descriptor={label:d.label,colorFormats:Array.from(d.colorFormats),depthStencilFormat:d.depthStencilFormat,sampleCount:d.sampleCount??1,depthReadOnly:d.depthReadOnly??false,stencilReadOnly:d.stencilReadOnly??false};bundleEncoders.set(v,s);events.push(s)}});
    observe(GPURenderBundleEncoder.prototype,bundleEncoders);
    hook(GPURenderBundleEncoder.prototype,'finish',(o,[d],v)=>{const s=bundleEncoders.get(o);if(s){s.bundleId=rid(v);s.label=d?.label??v.label;bundles.set(v,s.bundleId)}});
    hook(GPURenderPassEncoder.prototype,'executeBundles',(o,[a])=>{const s=scenePasses.get(o);if(s){check(Array.isArray(a),'unobserved bundle iterable');s.executed.push(a.map(b=>bundles.get(b)??null))}});
  }else{
    check(context instanceof WebGL2RenderingContext&&context.canvas===canvas&&!context.isContextLost(),'not actual WebGL2');
    const debug=context.getExtension('WEBGL_debug_renderer_info');adapterIdentity={version:context.getParameter(context.VERSION),renderer:context.getParameter(debug?debug.UNMASKED_RENDERER_WEBGL:context.RENDERER)};
    for(const name of ['drawElements','drawElementsInstanced'])hook(WebGL2RenderingContext.prototype,name,o=>{if(o===context)glCalls++});
  }
  const raf=()=>new Promise(r=>requestAnimationFrame(r));
  globalThis.r54={
    async frame(name){
      if(name==='color'){palette[0]=[1,0,1,1];e.materials.update(materials[0],{baseColor:palette[0]})}
      if(name==='replace')e.geometries.update(geometries[0],quads(.14));
      if(name==='resize'){renderer.resize(200,144);canvas.style.width='200px';canvas.style.height='144px'}
      if(name==='below')e.scene.setVisible(ids[0],false);
      if(name==='return')e.scene.setVisible(ids[0],true);
      events=[];glCalls=0;const stats=renderer.render(e);check(stats&&renderer.state==='ready'&&!renderer.error,'no successful frame');
      if(device){check(context.getConfiguration().device===device,'device changed');await device.queue.onSubmittedWorkDone();}
      else{context.finish();check(context.getError()===context.NO_ERROR&&!context.isContextLost(),'GL2 error or loss')}
      await raf();await raf();check(!errors.length&&!losses.length,'native error/loss');
      const coords=positions.map(p=>{const s=e.camera.toScreen(p);check(s?.visible,'probe invisible');return [Math.floor(s.x),Math.floor(s.y)]});
      return {width:canvas.width,height:canvas.height,stats,coords,events,glCalls,ready:renderer.state==='ready',nativeFence:backend,errors:[...errors],losses:[...losses]};
    },
    cleanup(){for(const [p,n,d] of [...originals].reverse())Object.defineProperty(p,n,d);const exact=originals.every(([p,n,d])=>Object.getOwnPropertyDescriptor(p,n).value===d.value);renderer.free();e.dispose();return exact;}
  };
  return {backend:renderer.backend,label:renderer.label,adapter:adapterIdentity,canvas:[canvas.width,canvas.height],targetDescriptor,hooks,sameConfiguredDevice:!device||adapterByDevice.has(device)};
}
async function main(){
  const [packageDir,reportPath,refPath,out,backend,arm]=process.argv.slice(2);assert.ok(packageDir&&reportPath&&refPath&&out&&['webgpu','webgl2'].includes(backend)&&['baseline','corrected'].includes(arm));
  assert.equal(process.env.TRIA_SDK_FEATURE_BACKEND,backend);const root=resolve(packageDir),refBytes=await readFile(refPath),ref=JSON.parse(refBytes);
  assert.match(ref.commit,/^[0-9a-f]{40}$/);assert.match(ref.tree,/^[0-9a-f]{40}$/);assert.equal(ref.arm,arm);
  await mkdir(out);const report={schema:1,arm,backend,reference:ref,referenceSha256:D(refBytes),pass:false,frames:[],requests:[],pageErrors:[],external:[]};
  let server,browser;
  try{
    report.package=await inventory(root,reportPath,ref,arm);const launch=require('./browser-launch.cjs').sdkFeatureLaunchOptions(backend,process.platform,process.env);assert.equal(launch.profile,backend==='webgpu'?'software-vulkan-headful':'default');assert.equal(launch.options.headless,backend!=='webgpu');assert.ok(!process.env.CHROME_BIN,'exact stock Chromium must be used');report.launch={profile:launch.profile,mode:launch.mode,headless:launch.options.headless,flags:launch.options.args};
    server=createServer(async(req,res)=>{const path=new URL(req.url,'http://127.0.0.1').pathname;report.requests.push({method:req.method,path});if(req.method!=='GET')return res.writeHead(405).end();
      if(path==='/')return res.writeHead(200,{'Content-Type':'text/html'}).end('<!doctype html><style>body{margin:0}canvas{display:block;width:192px;height:128px}</style><canvas width="192" height="128"></canvas>');
      if(path==='/favicon.ico')return res.writeHead(204).end();const full=resolve(root,'.'+path);if(!['dist','wasm'].some(d=>full.startsWith(resolve(root,d)+sep)))return res.writeHead(404).end();try{res.writeHead(200,{'Content-Type':({'.js':'text/javascript','.wasm':'application/wasm'})[extname(full)]||'application/octet-stream'}).end(await readFile(full))}catch{res.destroy();}});
    await new Promise((r,j)=>{server.once('error',j);server.listen(0,'127.0.0.1',r)});const origin='http://127.0.0.1:'+server.address().port;
    browser=await require('playwright').chromium.launch(launch.options);report.browser=browser.version();report.node=process.version;
    const page=await browser.newPage({viewport:{width:260,height:190},deviceScaleFactor:1});page.on('pageerror',e=>report.pageErrors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(origin+'/'))report.external.push(r.url())});
    await page.goto(origin);report.initial=await page.evaluate(setup,{backend});assert.equal(report.initial.backend,backend);assert.equal(report.initial.sameConfiguredDevice,true);assert.deepEqual(report.initial.canvas,[192,128]);
    for(const [name,kind,count] of PLANS){
      const row=await page.evaluate(n=>r54.frame(n),name);const png=await page.locator('canvas').screenshot();const pixels=await page.evaluate(async b64=>{const im=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:'image/png'}));const canvas=new OffscreenCanvas(im.width,im.height),ctx=canvas.getContext('2d');ctx.drawImage(im,0,0);im.close();const rgba=ctx.getImageData(0,0,canvas.width,canvas.height).data;return {w:canvas.width,h:canvas.height,rgba:Array.from(rgba)}},png.toString('base64'));
      assert.equal(pixels.w,row.width);assert.equal(pixels.h,row.height);assert.equal(row.stats.instances,count);assert.equal(row.stats.triangles,2*count);assert.equal(row.stats.drawCalls,count);
      const raw=Buffer.from(pixels.rgba);row.name=name;row.kind=kind;row.image={bytes:raw.length,sha256:D(raw),pngSha256:D(png)};report.frames.push(row);
      await writeFile(resolve(out,name+'.png'),png);await writeFile(resolve(out,name+'.rgba'),raw);
    }
    assert.deepEqual(report.pageErrors,[]);assert.deepEqual(report.external,[]);report.cleanup=await page.evaluate(()=>r54.cleanup());assert.equal(report.cleanup,true);await page.close();
    report.packageAfter=await inventory(root,reportPath,ref,arm);assert.deepEqual(report.packageAfter,report.package);report.pass=true;
  }catch(e){report.error=String(e.stack??e);process.exitCode=1;}
  finally{await browser?.close();if(server)await new Promise(r=>server.close(r));await writeFile(resolve(out,'report.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({pass:report.pass,arm,backend,frames:report.frames.length,error:report.error??null}));}
}
if(require.main===module)main().catch(x=>{console.error(x);process.exitCode=1});else module.exports={PLANS,inventory};
