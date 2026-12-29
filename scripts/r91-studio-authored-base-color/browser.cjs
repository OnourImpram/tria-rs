// R91 test-only: linear authored base RGB and retained roughness, temporary preview, gizmo and history controls.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio explicit linear authored RGB for one eligible uniquely owned opaque untextured Standard static local GLB material; one history command; retained roughness, temporary override, complete exports; no sRGB/alpha/shared/animation/GPU claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r91_authored_base_color_tests.rs','scripts/r91-studio-authored-base-color/browser.cjs','scripts/r91-studio-authored-base-color/verify.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r91_authored_base_color_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r91-studio-build-origin-v1');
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
  window.__r91FileSelections=[];window.__r91Events=[];window.__r91Pointers=[];
  for(const kind of ['click','change','keydown'])document.addEventListener(kind,e=>{const target=e.target instanceof Element?e.target.closest('#apply-local-scale,#apply-local-translation,#gizmo-mode,#gizmo-visible,#toggle-local-visibility,#hide-selected,#undo-edit,#redo-edit,#local-scale-x,#local-scale-y,#local-scale-z,#apply-authored-base-color,#authored-base-color-r,#authored-base-color-g,#authored-base-color-b,#authored-roughness,#apply-authored-roughness,#mat-enable,#mat-reset,#mat-rough'):null;if(target)window.__r91Events.push({kind,id:target.id,trusted:e.isTrusted,detail:e.detail??null,pointerType:e.pointerType??null,key:e.key??null,value:target.value??null})},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r91Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r91FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)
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



const NAMES=['R91Root','R91Unique','R91SharedA','R91SharedB'];
const WIRES={static:'r91-base-color.glb',animated:'r91-animated.glb',unsupported:'r91-unsupported.glb'};
const BEFORE=[.875,.25,.125],AFTER=[.125,.75,.875],SHARED=[.25,.5,.875];
const GROUP='authored-base-color-controls',STATUS='authored-base-color-status',APPLY='apply-authored-base-color',IDS=['authored-base-color-r','authored-base-color-g','authored-base-color-b'];
const COMMON=['builtin','builtin-selected','animated','animated-selected','unsupported','multi','unlit','texture','local','shared-a','shared-b','selected','roughness-draft','roughness-edited','roughness-undo','roughness-redo','roughness-restored','temporary','temporary-reset','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','fresh','fresh-selected','hidden-root','hidden-unique','visibility-restored','hidden-shared','remaining-shared','restored-shared'];
const DESIRED=['draft-blank','denied-blank','draft-stale','stale-shared','reselected','draft-valid','draft-enter','applied','undone','redone','restored-color'];
const DENIALS=['builtin-denied','animated-denied','multi-denied','unlit-denied','texture-denied','no-target','shared-a-denied','shared-b-denied','temporary-denied','active-drag','stale-selection','stale-after-apply','wrong-id','unknown-id','wrong-expected','rounded-stale-expected','no-op','rounded-noop','negative-id','fractional-id','oversize-id','nan-id','infinite-id','negative-next','over-one-next','negative-rounded-zero','over-one-rounded','nan-next','infinite-next','negative-expected','over-one-expected','nan-expected','prior-id','hidden-ancestor','deleted-shared','detached-share-denied'];
async function state(p){
 const a=await p.evaluate(({group,status,apply,ids})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status),button=g(apply),read=typeof studio.selected_authored_base_color_json==='function'?JSON.parse(studio.selected_authored_base_color_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  const ctl=x=>x?{count:document.querySelectorAll('#'+x.id).length,tag:x.tagName,type:x.type,min:x.min??null,max:x.max??null,value:x.value,disabled:x.disabled,tabIndex:x.tabIndex,ariaDisabled:x.getAttribute('aria-disabled'),label:x.labels?.[0]?.textContent.trim()??x.getAttribute('aria-label'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:rect(x)}:null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,notice:g('notice').textContent,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),dragging:gizmoDragging(),clips:JSON.parse(studio.clips_json()),roughness:JSON.parse(studio.selected_authored_roughness_json()),materialOverride:{enabled:g('mat-enable').checked,rough:g('mat-rough').value,metal:g('mat-metal').value,coat:g('mat-coat').value,sheen:g('mat-sheen').value,irid:g('mat-irid').value},visibility:JSON.parse(studio.selected_local_visibility_json()),
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex})),
   nativeMethods:[typeof studio.selected_authored_base_color_json==='function',typeof studio.apply_selected_authored_base_color==='function'],native:read,
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,visible:!!gr?.getClientRects().length,status:st?{role:st.getAttribute('role'),text:st.textContent.trim(),live:st.getAttribute('aria-live')}:null,fields:ids.map(id=>ctl(g(id))),apply:button?{...ctl(button),text:button.textContent.trim()}:null,afterRoughness:!!gr&&!!g('authored-roughness-controls')&&!!(g('authored-roughness-controls').compareDocumentPosition(gr)&Node.DOCUMENT_POSITION_FOLLOWING)}};
 },{group:GROUP,status:STATUS,apply:APPLY,ids:IDS});return {...a,active:await focus(p)};
}

