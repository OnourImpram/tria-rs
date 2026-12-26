// R70 test-only: actual material override scope explanation and existing native controls; no product mutation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=physical-pbr-matrix&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual standalone CPU Studio material override scope discovery and native frame controls; no renderer or screen-reader claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','scripts/r70-studio-material-scope/material-scope-browser.cjs','scripts/r70-studio-material-scope/verify-material-scope.py'];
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r70-studio-build-origin-v1');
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

const SCOPE_ID='mat-override-scope';
const NONE='No selection: all eligible shaded scene draws. Unlit and custom shaders are excluded.';
const chosenText=n=>`Selected node: ${n}. Only its direct eligible shaded draws; not descendants. Unlit and custom shaders are excluded. A node may have no eligible draws.`;
async function state(p){
 const st=await p.evaluate(id=>{
  const by=x=>document.getElementById(x),enable=by('mat-enable'),nodes=JSON.parse(studio.scene_tree_json());
  const scope=by(id),selectedTab=document.querySelector('.tabs button[aria-selected=true]').id;
  let scopeStatus={count:document.querySelectorAll('#'+id).length,text:null,role:null,live:null,atomic:null,describedBy:enable.getAttribute('aria-describedby'),visible:false};
  if(scope)scopeStatus={...scopeStatus,text:scope.textContent.trim(),role:scope.getAttribute('role'),live:scope.getAttribute('aria-live'),atomic:scope.getAttribute('aria-atomic'),visible:scope.getClientRects().length>0&&getComputedStyle(scope).visibility!=='hidden'};
  const vals={};for(const k of ['rough','metal','coat','sheen','irid'])vals[k]=by('mat-'+k).value;
  return {scene:mode,name:by('name').textContent,picked:by('picked').textContent,nativeName:studio.selected_name(),tree:nodes,
   rows:[...document.querySelectorAll('#tree > [role=treeitem]')].map(b=>({id:Number(b.dataset.nodeId),text:b.textContent,selected:b.getAttribute('aria-selected'),level:Number(b.getAttribute('aria-level')),tabIndex:b.tabIndex})),
   selectedTab,material:{enabled:enable.checked,label:enable.closest('label').textContent.trim(),values:vals,scope:scopeStatus},
   camera:{yaw,pitch,zoom,time:t,playing},engine:by('engine').value,backend:by('backend').textContent,forcedCpu,forcedWebGl2,
   controls:{light:by('light').value,elev:by('elev').value,speed:by('speed').value},
   address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   guideCount:document.querySelectorAll('#viewport-keyboard-help').length,downloadCount:document.querySelectorAll('#download-wgsl').length,licenseOpen:document.querySelector('details.lic').open};
 },SCOPE_ID);
 return {...st,active:await focus(p)};
}
async function frame(p,dir,file,scene,previous=0){
 await waitFrame(p,scene,previous);const x=await p.evaluate(()=>{const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';
 for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));
 return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:btoa(raw)}});
 const b=Buffer.from(x.raw,'base64');assert.equal(b.length,x.w*x.h*4);fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});delete x.raw;return {...x,file,...pair(b)};
}
async function observe(p){
 await p.evaluate(()=>{
  window.__r70Events=[];
  for(const type of ['keydown','pointerdown','click','input','change'])document.addEventListener(type,e=>{
   const el=e.target.closest('#tree > [role=treeitem],#clear-pick,.tabs button,#mat-enable,#mat-rough,#mat-metal,#choices button');
   if(!el)return;
   const index=[...document.querySelectorAll('#choices button')].indexOf(el);
   const rec={type,target:el.id,nodeId:el.dataset.nodeId===undefined?null:Number(el.dataset.nodeId),sceneButton:index<0?null:index,key:e.key??null,detail:'detail' in e?e.detail:null,pointerType:e.pointerType??null,trusted:e.isTrusted,prevented:false};
   window.__r70Events.push(rec);setTimeout(()=>{rec.prevented=e.defaultPrevented},0);
  },true);
 });
}
const selected=s=>s.tree.filter(n=>n.selected).map(n=>n.id);
async function panel(p,target,fromViewport=false){
 const curr=(await state(p)).selectedTab;
 if((await focus(p)).id!==curr)await tabTo(p,curr,!fromViewport);
 if(target==='tab-scenes')await p.keyboard.press('Home');
 else if(target==='tab-tree')await p.keyboard.press('End');
 else if(curr==='tab-scenes')await p.keyboard.press('ArrowRight');
 else if(curr==='tab-tree')await p.keyboard.press('ArrowLeft');
 const s=await state(p);assert.equal(s.selectedTab,target);assert.equal(s.active.id,target);return s;
}
async function inspector(p,inspections,kind,fromViewport=false){
 await panel(p,'tab-inspector',fromViewport);
 await tabTo(p,'mat-enable');
 const s=await state(p);assert.equal(s.active.id,'mat-enable');
 inspections.push({kind,state:s});
 return s;
}
async function treeRoot(p){
 await panel(p,'tab-tree');
 await tabTo(p,'clear-pick');
 await p.keyboard.press('Tab');await p.keyboard.press('Home');
 const s=await state(p);assert.equal(s.active.nodeId,s.tree[0].id);return s;
}
async function action(p,dir,view,kind,key,sceneButton=null){
 const before=await state(p),serial=Number(await p.locator('#cpu').getAttribute('data-render-serial'));
 await p.evaluate(()=>{window.__r70Events.length=0});
 if(sceneButton!==null)await p.locator('#choices button').nth(sceneButton).click();
 else await p.keyboard.press(key);
 const scene=sceneButton??before.scene;
 await waitFrame(p,scene,serial);await tick(p);
 const after=await state(p),events=await p.evaluate(()=>window.__r70Events.slice());
 const pixels=await frame(p,dir,view+'-'+kind+'.rgba',scene,serial);
 return {kind,key,sceneButton,before,after,events,pixels};
}
async function checkbox(p){
 if((await focus(p)).id!=='mat-enable')await tabTo(p,'mat-enable',true);
 assert.equal((await focus(p)).id,'mat-enable');
}
async function clear(p,dir,view,kind){
 await panel(p,'tab-tree');await tabTo(p,'clear-pick');return action(p,dir,view,kind,'Enter');
}
async function lane(browser,origin,dir,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});await waitFrame(p,1);await tick(p);
  const initial=await state(p),initialFrame=await frame(p,dir,view+'-initial.rgba',1);
  assert(initial.active.tag==='BODY'&&initial.active.documentHasFocus);
  assert.equal(initial.tree[0].id,0);assert.equal(initial.tree[0].name,'Physical PBR Matrix');
  assert.equal(initial.tree[2].name,'EON Copper · Rough 0.00');assert.deepEqual(selected(initial),[]);
  await observe(p);await p.keyboard.press('Tab');const first=await focus(p);assert(first.id===SKIP&&first.focusVisible);
  await p.keyboard.press(view==='desktop'?'Enter':'Space');const viewport=await focus(p);assert.equal(viewport.id,'viewport');
  const inspections=[],actions=[];
  await inspector(p,inspections,'initial-global',true);
  await p.keyboard.press('Tab');assert.equal((await focus(p)).id,'mat-rough');
  actions.push(await action(p,dir,view,'rough-end','End'));
  await p.keyboard.press('Tab');assert.equal((await focus(p)).id,'mat-metal');
  actions.push(await action(p,dir,view,'metal-home','Home'));
  await checkbox(p);actions.push(await action(p,dir,view,'global-on','Space'));
  actions.push(await action(p,dir,view,'global-off','Space'));
  await treeRoot(p);actions.push(await action(p,dir,view,'root-select','Enter'));
  await inspector(p,inspections,'selected-zero-root');
  actions.push(await action(p,dir,view,'root-on','Space'));
  actions.push(await clear(p,dir,view,'root-clear-on'));
  await inspector(p,inspections,'cleared-global-on');
  actions.push(await action(p,dir,view,'global-off-after-clear','Space'));
  const tr=await treeRoot(p);await p.keyboard.press('ArrowDown');await p.keyboard.press('ArrowDown');
  assert.equal((await focus(p)).nodeId,tr.tree[2].id);
  actions.push(await action(p,dir,view,'child-select','Enter'));
  await inspector(p,inspections,'selected-pbr-child');
  actions.push(await action(p,dir,view,'child-on','Space'));
  actions.push(await action(p,dir,view,'child-off-repeat','Space'));
  actions.push(await action(p,dir,view,'child-on-repeat','Space'));
  actions.push(await clear(p,dir,view,'child-clear-on'));
  await inspector(p,inspections,'child-cleared-global-on');
  actions.push(await action(p,dir,view,'global-off-final','Space'));
  // Native scene navigation resets the selected native node; a custom shader
  // child supplies the real excluded-draw/no-effect control.
  await panel(p,'tab-scenes');
  actions.push(await action(p,dir,view,'shader-scene',null,7));
  const gs=await state(p);assert.equal(gs.tree[0].name,'Live Shader Stage');assert.deepEqual(selected(gs),[]);
  // Scene button lies after active Scenes tab, so native reverse route is valid.
  await treeRoot(p);await p.keyboard.press('ArrowDown');await p.keyboard.press('ArrowDown');
  assert.equal((await state(p)).tree[2].name,'Shader Knot');
  actions.push(await action(p,dir,view,'custom-select','Enter'));
  await inspector(p,inspections,'selected-custom-shader');
  actions.push(await action(p,dir,view,'custom-on','Space'));
  actions.push(await action(p,dir,view,'custom-off','Space'));
  actions.push(await clear(p,dir,view,'custom-clear'));
  await inspector(p,inspections,'final-global');
  return {view,w,h,initial,initialFrame,first,viewport,inspections,actions};
 }finally{await c.close()}
}
async function noJS(browser,origin,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals,true);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});
  return await p.evaluate(({view,w,h,id})=>({view,w,h,scopeCount:document.querySelectorAll('#'+id).length,scopeVisible:!!document.getElementById(id)?.getClientRects().length,inspectorHidden:document.getElementById('pane-inspector').hidden,skipHidden:document.getElementById('studio-skip-viewport').hidden,noscript:document.querySelector('.no-script').textContent.trim()}),{view,w,h,id:SCOPE_ID});
 }finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,8);
 const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),pw=require(require.resolve('playwright',{paths:[T,__dirname]})),playwright=require(require.resolve('playwright/package.json',{paths:[T,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end()}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
 try{
  browser=await pw.chromium.launch({headless:true});
  const lanes=[],noJs=[];for(const v of VIEWS)lanes.push(await lane(browser,origin,dir,v,signals));for(const v of VIEWS)noJs.push(await noJS(browser,origin,v,signals));
  const rows=lanes.flatMap(l=>l.inspections).map(a=>a.state);
  const absent=rows.every(x=>x.material.scope.count===0);
  const desired=rows.every(x=>{const s=x.material.scope,node=x.tree.find(n=>n.selected);return s.count===1&&s.visible&&s.text===(node?chosenText(node.name):NONE)&&s.role==='status'&&s.live==='polite'&&s.atomic==='true'&&s.describedBy?.split(/\s+/).includes(SCOPE_ID)});
  assert(absent||desired,'mixed/wrong material scope; not interpretable old or desired');
  process.stdout.write(JSON.stringify({schema:'tria-r70-studio-material-scope-v1',scope:SCOPE,source,playwright,browser:browser.version(),lanes,noJs,signals,targetPassed:desired},null,2)+'\n');
  process.exitCode=desired?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R70_MATERIAL_SCOPE_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
