'use strict';
// Actual old B standalone Studio, real WebGL2 wrappers and fenced frames.
// Detached events are deliberately synthetic/untrusted DOM dispatches.
// The separate attached canvas native extension control is genuine browser
// event routing, not evidence of a physical GPU or earlier WebKit root cause.
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const H=b=>createHash('sha256').update(b).digest('hex'),M=b=>({bytes:b.length,sha256:H(b)});
const PFX='/tria-rs/',CPU='CPU · Rust/WASM',KINDS=['detached-loss','detached-restore','native-current-loss-restore'];
const read=p=>{A(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:32*1024*1024,env:{...process.env,GIT_NO_LAZY_FETCH:'1'}});
function ct(r){const [commit,tree]=git(r,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');A.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);return {commit,tree}}
function provenance(host,base,pages,prep){
 const t=ct(host),b=ct(base),r=Number(process.env.GITHUB_RUN_ID),a=Number(process.env.GITHUB_RUN_ATTEMPT),j=process.env.GITHUB_JOB;
 A.equal(t.commit,process.env.GITHUB_SHA);A(Number.isSafeInteger(r)&&r>0&&Number.isSafeInteger(a)&&a>0&&/^[A-Za-z0-9_-]+$/.test(j));
 const B='af32491d0322505f51a4ea17528c97a077cb59b8';
 A.notEqual(t.commit,b.commit);A.equal(b.tree,'7f15a79fa41e59fdce1823d85d1fd04a2085d09b');
 A.deepEqual(git(host,'rev-list','--parents','-n','1','HEAD').toString().trim().split(' ').slice(1),[B]);
 A.deepEqual(git(base,'rev-list','--parents','-n','1','HEAD').toString().trim().split(' ').slice(1),[B]);
 A.deepEqual(git(base,'diff','--name-only',B,'HEAD').toString().trim().split('\n'),['apps/studio/index.html']);
 A.equal(H(git(host,'show','HEAD:apps/studio/index.html')),'ac7b127a0f0e13a1d25bb6b79332eaf9d8438fca43eb42350418a654cb49ea1c');
 A.equal(H(git(base,'show','HEAD:apps/studio/index.html')),'6ccfa2942f7ca6fb7d642448c4f1f5cac4552dbe28e85d4fd863729bcd516954');
 const pb=read(prep),prepared=JSON.parse(pb),runner={runId:r,attempt:a,job:j};
 A.equal(prepared.schema,'tria-r104-studio-current-prepared-pages-v1');A.deepEqual(prepared.host,t);A.deepEqual(prepared.source,b);
 A.deepEqual(prepared.compileOrigin,runner);A.equal(prepared.currentBuildReused,true);
 A.deepEqual(M(read(path.join(pages,'studio/index.html'))),{bytes:prepared.studio.bytes,sha256:prepared.studio.sha256});
 return {host:t,source:b,currentRunner:runner,prepared:M(pb),compileOrigin:prepared.compileOrigin,previousAcceptedOrigin:prepared.previousAcceptedOrigin,studio:prepared.studio,currentBuildReused:true};
}
async function waitFrame(p,route,prev=0){
 await p.waitForFunction(({route,prev})=>{
  const label=document.getElementById('backend')?.textContent,c=document.getElementById(route==='cpu'?'cpu':'gpu');
  return typeof studio!=='undefined'&&studio&&mode===0&&!dirty&&!playing&&!document.hidden&&
    (route==='cpu'?label==='CPU · Rust/WASM':label?.includes('WebGL2')&&gpu!==null&&gpuState==='Ready')&&
    c&&!c.hidden&&c.dataset.renderedScene==='0'&&Number(c.dataset.renderSerial||0)>prev;
 },{route,prev},{timeout:90000});
}
async function snap(p){return p.evaluate(()=>window.__r104.snapshot())}
async function initial(p){
 await waitFrame(p,'gpu');
 const a=await p.evaluate(()=>{
  const ids=new WeakMap();let next=0;const identify=x=>{if(!x)return null;if(!ids.has(x))ids.set(x,++next);return ids.get(x)};
  const q={nativeEvents:[],trustedClicks:[],oldCanvas:document.getElementById('gpu'),oldOwner:gpu};
  const idCanvas=c=>c?identify(c):null;
  q.snapshot=()=>{
   const c=document.getElementById('gpu'),e=document.getElementById('engine'),n=document.getElementById('notice');
   return {gen:gpuGen,state:gpuState,owner:identify(gpu),canvas:idCanvas(c),connected:c.isConnected,studio:identify(studio),
     engine:e.value,autoDisabled:e.options[0].disabled,autoLabel:e.options[0].textContent,label:gpuLabel,
     backend:document.getElementById('backend').textContent,dirty,scene:mode,playing,time:t,
     camera:{yaw,pitch,zoom},notice:{text:n.textContent,hidden:n.hidden},serial:renderSerial,
     gpuSerial:Number(c.dataset.renderSerial||0),cpuSerial:Number(document.getElementById('cpu').dataset.renderSerial||0)};
  };
  q.identity=c=>idCanvas(c);
  q.genuine=()=>{
   if(gpu===null||gpuState!=='Ready')throw Error('no actual live GPU owner for context query');
   const c=document.getElementById('gpu'),gl=c.getContext('webgl2'),ext=gl?.getExtension('WEBGL_debug_renderer_info');
   if(!gl||!(gl instanceof WebGL2RenderingContext)||gl.isContextLost()||!c.isConnected)throw Error('actual live WebGL2 absent');
   return {webgl2:true,contextLost:gl.isContextLost(),renderer:String(gl.getParameter(gl.RENDERER)),vendor:String(gl.getParameter(gl.VENDOR)),
      unmaskedRenderer:ext?String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)):null,
      unmaskedVendor:ext?String(gl.getParameter(ext.UNMASKED_VENDOR_WEBGL)):null,canvas:idCanvas(c)};
  };
  document.getElementById('in').addEventListener('click',e=>q.trustedClicks.push({trusted:e.isTrusted,detail:e.detail,id:e.currentTarget.id}));
  Object.defineProperty(window,'__r104',{value:q});
  return {state:q.snapshot(),native:q.genuine()};
 });
 A.equal(a.state.state,'Ready');A(a.state.owner!==null&&a.state.connected&&a.native.webgl2);
 const ok=await p.evaluate(()=>acquireGpu(true));A.equal(ok,true);
 await waitFrame(p,'gpu',a.state.serial);
 const b=await p.evaluate(()=>{
  const q=window.__r104;q.currentCanvas=document.getElementById('gpu');q.currentOwner=gpu;
  return {state:q.snapshot(),native:q.genuine(),oldCanvas:q.identity(q.oldCanvas),oldConnected:q.oldCanvas.isConnected,
    sameCanvas:q.oldCanvas===q.currentCanvas,sameOwner:q.oldOwner===q.currentOwner};
 });
 A.equal(b.oldConnected,false);A.equal(b.sameCanvas,false);A.equal(b.sameOwner,false);A.equal(b.state.gen,a.state.gen+1);
 A.equal(b.state.studio,a.state.studio);A.equal(b.state.scene,0);A.equal(b.state.backend,a.state.backend);A.equal(b.native.canvas,b.state.canvas);
 return {first:a,replacement:b};
}
async function capture(p,helpers,dir,kind,tag,route){
 await waitFrame(p,route);
 const before=await snap(p),label=before.backend,id=route==='cpu'?'cpu':'gpu';
 A(route==='cpu'?label===CPU:label.includes('WebGL2'));
 const n=kind+'-'+tag+'.png',file=path.join(dir,n);
 const v=await helpers.inspectStudioCanvas(p,p.locator('#'+id),file,0,label);
 A.equal(v.captureAttempts,1,'one actual clean composited capture required');
 A.deepEqual(v.rejectedCaptures,[]);
 A.equal(v.gpuFence.kind,route==='cpu'?'cpu':'webgl2');A.equal(v.canvasState.id,id);A.equal(v.canvasState.scene,'0');
 const b=read(file);A.equal(H(b),v.sha256);
 await waitFrame(p,route);
 return {name:n,...M(b),stats:v,state:await snap(p)};
}
async function zoom(p,route){
 const b=await snap(p);
 await p.locator('#in').click();
 await waitFrame(p,route,b.serial);
 const q=await p.evaluate(()=>({state:window.__r104.snapshot(),clicks:window.__r104.trustedClicks.slice()}));
 A.equal(q.clicks.length,1);A.deepEqual(q.clicks[0],{trusted:true,detail:1,id:'in'});
 A(q.state.camera.zoom<b.camera.zoom);A.equal(q.state.studio,b.studio);return {before:b,after:q.state,click:q.clicks[0]};
}
async function detached(p,kind){
 return p.evaluate(kind=>{
  const q=window.__r104,c=q.oldCanvas,cur=document.getElementById('gpu'),before=q.snapshot();
  if(c.isConnected||c===cur||cur!==q.currentCanvas||gpu!==q.currentOwner)throw Error('detached obsolete canvas required');
  const type=kind==='detached-loss'?'webglcontextlost':'webglcontextrestored';
  const e=new Event(type,{cancelable:kind==='detached-loss'}),target=q.identity(c);
  const connectedBefore=c.isConnected,currentBefore=c===cur,dispatch=c.dispatchEvent(e);
  return {before,immediate:q.snapshot(),event:{type,target,connectedBefore,currentBefore,connectedAfter:c.isConnected,
    currentAfter:c===document.getElementById('gpu'),trusted:e.isTrusted,cancelable:e.cancelable,prevented:e.defaultPrevented,dispatch}};
 },kind)
}
function sameExceptNothing(x,y){return JSON.stringify(x)===JSON.stringify(y)}
async function one(browser,serverOrigin,kind,helpers,raw,signals){
 const c=await browser.newContext({viewport:{width:1280,height:800},deviceScaleFactor:1,reducedMotion:'reduce'});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==serverOrigin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);await helpers.installStudioGpuFence(p);
 p.on('pageerror',e=>signals.pageErrors.push({kind,message:e.message}));
 p.on('console',m=>{if(m.type()==='error'||m.type()==='warning')signals.console.push({kind,type:m.type(),message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==serverOrigin)signals.external.push({kind,url:r.url()})});
 p.on('requestfailed',r=>signals.requestFailed.push({kind,url:r.url(),error:r.failure()?.errorText}));
 p.on('response',r=>{if(r.status()>=400)signals.http.push({kind,url:r.url(),status:r.status()})});
 try{
  await p.goto(serverOrigin+PFX+'studio/?scene=gltf-pbr-gallery#webgl2',{waitUntil:'load'});
  const setup=await initial(p),frames=[await capture(p,helpers,raw,kind,'before','gpu')];
  let status,observation;
  if(kind!=='native-current-loss-restore'){
   const d=await detached(p,kind),e=d.event,b=d.before,i=d.immediate;
   A(e.trusted===false&&e.connectedBefore===false&&e.currentBefore===false&&e.connectedAfter===false&&e.currentAfter===false);
   A.equal(e.target,setup.replacement.oldCanvas);A.equal(b.owner,setup.replacement.state.owner);A.equal(b.canvas,setup.replacement.state.canvas);
   let route='gpu';
   if(sameExceptNothing(b,i)){
    A.equal(e.prevented,false);A.equal(e.dispatch,true);status='fixed_detached_context_ignored';
   }else if(kind==='detached-loss'){
    A.equal(e.cancelable,true);A.equal(e.prevented,true);A.equal(e.dispatch,false);
    A.deepEqual([i.gen,i.state,i.owner,i.canvas,i.engine,i.dirty],[b.gen+1,'Lost',null,b.canvas,'cpu',true]);
    A.match(i.notice.text,/WebGL2 context lost; temporarily rendering on CPU\/WASM/);
    route='cpu';status='old_detached_loss_retires_active_owner';
   }else{
    A.equal(e.cancelable,false);A.equal(e.prevented,false);A.equal(e.dispatch,true);
    A.deepEqual([i.gen,i.state,i.owner],[b.gen+1,'Rebuilding',null]);A.notEqual(i.canvas,b.canvas);
    status='old_detached_restore_replaces_active_owner';
   }
   await waitFrame(p,route);
   const settled=await snap(p),action=await zoom(p,route);
   if(status==='fixed_detached_context_ignored'){
    A.equal(settled.owner,b.owner);A.equal(settled.canvas,b.canvas);A.equal(settled.gen,b.gen);
   }else if(route==='cpu'){A.equal(settled.owner,null);A.equal(settled.state,'Lost');A.equal(settled.canvas,b.canvas)}
   else{A.notEqual(settled.owner,b.owner);A.equal(settled.state,'Ready');A.equal(settled.canvas,i.canvas);A.equal(settled.gen,i.gen)}
   frames.push(await capture(p,helpers,raw,kind,'after-zoom',route));
   observation={dispatch:d,settled,action};
  }else{
   const invoked=await p.evaluate(()=>{
    const q=window.__r104,c=document.getElementById('gpu'),before=q.snapshot(),gl=c.getContext('webgl2'),ext=gl?.getExtension('WEBGL_lose_context');
    if(!ext||!gl||gl.isContextLost()||c!==q.currentCanvas||gpu!==q.currentOwner)throw Error('genuine current WEBGL_lose_context unavailable');
    q.native={canvas:c,gl,ext};
    const observer=e=>q.nativeEvents.push({type:e.type,trusted:e.isTrusted,cancelable:e.cancelable,prevented:e.defaultPrevented,
      nativeLost:gl.isContextLost(),target:q.identity(c),targetConnected:c.isConnected,targetCurrent:c===document.getElementById('gpu'),state:q.snapshot()});
    c.addEventListener('webglcontextlost',observer);c.addEventListener('webglcontextrestored',observer);
    ext.loseContext();return {before,api:'WEBGL_lose_context.loseContext',target:q.identity(c),connected:c.isConnected};
   });
   await p.waitForFunction(()=>window.__r104.nativeEvents.some(e=>e.type==='webglcontextlost')&&window.__r104.native.gl.isContextLost(),{},{timeout:90000});
   const lost=await p.evaluate(()=>window.__r104.nativeEvents[0]);
   A(lost.trusted&&lost.cancelable&&lost.prevented&&lost.nativeLost&&lost.target===invoked.target);
   A.deepEqual([lost.state.gen,lost.state.state,lost.state.owner,lost.state.engine],[invoked.before.gen+1,'Lost',null,'cpu']);
   await waitFrame(p,'cpu');frames.push(await capture(p,helpers,raw,kind,'native-cpu','cpu'));
   const restore=await p.evaluate(()=>{
    const q=window.__r104,n=q.native,before=q.snapshot();
    if(n.canvas!==document.getElementById('gpu')||!n.canvas.isConnected||!n.gl.isContextLost())throw Error('legitimate attached lost context required');
    n.ext.restoreContext();return {before,api:'WEBGL_lose_context.restoreContext',target:q.identity(n.canvas),connected:n.canvas.isConnected};
   });
   await p.waitForFunction(()=>window.__r104.nativeEvents.some(e=>e.type==='webglcontextrestored'),{},{timeout:90000});
   const events=await p.evaluate(()=>window.__r104.nativeEvents.slice());A.equal(events.length,2);
   A(events[1].type==='webglcontextrestored'&&events[1].trusted&&!events[1].nativeLost&&events[1].target===restore.target);
   await waitFrame(p,'gpu');const recovered=await snap(p);
   A.equal(recovered.state,'Ready');A.notEqual(recovered.owner,invoked.before.owner);A.notEqual(recovered.canvas,invoked.target);A.equal(recovered.studio,invoked.before.studio);
   frames.push(await capture(p,helpers,raw,kind,'native-restored','gpu'));
   status='healthy_native_current_context_recovery';observation={invoked,restore,events,recovered};
  }
  const result={kind,status,setup,observation,frames};
  const n=kind+'.json',b=Buffer.from(JSON.stringify(result,null,2)+'\n');fs.writeFileSync(path.join(raw,n),b,{flag:'wx'});
  return {kind,status,trace:{name:n,...M(b)},frames:frames.map(x=>({name:x.name,bytes:x.bytes,sha256:x.sha256}))};
 }finally{await c.close()}
}
async function main(){
 A.equal(process.argv.length,7);const [host,base,pages,prep]=process.argv.slice(2,6).map(x=>fs.realpathSync(x)),raw=path.resolve(process.argv[6]);
 A(!fs.existsSync(raw));fs.mkdirSync(raw);
 const source=provenance(host,base,pages,prep),helpers={...require(path.join(base,'scripts/studio-gpu-fence.cjs')),...require(path.join(base,'scripts/browser-evidence.cjs'))};
 const {nativeFenceLaunchOptions}=require(path.join(base,'scripts/browser-launch.cjs'));
 const signals={pageErrors:[],console:[],external:[],requestFailed:[],http:[]};
 const html=read(path.join(pages,'studio/index.html'));
 const server=http.createServer((req,res)=>{try{
  const u=new URL(req.url,'http://127.0.0.1');
  if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
  A.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html);
 }catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const serverOrigin='http://127.0.0.1:'+server.address().port;
 const {chromium}=require('playwright');let b;
 try{
  const env={...process.env};delete env.CHROME_BIN;const launch=nativeFenceLaunchOptions('webgl2',process.platform,env);
  A.equal(process.platform,'linux');b=await chromium.launch(launch.options);
  A.equal(require('playwright/package.json').version,'1.62.1');A.equal(b.version(),'151.0.7922.34');
  const cases=[];for(const k of KINDS)cases.push(await one(b,serverOrigin,k,helpers,raw,signals));
  A.deepEqual(signals.pageErrors,[]);A.deepEqual(signals.external,[]);A.deepEqual(signals.requestFailed,[]);A.deepEqual(signals.http,[]);
  // Warnings, including expected native software context loss, are retained
  // unchanged. No broad console-error waiver or suppressed JS exception.
  A(signals.console.filter(x=>x.type==='error').every(x=>x.kind==='native-current-loss-restore'&&/WebGL.*CONTEXT_LOST_WEBGL.*loseContext.*context lost/i.test(x.message)),'unexpected browser console error');
  const old=cases.filter(x=>x.status.startsWith('old_')),fixed=cases.filter(x=>x.status.startsWith('fixed_')),healthy=cases.filter(x=>x.status.startsWith('healthy_'));
  A.equal(healthy.length,1);A(old.length===2&&fixed.length===0||old.length===0&&fixed.length===2,'mixed detached ownership outcomes');
  const report={schema:'tria-r104-studio-context-browser-v1',source,launch:{profile:launch.profile,mode:launch.mode,args:launch.options.args},playwright:'1.62.1',browser:b.version(),viewport:[1280,800],scene:0,cases,
   oldRed:old.length,fixed:fixed.length,healthy:healthy.length,signals,scope:'real browser WebGL2 software-requested renderer and native fenced frames; two intentionally untrusted detached DOM dispatches, separate genuine attached WEBGL_lose_context events; no physical GPU claim'};
  console.log(JSON.stringify(report,null,2));if(old.length)process.exitCode=1;
 }finally{if(b)await b.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R104_CONTEXT_BROWSER_SETUP_FAILURE',e);process.exitCode=2});
