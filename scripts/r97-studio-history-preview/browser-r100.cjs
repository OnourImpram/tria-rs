// R97 current-only R100 contract: retain all history controls, require retired selection cleared on Redo.
// Archived browser.cjs remains byte-identical; this version is only for a fresh current Pages build.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual read-only history preview of native next Undo/Redo category and bounded counts; real previous edit, scene, camera and export controls';
const REDO_SELECTION_CONTRACT='r100-retired-selection-cleared-v1';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-extras/src/history.rs','apps/studio/src/r97_history_preview_tests.rs','scripts/r97-studio-history-preview/browser.cjs','scripts/r97-studio-history-preview/verify-history-preview.py','scripts/r97-studio-history-preview/fixtures.json','scripts/r97-studio-history-preview/browser-r100.cjs','scripts/r97-studio-history-preview/verify-history-preview-r100.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('crates/')||n.startsWith('apps/')&&!n.endsWith('r97_history_preview_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r97-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 assert.equal(origin.mode,'fresh_for_observation');
 assert.deepEqual([commit,tree],[buildCommit,buildTree]);assert.equal(job,'build');
 assert.deepEqual(origin.compileOrigin,{runId,attempt,job});
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{
  window.__r97FileSelections=[];window.__r97Clicks=[];window.__r97Pointers=[];window.__r97Input=[];
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r97Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})}},true);
  document.addEventListener('input',e=>{if(e.target instanceof HTMLInputElement&&e.target.id)window.__r97Input.push({id:e.target.id,trusted:e.isTrusted,value:e.target.value})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r97FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r97Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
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

const STATUS='scene-edit-history-preview',LEFT='R97Left',RIGHT='R97Right',RENAMED='R97LeftEdited',ASSET='r97-history-preview.glb';
const TIDS=['local-position-x','local-position-y','local-position-z'];
const LABELS={transform:'Edit transform',rename:'Rename node',visibility:'Change visibility',material:'Edit material',hide_subtree:'Hide subtree',batch:'Grouped edit'};
const EXPECT={
 builtin:[0,0,null,null], local:[0,0,null,null], selected:[0,0,null,null], draft:[0,0,null,null],
 translated:[1,0,'transform',null], renamed:[2,0,'rename',null], 'right-selected':[2,0,'rename',null], hidden:[3,0,'visibility',null],
 'left-again':[3,0,'visibility',null], material:[4,0,'material',null], 'undo-material':[3,1,'visibility','material'],
 'undo-visibility':[2,2,'rename','visibility'], 'redo-visibility':[3,1,'visibility','material'], 'undo-before-branch':[2,2,'rename','visibility'],
 framed:[2,2,'rename','visibility'], returned:[2,2,'rename','visibility'], 'override-on':[2,2,'rename','visibility'], 'override-off':[2,2,'rename','visibility'], readback:[2,2,'rename','visibility'], 'tab-only':[2,2,'rename','visibility'], exported:[2,2,'rename','visibility'], cancelled:[2,2,'rename','visibility'], rejected:[2,2,'rename','visibility'],
 denied:[2,2,'rename','visibility'], 'unchanged-draft':[2,2,'rename','visibility'], 'unchanged-apply':[2,2,'rename','visibility'],
 branch:[3,0,'transform',null], 'empty-redo':[3,0,'transform',null], tombstone:[4,0,'hide_subtree',null], 'undo-tombstone-cleared':[3,1,'transform','hide_subtree'], 'undo-tombstone':[3,1,'transform','hide_subtree'],
 'undo-branch':[2,2,'rename','transform'], 'undo-name':[1,3,'transform','rename'], 'undo-all':[0,4,null,'transform'], 'empty-undo':[0,4,null,'transform'],
 'redo-translate':[1,3,'transform','rename'], 'redo-name':[2,2,'rename','transform'], 'redo-branch':[3,1,'transform','hide_subtree'], 'redo-tombstone':[4,0,'hide_subtree',null],
 fresh:[0,0,null,null], 'fresh-selected':[0,0,null,null], 'gizmo-ready':[0,0,null,null], 'gizmo-held':[0,0,null,null], 'gizmo-cancelled':[0,0,null,null], 'gizmo-hidden':[0,0,null,null],
 'gizmo-ready2':[0,0,null,null], 'gizmo-held2':[0,0,null,null], 'gizmo-committed':[1,0,'transform',null], 'gizmo-hidden2':[1,0,'transform',null],
 'gizmo-undone':[0,1,null,'transform'], 'switched':[0,0,null,null]
};
const ROWS=Object.keys(EXPECT);
function expected(n){const [undoCount,redoCount,nextUndo,nextRedo]=EXPECT[n];return {undoCount,redoCount,nextUndo,nextRedo}}
function previewText(x){return 'Undo ('+x.undoCount+'): '+(x.nextUndo===null?'None':LABELS[x.nextUndo])+'. Redo ('+x.redoCount+'): '+(x.nextRedo===null?'None':LABELS[x.nextRedo])+'.'}
async function state(p){
 const a=await p.evaluate(status=>{
  const g=id=>document.getElementById(id),v=g(status),method=typeof studio.edit_history_preview_json==='function';
  const readbacks=method?Array.from({length:4},()=>studio.edit_history_preview_json()):null;
  const buttons=['hide-selected','undo-edit','redo-edit'].map(id=>{const b=g(id);return{id,text:b.textContent.trim(),describedBy:b.getAttribute('aria-describedby'),ariaDisabled:b.getAttribute('aria-disabled'),disabled:b.disabled,tabIndex:b.tabIndex}});
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),physical:[g('cpu').width,g('cpu').height],
   tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   gizmo:JSON.parse(studio.gizmo_state_json()),legacy:{translation:JSON.parse(studio.selected_local_translation_json()),name:JSON.parse(studio.selected_local_name_json()),roughness:JSON.parse(studio.selected_authored_roughness_json()),visibility:JSON.parse(studio.selected_local_visibility_json()),branch:JSON.parse(studio.selected_branch_export_state_json())},
   address:{path:location.pathname,search:location.search,hash:location.hash,length:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   materialOverride:g('mat-enable').checked,settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,timeval:g('timeval').textContent},tab:document.querySelector('.tabs [aria-selected=true]').id,
   hierarchy:[...document.querySelectorAll('#tree>[role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),hidden:x.hidden,expanded:x.getAttribute('aria-expanded'),level:x.getAttribute('aria-level'),tabIndex:x.tabIndex})),
   notice:{text:g('notice').textContent.trim(),hidden:g('notice').hidden,role:g('notice').getAttribute('role')},buttons,
   target:{count:document.querySelectorAll('#'+status).length,method,preview:readbacks?JSON.parse(readbacks[0]):null,allReadbacks:readbacks,region:v?{tag:v.tagName,role:v.getAttribute('role'),live:v.getAttribute('aria-live'),atomic:v.getAttribute('aria-atomic'),hidden:v.hidden,visible:!!v.getClientRects().length,tabIndex:v.tabIndex,containsInteractive:v.querySelectorAll('button,input,select,textarea,a[href],[tabindex]').length,parent:v.parentElement.id,afterButtons:v.previousElementSibling?.classList.contains('scene-edit-buttons')??false,text:v.textContent.trim()}:null}};
 },STATUS);return {...a,active:await focus(p)}
}
function status(s,want,row){
 const x=expected(row),q=s.target;assert.deepEqual([s.undo,s.redo],[x.undoCount>0,x.redoCount>0]);assert.equal(s.notice.role,'status');
 const help='scene-edit-help';assert.deepEqual(s.buttons.map(b=>[b.id,b.text,b.describedBy,b.disabled,b.tabIndex]),[['hide-selected','Hide selected (undoable)',help,false,0],['undo-edit','Undo',help,false,0],['redo-edit','Redo',help,false,0]]);
 assert.equal(s.buttons[1].ariaDisabled,String(x.undoCount===0));assert.equal(s.buttons[2].ariaDisabled,String(x.redoCount===0));
 if(!want){assert.deepEqual(q,{count:0,method:false,preview:null,allReadbacks:null,region:null});return}
 assert.equal(q.count,1);assert.equal(q.method,true);assert.deepEqual(q.preview,x);
 assert.equal(q.allReadbacks.length,4);assert(q.allReadbacks.every(v=>v===q.allReadbacks[0]&&JSON.stringify(JSON.parse(v))!==undefined));
 assert.deepEqual(q.region,{tag:'P',role:'status',live:'polite',atomic:'true',hidden:false,visible:s.tab==='tab-tree',tabIndex:-1,containsInteractive:0,parent:'scene-edit-actions',afterButtons:true,text:previewText(x)});
 assert(s.active.id!==STATUS);
}
function stable(a,b,{selection=true,framing=true}={}){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','dragging','backend','engine','physical','staticExport','address','settings','materialOverride','undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','parents','nativeName','picked','legacy','gizmo'])assert.deepEqual(a[k],b[k],k);
 if(framing&&selection)assert.deepEqual(a.hierarchy.map(({tabIndex,...x})=>x),b.hierarchy.map(({tabIndex,...x})=>x));
}
async function capture(p,dir,stem){
 await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const enc=v=>{let raw='';for(let i=0;i<v.length;i+=16384)raw+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(raw)},branch=JSON.parse(studio.selected_branch_export_state_json()).nodeId;
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:enc(b),doc:studio.export_scene_json(),tree:JSON.stringify({tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json())}),glb:studio.can_export_static_glb()?enc(studio.export_static_glb()):null,branch:branch===null?null:enc(studio.export_selected_static_branch_glb(Number(branch)))}
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);const raw=Buffer.from(f.raw,'base64');assert.equal(raw.length,f.w*f.h*4);assert(raw.some((x,i)=>x!==raw[i%4]));
 const files={};for(const [k,ext,b]of [['pixels','rgba',raw],['document','json',Buffer.from(f.doc)],['hierarchy','tree.json',Buffer.from(f.tree)],['asset','glb',f.glb===null?null:Buffer.from(f.glb,'base64')],['branch','branch.glb',f.branch===null?null:Buffer.from(f.branch,'base64')]]){if(b===null){files[k]=null;continue}const file=stem+'.'+ext;fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});files[k]={file,...pair(b),...(k==='pixels'?{w:f.w,h:f.h,serial:f.serial}:{})}}
 assert.deepEqual(JSON.parse(f.tree),{tree:s.tree,parents:s.parents});return {state:s,...files}
}
const bytes=(r,d,k)=>r[k]===null?null:REG(path.join(d,r[k].file));
function rawEqual(a,b,d,keys=['pixels','document','hierarchy','asset','branch']){for(const k of keys)assert.deepEqual(bytes(a,d,k),bytes(b,d,k),k)}
function unchanged(a,b,d){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,d)}
function document(a,d){return JSON.parse(bytes(a,d,'document'))}
function uid(s){const ids=s.tree.map(n=>n.id);assert.deepEqual(s.tree.map(n=>n.name),[LEFT,RIGHT]);assert(ids.length===2&&ids[0]>0&&ids[1]>ids[0]&&ids.every(Number.isSafeInteger));assert.deepEqual(s.parents,ids.map(id=>({nodeId:String(id),parentId:null})));return ids}

