// R85 test-only actual trusted viewport interruption observer.
// Common exact provenance/capture/navigation functions copied from the admitted R84 fixture by generator.
// R85 test-only: source-bound trusted viewport interruption, static local geometry only.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual Studio trusted viewport interruption of selected static local GLB gizmo drag; exact cancellation preserves redo, ordinary release one history, no physics rollback or GPU claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r85_gizmo_cancel_tests.rs','scripts/r85-studio-gizmo-cancel/cancel-browser.cjs','scripts/r85-studio-gizmo-cancel/verify-cancel.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r85_gizmo_cancel_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r85-studio-build-origin-v1');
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
  window.__r85FileSelections=[];window.__r85FindEvents=[];window.__r85PointerEvents=[];
  document.addEventListener('click',e=>{const x=e.target.closest('#hierarchy-find-prev,#hierarchy-find-next');if(x)window.__r85FindEvents.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r85FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const t of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture']){
   document.addEventListener(t,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r85PointerEvents.push({type:t,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
  }
  document.addEventListener('keydown',e=>{if(e.target.id==='viewport'&&e.key==='Escape')window.__r85PointerEvents.push({type:'keydown',key:e.key,target:e.target.id,trusted:e.isTrusted})},true);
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

const NAMES=['R85CancelParent','R85CancelChild'];
const ASSET='r85-gizmo-cancel.glb',GROUP='hierarchy-find-controls',INPUT='hierarchy-find',STATUS='hierarchy-find-status',PREV='hierarchy-find-prev',NEXT='hierarchy-find-next';
async function state(p){
 const a=await p.evaluate(({group,input,status,prev,next})=>{
  const g=id=>document.getElementById(id),gr=g(group),field=g(input),st=g(status),pb=g(prev),nb=g(next);
  const ctl=x=>{if(!x)return null;const r=x.getBoundingClientRect();return {id:x.id,tag:x.tagName,type:x.type,value:x.value,text:x.textContent.trim(),disabled:x.disabled,tabIndex:x.tabIndex,ariaDisabled:x.getAttribute('aria-disabled'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:{x:r.x,y:r.y,w:r.width,h:r.height}}};
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,scope:g('mat-override-scope').textContent,
   undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),clips:JSON.parse(studio.clips_json()),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),local:JSON.parse(studio.selected_local_translation_json()),
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,level:x.getAttribute('aria-level'),label:x.lastElementChild.textContent,labelChildren:x.lastElementChild.childElementCount})),
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,visible:!!gr?.getClientRects().length,
    input:ctl(field),inputLabels:field?[...field.labels].map(x=>x.textContent.trim()):null,status:st?{role:st.getAttribute('role'),text:st.textContent.trim(),live:st.getAttribute('aria-live')}:null,prev:ctl(pb),next:ctl(nb)}};
 },{group:GROUP,input:INPUT,status:STATUS,prev:PREV,next:NEXT});return {...a,active:await focus(p)};
}
function authored(s){
 assert.deepEqual(s.tree.map(n=>n.name),NAMES);assert.deepEqual(s.tree.map(n=>n.depth),[0,1]);assert(s.tree.every(n=>n.visible));
 const ids=s.tree.map(n=>n.id);assert(ids[0]>0&&ids[1]>ids[0]&&ids.every(Number.isSafeInteger));
 assert.deepEqual(s.hierarchy.map(x=>x.id),ids);assert.deepEqual(s.hierarchy.map(x=>x.label),NAMES);
 assert(s.hierarchy.every(x=>x.labelChildren===0));assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);return ids;
}
function stable(a,b,{selection=true,history=true}={}){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['gizmo','tree','nativeName','picked','scope'])assert.deepEqual(a[k],b[k],k);
 assert.deepEqual(a.hierarchy.map(({tabIndex,...x})=>x),b.hierarchy.map(({tabIndex,...x})=>x));
}
function controls(s,want,query='',count=0){
 const c=s.controls;if(!want){assert.equal(c.group,false);assert.deepEqual([c.input,c.status,c.prev,c.next],[null,null,null,null]);return}
 assert(c.group&&!c.hidden&&c.visible&&c.role==='group'&&c.label==='Find in hierarchy');
 assert(c.input&&c.input.tag==='INPUT'&&c.input.type==='search'&&!c.input.disabled&&c.input.value===query&&c.input.describedBy?.split(/\s+/).includes(STATUS));
 assert.deepEqual(c.inputLabels,['Find in hierarchy']);assert(c.status?.role==='status'&&c.status.live==='polite');
 assert(new RegExp('(?:^|\\D)'+count+' match'+(count===1?'':'es')+'(?:$|\\W)','i').test(c.status.text),c.status);
 for(const [x,id,label] of [[c.prev,PREV,'Previous match'],[c.next,NEXT,'Next match']]){
  assert(x&&x.tag==='BUTTON'&&x.type==='button'&&x.id===id&&x.text===label&&x.describedBy?.split(/\s+/).includes(STATUS));
  if(count===0)assert(x.disabled||x.tabIndex===-1&&x.ariaDisabled==='true');else assert(!x.disabled&&x.tabIndex===0&&x.ariaDisabled!=='true');
 }
}
function noChange(a,b,dir){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,dir)}
function selected(s,id,name){assert.deepEqual(s.tree.filter(n=>n.selected).map(n=>n.id),[id]);assert.equal(s.nativeName,name);assert.equal(s.picked,name);assert.equal(s.hierarchy.find(n=>n.id===id).tabIndex,0);assert(s.scope.startsWith('Selected node: '+name+'. '))}
async function select(p,view,index){
 await goTab(p,'tab-tree',view);const b=await state(p),node=b.tree[index];assert(node.visible&&Number.isSafeInteger(node.id)&&node.id>=0);
 if(view==='mobile')await p.locator('#tree > [role=treeitem]').nth(index).tap();
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');for(let i=0;i<index;i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,node.id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter')}
 await waitFrame(p,b.scene,b.serial);await tick(p);const s=await state(p);selected(s,node.id,node.name);
 if(view==='desktop')assert.equal(s.active.nodeId,node.id);return {index,id:node.id,name:node.name,focus:s.active,activation:view==='mobile'?'touch':'keyboard'};
}
function focusTarget(a,id){assert.equal(a.id,id);assert(a.focusVisible&&a.documentHasFocus);assert(a.rect.w>=44&&a.rect.h>=44&&a.rect.x>=-1&&a.rect.y>=-1&&a.rect.x+a.rect.w<=a.viewport[0]+1&&a.rect.y+a.rect.h<=a.viewport[1]+1,a)}
async function reach(p,view,id,reverse=false){
 const q=p.locator('#'+id);if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);const screen=p.viewportSize();assert(r.x+r.width/2>=0&&r.x+r.width/2<=screen.width&&r.y+r.height/2>=0&&r.y+r.height/2<=screen.height);return r}
 const f=await focus(p);if(f.id!==id)await tabTo(p,id,reverse);const a=await focus(p);focusTarget(a,id);return {x:a.rect.x,y:a.rect.y,width:a.rect.w,height:a.rect.h};
}
async function downloadPair(p,dir,view,prefix,base,counter){
 const rows=[];for(const [id,ext,k] of [['export-json','json','document'],['export-glb','glb','asset']]){
  if(view==='desktop'){const f=await focus(p);if(f.id!==id)await tabTo(p,id,id==='export-json');}
  const before=await state(p),n=counter.count,pending=p.waitForEvent('download');
  if(view==='mobile')await p.locator('#'+id).tap();else await p.keyboard.press('Enter');
  const x=await pending,file=view+'-'+prefix+'-download.'+ext;assert.equal(x.suggestedFilename(),'Tria-Studio-local-asset.'+ext);
  await x.saveAs(path.join(dir,file));assert.equal(await x.failure(),null);const b=REG(path.join(dir,file));assert.deepEqual(b,bytes(base,dir,k));assert.equal(counter.count,n+1);
  const after=await state(p);stable(before,after);assert.equal(before.serial,after.serial);rows.push({id,file,filename:x.suggestedFilename(),activation:view==='mobile'?'touch':'keyboard',before,after,...pair(b)});
 }return rows;
}
async function capture(p,dir,stem){
 await tick(p);await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const encode=v=>{let raw='';for(let i=0;i<v.length;i+=16384)raw+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(raw)};
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:encode(b),doc:studio.export_scene_json(),glb:studio.can_export_static_glb()?encode(studio.export_static_glb()):null};
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);assert(Number.isSafeInteger(s.serial)&&s.serial>0&&s.backend==='CPU · Rust/WASM'&&s.engine==='cpu');const b=Buffer.from(f.raw,'base64'),doc=Buffer.from(f.doc,'utf8');assert.equal(b.length,f.w*f.h*4);assert(b.some((x,i)=>x!==b[i%4]));
 const pixels={file:stem+'.rgba',w:f.w,h:f.h,serial:f.serial,...pair(b)},document={file:stem+'.json',...pair(doc)};
 const glb=f.glb===null?null:Buffer.from(f.glb,'base64'),asset=glb===null?null:{file:stem+'.glb',...pair(glb)};
 const rows=[[pixels,b],[document,doc]];if(asset)rows.push([asset,glb]);
 for(const [r,v] of rows)fs.writeFileSync(path.join(dir,r.file),v,{flag:'wx'});
 return {state:s,pixels,document,asset};
}
function bytes(a,dir,k){return a[k]===null?null:REG(path.join(dir,a[k].file))}
function rawEqual(a,b,dir,{pixels=true}={}){for(const k of ['pixels','document','asset'])if(k!=='pixels'||pixels)assert.deepEqual(bytes(a,dir,k),bytes(b,dir,k),k)}
async function load(p,view,glb,name=ASSET){
 const b=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r85FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r85FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r85FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
 await waitFrame(p,10,b.serial);await tick(p);return f;
}
async function goTab(p,id,view){
 const current=await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id),ids=['tab-scenes','tab-inspector','tab-tree'];
 if(view==='mobile'){await p.locator('#'+id).tap();assert.equal((await state(p)).tab,id);return}
 const from=ids.indexOf(current),to=ids.indexOf(id);assert(from>=0&&to>=0);
 let f=await focus(p);if(f.id!==current)await tabTo(p,current,f.path.includes('aside')&&f.id!==SKIP);
 for(let i=from;i!==to;i+=from<to?1:-1)await p.keyboard.press(from<to?'ArrowRight':'ArrowLeft');
 assert.equal((await focus(p)).id,id);assert.equal((await state(p)).tab,id);
}
async function history(p,view,id){
 await goTab(p,'tab-tree',view);const b=await state(p);
 if(view==='mobile')await p.locator('#'+id).tap();else{await tabTo(p,id);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);await tick(p);const a=await state(p);if(view==='desktop')assert.equal(a.active.id,id);return {id,activation:view==='mobile'?'touch':'keyboard',focus:a.active};
}

