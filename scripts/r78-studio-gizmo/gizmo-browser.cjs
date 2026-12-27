// R78 test-only: actual Studio transform controls and native effective axes.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio transform gizmo controls and requested/effective axes; no GPU or drag mutation claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r78_gizmo_controls_tests.rs','scripts/r78-studio-gizmo/gizmo-browser.cjs','scripts/r78-studio-gizmo/verify-gizmo.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r78_gizmo_controls_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r78-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{window.__r78FileSelections=[];document.addEventListener('change',e=>{if(e.target.id==='file')window.__r78FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)});p.setDefaultTimeout(90000);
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

const NAME='R78RotatedTriangle',ASSET='r78-rotated.glb';
const CONTROL_IDS=['gizmo-mode','gizmo-space','gizmo-visible'];
async function state(p){
 const a=await p.evaluate(()=>{
  const g=id=>document.getElementById(id),group=g('gizmo-controls'),e=g('gizmo-effective'),m=g('gizmo-mode'),s=g('gizmo-space'),v=g('gizmo-visible');
  const options=x=>x?[...x.options].map(o=>[o.value,o.textContent]):[];
  const label=x=>x?(x.labels?.[0]?.textContent.trim()??x.getAttribute('aria-label')):null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,notice:g('notice').textContent,
   native:typeof studio.gizmo_state_json==='function'?JSON.parse(studio.gizmo_state_json()):null,
   controls:{group:!!group,groupRole:group?.getAttribute('role')??null,groupLabel:group?.getAttribute('aria-label')??null,ids:[!!m,!!s,!!v],mode:m?.value??null,requested:s?.value??null,pressed:v?.getAttribute('aria-pressed')??null,showDisabled:v?!!v.disabled||v.getAttribute('aria-disabled')==='true':null,showLabel:v?.textContent.trim()??null,modeLabel:label(m),spaceLabel:label(s),modeOptions:options(m),spaceOptions:options(s),effective:e?.textContent.trim()??null,effectiveRole:e?.getAttribute('role')??null}};
 });return {...a,active:await focus(p)};
}
function authoredRoot(s){
 assert.equal(s.tree.length,1);const n=s.tree[0];assert.equal(n.name,NAME);assert.equal(n.depth,0);assert.equal(n.visible,true);assert(Number.isSafeInteger(n.id)&&n.id>0);return n.id;
}
function stable(a,b,selection=true){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','undo','redo','staticExport','address'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','nativeName','picked'])assert.deepEqual(a[k],b[k],k);
}
async function capture(p,dir,stem){
 const s=await state(p),f=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:btoa(raw),doc:studio.export_scene_json()};
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,10);const b=Buffer.from(f.raw,'base64'),doc=Buffer.from(f.doc,'utf8');assert.equal(b.length,f.w*f.h*4);assert(b.some((x,i)=>x!==b[i%4]));
 const pixels={file:stem+'.rgba',w:f.w,h:f.h,serial:f.serial,...pair(b)},document={file:stem+'.json',...pair(doc)};
 for(const [r,v] of [[pixels,b],[document,doc]])fs.writeFileSync(path.join(dir,r.file),v,{flag:'wx'});
 return {state:s,pixels,document};
}
function equalRaw(a,b,dir){assert.deepEqual(REG(path.join(dir,a.pixels.file)),REG(path.join(dir,b.pixels.file)));assert.deepEqual(REG(path.join(dir,a.document.file)),REG(path.join(dir,b.document.file)))}
function distinctRaw(a,b,dir){assert.notDeepEqual(REG(path.join(dir,a.pixels.file)),REG(path.join(dir,b.pixels.file)))}
function desiredState(s,n,space,visible,target){
 const eff=n==='Scale'?'Local':space;
 assert.deepEqual(s.native,{mode:n,requestedSpace:space,effectiveSpace:eff,visible,hasTarget:target});
 const c=s.controls;assert(c.group&&c.groupRole==='group'&&c.groupLabel==='Transform gizmo'&&c.ids.every(Boolean));
 assert.equal(c.mode,String(['Translate','Rotate','Scale'].indexOf(n)));assert.equal(c.requested,String(['World','Local'].indexOf(space)));assert.equal(c.pressed,String(visible));
 assert.equal(c.showDisabled,!target);assert.equal(c.showLabel,visible?'Hide gizmo':'Show gizmo');
 assert.equal(c.modeLabel,'Transform mode');assert.equal(c.spaceLabel,'Requested axes');assert.deepEqual(c.modeOptions,[['0','Translate'],['1','Rotate'],['2','Scale']]);assert.deepEqual(c.spaceOptions,[['0','World'],['1','Local']]);
 assert.equal(c.effectiveRole,'status');assert(c.effective.includes('Effective axes: '+eff),c.effective);
 if(n==='Scale')assert(c.effective.includes('Scale always uses Local axes'),c.effective);
 if(!target)assert(/select a node/i.test(c.effective),c.effective);
}
function absent(s){const c=s.controls;assert.equal(s.native,null);assert.equal(c.group,false);assert.deepEqual(c.ids,[false,false,false]);assert.equal(c.effective,null)}
async function load(p,view,bytes){
 const before=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r78FileSelections.length);
 await chooser.setFiles({name:ASSET,mimeType:'model/gltf-binary',buffer:bytes});await p.waitForFunction(n=>window.__r78FileSelections.length===n+1,n);
 const selected=await p.evaluate(n=>window.__r78FileSelections[n],n);assert.deepEqual(selected,[{name:ASSET,bytes:bytes.length}]);
 await waitFrame(p,10,before.serial);await p.waitForFunction(()=>!busy);await tick(p);return selected;
}
async function goTab(p,id){
 // The native tabs implement roving keyboard activation. Navigate naturally to the current tab,
 // then use ArrowLeft/Right; never click a hidden panel or inject event handlers.
 const current=await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id),ids=['tab-scenes','tab-inspector','tab-tree'];
 const from=ids.indexOf(current),to=ids.indexOf(id);assert(from>=0&&to>=0);
 let f=await focus(p);if(f.id!==current)await tabTo(p,current,f.path.includes('aside')&&f.id!==SKIP);
 for(let i=from;i!==to;i+=from<to?1:-1)await p.keyboard.press(from<to?'ArrowRight':'ArrowLeft');
 assert.equal((await focus(p)).id,id);assert.equal((await state(p)).tab,id);
}
async function selectNode(p,view){
 await goTab(p,'tab-tree');await tabTo(p,'clear-pick');await p.keyboard.press('Tab');
 const before=await state(p),id=authoredRoot(before);assert.equal(before.active.nodeId,id);assert.equal(before.active.tag,'BUTTON');assert(before.active.focusVisible&&before.active.documentHasFocus);
 await p.keyboard.press(view==='desktop'?'Enter':'Space');await waitFrame(p,10,before.serial);await tick(p);const s=await state(p);
 assert.equal(s.nativeName,NAME);assert.equal(s.picked,NAME);assert.equal(authoredRoot(s),id);assert.equal(s.active.nodeId,id);assert(s.active.focusVisible&&s.active.documentHasFocus);
 return s.active;
}
async function toViewport(p){const f=await focus(p);if(f.id!=='viewport')await tabTo(p,'viewport',true);assert.equal((await focus(p)).id,'viewport')}
async function keyCapture(p,dir,view,stem,key){
 assert.equal((await focus(p)).id,'viewport');const b=await state(p);await p.keyboard.press(key);await waitFrame(p,10,b.serial);await tick(p);
 const a=await capture(p,dir,view+'-'+stem);assert.equal(a.state.active.id,'viewport');stable(b,a.state);return a;
}
function focusTarget(a,id){assert.equal(a.id,id);assert(a.focusVisible&&a.documentHasFocus);assert(a.rect.w>=44&&a.rect.h>=44&&a.rect.x>=-1&&a.rect.y>=-1&&a.rect.x+a.rect.w<=a.viewport[0]+1&&a.rect.y+a.rect.h<=a.viewport[1]+1,a)}
async function guiChange(p,dir,view,stem,id,key){
 const beforeFocus=await focus(p);if(beforeFocus.id!==id)await tabTo(p,id,beforeFocus.id==='gizmo-space'&&id==='gizmo-mode');
 const f=await focus(p);focusTarget(f,id);const b=await state(p);await p.keyboard.press(key);await waitFrame(p,10,b.serial);await tick(p);
 const a=await capture(p,dir,view+'-'+stem);focusTarget(a.state.active,id);stable(b,a.state);return a;
}
async function guiToggle(p,dir,view,stem){
 const q=p.locator('#gizmo-visible');await q.scrollIntoViewIfNeeded();const b=await state(p),r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);
 if(view==='mobile')await q.tap();else await q.click();await waitFrame(p,10,b.serial);await tick(p);
 const a=await capture(p,dir,view+'-'+stem);stable(b,a.state);return {capture:a,rect:r,activation:view==='mobile'?'touch':'pointer'};
}
async function lane(browser,origin,url,view,w,h,signals,glb,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals);let downloads=0;p.on('download',()=>downloads++);
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const file=await load(p,view,glb),initial=await capture(p,dir,view+'-initial');assert.equal(initial.state.nativeName,'');const firstId=authoredRoot(initial.state);
  const selection=await selectNode(p,view),hidden=await capture(p,dir,view+'-selected-hidden');assert.equal(selection.nodeId,firstId);
  const want=hidden.state.controls.group;assert.equal(typeof want,'boolean');if(want){desiredState(initial.state,'Translate','World',false,false);desiredState(hidden.state,'Translate','World',false,true)}else{absent(initial.state);absent(hidden.state)}
  await toViewport(p);const sw=await keyCapture(p,dir,view,'scale-world','s'),sl=await keyCapture(p,dir,view,'scale-local','x'),sw2=await keyCapture(p,dir,view,'scale-world-repeat','x');
  equalRaw(sw,sl,dir);equalRaw(sw,sw2,dir);distinctRaw(sw,hidden,dir);
  const tw=await keyCapture(p,dir,view,'translate-world','g'),tl=await keyCapture(p,dir,view,'translate-local','x'),rl=await keyCapture(p,dir,view,'rotate-local','e');
  distinctRaw(tw,tl,dir);distinctRaw(tw,hidden,dir);distinctRaw(tl,rl,dir);
  if(want){for(const [row,m,s] of [[sw,'Scale','World'],[sl,'Scale','Local'],[sw2,'Scale','World'],[tw,'Translate','World'],[tl,'Translate','Local'],[rl,'Rotate','Local']])desiredState(row.state,m,s,true,true);assert(/Scale.*Local/i.test(sw.state.notice));}
  else{for(const row of [sw,sl,sw2,tw,tl,rl])absent(row.state);assert.deepEqual([sw,sl,sw2,tw,tl,rl].map(x=>x.state.notice),['Gizmo: Scale (World)','Gizmo space: Local','Gizmo space: World','Gizmo: Translate (World)','Gizmo space: Local','Gizmo: Rotate (Local)'])}
  const gui=[];
  if(want){
   await goTab(p,'tab-inspector');
   const a=await guiChange(p,dir,view,'gui-translate-local','gizmo-mode','Home');desiredState(a.state,'Translate','Local',true,true);equalRaw(a,tl,dir);gui.push({name:'translate-local',capture:a});
   const b=await guiChange(p,dir,view,'gui-translate-world','gizmo-space','Home');desiredState(b.state,'Translate','World',true,true);equalRaw(b,tw,dir);gui.push({name:'translate-world',capture:b});
   const d=await guiChange(p,dir,view,'gui-scale-world','gizmo-mode','End');desiredState(d.state,'Scale','World',true,true);equalRaw(d,sw,dir);gui.push({name:'scale-world',capture:d});
   const e=await guiChange(p,dir,view,'gui-scale-local','gizmo-space','End');desiredState(e.state,'Scale','Local',true,true);equalRaw(e,sl,dir);gui.push({name:'scale-local',capture:e});
   const f=await guiToggle(p,dir,view,'gui-hide');desiredState(f.capture.state,'Scale','Local',false,true);equalRaw(f.capture,hidden,dir);gui.push({name:'hide',...f});
   const j=await guiToggle(p,dir,view,'gui-show');desiredState(j.capture.state,'Scale','Local',true,true);equalRaw(j.capture,sl,dir);gui.push({name:'show',...j});
  }else{await goTab(p,'tab-inspector');assert.equal(await p.getByRole('group',{name:'Transform gizmo',exact:true}).count(),0)}
  await goTab(p,'tab-tree');await tabTo(p,'clear-pick');const preClear=await state(p);await p.keyboard.press(view==='desktop'?'Enter':'Space');await waitFrame(p,10,preClear.serial);await tick(p);
  const clear=await capture(p,dir,view+'-no-target');assert.equal(clear.state.nativeName,'');equalRaw(clear,initial,dir);
  if(want)desiredState(clear.state,'Scale','Local',true,false);else absent(clear.state);
  const refiles=await load(p,view,glb),fresh=await capture(p,dir,view+'-fresh-initial');equalRaw(fresh,initial,dir);assert.equal(fresh.state.nativeName,'');const freshId=authoredRoot(fresh.state);assert(freshId>firstId,'fresh import reused process-local NodeId');
  if(want)desiredState(fresh.state,'Translate','World',false,false);else absent(fresh.state);
  const reselection=await selectNode(p,view),freshHidden=await capture(p,dir,view+'-fresh-selected-hidden');assert.equal(reselection.nodeId,freshId);equalRaw(freshHidden,hidden,dir);
  await toViewport(p);const ft=await keyCapture(p,dir,view,'fresh-translate','g');equalRaw(ft,tw,dir);
  if(want){desiredState(freshHidden.state,'Translate','World',false,true);desiredState(ft.state,'Translate','World',true,true);assert(/Translate.*World/i.test(ft.state.notice))}else{absent(ft.state);assert.equal(ft.state.notice,'Gizmo: Translate (Local)')}
  const retained=[hidden,sw,sl,sw2,tw,tl,rl,clear,...gui.map(x=>x.capture)];for(const q of retained){assert.equal(authoredRoot(q.state),firstId);stable(initial.state,q.state,false);assert.equal(q.document.sha256,initial.document.sha256)}
  for(const q of [fresh,freshHidden,ft]){assert.equal(authoredRoot(q.state),freshId);stable(initial.state,q.state,false);assert.equal(q.document.sha256,initial.document.sha256)}
  assert.equal(downloads,0);return {view,w,h,want,skip,file,selection,initial,hidden,sw,sl,sw2,tw,tl,rl,gui,clear,refiles,fresh,reselection,freshHidden,ft,downloads};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const controls=[];for(const id of CONTROL_IDS){const q=p.locator('#'+id);const count=await q.count();assert(count<=1);controls.push({id,count,visible:count?await q.isVisible():false,enabled:count?await q.isEnabled():false})}return {view,w,h,groupCount:await p.locator('#gizmo-controls').count(),controls,skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r78-studio-gizmo-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
