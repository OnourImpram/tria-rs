// R74 test-only: genuine visible static local GLB export scope; no product mutation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio visible supported static local GLB export, existing native controls and bounded denial; not a project save or lossless source claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r74_static_glb_export_tests.rs','scripts/r74-studio-static-glb/static-glb-browser.cjs','scripts/r74-studio-static-glb/verify-static-glb.py','crates/tria-assets/fixtures/ribbon.glb'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r74_static_glb_export_tests.rs'))||n==='crates/tria-assets/fixtures/ribbon.glb'?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r74-studio-build-origin-v1');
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

const IDS=['export-glb','scene-glb-export-scope'],CONTROL='export-glb',SCOPE_TEXT='Visible supported static local meshes only. Hidden nodes are omitted. This is not a full project or a lossless source export; animation, skinning, camera, environment and runtime effects are not preserved.';
const LEFT='R74StaticLeft',RIGHT='R74StaticRight';
async function state(p){
 const x=await p.evaluate(ids=>{
  const g=id=>document.getElementById(id),b=g(ids[0]),scope=g(ids[1]),j=g('export-json');
  return {scene:mode,name:g('name').textContent,nativeName:studio.selected_name(),tree:JSON.parse(studio.scene_tree_json()),picked:g('picked').textContent,clips:JSON.parse(studio.clips_json()),
   history:{undo:studio.can_undo(),redo:studio.can_redo()},camera:{yaw,pitch,zoom,t,playing},engine:g('engine').value,backend:g('backend').textContent,
   address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   selectedTab:document.querySelector('.tabs button[aria-selected=true]').id,skipCount:document.querySelectorAll('#studio-skip-viewport').length,
   jsonControl:{count:document.querySelectorAll('#export-json').length,tag:j.tagName,ariaLabel:j.getAttribute('aria-label'),describedBy:j.getAttribute('aria-describedby')},
   target:{counts:ids.map(id=>document.querySelectorAll('#'+id).length),tag:b?.tagName??null,text:b?.textContent.trim()??null,label:b?.getAttribute('aria-label')??null,describedBy:b?.getAttribute('aria-describedby')??null,disabled:b?.disabled??null,ariaDisabled:b?.getAttribute('aria-disabled')??null,scope:scope?.textContent.trim()??null,scopeVisible:!!scope?.getClientRects().length},
   notice:{text:g('notice').textContent.trim(),hidden:g('notice').hidden},serial:Number(g('cpu').dataset.renderSerial),sceneSerial:Number(g('cpu').dataset.renderedScene)};
 },IDS);return {...x,active:await focus(p)};
}
async function pixels(p,dir,name){
 const r=await p.evaluate(()=>{const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:btoa(raw)}});
 const x=Buffer.from(r.raw,'base64');assert.equal(x.length,r.w*r.h*4);assert(x.some((n,i)=>n!==x[i%4]));fs.writeFileSync(path.join(dir,name),x,{flag:'wx'});delete r.raw;return {...r,file:name,...pair(x)};
}
const raw=(dir,x)=>REG(path.join(dir,x.file));
function stateCore(s){return Object.fromEntries(['scene','name','nativeName','tree','picked','clips','history','camera','engine','backend','address','selectedTab','skipCount','jsonControl','serial','sceneSerial'].map(k=>[k,s[k]]))}
function exactState(a,b,{png=false}={}){const expected=stateCore(a);if(png){assert(Number.isSafeInteger(a.serial)&&b.serial===a.serial+1);expected.serial+=1;}assert.deepEqual(expected,stateCore(b));assert(!a.camera.playing&&a.backend==='CPU · Rust/WASM')}
function target(s,desired,supported){
 const a=s.target;
 if(!desired){assert.deepEqual(a,{counts:[0,0],tag:null,text:null,label:null,describedBy:null,disabled:null,ariaDisabled:null,scope:null,scopeVisible:false});return}
 assert.deepEqual(a.counts,[1,1]);assert.deepEqual([a.tag,a.text,a.label,a.describedBy,a.disabled,a.ariaDisabled,a.scope],['BUTTON','GLB','Download visible static GLB',IDS[1],false,String(!supported),SCOPE_TEXT]);
 if(s.selectedTab==='tab-scenes')assert(a.scopeVisible);
}
async function toHeader(p,id){
 let a=await focus(p);if(a.id!==id)await tabTo(p,id,!((a.id==='export-json'&&id==='shot')||(a.id==='open'&&id==='export-json')));else if(!a.focusVisible){await p.keyboard.press('Tab');await p.keyboard.press('Shift+Tab');}
 a=await focus(p);assert(a.id===id&&a.focusVisible&&a.documentHasFocus);
}
async function press(p,view,locator,key){if(view==='mobile')await locator.tap();else await p.keyboard.press(key)}
async function open(p,view,name,bytes){
 const prior=Number(await p.locator('#cpu').getAttribute('data-render-serial')),chooser=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 await (await chooser).setFiles({name,mimeType:'model/gltf-binary',buffer:bytes});await waitFrame(p,10,prior);await tick(p);
}
async function switchBuiltin(p,view,scene){const prior=Number(await p.locator('#cpu').getAttribute('data-render-serial'));if(view==='mobile')await p.locator('#choices button').nth(scene).tap();else await p.locator('#choices button').nth(scene).click();await waitFrame(p,scene,prior);await tick(p)}
async function targetAttempt(p,dir,view,kind,supported,desired,run,counter){
 if(desired)await toHeader(p,CONTROL);
 const before=await state(p);target(before,desired,supported);const stem=[view,kind,run].join('-'),beforePixels=await pixels(p,dir,stem+'-before.rgba'),n=counter.count;
 let downloaded=null,activation='absent';
 if(desired){
  const key=run===1?'Enter':'Space';activation=view==='mobile'?'touch':key;
  if(supported){
   const pending=p.waitForEvent('download');await press(p,view,p.locator('#'+CONTROL),key);const x=await pending,file=stem+'.glb';
   assert.equal(x.suggestedFilename(),'Tria-Studio-local-asset.glb');await x.saveAs(path.join(dir,file));assert.equal(await x.failure(),null);
   const bytes=REG(path.join(dir,file));assert.equal(bytes.subarray(0,4).toString(),'glTF');downloaded={file,filename:x.suggestedFilename(),...pair(bytes)};
  }else{if(view==='mobile'){const q=await p.locator('#'+CONTROL).boundingBox();assert(q);await p.touchscreen.tap(q.x+q.width/2,q.y+q.height/2);}else await p.keyboard.press(key);await p.waitForTimeout(250);}
 }
 await tick(p);const after=await state(p),afterPixels=await pixels(p,dir,stem+'-after.rgba');
 exactState(before,after);target(after,desired,supported);assert.deepEqual(raw(dir,beforePixels),raw(dir,afterPixels));assert.equal(counter.count-n,desired&&supported?1:0);
 if(desired)assert(after.active.id===CONTROL&&after.active.documentHasFocus);
 return {kind,supported,run,activation,before,after,beforePixels,afterPixels,downloaded,delta:counter.count-n};
}
async function existingJson(p,dir,view,counter){
 await toHeader(p,'export-json');const before=await state(p),legacy=Buffer.from(await p.evaluate(()=>studio.export_scene_json()),'utf8');
 const n=counter.count,pending=p.waitForEvent('download');await press(p,view,p.locator('#export-json'),'Enter');const x=await pending,file=view+'-healthy.json';
 assert.equal(x.suggestedFilename(),'Tria-Studio-local-asset.json');await x.saveAs(path.join(dir,file));assert.equal(await x.failure(),null);assert.deepEqual(REG(path.join(dir,file)),legacy);assert.equal(counter.count,n+1);
 const after=await state(p);exactState(before,after);return {file,...pair(legacy),filename:x.suggestedFilename(),before,after,delta:1};
}
async function existingPng(p,dir,view,counter){
 await toHeader(p,'shot');const before=await state(p),n=counter.count,pending=p.waitForEvent('download');await press(p,view,p.locator('#shot'),'Enter');const x=await pending,file=view+'-healthy.png';
 assert.equal(x.suggestedFilename(),'Tria-Studio-local-asset.png');await x.saveAs(path.join(dir,file));assert.equal(await x.failure(),null);const bytes=REG(path.join(dir,file));assert.equal(bytes.toString('hex',0,8),'89504e470d0a1a0a');assert.equal(counter.count,n+1);
 const after=await state(p);exactState(before,after,{png:true});return {file,...pair(bytes),filename:x.suggestedFilename(),before,after,delta:1,dimensions:[bytes.readUInt32BE(16),bytes.readUInt32BE(20)]};
}
function meshNames(s){return s.tree.filter(n=>n.name===LEFT||n.name===RIGHT).map(n=>n.name)}
async function lane(browser,origin,dir,v,signals,fixture,animated){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});await waitFrame(p,0);await tick(p);
  const cold=await state(p);assert(cold.active.tag==='BODY'&&!cold.camera.playing);
  const desired=cold.target.counts.every(n=>n===1);assert(desired||cold.target.counts.every(n=>n===0));target(cold,desired,false);
  await p.keyboard.press('Tab');const first=await focus(p);assert(first.id===SKIP&&first.focusVisible);
  await p.keyboard.press(view==='desktop'?'Enter':'Space');const viewport=await focus(p);assert.equal(viewport.id,'viewport');
  const denied=[];
  denied.push(await targetAttempt(p,dir,view,'gallery',false,desired,1,counter));
  await switchBuiltin(p,view,7);denied.push(await targetAttempt(p,dir,view,'shader',false,desired,2,counter));
  await open(p,view,'r74-animated-ribbon.glb',animated);assert((await state(p)).clips.length>0);denied.push(await targetAttempt(p,dir,view,'animated',false,desired,1,counter));
  await open(p,view,'r74-static-pair.glb',fixture);
  const local=await state(p);assert.deepEqual(meshNames(local),[LEFT,RIGHT]);assert.deepEqual(local.clips,[]);target(local,desired,true);
  const json=await existingJson(p,dir,view,counter),png=await existingPng(p,dir,view,counter);
  // Select RIGHT via the real hierarchy so full export preserves selection.
  if(view==='mobile')await p.locator('#tab-tree').tap();else await p.locator('#tab-tree').click();assert.equal((await state(p)).selectedTab,'tab-tree');
  const row=p.locator('#tree > [role=treeitem]').filter({hasText:RIGHT});assert.equal(await row.count(),1);
  let prior=(await state(p)).serial;if(view==='mobile')await row.tap();else await row.click();await waitFrame(p,10,prior);await tick(p);
  const selected=await state(p);assert.equal(selected.nativeName,RIGHT);
  const exports=[];
  for(const kind of ['full','hidden','restored']){
   if(kind==='hidden'){
    prior=(await state(p)).serial;
    if(view==='mobile')await p.locator('#hide-selected').tap();else await p.locator('#hide-selected').click();
    await waitFrame(p,10,prior);await tick(p);const s=await state(p);assert.deepEqual(meshNames(s),[LEFT]);assert(s.history.undo&&!s.history.redo&&!s.nativeName);
   }else if(kind==='restored'){
    prior=(await state(p)).serial;
    if(view==='mobile')await p.locator('#undo-edit').tap();else await p.locator('#undo-edit').click();
    await waitFrame(p,10,prior);await tick(p);const s=await state(p);assert.deepEqual(meshNames(s),[LEFT,RIGHT]);assert(!s.history.undo&&s.history.redo&&!s.nativeName);
   }
   for(const run of [1,2])exports.push(await targetAttempt(p,dir,view,kind,true,desired,run,counter));
  }
  const restored=exports.find(x=>x.kind==='restored'&&x.run===2),full=exports.find(x=>x.kind==='full'&&x.run===1);
  await open(p,view,desired?'r74-reopen-export.glb':'r74-reopen-original.glb',desired?REG(path.join(dir,full.downloaded.file)):fixture);
  const reopened=await state(p);assert.deepEqual(meshNames(reopened),[LEFT,RIGHT]);assert(!reopened.nativeName&&!reopened.history.undo&&!reopened.history.redo);
  const reopenedPixels=await pixels(p,dir,view+'-reopened.rgba');assert.deepEqual(raw(dir,reopenedPixels),raw(dir,restored.afterPixels));
  assert.equal(counter.count,desired?8:2);
  return {view,w,h,desired,cold,first,viewport,denied,local,json,png,selected,exports,reopened,reopenedPixels,reopenedFrom:desired?'actual-native-download':'original-fixture',downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJS(browser,origin,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});return await p.evaluate(({view,w,h,ids})=>({view,w,h,counts:ids.map(id=>document.querySelectorAll('#'+id).length),scope:document.getElementById(ids[1])?.textContent.trim()??null,ariaDisabled:document.getElementById(ids[0])?.getAttribute('aria-disabled')??null,skipHidden:document.getElementById('studio-skip-viewport').hidden,noscript:document.querySelector('.no-script').textContent.trim()}),{view,w,h,ids:IDS})}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,oracleDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(oracleDir,'oracle.json')),fixture=REG(path.join(oracleDir,'r74-static-pair.glb')),animated=REG(path.join(B,'crates/tria-assets/fixtures/ribbon.glb')),nr=JSON.parse(oracle);
 assert.equal(nr.schema,'tria-r74-native-static-glb-oracle-v1');assert.equal(nr.fixtureBytes,fixture.length);assert(nr.animatedControl&&nr.shaderControl);
 const pw=require(require.resolve('playwright',{paths:[T,__dirname]})),playwright=require(require.resolve('playwright/package.json',{paths:[T,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end()}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
 try{browser=await pw.chromium.launch({headless:true});const lanes=[],noJs=[];for(const v of VIEWS)lanes.push(await lane(browser,origin,dir,v,signals,fixture,animated));for(const v of VIEWS)noJs.push(await noJS(browser,origin,v,signals));
 const desired=lanes.every(x=>x.desired);assert(desired||lanes.every(x=>!x.desired),'mixed static GLB UI');
 process.stdout.write(JSON.stringify({schema:'tria-r74-studio-static-glb-v1',scope:SCOPE,source,oracle:pair(oracle),fixture:pair(fixture),animated:pair(animated),playwright,browser:browser.version(),lanes,noJs,signals,targetPassed:desired},null,2)+'\n');process.exitCode=desired?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R74_STATIC_GLB_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
