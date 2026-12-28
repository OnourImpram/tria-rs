// R87 test-only actual local visibility and retained tombstone observer.
// Exact common provenance and genuine keyboard/touch capture support from admitted R85.
// Old target is genuine missing non-destructive visibility, not an invented activation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual Studio non-destructive selected local GLB visibility, one native history command and inherited visibility, retained legacy tombstone; no GPU/renderer/physics or new SDK claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r87_local_visibility_tests.rs','scripts/r87-studio-local-visibility/visibility-browser.cjs','scripts/r87-studio-local-visibility/verify-visibility.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r87_local_visibility_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r87-studio-build-origin-v1');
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
  window.__r87FileSelections=[];window.__r87FindEvents=[];window.__r87PointerEvents=[];window.__r87VisibilityEvents=[];
  document.addEventListener('click',e=>{const x=e.target.closest('#toggle-local-visibility,#hide-selected,#apply-node-name');if(x)window.__r87VisibilityEvents.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);
  document.addEventListener('click',e=>{const x=e.target.closest('#hierarchy-find-prev,#hierarchy-find-next');if(x)window.__r87FindEvents.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r87FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const t of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture']){
   document.addEventListener(t,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r87PointerEvents.push({type:t,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
  }
  document.addEventListener('keydown',e=>{if(e.target.id==='viewport'&&e.key==='Escape')window.__r87PointerEvents.push({type:'keydown',key:e.key,target:e.target.id,trusted:e.isTrusted})},true);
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
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:encode(b),doc:studio.export_scene_json(),packet:JSON.parse(studio.export_scene_json_packet()),glb:studio.can_export_static_glb()?encode(studio.export_static_glb()):null};
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);assert(Number.isSafeInteger(s.serial)&&s.serial>0&&s.backend==='CPU · Rust/WASM'&&s.engine==='cpu');const b=Buffer.from(f.raw,'base64'),doc=Buffer.from(f.doc,'utf8');assert.equal(b.length,f.w*f.h*4);if(s.staticExport||s.scene!==10)assert(b.some((x,i)=>x!==b[i%4]));
 const pixels={file:stem+'.rgba',w:f.w,h:f.h,serial:f.serial,...pair(b)},document={file:stem+'.json',...pair(doc)};
 const glb=f.glb===null?null:Buffer.from(f.glb,'base64'),asset=glb===null?null:{file:stem+'.glb',...pair(glb)};
 const rows=[[pixels,b],[document,doc]];if(asset)rows.push([asset,glb]);
 for(const [r,v] of rows)fs.writeFileSync(path.join(dir,r.file),v,{flag:'wx'});
 assert.equal(f.packet.document,f.doc);assert(Array.isArray(f.packet.omissions));return {state:s,pixels,document,asset,omissions:f.packet.omissions};
}
function bytes(a,dir,k){return a[k]===null?null:REG(path.join(dir,a[k].file))}
function rawEqual(a,b,dir,{pixels=true}={}){for(const k of ['pixels','document','asset'])if(k!=='pixels'||pixels)assert.deepEqual(bytes(a,dir,k),bytes(b,dir,k),k)}
async function load(p,view,glb,name=ASSET){
 const b=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r87FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r87FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r87FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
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

async function checkLegacyTab(p,view){
 await goTab(p,'tab-tree',view);
 const enter=await tabTo(p,'clear-pick');assert(enter.trace.every(x=>x.id!==TOGGLE));await p.keyboard.press('Tab');const row=await focus(p);assert(row.nodeId!==null&&row.focusVisible);
 await p.keyboard.press('Tab');const next=await focus(p);assert.equal(next.tag,'SUMMARY');assert(next.focusVisible);
 await p.keyboard.press('Shift+Tab');const ret=await focus(p);assert.equal(ret.nodeId,row.nodeId);
 await p.keyboard.press('Shift+Tab');const clear=await focus(p);assert.equal(clear.id,'clear-pick');return {enter,row,next,ret,clear};
}

async function activateControl(p,view,id,reverse=false){
 const q=p.locator('#'+id);
 if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);await q.tap()}
 else{const f=await focus(p);if(f.id!==id)await tabTo(p,id,reverse);await p.keyboard.press('Enter')}
 await tick(p);
}
const NAMES=['R87VisibilityRoot','R87VisibilityBranch','R87VisibilityMesh','R87VisibilityPeer'],RENAMED='R87VisibilityPeerEdited';
const ASSET='r87-local-visibility.glb',ANIM='r87-local-visibility-animated.glb',GROUP='local-visibility-controls',STATUS='local-visibility-status',TOGGLE='toggle-local-visibility';
const COMMON=['builtin','builtin-selected','animated','animated-selected','local-unselected','legacy-before','legacy-hidden','legacy-peer','legacy-renamed','legacy-undo-name','legacy-undo-hide','legacy-restored','fresh-unselected','fresh-before'];
const DESIRED=['builtin-deny','animated-deny','no-selection-deny','hidden','wrong-id','stale-id','wrong-expected','no-op','negative-id','fractional-id','oversize-id','nan-id','infinite-id','hidden-peer','renamed','shown','undo-show','undo-name','undo-hide','redo-hide','redo-name','redo-show','root-before','all-hidden','all-hidden-denial','root-restored','nested-parent-hidden','nested-child-hidden','nested-parent-shown','nested-restored','visible-child','gizmo-ready','gizmo-held','active-drag-deny','gizmo-release','gizmo-hidden','hidden-gizmo-parent','hidden-gizmo-child','hidden-gizmo-after'];
async function state(p){
 const s=await p.evaluate(({group,status,toggle})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status),btn=g(toggle),r=btn?.getBoundingClientRect(),tree=JSON.parse(studio.scene_tree_json());
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree,name:studio.selected_name(),picked:g('picked').textContent,staticExport:studio.can_export_static_glb(),exportDisabled:g('export-glb').getAttribute('aria-disabled'),
   undo:studio.can_undo(),redo:studio.can_redo(),clips:JSON.parse(studio.clips_json()),gizmo:JSON.parse(studio.gizmo_state_json()),drag:gizmoDragging(),
   nativeRead:typeof studio.selected_local_visibility_json==='function',nativeApply:typeof studio.apply_selected_local_visibility==='function',
   visibility:typeof studio.selected_local_visibility_json==='function'?JSON.parse(studio.selected_local_visibility_json()):null,
   controls:{group:!!gr,hidden:gr?.hidden??null,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,visible:!!gr?.getClientRects().length,
   status:st?{text:st.textContent.trim(),role:st.getAttribute('role'),live:st.getAttribute('aria-live')}:null,
   button:btn?{id:btn.id,tag:btn.tagName,type:btn.type,text:btn.textContent.trim(),disabled:btn.disabled,tabIndex:btn.tabIndex,ariaDisabled:btn.getAttribute('aria-disabled'),describedBy:btn.getAttribute('aria-describedby'),rect:{x:r.x,y:r.y,w:r.width,h:r.height}}:null},
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,level:x.getAttribute('aria-level'),label:x.lastElementChild.textContent,labelChildren:x.lastElementChild.childElementCount}))};
 },{group:GROUP,status:STATUS,toggle:TOGGLE});return {...s,active:await focus(p)};
}
function stable(a,b,{visibility=true,history=true,selection=true}={}){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','address','physical','settings','clips'])assert.deepEqual(a[k],b[k],k);
 if(history)assert.deepEqual([a.undo,a.redo],[b.undo,b.redo]);
 if(selection)assert.deepEqual([a.name,a.picked,a.tree.filter(n=>n.selected).map(n=>n.id)],[b.name,b.picked,b.tree.filter(n=>n.selected).map(n=>n.id)]);
 if(visibility){for(const k of ['staticExport','exportDisabled','visibility','tree'])assert.deepEqual(a[k],b[k],k);}
}
function status(s,want,expected=null){
 const c=s.controls,flags=[s.nativeRead,s.nativeApply,c.group];
 assert(flags.every(x=>x===want));
 if(!want){assert.deepEqual([s.visibility,c.status,c.button],[null,null,null]);return}
 assert.equal(c.role,'group');assert.equal(c.label,'Local visibility');assert(!c.hidden&&c.status.role==='status'&&c.status.live==='polite');
 assert.deepEqual(s.visibility,expected);
 const b=c.button;assert(b&&b.id===TOGGLE&&b.tag==='BUTTON'&&b.type==='button'&&b.describedBy?.split(/\s+/).includes(STATUS));
 if(expected){
  assert(!b.disabled&&b.tabIndex===0&&b.ariaDisabled!=='true');
  assert.equal(b.text,expected.localVisible?'Hide in place':'Show in place');
  if(expected.localVisible&&!expected.effectiveVisible)assert(/hidden by (?:an? )?ancestor/i.test(c.status.text));
  else if(!expected.localVisible)assert(/hidden/i.test(c.status.text));else assert(/visible/i.test(c.status.text));
  if(c.visible)assert(b.rect.w>=44&&b.rect.h>=44,b);
 }else assert(b.disabled||b.tabIndex===-1&&b.ariaDisabled==='true');
}
const vis=(id,localVisible,effectiveVisible)=>({nodeId:String(id),localVisible,effectiveVisible});
function authored(s,ids=null,own=[true,true,true,true],name=NAMES[3]){
 const names=[...NAMES.slice(0,3),name];assert.deepEqual(s.tree.map(x=>x.name),names);assert.deepEqual(s.tree.map(x=>x.depth),[0,1,2,1]);assert.deepEqual(s.tree.map(x=>x.visible),own);
 const found=s.tree.map(x=>x.id);assert(found[0]>0&&found.every((x,i)=>Number.isSafeInteger(x)&&(!i||x>found[i-1])));
 if(ids)assert.deepEqual(found,ids);
 assert.deepEqual(s.hierarchy.map(x=>x.id),found);assert(s.hierarchy.every(x=>x.labelChildren===0));assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);return found;
}
function chosen(s,id,name){
 assert.deepEqual(s.tree.filter(x=>x.selected).map(x=>x.id),[id]);assert.equal(s.name,name);assert.equal(s.picked,name);
 assert.equal(s.hierarchy.find(x=>x.id===id).tabIndex,0);
}
function histories(s,undo,redo){assert.deepEqual([s.undo,s.redo],[undo,redo])}
async function select(p,view,index){
 await goTab(p,'tab-tree',view);const b=await state(p),node=b.tree[index];assert(Number.isSafeInteger(node.id)&&node.id>=0);
 if(view==='mobile')await p.locator('#tree > [role=treeitem]').nth(index).tap();
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');for(let i=0;i<index;i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,node.id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter');}
 await waitFrame(p,b.scene,b.serial);await tick(p);const s=await state(p);chosen(s,node.id,node.name);
 if(view==='desktop')assert.equal(s.active.nodeId,node.id);return {index,id:node.id,name:node.name,focus:s.active,activation:view==='mobile'?'touch':'keyboard'};
}
function noChange(a,b,dir){stable(a.state,b.state);assert.deepEqual(a.state.gizmo,b.state.gizmo);assert.equal(a.state.drag,b.state.drag);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,dir)}
function documentDelta(a,b,dir,index,key,value){const x=JSON.parse(bytes(a,dir,'document')),y=JSON.parse(bytes(b,dir,'document'));assert.notDeepEqual(x.nodes[index][key],value);x.nodes[index][key]=value;assert.deepEqual(x,y);}
function noDocumentDelta(a,b,dir){assert.deepEqual(bytes(a,dir,'document'),bytes(b,dir,'document'));assert.deepEqual(bytes(a,dir,'asset'),bytes(b,dir,'asset'))}
async function toggle(p,view,expect){
 const b=await state(p);assert(b.visibility&&b.controls.button.ariaDisabled!=='true');
 const f=await focus(p);const rect=await reach(p,view,TOGGLE,f.nodeId!==null||f.id==='node-name'||f.id==='apply-node-name');
 const n=await p.evaluate(()=>window.__r87VisibilityEvents.length);
 if(view==='mobile')await p.locator('#'+TOGGLE).tap();else await p.keyboard.press('Enter');
 await waitFrame(p,b.scene,b.serial);await tick(p);
 const ev=await p.evaluate(n=>window.__r87VisibilityEvents.slice(n),n);assert.equal(ev.length,1);assert(ev[0].id===TOGGLE&&ev[0].trusted);assert.equal(ev[0].detail===0,view==='desktop');
 const s=await state(p);status(s,true,expect);assert.equal(s.name,b.name);assert.deepEqual(s.tree.filter(x=>x.selected).map(x=>x.id),b.tree.filter(x=>x.selected).map(x=>x.id));
 if(view==='desktop')assert.equal(s.active.id,TOGGLE);return {rect,event:ev[0],before:b.visibility,after:s.visibility,activation:view==='mobile'?'touch':'keyboard',focus:s.active};
}
async function rename(p,view){
 await goTab(p,'tab-tree',view);const b=await state(p),field=p.locator('#node-name');assert.equal(b.name,NAMES[3]);
 await field.scrollIntoViewIfNeeded();if(view==='mobile')await field.tap();else await tabTo(p,'node-name');
 assert.equal((await focus(p)).id,'node-name');await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');await p.keyboard.insertText(RENAMED);assert.equal(await field.inputValue(),RENAMED);
 const n=await p.evaluate(()=>window.__r87VisibilityEvents.length);await activateControl(p,view,'apply-node-name');
 await p.waitForFunction(()=>!dirty&&!busy);await tick(p);const s=await state(p),events=await p.evaluate(n=>window.__r87VisibilityEvents.slice(n),n);
 assert.equal(s.name,RENAMED);assert.equal(s.serial,b.serial);assert.equal(events.length,1);assert(events[0].id==='apply-node-name'&&events[0].trusted);assert.equal(events[0].detail===0,view==='desktop');return {event:events[0],activation:view==='mobile'?'touch':'keyboard'};
}
async function deny(p,view,label,id,expected,next,base,caps,dir,kind='semantic'){
 const result=await p.evaluate(({id,expected,next,kind})=>{
  const bad={negative:-1,fractional:1.5,oversize:2**53,nan:NaN,infinite:Infinity};
  try{return {returned:studio.apply_selected_local_visibility(kind in bad?bad[kind]:id,expected,next),error:null}}catch(e){return {returned:null,error:String(e)}}
 },{id,expected,next,kind});
 if(kind==='semantic')assert.deepEqual(result,{returned:false,error:null});else assert(result.returned===null&&/non-negative safe integer/i.test(result.error),result);
 const after=await capture(p,dir,view+'-'+label);caps[label]=after;noChange(base,after,dir);return {label,id,expected,next,kind,result,base:base.pixels.file};
}
async function gizmo(p,view,on){
 await goTab(p,'tab-inspector',view);const b=await state(p);assert.equal(b.gizmo.visible,!on);await activateControl(p,view,'gizmo-visible');await waitFrame(p,b.scene,b.serial);await tick(p);assert.equal((await state(p)).gizmo.visible,on);
}
async function gizmoPoint(p,a,dir){
 await p.locator('#viewport').scrollIntoViewIfNeeded();const d=JSON.parse(bytes(a,dir,'document'));
 const pt=await p.evaluate(doc=>{
  const cam=doc.camera,r=document.getElementById('viewport').getBoundingClientRect(),o=doc.nodes[2].translation;
  const sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>a.map(v=>v/Math.hypot(...a));
  const length=Math.max(.25,Math.min(10,Math.hypot(...sub(cam.eye,o))*.18)),world=[o[0],o[1]+length*.65,o[2]],q=sub(world,cam.eye),front=unit(sub(cam.target,cam.eye)),right=unit(cross(front,cam.up)),up=cross(right,front),t=Math.tan(cam.fov_y/2),z=dot(q,front);
  const nx=dot(q,right)/(z*t*cam.aspect),ny=dot(q,up)/(z*t),x=r.x+(nx+1)*r.width/2,y=r.y+(1-ny)*r.height/2;
  return {x,y,ndc:[nx,ny],size:[innerWidth,innerHeight],hit:document.elementFromPoint(x,y)?.tagName};
 },d);
 assert(pt.hit==='CANVAS'&&pt.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1)&&pt.x>=0&&pt.y>=0&&pt.x<pt.size[0]&&pt.y<pt.size[1],pt);return pt;
}
async function pointerGesture(p,c,view,pt,expect){
 const begin=await p.evaluate(()=>window.__r87PointerEvents.length),client=view==='mobile'?await c.newCDPSession(p):null;
 if(client)await client.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{id:87,x:pt.x,y:pt.y,radiusX:2,radiusY:2,force:.8}]});
 else{await p.mouse.move(pt.x,pt.y);await p.mouse.down();}
 await tick(p);const s=await state(p);assert.equal(s.drag,expect);
 const events=await p.evaluate(n=>window.__r87PointerEvents.slice(n),begin),down=events.find(x=>x.type==='pointerdown');assert(down&&down.trusted&&down.target==='CANVAS'&&down.pointerType===(view==='mobile'?'touch':'mouse'),events);
 const cap=await p.evaluate(id=>document.getElementById('viewport').hasPointerCapture(id),down.id);if(expect)assert(cap);
 return {down,cap,pt,async finish(){if(client){await client.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await client.detach();}else await p.mouse.up();
  await tick(p);await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p);assert(!s.drag);const all=await p.evaluate(n=>window.__r87PointerEvents.slice(n),begin),up=all.find(x=>x.type==='pointerup'&&x.id===down.id);assert(up&&up.trusted);return {down,up,cap,pt};}};
}
async function lane(browser,origin,url,view,w,h,signals,wires,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 const caps={},actions={},denials=[],downloads=[],put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);assert(skip.focusVisible);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin'),want=builtin.state.nativeRead;status(builtin.state,want);assert(!builtin.state.staticExport&&!builtin.state.name);
  const bidx=builtin.state.tree.findIndex(n=>n.visible&&n.name);assert(bidx>=0);actions.builtinSelect=await select(p,view,bidx);const bs=await put('builtin-selected');status(bs.state,want);noDocumentDelta(builtin,bs,dir);
  if(want)denials.push(await deny(p,view,'builtin-deny',actions.builtinSelect.id,true,false,bs,caps,dir));
  const animatedFile=await load(p,view,wires.animated,ANIM),anim=await put('animated');assert(!anim.state.staticExport&&anim.state.clips.length===1);status(anim.state,want);
  actions.animSelect=await select(p,view,1);const as=await put('animated-selected');status(as.state,want);noDocumentDelta(anim,as,dir);
  if(want)denials.push(await deny(p,view,'animated-deny',actions.animSelect.id,true,false,as,caps,dir));
  const file=await load(p,view,wires.glb),local=await put('local-unselected'),ids=authored(local.state);
  status(local.state,want);histories(local.state,false,false);assert(local.state.staticExport&&!local.state.name);const legacyTab=await checkLegacyTab(p,view);
  if(want)denials.push(await deny(p,view,'no-selection-deny',ids[1],true,false,local,caps,dir));
  actions.legacySelect=await select(p,view,1);const before=await put('legacy-before');chosen(before.state,ids[1],NAMES[1]);status(before.state,want,want?vis(ids[1],true,true):null);
  downloads.push(...await downloadPair(p,dir,view,'legacy-before',before,counter));
  actions.legacyHide=await history(p,view,'hide-selected');const lh=await put('legacy-hidden');assert(!lh.state.name);assert.deepEqual(lh.state.tree.map(n=>n.id),[ids[0],ids[3]]);histories(lh.state,true,false);status(lh.state,want);
  const hd=JSON.parse(bytes(lh,dir,'document'));assert(!hd.nodes[1].visible&&!hd.nodes[2].visible&&(hd.nodes[2].material??null)===null&&(hd.nodes[2].mesh??null)===null&&(hd.nodes[2].primitive??null)===null);
  actions.legacyPeer=await select(p,view,1);const lp=await put('legacy-peer');assert.equal(actions.legacyPeer.id,ids[3]);
  actions.legacyRename=await rename(p,view);const lr=await put('legacy-renamed');assert.deepEqual(lr.state.tree.map(n=>n.id),[ids[0],ids[3]]);documentDelta(lp,lr,dir,3,'name',RENAMED);assert.deepEqual(bytes(lp,dir,'pixels'),bytes(lr,dir,'pixels'));
  actions.legacyUndoName=await history(p,view,'undo-edit');const lun=await put('legacy-undo-name');rawEqual(lp,lun,dir);assert.deepEqual(lun.state.tree.map(n=>n.id),[ids[0],ids[3]]);
  actions.legacyUndoHide=await history(p,view,'undo-edit');const luh=await put('legacy-undo-hide');authored(luh.state,ids);histories(luh.state,false,true);noDocumentDelta(before,luh,dir);
  await select(p,view,1);const lrest=await put('legacy-restored');rawEqual(before,lrest,dir);
  const freshFile=await load(p,view,wires.glb),fu=await put('fresh-unselected'),freshIds=authored(fu.state);assert(freshIds[0]>ids[3]);histories(fu.state,false,false);status(fu.state,want);
  await select(p,view,1);const base=await put('fresh-before');rawEqual(before,base,dir);status(base.state,want,want?vis(freshIds[1],true,true):null);
  if(want){
   const [root,branch,child,peer]=freshIds;
   actions.hide=await toggle(p,view,vis(branch,false,false));const hidden=await put('hidden');authored(hidden.state,freshIds,[true,false,true,true]);chosen(hidden.state,branch,NAMES[1]);histories(hidden.state,true,false);documentDelta(base,hidden,dir,1,'visible',false);assert.notDeepEqual(bytes(base,dir,'pixels'),bytes(hidden,dir,'pixels'));
   for(const [label,id,expected,next,kind] of [['wrong-id',peer,false,true,'semantic'],['stale-id',ids[1],false,true,'semantic'],['wrong-expected',branch,true,true,'semantic'],['no-op',branch,false,false,'semantic'],['negative-id',branch,false,true,'negative'],['fractional-id',branch,false,true,'fractional'],['oversize-id',branch,false,true,'oversize'],['nan-id',branch,false,true,'nan'],['infinite-id',branch,false,true,'infinite']])denials.push(await deny(p,view,label,id,expected,next,hidden,caps,dir,kind));
   await select(p,view,3);const hp=await put('hidden-peer');status(hp.state,true,vis(peer,true,true));
   actions.rename=await rename(p,view);const re=await put('renamed');documentDelta(hp,re,dir,3,'name',RENAMED);assert.deepEqual(bytes(hp,dir,'pixels'),bytes(re,dir,'pixels'));
   await select(p,view,1);status(await state(p),true,vis(branch,false,false));actions.show=await toggle(p,view,vis(branch,true,true));const shown=await put('shown');authored(shown.state,freshIds,[true,true,true,true],RENAMED);documentDelta(base,shown,dir,3,'name',RENAMED);assert.deepEqual(bytes(base,dir,'pixels'),bytes(shown,dir,'pixels'));
   actions.undoShow=await history(p,view,'undo-edit');const us=await put('undo-show');noDocumentDelta(re,us,dir);status(us.state,true,vis(branch,false,false));
   actions.undoName=await history(p,view,'undo-edit');const un=await put('undo-name');rawEqual(hidden,un,dir);
   actions.undoHide=await history(p,view,'undo-edit');const uh=await put('undo-hide');rawEqual(base,uh,dir);histories(uh.state,false,true);
   actions.redoHide=await history(p,view,'redo-edit');const rh=await put('redo-hide');rawEqual(hidden,rh,dir);
   actions.redoName=await history(p,view,'redo-edit');const rn=await put('redo-name');rawEqual(us,rn,dir);
   actions.redoShow=await history(p,view,'redo-edit');const rs=await put('redo-show');rawEqual(shown,rs,dir);histories(rs.state,true,false);
   downloads.push(...await downloadPair(p,dir,view,'shown',rs,counter));
   await select(p,view,0);const rb=await put('root-before');actions.hideRoot=await toggle(p,view,vis(root,false,false));const ah=await put('all-hidden');authored(ah.state,freshIds,[false,true,true,true],RENAMED);documentDelta(rb,ah,dir,0,'visible',false);assert(ah.asset===null&&!ah.state.staticExport&&ah.state.exportDisabled==='true');
   const nativeDenied=await p.evaluate(()=>{try{studio.export_static_glb();return false}catch{return true}});assert(nativeDenied);
   const n=counter.count;if(view==='mobile'){const button=p.locator('#export-glb');await button.scrollIntoViewIfNeeded();const pos=await button.boundingBox();assert(pos&&pos.width>=44&&pos.height>=44);const v=p.viewportSize();assert(pos.x+pos.width/2>=0&&pos.x+pos.width/2<v.width&&pos.y+pos.height/2>=0&&pos.y+pos.height/2<v.height);await p.touchscreen.tap(pos.x+pos.width/2,pos.y+pos.height/2)}else await activateControl(p,view,'export-glb',true);await tick(p);assert.equal(counter.count,n);const ad=await put('all-hidden-denial');noChange(ah,ad,dir);actions.allHiddenExportDenied={nativeDenied,noDownload:true};
   await goTab(p,'tab-tree',view);actions.showRoot=await toggle(p,view,vis(root,true,true));const rr=await put('root-restored');rawEqual(rb,rr,dir);
   await select(p,view,1);actions.nestedParentHide=await toggle(p,view,vis(branch,false,false));await select(p,view,2);const nph=await put('nested-parent-hidden');status(nph.state,true,vis(child,true,false));authored(nph.state,freshIds,[true,false,true,true],RENAMED);
   actions.nestedChildHide=await toggle(p,view,vis(child,false,false));const nch=await put('nested-child-hidden');documentDelta(nph,nch,dir,2,'visible',false);assert.deepEqual(bytes(nph,dir,'pixels'),bytes(nch,dir,'pixels'));assert.deepEqual(bytes(nph,dir,'asset'),bytes(nch,dir,'asset'));
   await select(p,view,1);actions.nestedParentShow=await toggle(p,view,vis(branch,true,true));const nps=await put('nested-parent-shown');documentDelta(nch,nps,dir,1,'visible',true);
   await select(p,view,2);status(await state(p),true,vis(child,false,false));actions.nestedChildShow=await toggle(p,view,vis(child,true,true));const nrs=await put('nested-restored');noDocumentDelta(rs,nrs,dir);
   // Real pointer capture with visible target, denial during drag, no movement/commit.
   const vc=await put('visible-child');await gizmo(p,view,true);const gr=await put('gizmo-ready'),pt=await gizmoPoint(p,gr,dir);
   const held=await pointerGesture(p,c,view,pt,true),gh=await put('gizmo-held');denials.push(await deny(p,view,'active-drag-deny',child,true,false,gh,caps,dir));actions.actualVisibleDrag=await held.finish();const release=await put('gizmo-release');noDocumentDelta(vc,release,dir);
   await gizmo(p,view,false);const ghidden=await put('gizmo-hidden');rawEqual(vc,ghidden,dir);histories(ghidden.state,true,false);
   // Requested gizmo beforehand, then ancestor hide: invisible child's old hit cannot own a drag.
   await gizmo(p,view,true);await select(p,view,1);actions.hiddenGizmoParentHide=await toggle(p,view,vis(branch,false,false));const hgp=await put('hidden-gizmo-parent');
   await select(p,view,2);const hgc=await put('hidden-gizmo-child');status(hgc.state,true,vis(child,true,false));assert(!hgc.state.drag);rawEqual(nph,hgc,dir);
   const hpt=await gizmoPoint(p,hgc,dir),miss=await pointerGesture(p,c,view,hpt,false);actions.actualHiddenGizmoMiss=await miss.finish();
   await select(p,view,2);const hag=await put('hidden-gizmo-after');noDocumentDelta(hgc,hag,dir);assert.deepEqual(bytes(hgc,dir,'pixels'),bytes(hag,dir,'pixels'));histories(hag.state,true,false);
   noDocumentDelta(hgp,hgc,dir);
  }
  assert.equal(counter.count,want?4:2);assert.deepEqual(Object.keys(caps).sort(),[...COMMON,...(want?DESIRED:[])].sort());
  return {view,w,h,want,skip,legacyTab,bidx,file,animatedFile,freshFile,ids,freshIds,caps,actions,denials,downloads,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});return {view,w,h,skipHidden:await p.locator('#'+SKIP).isHidden(),findHidden:await p.locator('#hierarchy-find-controls').isHidden(),visibilityHidden:await p.locator('#'+GROUP).isHidden(),visibilityCount:await p.locator('#'+GROUP).count(),gizmoHidden:await p.locator('#gizmo-controls').isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json'));
 const names={glb:ASSET,animated:ANIM},wires=Object.fromEntries(Object.entries(names).map(([k,n])=>[k,REG(path.join(nativeDir,n))]));
 const wirePairs=Object.fromEntries(Object.entries(wires).map(([k,v])=>[k,pair(v)]));assert.deepEqual(wirePairs,{"glb":{"bytes":1592,"sha256":"95c4f65e9a4fb9696d4af4ca3c2965f22ebc51e2c95db3ee6e687fb31487ba58"},"animated":{"bytes":2036,"sha256":"a96756cb4edc10c96f207b5f93c6750e8e99b7ec1071b48db34df22ea45b7ae8"}});
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,wires,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r87-studio-local-visibility-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeWires:wirePairs,browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
