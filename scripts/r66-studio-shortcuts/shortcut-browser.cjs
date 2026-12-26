// R66 TEST ONLY. Actual native CPU keyboard focus containment and healthy controls.
// No engine/UI modifications, GPU availability or assistive-technology claim.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PREFIX='/tria-rs/',SKIP='studio-skip-viewport',QUERY='?scene=physical-pbr-matrix&keep=opaque%20value';
const SCOPE='Actual native Studio shortcut isolation and existing keyboard controls; no GPU availability claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const CASES=[['summary-space','license','Space'],['summary-enter','license','Enter'],['home-arrow','home-link','ArrowRight'],
 ['source-digit','preset-source-link','3'],['viewport','viewport',null],['play','play',null]];
const NAMES={1:'Physical PBR Matrix',2:'4-Cascade CSM Shadows'};
const FILES=['apps/studio/index.html','scripts/r66-studio-shortcuts/shortcut-browser.cjs','scripts/r66-studio-shortcuts/verify-shortcuts.py'];
const H=/^[0-9a-f]{64}$/,G=/^[0-9a-f]{40}$/;
const regular=p=>{assert(fs.realpathSync(p)===p&&fs.statSync(p).isFile(),p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});

async function context(browser,origin,label,w,h,signals){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);
 p.on('pageerror',e=>signals.errors.push({label,kind:'pageerror',message:e.message}));
 p.on('console',m=>{if(m.type()==='error')signals.errors.push({label,kind:'console',message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({label,url:r.url()})});
 p.on('response',r=>{if(r.status()>=400)signals.http.push({label,url:r.url(),status:r.status()})});
 p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({label,url:r.url(),error:r.failure()?.errorText})});
 return {c,p};
}
async function snapshot(p){return p.evaluate(()=>{
 const selector=e=>{
  if(!e||e===document.documentElement)return 'html';
  const siblings=Array.from(e.parentElement?.children||[]).filter(x=>x.localName===e.localName);
  return selector(e.parentElement)+' > '+e.localName+':nth-of-type('+(siblings.indexOf(e)+1)+')';
 };
 const a=document.activeElement;
 return {address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,
   navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
  active:{id:a.id,tag:a.tagName,path:selector(a),license:a.matches('details.lic summary'),
   focusVisible:a.matches(':focus-visible'),documentHasFocus:document.hasFocus()},
  state:{scene:mode,name:document.getElementById('name').textContent,picked:document.getElementById('picked').textContent,
   tree:JSON.parse(studio.scene_tree_json()),camera:{yaw,pitch,zoom,time:t,playing},engine:document.getElementById('engine').value,
   preference:document.getElementById('preset-share-startup').value,backend:document.getElementById('backend').textContent,
   forcedCpu,forcedWebGl2,licenseOpen:document.querySelector('details.lic').open}};
})}
const targetIs=(a,t)=>t==='license'?a.tag==='SUMMARY'&&a.license:a.id===t;
async function waitFrame(p,scene,previous=0){
 await p.waitForFunction(({scene,name,previous})=>{
  const c=document.getElementById('cpu');
  return typeof studio!=='undefined'&&studio&&c&&!c.hidden&&c.width>0&&c.height>0&&
   c.dataset.renderedScene===String(scene)&&Number(c.dataset.renderSerial)>previous&&
   document.getElementById('backend').textContent==='CPU · Rust/WASM'&&document.getElementById('name').textContent===name;
 },{scene,name:NAMES[scene],previous});
}
async function pixels(p,dir,file,s,previous=0){
 await waitFrame(p,s.scene,previous);
 const r=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const colors=new Set();for(let i=0;i<b.length;i+=4)colors.add((b[i]<<24)|(b[i+1]<<16)|(b[i+2]<<8)|b[i+3]);
  // Encode the complete actual canvas, never a compact image hash surrogate.
  let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));
  return {meta:{scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),backend:document.getElementById('backend').textContent,
   name:document.getElementById('name').textContent,w:c.width,h:c.height,uniqueColors:colors.size},raw:btoa(raw)};
 });
 const b=Buffer.from(r.raw,'base64');assert.equal(b.length,r.meta.w*r.meta.h*4);assert(r.meta.uniqueColors>32);
 fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});return {...r.meta,file,...pair(b)};
}
async function navigate(p,target,view,initial){
 const trace=[],seen=new Set();
 await p.keyboard.press('Tab');
 let a=(await snapshot(p)).active;
 assert(a.id===SKIP&&a.tag==='BUTTON'&&a.focusVisible&&a.documentHasFocus,'Existing native skip first-tab control');
 trace.push(a);seen.add(JSON.stringify([a.path,a.documentHasFocus]));
 let activation=null;
 if(target==='viewport'){
  activation=view==='desktop'?'Enter':'Space';await p.keyboard.press(activation);
  a=(await snapshot(p)).active;trace.push(a);
 }else{
  for(let i=1;i<128&&!targetIs(a,target);i++){
   await p.keyboard.press('Tab');a=(await snapshot(p)).active;
   const k=JSON.stringify([a.path,a.documentHasFocus]);assert(!seen.has(k),'Natural tab cycle before target '+target);
   seen.add(k);trace.push(a);
  }
 }
 assert(targetIs(a,target)&&a.focusVisible&&a.documentHasFocus,'Native keyboard target not reached: '+target);
 return {firstBefore:initial.active,trace,activation};
}
async function installObservers(p){
 await p.evaluate(()=>{
  window.__r66ShortcutLog=[];
  // Installed after legitimate native keyboard navigation. Observe at the
  // same Window bubble phase AFTER the existing product keydown listener.
  // No handler here cancels events, dispatches an action or edits Studio state.
  window.addEventListener('keydown',e=>window.__r66ShortcutLog.push({
   kind:'keydown',key:e.key,id:e.target.id,tag:e.target.tagName,trusted:e.isTrusted,repeat:e.repeat,defaultPrevented:e.defaultPrevented
  }));
  document.getElementById('play').addEventListener('click',e=>window.__r66ShortcutLog.push({kind:'play-click',trusted:e.isTrusted}));
 });
}
async function settle(p){await p.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))))}
async function perform(p,dir,prefix,key,before,frameSuffix=null){
 await p.evaluate(()=>{window.__r66ShortcutLog.length=0});
 await p.keyboard.press(key);await settle(p);
 const after=await snapshot(p);let frame=null;
 if(frameSuffix){
  const changed=after.state.scene!==before.state.scene||after.state.camera.yaw!==before.state.camera.yaw||
   after.state.camera.playing!==before.state.camera.playing;
  frame=await pixels(p,dir,prefix+'-'+frameSuffix+'.rgba',after.state,changed?before.pixels.serial:0);
 }
 return {key,...after,events:await p.evaluate(()=>window.__r66ShortcutLog.slice()),pixels:frame};
}
async function lane(browser,origin,dir,viewSpec,caseSpec,signals){
 const [view,w,h]=viewSpec,[name,target,key]=caseSpec,prefix=view+'-'+name;
 const {c,p}=await context(browser,origin,prefix,w,h,signals);
 try{
  await p.goto(origin+PREFIX+'studio/'+QUERY+'#cpu',{waitUntil:'load'});
  await p.waitForURL(u=>u.pathname===PREFIX+'studio/'&&u.search===QUERY&&u.hash==='#cpu');
  await waitFrame(p,1);await settle(p);
  const initial=await snapshot(p);assert(initial.active.tag==='BODY'&&initial.active.documentHasFocus,'Startup focus stolen');
  assert(!initial.state.camera.playing&&!initial.state.licenseOpen);
  const navigation=await navigate(p,target,view,initial);
  await settle(p);
  const before=await snapshot(p);assert.deepEqual(before.state,initial.state);assert.deepEqual(before.address,initial.address);
  assert(targetIs(before.active,target));before.pixels=await pixels(p,dir,prefix+'-before.rgba',before.state);
  await installObservers(p);const steps=[];
  if(name==='viewport'){
   steps.push(await perform(p,dir,prefix,'ArrowRight',before,'arrow'));
   steps.push(await perform(p,dir,prefix,'3',steps[0],'digit'));
   steps.push(await perform(p,dir,prefix,'Space',steps[1]));
   steps.push(await perform(p,dir,prefix,'Space',steps[2]));
  }else if(name==='play'){
   steps.push(await perform(p,dir,prefix,'Space',before));
   steps.push(await perform(p,dir,prefix,'Space',steps[0]));
  }else steps.push(await perform(p,dir,prefix,key,before,'after'));
  return {view,w,h,case:name,target,initial,navigation,before,steps};
 }finally{await c.close()}
}
function desiredLane(r){
 const a=r.before.state,b=r.steps[0].state;
 if(r.case==='summary-space')return b.licenseOpen&&!b.camera.playing;
 if(r.case==='home-arrow')return a.camera.yaw===b.camera.yaw;
 if(r.case==='source-digit')return a.scene===b.scene;
 return true;
}
function provenance(T,B,P,bindingPath,originPath){
 const commit=git(T,'rev-parse','HEAD').toString().trim(),tree=git(T,'rev-parse','HEAD^{tree}').toString().trim();
 const buildCommit=git(B,'rev-parse','HEAD').toString().trim(),buildTree=git(B,'rev-parse','HEAD^{tree}').toString().trim();
 assert([commit,tree,buildCommit,buildTree].every(x=>G.test(x)));assert.equal(commit,process.env.GITHUB_SHA);
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 for(const r of [T,B])assert.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);
 const pins={};for(const n of FILES){const root=n.startsWith('apps/')?B:T;const b=regular(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));pins[n]=pair(b)}
 const studio=regular(path.join(P,'studio/index.html')),bb=regular(bindingPath),binding=JSON.parse(bb);
 assert(studio.length<=8*1024*1024&&!studio.includes(Buffer.from('__WASM__')));
 assert.deepEqual([binding.schema,binding.kind,binding.mode],['tria-build-input-binding-v1','studio','fresh_build']);
 const files=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
 assert.equal(sha(Buffer.from(JSON.stringify(files))),binding.inputs.sha256);
 assert(Object.keys(files).length>0&&H.test(binding.embedded_wasm_sha256));
 for(const [n,h] of Object.entries(files))assert.equal(sha(git(B,'show','HEAD:'+n)),h,n);
 assert.deepEqual(binding.outputs,{'dist/Tria-Studio.html':sha(studio)});
 const match=studio.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);assert(match);
 const wasm=gunzipSync(Buffer.from(match[1],'base64'),{maxOutputLength:64*1024*1024});assert.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');assert.equal(sha(wasm),binding.embedded_wasm_sha256);
 const built={...pair(studio),bindingSha256:sha(bb),bindingBytes:bb.length,embeddedWasmSha256:binding.embedded_wasm_sha256,
   inputCount:Object.keys(files).length,inputSha256:binding.inputs.sha256};
 const ob=regular(originPath),obj=JSON.parse(ob);
 assert.equal(obj.schema,'tria-r66-studio-build-origin-v1');assert.deepEqual(obj.source,{commit:buildCommit,tree:buildTree});
 assert.deepEqual(obj.studio,built);
 if(obj.mode==='reused_verified_main_pages'){
  assert.equal(sha(ob),'56acf5f0c88a0277d9f5d0cd5f7bc454671cbc431a4989615729e80bf7e1ddb6');
  assert.notEqual(runId,obj.compileOrigin.runId);
 }else{
  assert.equal(obj.mode,'fresh_for_observation');assert.deepEqual(obj.compileOrigin,{runId,attempt,job});
 }
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files:pins,built,origin:pair(ob)};
}
async function main(){
 assert.equal(process.argv.length,8,'Usage: node shortcut-browser.cjs TEST_SOURCE BUILD_SOURCE PAGES BINDING ORIGIN ABSENT_RGBA_DIR');
 const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);
 assert(!fs.existsSync(dir),'Evidence directory must not exist');fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op);
 const pw=require(require.resolve('playwright',{paths:[T,__dirname]}));
 const playwright=require(require.resolve('playwright/package.json',{paths:[T,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{
  try{
   const u=new URL(req.url,'http://127.0.0.1');
   if(['/favicon.ico',PREFIX+'favicon.ico',PREFIX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
   assert(u.pathname.startsWith(PREFIX));let n=decodeURIComponent(u.pathname.slice(PREFIX.length));if(!n||n.endsWith('/'))n+='index.html';
   const f=path.resolve(P,n);assert(f.startsWith(P+path.sep));assert.equal(n,'studio/index.html');
   res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(regular(f));
  }catch{res.writeHead(404).end()}
 });
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
 try{
  browser=await pw.chromium.launch({headless:true});
  const lanes=[];for(const v of VIEWS)for(const c of CASES)lanes.push(await lane(browser,origin,dir,v,c,signals));
  const out={schema:'tria-r66-studio-focus-shortcuts-v1',scope:SCOPE,source,playwright,browser:browser.version(),lanes,signals,targetPassed:lanes.every(desiredLane)};
  assert.deepEqual(signals,{errors:[],external:[],http:[]});
  process.stdout.write(JSON.stringify(out,null,2)+'\n');process.exitCode=out.targetPassed?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R66_SHORTCUT_SETUP_OR_CONTROL_FAILURE',e);process.exitCode=2});