async function goTab(p,id,view){
 const current=await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id),ids=['tab-scenes','tab-inspector','tab-tree'];
 if(view==='mobile'){await p.locator('#'+id).tap();assert.equal((await state(p)).tab,id);return}
 const from=ids.indexOf(current),to=ids.indexOf(id);assert(from>=0&&to>=0);
 let f=await focus(p);if(f.id!==current)await tabTo(p,current,f.path.includes('aside')&&f.id!==SKIP);
 for(let i=from;i!==to;i+=from<to?1:-1)await p.keyboard.press(from<to?'ArrowRight':'ArrowLeft');
 assert.equal((await focus(p)).id,id);assert.equal((await state(p)).tab,id);
}
async function select(p,view,index,scene=10){
 await goTab(p,'tab-tree',view);const b=await state(p),node=b.tree[index];assert(node&&node.name);const shown=b.hierarchy.filter(x=>!x.hidden),visible=shown.findIndex(x=>x.id===node.id);assert(visible>=0);
 if(view==='mobile'){const q=p.locator('#tree > [role=treeitem][data-node-id="'+node.id+'"]');await q.scrollIntoViewIfNeeded();await q.tap()}
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');for(let i=0;i<visible;i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,node.id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter')}
 await waitFrame(p,scene,b.serial);await tick(p);const a=await state(p);assert.equal(a.nativeName,node.name);assert.equal(a.picked,node.name);assert.deepEqual(a.tree.filter(n=>n.selected).map(n=>n.id),[node.id]);assert.equal(a.hierarchy.find(n=>n.id===node.id).tabIndex,0);if(view==='desktop')assert.equal(a.active.nodeId,node.id);
 return {id:node.id,index,name:node.name,focus:a.active,activation:view==='mobile'?'touch':'keyboard'};
}
function focusTarget(a,id){assert.equal(a.id,id);assert(a.focusVisible&&a.documentHasFocus&&a.outlineStyle!=='none'&&a.outlineWidth>=2);assert(a.rect.w>=44&&a.rect.h>=44&&a.rect.x>=-1&&a.rect.y>=-1&&a.rect.x+a.rect.w<=a.viewport[0]+1&&a.rect.y+a.rect.h<=a.viewport[1]+1&&a.scrollWidth<=a.viewport[0]+1,a)}
async function button(p,view,id,render=true){
 const q=p.locator('#'+id);let rect,activation,centerHit=null;
 if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox(),v=p.viewportSize();assert(r&&v&&r.width>=44&&r.height>=44&&r.x>=-1&&r.y>=-1&&r.x+r.width<=v.width+1&&r.y+r.height<=v.height+1);rect={x:r.x,y:r.y,w:r.width,h:r.height};centerHit=await p.evaluate(({id,x,y})=>document.elementFromPoint(x,y)?.closest('button')?.id===id,{id,x:r.x+r.width/2,y:r.y+r.height/2});assert(centerHit===true);activation='touch'}
 else{const f=await focus(p);if(f.id!==id)await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const a=await focus(p);focusTarget(a,id);rect=a.rect;centerHit=await p.evaluate(({id,x,y})=>document.elementFromPoint(x,y)?.closest('button')?.id===id,{id,x:rect.x+rect.w/2,y:rect.y+rect.h/2});assert(centerHit===true);activation='keyboard'}
 const b=await state(p),n=await p.evaluate(()=>window.__r97Clicks.length);
 const emptyHistoryTouch=view==='mobile'&&!render&&(id==='undo-edit'||id==='redo-edit');
 if(emptyHistoryTouch){const item=b.buttons.find(x=>x.id===id);assert(item&&item.ariaDisabled==='true'&&item.disabled===false&&item.tabIndex===0);assert.equal(id==='undo-edit'?b.undo:b.redo,false);assert(centerHit===true);await p.touchscreen.tap(rect.x+rect.w/2,rect.y+rect.h/2)}
 else if(view==='mobile')await q.tap();else await p.keyboard.press(id==='undo-edit'?'Space':'Enter');
 if(render)await waitFrame(p,10,b.serial);await tick(p);const ev=await p.evaluate(n=>window.__r97Clicks.slice(n),n);
 assert.equal(ev.length,1);assert.equal(ev[0].id,id);assert(ev[0].trusted);assert.equal(ev[0].detail===0,view==='desktop');
 if(emptyHistoryTouch)assert.equal(ev[0].pointerType,'touch');
 const a=await state(p);if(!render)assert.equal(a.serial,b.serial);
 return {id,rect,activation,event:ev[0],beforeFocus:b.active,focus:a.active,centerHit,serialBefore:b.serial,serialAfter:a.serial};
}
async function hierarchyAction(p,view,id,render=true){await goTab(p,'tab-tree',view);return button(p,view,id,render)}
async function inspectorAction(p,view,id){await goTab(p,'tab-inspector',view);return button(p,view,id)}