async function typeQuery(p,view,value){
 await goTab(p,'tab-tree',view);
 const rect=await reach(p,view,INPUT,false);
 if(view==='mobile')await p.locator('#'+INPUT).tap();
 assert.equal((await focus(p)).id,INPUT);await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');if(value)await p.keyboard.insertText(value);
 assert.equal(await p.locator('#'+INPUT).inputValue(),value);await tick(p);
 const f=await focus(p);assert.equal(f.id,INPUT);return {rect,focus:f};
}
async function jump(p,view,id,expect){
 const active=await focus(p),rect=await reach(p,view,id,active.nodeId!==null);
 const n=await p.evaluate(()=>window.__r85FindEvents.length);
 if(view==='mobile')await p.locator('#'+id).tap();else await p.keyboard.press('Enter');
 await tick(p);const ev=await p.evaluate(n=>window.__r85FindEvents.slice(n),n);assert.equal(ev.length,1);assert(ev[0].trusted&&ev[0].id===id);assert.equal(ev[0].detail===0,view==='desktop');
 const f=await focus(p);assert.equal(f.nodeId,expect);assert(f.documentHasFocus);if(view==='desktop')assert(f.focusVisible);
 assert(f.rect.w>=44&&f.rect.h>=44&&f.rect.x+f.rect.w/2>=0&&f.rect.x+f.rect.w/2<=f.viewport[0]&&f.rect.y+f.rect.h/2>=0&&f.rect.y+f.rect.h/2<=f.viewport[1]&&f.scrollWidth<=f.viewport[0]+1,f);
 const s=await state(p);assert.deepEqual(s.hierarchy.filter(x=>x.tabIndex===0).map(x=>x.id),[expect]);
 return {id,rect,event:ev[0],focus:f,expected:expect};
}
async function activateFocused(p,view,id){
 const b=await state(p);assert.equal(b.active.nodeId,id);
 if(view==='desktop')await p.keyboard.press('Enter');
 else await p.locator('#tree > [data-node-id="'+id+'"]').tap();
 await waitFrame(p,10,b.serial);await tick(p);return state(p);
}
async function checkLegacyTab(p,view){
 await goTab(p,'tab-tree',view);
 await tabTo(p,'clear-pick');await p.keyboard.press('Tab');const row=await focus(p);assert(row.nodeId!==null&&row.focusVisible);
 await p.keyboard.press('Tab');const next=await focus(p);assert.equal(next.tag,'SUMMARY');assert(next.focusVisible);
 await p.keyboard.press('Shift+Tab');const ret=await focus(p);assert.equal(ret.nodeId,row.nodeId);
 await p.keyboard.press('Shift+Tab');const clear=await focus(p);assert.equal(clear.id,'clear-pick');return {row,next,ret,clear};
}