function authored(s,deleted=false){
 const names=deleted?NAMES.slice(0,3):NAMES;assert.deepEqual(s.tree.map(n=>n.name),names);assert.deepEqual(s.tree.map(n=>n.depth),deleted?[0,1,0]:[0,1,0,0]);
 const ids=s.tree.map(n=>n.id);assert(ids.every((id,i)=>Number.isSafeInteger(id)&&id>0&&(i===0||id>ids[i-1])));assert.deepEqual(s.hierarchy.map(x=>x.id),ids);assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);return ids;
}
function target(s,want,id=null,rgb=null,{draft=false}={}){
 const q=s.controls;assert.deepEqual(s.nativeMethods,[want,want]);
 if(!want){assert.equal(q.group,false);assert.equal(s.native,null);assert.deepEqual(q.fields,[null,null,null]);assert.equal(q.apply,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Authored base color (linear RGB)'&&q.afterRoughness);
 assert(q.status&&q.status.role==='status'&&q.status.live==='polite'&&q.status.text);
 assert.equal(q.fields.length,3);q.fields.forEach((f,i)=>{assert(f&&f.count===1&&f.tag==='INPUT'&&f.type==='number'&&f.min==='0'&&f.max==='1'&&f.label===['Linear red','Linear green','Linear blue'][i]&&f.describedBy?.split(/\s+/).includes(STATUS));assert.equal(f.disabled,id===null)});
 assert(q.apply&&q.apply.count===1&&q.apply.tag==='BUTTON'&&q.apply.type==='button'&&q.apply.text==='Apply base color'&&q.apply.describedBy?.split(/\s+/).includes(STATUS));
 if(id===null){assert.equal(q.apply.ariaDisabled,'true');assert(q.apply.disabled||q.apply.tabIndex===-1);assert.equal(s.native,null)}
 else{assert.equal(q.hidden,false);assert.equal(q.apply.ariaDisabled,'false');assert.equal(q.apply.disabled,false);assert.equal(q.apply.tabIndex,0);assert.deepEqual(s.native,{nodeId:String(id),rgb});if(!draft){assert.deepEqual(q.fields.map(f=>Number(f.value)),rgb);assert(q.fields.every(f=>f.value!==''))}}
}
function stable(a,b,{selection=true,history=true,native=true,material=true}={}){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','clips','gizmo','dragging'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','nativeName','picked','visibility'])assert.deepEqual(a[k],b[k],k);
 if(material)assert.deepEqual(a.materialOverride,b.materialOverride);
 if(native)for(const k of ['native','roughness'])assert.deepEqual(a[k],b[k],k);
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

function materialDelta(a,b,dir,key,from,to){
 const d=JSON.parse(bytes(a,dir,'document')),e=JSON.parse(bytes(b,dir,'document'));assert.deepEqual(d.nodes.map(n=>n.name),NAMES);assert.deepEqual(e.nodes.map(n=>n.name),NAMES);
 const i=d.nodes[1].material,j=d.nodes[2].material;assert(i!==j&&d.nodes[3].material===j&&e.nodes[1].material===i);
 assert.deepEqual(d.materials[i][key],from);assert.deepEqual(e.materials[i][key],to);e.materials[i][key]=structuredClone(d.materials[i][key]);assert.deepEqual(d,e);
 assert.notDeepEqual(bytes(a,dir,'pixels'),bytes(b,dir,'pixels'));assert.notDeepEqual(bytes(a,dir,'asset'),bytes(b,dir,'asset'));
}
async function load(p,view,glb,name){
 const b=await state(p),pending=p.waitForEvent('filechooser');if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r91FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r91FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r91FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);await waitFrame(p,10,b.serial);await tick(p);return f;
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
 const f=await focus(p);if(f.id!==id){const order=['authored-roughness','apply-authored-roughness',...IDS,APPLY,'gizmo-mode','gizmo-visible','local-position-x','local-position-y','local-position-z','apply-local-translation','frame-selected','return-previous-view'],a=order.indexOf(f.id),b=order.indexOf(id);await tabTo(p,id,a>=0&&b>=0&&a>b)}
 const a=await focus(p);focusTarget(a,id);return a.rect;
}
async function typeField(p,view,id,value){
 const r=await reach(p,view,id);if(view==='mobile')await p.locator('#'+id).tap();const before=await focus(p);assert.equal(before.id,id);const n=await eventMark(p);await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');if(value!=='')await p.keyboard.type(value);
 assert.equal(await p.locator('#'+id).inputValue(),value);const after=await focus(p),events=await p.evaluate(n=>window.__r91Events.slice(n),n);const keys=events.filter(e=>e.kind==='keydown');assert(keys.length>=3&&keys.every(e=>e.id===id&&e.trusted));assert.equal(after.id,id);return {id,value,rect:r,before,after,keys,activation:view==='mobile'?'touch+keyboard':'keyboard'};
}
async function eventMark(p){return p.evaluate(()=>window.__r91Events.length)}
async function actionEvents(p,n,id,kind){const e=await p.evaluate(n=>window.__r91Events.slice(n),n);const x=e.filter(r=>r.id===id&&r.kind===kind);assert.equal(x.length,1,x);assert.equal(x[0].trusted,true);return x[0]}
async function button(p,view,id){
 const r=await reach(p,view,id),n=await eventMark(p);if(view==='mobile')await p.locator('#'+id).tap();else await p.keyboard.press('Enter');await tick(p);
 const e=await actionEvents(p,n,id,'click');assert.equal(e.detail===0,view==='desktop');return {id,rect:r,activation:view==='mobile'?'touch':'keyboard',event:e};
}
async function history(p,view,id){await goTab(p,'tab-tree',view);const b=await state(p),a=await button(p,view,id);await waitFrame(p,10,b.serial);return a}
async function gizmoVisible(p,view,visible){await goTab(p,'tab-inspector',view);const b=await state(p);assert.equal(b.gizmo.visible,!visible);const a=await button(p,view,'gizmo-visible');await waitFrame(p,10,b.serial);assert.equal((await state(p)).gizmo.visible,visible);return a}
async function pointPair(p,dir,prior){
 const doc=JSON.parse(bytes(prior,dir,'document')),points=await p.evaluate(d=>{
  const r=document.getElementById('viewport').getBoundingClientRect(),cam=d.camera,sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{let len=Math.hypot(...a);return a.map(v=>v/len)};
  const local=d.nodes[1].translation,origin=[local[0],local[1],local[2]],length=Math.max(.25,Math.min(10,Math.hypot(...sub(cam.eye,origin))*.18)),front=unit(sub(cam.target,cam.eye)),right=unit(cross(front,cam.up)),up=cross(right,front),t=Math.tan(cam.fov_y/2);
  const toScreen=k=>{const v=[origin[0],origin[1]+length*k,origin[2]],q=sub(v,cam.eye),z=dot(q,front),x=dot(q,right)/(z*t*cam.aspect),y=dot(q,up)/(z*t);return {x:r.x+(x+1)*r.width/2,y:r.y+(1-y)*r.height/2,ndc:[x,y]}};
  const start=toScreen(.65),end=toScreen(1.05);return {start,end,viewport:[innerWidth,innerHeight],hits:[start,end].map(v=>document.elementFromPoint(v.x,v.y)?.tagName)};
 },doc);
 assert.deepEqual(points.hits,['CANVAS','CANVAS']);for(const v of [points.start,points.end]){assert(v.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1));assert(v.x>=0&&v.y>=0&&v.x<points.viewport[0]&&v.y<points.viewport[1])}assert(Math.hypot(points.start.x-points.end.x,points.start.y-points.end.y)>4);return points;
}
const touch=(cdp,type,points)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points.map(v=>({id:11,x:v.x,y:v.y,radiusX:2,radiusY:2,force:.8}))});
async function pointerMark(p){return p.evaluate(()=>window.__r91Pointers.length)}
async function pointers(p,n){return p.evaluate(n=>window.__r91Pointers.slice(n),n)}
async function captured(p,id){return p.evaluate(id=>document.getElementById('viewport').hasPointerCapture(id),id)}
function typed(ev,type,id,pointerType){return ev.some(e=>e.type===type&&e.id===id&&e.trusted===true&&e.pointerType===pointerType)}
async function temporaryOverride(p,view){
 await goTab(p,'tab-inspector',view);let before=await state(p);assert(!before.materialOverride.enabled);const n=await eventMark(p);
 if(view==='mobile')await p.locator('#mat-enable').tap();else{await tabTo(p,'mat-enable');await p.keyboard.press('Space')}
 await waitFrame(p,10,before.serial);before=await state(p);
 // Use genuine sequential keyboard focus for the range on both routes.
 // A mobile tap may move the slider without giving it keyboard focus.
 await tabTo(p,'mat-rough');const focused=await focus(p);
 assert.equal(focused.id,'mat-rough',JSON.stringify({view,focused}));
 // Native range input, final dirty-drained render, no synthetic dispatch.
 await p.keyboard.press('End');for(let i=0;i<6;i++)await p.keyboard.press('ArrowLeft');
 await waitFrame(p,10,before.serial);const a=await state(p);
 assert(a.materialOverride.enabled&&Number(a.materialOverride.rough)===.88,JSON.stringify({view,focused,active:a.active,materialOverride:a.materialOverride}));const events=await p.evaluate(n=>window.__r91Events.slice(n),n);assert(events.some(e=>e.kind==='change'&&e.id==='mat-enable'&&e.trusted)&&events.some(e=>e.kind==='keydown'&&e.id==='mat-rough'&&e.trusted&&e.key==='End'));return {activation:view==='mobile'?'touch-checkbox+keyboard-range':'keyboard',settings:a.materialOverride,events};
}
async function resetOverride(p,view){
 const b=await state(p),n=await eventMark(p);if(view==='mobile')await p.locator('#mat-reset').tap();else{await tabTo(p,'mat-reset',true);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);assert(!(await state(p)).materialOverride.enabled);return {activation:view==='mobile'?'touch':'keyboard',event:await actionEvents(p,n,'mat-reset','click')};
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
async function deny(p,view,name,id,expected,next,before,caps,dir,kind){
 const result=await p.evaluate(({id,expected,next})=>{
  const value=n=>typeof n==='string'?({negative:-1,nan:NaN,inf:Infinity,overone:1+2**-25,negzero:-(2**-150),oversize:Number.MAX_SAFE_INTEGER+1,maxsafe:Number.MAX_SAFE_INTEGER,fraction:1.5,rounded:.875+2**-30,negativevalue:-.01,overvalue:1.01})[n]:n;
  const args=[value(id),...expected.map(value),...next.map(value)],repr=x=>Number.isNaN(x)?'NaN':x===Infinity?'Infinity':x===-Infinity?'-Infinity':Object.is(x,-0)?'-0':String(x);
  const actualArgs=args.map(repr),f32Args=args.slice(1).map(x=>repr(Math.fround(x)));
  try{return {returned:studio.apply_selected_authored_base_color(...args),threw:false,actualArgs,f32Args}}catch(e){return {returned:null,threw:true,message:String(e),actualArgs,f32Args}}
 },{id,expected,next});
 if(kind==='false')assert.deepEqual([result.returned,result.threw],[false,false],name);
 else{assert(result.threw&&result.returned===null&&result.message?.length,name);assert((kind==='id'?/safe|integer|id/i:kind==='world'?/world|subtree|invert|finite|represent|singular/i:/color|colour|rgb|linear|finite|number|range|0.*1/i).test(result.message),result)}
 await tick(p);const row=await capture(p,dir,view+'-'+name);noChange(before,row,dir);assert(!(name in caps));caps[name]=row;return {name,id,expected,next,kind,result};
}
async function lane(browser,origin,url,view,w,h,signals,wires,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 const caps={},actions={},denials=[],files={},downloads=[];const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 const reject=async(...a)=>denials.push(await deny(p,view,...a.slice(0,5),caps,dir,a[5]));
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin');assert(!builtin.state.staticExport&&!builtin.state.nativeName);const want=builtin.state.controls.group;target(builtin.state,want);
  actions.builtin=await select(p,view,builtin.state.tree.findIndex(n=>n.visible&&n.name),0);const bs=await put('builtin-selected');target(bs.state,want);rawEqual(builtin,bs,dir,{pixels:false});if(want)await reject('builtin-denied',actions.builtin.id,BEFORE,AFTER,bs,'false');
  files.animated=await load(p,view,wires.animated,WIRES.animated);const anim=await put('animated');assert(!anim.state.staticExport&&anim.state.clips.length===1);target(anim.state,want);
  actions.animated=await select(p,view,1);const as=await put('animated-selected');target(as.state,want);rawEqual(anim,as,dir,{pixels:false});if(want)await reject('animated-denied',actions.animated.id,BEFORE,AFTER,as,'false');
  files.unsupported=await load(p,view,wires.unsupported,WIRES.unsupported);const us=await put('unsupported');target(us.state,want);authored(us.state);
  for(const [i,label,rgb]of [[1,'multi',BEFORE],[2,'unlit',SHARED],[3,'texture',[1,1,1]]]){
   actions[label]=await select(p,view,i);const r=await put(label);target(r.state,want);rawEqual(us,r,dir,{pixels:false});if(want)await reject(label+'-denied',actions[label].id,rgb,AFTER,r,'false');
  }
  files.static=await load(p,view,wires.static,WIRES.static);const local=await put('local'),ids=authored(local.state);target(local.state,want);historyAt(local,false,false);assert(local.state.staticExport&&!local.state.nativeName);
  actions.legacyTab=await checkLegacyTab(p,view);if(want)await reject('no-target',ids[1],BEFORE,AFTER,local,'false');
  for(const [i,label]of [[2,'shared-a'],[3,'shared-b']]){
   actions[label]=await select(p,view,i);const r=await put(label);target(r.state,want);rawEqual(local,r,dir,{pixels:false});if(want)await reject(label+'-denied',ids[i],SHARED,AFTER,r,'false');
  }
  actions.selected=await select(p,view,1);const sel=await put('selected');target(sel.state,want,ids[1],BEFORE);assert.deepEqual(sel.state.roughness,{nodeId:String(ids[1]),roughness:.125});
  downloads.push(...await downloadPair(p,dir,view,'before',sel,counter));await goTab(p,'tab-inspector',view);
  actions.roughnessField=await typeField(p,view,'authored-roughness','0.875');const draft=await put('roughness-draft');noChange(sel,draft,dir);
  actions.roughnessApply=await button(p,view,'apply-authored-roughness');await waitFrame(p,10,draft.state.serial);const re=await put('roughness-edited');target(re.state,want,ids[1],BEFORE);historyAt(re,true,false);assert.deepEqual(re.state.roughness,{nodeId:String(ids[1]),roughness:.875});materialDelta(sel,re,dir,'roughness',.125,.875);
  actions.roughnessUndo=await history(p,view,'undo-edit');const ru=await put('roughness-undo');historyAt(ru,false,true);rawEqual(sel,ru,dir);
  actions.roughnessRedo=await history(p,view,'redo-edit');const rr=await put('roughness-redo');historyAt(rr,true,false);rawEqual(re,rr,dir);
  actions.roughnessRestore=await history(p,view,'undo-edit');const restored=await put('roughness-restored');historyAt(restored,false,true);rawEqual(sel,restored,dir);
  actions.temp=await temporaryOverride(p,view);const temp=await put('temporary');target(temp.state,want);rawEqual(restored,temp,dir,{pixels:false});assert.notDeepEqual(bytes(restored,dir,'pixels'),bytes(temp,dir,'pixels'));historyAt(temp,false,true);if(want)await reject('temporary-denied',ids[1],BEFORE,AFTER,temp,'false');
  actions.reset=await resetOverride(p,view);const reset=await put('temporary-reset');target(reset.state,want,ids[1],BEFORE);rawEqual(sel,reset,dir);historyAt(reset,false,true);
  actions.gizmoShow=await gizmoVisible(p,view,true);const gr=await put('gizmo-ready');rawEqual(reset,gr,dir,{pixels:false});
  await p.locator('#viewport').scrollIntoViewIfNeeded();const points=await pointPair(p,dir,gr),n=await pointerMark(p);actions.pointerPoints=points;
  const cdp=view==='mobile'?await c.newCDPSession(p):null,pointerType=view==='mobile'?'touch':'mouse';
  if(cdp)await touch(cdp,'touchStart',[points.start]);else{await p.mouse.move(points.start.x,points.start.y);await p.mouse.down()}
  await tick(p);const ds=(await pointers(p,n)).filter(e=>e.type==='pointerdown'&&e.trusted&&e.target==='CANVAS');assert.equal(ds.length,1);const owner=ds[0].id;assert.equal(ds[0].pointerType,pointerType);assert(await captured(p,owner));assert((await state(p)).dragging);
  if(cdp)await touch(cdp,'touchMove',[points.end]);else await p.mouse.move(points.end.x,points.end.y);
  await tick(p);const held=await put('gizmo-held');assert(held.state.dragging&&await captured(p,owner));historyAt(held,false,true);assert.notDeepEqual(bytes(gr,dir,'document'),bytes(held,dir,'document'));assert(typed(await pointers(p,n),'pointermove',owner,pointerType));
  target(held.state,want);if(want)await reject('active-drag',ids[1],BEFORE,AFTER,held,'false');
  if(cdp)await touch(cdp,'touchCancel',[]);else{await p.keyboard.press('Escape');await tick(p);await p.mouse.up()}
  await tick(p);await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&!busy);const gc=await put('gizmo-cancelled');assert(!await captured(p,owner));assert(!gc.state.dragging);historyAt(gc,false,true);rawEqual(gr,gc,dir,{pixels:false});
  const eventRows=await pointers(p,n);assert(eventRows.every(e=>e.trusted));assert(typed(eventRows,cdp?'pointercancel':'pointerup',owner,pointerType));actions.gizmoGesture={owner,pointerType,down:ds[0],captureAtStart:true,heldCapture:true,events:eventRows,cancel:cdp?'touchCancel':'Escape',captureAfter:false};
  actions.gizmoHide=await gizmoVisible(p,view,false);const gh=await put('gizmo-hidden');target(gh.state,want,ids[1],BEFORE);historyAt(gh,false,true);rawEqual(reset,gh,dir);
  if(want){
   await goTab(p,'tab-inspector',view);actions.blankField=await typeField(p,view,IDS[0],'');const blank=await put('draft-blank');noChange(gh,blank,dir);assert.equal(blank.state.controls.fields[0].value,'');
   actions.blankApply=await button(p,view,APPLY);const bd=await put('denied-blank');noChange(gh,bd,dir);
   actions.staleFields=[];for(const [i,v]of AFTER.entries())actions.staleFields.push(await typeField(p,view,IDS[i],String(v)));const stale=await put('draft-stale');noChange(gh,stale,dir);target(stale.state,true,ids[1],BEFORE,{draft:true});
   actions.staleShared=await select(p,view,2);const ss=await put('stale-shared');target(ss.state,true);rawEqual(gh,ss,dir,{pixels:false});await reject('stale-selection',ids[1],BEFORE,AFTER,ss,'false');
   actions.reselected=await select(p,view,1);const reselect=await put('reselected');target(reselect.state,true,ids[1],BEFORE);rawEqual(gh,reselect,dir);
   await goTab(p,'tab-inspector',view);actions.fields=[];for(const [i,v]of AFTER.entries())actions.fields.push(await typeField(p,view,IDS[i],String(v)));const valid=await put('draft-valid');noChange(reselect,valid,dir);target(valid.state,true,ids[1],BEFORE,{draft:true});assert.deepEqual(valid.state.controls.fields.map(f=>Number(f.value)),AFTER);
   const ek=await eventMark(p);await p.keyboard.press('Enter');await tick(p);const enter=await put('draft-enter');noChange(valid,enter,dir);actions.draftEnter=await actionEvents(p,ek,IDS[2],'keydown');assert.equal(actions.draftEnter.key,'Enter');
   actions.apply=await button(p,view,APPLY);await waitFrame(p,10,enter.state.serial);const ap=await put('applied');target(ap.state,true,ids[1],AFTER);stable(reselect.state,ap.state,{history:false,native:false});assert.deepEqual(ap.state.roughness,reselect.state.roughness);historyAt(ap,true,false);materialDelta(reselect,ap,dir,'base_color',[...BEFORE,1],[...AFTER,1]);
   downloads.push(...await downloadPair(p,dir,view,'edited',ap,counter));await reject('stale-after-apply',ids[1],BEFORE,SHARED,ap,'false');
   actions.undo=await history(p,view,'undo-edit');const un=await put('undone');target(un.state,true,ids[1],BEFORE);historyAt(un,false,true);rawEqual(reselect,un,dir);
   actions.redo=await history(p,view,'redo-edit');const rd=await put('redone');target(rd.state,true,ids[1],AFTER);historyAt(rd,true,false);rawEqual(ap,rd,dir);
   actions.restore=await history(p,view,'undo-edit');const rest=await put('restored-color');target(rest.state,true,ids[1],BEFORE);historyAt(rest,false,true);rawEqual(reselect,rest,dir);
   for(const [name,id,ex,next,kind]of [
    ['wrong-id',ids[2],BEFORE,AFTER,'false'],['unknown-id','maxsafe',BEFORE,AFTER,'false'],['wrong-expected',ids[1],AFTER,SHARED,'false'],['rounded-stale-expected',ids[1],['rounded',.25,.125],AFTER,'false'],['no-op',ids[1],BEFORE,BEFORE,'false'],['rounded-noop',ids[1],BEFORE,['rounded',.25,.125],'false'],
    ['negative-id','negative',BEFORE,AFTER,'id'],['fractional-id','fraction',BEFORE,AFTER,'id'],['oversize-id','oversize',BEFORE,AFTER,'id'],['nan-id','nan',BEFORE,AFTER,'id'],['infinite-id','inf',BEFORE,AFTER,'id'],
    ['negative-next',ids[1],BEFORE,['negativevalue',.75,.875],'numeric'],['over-one-next',ids[1],BEFORE,[.125,'overvalue',.875],'numeric'],['negative-rounded-zero',ids[1],BEFORE,[.125,.75,'negzero'],'numeric'],['over-one-rounded',ids[1],BEFORE,['overone',.75,.875],'numeric'],['nan-next',ids[1],BEFORE,['nan',.75,.875],'numeric'],['infinite-next',ids[1],BEFORE,[.125,.75,'inf'],'numeric'],
    ['negative-expected',ids[1],['negativevalue',.25,.125],AFTER,'numeric'],['over-one-expected',ids[1],[.875,'overone',.125],AFTER,'numeric'],['nan-expected',ids[1],[.875,.25,'nan'],AFTER,'numeric']
   ])await reject(name,id,ex,next,rest,kind);
  }
  files.fresh=await load(p,view,wires.static,WIRES.static);const fr=await put('fresh'),freshIds=authored(fr.state);assert(freshIds[0]>ids[3]);target(fr.state,want);historyAt(fr,false,false);rawEqual(local,fr,dir);
  actions.freshSelected=await select(p,view,1);const fs=await put('fresh-selected');target(fs.state,want,freshIds[1],BEFORE);rawEqual(sel,fs,dir);if(want)await reject('prior-id',ids[1],BEFORE,AFTER,fs,'false');
  actions.root=await select(p,view,0);actions.hideRoot=await history(p,view,'toggle-local-visibility');const hr=await put('hidden-root');target(hr.state,want);assert(hr.state.staticExport&&hr.state.visibility.localVisible===false);historyAt(hr,true,false);
  actions.hiddenUnique=await select(p,view,1);const hu=await put('hidden-unique');target(hu.state,want);assert(hu.state.visibility.localVisible===true&&hu.state.visibility.effectiveVisible===false&&!hu.state.gizmo.hasTarget);rawEqual(hr,hu,dir,{pixels:false});if(want)await reject('hidden-ancestor',freshIds[1],BEFORE,AFTER,hu,'false');
  actions.visibilityUndo=await history(p,view,'undo-edit');const vr=await put('visibility-restored');target(vr.state,want,freshIds[1],BEFORE);historyAt(vr,false,true);rawEqual(fs,vr,dir);
  actions.beforeDelete=await select(p,view,3);actions.deleteShared=await history(p,view,'hide-selected');const hs=await put('hidden-shared');target(hs.state,want);assert(hs.state.staticExport&&!hs.state.nativeName);historyAt(hs,true,false);assert.deepEqual(authored(hs.state,true),freshIds.slice(0,3));if(want)await reject('deleted-shared',freshIds[3],SHARED,AFTER,hs,'false');
  actions.remaining=await select(p,view,2);const rs=await put('remaining-shared');target(rs.state,want);rawEqual(hs,rs,dir,{pixels:false});if(want)await reject('detached-share-denied',freshIds[2],SHARED,AFTER,rs,'false');
  actions.undoDelete=await history(p,view,'undo-edit');const restoredShare=await put('restored-shared');target(restoredShare.state,want);historyAt(restoredShare,false,true);rawEqual(fr,restoredShare,dir,{pixels:false});assert.deepEqual(authored(restoredShare.state),freshIds);
  assert.equal(counter.count,want?4:2);assert.deepEqual(Object.keys(caps).sort(),[...COMMON,...(want?[...DESIRED,...DENIALS]:[])].sort());assert.deepEqual(denials.map(v=>v.name),want?DENIALS:[]);
  return {view,w,h,want,skip,files,ids,freshIds,caps,actions,denials,downloads,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,fieldCounts:await Promise.all(IDS.map(id=>p.locator('#'+id).count())),applyCount:await p.locator('#'+APPLY).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),wires=Object.fromEntries(Object.entries(WIRES).map(([k,n])=>[k,REG(path.join(nativeDir,n))]));
 const wirePairs=Object.fromEntries(Object.entries(wires).map(([k,v])=>[k,pair(v)]));assert.deepEqual(wirePairs,{"static":{"bytes":1444,"sha256":"8e16013fd705ca52dcfa08c3e0e9d347ffec5056db9c15ba60d260032253f741"},"animated":{"bytes":1876,"sha256":"952c9716f5b3746442087271d8fa92f0f07e5f725dbb06fb5382afa0a771eb7e"},"unsupported":{"bytes":2300,"sha256":"91a2256440f2f9df8b833581a5d15e40cddf0b09befd90518497279f86a8b3f0"}});
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,wires,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r91-studio-authored-base-color-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),wires:wirePairs,browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