function cameraProjection(doc,v){
 const c=doc.camera,sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>a.map(x=>x/Math.hypot(...a));
 const front=unit(sub(c.target,c.eye)),right=unit(cross(front,c.up)),up=cross(right,front),q=sub(v,c.eye),z=dot(q,front),t=Math.tan(c.fov_y/2);
 return [dot(q,right)/(z*t*c.aspect),dot(q,up)/(z*t),z];
}
async function pointerPoints(p,dir,prior){
 const doc=document(prior,dir),cam=doc.camera,t=doc.nodes[0].translation,org=[t[0],t[1],t[2]],length=Math.max(.25,Math.min(10,Math.hypot(...cam.eye.map((x,i)=>x-org[i]))*.18));
 const pp=[.65,1.05].map(k=>cameraProjection(doc,[org[0],org[1]+length*k,org[2]]));
 const q=await p.evaluate(pp=>{const r=document.getElementById('viewport').getBoundingClientRect(),v=pp.map(([x,y])=>({x:r.x+(x+1)*r.width/2,y:r.y+(1-y)*r.height/2,ndc:[x,y]}));return {start:v[0],end:v[1],viewport:[innerWidth,innerHeight],hits:v.map(v=>document.elementFromPoint(v.x,v.y)?.tagName)}},pp);
 assert.deepEqual(q.hits,['CANVAS','CANVAS']);assert(Math.hypot(q.start.x-q.end.x,q.start.y-q.end.y)>4);return q;
}
const touch=(cdp,type,points)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points.map(v=>({id:11,x:v.x,y:v.y,radiusX:2,radiusY:2,force:.8}))});
const captured=(p,id)=>p.evaluate(id=>document.getElementById('viewport').hasPointerCapture(id),id);
const pointers=(p,n)=>p.evaluate(n=>window.__r97Pointers.slice(n),n);
function typed(es,k,id,t){return es.some(x=>x.type===k&&x.id===id&&x.pointerType===t&&x.trusted===true)}

