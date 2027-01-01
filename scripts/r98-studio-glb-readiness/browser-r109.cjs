// R98 test-only: genuine old/desired actionable static GLB export readiness and preserved writer.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual static GLB export readiness, legacy writer and real desktop/mobile recoverable export controls';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-extras/src/history.rs','apps/studio/src/r98_glb_readiness_tests.rs','scripts/r98-studio-glb-readiness/browser.cjs','scripts/r98-studio-glb-readiness/verify.py','scripts/r98-studio-glb-readiness/fixtures.json','scripts/r98-studio-glb-readiness/desired-native.rs.txt','scripts/r98-studio-glb-readiness/browser-r109.cjs','scripts/r98-studio-glb-readiness/verify-r109.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('crates/')||n.startsWith('apps/')&&!n.endsWith('r98_glb_readiness_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r98-studio-build-origin-v1');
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
  window.__r98FileSelections=[];window.__r98Busy=[];window.__r98Clicks=[];window.__r98Pointers=[];window.__r98Input=[];
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r98Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})}},true);
  document.addEventListener('input',e=>{if(e.target instanceof HTMLInputElement&&e.target.id)window.__r98Input.push({id:e.target.id,trusted:e.isTrusted,value:e.target.value})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r98FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  window.addEventListener('change',e=>{if(e.target.id==='file'&&typeof studio!=='undefined'&&studio){const b=document.getElementById('export-glb'),hint=document.getElementById('scene-glb-export-availability');window.__r98Busy.push({busy,legacy:studio.can_export_static_glb(),reason:typeof studio.static_glb_export_readiness==='function'?studio.static_glb_export_readiness():null,aria:b.getAttribute('aria-disabled'),hint:hint.textContent.trim()})}});
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r98Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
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


const LEFT='R98Left',RIGHT='R98Right',CONTROL='export-glb',HINT='scene-glb-export-availability',SCOPE_ID='scene-glb-export-scope';
const SCOPE_TEXT='Visible supported static local meshes only. Hidden nodes are omitted. This is not a full project or a lossless source export; animation, skinning, camera, environment and runtime effects are not preserved.';
const LIVE_IDS=['backend','notice','preset-share-status','shader-copy-status','local-ibl-status','advanced-post-status','mat-override-scope','authored-roughness-status','authored-base-color-status','authored-metallic-status','gizmo-effective','local-translation-status','frame-selection-status','frame-group-status','local-scale-status','local-rotation-status','imported-transform-status','scene-edit-history-preview','hierarchy-find-status','node-name-status','local-visibility-status','hierarchy-disclosure-status','selected-branch-export-status'];
const REASONS=['unsupported_source','invalid_hierarchy','missing_binding','unsupported_draw','no_visible_meshes','ready'];
const EXPECT={
 'builtin-before':'unsupported_source','builtin-after':'unsupported_source',
 'local':'ready','whole-before':'ready','whole-after':'ready',
 'right-selected':'ready','right-hidden':'ready','left-selected':'ready','all-hidden':'no_visible_meshes',
 'hidden-before':'no_visible_meshes','hidden-after':'no_visible_meshes',
 'invalid-import':'no_visible_meshes','problem-before':'no_visible_meshes','problem-after':'no_visible_meshes','cancelled':'no_visible_meshes',
 'undo-last':'ready','undo-first':'ready','redo-first':'ready','redo-last':'no_visible_meshes','shown':'ready',
 'shown-before':'ready','shown-after':'ready','fresh':'ready',
 'animated-before':'unsupported_source','animated-after':'unsupported_source',
 'paired-before':'unsupported_source','paired-after':'unsupported_source','reopened':'ready'
};
const ROWS=Object.keys(EXPECT);
async function state(p){
 const s=await p.evaluate(()=>{
  const g=id=>document.getElementById(id),b=g('export-glb'),h=g('scene-glb-export-availability'),scope=g('scene-glb-export-scope'),q=g('local-import-problem'),notice=g('notice'),method=typeof studio.static_glb_export_readiness==='function',readbacks=method?Array.from({length:4},()=>studio.static_glb_export_readiness()):null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),physical:[g('cpu').width,g('cpu').height],
   tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),history:JSON.parse(studio.edit_history_preview_json()),staticExport:studio.can_export_static_glb(),
   clips:JSON.parse(studio.clips_json()),gizmo:JSON.parse(studio.gizmo_state_json()),visibility:JSON.parse(studio.selected_local_visibility_json()),branch:JSON.parse(studio.selected_branch_export_state_json()),materialOverride:g('mat-enable').checked,
   address:{path:location.pathname,search:location.search,hash:location.hash,length:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,timeval:g('timeval').textContent},
   tab:document.querySelector('.tabs [aria-selected=true]').id,hierarchy:[...document.querySelectorAll('#tree>[role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),hidden:x.hidden,expanded:x.getAttribute('aria-expanded'),level:x.getAttribute('aria-level'),tabIndex:x.tabIndex})),
   notice:{text:notice.textContent.trim(),hidden:notice.hidden,role:notice.getAttribute('role')},
   problem:{hidden:q.hidden,text:g('local-import-problem-message').textContent,role:q.getAttribute('role'),label:q.getAttribute('aria-label'),retry:g('retry-local-import').getAttribute('aria-disabled'),dismiss:g('dismiss-local-import').getAttribute('aria-disabled')},
   target:{method,readbacks,button:{id:b.id,tag:b.tagName,text:b.textContent.trim(),label:b.getAttribute('aria-label'),describedBy:b.getAttribute('aria-describedby'),disabled:b.disabled,aria:b.getAttribute('aria-disabled'),tabIndex:b.tabIndex},hint:{id:h.id,tag:h.tagName,text:h.textContent.trim(),role:h.getAttribute('role'),live:h.getAttribute('aria-live'),tabIndex:h.tabIndex,visible:!!h.getClientRects().length},scope:{id:scope.id,text:scope.textContent.trim(),visible:!!scope.getClientRects().length},liveIds:[...document.querySelectorAll('[role=status],[aria-live]')].map(e=>e.id)}};
 });return {...s,active:await focus(p)}
}
function status(s,want,row,contract){
 const expected=EXPECT[row];assert(REASONS.includes(expected));assert.equal(s.staticExport,expected==='ready');assert(!s.busy&&!s.playing&&s.backend==='CPU · Rust/WASM');
 const a=s.target;assert.equal(a.method,want);if(want){assert.deepEqual(a.readbacks,Array(4).fill(expected));assert(a.readbacks.every(v=>typeof v==='string'&&REASONS.includes(v)))}else assert.equal(a.readbacks,null);
 assert.deepEqual(a.button,{id:CONTROL,tag:'BUTTON',text:'GLB',label:'Download visible static GLB',describedBy:SCOPE_ID,disabled:false,aria:String(expected!=='ready'),tabIndex:0});
 assert.equal(a.hint.text,expected==='ready'?contract.ready:want?contract[expected]:contract.legacyGeneric);
 assert.deepEqual([a.hint.id,a.hint.tag,a.hint.role,a.hint.live,a.hint.tabIndex],[HINT,'P',null,null,-1]);
 assert.deepEqual([a.scope.id,a.scope.text],[SCOPE_ID,SCOPE_TEXT]);if(s.tab==='tab-scenes')assert(a.scope.visible&&a.hint.visible);
 assert.deepEqual(a.liveIds,LIVE_IDS);assert.equal(s.notice.role,'status');
 assert.equal(s.undo,s.history.undoCount>0);assert.equal(s.redo,s.history.redoCount>0);
}
function core(s,problem=true){
 const keys=['scene','t','yaw','pitch','zoom','playing','busy','dragging','backend','engine','serial','physical','tree','parents','nativeName','picked','undo','redo','history','staticExport','clips','gizmo','visibility','branch','materialOverride','address','settings'];
 const d=Object.fromEntries(keys.map(k=>[k,s[k]]));d.hierarchy=s.hierarchy.map(({tabIndex,...x})=>x);if(problem)d.problem=s.problem;
 return d;
}
async function capture(p,dir,stem){
 await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),v=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const enc=b=>{let str='';for(let i=0;i<b.length;i+=16384)str+=String.fromCharCode(...b.subarray(i,i+16384));return btoa(str)};
  const branch=JSON.parse(studio.selected_branch_export_state_json()).nodeId;
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:enc(v),doc:studio.export_scene_json(),tree:JSON.stringify({tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json())}),glb:studio.can_export_static_glb()?enc(studio.export_static_glb()):null,branch:branch===null?null:enc(studio.export_selected_static_branch_glb(Number(branch)))};
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);const raw=Buffer.from(f.raw,'base64');assert.equal(raw.length,f.w*f.h*4);
 if(s.tree.some(n=>n.visible)||s.scene!==10)assert(raw.some((x,i)=>x!==raw[i%4]));
 const files={};for(const [k,ext,b]of [['pixels','rgba',raw],['document','json',Buffer.from(f.doc)],['hierarchy','tree.json',Buffer.from(f.tree)],['asset','glb',f.glb===null?null:Buffer.from(f.glb,'base64')],['branch','branch.glb',f.branch===null?null:Buffer.from(f.branch,'base64')]]){if(b===null){files[k]=null;continue}const file=stem+'.'+ext;fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});files[k]={file,...pair(b),...(k==='pixels'?{w:f.w,h:f.h,serial:f.serial}:{})}}
 assert.deepEqual(JSON.parse(f.tree),{tree:s.tree,parents:s.parents});return {state:s,...files};
}
const bytes=(r,d,k)=>r[k]===null?null:REG(path.join(d,r[k].file));
function rawEqual(a,b,d,keys=['pixels','document','hierarchy','asset','branch']){for(const k of keys)assert.deepEqual(bytes(a,d,k),bytes(b,d,k),k)}
function unchanged(a,b,d,problem=true){assert.deepEqual(core(a.state,problem),core(b.state,problem));rawEqual(a,b,d)}
function sameRows(a,b,d,keys=['pixels','document','hierarchy','asset','branch']){rawEqual(a,b,d,keys)}
function uid(s,names=[LEFT,RIGHT]){const ns=s.tree.filter(n=>names.includes(n.name)),ids=ns.map(n=>n.id);assert.deepEqual(ns.map(n=>n.name),names);assert(ids.length===2&&ids[0]>0&&ids[1]>ids[0]&&ids.every(Number.isSafeInteger));assert.deepEqual(s.parents.filter(n=>ids.includes(Number(n.nodeId))),ids.map(id=>({nodeId:String(id),parentId:null})));return ids}
function visibility(s,a,b){assert.deepEqual(s.tree.filter(n=>[LEFT,RIGHT].includes(n.name)).map(n=>[n.name,n.visible]),[[LEFT,a],[RIGHT,b]])}
function counts(s,u,r){assert.deepEqual([s.history.undoCount,s.history.redoCount],[u,r])}
function document(r,d){return JSON.parse(bytes(r,d,'document'))}
async function goTab(p,id,view){
 const current=await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id),ids=['tab-scenes','tab-inspector','tab-tree'];
 if(view==='mobile'){await p.locator('#'+id).tap();assert.equal((await state(p)).tab,id);return}
 const from=ids.indexOf(current),to=ids.indexOf(id);assert(from>=0&&to>=0);let f=await focus(p);
 if(f.id!==current)await tabTo(p,current,f.path.includes('aside')&&f.id!==SKIP);
 for(let i=from;i!==to;i+=from<to?1:-1)await p.keyboard.press(from<to?'ArrowRight':'ArrowLeft');
 assert.equal((await focus(p)).id,id);assert.equal((await state(p)).tab,id);
}
async function focusControl(p,id){
 let f=await focus(p);
 if(f.id!==id)await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));
 f=await focus(p);if(!f.focusVisible){await p.keyboard.press('Tab');await p.keyboard.press('Shift+Tab');f=await focus(p)}
 assert.equal(f.id,id);assert(f.focusVisible&&f.documentHasFocus&&f.outlineStyle!=='none'&&f.outlineWidth>=2);return f;
}
function rectOk(r,w,h,minHeight){assert(r&&r.w>=44&&r.h>=minHeight&&r.x>=-1&&r.y>=-1&&r.x+r.w<=w+1&&r.y+r.h<=h+1,r)}
async function select(p,view,index){
 await goTab(p,'tab-tree',view);const b=await state(p),node=b.tree[index];assert(node&&node.name);const shown=b.hierarchy.filter(x=>!x.hidden),visible=shown.findIndex(x=>x.id===node.id);assert(visible>=0);
 if(view==='mobile'){const q=p.locator('#tree > [role=treeitem][data-node-id="'+node.id+'"]');await q.scrollIntoViewIfNeeded();await q.tap()}
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');for(let i=0;i<visible;i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,node.id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);await tick(p);const a=await state(p);assert.equal(a.nativeName,node.name);assert.equal(a.picked,node.name);assert.deepEqual(a.tree.filter(n=>n.selected).map(n=>n.id),[node.id]);if(view==='desktop')assert.equal(a.active.nodeId,node.id);
 return {id:node.id,index,name:node.name,focus:a.active,activation:view==='mobile'?'touch':'keyboard',serialBefore:b.serial,serialAfter:a.serial};
}
async function treeButton(p,view,id){
 await goTab(p,'tab-tree',view);const q=p.locator('#'+id);let rect,f;
 await q.scrollIntoViewIfNeeded();if(view==='desktop'){f=await focusControl(p,id);rect=f.rect}else{const r=await q.boundingBox();rect={x:r.x,y:r.y,w:r.width,h:r.height}}
 const v=p.viewportSize();rectOk(rect,v.width,v.height,44);const centerHit=await p.evaluate(({id,x,y})=>document.elementFromPoint(x,y)?.closest('button')?.id===id,{id,x:rect.x+rect.w/2,y:rect.y+rect.h/2});assert(centerHit);
 const b=await state(p),n=await p.evaluate(()=>window.__r98Clicks.length);assert.equal(await q.getAttribute('aria-disabled'),'false');
 if(view==='mobile')await q.tap();else await p.keyboard.press(id==='undo-edit'?'Space':'Enter');
 await waitFrame(p,10,b.serial);await tick(p);const ev=await p.evaluate(n=>window.__r98Clicks.slice(n),n),a=await state(p);
 assert(ev.length===1&&ev[0].id===id&&ev[0].trusted&&(ev[0].detail===0)===(view==='desktop'));
 return {id,rect,centerHit,activation:view==='mobile'?'touch':'keyboard',event:ev[0],focus:a.active,serialBefore:b.serial,serialAfter:a.serial};
}
async function choose(p,view,files,want,contract){
 const n=await p.evaluate(()=>window.__r98FileSelections.length),bn=await p.evaluate(()=>window.__r98Busy.length),pending=p.waitForEvent('filechooser'),at=await p.evaluate(()=>window.__r98Clicks.length);
 const b=await state(p),btn=p.locator('#open');await btn.scrollIntoViewIfNeeded();if(view==='mobile')await btn.tap();else{await focusControl(p,'open');await p.keyboard.press('Enter')}
 const chooser=await pending;assert(chooser.isMultiple());const ev=await p.evaluate(i=>window.__r98Clicks.slice(i),at);assert(ev.length===1&&ev[0].id==='open'&&ev[0].trusted);
 await chooser.setFiles(files);const f=files.map(x=>({name:x.name,bytes:x.buffer.length}));
 if(f.length){await p.waitForFunction(i=>window.__r98FileSelections.length===i+1,n);assert.deepEqual(await p.evaluate(i=>window.__r98FileSelections[i],n),f)}else await tick(p);
 const busyEvents=await p.evaluate(i=>window.__r98Busy.slice(i),bn);
 if(f.length){assert.equal(busyEvents.length,1);const ev=busyEvents[0];assert.equal(ev.busy,true);assert.equal(ev.legacy,b.staticExport);assert.equal(ev.aria,'true');assert.equal(ev.hint,want?contract.busy:contract.legacyGeneric);assert.equal(ev.reason,want?b.target.readbacks[0]:null)}
 else assert(busyEvents.every(ev=>!ev.busy));
 return {event:ev[0],files:f,busyEvents,priorLegacy:b.staticExport,priorReason:b.target.readbacks?.[0]??null};
}
async function load(p,view,files,want,ct){const serial=(await state(p)).serial,a=await choose(p,view,files,want,ct);await waitFrame(p,10,serial);await tick(p);return a}
async function waitNoticeHidden(p){await p.waitForFunction(()=>document.getElementById('notice').hidden)}
async function headerAttempt(p,dir,view,stem,put,want,ct,ready,counter,key){
 // Both lanes first reach the existing control by genuine keyboard navigation.
 // An aria-disabled native button deliberately has disabled=false; direct
 // trusted mobile center tap avoids Playwright's enabled-actionability wait.
 const f=await focusControl(p,CONTROL),v=p.viewportSize(),r=f.rect;rectOk(r,v.width,v.height,view==='mobile'?44:38);assert(f.scrollWidth<=v.width+1);
 const centerHit=await p.evaluate(({x,y})=>document.elementFromPoint(x,y)?.closest('button')?.id==='export-glb',{x:r.x+r.w/2,y:r.y+r.h/2});assert(centerHit);
 const a=await put(stem+'-before'),n=counter.count,at=await p.evaluate(()=>window.__r98Clicks.length);let nativeDenial=null,download=null,downloaded=null;
 if(!ready){nativeDenial=await p.evaluate(()=>{try{studio.export_static_glb();return null}catch(e){return String(e?.message??e)}});assert.equal(nativeDenial,ct.legacyGeneric)}
 const pending=ready?p.waitForEvent('download'):null;
 if(view==='mobile')await p.touchscreen.tap(r.x+r.w/2,r.y+r.h/2);else await p.keyboard.press(key);
 if(ready){const z=await pending;assert.equal(await z.failure(),null);assert.equal(z.suggestedFilename(),'Tria-Studio-local-asset.glb');const file=view+'-'+stem+'.download.glb';await z.saveAs(path.join(dir,file));downloaded=REG(path.join(dir,file));assert.deepEqual(downloaded,bytes(a,dir,'asset'));download={file,...pair(downloaded),filename:z.suggestedFilename()}}
 else await p.waitForTimeout(150);
 await tick(p);const b=await put(stem+'-after'),events=await p.evaluate(n=>window.__r98Clicks.slice(n),at);
 assert(events.length===1&&events[0].id===CONTROL&&events[0].trusted&&(events[0].detail===0)===(view==='desktop'));if(view==='mobile')assert.equal(events[0].pointerType,'touch');
 assert.equal(counter.count-n,ready?1:0);unchanged(a,b,dir);assert.equal(b.state.active.id,CONTROL);assert(b.state.active.documentHasFocus);
 if(!ready){if(want)assert.deepEqual(b.state.notice,{text:ct[EXPECT[stem+'-before']],hidden:false,role:'status'});else assert.deepEqual(b.state.notice,a.state.notice)}
 else assert.deepEqual(b.state.notice,{text:'Exported visible static GLB ('+downloaded.length.toLocaleString('en-US')+' B); not a full project.',hidden:false,role:'status'});
 return {event:events[0],activation:view==='mobile'?'touch':key,rect:r,centerHit,beforeFocus:a.state.active,afterFocus:b.state.active,delta:counter.count-n,nativeDenial,download};
}
function file(name,buffer,mimeType){return {name,buffer,mimeType}}
async function lane(browser,origin,url,view,w,h,signals,fixture,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),caps={},actions={},counter={count:0};p.on('download',()=>counter.count++);let want;
 const ct=fixture.contract,staticWire=Buffer.from(fixture.static.base64,'base64'),animated=Buffer.from(fixture.animated.base64,'base64'),paired=Buffer.from(fixture.paired.base64,'base64'),bin=Buffer.from(fixture.companion.base64,'base64');
 const put=async n=>{assert(!(n in caps));const r=await capture(p,dir,view+'-'+n);if(want===undefined)want=r.state.target.method;status(r.state,want,n,ct);return caps[n]=r};
 const glb=[file(fixture.static.name,staticWire,'model/gltf-binary')];
 try{
 await p.goto(url);await waitFrame(p,0);
 await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
 // The legacy header order remains JSON -> PNG -> GLB without a new focus stop.
 const jsonFocus=await focusControl(p,'export-json');await p.keyboard.press('Tab');const shotFocus=await focus(p);assert.equal(shotFocus.id,'shot');await p.keyboard.press('Tab');const glbFocus=await focus(p);assert.equal(glbFocus.id,CONTROL);actions.tabFocus={json:jsonFocus,png:shotFocus,glb:glbFocus};
 want=(await state(p)).target.method;await waitNoticeHidden(p);actions.builtin=await headerAttempt(p,dir,view,'builtin',put,want,ct,false,counter,'Enter');
 actions.load=await load(p,view,glb,want,ct);const local=await put('local'),ids=uid(local.state);visibility(local.state,true,true);counts(local.state,0,0);
 actions.whole=await headerAttempt(p,dir,view,'whole',put,want,ct,true,counter,'Space');rawEqual(local,caps['whole-after'],dir);
 actions.right=await select(p,view,1);const right=await put('right-selected');assert.equal(right.state.nativeName,RIGHT);assert(right.branch);
 actions.hideRight=await treeButton(p,view,'toggle-local-visibility');const one=await put('right-hidden');visibility(one.state,true,false);counts(one.state,1,0);assert(one.asset&&one.branch===null);
 actions.left=await select(p,view,0);const left=await put('left-selected');assert.equal(left.state.nativeName,LEFT);assert(left.branch);
 actions.hideLeft=await treeButton(p,view,'toggle-local-visibility');const hidden=await put('all-hidden');visibility(hidden.state,false,false);counts(hidden.state,2,0);assert(hidden.asset===null&&hidden.branch===null);
 actions.hidden=await headerAttempt(p,dir,view,'hidden',put,want,ct,false,counter,'Space');rawEqual(hidden,caps['hidden-after'],dir);
 actions.invalid=await choose(p,view,[file('r98-invalid.glb',Buffer.from('invalid GLB'),'model/gltf-binary')],want,ct);
 await p.waitForFunction(()=>!busy&&!document.getElementById('local-import-problem').hidden);await waitNoticeHidden(p);const bad=await put('invalid-import');assert(!bad.state.problem.hidden&&bad.state.problem.text.includes('Could not load asset:'));unchanged(hidden,bad,dir,false);
 actions.problem=await headerAttempt(p,dir,view,'problem',put,want,ct,false,counter,'Enter');unchanged(bad,caps['problem-after'],dir);
 actions.cancel=await choose(p,view,[],want,ct);const cancelled=await put('cancelled');unchanged(bad,cancelled,dir);
 actions.undoLast=await treeButton(p,view,'undo-edit');const u1=await put('undo-last');visibility(u1.state,true,false);counts(u1.state,1,1);rawEqual(left,u1,dir);
 actions.undoFirst=await treeButton(p,view,'undo-edit');const u2=await put('undo-first');visibility(u2.state,true,true);counts(u2.state,0,2);
 actions.redoFirst=await treeButton(p,view,'redo-edit');const r1=await put('redo-first');visibility(r1.state,true,false);counts(r1.state,1,1);rawEqual(left,r1,dir);
 actions.redoLast=await treeButton(p,view,'redo-edit');const r2=await put('redo-last');visibility(r2.state,false,false);counts(r2.state,2,0);rawEqual(hidden,r2,dir);
 actions.show=await treeButton(p,view,'toggle-local-visibility');const shown=await put('shown');visibility(shown.state,true,false);counts(shown.state,3,0);rawEqual(left,shown,dir);assert(!shown.state.problem.hidden);
 actions.shown=await headerAttempt(p,dir,view,'shown',put,want,ct,true,counter,'Enter');rawEqual(shown,caps['shown-after'],dir);
 actions.fresh=await load(p,view,glb,want,ct);const fresh=await put('fresh'),freshIds=uid(fresh.state);assert(freshIds[0]>ids[1]&&fresh.state.problem.hidden);visibility(fresh.state,true,true);counts(fresh.state,0,0);rawEqual(local,fresh,dir,['pixels','document','asset']);
 actions.animatedLoad=await load(p,view,[file(fixture.animated.name,animated,'model/gltf-binary')],want,ct);await waitNoticeHidden(p);actions.animated=await headerAttempt(p,dir,view,'animated',put,want,ct,false,counter,'Space');assert(caps['animated-before'].state.clips.some(x=>x.name==='R98ActualClip'));uid(caps['animated-before'].state);
 actions.pairedLoad=await load(p,view,[file(fixture.paired.name,paired,'model/gltf+json'),file(fixture.companion.name,bin,'application/octet-stream')],want,ct);await waitNoticeHidden(p);actions.paired=await headerAttempt(p,dir,view,'paired',put,want,ct,false,counter,'Enter');uid(caps['paired-before'].state);assert.deepEqual(caps['paired-before'].state.clips,[]);
 // Reopen the actual healthy whole download, not a synthesized copy.
 const downloaded=REG(path.join(dir,actions.whole.download.file));actions.reopen=await load(p,view,[file('r98-reopened.glb',downloaded,'model/gltf-binary')],want,ct);const reopened=await put('reopened');uid(reopened.state);assert(reopened.asset&&reopened.state.problem.hidden);counts(reopened.state,0,0);visibility(reopened.state,true,true);
 assert.deepEqual(Object.keys(caps),ROWS);assert.equal(counter.count,2);return {view,w,h,want,ids,freshIds,caps,actions,skip,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});return await p.evaluate(({view,w,h})=>{const b=document.getElementById('export-glb'),hint=document.getElementById('scene-glb-export-availability'),scope=document.getElementById('scene-glb-export-scope');return {view,w,h,button:{tag:b.tagName,text:b.textContent.trim(),label:b.getAttribute('aria-label'),describedBy:b.getAttribute('aria-describedby'),disabled:b.disabled,aria:b.getAttribute('aria-disabled'),tabIndex:b.tabIndex},hint:hint.textContent.trim(),scope:scope.textContent.trim(),skipHidden:document.getElementById('studio-skip-viewport').hidden,treeHidden:document.getElementById('pane-tree').hidden,noticeRole:document.getElementById('notice').getAttribute('role'),liveIds:[...document.querySelectorAll('[role=status],[aria-live]')].map(e=>e.id)}},{view,w,h})}finally{await c.close()}}
async function main(){
 assert.equal(process.argv.length,8);const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),fb=REG(path.join(T,'scripts/r98-studio-glb-readiness/fixtures.json')),fixture=JSON.parse(fb);assert.equal(fixture.schema,'tria-r98-studio-glb-readiness-authored-fixtures-v1');
 const wires={};for(const n of ['static','animated','paired','companion']){const f=fixture[n],b=Buffer.from(f.base64,'base64');assert.deepEqual(pair(b),{bytes:f.bytes,sha256:f.sha256});wires[n]=pair(b)}
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,fixture,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);assert.equal(require('playwright/package.json').version,'1.62.1');console.log(JSON.stringify({schema:'tria-r98-studio-glb-readiness-r109-v1',scope:SCOPE,source,targetPassed,fixtureSource:pair(fb),wires,browser:browser.version(),playwright:'1.62.1',lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R98_GLB_READINESS_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
