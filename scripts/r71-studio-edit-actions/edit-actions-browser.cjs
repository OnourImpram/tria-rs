// R71 test-only: genuine native edit-history discoverability and retained reversible edit controls; no product mutation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=physical-pbr-matrix&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual standalone CPU Studio reversible scene edit actions and native history controls; no renderer or screen-reader claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','scripts/r71-studio-edit-actions/edit-actions-browser.cjs','scripts/r71-studio-edit-actions/verify-edit-actions.py'];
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r71-studio-build-origin-v1');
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

const ACTION_IDS=['hide-selected','undo-edit','redo-edit'];
const GROUP='scene-edit-actions',HELP='scene-edit-help';
const LABELS=['Hide selected (undoable)','Undo','Redo'];
const HELP_TEXT='Hides the selected node in the current scene. Undo restores it.';
const selected=s=>s.tree.filter(n=>n.selected).map(n=>n.id);
async function state(p){
 const st=await p.evaluate(({ids,group,help})=>{
  const by=x=>document.getElementById(x),nodes=JSON.parse(studio.scene_tree_json()),g=by(group),h=by(help);
  const controls=ids.map(id=>{const b=by(id);if(!b)return {id,count:0};const r=b.getBoundingClientRect(),c=getComputedStyle(b);return {id,count:document.querySelectorAll('#'+id).length,tag:b.tagName,type:b.type,text:b.textContent.trim(),describedBy:b.getAttribute('aria-describedby'),ariaDisabled:b.getAttribute('aria-disabled'),nativeDisabled:b.disabled,visible:b.getClientRects().length>0,rect:{x:r.x,y:r.y,w:r.width,h:r.height},fontSize:parseFloat(c.fontSize),outlineWidth:parseFloat(c.outlineWidth)}});
  return {scene:mode,name:by('name').textContent,picked:by('picked').textContent,nativeName:studio.selected_name(),tree:nodes,
   rows:[...document.querySelectorAll('#tree > [role=treeitem]')].map(b=>({id:Number(b.dataset.nodeId),text:b.textContent,selected:b.getAttribute('aria-selected'),level:Number(b.getAttribute('aria-level')),tabIndex:b.tabIndex})),
   history:{undo:studio.can_undo(),redo:studio.can_redo()},selectedTab:document.querySelector('.tabs button[aria-selected=true]').id,
   edits:{groupCount:document.querySelectorAll('#'+group).length,helpCount:document.querySelectorAll('#'+help).length,groupRole:g?.getAttribute('role')??null,groupLabel:g?.getAttribute('aria-label')??null,helpText:h?.textContent.trim()??null,visible:!!g?.getClientRects().length,controls},
   material:{enabled:by('mat-enable').checked,scope:by('mat-override-scope').textContent.trim()},
   camera:{yaw,pitch,zoom,time:t,playing},engine:by('engine').value,backend:by('backend').textContent,forcedCpu,forcedWebGl2,
   context:{light:by('light').value,elev:by('elev').value,speed:by('speed').value,notice:by('notice').textContent.trim(),noticeHidden:by('notice').hidden},
   address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   guideCount:document.querySelectorAll('#viewport-keyboard-help').length,wgslCount:document.querySelectorAll('#download-wgsl').length,skipCount:document.querySelectorAll('#studio-skip-viewport').length,licenseOpen:document.querySelector('details.lic').open};
 },{ids:ACTION_IDS,group:GROUP,help:HELP});return {...st,active:await focus(p)};
}
async function frame(p,dir,file,scene,previous=0){
 await waitFrame(p,scene,previous);const x=await p.evaluate(()=>{const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:btoa(raw)}});
 const b=Buffer.from(x.raw,'base64');assert.equal(b.length,x.w*x.h*4);fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});delete x.raw;return {...x,file,...pair(b)};
}
async function tabToTree(p){
 let a=await focus(p),seen=new Set();
 for(let i=0;i<192&&a.nodeId===null;i++){await p.keyboard.press('Tab');a=await focus(p);const k=JSON.stringify([a.path,a.documentHasFocus]);assert(!seen.has(k),'Tab cycle before tree row');seen.add(k);}
 assert(a.nodeId!==null&&a.focusVisible&&a.documentHasFocus);
}
async function panel(p,target){
 const curr=(await state(p)).selectedTab;
 if((await focus(p)).id!==curr)await tabTo(p,curr,(await focus(p)).id!=='viewport');
 if(target==='tab-tree')await p.keyboard.press('End');else if(target==='tab-scenes')await p.keyboard.press('Home');
 else throw Error('unexpected target panel');
 const s=await state(p);assert.equal(s.selectedTab,target);assert.equal(s.active.id,target);return s;
}
async function reachTree(p){await panel(p,'tab-tree');await tabToTree(p);await p.keyboard.press('Home');const s=await state(p);assert.equal(s.active.nodeId,s.tree[0].id);return s}
async function observe(p){
 await p.evaluate(ids=>{
  window.__r71Events=[];
  for(const type of ['keydown','pointerdown','click'])document.addEventListener(type,e=>{
   const el=e.target.closest('#viewport,#tree > [role=treeitem],#choices button,#clear-pick,'+ids.map(x=>'#'+x).join(','));
   if(!el)return;
   const i=[...document.querySelectorAll('#choices button')].indexOf(el);
   const rec={type,target:el.id,nodeId:el.dataset.nodeId===undefined?null:Number(el.dataset.nodeId),sceneButton:i<0?null:i,key:e.key??null,ctrl:!!e.ctrlKey,meta:!!e.metaKey,shift:!!e.shiftKey,detail:'detail' in e?e.detail:null,pointerType:e.pointerType??null,trusted:e.isTrusted,prevented:false};
   window.__r71Events.push(rec);setTimeout(()=>{rec.prevented=e.defaultPrevented},0);
  },true);
 },ACTION_IDS);
}
async function action(p,dir,view,lane,kind,command,{render=true,sceneButton=null,touch=null}={}){
 const before=await state(p),serial=Number(await p.locator('#cpu').getAttribute('data-render-serial'));
 await p.evaluate(()=>{window.__r71Events.length=0});
 if(sceneButton!==null)await p.locator('#choices button').nth(sceneButton).click();
 else if(touch!==null)await p.locator('#'+touch).tap();
 else await p.keyboard.press(command);
 const scene=sceneButton??before.scene;
 if(render)await waitFrame(p,scene,serial);await tick(p);
 const after=await state(p),events=await p.evaluate(()=>window.__r71Events.slice());
 const pixels=await frame(p,dir,`${view}-${lane}-${kind}.rgba`,scene,render?serial:0);
 return {kind,command,sceneButton,touch,render,before,after,events,pixels};
}
async function prepare(browser,origin,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals);
 await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});await waitFrame(p,1);await tick(p);
 const initial=await state(p);assert(initial.active.tag==='BODY');
 assert.equal(initial.tree[0].id,0);assert.equal(initial.tree[0].name,'Physical PBR Matrix');assert.equal(initial.tree[2].name,'EON Copper · Rough 0.00');
 assert.deepEqual(selected(initial),[]);assert.deepEqual(initial.history,{undo:false,redo:false});
 await observe(p);await p.keyboard.press('Tab');const first=await focus(p);assert(first.id===SKIP&&first.focusVisible);
 await p.keyboard.press(view==='desktop'?'Enter':'Space');const viewport=await focus(p);assert.equal(viewport.id,'viewport');
 return {c,p,initial,first,viewport};
}
async function nativeLane(browser,origin,dir,v,signals){
 const [view,w,h]=v,{c,p,initial,first,viewport}=await prepare(browser,origin,v,signals);
 try{
  const initialFrame=await frame(p,dir,`${view}-native-initial.rgba`,1),actions=[];
  for(const [kind,key] of [['delete-empty','Delete'],['undo-empty','Control+z'],['redo-empty','Control+y']])actions.push(await action(p,dir,view,'native',kind,key,{render:false}));
  const root=await reachTree(p);actions.push(await action(p,dir,view,'native','root-select','Enter'));
  await p.keyboard.press('ArrowDown');await p.keyboard.press('ArrowDown');assert.equal((await focus(p)).nodeId,root.tree[2].id);
  actions.push(await action(p,dir,view,'native','child-select','Enter'));
  await tabTo(p,'viewport',true);
  for(const [kind,key] of [['hide','Delete'],['undo','Control+z'],['redo','Control+y'],['undo-again','Control+z']])
   actions.push(await action(p,dir,view,'native',kind,key));
  actions.push(await action(p,dir,view,'native','redo-shift','Control+Shift+z'));
  actions.push(await action(p,dir,view,'native','restore','Control+z'));
  const controls=await (async()=>{await panel(p,'tab-tree');return state(p)})();
  await panel(p,'tab-scenes');actions.push(await action(p,dir,view,'native','switch',null,{sceneButton:7}));
  return {view,w,h,initial,initialFrame,first,viewport,actions,controls};
 }finally{await c.close();}
}
async function targetLane(browser,origin,dir,v,signals){
 const [view,w,h]=v,{c,p,initial,first,viewport}=await prepare(browser,origin,v,signals);
 try{
  const initialFrame=await frame(p,dir,`${view}-target-initial.rgba`,1),actions=[];
  await panel(p,'tab-tree');
  let controls=await state(p);
  const counts=controls.edits.controls.map(x=>x.count);
  if(counts.every(n=>n===0))return {view,w,h,initial,initialFrame,first,viewport,controls,actions,absent:true};
  assert.deepEqual(counts,[1,1,1]);assert.equal(controls.edits.groupCount,1);
  // Disabled semantic controls remain focusable and activate no native
  // command. Native Enter/Space press, not DOM .click, exercises denial.
  for(const id of ACTION_IDS){await tabTo(p,id);actions.push(await action(p,dir,view,'target','disabled-'+id,'Enter',{render:false}));}
  const root=await reachTree(p);actions.push(await action(p,dir,view,'target','root-select','Enter'));
  await p.keyboard.press('ArrowDown');await p.keyboard.press('ArrowDown');assert.equal((await focus(p)).nodeId,root.tree[2].id);
  actions.push(await action(p,dir,view,'target','child-select','Enter'));
  for(const [kind,id,key] of [['hide','hide-selected','Enter'],['undo','undo-edit','Space'],['redo','redo-edit','Enter'],['restore','undo-edit','Space']]){
   await tabTo(p,id,true);
   actions.push(await action(p,dir,view,'target',kind,view==='mobile'?null:key,view==='mobile'?{touch:id}:{}));
  }
  await panel(p,'tab-scenes');actions.push(await action(p,dir,view,'target','switch',null,{sceneButton:7}));
  await panel(p,'tab-tree');const after=await state(p);
  return {view,w,h,initial,initialFrame,first,viewport,controls,after,actions,absent:false};
 }finally{await c.close();}
}
async function noJS(browser,origin,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});return await p.evaluate(({view,w,h,group,ids})=>({view,w,h,groupCount:document.querySelectorAll('#'+group).length,counts:ids.map(id=>document.querySelectorAll('#'+id).length),groupVisible:!!document.getElementById(group)?.getClientRects().length,treeHidden:document.getElementById('pane-tree').hidden,skipHidden:document.getElementById('studio-skip-viewport').hidden,noscript:document.querySelector('.no-script').textContent.trim()}),{view,w,h,group:GROUP,ids:ACTION_IDS});}finally{await c.close();}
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
  const native=[],targets=[],noJs=[];
  for(const v of VIEWS)native.push(await nativeLane(browser,origin,dir,v,signals));
  for(const v of VIEWS)targets.push(await targetLane(browser,origin,dir,v,signals));
  for(const v of VIEWS)noJs.push(await noJS(browser,origin,v,signals));
  const old=targets.every(v=>v.absent),desired=targets.every(v=>!v.absent);
  assert(old||desired,'mixed edit-action availability');
  process.stdout.write(JSON.stringify({schema:'tria-r71-studio-edit-actions-v1',scope:SCOPE,source,playwright,browser:browser.version(),native,targets,noJs,signals,targetPassed:desired},null,2)+'\n');
  process.exitCode=desired?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R71_EDIT_ACTIONS_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