async function typeField(p,view,id,value){
 const q=p.locator('#'+id);let rect;
 if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);assert(await p.evaluate(({id,x,y})=>document.elementFromPoint(x,y)?.closest('#'+id)?.id===id,{id,x:r.x+r.width/2,y:r.y+r.height/2}));rect={x:r.x,y:r.y,w:r.width,h:r.height};await q.tap()}
 else{const f=await focus(p);if(f.id!==id)await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const a=await focus(p);focusTarget(a,id);rect=a.rect}
 assert.equal((await focus(p)).id,id);const serial=(await state(p)).serial,n=await p.evaluate(()=>window.__r97Input.length);
 await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');await p.keyboard.type(String(value));assert.equal(await q.inputValue(),String(value));
 await tick(p);assert.equal((await state(p)).serial,serial);const events=await p.evaluate(n=>window.__r97Input.slice(n),n);
 assert(events.length&&events.every(x=>x.id===id&&x.trusted)&&events.at(-1).value===String(value));return {id,value:String(value),rect,events,serial};
}
async function edit(p,view,fields,values,apply,tab='tab-inspector',render=true){
 await goTab(p,tab,view);const draft=[];for(let i=0;i<fields.length;i++)draft.push(await typeField(p,view,fields[i],values[i]));
 const action=await button(p,view,apply,render);return {draft,action};
}
async function gesture(p,c,view,dir,prior,put,hold,finish,commit=false,onHeld=null){
 await p.locator('#viewport').scrollIntoViewIfNeeded();const pts=await pointerPoints(p,dir,prior),n=await p.evaluate(()=>window.__r97Pointers.length),cdp=view==='mobile'?await c.newCDPSession(p):null,ptr=cdp?'touch':'mouse';
 if(cdp)await touch(cdp,'touchStart',[pts.start]);else{await p.mouse.move(pts.start.x,pts.start.y);await p.mouse.down()}
 await tick(p);const ds=(await pointers(p,n)).filter(x=>x.type==='pointerdown'&&x.trusted&&x.target==='CANVAS');assert.equal(ds.length,1);const owner=ds[0].id;assert.equal(ds[0].pointerType,ptr);assert(await captured(p,owner)&& (await state(p)).dragging);
 if(cdp)await touch(cdp,'touchMove',[pts.end]);else await p.mouse.move(pts.end.x,pts.end.y);
 await p.waitForFunction(()=>gizmoDragging()&&!dirty&&!busy);const held=await put(hold);assert(held.state.dragging&&await captured(p,owner));assert.notDeepEqual(bytes(held,dir,'asset'),bytes(prior,dir,'asset'));assert(typed(await pointers(p,n),'pointermove',owner,ptr));if(onHeld)await onHeld(held);
 if(commit){if(cdp)await touch(cdp,'touchEnd',[]);else await p.mouse.up()}
 else if(cdp)await touch(cdp,'touchCancel',[]);else{await p.keyboard.press('Escape');await tick(p);await p.mouse.up()}
 await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&!busy);const row=await put(finish);assert(!await captured(p,owner));const events=await pointers(p,n);assert(events.every(x=>x.trusted)&&typed(events,commit?'pointerup':cdp?'pointercancel':'pointerup',owner,ptr));
 if(!commit)rawEqual(prior,row,dir,['document','hierarchy','asset','branch']);else assert.notDeepEqual(bytes(prior,dir,'asset'),bytes(row,dir,'asset'));
 return {points:pts,owner,pointerType:ptr,down:ds[0],captureAtStart:true,heldCapture:true,events,end:commit?'commit':cdp?'touchCancel':'Escape',captureAfter:false};
}

