// R95 test-only: exact immutable imported local TRS compare-and-apply; retained genuine controls.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual explicit restore of selected imported local TRS; independent existing edit reference, exact f64 stale checks, undo, camera and export controls';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-assets/fixtures/ribbon.glb','apps/studio/src/r95_restore_imported_transform_tests.rs','scripts/r95-studio-imported-transform/browser.cjs','scripts/r95-studio-imported-transform/verify-imported-transform.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('crates/')||n.startsWith('apps/')&&!n.endsWith('r95_restore_imported_transform_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r95-studio-build-origin-v1');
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
  window.__r95FileSelections=[];window.__r95Clicks=[];window.__r95Pointers=[];window.__r95Input=[];
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r95Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})}},true);
  document.addEventListener('input',e=>{if(e.target instanceof HTMLInputElement&&e.target.id)window.__r95Input.push({id:e.target.id,trusted:e.isTrusted,value:e.target.value})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r95FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r95Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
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

const NAMES=['R95Parent','R95Target','R95Leaf','R95Hidden','R95Peer'],PARENTS=[null,0,1,1,0],RENAMED='R95TargetEdited';
const ASSET='r95-restore-static.glb',WIRES=['static','singular','negative','zero'];
const FRAME='frame-selected',RETURN='return-previous-view',GROUP_FRAME='frame-selected-group',BRANCH='export-selected-branch-glb';
const GROUP='imported-transform-controls',APPLY='restore-imported-transform',STATUS='imported-transform-status';
const TIDS=['local-position-x','local-position-y','local-position-z'],QIDS=['local-rotation-x','local-rotation-y','local-rotation-z','local-rotation-w'],SIDS=['local-scale-x','local-scale-y','local-scale-z'];
const RGBIDS=['authored-base-color-r','authored-base-color-g','authored-base-color-b'];
const T0=[.1,.125,0],Q0=[0,0,.6,.8],S0=[.75,1.1,1],T1=[1,.2,0],Q1=[0,0,.8,.6],S1=[1,.9,1.25],PEER=[-.5,1,0],RGB=[.125,.625,.875];
const promote=a=>a.map(x=>Math.fround(x)===0?0:Math.fround(x)),trs=(a,b,c)=>({translation:promote(a),rotation:promote(b),scale:promote(c)});
const ORIG=trs(T0,Q0,S0),EDIT=trs(T1,Q1,S1),flat=t=>[...t.translation,...t.rotation,...t.scale];
const COMMON=['builtin','builtin-selected','local','selected','translation-draft','translated','translation-undone','translation-redone','scaled','rotated','hidden-selected','hidden','renamed','material','peer-selected','peer-edited','parent-selected','parent-framed','ready','ready-whole','ready-branch','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','manual-restored','manual-whole','manual-branch','manual-undone','returned','peer-tombstoned','peer-undone','fresh','fresh-selected','negative-selected','zero-selected','singular-selected','singular-hidden','singular-target','singular-gizmo-ready','singular-gizmo-held','singular-gizmo-committed','singular-edited','animated','animated-selected'];
const DENIALS=['builtin-denied','no-selection-denied','unchanged-redo','hidden-denied','stale-id','drag-denied','unknown-id','negative-id','fraction-id','unsafe-id','nan-id','inf-id','rounded-translation','rounded-scale','rounded-quaternion','stale-tuple','nan-value','infinite-value','huge-value','zero-scale','zero-quaternion','unchanged-restored','antipodal-noop','tombstone-denied','prior-id-denied','negative-source','zero-source','hidden-singular-denied','animated-denied'];
const EXTRA=['restored','restored-whole','restored-branch','restore-undo','restore-redo','antipode-other','antipode-current','antipode-undone','restore-undone'];
const NO_GLB=new Set(['builtin','builtin-selected','builtin-denied','animated','animated-selected','animated-denied']);
async function state(p){
 const a=await p.evaluate(({group,status,apply})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status),b=g(apply);
  const methods=[typeof studio.selected_imported_transform_json==='function',typeof studio.restore_selected_imported_transform==='function'];
  const restoreNative=methods[0]?JSON.parse(studio.selected_imported_transform_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,timeval:g('timeval').textContent,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,hidden:x.hidden,expanded:x.getAttribute('aria-expanded'),level:x.getAttribute('aria-level')})),
   direct:JSON.parse(studio.frame_selection_state_json()),groupFrame:JSON.parse(studio.frame_group_selection_state_json()),
   legacy:{translation:JSON.parse(studio.selected_local_translation_json()),scale:JSON.parse(studio.selected_local_scale_json()),rotation:JSON.parse(studio.selected_local_rotation_json()),name:JSON.parse(studio.selected_local_name_json()),color:JSON.parse(studio.selected_authored_base_color_json()),visibility:JSON.parse(studio.selected_local_visibility_json()),branch:JSON.parse(studio.selected_branch_export_state_json())},
   nativeMethods:methods,restoreNative,
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,status:st?{role:st.getAttribute('role'),live:st.getAttribute('aria-live'),text:st.textContent.trim()}:null,
    apply:b?{count:document.querySelectorAll('#'+b.id).length,tag:b.tagName,type:b.type,text:b.textContent.trim(),disabled:b.disabled,tabIndex:b.tabIndex,ariaDisabled:b.getAttribute('aria-disabled'),describedBy:b.getAttribute('aria-describedby'),visible:b.getClientRects().length>0,rect:rect(b)}:null}};
 },{group:GROUP,status:STATUS,apply:APPLY});return {...a,active:await focus(p)};
}
function authored(s,names=NAMES,parents=PARENTS){
 assert.deepEqual(s.tree.map(n=>n.name),names);const ids=s.tree.map(n=>n.id);assert(ids.every((x,i)=>Number.isSafeInteger(x)&&x>0&&(!i||x>ids[i-1])));
 assert.deepEqual(s.parents,names.map((_,i)=>({nodeId:String(ids[i]),parentId:parents[i]===null?null:String(ids[parents[i]])})));assert.deepEqual(s.hierarchy.map(x=>x.id),ids);
 assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);return ids;
}
function status(s,want){
 assert.deepEqual(s.nativeMethods,[want,want]);const q=s.controls;
 if(!want){assert.equal(q.group,false);assert.equal(q.apply,null);assert.equal(q.status,null);assert.equal(s.restoreNative,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Restore imported transform'&&q.hidden===false);
 assert(q.status&&q.status.role==='status'&&q.status.live==='polite'&&/restore|transform|select|import|drag|original/i.test(q.status.text));
 assert(q.apply&&q.apply.count===1&&q.apply.tag==='BUTTON'&&q.apply.type==='button'&&q.apply.text==='Restore imported transform'&&q.apply.describedBy?.split(/\s+/).includes(STATUS));
 const n=s.restoreNative;
 if(n!==null){assert.deepEqual(Object.keys(n).sort(),['changed','current','nodeId','original']);assert(typeof n.changed==='boolean'&&Number.isSafeInteger(+n.nodeId)&&+n.nodeId>0&&String(+n.nodeId)===n.nodeId);
  for(const t of [n.current,n.original]){assert.deepEqual(Object.keys(t).sort(),['rotation','scale','translation']);assert([t.translation,t.rotation,t.scale].every((a,i)=>Array.isArray(a)&&a.length===[3,4,3][i]&&a.every(Number.isFinite)));assert(flat(t).every(v=>v===Math.fround(v)&&!Object.is(v,-0)));assert(t.scale.every(v=>v>0));}}
 const disabled=n===null||!n.changed||s.busy||s.dragging;assert.equal(q.apply.disabled,disabled);assert.equal(q.apply.ariaDisabled,String(disabled));assert.equal(q.apply.tabIndex,disabled?-1:0);
}
function expectTrs(s,want,id,current,changed,original=ORIG){status(s,want);if(want)assert.deepEqual(s.restoreNative,{nodeId:String(id),original,current,changed})}
function legacyCurrent(s){const x=s.legacy;assert(x.translation&&x.scale&&x.rotation);return trs(x.translation.translation,x.rotation.rotation,x.scale.scale)}
function stable(a,b,{selection=true,view=true,history=true,framing=true,settings=true,fold=true,transform=true}={}){
 for(const k of ['scene','t','playing','busy','dragging','backend','engine','staticExport','address','physical','nativeMethods'])assert.deepEqual(a[k],b[k],k);
 if(view)for(const k of ['yaw','pitch','zoom'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','parents','nativeName','picked','gizmo'])assert.deepEqual(a[k],b[k],k);
 if(transform)for(const k of ['legacy','restoreNative'])assert.deepEqual(a[k],b[k],k);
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
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r95FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r95FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r95FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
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
 else{const f=await focus(p);if(f.id!==id)await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const a=await focus(p);focusTarget(a,id);rect=a.rect;activation='keyboard'}
 const b=await state(p),n=await p.evaluate(()=>window.__r95Clicks.length);
 if(view==='mobile')await q.tap();else await p.keyboard.press('Enter');
 if(render)await waitFrame(p,10,b.serial);await tick(p);const ev=await p.evaluate(n=>window.__r95Clicks.slice(n),n);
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
 const doc=document(prior,dir),cam=doc.camera,t=doc.nodes[1].translation,org=[1-2*t[0],.5-t[1],t[2]],length=Math.max(.25,Math.min(10,Math.hypot(...cam.eye.map((x,i)=>x-org[i]))*.18));
 const pp=[.65,1.05].map(k=>cameraProjection(doc,[org[0],org[1]+length*k,org[2]]));
 const q=await p.evaluate(pp=>{const r=document.getElementById('viewport').getBoundingClientRect(),v=pp.map(([x,y])=>({x:r.x+(x+1)*r.width/2,y:r.y+(1-y)*r.height/2,ndc:[x,y]}));return {start:v[0],end:v[1],viewport:[innerWidth,innerHeight],hits:v.map(v=>document.elementFromPoint(v.x,v.y)?.tagName)}},pp);
 assert.deepEqual(q.hits,['CANVAS','CANVAS']);assert(Math.hypot(q.start.x-q.end.x,q.start.y-q.end.y)>4);return q;
}
const touch=(cdp,type,points)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points.map(v=>({id:11,x:v.x,y:v.y,radiusX:2,radiusY:2,force:.8}))});
const captured=(p,id)=>p.evaluate(id=>document.getElementById('viewport').hasPointerCapture(id),id);
const pointers=(p,n)=>p.evaluate(n=>window.__r95Pointers.slice(n),n);
function typed(es,k,id,t){return es.some(x=>x.type===k&&x.id===id&&x.pointerType===t&&x.trusted===true)}
async function directBytes(p,id){return Buffer.from(await p.evaluate(id=>Array.from(studio.export_selected_static_branch_glb(id)),id))}
async function download(p,dir,view,name,id,reference,before,counter,target){
 const n=counter.count,pending=p.waitForEvent('download');let action;
 if(target)action=await hierarchyAction(p,view,BRANCH,false);
 else{
  const btn=p.locator('#export-glb');await btn.scrollIntoViewIfNeeded();const i=await p.evaluate(()=>window.__r95Clicks.length);
  if(view==='mobile')await btn.tap();else await btn.click();
  await tick(p);const ev=await p.evaluate(i=>window.__r95Clicks.slice(i),i);
  assert.equal(ev.length,1);assert.equal(ev[0].id,'export-glb');assert(ev[0].trusted);action={id:'export-glb',activation:view==='mobile'?'touch':'pointer',event:ev[0],serialBefore:before.state.serial,serialAfter:(await state(p)).serial};
 }
 const dl=await pending;assert.equal(await dl.failure(),null);const filename=target?'Tria-Studio-selected-branch.glb':'Tria-Studio-local-asset.glb';assert.equal(dl.suggestedFilename(),filename);
 const file=view+'-'+name+'.download.glb';await dl.saveAs(path.join(dir,file));const b=REG(path.join(dir,file));assert.equal(counter.count,n+1);
 if(target){assert.deepEqual(b,reference);assert.deepEqual(await directBytes(p,id),b);assert.deepEqual(await directBytes(p,id),b);}
 else assert.deepEqual(b,bytes(before,dir,'asset'));
 return {file,...pair(b),name,filename,id,action,downloadDelta:1,reference:target?pair(reference):null,exactRepeatedNative:target};
}

function glbParts(b){
 assert(b.length>=28&&b.subarray(0,4).toString()==='glTF'&&b.readUInt32LE(4)===2&&b.readUInt32LE(8)===b.length);
 const n=b.readUInt32LE(12);assert(n%4===0&&b.subarray(16,20).toString()==='JSON'&&20+n+8<=b.length);
 const j=JSON.parse(b.subarray(20,20+n).toString('utf8')),z=b.readUInt32LE(20+n);assert(z%4===0&&b.subarray(24+n,28+n).toString('hex')==='42494e00'&&28+n+z===b.length);return {j,bin:b.subarray(28+n)};
}
function sunDirection(j,az,el){
 const rows=j.nodes.filter(x=>x.name==='sun');assert.equal(rows.length,1);const n=rows[0];assert.equal(n,j.nodes.at(-1));assert.deepEqual(Object.keys(n).sort(),['extensions','name','rotation']);
 assert.deepEqual(n.extensions,{KHR_lights_punctual:{light:0}});assert.deepEqual(j.extensions.KHR_lights_punctual,{lights:[{color:[1,.95689654,.9051724],intensity:5.8,type:'directional'}]});
 const q=n.rotation;assert(Array.isArray(q)&&q.length===4&&q.every(Number.isFinite));const [x,y,z,w]=q;assert(x<0&&y<0&&z===0&&w>0&&Math.abs(q.reduce((a,v)=>a+v*v,0)-1)<=2e-6);
 const actual=[-2*(x*z+w*y),-2*(y*z-w*x),-(1-2*(x*x+y*y))],expected=[-Math.sin(az)*Math.cos(el),-Math.sin(el),-Math.cos(az)*Math.cos(el)];
 assert(actual.every((v,i)=>Math.abs(v-expected[i])<=2e-6));return q;
}
function wholeCross(browserRaw,nativeRaw,settings){
 assert.equal(settings.light,'-16');assert.equal(settings.elev,'49');const a=glbParts(browserRaw),b=glbParts(nativeRaw);
 const browserSun=sunDirection(a.j,Math.fround(-16*Math.PI/180),Math.fround(49*Math.PI/180)),nativeSun=sunDirection(b.j,Math.fround(-.28),Math.fround(.85));
 delete a.j.nodes.at(-1).rotation;delete b.j.nodes.at(-1).rotation;assert.deepEqual(a.j,b.j);assert.deepEqual(a.bin,b.bin);
 return {browser:pair(browserRaw),native:pair(nativeRaw),browserSun,nativeSun,excludedField:'last synthetic sun rotation only',authoredJsonAndCompleteBinExact:true};
}
async function typeField(p,view,id,value){
 const q=p.locator('#'+id);let rect;
 if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);assert(await p.evaluate(({id,x,y})=>document.elementFromPoint(x,y)?.closest('#'+id)?.id===id,{id,x:r.x+r.width/2,y:r.y+r.height/2}));rect={x:r.x,y:r.y,w:r.width,h:r.height};await q.tap()}
 else{const f=await focus(p);if(f.id!==id)await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const a=await focus(p);focusTarget(a,id);rect=a.rect}
 assert.equal((await focus(p)).id,id);const serial=(await state(p)).serial,n=await p.evaluate(()=>window.__r95Input.length);
 await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');await p.keyboard.type(String(value));assert.equal(await q.inputValue(),String(value));
 await tick(p);assert.equal((await state(p)).serial,serial);const events=await p.evaluate(n=>window.__r95Input.slice(n),n);
 assert(events.length&&events.every(x=>x.id===id&&x.trusted)&&events.at(-1).value===String(value));return {id,value:String(value),rect,events,serial};
}
async function edit(p,view,fields,values,apply,tab='tab-inspector',render=true){
 await goTab(p,tab,view);const draft=[];for(let i=0;i<fields.length;i++)draft.push(await typeField(p,view,fields[i],values[i]));
 const action=await button(p,view,apply,render);return {draft,action};
}
async function gesture(p,c,view,dir,prior,put,hold,finish,commit=false,onHeld=null){
 await p.locator('#viewport').scrollIntoViewIfNeeded();const pts=await pointerPoints(p,dir,prior),n=await p.evaluate(()=>window.__r95Pointers.length),cdp=view==='mobile'?await c.newCDPSession(p):null,ptr=cdp?'touch':'mouse';
 if(cdp)await touch(cdp,'touchStart',[pts.start]);else{await p.mouse.move(pts.start.x,pts.start.y);await p.mouse.down()}
 await tick(p);const ds=(await pointers(p,n)).filter(x=>x.type==='pointerdown'&&x.trusted&&x.target==='CANVAS');assert.equal(ds.length,1);const owner=ds[0].id;assert.equal(ds[0].pointerType,ptr);assert(await captured(p,owner)&& (await state(p)).dragging);
 if(cdp)await touch(cdp,'touchMove',[pts.end]);else await p.mouse.move(pts.end.x,pts.end.y);
 await p.waitForFunction(()=>gizmoDragging()&&!dirty&&!busy);const held=await put(hold);assert(held.state.dragging&&await captured(p,owner));assert.notDeepEqual(bytes(held,dir,'asset'),bytes(prior,dir,'asset'));assert(typed(await pointers(p,n),'pointermove',owner,ptr));if(onHeld)await onHeld(held);
 if(commit){if(cdp)await touch(cdp,'touchEnd',[]);else await p.mouse.up()}
 else if(cdp)await touch(cdp,'touchCancel',[]);else{await p.keyboard.press('Escape');await tick(p);await p.mouse.up()}
 await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&!busy);const row=await put(finish);assert(!await captured(p,owner));const events=await pointers(p,n);assert(events.every(x=>x.trusted)&&typed(events,commit?'pointerup':cdp?'pointercancel':'pointerup',owner,ptr));
 if(!commit)rawEqual(prior,row,dir,{pixels:false});else assert.notDeepEqual(bytes(prior,dir,'asset'),bytes(row,dir,'asset'));
 return {points:pts,owner,pointerType:ptr,down:ds[0],captureAtStart:true,heldCapture:true,events,end:commit?'commit':cdp?'touchCancel':'Escape',captureAfter:false};
}
async function deny(p,dir,view,name,id,expected,kind,before,caps){
 const result=await p.evaluate(({id,expected})=>{
  const value=x=>typeof x==='string'?({negative:-1,fraction:1.5,unsafe:Number.MAX_SAFE_INTEGER+1,maxsafe:Number.MAX_SAFE_INTEGER,nan:NaN,inf:Infinity,huge:1e300,negzero:-0})[x]:x;
  const repr=x=>Number.isNaN(x)?'NaN':x===Infinity?'Infinity':x===-Infinity?'-Infinity':Object.is(x,-0)?'-0':String(x);
  const args=[value(id),...expected.map(value)],actualArgs=args.map(repr),f32Args=args.slice(1).map(x=>repr(Math.fround(x)));
  try{return {returned:studio.restore_selected_imported_transform(...args),threw:false,actualArgs,f32Args}}catch(e){return {returned:null,threw:true,message:String(e),actualArgs,f32Args}}
 },{id,expected});
 if(kind==='false')assert.deepEqual([result.returned,result.threw],[false,false],name);
 else assert(result.threw&&result.returned===null&& (kind==='id'?/safe|integer|id/i:kind==='world'?/world|subtree|invert|finite|singular/i:/finite|transform|scale|quaternion|unit|number|represent/i).test(result.message),result);
 await tick(p);const row=await capture(p,dir,view+'-'+name);assert(!(name in caps));caps[name]=row;noChange(before,row,dir);return {name,id,expected,kind,result};
}
function historyAt(a,u,r){assert.deepEqual([a.state.undo,a.state.redo],[u,r])}
function trsDelta(a,b,dir,from,to){
 const x=document(a,dir),y=document(b,dir);const old=x.nodes[1],next=y.nodes[1];
 for(const k of ['translation','rotation','scale']){assert.deepEqual(promote(old[k]),from[k]);assert.deepEqual(promote(next[k]),to[k]);next[k]=old[k]}
 assert.deepEqual(x,y);
}
async function lane(browser,origin,url,view,w,h,signals,wires,animated,refs,oracle,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 const caps={},actions={},denials=[],downloads=[],files={},crossWhole={};const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 const reject=async(n,id,x,k,b)=>denials.push(await deny(p,dir,view,n,id,x,k,b,caps));
 const dl=async(n,id,ref,b,target)=>{downloads.push(await download(p,dir,view,n,id,ref,b,counter,target));const q=await put(n);noChange(b,q,dir);return q};
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin'),want=builtin.state.nativeMethods[0];assert(!builtin.state.staticExport);status(builtin.state,want);
  const bi=builtin.state.tree.findIndex(n=>n.visible&&n.name);actions.builtin=await select(p,view,bi,0);const bs=await put('builtin-selected');status(bs.state,want);assert(bs.state.restoreNative===null);if(want)await reject('builtin-denied',actions.builtin.id,flat(ORIG),'false',bs);
  files.static=await load(p,view,wires.static,ASSET);const local=await put('local'),ids=authored(local.state);historyAt(local,false,false);status(local.state,want);assert(local.state.staticExport&&!local.state.nativeName&&local.state.restoreNative===null);
  if(want)await reject('no-selection-denied',ids[1],flat(ORIG),'false',local);
  actions.target=await select(p,view,1);const selected=await put('selected');expectTrs(selected.state,want,ids[1],ORIG,false);assert.deepEqual(legacyCurrent(selected.state),ORIG);
  await goTab(p,'tab-inspector',view);await tabTo(p,'apply-local-translation');await p.keyboard.press('Tab');const legacyFrame=await focus(p);assert.equal(legacyFrame.id,FRAME);await p.keyboard.press('Shift+Tab');const legacyBack=await focus(p);assert.equal(legacyBack.id,'apply-local-translation');actions.legacyTab={frame:legacyFrame,back:legacyBack};
  actions.translationFields=[];for(let i=0;i<TIDS.length;i++)actions.translationFields.push(await typeField(p,view,TIDS[i],T1[i]));
  const draft=await put('translation-draft');noChange(selected,draft,dir);actions.translate=await button(p,view,'apply-local-translation');const tr=await put('translated');expectTrs(tr.state,want,ids[1],trs(T1,Q0,S0),true);historyAt(tr,true,false);
  actions.undoT=await hierarchyAction(p,view,'undo-edit');const un=await put('translation-undone');historyAt(un,false,true);rawEqual(selected,un,dir);expectTrs(un.state,want,ids[1],ORIG,false);
  if(want)await reject('unchanged-redo',ids[1],flat(ORIG).map((x,i)=>i===2?'negzero':x),'false',un);
  actions.redoT=await hierarchyAction(p,view,'redo-edit');const rd=await put('translation-redone');rawEqual(tr,rd,dir);historyAt(rd,true,false);
  actions.scale=await edit(p,view,SIDS,S1,'apply-local-scale');const sc=await put('scaled');expectTrs(sc.state,want,ids[1],trs(T1,Q0,S1),true);
  actions.rotate=await edit(p,view,QIDS,Q1,'apply-local-rotation');const ro=await put('rotated');expectTrs(ro.state,want,ids[1],EDIT,true);assert.deepEqual(legacyCurrent(ro.state),EDIT);
  assert.deepEqual(flat(ORIG),oracle.original);assert.deepEqual(flat(EDIT),oracle.edited);
  actions.hidden=await select(p,view,3);const hs=await put('hidden-selected');status(hs.state,want);
  actions.hide=await hierarchyAction(p,view,'toggle-local-visibility');const hh=await put('hidden');status(hh.state,want);assert(hh.state.tree[3].visible===false&&hh.state.restoreNative===null);if(want)await reject('hidden-denied',ids[3],flat(trs([.125,.75,0],[0,0,0,1],[1,1,1])),'false',hh);
  actions.targetAgain=await select(p,view,1);actions.rename=await edit(p,view,['node-name'],[RENAMED],'apply-node-name','tab-tree',false);const ren=await put('renamed');assert.equal(ren.state.nativeName,RENAMED);expectTrs(ren.state,want,ids[1],EDIT,true);
  actions.material=await edit(p,view,RGBIDS,RGB,'apply-authored-base-color');const mat=await put('material');expectTrs(mat.state,want,ids[1],EDIT,true);
  actions.peer=await select(p,view,4);const peerSelected=await put('peer-selected');if(want)await reject('stale-id',ids[1],flat(EDIT),'false',peerSelected);
  actions.peerEdit=await edit(p,view,TIDS,PEER,'apply-local-translation');const peer=await put('peer-edited');assert.deepEqual(legacyCurrent(peer.state).translation,promote(PEER));
  actions.view=await prepareView(p,view);actions.parent=await select(p,view,0);const ps=await put('parent-selected');actions.frame=await inspectorAction(p,view,GROUP_FRAME);const pf=await put('parent-framed');cameraOnly(ps,pf,dir);
  actions.ready=await select(p,view,1);const ready=await put('ready');expectTrs(ready.state,want,ids[1],EDIT,true);crossWhole.ready=wholeCross(bytes(ready,dir,'asset'),refs.readyWhole,ready.state.settings);
  await dl('ready-whole',null,null,ready,false);await dl('ready-branch',ids[1],refs.readyBranch,caps['ready-whole'],true);
  actions.gizmoShow=await inspectorAction(p,view,'gizmo-visible');const gr=await put('gizmo-ready');assert(gr.state.gizmo.visible&&gr.state.gizmo.hasTarget);rawEqual(ready,gr,dir,{pixels:false});
  actions.gizmoGesture=await gesture(p,c,view,dir,gr,put,'gizmo-held','gizmo-cancelled',false,want?async held=>{status(held.state,true);await reject('drag-denied',ids[1],flat(legacyCurrent(held.state)),'false',held)}:null);
  actions.gizmoHide=await inspectorAction(p,view,'gizmo-visible');const gh=await put('gizmo-hidden');rawEqual(ready,gh,dir);expectTrs(gh.state,want,ids[1],EDIT,true);
  actions.manualT=await edit(p,view,TIDS,T0,'apply-local-translation');actions.manualS=await edit(p,view,SIDS,S0,'apply-local-scale');actions.manualQ=await edit(p,view,QIDS,Q0,'apply-local-rotation');const manual=await put('manual-restored');expectTrs(manual.state,want,ids[1],ORIG,false);
  stable(ready.state,manual.state,{history:false,transform:false});trsDelta(ready,manual,dir,EDIT,ORIG);assert.notDeepEqual(bytes(ready,dir,'pixels'),bytes(manual,dir,'pixels'));crossWhole.manual=wholeCross(bytes(manual,dir,'asset'),refs.restoredWhole,manual.state.settings);
  await dl('manual-whole',null,null,manual,false);await dl('manual-branch',ids[1],refs.restoredBranch,caps['manual-whole'],true);
  actions.manualUndo=[];for(let i=0;i<3;i++)actions.manualUndo.push(await hierarchyAction(p,view,'undo-edit'));
  const mu=await put('manual-undone');rawEqual(ready,mu,dir);historyAt(mu,true,true);expectTrs(mu.state,want,ids[1],EDIT,true);
  let final=mu;
  if(want){
   const ex=flat(EDIT);
   for(const [n,arg,k]of [['unknown-id','maxsafe','false'],['negative-id','negative','id'],['fraction-id','fraction','id'],['unsafe-id','unsafe','id'],['nan-id','nan','id'],['inf-id','inf','id']])await reject(n,arg,ex,k,mu);
   const modify=(i,v)=>ex.map((x,j)=>i===j?v:x);
   const nearT=modify(0,1+2**-25),nearS=modify(7,1+2**-25),nearQ=modify(5,ex[5]+2**-30);for(const [n,x]of [['rounded-translation',nearT],['rounded-scale',nearS],['rounded-quaternion',nearQ]]){assert.deepEqual(promote(x),ex);assert.notDeepEqual(x,ex);await reject(n,ids[1],x,'false',mu)}
   await reject('stale-tuple',ids[1],flat(ORIG),'false',mu);await reject('nan-value',ids[1],modify(0,'nan'),'numeric',mu);await reject('infinite-value',ids[1],modify(1,'inf'),'numeric',mu);await reject('huge-value',ids[1],modify(0,'huge'),'numeric',mu);await reject('zero-scale',ids[1],modify(7,0),'numeric',mu);await reject('zero-quaternion',ids[1],ex.map((x,i)=>i>=3&&i<7?0:x),'numeric',mu);
   actions.restore=await inspectorAction(p,view,APPLY);const restored=await put('restored');expectTrs(restored.state,true,ids[1],ORIG,false);rawEqual(manual,restored,dir);crossWhole.restored=wholeCross(bytes(restored,dir,'asset'),refs.restoredWhole,restored.state.settings);stable(ready.state,restored.state,{history:false,transform:false});historyAt(restored,true,false);
   await dl('restored-whole',null,null,restored,false);await dl('restored-branch',ids[1],refs.restoredBranch,caps['restored-whole'],true);
   await reject('unchanged-restored',ids[1],flat(ORIG),'false',restored);
   actions.undoRestore=await hierarchyAction(p,view,'undo-edit');const ur=await put('restore-undo');rawEqual(mu,ur,dir);historyAt(ur,true,true);
   actions.redoRestore=await hierarchyAction(p,view,'redo-edit');const rr=await put('restore-redo');rawEqual(restored,rr,dir);historyAt(rr,true,false);
   actions.antipodeOther=await edit(p,view,QIDS,Q1,'apply-local-rotation');const ao=await put('antipode-other');expectTrs(ao.state,true,ids[1],trs(T0,Q1,S0),true);
   actions.antipode=await edit(p,view,QIDS,Q0.map(x=>-x),'apply-local-rotation');const anti=await put('antipode-current');expectTrs(anti.state,true,ids[1],trs(T0,Q0.map(x=>-x),S0),false);await reject('antipodal-noop',ids[1],flat(legacyCurrent(anti.state)),'false',anti);
   actions.antiUndo=[];for(let i=0;i<2;i++)actions.antiUndo.push(await hierarchyAction(p,view,'undo-edit'));const ar=await put('antipode-undone');rawEqual(restored,ar,dir);
   actions.restoreUndone=await hierarchyAction(p,view,'undo-edit');final=await put('restore-undone');rawEqual(ready,final,dir);
  }
  actions.return=await inspectorAction(p,view,RETURN);const returned=await put('returned');cameraOnly(final,returned,dir);
  actions.deletePeerSelect=await select(p,view,4);actions.deletePeer=await hierarchyAction(p,view,'hide-selected');const tomb=await put('peer-tombstoned');assert(!tomb.state.tree.some(n=>n.id===ids[4]));if(want)await reject('tombstone-denied',ids[4],flat(trs(PEER,[0,0,0,1],[1,1,1])),'false',tomb);
  actions.undoPeer=await hierarchyAction(p,view,'undo-edit');const pu=await put('peer-undone');assert(pu.state.tree.some(n=>n.id===ids[4])&&pu.state.redo);
  files.fresh=await load(p,view,wires.static,ASSET);const fresh=await put('fresh'),freshIds=authored(fresh.state);assert(freshIds[0]>ids.at(-1));rawEqual(local,fresh,dir,{tree:false});historyAt(fresh,false,false);
  actions.freshSelect=await select(p,view,1);const fs=await put('fresh-selected');expectTrs(fs.state,want,freshIds[1],ORIG,false);if(want)await reject('prior-id-denied',ids[1],flat(ORIG),'false',fs);
  for(const k of ['negative','zero']){files[k]=await load(p,view,wires[k],'r95-restore-'+k+'.glb');actions[k]=await select(p,view,1);const x=await put(k+'-selected');status(x.state,want);assert(x.state.staticExport&&x.state.restoreNative===null);if(want)await reject(k+'-source',actions[k].id,flat(ORIG),'false',x)}
  files.singular=await load(p,view,wires.singular,'r95-restore-singular.glb');actions.singular=await select(p,view,3);const ss=await put('singular-selected');const singularIds=authored(ss.state);actions.singularHide=await hierarchyAction(p,view,'toggle-local-visibility');const sh=await put('singular-hidden');assert(sh.state.tree[3].visible===false);
  actions.singularTarget=await select(p,view,1);const st=await put('singular-target');assert.deepEqual(legacyCurrent(st.state),ORIG);
  actions.singularShow=await inspectorAction(p,view,'gizmo-visible');const sg=await put('singular-gizmo-ready');actions.singularGesture=await gesture(p,c,view,dir,sg,put,'singular-gizmo-held','singular-gizmo-committed',true);
  actions.singularHideGizmo=await inspectorAction(p,view,'gizmo-visible');const se=await put('singular-edited');assert.notDeepEqual(legacyCurrent(se.state),ORIG);assert(se.state.tree[3].visible===false&&se.state.undo&&se.state.nativeName===NAMES[1]);
  if(want)await reject('hidden-singular-denied',singularIds[1],flat(legacyCurrent(se.state)),'world',se);
  files.animated=await load(p,view,animated,'r95-animated-ribbon.glb');const an=await put('animated');assert(!an.state.staticExport);status(an.state,want);
  const ai=an.state.tree.findIndex(x=>x.visible&&x.name);actions.animated=await select(p,view,ai);const ans=await put('animated-selected');if(want)await reject('animated-denied',actions.animated.id,flat(ORIG),'false',ans);
  assert.equal(counter.count,want?6:4);assert.deepEqual(Object.keys(caps).sort(),[...COMMON,...(want?[...DENIALS,...EXTRA]:[])].sort());assert.deepEqual(denials.map(x=>x.name),want?DENIALS:[]);
  return {view,w,h,want,skip,files,ids,freshIds,singularIds,caps,actions,denials,downloads,crossWhole,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,buttonCount:await p.locator('#'+APPLY).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracleBytes=REG(path.join(nativeDir,'oracle.json')),oracle=JSON.parse(oracleBytes),wires=Object.fromEntries(WIRES.map(k=>[k,REG(path.join(nativeDir,'r95-restore-'+k+'.glb'))])),animated=REG(path.join(B,'crates/tria-assets/fixtures/ribbon.glb'));
 const refs=Object.fromEntries(Object.entries({readyWhole:'ready.glb',restoredWhole:'reference-restored.glb',readyBranch:'ready-branch.glb',restoredBranch:'restored-branch.glb'}).map(([k,n])=>[k,REG(path.join(nativeDir,n))]));
 assert.deepEqual(oracle.original,flat(ORIG));assert.deepEqual(oracle.edited,flat(EDIT));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,wires,animated,refs,oracle,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r95-studio-imported-transform-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracleBytes),wires:Object.fromEntries(Object.entries(wires).map(([n,b])=>[n,pair(b)])),animated:pair(animated),references:Object.fromEntries(Object.entries(refs).map(([n,b])=>[n,pair(b)])),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
