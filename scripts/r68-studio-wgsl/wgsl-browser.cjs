// R68 test-only: actual Studio generated WGSL retrieval, no product mutation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=live-shader-graph&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual standalone CPU Studio generated WGSL retrieval and browser clipboard permissions; no GPU shader execution claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','scripts/r68-studio-wgsl/wgsl-browser.cjs','scripts/r68-studio-wgsl/verify-wgsl.py'];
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r68-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}
const DOWNLOAD='download-wgsl',COPY='copy-wgsl',CODE='wgsl-code',STATUS='shader-copy-status';
const PRESETS=[0,6];
const MODES=['granted','denied'];
const visible=async(p,id)=>p.locator('#'+id).isVisible();
async function context(browser,origin,view,w,h,signals,permission,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,acceptDownloads:true,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 if(permission==='granted')await c.grantPermissions(['clipboard-read','clipboard-write'],{origin});
 // Observation-only wrapper forwards to the real native Clipboard method; no
 // synthetic clipboard success or denial, no DOM/engine mutation.
 if(!noJs)await c.addInitScript(()=>{
  window.__r68Copy=[];
  const cb=navigator.clipboard;if(!cb)return;
  const original=cb.writeText.bind(cb);
  Object.defineProperty(cb,'writeText',{configurable:true,value:async text=>{
   const r={text,settled:false,ok:false,error:null};window.__r68Copy.push(r);
   try{await original(text);r.ok=true;}catch(e){r.error={name:e.name,message:String(e.message)};throw e;}finally{r.settled=true;}
  }});
 });
 const p=await c.newPage();p.setDefaultTimeout(90000);
 if(permission==='denied'){
  // Genuine Chromium permission denial. If unsupported, fail closed rather
  // than replacing native result with a synthetic rejecting function.
  const session=await c.newCDPSession(p),{targetInfo}=await session.send('Target.getTargetInfo');
  assert(targetInfo.browserContextId);
  await session.send('Browser.setPermission',{permission:{name:'clipboard-write',allowWithoutSanitization:false},setting:'denied',origin,browserContextId:targetInfo.browserContextId});
  // Keep this session attached until scoped context.close(): CDP detach resets permission overrides.
 }
 const label=view+'-'+permission;
 p.on('pageerror',e=>signals.errors.push({label,kind:'pageerror',message:e.message}));
 p.on('console',m=>{if(m.type()==='error')signals.errors.push({label,kind:'console',message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({label,url:r.url()})});
 p.on('response',r=>{if(r.status()>=400)signals.http.push({label,url:r.url(),status:r.status()})});
 p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({label,url:r.url(),error:r.failure()?.errorText})});
 return {c,p};
}
async function focus(p){return p.evaluate(()=>{
 const a=document.activeElement;
 const selector=e=>{if(!e||e===document.documentElement)return 'html';const ss=[...e.parentElement.children].filter(x=>x.localName===e.localName);return selector(e.parentElement)+' > '+e.localName+':nth-of-type('+(ss.indexOf(e)+1)+')'};
 const r=a.getBoundingClientRect(),s=getComputedStyle(a);
 return {id:a.id,tag:a.tagName,path:selector(a),focusVisible:a.matches(':focus-visible'),documentHasFocus:document.hasFocus(),
  rect:{x:r.x,y:r.y,w:r.width,h:r.height},viewport:[innerWidth,innerHeight],scrollWidth:document.documentElement.scrollWidth,outlineWidth:parseFloat(s.outlineWidth),outlineStyle:s.outlineStyle};
})}
async function tabTo(p,id,reverse=false){
 let a=await focus(p),trace=[],seen=new Set();
 for(let i=0;i<192&&a.id!==id;i++){
  await p.keyboard.press(reverse?'Shift+Tab':'Tab');a=await focus(p);const key=JSON.stringify([a.path,a.documentHasFocus]);assert(!seen.has(key),'Tab cycle before '+id);seen.add(key);trace.push(a);
 }
 assert.equal(a.id,id);assert(a.focusVisible&&a.documentHasFocus);return {trace,active:a};
}
async function tick(p){await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))}
async function waitFrame(p,scene,previous=0){await p.waitForFunction(({scene,previous})=>typeof studio!=='undefined'&&studio&&mode===scene&&
 document.getElementById('cpu').dataset.renderedScene===String(scene)&&Number(document.getElementById('cpu').dataset.renderSerial)>previous&&
 document.getElementById('backend').textContent==='CPU · Rust/WASM',{scene,previous})}
