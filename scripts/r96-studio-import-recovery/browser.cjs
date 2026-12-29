// R96 test-only: persistent local import error recovery, real chooser/cancel/retry and old healthy atomic paths.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual persistent local import problem with real retry/cancel/dismiss and unchanged selected scene, history, raw CPU pixels and GLB';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','apps/studio/src/r75_local_gltf_pair_tests.rs','scripts/r96-studio-import-recovery/browser.cjs','scripts/r96-studio-import-recovery/verify-recovery.py','scripts/r96-studio-import-recovery/fixtures.json'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('crates/')||n.startsWith('apps/')&&!n.endsWith('r75_local_gltf_pair_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r96-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{
  window.__r96FileSelections=[];window.__r96Clicks=[];window.__r96Pointers=[];window.__r96Input=[];
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r96Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null,activeId:document.activeElement?.id??null})}},true);
  document.addEventListener('input',e=>{if(e.target instanceof HTMLInputElement&&e.target.id)window.__r96Input.push({id:e.target.id,trusted:e.isTrusted,value:e.target.value})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r96FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r96Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
 });p.setDefaultTimeout(90000);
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
 document.getElementById('backend').textContent==='CPU · Rust/WASM'&&!dirty&&!busy,{scene,previous})}

const REGION='local-import-problem',MESSAGE='local-import-problem-message',RETRY='retry-local-import',DISMISS='dismiss-local-import';
const GROUP_IDS=[REGION,MESSAGE,RETRY,DISMISS],LABEL='Last local asset import problem';
const ACCEPT=['.bin','.exr','.glb','.gltf','.hdr','.obj','.otf','.ply','.ttf'];
const LEFT='R75PairRed',RIGHT='R75PairBlue',BIN='R75Geometry.bin',GLB='r75-embedded.glb',EXT='r75-paired.gltf';
const ERRORS={missing:'Could not load asset: Choose the .gltf and its named .bin companion "R75Geometry.bin" together.',wrong:'Could not load asset: Choose the named .bin companion "R75Geometry.bin", not "wrong.bin".',short:'Could not load asset: Companion R75Geometry.bin: invalid asset: short external buffer'};
const ROWS=['local','selected','edited','anchor','missing','timeout','other-tab','export','cancel','wrong','paired','short','short-timeout','dismissed','final'];
async function state(p){const a=await p.evaluate(ids=>{
 const g=id=>document.getElementById(id),[group,message,retry,dismiss]=ids.map(g);
 const button=b=>b?{tag:b.tagName,type:b.type,text:b.textContent.trim(),disabled:b.disabled,tabIndex:b.tabIndex,ariaDisabled:b.getAttribute('aria-disabled'),describedBy:b.getAttribute('aria-describedby'),visible:!!b.getClientRects().length}:null;
 return {scene:mode,name:g('name').textContent,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),physical:[g('cpu').width,g('cpu').height],
 tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
 branch:JSON.parse(studio.selected_branch_export_state_json()),translation:JSON.parse(studio.selected_local_translation_json()),restoreNative:JSON.parse(studio.selected_imported_transform_json()),gizmo:JSON.parse(studio.gizmo_state_json()),
 direct:JSON.parse(studio.frame_selection_state_json()),groupFrame:JSON.parse(studio.frame_group_selection_state_json()),address:{path:location.pathname,search:location.search,hash:location.hash,length:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
 settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,timeval:g('timeval').textContent},tab:document.querySelector('.tabs [aria-selected=true]').id,
 hierarchy:[...document.querySelectorAll('#tree>[role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),hidden:x.hidden,expanded:x.getAttribute('aria-expanded'),level:x.getAttribute('aria-level'),tabIndex:x.tabIndex})),
 notice:{text:g('notice').textContent.trim(),hidden:g('notice').hidden,role:g('notice').getAttribute('role')},openDescribedBy:g('open').getAttribute('aria-describedby'),scope:g('local-pair-import-scope').textContent.trim(),
 target:{counts:ids.map(id=>document.querySelectorAll('#'+id).length),group:group?{hidden:group.hidden,visible:!!group.getClientRects().length,role:group.getAttribute('role'),label:group.getAttribute('aria-label'),live:group.getAttribute('aria-live'),liveDescendants:group.querySelectorAll('[aria-live], [role=status], [role=alert]').length}:null,
 message:message?{text:message.textContent.trim(),role:message.getAttribute('role'),live:message.getAttribute('aria-live')}:null,retry:button(retry),dismiss:button(dismiss)}};
 },GROUP_IDS);return {...a,active:await focus(p)}}
function problem(s,want,message=null){assert.equal(s.notice.role,'status');assert.equal(s.openDescribedBy,'local-pair-import-scope');assert.equal(s.scope,'Open one supported local asset, or a .gltf and its single named .bin companion together. Files stay local. URLs, folders and other sidecars are not supported.');const q=s.target;
 if(!want){assert.deepEqual(q,{counts:[0,0,0,0],group:null,message:null,retry:null,dismiss:null});return}
 const visible=message!==null;assert.deepEqual(q.counts,[1,1,1,1]);assert.deepEqual(q.group,{hidden:!visible,visible,role:'region',label:LABEL,live:null,liveDescendants:0});assert.equal(q.message.text,message??'');assert.equal(q.message.role,null);assert.equal(q.message.live,null);
 for(const [b,label]of [[q.retry,'Choose files again'],[q.dismiss,'Dismiss']]){assert(b&&b.tag==='BUTTON'&&b.type==='button'&&b.text===label&&b.disabled===(!visible||s.busy)&&b.tabIndex===(visible&&!s.busy?0:-1)&&b.ariaDisabled===String(!visible||s.busy)&&b.describedBy?.split(/\s+/).includes(MESSAGE)&&b.visible===visible)}
 if(!visible)assert(![RETRY,DISMISS].includes(s.active.id));
}
function stable(a,b,{selection=true}={}){for(const k of ['scene','name','t','yaw','pitch','zoom','playing','busy','dragging','backend','engine','physical','staticExport','address','settings','direct','groupFrame'])assert.deepEqual(a[k],b[k],k);
 for(const k of ['undo','redo','tree','parents','nativeName','picked','branch','translation','restoreNative','gizmo'])if(selection)assert.deepEqual(a[k],b[k],k);
 if(selection)assert.deepEqual(a.hierarchy.map(({tabIndex,...x})=>x),b.hierarchy.map(({tabIndex,...x})=>x));
 assert(!b.busy&&!b.playing&&!b.dragging&&b.backend==='CPU · Rust/WASM')}
async function capture(p,dir,stem){await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
 const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data,enc=v=>{let raw='';for(let i=0;i<v.length;i+=16384)raw+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(raw)};
 const branch=JSON.parse(studio.selected_branch_export_state_json()).nodeId;
 return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:enc(b),doc:studio.export_scene_json(),tree:JSON.stringify({tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json())}),glb:studio.can_export_static_glb()?enc(studio.export_static_glb()):null,branch:branch===null?null:enc(studio.export_selected_static_branch_glb(Number(branch)))}
 });assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);const raw=Buffer.from(f.raw,'base64');assert.equal(raw.length,f.w*f.h*4);assert(raw.some((x,i)=>x!==raw[i%4]));
 const files={};for(const [key,ext,b]of [['pixels','rgba',raw],['document','json',Buffer.from(f.doc)],['hierarchy','tree.json',Buffer.from(f.tree)],['asset','glb',f.glb===null?null:Buffer.from(f.glb,'base64')],['branch','branch.glb',f.branch===null?null:Buffer.from(f.branch,'base64')]]){if(b===null){files[key]=null;continue}const file=stem+'.'+ext;fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});files[key]={file,...pair(b),...(key==='pixels'?{w:f.w,h:f.h,serial:f.serial}:{})}}
 assert.deepEqual(JSON.parse(f.tree),{tree:s.tree,parents:s.parents});return {state:s,...files}}
