// R86 test-only actual local HDR lighting adoption/restore observer.
// Exact common provenance and genuine keyboard/touch capture support from admitted R85.
// Old target is a genuine missing restore/status, not an invented activation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual Studio local environment adoption and original lighting restoration without scene replacement, exact history preservation and native-owned persistent source status, no renderer/GPU/physics claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r86_local_ibl_tests.rs','scripts/r86-studio-local-ibl/ibl-browser.cjs','scripts/r86-studio-local-ibl/verify-ibl.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r86_local_ibl_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r86-studio-build-origin-v1');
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
  window.__r86FileSelections=[];window.__r86FindEvents=[];window.__r86PointerEvents=[];window.__r86IblEvents=[];
  document.addEventListener('click',e=>{const x=e.target.closest('#restore-local-ibl,#load-hdr');if(x)window.__r86IblEvents.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);
  document.addEventListener('click',e=>{const x=e.target.closest('#hierarchy-find-prev,#hierarchy-find-next');if(x)window.__r86FindEvents.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r86FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const t of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture']){
   document.addEventListener(t,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r86PointerEvents.push({type:t,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
  }
  document.addEventListener('keydown',e=>{if(e.target.id==='viewport'&&e.key==='Escape')window.__r86PointerEvents.push({type:'keydown',key:e.key,target:e.target.id,trusted:e.isTrusted})},true);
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

const NAMES=['R86IblRoot','R86IblEdit','R86IblReference'];
const ASSET='r86-local-ibl.glb',GROUP='hierarchy-find-controls',INPUT='hierarchy-find',STATUS='hierarchy-find-status',PREV='hierarchy-find-prev',NEXT='hierarchy-find-next';
async function state(p){
 const a=await p.evaluate(({group,input,status,prev,next})=>{
  const g=id=>document.getElementById(id),gr=g(group),field=g(input),st=g(status),pb=g(prev),nb=g(next),ig=g('local-ibl-controls'),is=g('local-ibl-status'),ib=g('restore-local-ibl');
  const ctl=x=>{if(!x)return null;const r=x.getBoundingClientRect();return {id:x.id,tag:x.tagName,type:x.type,value:x.value,text:x.textContent.trim(),disabled:x.disabled,tabIndex:x.tabIndex,ariaDisabled:x.getAttribute('aria-disabled'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:{x:r.x,y:r.y,w:r.width,h:r.height}}};
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,scope:g('mat-override-scope').textContent,
   notice:{hidden:g('notice').hidden,text:g('notice').textContent.trim()},iblNative:typeof studio.local_ibl_state_json==='function'?JSON.parse(studio.local_ibl_state_json()):null,restoreMethod:typeof studio.restore_local_ibl==='function',iblControls:{group:!!ig,role:ig?.getAttribute('role')??null,label:ig?.getAttribute('aria-label')??null,hidden:ig?.hidden??null,visible:!!ig?.getClientRects().length,status:is?{text:is.textContent.trim(),role:is.getAttribute('role'),live:is.getAttribute('aria-live')}:null,button:ctl(ib)},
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
 assert.deepEqual(s.tree.map(n=>n.name),NAMES);assert.deepEqual(s.tree.map(n=>n.depth),[0,1,1]);assert(s.tree.every(n=>n.visible));
 const ids=s.tree.map(n=>n.id);assert(ids[0]>0&&ids[1]>ids[0]&&ids[2]>ids[1]&&ids.every(Number.isSafeInteger));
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
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:encode(b),doc:studio.export_scene_json(),packet:JSON.parse(studio.export_scene_json_packet()),glb:studio.can_export_static_glb()?encode(studio.export_static_glb()):null};
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);assert(Number.isSafeInteger(s.serial)&&s.serial>0&&s.backend==='CPU · Rust/WASM'&&s.engine==='cpu');const b=Buffer.from(f.raw,'base64'),doc=Buffer.from(f.doc,'utf8');assert.equal(b.length,f.w*f.h*4);assert(b.some((x,i)=>x!==b[i%4]));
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
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r86FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r86FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r86FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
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
 const n=await p.evaluate(()=>window.__r86FindEvents.length);
 if(view==='mobile')await p.locator('#'+id).tap();else await p.keyboard.press('Enter');
 await tick(p);const ev=await p.evaluate(n=>window.__r86FindEvents.slice(n),n);assert.equal(ev.length,1);assert(ev[0].trusted&&ev[0].id===id);assert.equal(ev[0].detail===0,view==='desktop');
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
 assert.equal((await focus(p)).id,'local-position-y');await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');await p.keyboard.type('0.25');
 assert.equal(await q.inputValue(),'0.25');const b=await state(p);await activateControl(p,view,'apply-local-translation');await waitFrame(p,10,b.serial);
}

const BEFORE=[-.75,0,0],EDITED=[-.75,.25,0],RESTORE='restore-local-ibl';
const BASE_ROWS=['before','edited','prior','hdr-a','a-low','b-low','b-target','notice-expired','invalid','camera-reset','redo-current','undo-current','fresh'];
const EXPECT='R86IblEdit';
function sameExceptEnvironment(a,b,dir) {
 const x=JSON.parse(bytes(a,dir,'document')),y=JSON.parse(bytes(b,dir,'document'));delete x.environment;delete x.sky;delete y.environment;delete y.sky;assert.deepEqual(x,y);
 assert.deepEqual(bytes(a,dir,'asset'),bytes(b,dir,'asset'));
}
function envFields(a,dir){const d=JSON.parse(bytes(a,dir,'document'));return {environment:d.environment??null,sky:d.sky??null}}
function noEnvironmentChange(a,b,dir){assert.deepEqual(envFields(a,dir),envFields(b,dir));assert.deepEqual(a.omissions,b.omissions)}
function envOmission(a,on){const x=a.omissions.filter(o=>o.code==='environment_image');assert.equal(x.length,on?1:0);if(on)assert.deepEqual(x,[{code:'environment_image',path:'stage',message:'the HDR environment image is not stored'}])}
function sameOther(a,b,{intensity=false,history=true}={}) {
 const x=a.state,y=b.state;for(const k of ['scene','t','yaw','pitch','zoom','playing','backend','engine','staticExport','address','physical','clips','gizmo','tree','nativeName','picked','scope','local'])assert.deepEqual(x[k],y[k],k);
 if(history)assert.deepEqual([x.undo,x.redo],[y.undo,y.redo]);const u={...x.settings},v={...y.settings};if(intensity){delete u.ibl;delete v.ibl}assert.deepEqual(u,v);
 assert.deepEqual(x.hierarchy.map(({tabIndex,...z})=>z),y.hierarchy.map(({tabIndex,...z})=>z))
}
function sourceState(s,want,custom,visible=false){
 const c=s.iblControls;
 if(!want){assert.deepEqual([s.iblNative,s.restoreMethod,c.group,c.status,c.button],[null,false,false,null,null]);return}
 assert(s.restoreMethod&&c.group&&!c.hidden&&c.role==='group'&&c.label==='Local environment lighting');
 if(visible)assert(c.visible&&c.button.visible);
 assert.deepEqual(s.iblNative,{custom,width:custom?4:null,height:custom?2:null});
 assert(c.status.role==='status'&&c.status.live==='polite');assert(c.status.text.includes(custom?'Local HDR/EXR lighting':'Scene original lighting'));
 if(custom){assert(/4\s*[×x]\s*2/.test(c.status.text)&&/image (?:is )?not (?:included|stored)/i.test(c.status.text));}
 const b=c.button;assert(b.id===RESTORE&&b.tag==='BUTTON'&&b.type==='button'&&b.text==='Restore original lighting'&&b.describedBy?.split(/\s+/).includes('local-ibl-status'));
 assert.equal(b.disabled,false);assert.equal(b.tabIndex,custom?0:-1);assert.equal(b.ariaDisabled,String(!custom));if(visible)assert(b.rect.w>=44&&b.rect.h>=44);
}
function selectedState(s,ids,pos,undo,redo){
 assert.equal(s.scene,10);assert(s.staticExport&&!s.playing&&!s.busy&&s.engine==='cpu');assert.deepEqual(authored(s),ids);
 assert.equal(s.nativeName,EXPECT);assert.equal(s.picked,EXPECT);assert.equal(s.local.nodeId,String(ids[1]));assert.deepEqual(s.local.translation,pos);
 assert.deepEqual([s.undo,s.redo],[undo,redo]);assert(!s.gizmo.visible&&s.gizmo.hasTarget);
}
async function intensity(p,view,steps){
 await goTab(p,'tab-inspector',view);await p.locator('#ibl').scrollIntoViewIfNeeded();await tabTo(p,'ibl');assert.equal((await focus(p)).id,'ibl');
 const b=await state(p);await p.keyboard.press('Home');for(let k=0;k<steps;k++)await p.keyboard.press('ArrowRight');
 const value=(steps*.05).toFixed(2);await p.waitForFunction(v=>Number(document.getElementById('ibl').value)===Number(v)&&!dirty&&!busy,value);
 await waitFrame(p,10,b.serial);assert.equal(Number((await state(p)).settings.ibl),Number(value));return {value,focused:'ibl',actualKeyboard:true};
}
async function hdrLoad(p,view,name,buffer,valid){
 await goTab(p,'tab-inspector',view);
 const q=p.locator('#load-hdr');await q.scrollIntoViewIfNeeded();const before=await state(p),n=await p.evaluate(()=>window.__r86IblEvents.length),f0=await p.evaluate(()=>window.__r86FileSelections.length);
 const pending=p.waitForEvent('filechooser');
 if(view==='desktop'){await tabTo(p,'load-hdr');await p.keyboard.press('Enter')}else{const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);await q.tap()}
 const chooser=await pending;assert(!chooser.isMultiple());await chooser.setFiles({name,mimeType:'image/vnd.radiance',buffer});
 await p.waitForFunction(k=>window.__r86FileSelections.length===k+1,f0);
 const selected=await p.evaluate(k=>window.__r86FileSelections[k],f0);assert.deepEqual(selected,[{name,bytes:buffer.length}]);
 const ev=await p.evaluate(k=>window.__r86IblEvents.slice(k),n);assert.equal(ev.length,1);assert(ev[0].trusted&&ev[0].id==='load-hdr'&&(view==='desktop'?ev[0].detail===0:ev[0].detail>0));
 await p.waitForFunction(ok=>!busy&&document.getElementById('notice').textContent.includes(ok?'Loaded HDR/EXR IBL environment map':'Could not load asset:'),valid);
 if(valid)await waitFrame(p,10,before.serial);else{await tick(p);assert.equal((await state(p)).serial,before.serial)}
 return {selected,event:ev[0],valid,notice:(await state(p)).notice};
}
async function inactiveTab(p,view){
 await goTab(p,'tab-inspector',view);await tabTo(p,'ibl');await p.keyboard.press('Tab');const f=await focus(p);assert.equal(f.id,'tonemap');assert(f.focusVisible);await p.keyboard.press('Shift+Tab');const prev=await focus(p);assert.equal(prev.id,'ibl');return {next:f,prev};
}
async function restore(p,view){
 await goTab(p,'tab-inspector',view);const b=await state(p),n=await p.evaluate(()=>window.__r86IblEvents.length);
 const q=p.locator('#'+RESTORE);await q.scrollIntoViewIfNeeded();
 if(view==='desktop'){await tabTo(p,RESTORE);focusTarget(await focus(p),RESTORE);await p.keyboard.press('Enter')}
 else{const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);await q.tap()}
 await waitFrame(p,10,b.serial);const ev=await p.evaluate(k=>window.__r86IblEvents.slice(k),n);assert.equal(ev.length,1);assert(ev[0].trusted&&ev[0].id===RESTORE&&(view==='desktop'?ev[0].detail===0:ev[0].detail>0));
 let leave=null;
 if(view==='desktop'){assert.equal((await focus(p)).id,RESTORE);await p.keyboard.press('Tab');const next=await focus(p);assert.equal(next.id,'tonemap');await p.keyboard.press('Shift+Tab');const prev=await focus(p);assert.equal(prev.id,'ibl');leave={next,prev};}
 return {event:ev[0],leave};
}
async function cameraReset(p,view){
 const b=await state(p);if(view==='mobile')await p.locator('#reset').tap();else{await tabTo(p,'reset',true);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);return {activation:view==='mobile'?'touch':'keyboard'};
}
async function lane(browser,origin,url,view,w,h,signals,wires,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);assert(skip.focusVisible);await p.keyboard.press('Enter');
  const file=await load(p,view,wires.glb);await goTab(p,'tab-tree',view);const ids=authored(await state(p));const legacyTab=await checkLegacyTab(p,view);
  const unselected=await state(p),want=unselected.restoreMethod;assert.equal(unselected.iblNative!==null,want);assert.equal(unselected.iblControls.group,want);
  await select(p,view,1);const caps={},actions={},downloads=[],put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
  actions.initialIntensity=await intensity(p,view,16);sourceState(await state(p),want,false,true);actions.inactiveTab=await inactiveTab(p,view);
  const before=await put('before');selectedState(before.state,ids,BEFORE,false,false);envOmission(before,false);
  downloads.push(...await downloadPair(p,dir,view,'before',before,counter));
  await applyHistoryEdit(p,view);const edited=await put('edited');selectedState(edited.state,ids,EDITED,true,false);assert.notDeepEqual(bytes(before,dir,'pixels'),bytes(edited,dir,'pixels'));noEnvironmentChange(before,edited,dir);
  actions.preUndo=await history(p,view,'undo-edit');const prior=await put('prior');selectedState(prior.state,ids,BEFORE,false,true);rawEqual(before,prior,dir);noEnvironmentChange(before,prior,dir);
  actions.hdrA=await hdrLoad(p,view,'r86-local-a.hdr',wires.a,true);const first=await put('hdr-a');selectedState(first.state,ids,BEFORE,false,true);
  sourceState(first.state,want,true,true);sameOther(prior,first);sameExceptEnvironment(prior,first,dir);envOmission(first,true);assert.notDeepEqual(bytes(first,dir,'pixels'),bytes(prior,dir,'pixels'));
  actions.low=await intensity(p,view,8);const low=await put('a-low');sameOther(first,low,{intensity:true});sameExceptEnvironment(first,low,dir);envOmission(low,true);assert.notDeepEqual(bytes(first,dir,'pixels'),bytes(low,dir,'pixels'));
  actions.hdrB=await hdrLoad(p,view,'r86-local-b.hdr',wires.b,true);const second=await put('b-low');sameOther(low,second);sameExceptEnvironment(low,second,dir);envOmission(second,true);assert.notDeepEqual(bytes(low,dir,'pixels'),bytes(second,dir,'pixels'));assert(!second.state.notice.hidden&&second.state.notice.text.includes('Loaded HDR/EXR IBL environment map'));
  actions.target=await intensity(p,view,16);const target=await put('b-target');sameOther(prior,target);sameExceptEnvironment(prior,target,dir);envOmission(target,true);assert.notDeepEqual(bytes(prior,dir,'pixels'),bytes(target,dir,'pixels'));assert.notDeepEqual(bytes(first,dir,'pixels'),bytes(target,dir,'pixels'));
  await p.waitForFunction(()=>document.getElementById('notice').hidden,{},{timeout:8000});const expired=await put('notice-expired');assert(expired.state.notice.hidden);sameOther(target,expired);assert.equal(target.state.serial,expired.state.serial);rawEqual(target,expired,dir);sourceState(expired.state,want,true,true);actions.noticeTransition={afterLoadVisible:!second.state.notice.hidden,expiredHidden:expired.state.notice.hidden};
  downloads.push(...await downloadPair(p,dir,view,'custom',expired,counter));
  actions.invalid=await hdrLoad(p,view,'r86-local-bad.hdr',wires.bad,false);const invalid=await put('invalid');sameOther(target,invalid);assert.equal(target.state.serial,invalid.state.serial);rawEqual(target,invalid,dir);noEnvironmentChange(target,invalid,dir);sourceState(invalid.state,want,true,true);
  actions.cameraReset=await cameraReset(p,view);const cam=await put('camera-reset');selectedState(cam.state,ids,BEFORE,false,true);noEnvironmentChange(target,cam,dir);rawEqual(target,cam,dir);sameOther(target,cam);
  let current=cam;
  if(want){
   actions.restore=await restore(p,view);const restored=await put('restored');selectedState(restored.state,ids,BEFORE,false,true);
   sourceState(restored.state,want,false,true);sameOther(prior,restored);rawEqual(prior,restored,dir);noEnvironmentChange(prior,restored,dir);envOmission(restored,false);
   actions.inactiveDenied=await p.evaluate(()=>studio.restore_local_ibl());assert.equal(actions.inactiveDenied,false);const inactive=await put('inactive');rawEqual(restored,inactive,dir);assert.equal(restored.state.serial,inactive.state.serial);sourceState(inactive.state,want,false,true);current=restored;
  }else{actions.restore=null;actions.inactiveDenied=null;sourceState(await state(p),false,false);assert(envFields(cam,dir).sky===null);}
  downloads.push(...await downloadPair(p,dir,view,want?'restored':'still-custom',current,counter));
  actions.redo=await history(p,view,'redo-edit');const re=await put('redo-current');selectedState(re.state,ids,EDITED,true,false);
  if(want){rawEqual(edited,re,dir);noEnvironmentChange(edited,re,dir)}else{noEnvironmentChange(current,re,dir);assert.notDeepEqual(bytes(current,dir,'pixels'),bytes(re,dir,'pixels'));}
  actions.undo=await history(p,view,'undo-edit');const un=await put('undo-current');selectedState(un.state,ids,BEFORE,false,true);rawEqual(current,un,dir);noEnvironmentChange(current,un,dir);
  const freshFile=await load(p,view,wires.glb);await goTab(p,'tab-tree',view);const freshIds=authored(await state(p));assert(freshIds[0]>ids.at(-1));await select(p,view,1);await intensity(p,view,16);
  const fresh=await put('fresh');selectedState(fresh.state,freshIds,BEFORE,false,false);rawEqual(before,fresh,dir);noEnvironmentChange(before,fresh,dir);sourceState(fresh.state,want,false,true);
  assert.equal(counter.count,6);const expected=BASE_ROWS.concat(want?['restored','inactive']:[]);assert.deepEqual(Object.keys(caps).sort(),expected.sort());
  return {view,w,h,want,file,freshFile,ids,freshIds,skip,legacyTab,caps,actions,downloads,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});return {view,w,h,skipHidden:await p.locator('#'+SKIP).isHidden(),findHidden:await p.locator('#'+GROUP).isHidden(),iblHidden:await p.locator('#local-ibl-controls').isHidden(),gizmoHidden:await p.locator('#gizmo-controls').isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json'));
 const names={glb:'r86-local-ibl.glb',a:'r86-local-a.hdr',b:'r86-local-b.hdr',bad:'r86-local-bad.hdr'};const wires=Object.fromEntries(Object.entries(names).map(([k,n])=>[k,REG(path.join(nativeDir,n))]));
 const wirePairs=Object.fromEntries(Object.entries(wires).map(([k,v])=>[k,pair(v)]));assert.deepEqual(wirePairs,{"glb":{"bytes":1416,"sha256":"31ca3dc060e6c6e0712931d8c5ba3f2e9e819941080104c07276f2b6f14a4e2a"},"a":{"bytes":77,"sha256":"2ba11f5ea38eb298ecd1aacc29071de88ec3061c3ab1c4e16c1b2d1c31ccd7af"},"b":{"bytes":77,"sha256":"ed109ce17734224b15048e2281ef9b8dc1abdd775fae7a436747d13f42ccecf0"},"bad":{"bytes":46,"sha256":"0ee4b37076e7886363d47c19d664f11bc1d93dc3c9d7339820d5aa4c3c2d5292"}});
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,wires,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r86-studio-local-ibl-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeWires:wirePairs,browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