async function state(p){
 const st=await p.evaluate(()=>({scene:mode,name:document.getElementById('name').textContent,picked:document.getElementById('picked').textContent,
  tree:JSON.parse(studio.scene_tree_json()),camera:{yaw,pitch,zoom,time:t,playing},engine:document.getElementById('engine').value,
  backend:document.getElementById('backend').textContent,forcedCpu,forcedWebGl2,
  address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
  guideCount:document.querySelectorAll('#viewport-keyboard-help').length,preset:document.getElementById('shader-preset').value,
  info:studio.shader_info_json(),wgsl:studio.shader_wgsl(),display:document.getElementById('wgsl-code').textContent,
  stage:document.getElementById('shader-stage').textContent,meta:document.getElementById('shader-meta').textContent,
  shaderHidden:document.getElementById('ctx-shader').hidden}));
 const native=st.wgsl,display=st.display;delete st.wgsl;delete st.display;
 return {state:{...st,nativeWgsl:pair(Buffer.from(native)),displayWgsl:pair(Buffer.from(display))},native,display};
}
async function frame(p,dir,file,scene,previous=0){
 await waitFrame(p,scene,previous);const x=await p.evaluate(()=>{const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';
 for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));
 return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:btoa(raw)}});
 const b=Buffer.from(x.raw,'base64');assert.equal(b.length,x.w*x.h*4);fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});delete x.raw;return {...x,file,...pair(b)};
}
async function status(p){return p.evaluate(({status})=>{
 const n=document.getElementById('notice'),u=document.getElementById(status),code=document.getElementById('wgsl-code');
 return {notice:{text:n.textContent,hidden:n.hidden},status:u?{text:u.textContent.trim(),role:u.getAttribute('role'),live:u.getAttribute('aria-live')}:null,code:{tabIndex:code.getAttribute('tabindex'),label:code.getAttribute('aria-label')}};
},{status:STATUS})}
async function lane(browser,origin,dir,v,permission,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals,permission),prefix=view+'-'+permission;
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});await waitFrame(p,7);await tick(p);
  const perm=await p.evaluate(async()=>({available:!!navigator.clipboard,state:(await navigator.permissions.query({name:'clipboard-write'})).state}));
  assert.deepEqual(perm,{available:true,state:permission});
  const initial=await focus(p);assert(initial.tag==='BODY'&&initial.documentHasFocus);
  await p.keyboard.press('Tab');const first=await focus(p);assert(first.id===SKIP&&first.focusVisible);await p.keyboard.press(view==='desktop'?'Enter':'Space');assert.equal((await focus(p)).id,'viewport');
  const count=await p.locator('#'+DOWNLOAD).count();assert(count<=1);const rows=[];let last=0;
  for(const preset of PRESETS){
   const select=await tabTo(p,'shader-preset',preset!==0);
   await p.locator('#shader-preset').selectOption(String(preset));await waitFrame(p,7,last);await tick(p);
   const a=await state(p);assert.equal(a.native,a.display);assert(a.native.includes('@fragment')&&a.native.includes('fn fs_main'));
   if(preset===6)assert(a.native.includes('@vertex')&&a.native.includes('fn vs_main'));
   const sourceFile=prefix+'-p'+preset+'.wgsl';fs.writeFileSync(path.join(dir,sourceFile),Buffer.from(a.native),{flag:'wx'});
   const before=await frame(p,dir,prefix+'-p'+preset+'-before.rgba',7);last=before.serial;
   const copy=await tabTo(p,COPY);await p.waitForFunction(()=>document.getElementById('notice').hidden);
   const beforeStatus=await status(p);await p.evaluate(()=>{window.__r68Copy.length=0});await p.keyboard.press('Enter');
   await p.waitForFunction(()=>window.__r68Copy.length===1&&window.__r68Copy[0].settled);
   await tick(p);
   const calls=await p.evaluate(()=>window.__r68Copy.slice()),afterStatus=await status(p),b=await state(p);
   assert.equal(calls.length,1);assert.equal(calls[0].text,a.native);
   const clipboard=permission==='granted'?await p.evaluate(()=>navigator.clipboard.readText()):null;
   const after=await frame(p,dir,prefix+'-p'+preset+'-after-copy.rgba',7);
   let download=null,codeFocus=null;
   if(count===1){
    const activation=await tabTo(p,DOWNLOAD);
    const event=p.waitForEvent('download');await p.keyboard.press('Enter');const d=await event;assert.equal(await d.failure(),null);
    const file=prefix+'-p'+preset+'-download.wgsl';await d.saveAs(path.join(dir,file));
    const bytes=fs.readFileSync(path.join(dir,file));await tick(p);const s=await state(p);
    download={activation,name:d.suggestedFilename(),file,...pair(bytes),state:s.state,frame:await frame(p,dir,prefix+'-p'+preset+'-after-download.rgba',7)};
    codeFocus=await tabTo(p,CODE);
   }
   rows.push({preset,select,source:{file:sourceFile,...pair(Buffer.from(a.native))},before:a.state,afterCopy:b.state,copy,copyCall:calls[0],clipboard,noticeBefore:beforeStatus,noticeAfter:afterStatus,frames:{before,after},download,codeFocus});
  }
  // Rebuild a different actual scene, then reenter. Never compare arena IDs
  // between instances; exact current native compiled text is what matters.
  await p.locator('#choices button').nth(1).click();await waitFrame(p,1);
  const away={scene:(await state(p)).state.scene,shaderHidden:await p.locator('#ctx-shader').isHidden(),copyVisible:await visible(p,COPY),downloadVisible:count===1?await visible(p,DOWNLOAD):false};
  await p.locator('#choices button').nth(7).click();await waitFrame(p,7);
  const back=await state(p);return {view,w,h,permission,perm,initial,first,count,rows,away,back:{preset:back.state.preset,source:pair(Buffer.from(back.native)),display:pair(Buffer.from(back.display)),guideCount:back.state.guideCount}};
 }finally{await c.close()}
}
async function noJS(browser,origin,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals,'nojs',true);
 try{await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});return {view,w,h,generated:await p.locator('#wgsl-code').textContent(),shaderHidden:await p.locator('#ctx-shader').isHidden(),copyVisible:await visible(p,COPY),downloadCount:await p.locator('#'+DOWNLOAD).count(),downloadVisible:await visible(p,DOWNLOAD),skipHidden:await p.locator('#'+SKIP).isHidden(),guideCount:await p.locator('#viewport-keyboard-help').count()};}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,8);
 const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),pw=require(require.resolve('playwright',{paths:[T,__dirname]})),playwright=require(require.resolve('playwright/package.json',{paths:[T,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end()}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
 try{browser=await pw.chromium.launch({headless:true});const lanes=[],noJs=[];for(const v of VIEWS)for(const m of MODES)lanes.push(await lane(browser,origin,dir,v,m,signals));for(const v of VIEWS)noJs.push(await noJS(browser,origin,v,signals));
 const values=[...lanes.map(l=>l.count),...noJs.map(l=>l.downloadCount)];assert(values.every(x=>x===0)||values.every(x=>x===1));const targetPassed=values.every(x=>x===1);
 process.stdout.write(JSON.stringify({schema:'tria-r68-studio-wgsl-v1',scope:SCOPE,source,playwright,browser:browser.version(),lanes,noJs,signals,targetPassed},null,2)+'\n');process.exitCode=targetPassed?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R68_WGSL_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
