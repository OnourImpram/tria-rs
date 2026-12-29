// R90 test-only: exact local XYZW orientation and retained translation, scale, gizmo and history controls.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio explicit authored parent-local XYZW quaternion for eligible selected static local GLB; exact one history edit and bounded subtree; no Euler/world/animation/physics/GPU claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r90_local_rotation_tests.rs','scripts/r90-studio-local-rotation/rotation-browser.cjs','scripts/r90-studio-local-rotation/verify-rotation.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r90_local_rotation_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r90-studio-build-origin-v1');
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
  window.__r90FileSelections=[];window.__r90Events=[];window.__r90Pointers=[];
  for(const kind of ['click','change','keydown'])document.addEventListener(kind,e=>{const target=e.target instanceof Element?e.target.closest('#apply-local-scale,#apply-local-translation,#gizmo-mode,#gizmo-visible,#toggle-local-visibility,#undo-edit,#redo-edit,#local-scale-x,#local-scale-y,#local-scale-z,#apply-local-rotation,#local-rotation-x,#local-rotation-y,#local-rotation-z,#local-rotation-w'):null;if(target)window.__r90Events.push({kind,id:target.id,trusted:e.isTrusted,detail:e.detail??null,pointerType:e.pointerType??null,key:e.key??null,value:target.value??null})},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r90Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r90FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)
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