async function fileChooser(p,view,files){
 const n=await p.evaluate(()=>window.__r97FileSelections.length),pending=p.waitForEvent('filechooser');
 // Existing Open has legacy 38px desktop/44px mobile target; keep it distinct.
 const btn=p.locator('#open');await btn.scrollIntoViewIfNeeded();const at=await p.evaluate(()=>window.__r97Clicks.length);
 if(view==='mobile')await btn.tap();else{const f=await focus(p);if(f.id!=='open')await tabTo(p,'open',await p.evaluate(()=>!!(document.activeElement.compareDocumentPosition(document.getElementById('open'))&Node.DOCUMENT_POSITION_PRECEDING)));await p.keyboard.press('Enter')}
 const chooser=await pending;assert(chooser.isMultiple());const es=await p.evaluate(i=>window.__r97Clicks.slice(i),at);assert(es.length===1&&es[0].id==='open'&&es[0].trusted);
 await chooser.setFiles(files);if(files.length){await p.waitForFunction(i=>window.__r97FileSelections.length===i+1,n);assert.deepEqual(await p.evaluate(i=>window.__r97FileSelections[i],n),files.map(f=>({name:f.name,bytes:f.buffer.length})))}else await tick(p);
 return {event:es[0],files:files.map(f=>({name:f.name,bytes:f.buffer.length}))}
}
async function load(p,view,glb){const b=await state(p),a=await fileChooser(p,view,[{name:ASSET,mimeType:'model/gltf-binary',buffer:glb}]);await waitFrame(p,10,b.serial);await tick(p);return a}
async function lane(browser,origin,url,view,w,h,signals,wire,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),caps={},actions={},downloads=[];let want;
 const put=async n=>{assert(!(n in caps));const r=await capture(p,dir,view+'-'+n);if(want===undefined)want=r.state.target.method;status(r.state,want,n);return caps[n]=r};
 const undo=async n=>{actions[n]=await hierarchyAction(p,view,'undo-edit');return put(n)},redo=async n=>{actions[n]=await hierarchyAction(p,view,'redo-edit');return put(n)};
 try{
 await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
 const builtin=await put('builtin');assert(!builtin.state.staticExport);
 actions.load=await load(p,view,wire);const local=await put('local'),ids=uid(local.state);assert(local.state.staticExport&&!local.state.nativeName);
 actions.left=await select(p,view,0);const selected=await put('selected');assert.equal(selected.state.nativeName,LEFT);
 await goTab(p,'tab-inspector',view);actions.draft=[];for(let i=0;i<TIDS.length;i++)actions.draft.push(await typeField(p,view,TIDS[i],[-.375,0,0][i]));
 const draft=await put('draft');unchanged(selected,draft,dir);
 actions.translated=await button(p,view,'apply-local-translation');const tr=await put('translated');assert.deepEqual(tr.state.legacy.translation.translation,[-.375,0,0]);assert.notDeepEqual(bytes(selected,dir,'asset'),bytes(tr,dir,'asset'));
 actions.renamed=await edit(p,view,['node-name'],[RENAMED],'apply-node-name','tab-tree',false);const ren=await put('renamed');assert.equal(ren.state.nativeName,RENAMED);assert.equal(tr.state.serial,ren.state.serial);assert.deepEqual(bytes(tr,dir,'pixels'),bytes(ren,dir,'pixels'));assert.notDeepEqual(bytes(tr,dir,'document'),bytes(ren,dir,'document'));
 actions.right=await select(p,view,1);const rs=await put('right-selected');assert.equal(rs.state.nativeName,RIGHT);
 actions.hidden=await hierarchyAction(p,view,'toggle-local-visibility');const hid=await put('hidden');assert.equal(hid.state.tree[1].visible,false);
 actions.leftAgain=await select(p,view,0);const leftAgain=await put('left-again');assert.equal(leftAgain.state.legacy.roughness.roughness,.5);
 actions.material=await edit(p,view,['authored-roughness'],[.75],'apply-authored-roughness');const mat=await put('material');assert.equal(mat.state.legacy.roughness.roughness,.75);assert.notDeepEqual(bytes(mat,dir,'asset'),bytes(leftAgain,dir,'asset'));
 rawEqual(await undo('undo-material'),leftAgain,dir);rawEqual(await undo('undo-visibility'),ren,dir);rawEqual(await redo('redo-visibility'),leftAgain,dir);
 const anchor=await undo('undo-before-branch');rawEqual(anchor,ren,dir);
 actions.frame=await inspectorAction(p,view,'frame-selected');const framed=await put('framed');rawEqual(anchor,framed,dir,['hierarchy','asset','branch']);const framedDoc=document(framed,dir),anchorDoc=document(anchor,dir);assert.notDeepEqual(framedDoc.camera,anchorDoc.camera);framedDoc.camera=anchorDoc.camera;assert.deepEqual(framedDoc,anchorDoc);assert.notDeepEqual(bytes(anchor,dir,'pixels'),bytes(framed,dir,'pixels'));
 actions.returned=await inspectorAction(p,view,'return-previous-view');rawEqual(anchor,await put('returned'),dir);
 const temporary=async enabled=>{await goTab(p,'tab-inspector',view);const q=p.locator('#mat-enable'),b=await state(p),n=await p.evaluate(()=>window.__r97Input.length);assert.equal(b.materialOverride,!enabled);
  if(view==='mobile'){await q.scrollIntoViewIfNeeded();await q.tap()}else{await tabTo(p,'mat-enable');await p.keyboard.press('Space')}
  await waitFrame(p,10,b.serial);await tick(p);const a=await state(p),events=await p.evaluate(n=>window.__r97Input.slice(n),n);assert.equal(a.materialOverride,enabled);assert(events.length===1&&events[0].id==='mat-enable'&&events[0].trusted);return {enabled,events,beforeSerial:b.serial,afterSerial:a.serial,activation:view==='mobile'?'touch':'keyboard'}
 };
 actions.overrideOn=await temporary(true);const over=await put('override-on');rawEqual(anchor,over,dir,['document','hierarchy','asset','branch']);assert.notDeepEqual(bytes(anchor,dir,'pixels'),bytes(over,dir,'pixels'));
 actions.overrideOff=await temporary(false);const restored=await put('override-off');rawEqual(anchor,restored,dir);
 for(let i=0;i<8;i++)await state(p);await tick(p);const readback=await put('readback');unchanged(restored,readback,dir);
 // Existing buttons and focus route unchanged: Undo→Redo→Find.
 await goTab(p,'tab-tree',view);await tabTo(p,'undo-edit');await p.keyboard.press('Tab');const next=await focus(p);assert.equal(next.id,'redo-edit');await p.keyboard.press('Tab');const find=await focus(p);assert.equal(find.id,'hierarchy-find');actions.tabOrder={next,find};
 await goTab(p,'tab-inspector',view);await goTab(p,'tab-tree',view);const tabs=await put('tab-only');unchanged(restored,tabs,dir);
 const pending=p.waitForEvent('download'),e0=await p.evaluate(()=>window.__r97Clicks.length);await p.locator('#export-glb').scrollIntoViewIfNeeded();if(view==='mobile')await p.locator('#export-glb').tap();else await p.locator('#export-glb').click();
 const dl=await pending;assert.equal(await dl.failure(),null);assert.equal(dl.suggestedFilename(),'Tria-Studio-local-asset.glb');const file=view+'-whole.download.glb';await dl.saveAs(path.join(dir,file));const db=REG(path.join(dir,file));assert.deepEqual(db,bytes(anchor,dir,'asset'));
 const events=await p.evaluate(n=>window.__r97Clicks.slice(n),e0);assert(events.length===1&&events[0].id==='export-glb'&&events[0].trusted);downloads.push({file,...pair(db),event:events[0],filename:dl.suggestedFilename()});const ex=await put('exported');unchanged(restored,ex,dir);
 actions.cancelled=await fileChooser(p,view,[]);const cancelled=await put('cancelled');unchanged(restored,cancelled,dir);
 actions.rejected=await fileChooser(p,view,[{name:'r97-invalid.glb',mimeType:'model/gltf-binary',buffer:Buffer.from('invalid GLB')}]);await p.waitForFunction(()=>!busy&&document.getElementById('local-import-problem-message')?.textContent.includes('Could not load asset'));
 const rejected=await put('rejected');unchanged(restored,rejected,dir);
 actions.deny=await p.evaluate(id=>{const before=JSON.parse(studio.selected_local_translation_json()),r=studio.apply_selected_local_translation(id+1000000,...before.translation);return {before,result:r}},ids[0]);assert.equal(actions.deny.result,false);
 await tick(p);const denied=await put('denied');unchanged(restored,denied,dir);
 await goTab(p,'tab-inspector',view);actions.noopDraft=[];for(let i=0;i<TIDS.length;i++)actions.noopDraft.push(await typeField(p,view,TIDS[i],[-.375,0,0][i]));const nd=await put('unchanged-draft');unchanged(restored,nd,dir);
 actions.noop=await button(p,view,'apply-local-translation',false);const noop=await put('unchanged-apply');unchanged(restored,noop,dir);
 actions.branch=await edit(p,view,TIDS,[-.25,0,0],'apply-local-translation');const branch=await put('branch');assert.deepEqual(branch.state.legacy.translation.translation,[-.25,0,0]);assert.notDeepEqual(bytes(branch,dir,'asset'),bytes(anchor,dir,'asset'));
 actions.emptyRedo=await hierarchyAction(p,view,'redo-edit',false);unchanged(branch,await put('empty-redo'),dir);
 actions.tombstone=await hierarchyAction(p,view,'hide-selected');const tomb=await put('tombstone');assert.deepEqual(tomb.state.tree.map(n=>n.name),[RIGHT]);assert(!tomb.state.nativeName);
 await undo('undo-tombstone-cleared');actions.reselected=await select(p,view,0);rawEqual(await put('undo-tombstone'),branch,dir);
 rawEqual(await undo('undo-branch'),ren,dir);rawEqual(await undo('undo-name'),tr,dir);rawEqual(await undo('undo-all'),selected,dir);
 actions.emptyUndo=await hierarchyAction(p,view,'undo-edit',false);unchanged(caps['undo-all'],await put('empty-undo'),dir);
 rawEqual(await redo('redo-translate'),tr,dir);rawEqual(await redo('redo-name'),ren,dir);rawEqual(await redo('redo-branch'),branch,dir);const ret=await redo('redo-tombstone');rawEqual(ret,tomb,dir);assert.equal(ret.state.nativeName,'');assert.equal(ret.state.picked,'—');assert(ret.state.tree.every(n=>!n.selected)&&!ret.state.gizmo.hasTarget);assert.equal(ret.state.legacy.branch.nodeId,null);
 actions.fresh=await load(p,view,wire);const fresh=await put('fresh'),freshIds=uid(fresh.state);assert(freshIds[0]>ids[1]);rawEqual(local,fresh,dir,['pixels','document','asset']);actions.freshLeft=await select(p,view,0);const freshSel=await put('fresh-selected');rawEqual(selected,freshSel,dir,['pixels','document','asset','branch']);
 actions.show=await inspectorAction(p,view,'gizmo-visible');const gr=await put('gizmo-ready');assert(gr.state.gizmo.visible&&gr.state.gizmo.hasTarget);
 actions.cancelGesture=await gesture(p,c,view,dir,gr,put,'gizmo-held','gizmo-cancelled',false);
 actions.hide=await inspectorAction(p,view,'gizmo-visible');rawEqual(freshSel,await put('gizmo-hidden'),dir);
 actions.show2=await inspectorAction(p,view,'gizmo-visible');const gr2=await put('gizmo-ready2');
 actions.commitGesture=await gesture(p,c,view,dir,gr2,put,'gizmo-held2','gizmo-committed',true);
 actions.hide2=await inspectorAction(p,view,'gizmo-visible');const gh2=await put('gizmo-hidden2');assert.notDeepEqual(bytes(freshSel,dir,'asset'),bytes(gh2,dir,'asset'));
 rawEqual(await undo('gizmo-undone'),freshSel,dir);
 await goTab(p,'tab-scenes',view);const old=(await state(p)).serial;const preset=p.locator('#choices button').first();await preset.scrollIntoViewIfNeeded();if(view==='mobile')await preset.tap();else await preset.click();await waitFrame(p,0,old);await tick(p);const switched=await put('switched');assert(!switched.state.staticExport);
 assert.deepEqual(Object.keys(caps),ROWS);return {view,w,h,want,ids,freshIds,caps,actions,downloads,skip}
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});return await p.evaluate(({view,w,h,STATUS})=>({view,w,h,count:document.querySelectorAll('#'+STATUS).length,hidden:!document.getElementById(STATUS)?.getClientRects().length,treeHidden:document.getElementById('pane-tree').hidden,skipHidden:document.getElementById('studio-skip-viewport').hidden}),{view,w,h,STATUS})}finally{await c.close()}}
async function main(){
 assert.equal(process.argv.length,8);const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),fb=REG(path.join(T,'scripts/r97-studio-history-preview/fixtures.json')),f=JSON.parse(fb),wire=Buffer.from(f.wire.base64,'base64');assert.equal(f.schema,'tria-r97-history-preview-authored-wire-v1');assert.deepEqual(pair(wire),{bytes:f.wire.bytes,sha256:f.wire.sha256});
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,wire,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);assert.equal(require('playwright/package.json').version,'1.62.1');console.log(JSON.stringify({schema:'tria-r97-studio-history-preview-v1',redoSelectionContract:REDO_SELECTION_CONTRACT,scope:SCOPE,source,targetPassed,fixtureSource:pair(fb),wire:pair(wire),browser:browser.version(),playwright:'1.62.1',lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R97_HISTORY_PREVIEW_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
