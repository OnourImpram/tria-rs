// R93 test-only: actual direct mesh framing retained, independently bounded meshless group framing.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio camera-only framing of visible meshless selected static local GLB group descendants; direct mesh framing retained; no scene edit or GPU claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r93_frame_group_tests.rs','scripts/r93-studio-frame-group/browser.cjs','scripts/r93-studio-frame-group/verify-frame-group.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r93_frame_group_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r93-studio-build-origin-v1');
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
  window.__r93FileSelections=[];window.__r93Clicks=[];window.__r93Pointers=[];
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r93Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})}},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r93FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r93Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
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

const NAMES=['R93Group','R93Left','R93Nested','R93Deep','R93OutlierGroup','R93Outlier','R93Outside','R93EmptyGroup','R93EmptyLeaf'];
const PARENTS=[null,0,0,2,0,4,null,null,7],ASSET='r93-frame-group.glb';
const WHOLE=[.25,1.25,0],CHILD=[-3,.5,0],GROUP_CENTER=[1.25,1.5,0];
const FRAME='frame-selected',RETURN='return-previous-view',BRANCH='frame-selected-group',BRANCH_GROUP='frame-group-controls',BRANCH_STATUS='frame-group-status';
const COMMON=['builtin','builtin-selected','local','outlier-selected','outlier-hidden','group-default','child','child-prepared','child-framed','child-returned','group-prepared','group-folded','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','group-unfolded','left-hidden','nested-hidden','empty-visible-group','group-visible-restored','empty-selected','group-hide','group-hidden','group-hide-undo','fresh'];
const DESIRED=['builtin-denied','no-selection-denied','hidden-outlier-denied','leaf-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','active-drag-denied','group-framed','repeat-denied','legacy-active-denied','group-returned','group-framed-reset','reset-after-group','group-reprepared','all-hidden-denied','empty-denied','hidden-group-denied','group-framed-fresh'];
async function state(p){
 const a=await p.evaluate(({frame,back,branch,group,status})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status);
  const direct=JSON.parse(studio.frame_selection_state_json());
  const methods=[typeof studio.frame_group_selection_state_json==='function',typeof studio.frame_selected_local_group==='function'];
  const branchState=methods[0]?JSON.parse(studio.frame_group_selection_state_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  const ctl=x=>x?{count:document.querySelectorAll('#'+x.id).length,tag:x.tagName,type:x.type,text:x.textContent.trim(),disabled:x.disabled,tabIndex:x.tabIndex,ariaDisabled:x.getAttribute('aria-disabled'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:rect(x)}:null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,timeval:g('timeval').textContent,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,hidden:x.hidden,expanded:x.getAttribute('aria-expanded'),level:x.getAttribute('aria-level')})),
   direct,nativeMethods:methods,branchNative:branchState,controls:{direct:ctl(g(frame)),back:ctl(g(back)),group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,status:st?{role:st.getAttribute('role'),live:st.getAttribute('aria-live'),text:st.textContent.trim()}:null,branch:ctl(g(branch))}};
 },{frame:FRAME,back:RETURN,branch:BRANCH,group:BRANCH_GROUP,status:BRANCH_STATUS});return {...a,active:await focus(p)};
}
function authored(s){
 assert.deepEqual(s.tree.map(n=>n.name),NAMES);const ids=s.tree.map(n=>n.id);assert(ids.every((x,i)=>Number.isSafeInteger(x)&&x>0&&(!i||x>ids[i-1])));
 assert.deepEqual(s.parents,NAMES.map((_,i)=>({nodeId:String(ids[i]),parentId:PARENTS[i]===null?null:String(ids[PARENTS[i]])})));
 assert.deepEqual(s.hierarchy.map(x=>x.id),ids);assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);assert(s.hierarchy.filter(x=>x.hidden).every(x=>x.tabIndex===-1));
 return ids;
}
function status(s,want,direct=null,branch=null,active=false){
 const q=s.controls;assert.deepEqual(s.nativeMethods,[want,want]);assert.deepEqual(s.direct,{nodeId:direct===null?null:String(direct),active});
 for(const [button,text,id] of [[q.direct,'Frame selected',direct],[q.back,'Return to previous view',null]]){
  assert(button&&button.count===1&&button.tag==='BUTTON'&&button.type==='button'&&button.text===text&&button.describedBy?.split(/\s+/).includes('frame-selection-status')&&!button.disabled);
  assert.equal(button.ariaDisabled,String(button===q.back?!active||s.busy||s.dragging:id===null||active||s.busy||s.dragging));
 }
 if(!want){assert.equal(q.group,false);assert.equal(q.branch,null);assert.equal(s.branchNative,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Frame hierarchy group'&&q.hidden===false);
 assert(q.status&&q.status.role==='status'&&q.status.live==='polite'&&q.status.text&&/group|frame|view|select|descendant/i.test(q.status.text));
 assert(q.branch&&q.branch.count===1&&q.branch.tag==='BUTTON'&&q.branch.type==='button'&&q.branch.text==='Frame selected group'&&q.branch.describedBy?.split(/\s+/).includes(BRANCH_STATUS));
 assert.deepEqual(s.branchNative,{nodeId:branch===null?null:String(branch),active});
 const disabled=branch===null||active||s.busy||s.dragging;
 assert.equal(q.branch.disabled,disabled);assert.equal(q.branch.ariaDisabled,String(disabled));assert.equal(q.branch.tabIndex,disabled?-1:0);
}
function stable(a,b,{selection=true,view=true,history=true,framing=true,settings=true,fold=true}={}){
 for(const k of ['scene','t','playing','busy','dragging','backend','engine','staticExport','address','physical'])assert.deepEqual(a[k],b[k],k);
 if(view)for(const k of ['yaw','pitch','zoom'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','parents','nativeName','picked','gizmo'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(framing)for(const k of ['direct','branchNative'])assert.deepEqual(a[k],b[k],k);
 if(settings)assert.deepEqual(a.settings,b.settings);
 if(fold)assert.deepEqual(a.hierarchy.map(({id,hidden,expanded,level})=>({id,hidden,expanded,level})),b.hierarchy.map(({id,hidden,expanded,level})=>({id,hidden,expanded,level})));
}
async function capture(p,dir,stem){
 await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const encode=v=>{let raw='';for(let i=0;i<v.length;i+=16384)raw+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(raw)};
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:encode(b),doc:studio.export_scene_json(),tree:JSON.stringify({tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json())}),glb:studio.can_export_static_glb()?encode(studio.export_static_glb()):null};
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);const b=Buffer.from(f.raw,'base64'),doc=Buffer.from(f.doc,'utf8'),tree=Buffer.from(f.tree,'utf8');assert.equal(b.length,f.w*f.h*4);assert(b.some((x,i)=>x!==b[i%4]));assert.deepEqual(JSON.parse(tree),{tree:s.tree,parents:s.parents});
 const pixels={file:stem+'.rgba',w:f.w,h:f.h,serial:f.serial,...pair(b)},document={file:stem+'.json',...pair(doc)},hierarchy={file:stem+'.tree.json',...pair(tree)};
 const glb=f.glb===null?null:Buffer.from(f.glb,'base64'),asset=glb===null?null:{file:stem+'.glb',...pair(glb)};
 const rows=[[pixels,b],[document,doc],[hierarchy,tree]];if(asset)rows.push([asset,glb]);
 for(const [r,v] of rows)fs.writeFileSync(path.join(dir,r.file),v,{flag:'wx'});
 return {state:s,pixels,document,hierarchy,asset};
}
function bytes(a,dir,k){return a[k]===null?null:REG(path.join(dir,a[k].file))}
function rawEqual(a,b,dir,{pixels=true,tree=true}={}){for(const k of ['pixels','document','asset','hierarchy'])if((k!=='pixels'||pixels)&&(k!=='hierarchy'||tree))assert.deepEqual(bytes(a,dir,k),bytes(b,dir,k),k)}
function noChange(a,b,dir){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,dir)}
function document(a,dir){return JSON.parse(bytes(a,dir,'document'))}
function target(a,dir,to){assert.deepEqual(document(a,dir).camera.target,to)}
function cameraOnly(a,b,dir){const d=document(a,dir),e=document(b,dir);assert.notDeepEqual(d.camera,e.camera);e.camera=d.camera;assert.deepEqual(d,e);assert.deepEqual(bytes(a,dir,'asset'),bytes(b,dir,'asset'));assert.deepEqual(bytes(a,dir,'hierarchy'),bytes(b,dir,'hierarchy'));assert.notDeepEqual(bytes(a,dir,'pixels'),bytes(b,dir,'pixels'))}
async function load(p,view,glb){
 const b=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r93FileSelections.length);
 await chooser.setFiles({name:ASSET,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r93FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r93FileSelections[n],n);assert.deepEqual(f,[{name:ASSET,bytes:glb.length}]);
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
 else{const f=await focus(p);if(f.id!==id)await tabTo(p,id,f.id===RETURN&&id===FRAME);const a=await focus(p);focusTarget(a,id);rect=a.rect;activation='keyboard'}
 const b=await state(p),n=await p.evaluate(()=>window.__r93Clicks.length);
 if(view==='mobile')await q.tap();else await p.keyboard.press('Enter');
 if(render)await waitFrame(p,10,b.serial);await tick(p);const ev=await p.evaluate(n=>window.__r93Clicks.slice(n),n);
 assert.equal(ev.length,1);assert.equal(ev[0].id,id);assert(ev[0].trusted);assert.equal(ev[0].detail===0,view==='desktop');
 const a=await state(p);if(!render)assert.equal(a.serial,b.serial);
 return {id,rect,activation,event:ev[0],beforeFocus:b.active,focus:a.active,centerHit,serialBefore:b.serial,serialAfter:a.serial};
}
async function hierarchyAction(p,view,id,render=true){await goTab(p,'tab-tree',view);return button(p,view,id,render)}
async function inspectorAction(p,view,id){await goTab(p,'tab-inspector',view);return button(p,view,id)}
async function transport(p,view,id){
 const b=await state(p),q=p.locator('#'+id);await q.scrollIntoViewIfNeeded();
 if(view==='mobile')await q.tap();else await q.click();
 await waitFrame(p,10,b.serial);await tick(p);const a=await state(p);return {id,activation:view==='mobile'?'touch':'pointer',serialBefore:b.serial,serialAfter:a.serial};
}
async function prepareView(p,view){
 const zoom=await transport(p,view,'in'),b=await state(p),f=await focus(p);
 if(f.id!=='scrub')await tabTo(p,'scrub',true);
 await p.keyboard.press('Home');for(let i=0;i<20;i++)await p.keyboard.press('ArrowRight');
 await waitFrame(p,10,b.serial);await tick(p);const a=await state(p);assert.equal(a.t,0.4);assert(a.zoom<1&&a.zoom>0.22&&!a.playing);assert.equal(a.settings.scrub,'0.4');assert.equal(a.settings.timeval,'0.40s');
 return {zoom,clock:{focus:await focus(p),keys:20,value:a.t}};
}
async function deny(p,dir,view,name,arg,kind,before,caps,method='group'){
 const result=await p.evaluate(({arg,method})=>{
  const v=typeof arg==='string'?({negative:-1,fraction:1.5,unsafe:Number.MAX_SAFE_INTEGER+1,maxsafe:Number.MAX_SAFE_INTEGER,nan:NaN,infinite:Infinity})[arg]:arg;
  const actualArg=Number.isNaN(v)?'NaN':v===Infinity?'Infinity':String(v);
  try{return {returned:method==='group'?studio.frame_selected_local_group(v):studio.frame_selected_local_mesh(v),threw:false,actualArg}}
  catch(e){return {returned:null,threw:true,message:String(e),actualArg}}
 },{arg,method});
 if(kind==='false')assert.deepEqual([result.returned,result.threw],[false,false],name);
 else assert(result.threw===true&&result.returned===null&&/safe|integer|id/i.test(result.message),result);
 await tick(p);const row=await capture(p,dir,view+'-'+name);assert(!(name in caps));caps[name]=row;noChange(before,row,dir);
 return {name,arg,kind,method,result};
}
function cameraProjection(doc,v){
 const c=doc.camera,sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>a.map(x=>x/Math.hypot(...a));
 const front=unit(sub(c.target,c.eye)),right=unit(cross(front,c.up)),up=cross(right,front),q=sub(v,c.eye),z=dot(q,front),t=Math.tan(c.fov_y/2);
 return [dot(q,right)/(z*t*c.aspect),dot(q,up)/(z*t),z];
}
function groupFit(a,dir){
 target(a,dir,GROUP_CENTER);const d=document(a,dir),cam=d.camera,r=Math.hypot(5.25,1.5)*3.8*Math.max(1,1/cam.aspect);
 assert(Math.abs(Math.hypot(...cam.eye.map((x,i)=>x-cam.target[i]))-r)<1e-4);
 for(const vertex of [[-4,0,0],[-2,0,0],[-3,1,0],[5.5,1,0],[6.5,1,0],[6,3,0]]){const [x,y,z]=cameraProjection(d,vertex);assert(Math.abs(x)<1&&Math.abs(y)<1&&z>cam.near&&z<cam.far)}
}
async function pointerPoints(p,dir,prior){
 const d=document(prior,dir),cam=d.camera,org=[1,.5,0],length=Math.max(.25,Math.min(10,Math.hypot(...cam.eye.map((x,i)=>x-org[i]))*.18));
 const pp=[.65,1.05].map(k=>cameraProjection(d,[org[0],org[1]+length*k,org[2]]));
 return p.evaluate(pp=>{const r=document.getElementById('viewport').getBoundingClientRect(),v=pp.map(([x,y])=>({x:r.x+(x+1)*r.width/2,y:r.y+(1-y)*r.height/2,ndc:[x,y]}));return {start:v[0],end:v[1],viewport:[innerWidth,innerHeight],hits:v.map(v=>document.elementFromPoint(v.x,v.y)?.tagName)}},pp);
}
const touch=(cdp,type,points)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points.map(v=>({id:11,x:v.x,y:v.y,radiusX:2,radiusY:2,force:.8}))});
const captured=(p,id)=>p.evaluate(id=>document.getElementById('viewport').hasPointerCapture(id),id);
const pointers=(p,n)=>p.evaluate(n=>window.__r93Pointers.slice(n),n);
function typed(es,k,id,t){return es.some(x=>x.type===k&&x.id===id&&x.pointerType===t&&x.trusted===true)}
async function lane(browser,origin,url,view,w,h,signals,glb,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals);let downloads=0;p.on('download',()=>downloads++);
 const caps={},actions={},denials=[];const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 const reject=async(n,arg,kind,b,method='group')=>denials.push(await deny(p,dir,view,n,arg,kind,b,caps,method));
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin'),want=builtin.state.controls.group;assert(!builtin.state.staticExport&&!builtin.state.nativeName);status(builtin.state,want);
  const bi=builtin.state.tree.findIndex(n=>n.visible&&n.name);actions.builtin=await select(p,view,bi,0);const bs=await put('builtin-selected');status(bs.state,want);rawEqual(builtin,bs,dir,{pixels:false,tree:false});if(want)await reject('builtin-denied',actions.builtin.id,'false',bs);
  const file=await load(p,view,glb),local=await put('local'),ids=authored(local.state);status(local.state,want);target(local,dir,WHOLE);assert(local.state.staticExport&&!local.state.undo&&!local.state.redo);
  if(want)await reject('no-selection-denied',ids[0],'false',local);
  actions.outlier=await select(p,view,4);const os=await put('outlier-selected');status(os.state,want,null,ids[4]);
  actions.hideOutlier=await hierarchyAction(p,view,'toggle-local-visibility');const oh=await put('outlier-hidden');status(oh.state,want);assert(oh.state.undo&&!oh.state.redo&&oh.state.tree[4].visible===false&&oh.state.tree[5].visible===true&&oh.state.nativeName===NAMES[4]);assert.notDeepEqual(bytes(os,dir,'asset'),bytes(oh,dir,'asset'));if(want)await reject('hidden-outlier-denied',ids[4],'false',oh);
  actions.groupDefault=await select(p,view,0);const gd=await put('group-default');status(gd.state,want,null,ids[0]);target(gd,dir,WHOLE);
  const directFalse=await p.evaluate(id=>studio.frame_selected_local_mesh(id),ids[0]);assert.equal(directFalse,false);await tick(p);assert.equal((await state(p)).serial,gd.state.serial);
  actions.child=await select(p,view,1);const child=await put('child');status(child.state,want,ids[1]);rawEqual(gd,child,dir,{pixels:false,tree:false});
  if(want)await reject('leaf-denied',ids[1],'false',child);
  await goTab(p,'tab-inspector',view);const legacyFocus=await tabTo(p,'apply-local-translation');await p.keyboard.press('Tab');const frameNext=await focus(p);assert.equal(frameNext.id,FRAME);assert(frameNext.focusVisible&&frameNext.documentHasFocus);await p.keyboard.press('Shift+Tab');const frameBack=await focus(p);assert.equal(frameBack.id,'apply-local-translation');assert.equal((await state(p)).serial,child.state.serial);actions.legacyInspectorTab={legacyFocus,frameNext,frameBack};
  actions.prepareChild=await prepareView(p,view);const cp=await put('child-prepared');status(cp.state,want,ids[1]);target(cp,dir,WHOLE);
  actions.legacyFrame=await inspectorAction(p,view,FRAME);const cf=await put('child-framed');status(cf.state,want,ids[1],null,true);target(cf,dir,CHILD);cameraOnly(cp,cf,dir);stable(cp.state,cf.state,{view:false,framing:false});assert.equal(cf.state.zoom,1);
  actions.legacyReturn=await inspectorAction(p,view,RETURN);const cr=await put('child-returned');status(cr.state,want,ids[1]);stable(cp.state,cr.state);rawEqual(cp,cr,dir);
  actions.group=await select(p,view,0);const gp=await put('group-prepared');status(gp.state,want,null,ids[0]);target(gp,dir,WHOLE);
  if(want){for(const [n,arg,kind] of [['stale-denied',ids[1],'false'],['unknown-denied','maxsafe','false'],['negative-denied','negative','id'],['fraction-denied','fraction','id'],['unsafe-denied','unsafe','id'],['nan-denied','nan','id'],['infinite-denied','infinite','id']])await reject(n,arg,kind,gp)}
  actions.fold=await hierarchyAction(p,view,'toggle-hierarchy-branch',false);const folded=await put('group-folded');status(folded.state,want,null,ids[0]);assert(folded.state.hierarchy[0].expanded==='false'&&folded.state.hierarchy.slice(1,6).every(x=>x.hidden));stable(gp.state,folded.state,{fold:false});rawEqual(gp,folded,dir);assert.equal(folded.state.serial,gp.state.serial);
  actions.gizmoShow=await inspectorAction(p,view,'gizmo-visible');const gr=await put('gizmo-ready');assert(gr.state.gizmo.visible&&gr.state.gizmo.hasTarget);rawEqual(folded,gr,dir,{pixels:false});status(gr.state,want,null,ids[0]);
  await p.locator('#viewport').scrollIntoViewIfNeeded();const pts=await pointerPoints(p,dir,gr),n=await p.evaluate(()=>window.__r93Pointers.length);assert.deepEqual(pts.hits,['CANVAS','CANVAS']);
  for(const v of [pts.start,pts.end])assert(v.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1)&&v.x>=0&&v.x<pts.viewport[0]&&v.y>=0&&v.y<pts.viewport[1]);assert(Math.hypot(pts.start.x-pts.end.x,pts.start.y-pts.end.y)>4);
  const cdp=view==='mobile'?await c.newCDPSession(p):null,pointerType=view==='mobile'?'touch':'mouse';
  if(cdp)await touch(cdp,'touchStart',[pts.start]);else{await p.mouse.move(pts.start.x,pts.start.y);await p.mouse.down()}await tick(p);
  const ds=(await pointers(p,n)).filter(e=>e.type==='pointerdown'&&e.trusted&&e.target==='CANVAS');assert.equal(ds.length,1);const owner=ds[0].id;assert.equal(ds[0].pointerType,pointerType);assert(await captured(p,owner)&& (await state(p)).dragging);
  if(cdp)await touch(cdp,'touchMove',[pts.end]);else await p.mouse.move(pts.end.x,pts.end.y);await tick(p);const held=await put('gizmo-held');assert(held.state.dragging&&await captured(p,owner)&&typed(await pointers(p,n),'pointermove',owner,pointerType));assert.notDeepEqual(bytes(gr,dir,'asset'),bytes(held,dir,'asset'));assert.deepEqual([held.state.undo,held.state.redo],[true,false]);status(held.state,want,null,ids[0]);
  if(want)await reject('active-drag-denied',ids[0],'false',held);
  if(cdp)await touch(cdp,'touchCancel',[]);else{await p.keyboard.press('Escape');await tick(p);await p.mouse.up()}await tick(p);await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&!busy);const gc=await put('gizmo-cancelled');assert(!await captured(p,owner));rawEqual(gr,gc,dir,{pixels:false});const ev=await pointers(p,n);assert(ev.every(x=>x.trusted)&&typed(ev,cdp?'pointercancel':'pointerup',owner,pointerType));actions.gizmoGesture={points:pts,owner,pointerType,down:ds[0],captureAtStart:true,heldCapture:true,events:ev,cancel:cdp?'touchCancel':'Escape',captureAfter:false};
  actions.gizmoHide=await inspectorAction(p,view,'gizmo-visible');const gh=await put('gizmo-hidden');rawEqual(folded,gh,dir);status(gh.state,want,null,ids[0]);stable(folded.state,gh.state);
  if(want){
   actions.groupFrame=await inspectorAction(p,view,BRANCH);const gf=await put('group-framed');status(gf.state,true,null,ids[0],true);groupFit(gf,dir);cameraOnly(gh,gf,dir);stable(gh.state,gf.state,{view:false,framing:false});assert.equal(gf.state.zoom,1);assert.equal(gf.state.yaw,gh.state.yaw);assert.equal(gf.state.pitch,gh.state.pitch);
   await reject('repeat-denied',ids[0],'false',gf);await reject('legacy-active-denied',ids[0],'false',gf,'legacy');
   actions.groupReturn=await inspectorAction(p,view,RETURN);const ret=await put('group-returned');rawEqual(gh,ret,dir);stable(gh.state,ret.state);status(ret.state,true,null,ids[0]);
   actions.groupFrameReset=await inspectorAction(p,view,BRANCH);const fr=await put('group-framed-reset');rawEqual(gf,fr,dir);status(fr.state,true,null,ids[0],true);
   actions.reset=await transport(p,view,'reset');const rr=await put('reset-after-group');rawEqual(gd,rr,dir);status(rr.state,true,null,ids[0]);target(rr,dir,WHOLE);
   actions.reprepare=await prepareView(p,view);const repr=await put('group-reprepared');rawEqual(gh,repr,dir);status(repr.state,true,null,ids[0]);
  }else{assert.equal(await p.locator('#'+BRANCH_GROUP).count(),0);assert.equal(await p.locator('#'+BRANCH).count(),0);assert.equal(await p.locator('#'+BRANCH_STATUS).count(),0)}
  actions.unfold=await hierarchyAction(p,view,'toggle-hierarchy-branch',false);const gu=await put('group-unfolded');rawEqual(gp,gu,dir);status(gu.state,want,null,ids[0]);assert(gu.state.hierarchy[0].expanded==='true'&&gu.state.hierarchy.every(x=>!x.hidden));
  actions.left=await select(p,view,1);actions.hideLeft=await hierarchyAction(p,view,'toggle-local-visibility');const lh=await put('left-hidden');assert(lh.state.tree[1].visible===false);
  actions.nested=await select(p,view,2);actions.hideNested=await hierarchyAction(p,view,'toggle-local-visibility');const nh=await put('nested-hidden');assert(nh.state.tree[2].visible===false&&nh.state.tree[3].visible===true&&nh.state.staticExport);
  actions.emptyVisible=await select(p,view,0);const eg=await put('empty-visible-group');status(eg.state,want);assert(eg.state.tree[0].visible===true&&eg.state.tree[6].visible===true);if(want)await reject('all-hidden-denied',ids[0],'false',eg);
  actions.undoNested=await hierarchyAction(p,view,'undo-edit');actions.undoLeft=await hierarchyAction(p,view,'undo-edit');const rv=await put('group-visible-restored');status(rv.state,want,null,ids[0]);rawEqual(gp,rv,dir);assert(rv.state.undo&&rv.state.redo);
  actions.empty=await select(p,view,7);const em=await put('empty-selected');status(em.state,want);if(want)await reject('empty-denied',ids[7],'false',em);
  actions.groupHideSelect=await select(p,view,0);const gb=await put('group-hide');rawEqual(rv,gb,dir);status(gb.state,want,null,ids[0]);
  actions.hideGroup=await hierarchyAction(p,view,'toggle-local-visibility');const hb=await put('group-hidden');status(hb.state,want);assert(hb.state.tree[0].visible===false&&hb.state.nativeName===NAMES[0]&&hb.state.staticExport);if(want)await reject('hidden-group-denied',ids[0],'false',hb);
  actions.undoGroup=await hierarchyAction(p,view,'undo-edit');const hu=await put('group-hide-undo');status(hu.state,want,null,ids[0]);rawEqual(gb,hu,dir);assert(hu.state.undo&&hu.state.redo);
  if(want){actions.groupFrameFresh=await inspectorAction(p,view,BRANCH);const rf=await put('group-framed-fresh');status(rf.state,true,null,ids[0],true);groupFit(rf,dir);cameraOnly(hu,rf,dir);assert(rf.state.undo&&rf.state.redo)}
  const refile=await load(p,view,glb),fresh=await put('fresh'),freshIds=authored(fresh.state);assert(freshIds[0]>ids.at(-1));rawEqual(local,fresh,dir,{tree:false});status(fresh.state,want);assert(!fresh.state.undo&&!fresh.state.redo&&!fresh.state.nativeName&&fresh.state.hierarchy.every(x=>!x.hidden)&&fresh.state.hierarchy[0].expanded==='true');
  assert.equal(downloads,0);assert.deepEqual(Object.keys(caps).sort(),[...COMMON,...(want?DESIRED:[])].sort());return {view,w,h,want,skip,file,refile,ids,freshIds,caps,actions,denials,downloads,oldDirectGroupDenied:directFalse===false};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+BRANCH_GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,buttonCount:await p.locator('#'+BRANCH).count(),oldFrameHidden:await p.locator('#frame-selection-controls').isHidden(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r93-studio-frame-group-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
