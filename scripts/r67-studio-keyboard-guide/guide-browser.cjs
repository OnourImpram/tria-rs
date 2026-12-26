// R67 test-only: real native Studio keyboard essentials discovery, no UI mutation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=physical-pbr-matrix&keep=opaque%20value',ID='viewport-keyboard-help',SKIP='studio-skip-viewport';
const SCOPE='Actual standalone CPU Studio keyboard essentials discovery and native input controls; no hardware or assistive-technology claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',2:'4-Cascade CSM Shadows',9:'SDF/fBm Terrain + QEM LOD + Octree'};
const FILES=['apps/studio/index.html','scripts/r67-studio-keyboard-guide/guide-browser.cjs','scripts/r67-studio-keyboard-guide/verify-guide.py'];
const KEYS=[['ArrowRight','orbit'],['=','zoom-in'],['-','zoom-out'],['r','reset'],['3','scene-three'],['0','scene-ten'],['2','scene-home'],['Space',null],['Space',null],['r','play-reset']];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=n.startsWith('apps/')?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
 for(const r of [T,B])assert.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);
 const studio=REG(path.join(P,'studio/index.html')),bb=REG(bp),record=JSON.parse(bb);
 assert(studio.length<=8*1024*1024&&!studio.includes(Buffer.from('__WASM__')));
 assert.deepEqual([record.schema,record.kind,record.mode],['tria-build-input-binding-v1','studio','fresh_build']);
 const inputs=Object.fromEntries(Object.entries(record.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
 assert.equal(sha(Buffer.from(JSON.stringify(inputs))),record.inputs.sha256);
 for(const [n,h] of Object.entries(inputs))assert.equal(sha(git(B,'show','HEAD:'+n)),h,n);
 assert.deepEqual(record.outputs,{'dist/Tria-Studio.html':sha(studio)});
 const m=studio.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);assert(m);
 const wasm=gunzipSync(Buffer.from(m[1],'base64'),{maxOutputLength:64*1024*1024});assert.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');assert.equal(sha(wasm),record.embedded_wasm_sha256);
 const built={...pair(studio),bindingSha256:sha(bb),bindingBytes:bb.length,embeddedWasmSha256:record.embedded_wasm_sha256,inputCount:Object.keys(inputs).length,inputSha256:record.inputs.sha256};
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r67-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}
async function makeContext(browser,origin,view,w,h,signals,noJS=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJS,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);
 const label=view+(noJS?'-nojs':'');
 p.on('pageerror',e=>signals.errors.push({label,kind:'pageerror',message:e.message}));
 p.on('console',m=>{if(m.type()==='error')signals.errors.push({label,kind:'console',message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({label,url:r.url()})});
 p.on('response',r=>{if(r.status()>=400)signals.http.push({label,url:r.url(),status:r.status()})});
 p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({label,url:r.url(),error:r.failure()?.errorText})});
 return {c,p};
}
async function dom(p){
 return p.evaluate(({id,skip})=>{
  const a=document.activeElement,el=document.getElementById(id),hint=document.querySelector('#viewport .hint');
  const selector=e=>{if(!e||e===document.documentElement)return 'html';const siblings=Array.from(e.parentElement?.children||[]).filter(x=>x.localName===e.localName);return selector(e.parentElement)+' > '+e.localName+':nth-of-type('+(siblings.indexOf(e)+1)+')'};
  const rect=e=>{const x=e.getBoundingClientRect();return {width:x.width,height:x.height,x:x.x,y:x.y}};
  const norm=s=>s.trim().replace(/\s+/g,' ');
  let guide=null;
  if(el){
   const s=el.querySelector(':scope>summary'),cs=getComputedStyle(s),tr=rect(s);
   guide={count:document.querySelectorAll('#'+id).length,tag:el.tagName,open:el.open,summaryCount:el.querySelectorAll(':scope>summary').length,
    summary:norm(s.textContent),intro:norm(el.querySelector(':scope>p').textContent),
    rows:Array.from(el.querySelectorAll(':scope>dl>div')).map(x=>({key:norm(x.querySelector('dt').textContent),action:norm(x.querySelector('dd').textContent)})),
    summaryRect:tr,summaryVisible:tr.width>0&&tr.height>0&&cs.display!=='none'&&cs.visibility==='visible',
    focusVisible:s.matches(':focus-visible'),outlineWidth:parseFloat(cs.outlineWidth),outlineStyle:cs.outlineStyle,
    contentVisible:el.open&&el.querySelector('dl').getBoundingClientRect().height>0,
    contentTextVisible:norm(el.querySelector('dl').innerText),
    viewport:[innerWidth,innerHeight],scrollWidth:document.documentElement.scrollWidth};
  }
  return {address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,
   navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   active:{tag:a.tagName,id:a.id,path:selector(a),guideSummary:!!el&&a===el.querySelector(':scope>summary'),focusVisible:a.matches(':focus-visible'),documentHasFocus:document.hasFocus()},
   guide,hint:{text:norm(hint.textContent),visible:hint.getBoundingClientRect().height>0&&getComputedStyle(hint).display!=='none'},
   skipHidden:document.getElementById(skip)?.hidden===true};
 },{id:ID,skip:SKIP});
}
async function nativeState(p){
 return p.evaluate(()=>({scene:mode,name:document.getElementById('name').textContent,picked:document.getElementById('picked').textContent,
  tree:JSON.parse(studio.scene_tree_json()), camera:{yaw,pitch,zoom,time:t,playing},engine:document.getElementById('engine').value,
  preference:document.getElementById('preset-share-startup').value,backend:document.getElementById('backend').textContent,
  forcedCpu,forcedWebGl2,licenseOpen:document.querySelector('details.lic').open,
  controls:{light:document.getElementById('light').value,elev:document.getElementById('elev').value,speed:document.getElementById('speed').value}}));
}
async function snap(p){return {...await dom(p),state:await nativeState(p)}}
async function tick(p){await p.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))))}
async function waitFrame(p,id,previous=0){
 await p.waitForFunction(({id,name,previous})=>typeof studio!=='undefined'&&studio&&document.getElementById('cpu')&&!document.getElementById('cpu').hidden&&
  document.getElementById('cpu').dataset.renderedScene===String(id)&&Number(document.getElementById('cpu').dataset.renderSerial)>previous&&
  document.getElementById('backend').textContent==='CPU · Rust/WASM'&&document.getElementById('name').textContent===name,{id,name:NAMES[id],previous});
}
async function frame(p,dir,file,state,prior=0){
 await waitFrame(p,state.scene,prior);
 const x=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const colors=new Set();for(let i=0;i<b.length;i+=4)colors.add((b[i]<<24)|(b[i+1]<<16)|(b[i+2]<<8)|b[i+3]);
  let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));
  return {meta:{scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),backend:document.getElementById('backend').textContent,
   name:document.getElementById('name').textContent,w:c.width,h:c.height,uniqueColors:colors.size},raw:btoa(raw)};
 });
 const b=Buffer.from(x.raw,'base64');assert.equal(b.length,x.meta.w*x.meta.h*4);assert(x.meta.uniqueColors>32);
 fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});return {...x.meta,file,...pair(b)};
}
async function observers(p){await p.evaluate(()=>{
 window.__r67Log=[];
 window.addEventListener('keydown',e=>window.__r67Log.push({kind:'keydown',key:e.key,id:e.target.id,tag:e.target.tagName,trusted:e.isTrusted,repeat:e.repeat,defaultPrevented:e.defaultPrevented}));
 document.getElementById('play').addEventListener('click',e=>window.__r67Log.push({kind:'play-click',trusted:e.isTrusted}));
})}
async function press(p,dir,key,filename,previous){
 await p.evaluate(()=>{window.__r67Log.length=0});
 await p.keyboard.press(key);await tick(p);
 const after=await snap(p);let pixels=null;
 if(filename)pixels=await frame(p,dir,filename,after.state,previous);
 return {key,...after,events:await p.evaluate(()=>window.__r67Log.slice()),pixels};
}
async function tabTo(p,predicate,initial,reverse=false){
 const trace=[],seen=new Set();let cur=initial;
 for(let i=0;i<128&&!predicate(cur);i++){
  await p.keyboard.press(reverse?'Shift+Tab':'Tab');cur=(await dom(p)).active;
  const k=JSON.stringify([cur.path,cur.documentHasFocus]);assert(!seen.has(k),'Sequential focus cycle before expected target');seen.add(k);trace.push(cur);
 }
 assert(predicate(cur)&&cur.focusVisible&&cur.documentHasFocus);return trace;
}
async function lane(browser,origin,dir,spec,signals){
 const [view,w,h]=spec,{c,p}=await makeContext(browser,origin,view,w,h,signals);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});await waitFrame(p,1);await tick(p);
  const initial=await snap(p);assert(initial.active.tag==='BODY'&&initial.active.documentHasFocus&&!initial.state.camera.playing);
  await p.keyboard.press('Tab');const first=await snap(p);assert(first.active.id===SKIP&&first.active.focusVisible);
  const activation=view==='desktop'?'Enter':'Space';await p.keyboard.press(activation);await tick(p);
  const viewport=await snap(p);assert.equal(viewport.active.id,'viewport');assert.deepEqual(viewport.state,initial.state);
  viewport.pixels=await frame(p,dir,view+'-initial.rgba',viewport.state);
  await observers(p);const native=[];let serial=viewport.pixels.serial;
  for(const [key,name] of KEYS){
   const step=await press(p,dir,key,name?view+'-'+name+'.rgba':null,serial);
   if(step.pixels)serial=step.pixels.serial;
   native.push(step);
  }
  let guide=null;
  const count=await p.locator('#'+ID).count();assert(count<=1);
  if(count===1){
   const trace=await tabTo(p,a=>a.guideSummary,native.at(-1).active);
   const before=await snap(p);assert(before.active.guideSummary&&before.guide.summaryVisible&&!before.guide.open);
   before.pixels=await frame(p,dir,view+'-guide-before.rgba',before.state);
   const toggles=[];for(const [i,key] of ['Enter','Space','Space','Enter'].entries())
    toggles.push(await press(p,dir,key,view+'-guide-'+i+'.rgba',0));
   await p.keyboard.press('Tab');const next=await snap(p);
   await p.keyboard.press('Shift+Tab');const returned=await snap(p);
   guide={trace,before,toggles,next,returned};
  }
  return {view,w,h,initial,first,activation,viewport,native,count,guide};
 }finally{await c.close()}
}
async function noJS(browser,origin,spec,signals){
 const [view,w,h]=spec,{c,p}=await makeContext(browser,origin,view,w,h,signals,true);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});
  const initial=await dom(p),count=await p.locator('#'+ID).count();assert(count<=1&&initial.skipHidden);
  let guide=null;
  if(count===1){
   const trace=await tabTo(p,a=>a.guideSummary,initial.active);
   const before=await dom(p);await p.keyboard.press('Enter');const opened=await dom(p);
   await p.keyboard.press('Space');const closed=await dom(p);
   guide={trace,before,opened,closed};
  }
  return {view,w,h,initial,count,guide};
 }finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,8,'Usage: node guide-browser.cjs TEST_SOURCE BUILD_SOURCE PAGES BINDING ORIGIN ABSENT_RGBA_DIR');
 const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);
 assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),pw=require(require.resolve('playwright',{paths:[T,__dirname]}));
 const playwright=require(require.resolve('playwright/package.json',{paths:[T,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{
  try{const u=new URL(req.url,'http://127.0.0.1');
   if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
   assert.equal(u.pathname,PFX+'studio/');const f=path.join(P,'studio/index.html');
   res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(REG(f));
  }catch{res.writeHead(404).end()}
 });
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
 try{
  browser=await pw.chromium.launch({headless:true});
  const lanes=[],noJs=[];for(const v of VIEWS)lanes.push(await lane(browser,origin,dir,v,signals));for(const v of VIEWS)noJs.push(await noJS(browser,origin,v,signals));
  assert.deepEqual(signals,{errors:[],external:[],http:[]});
  const targetPassed=[...lanes,...noJs].every(x=>x.count===1);
  process.stdout.write(JSON.stringify({schema:'tria-r67-studio-keyboard-guide-v1',scope:SCOPE,source,playwright,browser:browser.version(),lanes,noJs,signals,targetPassed},null,2)+'\n');
  process.exitCode=targetPassed?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R67_KEYBOARD_GUIDE_SETUP_OR_CONTROL_FAILURE',e);process.exitCode=2});
