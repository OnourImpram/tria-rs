// R94 test-only: selected branch GLB real download and old whole-scene controls.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual selected visible static local GLB branch download, transform-only ancestor shells, retained whole export, no scene history camera mutation or GPU claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-assets/fixtures/ribbon.glb','apps/studio/src/r94_selected_branch_glb_tests.rs','scripts/r94-studio-selected-branch-glb/browser.cjs','scripts/r94-studio-selected-branch-glb/verify-selected-branch.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('crates/')||n.startsWith('apps/')&&!n.endsWith('r94_selected_branch_glb_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r94-studio-build-origin-v1');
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
  window.__r94FileSelections=[];window.__r94Clicks=[];window.__r94Pointers=[];
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r94Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})}},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r94FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r94Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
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

const NAMES=['R94Carrier','R94Module','R94Left','R94Nested','R94Deep','R94Hidden','R94HiddenLeaf','R94Peer','R94Outside','R94Empty'];
const PARENTS=[null,0,1,1,3,1,5,0,null,null],ASSET='r94-selected-branch.glb';
const FRAME='frame-selected',RETURN='return-previous-view',GROUP_FRAME='frame-selected-group',BRANCH='export-selected-branch-glb',BRANCH_GROUP='selected-branch-export-controls',BRANCH_STATUS='selected-branch-export-status';
const COMMON=['builtin','builtin-selected','local','hidden-selected','hidden','module','whole-download','module-folded','module-unfolded','module-framed','module-returned','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','deep','empty','peer-selected','peer-tombstoned','peer-undone','module-restored','module-redo-hidden','fresh','fresh-selected','animated','animated-selected'];
const DESIRED=['builtin-denied','no-selection-denied','hidden-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','module-download','active-drag-denied','deep-download','empty-denied','tombstone-denied','restored-download','prior-id-denied','animated-denied','reopened','reopened-selected'];
const DENIALS=['builtin-denied','no-selection-denied','hidden-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','active-drag-denied','empty-denied','tombstone-denied','prior-id-denied','animated-denied'];
async function state(p){
 const a=await p.evaluate(({branch,group,status})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status),b=g(branch);
  const methods=[typeof studio.selected_branch_export_state_json==='function',typeof studio.export_selected_static_branch_glb==='function'];
  const branchNative=methods[0]?JSON.parse(studio.selected_branch_export_state_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,timeval:g('timeval').textContent,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,hidden:x.hidden,expanded:x.getAttribute('aria-expanded'),level:x.getAttribute('aria-level')})),
   direct:JSON.parse(studio.frame_selection_state_json()),groupFrame:JSON.parse(studio.frame_group_selection_state_json()),nativeMethods:methods,branchNative,
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,status:st?{role:st.getAttribute('role'),live:st.getAttribute('aria-live'),text:st.textContent.trim()}:null,
    branch:b?{count:document.querySelectorAll('#'+b.id).length,tag:b.tagName,type:b.type,text:b.textContent.trim(),disabled:b.disabled,tabIndex:b.tabIndex,ariaDisabled:b.getAttribute('aria-disabled'),describedBy:b.getAttribute('aria-describedby'),visible:b.getClientRects().length>0,rect:rect(b)}:null}};
 },{branch:BRANCH,group:BRANCH_GROUP,status:BRANCH_STATUS});return {...a,active:await focus(p)};
}
function authored(s,names=NAMES,parents=PARENTS){
 assert.deepEqual(s.tree.map(n=>n.name),names);const ids=s.tree.map(n=>n.id);assert(ids.every((x,i)=>Number.isSafeInteger(x)&&x>0&&(!i||x>ids[i-1])));
 assert.deepEqual(s.parents,names.map((_,i)=>({nodeId:String(ids[i]),parentId:parents[i]===null?null:String(ids[parents[i]])})));assert.deepEqual(s.hierarchy.map(x=>x.id),ids);
 assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);assert(s.hierarchy.filter(x=>x.hidden).every(x=>x.tabIndex===-1));return ids;
}
function status(s,want,id=null){
 const q=s.controls;assert.deepEqual(s.nativeMethods,[want,want]);
 if(!want){assert.equal(q.group,false);assert.equal(q.branch,null);assert.equal(q.status,null);assert.equal(s.branchNative,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Export selected branch'&&q.hidden===false);
 assert(q.status&&q.status.role==='status'&&q.status.live==='polite'&&/branch|select|static|export|visible|download/i.test(q.status.text));
 assert(q.branch&&q.branch.count===1&&q.branch.tag==='BUTTON'&&q.branch.type==='button'&&q.branch.text==='Download selected branch GLB'&&q.branch.describedBy?.split(/\s+/).includes(BRANCH_STATUS));
 assert.deepEqual(s.branchNative,{nodeId:id===null?null:String(id)});
 const disabled=id===null||s.busy||s.dragging;assert.equal(q.branch.disabled,disabled);assert.equal(q.branch.ariaDisabled,String(disabled));assert.equal(q.branch.tabIndex,disabled?-1:0);
}
function stable(a,b,{selection=true,view=true,history=true,framing=true,settings=true,fold=true}={}){
 for(const k of ['scene','t','playing','busy','dragging','backend','engine','staticExport','address','physical','nativeMethods'])assert.deepEqual(a[k],b[k],k);
 if(view)for(const k of ['yaw','pitch','zoom'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','parents','nativeName','picked','gizmo','branchNative'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(framing)for(const k of ['direct','groupFrame'])assert.deepEqual(a[k],b[k],k);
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
async function load(p,view,glb,name=ASSET){
 const b=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r94FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r94FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r94FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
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
 const b=await state(p),n=await p.evaluate(()=>window.__r94Clicks.length);
 if(view==='mobile')await q.tap();else await p.keyboard.press('Enter');
 if(render)await waitFrame(p,10,b.serial);await tick(p);const ev=await p.evaluate(n=>window.__r94Clicks.slice(n),n);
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
function cameraProjection(doc,v){
 const c=doc.camera,sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>a.map(x=>x/Math.hypot(...a));
 const front=unit(sub(c.target,c.eye)),right=unit(cross(front,c.up)),up=cross(right,front),q=sub(v,c.eye),z=dot(q,front),t=Math.tan(c.fov_y/2);
 return [dot(q,right)/(z*t*c.aspect),dot(q,up)/(z*t),z];
}
async function pointerPoints(p,dir,prior){
 const d=document(prior,dir),cam=d.camera,org=[2,.5,0],length=Math.max(.25,Math.min(10,Math.hypot(...cam.eye.map((x,i)=>x-org[i]))*.18));
 const pp=[.65,1.05].map(k=>cameraProjection(d,[org[0],org[1]+length*k,org[2]]));
 return p.evaluate(pp=>{const r=document.getElementById('viewport').getBoundingClientRect(),v=pp.map(([x,y])=>({x:r.x+(x+1)*r.width/2,y:r.y+(1-y)*r.height/2,ndc:[x,y]}));return {start:v[0],end:v[1],viewport:[innerWidth,innerHeight],hits:v.map(v=>document.elementFromPoint(v.x,v.y)?.tagName)}},pp);
}
const touch=(cdp,type,points)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points.map(v=>({id:11,x:v.x,y:v.y,radiusX:2,radiusY:2,force:.8}))});
const captured=(p,id)=>p.evaluate(id=>document.getElementById('viewport').hasPointerCapture(id),id);
const pointers=(p,n)=>p.evaluate(n=>window.__r94Pointers.slice(n),n);
function typed(es,k,id,t){return es.some(x=>x.type===k&&x.id===id&&x.pointerType===t&&x.trusted===true)}
async function deny(p,dir,view,name,arg,kind,before,caps,counter){
 const n=counter.count,result=await p.evaluate(arg=>{
  const v=typeof arg==='string'?({negative:-1,fraction:1.5,unsafe:Number.MAX_SAFE_INTEGER+1,maxsafe:Number.MAX_SAFE_INTEGER,nan:NaN,infinite:Infinity})[arg]:arg;
  const actualArg=Number.isNaN(v)?'NaN':v===Infinity?'Infinity':String(v);
  try{const value=studio.export_selected_static_branch_glb(v);return {returned:value===undefined?null:Array.from(value),threw:false,actualArg}}
  catch(e){return {returned:null,threw:true,message:String(e),actualArg}}
 },arg);
 assert(result.threw===true&&result.returned===null&&(kind==='id'?/safe|integer|id/i:/selected|branch|static|visible|drag|export/i).test(result.message),result);
 await tick(p);const row=await capture(p,dir,view+'-'+name);assert(!(name in caps));caps[name]=row;noChange(before,row,dir);assert.equal(counter.count,n);
 return {name,arg,kind,result,downloadDelta:0};
}
async function directBytes(p,id){return Buffer.from(await p.evaluate(id=>Array.from(studio.export_selected_static_branch_glb(id)),id))}
async function download(p,dir,view,name,id,reference,before,counter,target){
 const n=counter.count,pending=p.waitForEvent('download');let action;
 if(target)action=await hierarchyAction(p,view,BRANCH,false);
 else{
  const btn=p.locator('#export-glb');await btn.scrollIntoViewIfNeeded();const i=await p.evaluate(()=>window.__r94Clicks.length);
  if(view==='mobile')await btn.tap();else await btn.click();
  await tick(p);const ev=await p.evaluate(i=>window.__r94Clicks.slice(i),i);
  assert.equal(ev.length,1);assert.equal(ev[0].id,'export-glb');assert(ev[0].trusted);action={id:'export-glb',activation:view==='mobile'?'touch':'pointer',event:ev[0],serialBefore:before.state.serial,serialAfter:(await state(p)).serial};
 }
 const dl=await pending;assert.equal(await dl.failure(),null);const filename=target?'Tria-Studio-selected-branch.glb':'Tria-Studio-local-asset.glb';assert.equal(dl.suggestedFilename(),filename);
 const file=view+'-'+name+'.download.glb';await dl.saveAs(path.join(dir,file));const b=REG(path.join(dir,file));assert.equal(counter.count,n+1);
 if(target){assert.deepEqual(b,reference);assert.deepEqual(await directBytes(p,id),b);assert.deepEqual(await directBytes(p,id),b);}
 else assert.deepEqual(b,bytes(before,dir,'asset'));
 return {file,...pair(b),name,filename,id,action,downloadDelta:1,reference:target?pair(reference):null,exactRepeatedNative:target};
}
async function lane(browser,origin,url,view,w,h,signals,glb,animated,refs,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 const caps={},actions={},denials=[],downloads=[];const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 const reject=async(n,arg,kind,b)=>denials.push(await deny(p,dir,view,n,arg,kind,b,caps,counter));
 const selectedDownload=async(n,id,ref,b)=>{
  downloads.push(await download(p,dir,view,n,id,ref,b,counter,true));const a=await put(n);noChange(b,a,dir);status(a.state,true,id);return a;
 };
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin'),want=builtin.state.controls.group;assert(!builtin.state.staticExport&&!builtin.state.nativeName);status(builtin.state,want);
  const bi=builtin.state.tree.findIndex(n=>n.visible&&n.name);actions.builtin=await select(p,view,bi,0);const bs=await put('builtin-selected');status(bs.state,want);rawEqual(builtin,bs,dir,{pixels:false,tree:false});if(want)await reject('builtin-denied',actions.builtin.id,'ineligible',bs);
  const file=await load(p,view,glb),local=await put('local'),ids=authored(local.state);status(local.state,want);assert(local.state.staticExport&&!local.state.undo&&!local.state.redo);
  if(want)await reject('no-selection-denied',ids[1],'ineligible',local);
  actions.hidden=await select(p,view,5);const hs=await put('hidden-selected');status(hs.state,want,ids[5]);
  actions.hide=await hierarchyAction(p,view,'toggle-local-visibility');const hh=await put('hidden');status(hh.state,want);assert(hh.state.undo&&!hh.state.redo&&hh.state.tree[5].visible===false&&hh.state.tree[6].visible===true);assert.notDeepEqual(bytes(hs,dir,'asset'),bytes(hh,dir,'asset'));
  if(want)await reject('hidden-denied',ids[5],'ineligible',hh);
  actions.module=await select(p,view,1);const module=await put('module');status(module.state,want,ids[1]);rawEqual(hh,module,dir,{pixels:false,tree:false});
  // Real existing whole header download follows selected Module yet still includes outside geometry.
  downloads.push(await download(p,dir,view,'whole',null,null,module,counter,false));const wh=await put('whole-download');noChange(module,wh,dir);status(wh.state,want,ids[1]);
  if(want){
   for(const [n,arg,kind]of [['stale-denied',ids[5],'ineligible'],['unknown-denied','maxsafe','ineligible'],['negative-denied','negative','id'],['fraction-denied','fraction','id'],['unsafe-denied','unsafe','id'],['nan-denied','nan','id'],['infinite-denied','infinite','id']])await reject(n,arg,kind,wh);
   await selectedDownload('module-download',ids[1],refs.module,wh);
  }else{assert.equal(await p.locator('#'+BRANCH_GROUP).count(),0);assert.equal(await p.locator('#'+BRANCH).count(),0);assert.equal(await p.locator('#'+BRANCH_STATUS).count(),0)}
  actions.fold=await hierarchyAction(p,view,'toggle-hierarchy-branch',false);const folded=await put('module-folded');status(folded.state,want,ids[1]);assert(folded.state.hierarchy[1].expanded==='false'&&folded.state.hierarchy.slice(2,7).every(x=>x.hidden));stable(module.state,folded.state,{fold:false});rawEqual(module,folded,dir);assert.equal(module.state.serial,folded.state.serial);
  actions.unfold=await hierarchyAction(p,view,'toggle-hierarchy-branch',false);const unfolded=await put('module-unfolded');status(unfolded.state,want,ids[1]);assert(unfolded.state.hierarchy[1].expanded==='true'&&unfolded.state.hierarchy.every(x=>!x.hidden));noChange(module,unfolded,dir);
  actions.groupFrame=await inspectorAction(p,view,GROUP_FRAME);const framed=await put('module-framed');status(framed.state,want,ids[1]);target(framed,dir,[2,.5,0]);cameraOnly(module,framed,dir);stable(module.state,framed.state,{view:false,framing:false});
  actions.groupReturn=await inspectorAction(p,view,RETURN);const returned=await put('module-returned');status(returned.state,want,ids[1]);stable(module.state,returned.state);rawEqual(module,returned,dir);
  actions.gizmoShow=await inspectorAction(p,view,'gizmo-visible');const gr=await put('gizmo-ready');assert(gr.state.gizmo.visible&&gr.state.gizmo.hasTarget);rawEqual(returned,gr,dir,{pixels:false});status(gr.state,want,ids[1]);
  await p.locator('#viewport').scrollIntoViewIfNeeded();const pts=await pointerPoints(p,dir,gr),n=await p.evaluate(()=>window.__r94Pointers.length);assert.deepEqual(pts.hits,['CANVAS','CANVAS']);
  for(const v of [pts.start,pts.end])assert(v.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1)&&v.x>=0&&v.x<pts.viewport[0]&&v.y>=0&&v.y<pts.viewport[1]);assert(Math.hypot(pts.start.x-pts.end.x,pts.start.y-pts.end.y)>4);
  const cdp=view==='mobile'?await c.newCDPSession(p):null,pointerType=view==='mobile'?'touch':'mouse';
  if(cdp)await touch(cdp,'touchStart',[pts.start]);else{await p.mouse.move(pts.start.x,pts.start.y);await p.mouse.down()}
  await p.waitForFunction(()=>gizmoDragging());const ds=(await pointers(p,n)).filter(x=>x.type==='pointerdown');assert.equal(ds.length,1);const owner=ds[0].id;assert(ds[0].trusted&&ds[0].pointerType===pointerType&&await captured(p,owner));
  if(cdp)await touch(cdp,'touchMove',[pts.end]);else await p.mouse.move(pts.end.x,pts.end.y,{steps:4});
  await p.waitForFunction(()=>gizmoDragging()&&!dirty&&!busy);const held=await put('gizmo-held');assert(held.state.dragging&&await captured(p,owner));assert.notDeepEqual(bytes(gr,dir,'asset'),bytes(held,dir,'asset'));status(held.state,want);
  if(want)await reject('active-drag-denied',ids[1],'ineligible',held);
  if(cdp)await touch(cdp,'touchCancel',[]);else{await p.keyboard.press('Escape');await p.mouse.up()}
  await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&!busy);const gc=await put('gizmo-cancelled');assert(!await captured(p,owner));rawEqual(gr,gc,dir,{pixels:false});const ev=await pointers(p,n);assert(ev.every(x=>x.trusted)&&typed(ev,cdp?'pointercancel':'pointerup',owner,pointerType));actions.gizmoGesture={points:pts,owner,pointerType,down:ds[0],captureAtStart:true,heldCapture:true,events:ev,cancel:cdp?'touchCancel':'Escape',captureAfter:false};
  actions.gizmoHide=await inspectorAction(p,view,'gizmo-visible');const gh=await put('gizmo-hidden');rawEqual(returned,gh,dir);status(gh.state,want,ids[1]);stable(returned.state,gh.state);
  actions.deep=await select(p,view,4);const deep=await put('deep');status(deep.state,want,ids[4]);rawEqual(gh,deep,dir,{pixels:false,tree:false});
  if(want)await selectedDownload('deep-download',ids[4],refs.deep,deep);
  actions.empty=await select(p,view,9);const empty=await put('empty');status(empty.state,want);if(want)await reject('empty-denied',ids[9],'ineligible',empty);
  actions.peer=await select(p,view,7);const peer=await put('peer-selected');status(peer.state,want,ids[7]);
  actions.deletePeer=await hierarchyAction(p,view,'hide-selected');const deleted=await put('peer-tombstoned');assert(!deleted.state.tree.some(n=>n.id===ids[7])&&!deleted.state.nativeName);status(deleted.state,want);
  if(want)await reject('tombstone-denied',ids[7],'ineligible',deleted);
  actions.undoPeer=await hierarchyAction(p,view,'undo-edit');const pu=await put('peer-undone');assert(pu.state.tree.some(n=>n.id===ids[7])&&pu.state.redo&&!pu.state.nativeName);rawEqual(peer,pu,dir,{pixels:false,tree:false});
  actions.moduleAgain=await select(p,view,1);actions.undoHidden=await hierarchyAction(p,view,'undo-edit');const restored=await put('module-restored');status(restored.state,want,ids[1]);assert(!restored.state.undo&&restored.state.redo&&restored.state.tree[5].visible===true);assert.notDeepEqual(bytes(module,dir,'asset'),bytes(restored,dir,'asset'));assert.deepEqual(bytes(local,dir,'asset'),bytes(restored,dir,'asset'));
  if(want)await selectedDownload('restored-download',ids[1],refs.all,restored);
  actions.redoHidden=await hierarchyAction(p,view,'redo-edit');const rehidden=await put('module-redo-hidden');status(rehidden.state,want,ids[1]);rawEqual(module,rehidden,dir);assert(rehidden.state.undo&&rehidden.state.redo);
  const refile=await load(p,view,glb),fresh=await put('fresh'),freshIds=authored(fresh.state);assert(freshIds[0]>ids.at(-1));rawEqual(local,fresh,dir,{tree:false});status(fresh.state,want);assert(!fresh.state.undo&&!fresh.state.redo&&!fresh.state.nativeName);
  actions.freshModule=await select(p,view,1);const fs=await put('fresh-selected');status(fs.state,want,freshIds[1]);if(want)await reject('prior-id-denied',ids[1],'ineligible',fs);
  const animFile=await load(p,view,animated,'r94-animated-ribbon.glb'),anim=await put('animated');assert(!anim.state.staticExport);status(anim.state,want);const ai=anim.state.tree.findIndex(n=>n.visible&&n.name);actions.animated=await select(p,view,ai);const as=await put('animated-selected');status(as.state,want);if(want)await reject('animated-denied',actions.animated.id,'ineligible',as);
  let reopened=null;
  if(want){
   const rec=downloads.find(x=>x.name==='module-download'),rb=REG(path.join(dir,rec.file));const reopenFile=await load(p,view,rb,'r94-reopen-selected.glb'),ro=await put('reopened');
   const reopenedIds=authored(ro.state,NAMES.slice(0,5),[null,0,1,1,3]);assert(reopenedIds[0]>freshIds.at(-1)&&!ro.state.undo&&!ro.state.redo&&!ro.state.nativeName);status(ro.state,true);assert(ro.state.staticExport);
   actions.reopened=await select(p,view,1);const rs=await put('reopened-selected');status(rs.state,true,reopenedIds[1]);assert.deepEqual(await directBytes(p,reopenedIds[1]),rb);rawEqual(ro,rs,dir,{pixels:false,tree:false});reopened={file:reopenFile,ids:reopenedIds,fromActualDownload:pair(rb),reexportExact:true};
  }
  assert.equal(counter.count,want?4:1);assert.deepEqual(Object.keys(caps).sort(),[...COMMON,...(want?DESIRED:[])].sort());return {view,w,h,want,skip,file,refile,animFile,ids,freshIds,caps,actions,denials,downloads,downloadCount:counter.count,reopened};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+BRANCH_GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,buttonCount:await p.locator('#'+BRANCH).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET)),animated=REG(path.join(B,'crates/tria-assets/fixtures/ribbon.glb')),refs={module:REG(path.join(nativeDir,'module-reference.glb')),deep:REG(path.join(nativeDir,'deep-reference.glb')),all:REG(path.join(nativeDir,'module-all-reference.glb'))};
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,animated,refs,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r94-studio-selected-branch-glb-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),animated:pair(animated),references:Object.fromEntries(Object.entries(refs).map(([n,b])=>[n,pair(b)])),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