const bytes=(r,d,k)=>r[k]===null?null:REG(path.join(d,r[k].file));
function rawEqual(a,b,d,keys=['pixels','document','hierarchy','asset','branch']){for(const k of keys)assert.deepEqual(bytes(a,d,k),bytes(b,d,k),k)}
function unchanged(a,b,d){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,d)}
function twin(s,glb){assert.equal(s.scene,10);assert.equal(s.staticExport,glb);assert.deepEqual(s.tree.map(({id,...v})=>v),[{name:LEFT,depth:0,visible:true,selected:false},{name:RIGHT,depth:0,visible:true,selected:false}]);const ids=s.tree.map(n=>n.id);assert(ids.every((n,i)=>Number.isSafeInteger(n)&&n>0&&(!i||n>ids[i-1])));assert.deepEqual(s.parents,ids.map(n=>({nodeId:String(n),parentId:null})));assert(!s.nativeName&&!s.undo&&!s.redo&&s.picked==='—'&&s.branch.nodeId===null);return ids}
async function goTab(p,id,view){const current=await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id),ids=['tab-scenes','tab-inspector','tab-tree'];if(view==='mobile'){await p.locator('#'+id).tap();assert.equal((await state(p)).tab,id);return}const from=ids.indexOf(current),to=ids.indexOf(id);assert(from>=0&&to>=0);let f=await focus(p);if(f.id!==current)await tabTo(p,current,f.path.includes('aside')&&f.id!==SKIP);for(let i=from;i!==to;i+=from<to?1:-1)await p.keyboard.press(from<to?'ArrowRight':'ArrowLeft');assert.equal((await focus(p)).id,id);assert.equal((await state(p)).tab,id)}
async function hit(p,id){return p.evaluate(id=>{const b=document.getElementById(id),r=b.getBoundingClientRect(),v={x:r.x,y:r.y,w:r.width,h:r.height};return {rect:v,viewport:[innerWidth,innerHeight],scrollWidth:document.documentElement.scrollWidth,centerHit:document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button')?.id===id}},id)}
async function prepareButton(p,view,id,newControl=false){const q=p.locator('#'+id);await q.scrollIntoViewIfNeeded();
 if(view==='desktop'){const f=await focus(p);if(f.id!==id)await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const a=await focus(p);assert(a.id===id&&a.focusVisible&&a.documentHasFocus&&a.outlineStyle!=='none'&&a.outlineWidth>=2)}
 const geo=await hit(p,id),r=geo.rect;assert(r.w>=44&&r.h>=(newControl||view==='mobile'?44:38)&&r.x>=-1&&r.y>=-1&&r.x+r.w<=geo.viewport[0]+1&&r.y+r.h<=geo.viewport[1]+1&&geo.scrollWidth<=geo.viewport[0]+1&&geo.centerHit);return {...geo,focus:await focus(p)}}
async function press(p,view,id,newControl=false){const geo=await prepareButton(p,view,id,newControl),n=await p.evaluate(()=>window.__r96Clicks.length);if(view==='mobile')await p.locator('#'+id).tap();else await p.keyboard.press('Enter');const es=await p.evaluate(n=>window.__r96Clicks.slice(n),n);assert.equal(es.length,1);assert(es[0].id===id&&es[0].trusted&&((es[0].detail===0)===(view==='desktop')));return {id,activation:view==='desktop'?'keyboard':'touch',event:es[0],...geo}}
function noFocusSteal(a,s){const id=a.beforeFilesFocus.id;assert(s.active.documentHasFocus&&s.active.id!=='file');if(id==='open'||id===RETRY)assert.equal(s.active.id,id)}
function payload(name,b){return {name,mimeType:name.endsWith('.gltf')?'model/gltf+json':name.endsWith('.glb')?'model/gltf-binary':'application/octet-stream',buffer:b}}
async function choose(p,view,id,files,counter){const n=counter.choosers,changes=await p.evaluate(()=>window.__r96FileSelections.length),pending=p.waitForEvent('filechooser');const action=await press(p,view,id,id===RETRY),fc=await pending;
 const input=await p.evaluate(()=>{const e=document.getElementById('file');return {accept:e.accept.split(',').sort(),multiple:e.multiple}});assert.deepEqual(input,{accept:ACCEPT,multiple:true});assert(fc.isMultiple());assert.equal(counter.choosers,n+1);const beforeFilesFocus=await focus(p);
 await fc.setFiles(files);if(files.length){await p.waitForFunction(n=>window.__r96FileSelections.length===n+1,changes);const selection=await p.evaluate(n=>window.__r96FileSelections[n],changes);assert.deepEqual(selection,files.map(f=>({name:f.name,bytes:f.buffer.length})))}
 else {await tick(p);const after=await p.evaluate(n=>window.__r96FileSelections.slice(n),changes);assert(after.every(x=>Array.isArray(x)&&x.length===0))}
 return {action,input,selected:files.map(f=>({name:f.name,bytes:f.buffer.length})),beforeFilesFocus,chooserDelta:1}}
async function success(p,view,id,files,counter,prior,name){const c=await choose(p,view,id,files,counter);await p.waitForFunction(({prior,name})=>!busy&&mode===10&&document.getElementById('name').textContent===name&&Number(document.getElementById('cpu').dataset.renderSerial)>prior,{prior,name});await waitFrame(p,10,prior);await tick(p);return c}
async function deny(p,view,id,files,counter,kind){const c=await choose(p,view,id,files,counter);await p.waitForFunction(x=>!busy&&!document.getElementById('notice').hidden&&document.getElementById('notice').textContent===x,ERRORS[kind]);await tick(p);return c}
async function selectLeft(p,view){await goTab(p,'tab-tree',view);const before=await state(p),id=before.tree[0].id;if(view==='mobile')await p.locator('#tree>[role=treeitem][data-node-id="'+id+'"]').tap();else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');assert.equal((await focus(p)).nodeId,id);await p.keyboard.press('Enter')}await waitFrame(p,10,before.serial);await tick(p);return id}
async function translation(p,view){await goTab(p,'tab-inspector',view);const id='local-position-x',q=p.locator('#'+id);await q.scrollIntoViewIfNeeded();if(view==='mobile')await q.tap();else await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const n=await p.evaluate(()=>window.__r96Input.length),b=await state(p);await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');await p.keyboard.type('-0.25');assert.equal(await q.inputValue(),'-0.25');await tick(p);assert.equal((await state(p)).serial,b.serial);const events=await p.evaluate(n=>window.__r96Input.slice(n),n);assert(events.length&&events.every(x=>x.id===id&&x.trusted)&&events.at(-1).value==='-0.25');const action=await press(p,view,'apply-local-translation',true);await waitFrame(p,10,b.serial);return {id,events,action}}
async function lane(browser,origin,url,view,w,h,signals,fixtures,dir){const {p,c}=await context(browser,origin,view,w,h,signals),counter={choosers:0,downloads:0};p.on('filechooser',()=>counter.choosers++);p.on('download',()=>counter.downloads++);const caps={},actions={};const put=async name=>{const a=await capture(p,dir,view+'-'+name);assert(!(name in caps));caps[name]=a;return a};
 try{await p.goto(url,{waitUntil:'load'});await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');const cold=await state(p),want=cold.target.counts[0]===1;problem(cold,want);
 const glb=payload(GLB,fixtures[GLB]),ext=payload(EXT,fixtures[EXT]),bin=payload(BIN,fixtures[BIN]);
 actions.local=await success(p,view,'open',[glb],counter,cold.serial,GLB);const local=await put('local'),ids=twin(local.state,true);problem(local.state,want);
 assert.equal(await selectLeft(p,view),ids[0]);const selected=await put('selected');assert.deepEqual(selected.state.translation,{nodeId:String(ids[0]),translation:[-.625,0,0]});assert(selected.state.branch.nodeId===String(ids[0])&&!selected.state.undo&&!selected.state.redo);
 actions.translate=await translation(p,view);const edited=await put('edited');assert.deepEqual(edited.state.translation,{nodeId:String(ids[0]),translation:[-.25,0,0]});assert(edited.state.undo&&!edited.state.redo);
 await goTab(p,'tab-tree',view);actions.undo=await press(p,view,'undo-edit',true);await waitFrame(p,10,edited.state.serial);const anchor=await put('anchor');assert(!anchor.state.undo&&anchor.state.redo&&anchor.state.nativeName===LEFT);rawEqual(selected,anchor,dir);
 actions.missing=await deny(p,view,'open',[ext],counter,'missing');const missing=await put('missing');unchanged(anchor,missing,dir);problem(missing.state,want,ERRORS.missing);noFocusSteal(actions.missing,missing.state);assert(!missing.state.notice.hidden&&missing.state.notice.text===ERRORS.missing);
 await p.waitForFunction(()=>document.getElementById('notice').hidden);const timeout=await put('timeout');unchanged(anchor,timeout,dir);problem(timeout.state,want,ERRORS.missing);assert(timeout.state.notice.hidden&&timeout.state.notice.text===ERRORS.missing);
 await goTab(p,'tab-inspector',view);const other=await put('other-tab');unchanged(anchor,other,dir);problem(other.state,want,ERRORS.missing);assert.equal(other.state.tab,'tab-inspector');assert(other.state.notice.hidden);
 const pending=p.waitForEvent('download'),beforeDownload=counter.downloads;actions.export=await press(p,view,'export-glb');const dl=await pending;assert.equal(await dl.failure(),null);assert.equal(dl.suggestedFilename(),'Tria-Studio-local-asset.glb');const file=view+'-whole.download.glb';await dl.saveAs(path.join(dir,file));const download=REG(path.join(dir,file));assert.deepEqual(download,bytes(anchor,dir,'asset'));assert.equal(counter.downloads,beforeDownload+1);const exported=await put('export');unchanged(anchor,exported,dir);problem(exported.state,want,ERRORS.missing);assert(!exported.state.notice.hidden&&exported.state.notice.text.startsWith('Exported visible static GLB (')&&exported.state.notice.text.endsWith(' B); not a full project.'));
 actions.cancel=await choose(p,view,want?RETRY:'open',[],counter);const cancelled=await put('cancel');unchanged(anchor,cancelled,dir);problem(cancelled.state,want,ERRORS.missing);noFocusSteal(actions.cancel,cancelled.state);assert.deepEqual(cancelled.state.notice,exported.state.notice);
 actions.wrong=await deny(p,view,want?RETRY:'open',[ext,payload('wrong.bin',fixtures[BIN])],counter,'wrong');const wrong=await put('wrong');unchanged(anchor,wrong,dir);problem(wrong.state,want,ERRORS.wrong);noFocusSteal(actions.wrong,wrong.state);assert(!wrong.state.notice.hidden&&wrong.state.notice.text===ERRORS.wrong);
 actions.paired=await success(p,view,want?RETRY:'open',[ext,bin],counter,wrong.state.serial,EXT);const paired=await put('paired'),fresh=twin(paired.state,false);assert(fresh[0]>ids.at(-1)&&paired.asset===null&&paired.branch===null);problem(paired.state,want);rawEqual(local,paired,dir,['pixels','document']);if(want&&actions.paired.beforeFilesFocus.id===RETRY)assert.equal(paired.state.active.id,'open');
 actions.short=await deny(p,view,'open',[ext,payload(BIN,fixtures[BIN].subarray(0,77))],counter,'short');const short=await put('short');unchanged(paired,short,dir);problem(short.state,want,ERRORS.short);noFocusSteal(actions.short,short.state);assert(!short.state.notice.hidden&&short.state.notice.text===ERRORS.short);
 await p.waitForFunction(()=>document.getElementById('notice').hidden);const st=await put('short-timeout');unchanged(paired,st,dir);problem(st.state,want,ERRORS.short);assert(st.state.notice.hidden);
 if(want){const n=counter.choosers;actions.dismiss=await press(p,view,DISMISS,true);await tick(p);assert.equal(counter.choosers,n)}else actions.dismiss=null;
 const dismissed=await put('dismissed');unchanged(paired,dismissed,dir);problem(dismissed.state,want);assert(dismissed.state.notice.hidden);if(want&&actions.dismiss.event.activeId===DISMISS)assert.equal(dismissed.state.active.id,'open');
 actions.final=await success(p,view,'open',[glb],counter,dismissed.state.serial,GLB);const final=await put('final'),last=twin(final.state,true);assert(last[0]>fresh.at(-1));problem(final.state,want);rawEqual(local,final,dir,['pixels','document','asset']);assert(counter.choosers===7&&counter.downloads===1);
 assert.deepEqual(Object.keys(caps),ROWS);return {view,w,h,want,cold,skip,ids,fresh,last,caps,actions,download:{file,...pair(download),filename:dl.suggestedFilename()},chooserCount:counter.choosers,downloadCount:counter.downloads}
 }finally{await c.close()}}
async function noJs(browser,origin,url,view,w,h,signals){const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});return await p.evaluate(({ids,view,w,h})=>({view,w,h,counts:ids.map(id=>document.querySelectorAll('#'+id).length),hidden:ids.map(id=>!document.getElementById(id)?.getClientRects().length),skipHidden:document.getElementById('studio-skip-viewport').hidden,noscript:document.querySelector('.no-script').textContent.trim()}),{ids:GROUP_IDS,view,w,h})}finally{await c.close()}}
async function main(){assert.equal(process.argv.length,8);const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),fb=REG(path.join(T,'scripts/r96-studio-import-recovery/fixtures.json')),f=JSON.parse(fb),fixtures={};assert.equal(f.schema,'tria-r96-admitted-r75-literal-wires-v1');assert.deepEqual(Object.keys(f.files).sort(),[BIN,GLB,EXT].sort());for(const [n,x]of Object.entries(f.files)){const b=Buffer.from(x.base64,'base64');assert.deepEqual(pair(b),{bytes:x.bytes,sha256:x.sha256});fixtures[n]=b}
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,fixtures,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);assert.equal(require('playwright/package.json').version,'1.62.1');console.log(JSON.stringify({schema:'tria-r96-studio-import-recovery-v1',scope:SCOPE,source,targetPassed,fixtureSource:pair(fb),wires:Object.fromEntries(Object.entries(fixtures).map(([n,b])=>[n,pair(b)])),browser:browser.version(),playwright:'1.62.1',lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}}
main().catch(e=>{console.error('R96_IMPORT_RECOVERY_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
