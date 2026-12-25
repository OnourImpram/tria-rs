#!/usr/bin/env node
// R34 test-only. Actual native WebGL2 drawing buffer, CPU engine and 2D target.
// No Tria GPU renderer, fake context, synthetic event, external asset or fallback.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const {createServer}=require('node:http');
const {readFile,writeFile}=require('node:fs/promises');
const {mkdirSync}=require('node:fs');
const {resolve,extname,sep}=require('node:path');
const {createHash}=require('node:crypto');
const {sdkFeatureLaunchOptions}=require('./browser-launch.cjs');
const root=resolve(process.env.TRIA_PACKAGE_DIR||resolve(__dirname,'../packages/tria-web'));
const evidence=process.env.TRIA_CPU_CANVAS_INCOMPATIBLE_EVIDENCE_DIR;
assert.equal(process.env.TRIA_SDK_FEATURE_BACKEND,'webgl2','explicit native GL2 software profile only');
assert.ok(evidence,'Set TRIA_CPU_CANVAS_INCOMPATIBLE_EVIDENCE_DIR to preserve all raw evidence');
mkdirSync(evidence,{recursive:true});
const sha=b=>createHash('sha256').update(b).digest('hex');
const bounded=async(promise,ms,label)=>{let t;try{return await Promise.race([promise,new Promise((_,reject)=>t=setTimeout(()=>reject(Error(label+' timed out')),ms))]);}finally{clearTimeout(t);}};
const BLUE=[0,0,255,255],RED=[255,0,0,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
function imageInfo(bytes,width,height){
 const raw=Buffer.from(bytes);assert.equal(raw.length,width*height*4,'exact raw physical extent');
 const colors=new Map();for(let i=0;i<raw.length;i+=4){const k=raw.subarray(i,i+4).toString('hex');colors.set(k,(colors.get(k)||0)+1);}
 const ix=4*(Math.floor(height/2)*width+Math.floor(width/2));
 return {width,height,sha256:sha(raw),center:[...raw.subarray(ix,ix+4)],colors:Object.fromEntries([...colors].sort((a,b)=>a[0].localeCompare(b[0]))),nonBlackOpaque:width*height-(colors.get('000000ff')||0)};
}
function uniform(p,color){return Object.keys(p.colors).length===1&&p.colors[Buffer.from(color).toString('hex')]===p.width*p.height;}
function sameImage(a,b){return a.width===b.width&&a.height===b.height&&a.sha256===b.sha256;}
function sameScene(a,b){return a.sceneSha256===b.sceneSha256&&a.nodes===b.nodes&&a.width===b.width&&a.height===b.height;}
function validNative(q){return q.webgl2===true&&q.lost===false&&q.error===0&&q.sameContext===true&&q.alpha===true&&q.preserveDrawingBuffer===true&&q.width===q.bufferWidth&&q.height===q.bufferHeight&&q.picture.width===q.bufferWidth&&q.picture.height===q.bufferHeight;}
function valid2d(row,ref,initial){
 return row.error===null&&row.contextSame===true&&row.before.canvas[0]===initial[0]&&row.before.canvas[1]===initial[1]&&row.after.canvas[0]===64&&row.after.canvas[1]===64&&row.before.engine.frameCount+1===row.after.engine.frameCount&&sameScene(row.before.engine,row.after.engine)&&sameImage(row.picture,ref);
}
function classifyInvalid(q,expected,ref){
 const b=q.before,a=q.after,g=q.recovered;
 assert.ok(validNative(b)&&validNative(a)&&validNative(g),'invalid target must remain an actual live native GL2 context with exact extent');
 assert.deepEqual([b.width,b.height],expected,'prior native canvas dimensions');
 assert.ok(uniform(b.picture,RED),'real prior native opaque red drawing buffer');
 assert.ok(uniform(g.picture,GREEN)&&g.width===a.width&&g.height===a.height,'real post-rejection native opaque green redraw');
 assert.deepEqual(q.error,{name:'Error',message:'Failed to acquire 2D blit context',code:null},'specific SDK rejection, not generic GL failure');
 assert.equal(q.twoDContextNull,true,'canvas remains bound to GL2');
 assert.ok(sameScene(b.engine,a.engine)&&sameScene(a.engine,g.engine)&&a.engine.frameCount===g.engine.frameCount,'rejection/GL recovery preserves canonical engine scene and has no extra CPU frame during native redraw');
 assert.equal(b.engine.width,ref.width);assert.equal(b.engine.height,ref.height);
 const delta=a.engine.frameCount-b.engine.frameCount;
 const dimsSame=a.width===b.width&&a.height===b.height;
 const pixelsSame=sameImage(a.picture,b.picture);
 const frame={delta,dimsSame,pixelsSame,beforeColor:b.picture.center,afterColor:a.picture.center};
 if(delta===0&&dimsSame&&pixelsSame)return {...frame,status:'NO_HARM'};
 if(expected[0]===64&&expected[1]===64){
  if(delta===1&&dimsSame&&pixelsSame)return {...frame,status:'CPU_FRAME_COUNTED_WITHOUT_BLIT'};
 }else{
  // Specific destructive witness. Merely a different raw length after resizing
  // does not prove the old red content was lost. Require no red anywhere and
  // a uniform black buffer (alpha recorded; either 0 or 255 is black).
  const black=uniform(a.picture,[0,0,0,0])||uniform(a.picture,BLACK);
  if(delta===1&&a.width===64&&a.height===64&&!dimsSame&&!pixelsSame&&black)
   return {...frame,status:'OBSERVED_RED_BUFFER_CLEARED_AND_FRAME_COUNTED'};
 }
 return {...frame,status:'INCONCLUSIVE_OR_OTHER_SIDE_EFFECT'};
}
function classifyModule(m){
 assert.equal(m.error,null,m.error?.message);
 assert.equal(m.moduleVersion,'1.0.0');assert.equal(m.reference.width,64);assert.equal(m.reference.height,64);
 assert.deepEqual(m.reference.center,BLUE);assert.ok(m.reference.nonBlackOpaque>0&&m.reference.nonBlackOpaque<4096,'visible blue fixture against opaque black');
 assert.ok(m.reference.colors['000000ff']>0,'clear background exists');
 assert.ok(valid2d(m.validInitial,m.reference,[97,65]),'valid changed-size 2D blit control');
 assert.ok(valid2d(m.validFinal,m.reference,[64,64]),'valid same-size 2D blit after native rejection/recovery');
 const changed=classifyInvalid(m.changed,[97,65],m.reference),same=classifyInvalid(m.same,[64,64],m.reference);
 let status='INCONCLUSIVE_OR_OTHER_SIDE_EFFECT';
 if(changed.status==='OBSERVED_RED_BUFFER_CLEARED_AND_FRAME_COUNTED'&&same.status==='CPU_FRAME_COUNTED_WITHOUT_BLIT')status='OBSERVED_INCOMPATIBLE_TARGET_MUTATION';
 else if(changed.status==='NO_HARM'&&same.status==='NO_HARM')status='NO_HARM';
 return {module:m.module,status,changed,same,healthyControls:true};
}
// Browser realm: actual same-origin SDK, CPU render, and real WebGL2 native
// context independent of Tria GPU renderer. No fake getContext or global shim.
async function browserCase(module){
 const result={module,error:null};let engine;
 const errorInfo=e=>({name:String(e?.name??typeof e),message:String(e?.message??e).slice(0,2048),code:e?.code??null});
 try{
  const sdk=await import(module==='cpu'?'/dist/index.js':'/dist/gpu.js');await sdk.initTria();result.moduleVersion=sdk.version();
  engine=new sdk.TriaEngine(64,64);engine.setClearColor([0,0,0,1]);engine.postProcess.set({toneMap:'linear'});
  engine.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  const blue=engine.materials.create({baseColor:[0,0,1,1],unlit:true});engine.scene.addPrimitive('blue','sphere',blue,[0,0,0],1.1);
  const snapshot=()=>{const t=engine.telemetry();return {width:engine.width,height:engine.height,nodes:t.nodes,frameCount:t.frame_count,scene:engine.exportSceneJson()};};
  const canvas=(name,w,h)=>{const c=document.createElement('canvas');c.id=name;c.width=w;c.height=h;c.style.display='block';document.body.append(c);return c;};
  const reference=engine.renderCpu();result.reference={width:64,height:64,rgba:[...reference],engine:snapshot()};
  const two=canvas('healthy-2d',97,65),ctx=two.getContext('2d');if(!ctx)throw Error('native 2D unavailable');
  // Validate a prior 2D context with initially different dimensions; a good
  // blit must resize and replace it, then same-size repeat remains exact.
  ctx.fillStyle='#ff0000';ctx.fillRect(0,0,97,65);
  function validBlit(){
   const before={canvas:[two.width,two.height],engine:snapshot()};let error=null;
   try{engine.renderToCanvas(two);}catch(e){error=errorInfo(e);}
   const after={canvas:[two.width,two.height],engine:snapshot()};const img=ctx.getImageData(0,0,two.width,two.height);
   return {before,after,error,contextSame:two.getContext('2d')===ctx,image:{width:img.width,height:img.height,rgba:[...img.data]}};
  }
  result.validInitial=validBlit();
  function nativeCase(name,w,h){
   const c=canvas(name,w,h),gl=c.getContext('webgl2',{preserveDrawingBuffer:true,alpha:true,antialias:false});
   if(!gl)throw Error('native WebGL2 unavailable for '+name);
   const attrs=gl.getContextAttributes();if(!attrs)throw Error('native GL2 context lost during init');
   function clear(r,g,b){gl.viewport(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight);gl.colorMask(true,true,true,true);gl.disable(gl.SCISSOR_TEST);gl.clearColor(r,g,b,1);gl.clear(gl.COLOR_BUFFER_BIT);gl.finish();}
   function nativeSnapshot(){
    // Reading immediately after the attempted invalid SDK blit. No draw,
    // resize, clear or replacement is performed between rejection and read.
    gl.finish();const bw=gl.drawingBufferWidth,bh=gl.drawingBufferHeight,raw=new Uint8Array(bw*bh*4);
    gl.readPixels(0,0,bw,bh,gl.RGBA,gl.UNSIGNED_BYTE,raw);
    return {width:c.width,height:c.height,bufferWidth:bw,bufferHeight:bh,webgl2:gl instanceof WebGL2RenderingContext,lost:gl.isContextLost(),error:gl.getError(),sameContext:c.getContext('webgl2')===gl,alpha:attrs.alpha,preserveDrawingBuffer:attrs.preserveDrawingBuffer,image:{width:bw,height:bh,rgba:[...raw]},engine:snapshot()};
   }
   const ext=gl.getExtension('WEBGL_debug_renderer_info');
   const adapter={version:gl.getParameter(gl.VERSION),renderer:gl.getParameter(gl.RENDERER),vendor:gl.getParameter(gl.VENDOR),unmaskedRenderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):null,unmaskedVendor:ext?gl.getParameter(ext.UNMASKED_VENDOR_WEBGL):null};
   clear(1,0,0);const before=nativeSnapshot();let error=null;
   try{engine.renderToCanvas(c);}catch(e){error=errorInfo(e);}
   const after=nativeSnapshot();const twoDContextNull=c.getContext('2d')===null;
   // Recovery only after capturing the possibly damaged prior native buffer.
   clear(0,1,0);const recovered=nativeSnapshot();
   return {name,adapter,before,after,error,twoDContextNull,recovered};
  }
  result.changed=nativeCase('changed-size-gl2',97,65);
  result.same=nativeCase('same-size-gl2',64,64);
  result.validFinal=validBlit();
 }catch(e){result.error=errorInfo(e);}finally{engine?.dispose();}
 return result;
}
async function saveImage(name,raw){
 const path=resolve(evidence,name+'.rgba');await writeFile(path,Buffer.from(raw.rgba));return imageInfo(raw.rgba,raw.width,raw.height);
}
async function saveEngine(name,r){const scene=Buffer.from(r.scene);await writeFile(resolve(evidence,name+'.scene.json'),scene);return {width:r.width,height:r.height,nodes:r.nodes,frameCount:r.frameCount,sceneSha256:sha(scene)};}
async function saveModule(m){
 const prefix=m.module,row={module:m.module,moduleVersion:m.moduleVersion,error:m.error};
 if(m.reference){row.reference=await saveImage(prefix+'-reference',m.reference);row.referenceEngine=await saveEngine(prefix+'-reference',m.reference.engine);}
 for(const name of ['validInitial','validFinal'])if(m[name]){const v=m[name];row[name]={error:v.error,contextSame:v.contextSame,before:{canvas:v.before.canvas,engine:await saveEngine(prefix+'-'+name+'-before',v.before.engine)},after:{canvas:v.after.canvas,engine:await saveEngine(prefix+'-'+name+'-after',v.after.engine)},picture:await saveImage(prefix+'-'+name,v.image)};}
 for(const name of ['changed','same'])if(m[name]){const q=m[name];row[name]={name:q.name,adapter:q.adapter,error:q.error,twoDContextNull:q.twoDContextNull};for(const phase of ['before','after','recovered']){const v=q[phase],{image,engine,...meta}=v;row[name][phase]={...meta,picture:await saveImage(prefix+'-'+name+'-'+phase,image),engine:await saveEngine(prefix+'-'+name+'-'+phase,engine)};}}
 return row;
}
async function main(){
 const report={schema:1,status:'INCONCLUSIVE_OR_UNEXPECTED',pass:false,scope:'Actual native GL2 raw drawing buffer, CPU engine and real 2D blit on both package entries. No SDK GPU renderer or screenshot/compositor/physical GPU claim.',modules:[],classifications:[],pageErrors:[]};let server,browser;
 try{
  server=createServer(async(req,res)=>{const path=new URL(req.url,'http://localhost').pathname;
   if(path==='/')return res.writeHead(200,{'Content-Type':'text/html','Cache-Control':'no-store'}).end('<html><body>R34 native incompatible canvas control</body></html>');
   const file=resolve(root,'.'+path);if(!['dist','wasm'].some(k=>file.startsWith(resolve(root,k)+sep)))return res.writeHead(404).end();
   try{const bytes=await readFile(file);res.writeHead(200,{'Content-Type':extname(file)==='.wasm'?'application/wasm':'text/javascript','Cache-Control':'no-store'}).end(bytes);}catch{res.writeHead(404).end();}});
  await new Promise((r,j)=>{server.once('error',j);server.listen(0,'127.0.0.1',r);});const origin='http://127.0.0.1:'+server.address().port;
  const launch=sdkFeatureLaunchOptions('webgl2',process.platform,process.env);assert.equal(launch.profile,'default');assert.equal(launch.mode,'headless');assert.ok(launch.options.args.includes('--use-angle=swiftshader'));
  report.profile=launch.profile;report.mode=launch.mode;report.flags=launch.options.args;browser=await chromium.launch(launch.options);report.browser=browser.version();
  for(const module of ['cpu','gpu-entry-cpu']){
   report.reached=module;const page=await browser.newPage();page.on('pageerror',error=>report.pageErrors.push({module,message:String(error.message).slice(0,2048)}));
   try{await page.goto(origin+'/');const actual=await bounded(page.evaluate(browserCase,module),45000,module+' actual canvas controls');const row=await saveModule(actual);report.modules.push(row);console.log('CPU_CANVAS_CASE '+JSON.stringify(row));}finally{await page.close();}
  }
  assert.deepEqual(report.pageErrors,[]);assert.equal(report.modules.length,2);
  for(const m of report.modules)report.classifications.push(classifyModule(m));
  assert.ok(sameImage(report.modules[0].reference,report.modules[1].reference),'both CPU package entries same actual fixture pixels');
  if(report.classifications.every(x=>x.status==='OBSERVED_INCOMPATIBLE_TARGET_MUTATION')){report.status='OBSERVED_INCOMPATIBLE_TARGET_MUTATION';report.pass=false;process.exitCode=1;}
  else if(report.classifications.every(x=>x.status==='NO_HARM')){report.status='OBSERVED_NO_HARM';report.pass=true;}
  else{report.status='INCONCLUSIVE_OR_OTHER_SIDE_EFFECT';process.exitCode=1;}
 }catch(error){report.error=String(error?.message??error);process.exitCode=1;}
 finally{await writeFile(resolve(evidence,'report.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({status:report.status,pass:report.pass,classifications:report.classifications,error:report.error}));await browser?.close();if(server)await new Promise(r=>server.close(r));}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
