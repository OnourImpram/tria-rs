// R69 test-only: genuine first hierarchy NodeId zero selection, no product mutation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=live-shader-graph&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual standalone CPU Studio first raw NodeId zero hierarchy selection and native keyboard/pointer controls; no GPU or screen-reader claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','scripts/r69-studio-zero-node/zero-node-browser.cjs','scripts/r69-studio-zero-node/verify-zero-node.py'];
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r69-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);
 p.on('pageerror',e=>signals.errors.push({view,kind:'pageerror',message:e.message}));
 p.on('console',m=>{if(m.type()==='error')signals.errors.push({view,kind:'console',message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({view,url:r.url()})});
 p.on('response',r=>{if(r.status()>=400)signals.http.push({view,url:r.url(),status:r.status()})});
 p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({view,url:r.url(),error:r.failure()?.errorText})});
 return {c,p};
}
async function focus(p){return p.evaluate(()=>{
 const a=document.activeElement;
 const selector=e=>{if(!e||e===document.documentElement)return 'html';const ss=[...e.parentElement.children].filter(x=>x.localName===e.localName);return selector(e.parentElement)+' > '+e.localName+':nth-of-type('+(ss.indexOf(e)+1)+')'};
 const r=a.getBoundingClientRect(),s=getComputedStyle(a);
 return {id:a.id,nodeId:a.dataset.nodeId===undefined?null:Number(a.dataset.nodeId),tag:a.tagName,path:selector(a),focusVisible:a.matches(':focus-visible'),documentHasFocus:document.hasFocus(),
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
 const st=await p.evaluate(()=>({scene:mode,name:document.getElementById('name').textContent,picked:document.getElementById('picked').textContent,nativeName:studio.selected_name(),
  tree:JSON.parse(studio.scene_tree_json()),rows:[...document.querySelectorAll('#tree > [role=treeitem]')].map(b=>({id:Number(b.dataset.nodeId),text:b.textContent,selected:b.getAttribute('aria-selected'),level:Number(b.getAttribute('aria-level')),tabIndex:b.tabIndex})),
  tabs:[...document.querySelectorAll('.tabs button')].map(b=>({id:b.id,selected:b.getAttribute('aria-selected'),tabIndex:b.tabIndex,hidden:document.getElementById(b.dataset.pane).hidden})),
  camera:{yaw,pitch,zoom,time:t,playing},engine:document.getElementById('engine').value,backend:document.getElementById('backend').textContent,forcedCpu,forcedWebGl2,
  controls:{light:document.getElementById('light').value,elev:document.getElementById('elev').value,speed:document.getElementById('speed').value},
  address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
  guideCount:document.querySelectorAll('#viewport-keyboard-help').length,downloadCount:document.querySelectorAll('#download-wgsl').length,licenseOpen:document.querySelector('details.lic').open}));
 return {...st,active:await focus(p)};
}
async function frame(p,dir,file,scene,previous=0){
 await waitFrame(p,scene,previous);const x=await p.evaluate(()=>{const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';
 for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));
 return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:btoa(raw)}});
 const b=Buffer.from(x.raw,'base64');assert.equal(b.length,x.w*x.h*4);fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});delete x.raw;return {...x,file,...pair(b)};
}

