// R73 test-only: genuine SceneDocument export scope and native omitted features; no product mutation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual standalone CPU Studio canonical SceneDocument JSON export and native omission discoverability; not a project save or screen-reader claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r73_scene_json_export_tests.rs','scripts/r73-studio-json-export/json-export-browser.cjs','scripts/r73-studio-json-export/verify-json-export.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=n.startsWith('apps/')&&!n.endsWith('r73_scene_json_export_tests.rs')?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r73-studio-build-origin-v1');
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

const TARGET_IDS=['scene-json-export-scope','scene-json-export-details','scene-json-export-details-toggle','scene-json-export-omissions'];
const SCOPES=[['gallery',0,'gltf-pbr-gallery'],['ribbon',4,'gpu-skin-morph-ik'],['shader',7,'live-shader-graph'],['static',10,'local-asset']];
async function state(p){
 const x=await p.evaluate(ids=>{
  const g=id=>document.getElementById(id),b=g('export-json'),scope=g(ids[0]),details=g(ids[1]),list=g(ids[3]);
  return {scene:mode,name:g('name').textContent,nativeName:studio.selected_name(),tree:JSON.parse(studio.scene_tree_json()),picked:g('picked').textContent,
   history:{undo:studio.can_undo(),redo:studio.can_redo()},camera:{yaw,pitch,zoom,t,playing},engine:g('engine').value,backend:g('backend').textContent,
   address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   selectedTab:document.querySelector('.tabs button[aria-selected=true]').id,skipCount:document.querySelectorAll('#studio-skip-viewport').length,
   control:{count:document.querySelectorAll('#export-json').length,text:b.textContent.trim(),title:b.title,ariaLabel:b.getAttribute('aria-label'),describedBy:b.getAttribute('aria-describedby'),tag:b.tagName},
   target:{counts:ids.map(id=>document.querySelectorAll('#'+id).length),scope:scope?.textContent.trim()??null,detailsHidden:details?.hidden??null,detailsOpen:details?.open??null,detailsVisible:!!details?.getClientRects().length,detailsText:details?.textContent.trim()??null,rows:list?[...list.children].map(e=>({code:e.dataset.code??null,path:e.dataset.path??null,message:e.dataset.message??null,text:e.textContent.trim()})):[]},
   notice:{text:g('notice').textContent.trim(),hidden:g('notice').hidden},serial:Number(g('cpu').dataset.renderSerial),sceneSerial:Number(g('cpu').dataset.renderedScene)};
 },TARGET_IDS);return {...x,active:await focus(p)};
}
async function pixels(p,dir,name){
 const r=await p.evaluate(()=>{const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:btoa(raw)}});
 const x=Buffer.from(r.raw,'base64');assert.equal(x.length,r.w*r.h*4);fs.writeFileSync(path.join(dir,name),x,{flag:'wx'});delete r.raw;return {...r,file:name,...pair(x)};
}
async function oneExport(p,dir,view,name,slug,run,counter){
 // Compare full downloaded bytes to the direct existing native method;
 // use browser Tab traversal and actual keyboard/touch, never DOM .click.
 const active=await focus(p);if(active.id!=='export-json')await tabTo(p,'export-json',true);else if(!active.focusVisible){await p.keyboard.press('Tab');await p.keyboard.press('Shift+Tab');}
 const before=await state(p);assert(!before.camera.playing&&before.active.id==='export-json'&&before.active.documentHasFocus&&before.active.focusVisible);
 const legacy=Buffer.from(await p.evaluate(()=>studio.export_scene_json()),'utf8');
 assert(legacy.length>0);const stem=[view,name,run].join('-'),directFile=stem+'-legacy.json';fs.writeFileSync(path.join(dir,directFile),legacy,{flag:'wx'});
 const beforePixels=await pixels(p,dir,stem+'-before.rgba');
 const prev=counter.count,dl=p.waitForEvent('download');if(view==='desktop')await p.keyboard.press(run===1?'Enter':'Space');else await p.locator('#export-json').tap();
 const download=await dl,filename=download.suggestedFilename(),file=stem+'-download.json';assert.equal(filename,'Tria-Studio-'+slug+'.json');
 await download.saveAs(path.join(dir,file));assert.equal(await download.failure(),null);
 const bytes=fs.readFileSync(path.join(dir,file));assert.deepEqual(bytes,legacy);
 const parsed=JSON.parse(bytes);assert.equal(parsed.version,'1.0.0');assert(Array.isArray(parsed.nodes)&&parsed.nodes.length>0);
 const after=await state(p);assert(after.active.id==='export-json'&&after.active.documentHasFocus);await tick(p);
 const afterPixels=await pixels(p,dir,stem+'-after.rgba');
 assert.deepEqual(fs.readFileSync(path.join(dir,afterPixels.file)),fs.readFileSync(path.join(dir,beforePixels.file)));
 assert.equal(counter.count,prev+1);return {run,filename,directFile,file,document:pair(bytes),documentVersion:parsed.version,nodeCount:parsed.nodes.length,before,after,beforePixels,afterPixels,downloadDelta:counter.count-prev,activation:view==='desktop'?(run===1?'Enter':'Space'):'touch'};
}
async function reportDetail(p){
 let s=await state(p);if(s.target.counts.every(n=>n===0))return {absent:true};
 assert.deepEqual(s.target.counts,[1,1,1,1]);assert.equal(s.target.detailsHidden,false);assert(s.target.detailsVisible);
 await tabTo(p,TARGET_IDS[2]);const closed=await state(p);assert.equal(closed.target.detailsOpen,false);
 await p.keyboard.press('Enter');const open=await state(p);assert.equal(open.target.detailsOpen,true);
 await p.keyboard.press('Space');const restored=await state(p);assert.equal(restored.target.detailsOpen,false);
 return {absent:false,closed,open,restored};
}
async function lane(browser,origin,dir,v,signals,fixture){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});await waitFrame(p,0);await tick(p);
  const cold=await state(p);assert(cold.active.tag==='BODY'&&!cold.camera.playing);
  await p.keyboard.press('Tab');const first=await focus(p);assert(first.id===SKIP&&first.focusVisible);
  await p.keyboard.press(view==='desktop'?'Enter':'Space');const viewport=await focus(p);assert.equal(viewport.id,'viewport');
  const rows=[];
  for(const [name,scene,slug] of SCOPES){
   if(scene!==0){
    const serial=Number(await p.locator('#cpu').getAttribute('data-render-serial'));
    if(scene===10){
     const chooser=p.waitForEvent('filechooser');await (view==='mobile'?p.locator('#open').tap():p.locator('#open').click());
     await (await chooser).setFiles({name:'r73-static.glb',mimeType:'model/gltf-binary',buffer:fixture});
    }else await (view==='mobile'?p.locator('#choices button').nth(scene).tap():p.locator('#choices button').nth(scene).click());
    await waitFrame(p,scene,serial);await tick(p);
   }
   const pre=await state(p);assert.equal(pre.scene,scene);
   const exports=[];for(const run of [1,2])exports.push(await oneExport(p,dir,view,name,slug,run,counter));
   assert.equal(exports[0].document.sha256,exports[1].document.sha256);
   assert.deepEqual(fs.readFileSync(path.join(dir,exports[0].file)),fs.readFileSync(path.join(dir,exports[1].file)));
   const report=await reportDetail(p);rows.push({name,scene,slug,pre,exports,report});
  }
  // Existing PNG export remains healthy and is one separate user gesture.
  const active=await focus(p);if(active.id!=='shot')await tabTo(p,'shot',active.id!=='export-json');
  const shotBefore=await state(p),n=counter.count,dl=p.waitForEvent('download');await p.keyboard.press('Enter');const x=await dl,file=view+'-healthy.png';await x.saveAs(path.join(dir,file));assert.equal(await x.failure(),null);const png=fs.readFileSync(path.join(dir,file));assert.equal(png.toString('hex',0,8),'89504e470d0a1a0a');assert.equal(counter.count,n+1);
  const shotAfter=await state(p);return {view,w,h,cold,first,viewport,rows,healthyPng:{file,...pair(png),name:x.suggestedFilename(),dimensions:[png.readUInt32BE(16),png.readUInt32BE(20)],before:shotBefore,after:shotAfter},downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJS(browser,origin,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});return await p.evaluate(({view,w,h,ids})=>({view,w,h,counts:ids.map(id=>document.querySelectorAll('#'+id).length),scope:document.getElementById(ids[0])?.textContent.trim()??null,detailsHidden:document.getElementById(ids[1])?.hidden??null,skipHidden:document.getElementById('studio-skip-viewport').hidden,noscript:document.querySelector('.no-script').textContent.trim()}),{view,w,h,ids:TARGET_IDS})}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,oracleDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(oracleDir,'oracle.json')),fixture=REG(path.join(oracleDir,'r73-static.glb')),nr=JSON.parse(oracle);
 assert.equal(nr.schema,'tria-r73-native-export-omission-oracle-v1');assert.equal(nr.fixtureBytes,fixture.length);assert.deepEqual(nr.rows.map(x=>[x.name,x.mode]),SCOPES.map(x=>x.slice(0,2)));
 const pw=require(require.resolve('playwright',{paths:[T,__dirname]})),playwright=require(require.resolve('playwright/package.json',{paths:[T,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end()}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
 try{browser=await pw.chromium.launch({headless:true});const lanes=[],noJs=[];for(const v of VIEWS)lanes.push(await lane(browser,origin,dir,v,signals,fixture));for(const v of VIEWS)noJs.push(await noJS(browser,origin,v,signals));
 const rows=lanes.flatMap(x=>x.rows),old=rows.every(x=>x.report.absent),desired=rows.every(x=>!x.report.absent);assert(old||desired,'mixed export-scope UI');
 process.stdout.write(JSON.stringify({schema:'tria-r73-studio-json-export-v1',scope:SCOPE,source,oracle:pair(oracle),fixture:pair(fixture),playwright,browser:browser.version(),lanes,noJs,signals,targetPassed:desired},null,2)+'\n');process.exitCode=desired?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R73_JSON_EXPORT_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