const NAMES=['R90OrientationParent','R90OrientationChild','R90OrientationGrandchild','R90OrientationPeer'];
const WIRES={static:'r90-local-rotation-static.glb',negative:'r90-local-rotation-negative.glb',zero:'r90-local-rotation-zero.glb',animated:'r90-local-rotation-animated.glb'};
const BEFORE=[0,0,1,0],AFTER=[.5,.5,.5,.5],IDENTITY=[0,0,0,1],SCALE=[.75,1,1],SCALED=[1.25,.5,1.5],POS=[.75,.125,0],TRANSLATED=[.75,.375,0];
const GROUP='local-rotation-controls',STATUS='local-rotation-status',APPLY='apply-local-rotation',IDS=['local-rotation-x','local-rotation-y','local-rotation-z','local-rotation-w'];
const COMMON=['builtin','builtin-selected','animated','animated-selected','negative-selected','zero-selected','zero-hidden','zero-parent','zero-restored','local','child','parent','child-again','legacy-draft','legacy-translated','legacy-undo','scale-draft','scale-applied','scale-undo','legacy-rotate-mode','legacy-scale-mode','legacy-translate-mode','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','fresh','fresh-child','hidden-parent','hidden-child','visibility-restored','final-child'];
const DESIRED=['draft-blank','denied-blank','draft-stale','stale-parent','reselected','draft-valid','draft-enter','applied','undone','redone','restored-rotation'];
const DENIALS=['builtin-denied','animated-denied','negative-source','zero-source','hidden-singular-descendant','active-drag','stale-selection','stale-after-apply','antipodal-applied','wrong-id','unknown-id','wrong-expected','no-op','antipodal-no-op','negative-id','fractional-id','oversize-id','nan-id','infinite-id','zero-next','nonunit-next','nan-next','infinite-next','over-one-rounded','zero-expected','nonunit-expected','nan-expected','no-target','old-id-after-reimport','hidden-ancestor'];
async function state(p){
 const a=await p.evaluate(({group,status,apply,ids})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status),button=g(apply),read=typeof studio.selected_local_rotation_json==='function'?JSON.parse(studio.selected_local_rotation_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  const ctl=x=>x?{count:document.querySelectorAll('#'+x.id).length,tag:x.tagName,type:x.type,value:x.value,disabled:x.disabled,tabIndex:x.tabIndex,ariaDisabled:x.getAttribute('aria-disabled'),label:x.labels?.[0]?.textContent.trim()??x.getAttribute('aria-label'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:rect(x)}:null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,notice:g('notice').textContent,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),dragging:gizmoDragging(),clips:JSON.parse(studio.clips_json()),legacy:JSON.parse(studio.selected_local_translation_json()),legacyScale:JSON.parse(studio.selected_local_scale_json()),visibility:JSON.parse(studio.selected_local_visibility_json()),
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex})),
   nativeMethods:[typeof studio.selected_local_rotation_json==='function',typeof studio.apply_selected_local_rotation==='function'],native:read,
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,visible:!!gr?.getClientRects().length,status:st?{role:st.getAttribute('role'),text:st.textContent.trim(),live:st.getAttribute('aria-live')}:null,fields:ids.map(id=>ctl(g(id))),apply:button?{...ctl(button),text:button.textContent.trim()}:null,afterScale:!!gr&&!!g('local-scale-controls')&&!!(g('local-scale-controls').compareDocumentPosition(gr)&Node.DOCUMENT_POSITION_FOLLOWING)}};
 },{group:GROUP,status:STATUS,apply:APPLY,ids:IDS});return {...a,active:await focus(p)};
}
function authored(s){
 assert.deepEqual(s.tree.map(n=>n.name),NAMES);assert.deepEqual(s.tree.map(n=>n.depth),[0,1,2,1]);const ids=s.tree.map(n=>n.id);
 assert(ids.every((id,i)=>Number.isSafeInteger(id)&&id>0&&(i===0||id>ids[i-1])));assert.deepEqual(s.hierarchy.map(x=>x.id),ids);
 assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);assert.deepEqual(s.hierarchy.map(x=>x.selected),s.tree.map(n=>String(n.selected)));return ids;
}
function target(s,want,id=null,rotation=null,{draft=false,drag=false}={}){
 const q=s.controls;assert.deepEqual(s.nativeMethods,[want,want]);
 if(!want){assert.equal(q.group,false);assert.equal(s.native,null);assert.deepEqual(q.fields,[null,null,null,null]);assert.equal(q.apply,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Local rotation quaternion (XYZW)'&&q.afterScale);
 assert(q.status&&q.status.role==='status'&&q.status.live==='polite'&&q.status.text&&/local|rotation|quaternion|select|static/i.test(q.status.text));
 assert.equal(q.fields.length,4);q.fields.forEach((f,i)=>{assert(f&&f.count===1&&f.tag==='INPUT'&&f.type==='number'&&f.label===['Local rotation X','Local rotation Y','Local rotation Z','Local rotation W'][i]&&f.describedBy?.split(/\s+/).includes(STATUS));assert.equal(f.disabled,id===null||drag)});
 assert(q.apply&&q.apply.count===1&&q.apply.tag==='BUTTON'&&q.apply.type==='button'&&q.apply.text==='Apply local rotation'&&q.apply.describedBy?.split(/\s+/).includes(STATUS));
 if(id===null||drag){assert.equal(q.apply.ariaDisabled,'true');assert(q.apply.disabled||q.apply.tabIndex===-1);if(id===null)assert.equal(s.native,null);else assert(s.native===null||s.native.nodeId===String(id))}
 else{assert.equal(q.hidden,false);assert.equal(q.apply.ariaDisabled,'false');assert.equal(q.apply.disabled,false);assert.equal(q.apply.tabIndex,0);assert.deepEqual(s.native,{nodeId:String(id),rotation});if(!draft){assert.deepEqual(q.fields.map(f=>Number(f.value)),rotation);assert(q.fields.every(f=>f.value!==''))}}
}
function stable(a,b,{selection=true,history=true,gizmo=true,native=true}={}){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','clips'])assert.deepEqual(a[k],b[k],k);
 if(gizmo)for(const k of ['gizmo','dragging'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','nativeName','picked','visibility'])assert.deepEqual(a[k],b[k],k);
 if(native)for(const k of ['native','legacy','legacyScale'])assert.deepEqual(a[k],b[k],k);
}
async function capture(p,dir,stem){
 await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const encode=v=>{let raw='';for(let i=0;i<v.length;i+=16384)raw+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(raw)};
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:encode(b),doc:studio.export_scene_json(),packet:JSON.parse(studio.export_scene_json_packet()),glb:studio.can_export_static_glb()?encode(studio.export_static_glb()):null};
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);assert(Number.isSafeInteger(s.serial)&&s.serial>0&&s.backend==='CPU · Rust/WASM'&&s.engine==='cpu');
 const b=Buffer.from(f.raw,'base64'),doc=Buffer.from(f.doc,'utf8');assert.equal(b.length,f.w*f.h*4);assert(b.some((x,i)=>x!==b[i%4]));
 assert.equal(f.packet.document,f.doc);assert(Array.isArray(f.packet.omissions));
 const pixels={file:stem+'.rgba',w:f.w,h:f.h,serial:f.serial,...pair(b)},document={file:stem+'.json',...pair(doc)},glb=f.glb===null?null:Buffer.from(f.glb,'base64'),asset=glb===null?null:{file:stem+'.glb',...pair(glb)};
 const rows=[[pixels,b],[document,doc]];if(asset)rows.push([asset,glb]);for(const [r,v] of rows)fs.writeFileSync(path.join(dir,r.file),v,{flag:'wx'});
 return {state:s,pixels,document,asset,omissions:f.packet.omissions};
}
function bytes(a,dir,k){return a[k]===null?null:REG(path.join(dir,a[k].file))}
function rawEqual(a,b,dir,{pixels=true}={}){for(const k of ['pixels','document','asset'])if(k!=='pixels'||pixels)assert.deepEqual(bytes(a,dir,k),bytes(b,dir,k),k);assert.deepEqual(a.omissions,b.omissions)}
function noChange(a,b,dir){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,dir)}
function historyAt(x,undo,redo){assert.deepEqual([x.state.undo,x.state.redo],[undo,redo])}
function docPair(a,b,dir,field,before,after){
 const d=JSON.parse(bytes(a,dir,'document')),e=JSON.parse(bytes(b,dir,'document'));assert.deepEqual(d.nodes.map(n=>n.name),NAMES);assert.deepEqual(e.nodes.map(n=>n.name),NAMES);
 assert.deepEqual(d.nodes[1][field],before);assert.deepEqual(e.nodes[1][field],after);e.nodes[1][field]=before;assert.deepEqual(d,e);
}
function docLocal(a,dir,index,field,val){assert.deepEqual(JSON.parse(bytes(a,dir,'document')).nodes[index][field],val)}
async function load(p,view,glb,name){
 const b=await state(p),pending=p.waitForEvent('filechooser');if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r90FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r90FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r90FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);await waitFrame(p,10,b.serial);await tick(p);return f;
}
async function goTab(p,id,view){
 const current=await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id),ids=['tab-scenes','tab-inspector','tab-tree'];
 if(view==='mobile'){await p.locator('#'+id).tap();assert.equal((await state(p)).tab,id);return}
 const from=ids.indexOf(current),to=ids.indexOf(id);assert(from>=0&&to>=0);const f=await focus(p);if(f.id!==current)await tabTo(p,current,f.path.includes('aside')&&f.id!==SKIP);
 for(let i=from;i!==to;i+=from<to?1:-1)await p.keyboard.press(from<to?'ArrowRight':'ArrowLeft');
 assert.equal((await focus(p)).id,id);assert.equal((await state(p)).tab,id);
}
async function select(p,view,index,scene=10){
 await goTab(p,'tab-tree',view);const b=await state(p),node=b.tree[index];assert(node&&Number.isSafeInteger(node.id));
 if(view==='mobile')await p.locator('#tree > [role=treeitem]').nth(index).tap();
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');for(let i=0;i<index;i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,node.id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter')}
 await waitFrame(p,scene,b.serial);await tick(p);const s=await state(p);assert.equal(s.nativeName,node.name);assert.equal(s.picked,node.name);assert.deepEqual(s.tree.filter(n=>n.selected).map(n=>n.id),[node.id]);assert.equal(s.hierarchy.find(n=>n.id===node.id).tabIndex,0);if(view==='desktop')assert.equal(s.active.nodeId,node.id);return {index,id:node.id,name:node.name,focus:s.active,activation:view==='mobile'?'touch':'keyboard'};
}
async function checkLegacyTab(p,view){
 await goTab(p,'tab-tree',view);const enter=await tabTo(p,'clear-pick');assert(enter.trace.every(x=>!IDS.includes(x.id)&&x.id!==APPLY));await p.keyboard.press('Tab');const row=await focus(p);assert(row.nodeId!==null&&row.focusVisible);
 await p.keyboard.press('Tab');const next=await focus(p);assert.equal(next.tag,'SUMMARY');assert(next.focusVisible);
 await p.keyboard.press('Shift+Tab');const ret=await focus(p);assert.equal(ret.nodeId,row.nodeId);await p.keyboard.press('Shift+Tab');const clear=await focus(p);assert.equal(clear.id,'clear-pick');return {enter,row,next,ret,clear};
}
function focusTarget(a,id){assert.equal(a.id,id);assert(a.focusVisible&&a.documentHasFocus);assert(a.rect.w>=44&&a.rect.h>=44&&a.rect.x>=-1&&a.rect.y>=-1&&a.rect.x+a.rect.w<=a.viewport[0]+1&&a.rect.y+a.rect.h<=a.viewport[1]+1&&a.scrollWidth<=a.viewport[0]+1,a)}
async function reach(p,view,id){
 const q=p.locator('#'+id);if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);const hit=await p.evaluate(({x,y,id})=>{const e=document.elementFromPoint(x,y);return x>=0&&y>=0&&x<innerWidth&&y<innerHeight&&(e?.id===id||!!e?.closest('#'+id))},{x:r.x+r.width/2,y:r.y+r.height/2,id});assert(hit,r);return r}
 const f=await focus(p);if(f.id!==id){const order=['local-position-x','local-position-y','local-position-z','apply-local-translation','frame-selected','return-previous-view','local-scale-x','local-scale-y','local-scale-z','apply-local-scale',...IDS,APPLY],a=order.indexOf(f.id),b=order.indexOf(id);await tabTo(p,id,a>=0&&b>=0&&a>b)}
 const a=await focus(p);focusTarget(a,id);return a.rect;
}
async function typeField(p,view,id,value){
 const r=await reach(p,view,id);if(view==='mobile')await p.locator('#'+id).tap();assert.equal((await focus(p)).id,id);await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');if(value!=='')await p.keyboard.type(value);
 assert.equal(await p.locator('#'+id).inputValue(),value);return r;
}
async function eventMark(p){return p.evaluate(()=>window.__r90Events.length)}
async function actionEvents(p,n,id,kind){const e=await p.evaluate(n=>window.__r90Events.slice(n),n);const x=e.filter(r=>r.id===id&&r.kind===kind);assert.equal(x.length,1,x);assert.equal(x[0].trusted,true);return x[0]}
async function button(p,view,id){
 const r=await reach(p,view,id),n=await eventMark(p);if(view==='mobile')await p.locator('#'+id).tap();else await p.keyboard.press('Enter');await tick(p);
 const e=await actionEvents(p,n,id,'click');assert.equal(e.detail===0,view==='desktop');return {id,rect:r,activation:view==='mobile'?'touch':'keyboard',event:e};
}
async function history(p,view,id){await goTab(p,'tab-tree',view);const b=await state(p),a=await button(p,view,id);await waitFrame(p,10,b.serial);return a}
async function mode(p,view,key,expected){
 await goTab(p,'tab-inspector',view);const f=await focus(p);if(f.id!=='gizmo-mode')await tabTo(p,'gizmo-mode');const n=await eventMark(p),b=await state(p);await p.keyboard.press(key);await waitFrame(p,10,b.serial);const event=await actionEvents(p,n,'gizmo-mode','change');assert.equal(event.value,{Scale:'2',Rotate:'1',Translate:'0'}[expected]);return {event,focus:await focus(p),activation:'keyboard'};
}
async function gizmoVisible(p,view,visible){await goTab(p,'tab-inspector',view);const b=await state(p);assert.equal(b.gizmo.visible,!visible);const a=await button(p,view,'gizmo-visible');await waitFrame(p,10,b.serial);assert.equal((await state(p)).gizmo.visible,visible);return a}
async function pointPair(p,dir,prior){
 const doc=JSON.parse(bytes(prior,dir,'document')),points=await p.evaluate(d=>{
  const r=document.getElementById('viewport').getBoundingClientRect(),cam=d.camera,sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{let len=Math.hypot(...a);return a.map(v=>v/len)};
  const local=d.nodes[1].translation,origin=[-.75+2*local[0],local[1],local[2]],length=Math.max(.25,Math.min(10,Math.hypot(...sub(cam.eye,origin))*.18)),front=unit(sub(cam.target,cam.eye)),right=unit(cross(front,cam.up)),up=cross(right,front),t=Math.tan(cam.fov_y/2);
  const toScreen=k=>{const v=[origin[0],origin[1]+length*k,origin[2]],q=sub(v,cam.eye),z=dot(q,front),x=dot(q,right)/(z*t*cam.aspect),y=dot(q,up)/(z*t);return {x:r.x+(x+1)*r.width/2,y:r.y+(1-y)*r.height/2,ndc:[x,y]}};
  const start=toScreen(.65),end=toScreen(1.05);return {start,end,viewport:[innerWidth,innerHeight],hits:[start,end].map(v=>document.elementFromPoint(v.x,v.y)?.tagName)};
 },doc);
 assert.deepEqual(points.hits,['CANVAS','CANVAS']);for(const v of [points.start,points.end]){assert(v.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1));assert(v.x>=0&&v.y>=0&&v.x<points.viewport[0]&&v.y<points.viewport[1])}assert(Math.hypot(points.start.x-points.end.x,points.start.y-points.end.y)>4);return points;
}
const touch=(cdp,type,points)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points.map(v=>({id:11,x:v.x,y:v.y,radiusX:2,radiusY:2,force:.8}))});
async function pointerMark(p){return p.evaluate(()=>window.__r90Pointers.length)}
async function pointers(p,n){return p.evaluate(n=>window.__r90Pointers.slice(n),n)}
async function captured(p,id){return p.evaluate(id=>document.getElementById('viewport').hasPointerCapture(id),id)}
function typed(ev,type,id,pointerType){return ev.some(e=>e.type===type&&e.id===id&&e.trusted===true&&e.pointerType===pointerType)}
async function deny(p,view,name,id,expected,next,before,caps,dir,kind){
 const result=await p.evaluate(({id,expected,next})=>{
  const value=n=>typeof n==='string'?({negative:-1,nan:NaN,inf:Infinity,overone:1+2**-25,oversize:Number.MAX_SAFE_INTEGER+1,maxsafe:Number.MAX_SAFE_INTEGER,fraction:1.5})[n]:n;
  const args=[value(id),...expected.map(value),...next.map(value)],repr=x=>Number.isNaN(x)?'NaN':x===Infinity?'Infinity':x===-Infinity?'-Infinity':Object.is(x,-0)?'-0':String(x);
  const actualArgs=args.map(repr),f32Args=args.slice(1).map(x=>repr(Math.fround(x)));
  try{return {returned:studio.apply_selected_local_rotation(...args),threw:false,actualArgs,f32Args}}catch(e){return {returned:null,threw:true,message:String(e),actualArgs,f32Args}}
 },{id,expected,next});
 if(kind==='false')assert.deepEqual([result.returned,result.threw],[false,false],name);
 else{assert(result.threw&&result.returned===null&&result.message?.length,name);assert((kind==='id'?/safe|integer|id/i:kind==='world'?/world|subtree|invert|finite|represent|singular/i:/rotation|quaternion|unit|finite|number/i).test(result.message),result)}
 await tick(p);const row=await capture(p,dir,view+'-'+name);noChange(before,row,dir);assert(!(name in caps));caps[name]=row;return {name,id,expected,next,kind,result};
}
async function lane(browser,origin,url,view,w,h,signals,wires,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals);let downloads=0;p.on('download',()=>downloads++);
 const caps={},actions={},denials=[],files={};const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 const reject=async(...a)=>denials.push(await deny(p,view,...a.slice(0,5),caps,dir,a[5]));
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin');assert(!builtin.state.staticExport&&!builtin.state.nativeName);const want=builtin.state.controls.group;target(builtin.state,want);
  const bi=builtin.state.tree.findIndex(n=>n.visible&&n.name);actions.builtin=await select(p,view,bi,0);const bs=await put('builtin-selected');target(bs.state,want);rawEqual(builtin,bs,dir,{pixels:false});if(want)await reject('builtin-denied',actions.builtin.id,BEFORE,AFTER,bs,'false');
  files.animated=await load(p,view,wires.animated,WIRES.animated);const anim=await put('animated');assert(!anim.state.staticExport&&anim.state.clips.length===1);target(anim.state,want);
  actions.animated=await select(p,view,1);const as=await put('animated-selected');target(as.state,want);rawEqual(anim,as,dir,{pixels:false});docLocal(as,dir,1,'rotation',BEFORE);if(want)await reject('animated-denied',actions.animated.id,BEFORE,AFTER,as,'false');
  for(const [kind,sx] of [['negative',-.75],['zero',0]]){
   files[kind]=await load(p,view,wires[kind],WIRES[kind]);actions[kind]=await select(p,view,1);const r=await put(kind+'-selected');target(r.state,want);assert(r.state.staticExport&&!r.state.clips.length);docLocal(r,dir,1,'scale',[sx,1,1]);docLocal(r,dir,1,'rotation',BEFORE);historyAt(r,false,false);
   if(want)await reject(kind+'-source',actions[kind].id,BEFORE,AFTER,r,'false');
  }
  actions.hideZero=await history(p,view,'toggle-local-visibility');const zh=await put('zero-hidden');target(zh.state,want);assert(zh.state.visibility.localVisible===false);historyAt(zh,true,false);
  actions.zeroParent=await select(p,view,0);const zp=await put('zero-parent');target(zp.state,want,actions.zeroParent.id,IDENTITY);rawEqual(zh,zp,dir,{pixels:false});
  if(want)await reject('hidden-singular-descendant',actions.zeroParent.id,IDENTITY,AFTER,zp,'world');
  actions.zeroUndo=await history(p,view,'undo-edit');const zr=await put('zero-restored');historyAt(zr,false,true);rawEqual(caps['zero-selected'],zr,dir,{pixels:false});
  files.static=await load(p,view,wires.static,WIRES.static);const local=await put('local'),ids=authored(local.state);target(local.state,want);historyAt(local,false,false);assert(local.state.staticExport&&!local.state.nativeName);
  actions.legacyTab=await checkLegacyTab(p,view);
  actions.child=await select(p,view,1);const child=await put('child');target(child.state,want,ids[1],BEFORE);assert.deepEqual(child.state.legacy,{nodeId:String(ids[1]),translation:POS});assert.deepEqual(child.state.legacyScale,{nodeId:String(ids[1]),scale:SCALE});historyAt(child,false,false);
  actions.parent=await select(p,view,0);const parent=await put('parent');target(parent.state,want,ids[0],IDENTITY);rawEqual(child,parent,dir,{pixels:false});
  actions.again=await select(p,view,1);const again=await put('child-again');target(again.state,want,ids[1],BEFORE);rawEqual(child,again,dir);
  await goTab(p,'tab-inspector',view);const legacyFocus=await tabTo(p,'apply-local-translation');await p.keyboard.press('Tab');const frameNext=await focus(p);assert.equal(frameNext.id,'frame-selected');assert(frameNext.focusVisible);await p.keyboard.press('Shift+Tab');const frameBack=await focus(p);assert.equal(frameBack.id,'apply-local-translation');actions.legacyInspectorTab={legacyFocus,frameNext,frameBack};
  actions.legacyField=await typeField(p,view,'local-position-y','0.375');const ld=await put('legacy-draft');noChange(again,ld,dir);
  actions.legacyApply=await button(p,view,'apply-local-translation');await waitFrame(p,10,ld.state.serial);const tr=await put('legacy-translated');target(tr.state,want,ids[1],BEFORE);historyAt(tr,true,false);docPair(again,tr,dir,'translation',POS,TRANSLATED);assert.notDeepEqual(bytes(again,dir,'pixels'),bytes(tr,dir,'pixels'));
  actions.legacyUndo=await history(p,view,'undo-edit');const lu=await put('legacy-undo');historyAt(lu,false,true);rawEqual(again,lu,dir);
  await goTab(p,'tab-inspector',view);actions.scaleFields=[];for(const [i,v]of ['1.25','0.5','1.5'].entries())actions.scaleFields.push(await typeField(p,view,['local-scale-x','local-scale-y','local-scale-z'][i],v));
  const sd=await put('scale-draft');noChange(lu,sd,dir);
  actions.scaleApply=await button(p,view,'apply-local-scale');await waitFrame(p,10,sd.state.serial);const sc=await put('scale-applied');target(sc.state,want,ids[1],BEFORE);historyAt(sc,true,false);assert.deepEqual(sc.state.legacyScale.scale,SCALED);docPair(lu,sc,dir,'scale',SCALE,SCALED);assert.notDeepEqual(bytes(lu,dir,'pixels'),bytes(sc,dir,'pixels'));
  actions.scaleUndo=await history(p,view,'undo-edit');const su=await put('scale-undo');historyAt(su,false,true);rawEqual(again,su,dir);
  actions.rotateMode=await mode(p,view,'ArrowDown','Rotate');const rm=await put('legacy-rotate-mode');assert.deepEqual(rm.state.gizmo,{mode:'Rotate',requestedSpace:'World',effectiveSpace:'World',visible:false,hasTarget:true});rawEqual(su,rm,dir);
  actions.scaleMode=await mode(p,view,'End','Scale');const sm=await put('legacy-scale-mode');assert.deepEqual(sm.state.gizmo,{mode:'Scale',requestedSpace:'World',effectiveSpace:'Local',visible:false,hasTarget:true});rawEqual(su,sm,dir);
  actions.translateMode=await mode(p,view,'Home','Translate');const tm=await put('legacy-translate-mode');assert.deepEqual(tm.state.gizmo,{mode:'Translate',requestedSpace:'World',effectiveSpace:'World',visible:false,hasTarget:true});rawEqual(su,tm,dir);
  actions.gizmoShow=await gizmoVisible(p,view,true);const gr=await put('gizmo-ready');rawEqual(su,gr,dir,{pixels:false});historyAt(gr,false,true);
  await p.locator('#viewport').scrollIntoViewIfNeeded();const points=await pointPair(p,dir,gr),n=await pointerMark(p);actions.pointerPoints=points;
  const cdp=view==='mobile'?await c.newCDPSession(p):null,pointerType=view==='mobile'?'touch':'mouse';
  if(cdp)await touch(cdp,'touchStart',[points.start]);else{await p.mouse.move(points.start.x,points.start.y);await p.mouse.down()}
  await tick(p);const ds=(await pointers(p,n)).filter(e=>e.type==='pointerdown'&&e.trusted&&e.target==='CANVAS');assert.equal(ds.length,1);const owner=ds[0].id;assert.equal(ds[0].pointerType,pointerType);assert(await captured(p,owner));assert.equal((await focus(p)).id,'viewport');assert((await state(p)).dragging);
  if(cdp)await touch(cdp,'touchMove',[points.end]);else await p.mouse.move(points.end.x,points.end.y);
  await tick(p);const held=await put('gizmo-held');assert(held.state.dragging&&await captured(p,owner));historyAt(held,false,true);assert.notDeepEqual(held.state.legacy.translation,POS);docLocal(held,dir,1,'rotation',BEFORE);assert(typed(await pointers(p,n),'pointermove',owner,pointerType));
  target(held.state,want,ids[1],BEFORE,{drag:true});if(want)await reject('active-drag',ids[1],BEFORE,AFTER,held,'false');
  if(cdp)await touch(cdp,'touchCancel',[]);else{await p.keyboard.press('Escape');await tick(p);await p.mouse.up()}
  await tick(p);await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&!busy);const gc=await put('gizmo-cancelled');assert(!await captured(p,owner));assert(!gc.state.dragging);historyAt(gc,false,true);rawEqual(gr,gc,dir,{pixels:false});
  const eventRows=await pointers(p,n);assert(eventRows.every(e=>e.trusted));assert(typed(eventRows,cdp?'pointercancel':'pointerup',owner,pointerType));actions.gizmoGesture={owner,pointerType,down:ds[0],captureAtStart:true,heldCapture:true,events:eventRows,cancel:cdp?'touchCancel':'Escape',captureAfter:false};
  actions.gizmoHide=await gizmoVisible(p,view,false);const gh=await put('gizmo-hidden');historyAt(gh,false,true);target(gh.state,want,ids[1],BEFORE);rawEqual(su,gh,dir);
  if(want){
   await goTab(p,'tab-inspector',view);actions.blankField=await typeField(p,view,IDS[0],'');const blank=await put('draft-blank');noChange(gh,blank,dir);assert.equal(blank.state.controls.fields[0].value,'');
   actions.blankApply=await button(p,view,APPLY);const bd=await put('denied-blank');noChange(gh,bd,dir);assert(/rotation|quaternion|unit|finite|invalid|number|enter/i.test(bd.state.controls.status.text));
   actions.staleDraftFields=[];for(const id of IDS)actions.staleDraftFields.push(await typeField(p,view,id,'0.5'));const stale=await put('draft-stale');noChange(gh,stale,dir);target(stale.state,true,ids[1],BEFORE,{draft:true});assert.deepEqual(stale.state.controls.fields.map(f=>Number(f.value)),AFTER);
   actions.staleParent=await select(p,view,0);const sp=await put('stale-parent');target(sp.state,true,ids[0],IDENTITY);rawEqual(gh,sp,dir,{pixels:false});historyAt(sp,false,true);await reject('stale-selection',ids[1],BEFORE,AFTER,sp,'false');
   actions.reselected=await select(p,view,1);const re=await put('reselected');target(re.state,true,ids[1],BEFORE);rawEqual(gh,re,dir);historyAt(re,false,true);
   await goTab(p,'tab-inspector',view);actions.fields=[];for(const id of IDS)actions.fields.push(await typeField(p,view,id,'0.5'));const draft=await put('draft-valid');noChange(re,draft,dir);target(draft.state,true,ids[1],BEFORE,{draft:true});
   const ek=await eventMark(p);await p.keyboard.press('Enter');await tick(p);const enter=await put('draft-enter');noChange(draft,enter,dir);actions.draftEnter=await actionEvents(p,ek,IDS[3],'keydown');assert.equal(actions.draftEnter.key,'Enter');
   actions.apply=await button(p,view,APPLY);await waitFrame(p,10,enter.state.serial);const ap=await put('applied');target(ap.state,true,ids[1],AFTER);stable(re.state,ap.state,{history:false,native:false});assert.deepEqual(ap.state.legacy,re.state.legacy);assert.deepEqual(ap.state.legacyScale,re.state.legacyScale);historyAt(ap,true,false);assert.notDeepEqual(bytes(re,dir,'pixels'),bytes(ap,dir,'pixels'));assert.notDeepEqual(bytes(re,dir,'asset'),bytes(ap,dir,'asset'));docPair(re,ap,dir,'rotation',BEFORE,AFTER);
   await reject('stale-after-apply',ids[1],BEFORE,IDENTITY,ap,'false');await reject('antipodal-applied',ids[1],AFTER,AFTER.map(x=>-x),ap,'false');
   actions.undo=await history(p,view,'undo-edit');const un=await put('undone');target(un.state,true,ids[1],BEFORE);historyAt(un,false,true);rawEqual(re,un,dir);
   actions.redo=await history(p,view,'redo-edit');const rd=await put('redone');target(rd.state,true,ids[1],AFTER);historyAt(rd,true,false);rawEqual(ap,rd,dir);
   actions.restore=await history(p,view,'undo-edit');const restored=await put('restored-rotation');target(restored.state,true,ids[1],BEFORE);historyAt(restored,false,true);rawEqual(re,restored,dir);
   for(const [name,id,ex,next,kind]of [
    ['wrong-id',ids[0],BEFORE,AFTER,'false'],['unknown-id','maxsafe',BEFORE,AFTER,'false'],['wrong-expected',ids[1],AFTER,IDENTITY,'false'],['no-op',ids[1],BEFORE,BEFORE,'false'],['antipodal-no-op',ids[1],BEFORE,[0,0,-1,0],'false'],
    ['negative-id','negative',BEFORE,AFTER,'id'],['fractional-id','fraction',BEFORE,AFTER,'id'],['oversize-id','oversize',BEFORE,AFTER,'id'],['nan-id','nan',BEFORE,AFTER,'id'],['infinite-id','inf',BEFORE,AFTER,'id'],
    ['zero-next',ids[1],BEFORE,[0,0,0,0],'numeric'],['nonunit-next',ids[1],BEFORE,[.5,0,0,0],'numeric'],['nan-next',ids[1],BEFORE,['nan',0,0,1],'numeric'],['infinite-next',ids[1],BEFORE,['inf',0,0,1],'numeric'],['over-one-rounded',ids[1],BEFORE,[0,0,'overone',0],'numeric'],
    ['zero-expected',ids[1],[0,0,0,0],AFTER,'numeric'],['nonunit-expected',ids[1],[0,0,.5,0],AFTER,'numeric'],['nan-expected',ids[1],[0,0,'nan',0],AFTER,'numeric']
   ])await reject(name,id,ex,next,restored,kind);
  }else{assert.equal(await p.locator('#'+GROUP).count(),0);assert.equal(await p.locator('#'+APPLY).count(),0)}
  files.fresh=await load(p,view,wires.static,WIRES.static);const fr=await put('fresh'),freshIds=authored(fr.state);assert(freshIds[0]>ids[3]);target(fr.state,want);historyAt(fr,false,false);rawEqual(local,fr,dir);
  if(want)await reject('no-target',ids[1],BEFORE,AFTER,fr,'false');
  actions.freshChild=await select(p,view,1);const fc=await put('fresh-child');target(fc.state,want,freshIds[1],BEFORE);rawEqual(child,fc,dir);
  if(want)await reject('old-id-after-reimport',ids[1],BEFORE,AFTER,fc,'false');
  actions.hideParent=await history(p,view,'toggle-local-visibility');const hp=await put('hidden-parent');target(hp.state,want);assert(hp.state.visibility.localVisible===false);historyAt(hp,true,false);assert(hp.state.staticExport);
  actions.hiddenChild=await select(p,view,2);const hc=await put('hidden-child');target(hc.state,want);assert(hc.state.visibility.localVisible===true&&hc.state.visibility.effectiveVisible===false&&!hc.state.gizmo.hasTarget);rawEqual(hp,hc,dir,{pixels:false});if(want)await reject('hidden-ancestor',freshIds[2],IDENTITY,AFTER,hc,'false');
  actions.visibilityUndo=await history(p,view,'undo-edit');const vr=await put('visibility-restored');target(vr.state,want,freshIds[2],IDENTITY);historyAt(vr,false,true);rawEqual(fc,vr,dir,{pixels:false});
  actions.finalChild=await select(p,view,1);const final=await put('final-child');target(final.state,want,freshIds[1],BEFORE);historyAt(final,false,true);rawEqual(fc,final,dir);
  assert.equal(downloads,0);assert.deepEqual(Object.keys(caps).sort(),[...COMMON,...(want?[...DESIRED,...DENIALS]:[])].sort());assert.deepEqual(denials.map(v=>v.name),want?DENIALS:[]);
  return {view,w,h,want,skip,files,ids,freshIds,caps,actions,denials,downloads};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,fieldCounts:await Promise.all(IDS.map(id=>p.locator('#'+id).count())),applyCount:await p.locator('#'+APPLY).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),wires=Object.fromEntries(Object.entries(WIRES).map(([k,n])=>[k,REG(path.join(nativeDir,n))]));
 const wirePairs=Object.fromEntries(Object.entries(wires).map(([k,v])=>[k,pair(v)]));assert.deepEqual(wirePairs,{"static":{"bytes":2380,"sha256":"a4d502f12818682b330ae568733446a23adaff3b88bfb3391270901f9aa51641"},"negative":{"bytes":2380,"sha256":"01f7025376058731cfab496fa750cab39a6778617a69e217659feb436f948e7b"},"zero":{"bytes":2376,"sha256":"f4a4ed7656e594bd4d2c6a481becd6c4601422ac425ab49ebbfa1026ce5470ab"},"animated":{"bytes":2828,"sha256":"fe9c596855aedfa40f3832ffd963505b64d7f9d12b7f9ccd0a133254ead9527a"}});
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,wires,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r90-studio-local-rotation-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),wires:wirePairs,browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