// Trusted events only; never change a DOM target, focus, selection or renderer.
async function observe(p){
 await p.evaluate(()=>{
  window.__r69Events=[];
  for(const type of ['keydown','pointerdown','click'])document.addEventListener(type,e=>{
   const b=e.target.closest('#tree > [role=treeitem],#clear-pick,.tabs button');
   if(!b)return;
   const rec={type,target:b.id,nodeId:b.dataset.nodeId===undefined?null:Number(b.dataset.nodeId),key:e.key??null,detail:'detail' in e?e.detail:null,pointerType:e.pointerType??null,trusted:e.isTrusted,prevented:false};
   window.__r69Events.push(rec);
   setTimeout(()=>{rec.prevented=e.defaultPrevented},0);
  },true);
 });
}
const row=(p,id)=>p.locator('#tree > [role=treeitem][data-node-id="'+id+'"]');
async function enterTree(p,reverse=false){
 const nav=await tabTo(p,'tab-scenes',reverse);
 await p.keyboard.press('End');const end=await state(p);assert.equal(end.active.id,'tab-tree');
 const clear=await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');const root=await state(p);
 assert.equal(root.active.nodeId,root.tree[0].id);return {nav,end,clear,root};
}
async function action(p,dir,v,kind,key,pointerId=null){
 const before=await state(p),serial=await p.locator('#cpu').getAttribute('data-render-serial');
 await p.evaluate(()=>{window.__r69Events.length=0});
 if(pointerId!==null){
  await row(p,pointerId).click();
 }else await p.keyboard.press(key);
 await waitFrame(p,before.scene,Number(serial));await tick(p);
 const after=await state(p),events=await p.evaluate(()=>window.__r69Events.slice());
 const pixels=await frame(p,dir,v+'-'+kind+'.rgba',after.scene,Number(serial));
 return {kind,key,pointerId,before,after,events,pixels};
}
async function clear(p,dir,v,kind){
 await tabTo(p,'clear-pick',true);return action(p,dir,v,kind,'Enter');
}
async function rootFocus(p){await p.keyboard.press('Tab');await p.keyboard.press('Home');const s=await state(p);assert.equal(s.active.nodeId,s.tree[0].id);return s}
async function lane(browser,origin,dir,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});await waitFrame(p,7);await tick(p);
  const initial=await state(p),initialFrame=await frame(p,dir,view+'-initial.rgba',7);
  assert(initial.active.tag==='BODY'&&initial.active.documentHasFocus);
  assert.equal(initial.tree[0].id,0);assert.equal(initial.tree[0].name,'Live Shader Stage');assert.equal(initial.tree[1].id,1);assert.equal(initial.tree[1].name,'Shader Plinth');
  await observe(p);await p.keyboard.press('Tab');const first=await focus(p);assert(first.id===SKIP&&first.focusVisible);
  await p.keyboard.press(view==='desktop'?'Enter':'Space');const viewport=await focus(p);assert.equal(viewport.id,'viewport');
  const entry=await enterTree(p),actions=[];
  actions.push(await action(p,dir,view,'zero-enter','Enter'));
  actions.push(await clear(p,dir,view,'clear-enter'));
  await rootFocus(p);actions.push(await action(p,dir,view,'zero-space','Space'));
  actions.push(await clear(p,dir,view,'clear-space'));
  // Native Playwright mouse in each viewport; no synthetic click dispatch or touch claim.
  actions.push(await action(p,dir,view,'zero-pointer',null,0));
  actions.push(await clear(p,dir,view,'clear-pointer'));
  await rootFocus(p);await p.keyboard.press('ArrowDown');const childFocus=await state(p);assert.equal(childFocus.active.nodeId,1);
  actions.push(await action(p,dir,view,'child-enter','Enter'));
  actions.push(await clear(p,dir,view,'clear-child'));
  // Another real selected scene instance allocates fresh IDs, so its root
  // is nonzero but the ordered authored shader tree must be equivalent.
  await tabTo(p,'tab-tree',true);await p.keyboard.press('Home');
  const serial=Number(await p.locator('#cpu').getAttribute('data-render-serial'));
  await p.locator('#choices button').nth(1).click();await waitFrame(p,1,serial);await tick(p);
  const away=await state(p),awayFrame=await frame(p,dir,view+'-away.rgba',1,serial);
  await p.locator('#choices button').nth(7).click();await waitFrame(p,7,awayFrame.serial);await tick(p);
  const home=await state(p),homeFrame=await frame(p,dir,view+'-home.rgba',7,awayFrame.serial);
  assert(home.tree[0].id>0&&home.tree[0].name==='Live Shader Stage');
  const reentry=await enterTree(p,true);
  actions.push(await action(p,dir,view,'reentered-root','Enter'));
  actions.push(await clear(p,dir,view,'clear-reentered-root'));
  return {view,w,h,initial,initialFrame,first,viewport,entry,actions,childFocus,away,awayFrame,home,homeFrame,reentry};
 }finally{await c.close()}
}
async function noJS(browser,origin,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals,true);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});
  return await p.evaluate(({view,w,h})=>({view,w,h,treeRows:document.querySelectorAll('#tree > [role=treeitem]').length,treeHidden:document.getElementById('pane-tree').hidden,skipHidden:document.getElementById('studio-skip-viewport').hidden,guideCount:document.querySelectorAll('#viewport-keyboard-help').length,activeTab:document.querySelector('.tabs button[aria-selected=true]').id,noscript:document.querySelector('.no-script').textContent.trim()}),{view,w,h});
 }finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,8);
 const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),pw=require(require.resolve('playwright',{paths:[T,__dirname]})),playwright=require(require.resolve('playwright/package.json',{paths:[T,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end()}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
 try{browser=await pw.chromium.launch({headless:true});const lanes=[],noJs=[];for(const v of VIEWS)lanes.push(await lane(browser,origin,dir,v,signals));for(const v of VIEWS)noJs.push(await noJS(browser,origin,v,signals));
 const values=lanes.flatMap(l=>l.actions.filter(a=>a.kind.startsWith('zero-')).map(a=>a.after.tree.filter(n=>n.selected).map(n=>n.id)));
 const old=values.every(x=>x.length===0),desired=values.every(x=>x.length===1&&x[0]===0);assert(old||desired,'Mixed or wrong target selection');
 process.stdout.write(JSON.stringify({schema:'tria-r69-studio-zero-node-v1',scope:SCOPE,source,playwright,browser:browser.version(),lanes,noJs,signals,targetPassed:desired},null,2)+'\n');process.exitCode=desired?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R69_ZERO_NODE_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