const BEFORE=[.75,.125,0], EDITED=[.75,.375,0];
const ROUTES={desktop:['escape','lostcapture','normal'],mobile:['cancel','foreign','normal']};
const COMMON_CAPS=['baseline','history-edited','prior','visible','moved','interrupt','terminal','hidden','history-check','history-return'];
function stateAt(s,id,visible){
 assert.equal(s.scene,10);assert(s.staticExport&&!s.playing&&!s.busy);assert.deepEqual(s.clips,[]);
 assert.deepEqual(authored(s).slice(1),[id]);
 assert.deepEqual(s.tree.filter(n=>n.selected).map(n=>n.id),[id]);assert.equal(s.nativeName,NAMES[1]);assert.equal(s.picked,NAMES[1]);
 assert.deepEqual(s.gizmo,{mode:'Translate',requestedSpace:'World',effectiveSpace:'World',visible,hasTarget:true});
 assert.equal(s.local.nodeId,String(id));assert(s.local.translation.every(Number.isFinite));
}
function historyAt(s,undo,redo){assert.deepEqual([s.undo,s.redo],[undo,redo])}
function editedOnly(a,b,dir){
 stable(a.state,b.state,{selection:false,history:false});assert.deepEqual(a.state.tree,b.state.tree);assert.equal(a.state.nativeName,b.state.nativeName);assert.equal(a.state.picked,b.state.picked);assert.equal(a.state.scope,b.state.scope);
 const aj=JSON.parse(bytes(a,dir,'document')),bj=JSON.parse(bytes(b,dir,'document'));
 assert.deepEqual(aj.nodes[1].translation,a.state.local.translation);assert.deepEqual(bj.nodes[1].translation,b.state.local.translation);
 assert.notDeepEqual(aj.nodes[1].translation,bj.nodes[1].translation);
 aj.nodes[1].translation=bj.nodes[1].translation;
 assert.deepEqual(aj,bj);assert.notDeepEqual(bytes(a,dir,'asset'),bytes(b,dir,'asset'));
}
function sameScene(a,b,dir){rawEqual(a,b,dir,{pixels:false});assert.deepEqual(a.state.local,b.state.local)}
function displaced(a,b,dir){
 editedOnly(a,b,dir);const x=a.state.local.translation,y=b.state.local.translation;
 assert(Math.abs(x[0]-y[0])<=1e-6&&Math.abs(x[2]-y[2])<=1e-6);assert(Math.abs(y[1]-x[1])>.01);
}
async function activateControl(p,view,id,reverse=false){
 const q=p.locator('#'+id);
 if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);await q.tap()}
 else{const f=await focus(p);if(f.id!==id)await tabTo(p,id,reverse);await p.keyboard.press('Enter')}
 await tick(p);
}
async function applyHistoryEdit(p,view){
 await goTab(p,'tab-inspector',view);
 const q=p.locator('#local-position-y');await q.scrollIntoViewIfNeeded();
 if(view==='mobile')await q.tap();else await tabTo(p,'local-position-y');
 assert.equal((await focus(p)).id,'local-position-y');await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');await p.keyboard.type('0.375');
 assert.equal(await q.inputValue(),'0.375');const b=await state(p);await activateControl(p,view,'apply-local-translation');await waitFrame(p,10,b.serial);
}
async function gizmoVisible(p,view,visible){
 await goTab(p,'tab-inspector',view);const b=await state(p);assert.equal(b.gizmo.visible,!visible);
 await activateControl(p,view,'gizmo-visible');await waitFrame(p,10,b.serial);assert.equal((await state(p)).gizmo.visible,visible);
}
async function pointPair(p,dir,prior){
 const doc=JSON.parse(bytes(prior,dir,'document')),points=await p.evaluate(d=>{
  const r=document.getElementById('viewport').getBoundingClientRect(),cam=d.camera;
  const sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),
   cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{let len=Math.hypot(...a);return a.map(v=>v/len)};
  const local=d.nodes[1].translation,origin=[-.75+2*local[0],local[1],local[2]],
   length=Math.max(.25,Math.min(10,Math.hypot(...sub(cam.eye,origin))*.18)),
   front=unit(sub(cam.target,cam.eye)),right=unit(cross(front,cam.up)),up=cross(right,front),t=Math.tan(cam.fov_y/2);
  const toScreen=k=>{const v=[origin[0],origin[1]+length*k,origin[2]],q=sub(v,cam.eye),z=dot(q,front),x=dot(q,right)/(z*t*cam.aspect),y=dot(q,up)/(z*t);
   return {x:r.x+(x+1)*r.width/2,y:r.y+(1-y)*r.height/2,ndc:[x,y]};};
  const start=toScreen(.65),end=toScreen(1.05),foreign={x:end.x+12,y:end.y+15},foreignEnd={x:end.x+23,y:end.y-24};
  return {start,end,foreign,foreignEnd,rect:{x:r.x,y:r.y,w:r.width,h:r.height},size:[innerWidth,innerHeight],
   hits:[start,end,foreign,foreignEnd].map(a=>document.elementFromPoint(a.x,a.y)?.tagName)};
 },doc);
 assert(points.start.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1));assert(points.end.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1));
 assert(points.hits[0]==='CANVAS'&&points.hits[1]==='CANVAS',points);
 for(const v of [points.start,points.end])assert(v.x>=0&&v.y>=0&&v.x<points.size[0]&&v.y<points.size[1]);
 assert(Math.hypot(points.start.x-points.end.x,points.start.y-points.end.y)>4);
 return points;
}
const touch=(cdp,type,points)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points.map(([id,p])=>({id,x:p.x,y:p.y,radiusX:2,radiusY:2,force:.8}))});
async function events(p,n){return p.evaluate(n=>window.__r85PointerEvents.slice(n),n)}
async function eventCount(p){return p.evaluate(()=>window.__r85PointerEvents.length)}
async function captureOwner(p,id){return p.evaluate(id=>document.getElementById('viewport').hasPointerCapture(id),id)}
function typedPointer(events,type,id,pointerType){return events.some(e=>e.type===type&&e.id===id&&e.trusted===true&&e.pointerType===pointerType)}
async function route(p,c,dir,view,kind,glb,counter,first){
 const prefix=view+'-'+kind,caps={},actions={},downloads=[],put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,prefix+'-'+n)};
 const file=await load(p,view,glb);await goTab(p,'tab-tree',view);const unselected=await state(p),ids=authored(unselected),id=ids[1];
 assert.equal(unselected.nativeName,'');assert(!unselected.undo&&!unselected.redo);assert.deepEqual(unselected.gizmo,{mode:'Translate',requestedSpace:'World',effectiveSpace:'World',visible:false,hasTarget:false});
 if(first){
  const legacyTab=await checkLegacyTab(p,view);actions.legacyTab=legacyTab;
  const local=await put('search-before');actions.query=await typeQuery(p,view,NAMES[1]);const typed=await put('search-query');controls(typed.state,true,NAMES[1],1);noChange(local,typed,dir);
  actions.searchJump=await jump(p,view,NEXT,id);const jumped=await put('search-jump');noChange(local,jumped,dir);
  await activateFocused(p,view,id);
 }else await select(p,view,1);
 const baseline=await put('baseline');stateAt(baseline.state,id,false);historyAt(baseline.state,false,false);assert.deepEqual(baseline.state.local.translation,BEFORE);
 if(first)downloads.push(...await downloadPair(p,dir,view,kind+'-before',baseline,counter));
 await applyHistoryEdit(p,view);const edited=await put('history-edited');stateAt(edited.state,id,false);historyAt(edited.state,true,false);assert.deepEqual(edited.state.local.translation,EDITED);editedOnly(baseline,edited,dir);assert.notDeepEqual(bytes(baseline,dir,'pixels'),bytes(edited,dir,'pixels'));
 actions.preUndo=await history(p,view,'undo-edit');const prior=await put('prior');stateAt(prior.state,id,false);historyAt(prior.state,false,true);rawEqual(baseline,prior,dir);
 await gizmoVisible(p,view,true);const visible=await put('visible');stateAt(visible.state,id,true);historyAt(visible.state,false,true);sameScene(prior,visible,dir);assert.notDeepEqual(bytes(prior,dir,'pixels'),bytes(visible,dir,'pixels'));
 await p.locator('#viewport').scrollIntoViewIfNeeded();const pp=await pointPair(p,dir,prior),n=await eventCount(p);
 actions.points=pp;const cdp=view==='mobile'?await c.newCDPSession(p):null;
 if(view==='desktop'){await p.mouse.move(pp.start.x,pp.start.y);await p.mouse.down()}else await touch(cdp,'touchStart',[[11,pp.start]]);
 await tick(p);
 const began=await events(p,n),downs=began.filter(e=>e.type==='pointerdown'&&e.trusted&&e.target==='CANVAS');
 assert.equal(downs.length,1,began);const owner=downs[0].id,pointerType=view==='mobile'?'touch':'mouse';
 assert(downs[0].pointerType===pointerType&&Number.isInteger(owner)&&await captureOwner(p,owner));
 assert.equal((await focus(p)).id,'viewport');actions.owner={id:owner,type:pointerType,down:downs[0],captureAtStart:true};
 if(view==='desktop')await p.mouse.move(pp.end.x,pp.end.y,{steps:3});else await touch(cdp,'touchMove',[[11,pp.end]]);
 await waitFrame(p,10,visible.state.serial);
 const moved=await put('moved');assert(moved.state.serial>visible.state.serial);stateAt(moved.state,id,true);historyAt(moved.state,false,true);displaced(prior,moved,dir);assert.notDeepEqual(bytes(visible,dir,'pixels'),bytes(moved,dir,'pixels'));
 assert(typedPointer(await events(p,n),'pointermove',owner,pointerType));
 let wrong=moved,foreign=null;
 if(kind==='foreign'){
  assert(pp.hits[2]==='CANVAS'&&pp.hits[3]==='CANVAS');for(const v of [pp.foreign,pp.foreignEnd])assert(v.x>=0&&v.y>=0&&v.x<pp.size[0]&&v.y<pp.size[1]);
  const f0=await eventCount(p);await touch(cdp,'touchStart',[[11,pp.end],[22,pp.foreign]]);await tick(p);
  const second=(await events(p,f0)).filter(e=>e.type==='pointerdown'&&e.trusted&&e.pointerType==='touch'&&e.id!==owner);
  assert.equal(second.length,1);foreign=second[0].id;assert(await captureOwner(p,owner));const foreignCapture=await captureOwner(p,foreign);const f1=await eventCount(p);
  await touch(cdp,'touchMove',[[11,pp.end],[22,pp.foreignEnd]]);await tick(p);const ev=await events(p,f1);
  assert(typedPointer(ev,'pointermove',foreign,'touch'));assert(ev.filter(e=>e.type==='pointermove'&&e.id===owner).every(e=>Math.abs(e.x-pp.end.x)<1&&Math.abs(e.y-pp.end.y)<1),ev);
  wrong=await put('foreign');stateAt(wrong.state,id,true);historyAt(wrong.state,false,true);assert(await captureOwner(p,owner));actions.foreign={id:foreign,down:second[0],moves:ev,ownerCapture:true,foreignCapture};
 }
 if(kind==='escape'){
  const k0=await eventCount(p);await p.keyboard.press('Escape');await tick(p);
  const k=(await events(p,k0)).filter(e=>e.type==='keydown'&&e.key==='Escape');assert.equal(k.length,1);assert(k[0].trusted&&k[0].target==='viewport');actions.escape=k[0];
 }else if(kind==='lostcapture'){
  assert(await captureOwner(p,owner));const lost0=await eventCount(p);
  await p.evaluate(id=>{const v=document.getElementById('viewport');if(!v.hasPointerCapture(id))throw Error('owner capture missing');v.releasePointerCapture(id)},owner);
  await p.mouse.move(pp.end.x,pp.end.y);await tick(p);
  const ev=await events(p,lost0);assert(typedPointer(ev,'lostpointercapture',owner,'mouse')&&!await captureOwner(p,owner),ev);actions.platformRelease={owner,events:ev};
 }else if(kind==='cancel'||kind==='foreign'){
  const lost0=await eventCount(p);await touch(cdp,'touchCancel',[]);await tick(p);
  const ev=await events(p,lost0);assert(typedPointer(ev,'pointercancel',owner,'touch'),ev);
  if(foreign!==null)assert(typedPointer(ev,'pointercancel',foreign,'touch'),ev);actions.touchCancel=ev;
 }else{
  if(view==='desktop')await p.mouse.up();else await touch(cdp,'touchEnd',[]);await tick(p);
 }
 const interrupted=await put('interrupt');stateAt(interrupted.state,id,true);
 if(kind==='escape'||kind==='lostcapture')await p.mouse.up();
 await tick(p);if(cdp)await cdp.detach();
 const terminal=await put('terminal');stateAt(terminal.state,id,true);
 const observed=kind!=='normal'&&bytes(terminal,dir,'document').equals(bytes(prior,dir,'document'));
 if(kind==='normal'){sameScene(moved,terminal,dir);historyAt(terminal.state,true,false)}
 else if(observed){
  sameScene(prior,interrupted,dir);sameScene(prior,terminal,dir);historyAt(interrupted.state,false,true);historyAt(terminal.state,false,true);
  if(foreign!==null)rawEqual(moved,wrong,dir);
   if(kind==='escape'||kind==='lostcapture'){assert.equal(terminal.state.serial,interrupted.state.serial);rawEqual(interrupted,terminal,dir);}
 }else{
  if(foreign!==null){assert(actions.foreign.foreignCapture===true);displaced(prior,wrong,dir);assert.notDeepEqual(bytes(moved,dir,'document'),bytes(wrong,dir,'document'))}
  sameScene(wrong,terminal,dir);sameScene(wrong,interrupted,dir);historyAt(terminal.state,true,false);
  if(kind==='escape')historyAt(interrupted.state,false,true);else historyAt(interrupted.state,true,false);
 }
 actions.pointerEvents=await events(p,n);assert(actions.pointerEvents.every(e=>e.trusted));
 if(kind==='normal'||kind==='escape'||kind==='lostcapture')assert(typedPointer(actions.pointerEvents,'pointerup',owner,pointerType));
 assert(!await captureOwner(p,owner));if(foreign!==null)assert(!await captureOwner(p,foreign));
 await gizmoVisible(p,view,false);const hidden=await put('hidden');stateAt(hidden.state,id,false);sameScene(terminal,hidden,dir);
 if(observed){historyAt(hidden.state,false,true);rawEqual(prior,hidden,dir)}else{historyAt(hidden.state,true,false);displaced(prior,hidden,dir);assert.notDeepEqual(bytes(prior,dir,'pixels'),bytes(hidden,dir,'pixels'))}
 actions.historyCheck=await history(p,view,observed?'redo-edit':'undo-edit');const hc=await put('history-check');stateAt(hc.state,id,false);
 if(observed){historyAt(hc.state,true,false);rawEqual(edited,hc,dir)}else{historyAt(hc.state,false,true);rawEqual(prior,hc,dir)}
 actions.historyReturn=await history(p,view,observed?'undo-edit':'redo-edit');const hr=await put('history-return');stateAt(hr.state,id,false);
 if(observed){historyAt(hr.state,false,true);rawEqual(prior,hr,dir)}else{historyAt(hr.state,true,false);rawEqual(hidden,hr,dir)}
 if(first)downloads.push(...await downloadPair(p,dir,view,kind+'-after',hr,counter));
 return {kind,ids,file,observed,owner,foreign,caps,actions,downloads};
}
async function lane(browser,origin,url,view,w,h,signals,glb,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);assert(skip.focusVisible);await p.keyboard.press('Enter');
  const routes=[];for(const [i,kind] of ROUTES[view].entries()){const r=await route(p,c,dir,view,kind,glb,counter,i===0);if(i)assert(r.ids[0]>routes.at(-1).ids[1]);routes.push(r)}
  const desired=routes.filter(r=>r.kind!=='normal').map(r=>r.observed);assert(desired.every(x=>x===desired[0]));assert.equal(counter.count,4);
  return {view,w,h,want:desired[0],skip,routes,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});return {view,w,h,skipHidden:await p.locator('#'+SKIP).isHidden(),findHidden:await p.locator('#'+GROUP).isHidden(),gizmoHidden:await p.locator('#gizmo-controls').isHidden(),translationHidden:await p.locator('#local-translation-controls').isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET));
  assert.deepEqual(pair(glb),{bytes:1392,sha256:'826526bea081fbae7cd169a3482e39a9cc4a96c1d93cb72c60d0aede24c42f0b'});
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r85-studio-gizmo-cancel-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
