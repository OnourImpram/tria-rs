// Frozen R101 observation: actual keyboard-triggered header snapshot while a
// real mouse/touch gizmo owns pointer capture. No product instrumentation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],BASE='scripts/r101-studio-export-gesture/';
const ASSET='r101-export-gesture.glb',LEFT='R97Left',RIGHT='R97Right';
const FIX='scripts/r97-studio-history-preview/fixtures.json';
const SCOPE='Static SceneDocument JSON, not a full Studio project. Reopen supported content with the CLI or Web SDK; Open Asset does not load this document.';
const GLB_SCOPE='Visible supported static local meshes only. Hidden nodes are omitted. This is not a full project or a lossless source export; animation, skinning, camera, environment and runtime effects are not preserved.';
const READY='Ready: download the visible supported static triangle meshes. The native writer may also include supported punctual lights.';
const UNSUPPORTED='Open a supported unanimated local static triangle-mesh GLB.';
const DENY='Finish the pointer gizmo edit before exporting the scene.';
const BRANCH_DENY='Finish the pointer gizmo edit before exporting a branch.';
const ROWS=['builtin','selected','ready','held','held-json','held-glb','held-png','cancelled','cancelled-clean','ready2','held2','committed','committed-clean','undone'];
const HELD=new Set(['held','held-json','held-glb','held-png','held2']);
const REG=p=>{const s=fs.lstatSync(p);assert(s.isFile()&&!s.isSymbolicLink()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
const tracked=(r,n)=>{const b=REG(path.join(r,n));assert.deepEqual(b,git(r,'show','HEAD:'+n),n);return b};
const commitTree=r=>{const [commit,tree]=git(r,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');assert([commit,tree].every(x=>/^[0-9a-f]{40}$/.test(x)));assert.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);return {commit,tree}};
function provenance(T,B,P,bp,op){
 const host=commitTree(T),build=commitTree(B),runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert.equal(host.commit,process.env.GITHUB_SHA);assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const oldBytes=tracked(T,BASE+'old-baseline.json'),old=JSON.parse(oldBytes);assert.equal(old.schema,'tria-r101-studio-export-gesture-old-baseline-v1');assert.equal(sha(oldBytes),'4e6cadec0db2fc15af04da10fd92df81d7a2883a86245b9b08510a7bbd8589d9');
 const html=REG(path.join(P,'studio/index.html')),bb=REG(bp),binding=JSON.parse(bb);
 assert(html.length<=8*1024*1024&&!html.includes(Buffer.from('__WASM__')));assert.deepEqual([binding.schema,binding.kind,binding.mode],['tria-build-input-binding-v1','studio','fresh_build']);
 const inputs=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));assert.equal(sha(Buffer.from(JSON.stringify(inputs))),binding.inputs.sha256);
 for(const [n,h]of Object.entries(inputs))assert.equal(sha(tracked(B,n)),h,n);
 assert.deepEqual(binding.outputs,{'dist/Tria-Studio.html':sha(html)});
 const m=html.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);assert(m);
 const wasm=gunzipSync(Buffer.from(m[1],'base64'),{maxOutputLength:64*1024*1024});assert.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');assert.equal(sha(wasm),binding.embedded_wasm_sha256);
 const built={...pair(html),binding:pair(bb),embeddedWasm:pair(wasm),inputCount:Object.keys(inputs).length,inputSha256:binding.inputs.sha256};
 const ob=REG(op),origin=JSON.parse(ob);assert.deepEqual(origin.source,build);assert.deepEqual(origin.studio,built);
 const isOld=build.commit===old.source.commit;
 if(isOld){assert.deepEqual(build,old.source);assert.deepEqual(ob,oldBytes);assert.deepEqual(built,old.studio)}
 else{assert.equal(origin.schema,'tria-r101-studio-export-gesture-current-origin-v1');assert.equal(origin.mode,'fresh_for_observation');assert(Number.isSafeInteger(origin.compileOrigin?.runId)&&origin.compileOrigin.runId>0&&origin.compileOrigin.attempt>0&&/^[A-Za-z0-9_-]+$/.test(origin.compileOrigin.job))}
 const sourceFiles={};for(const n of ['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs',FIX])sourceFiles[n]=pair(tracked(B,n));
 const testFiles={};for(const n of ['browser.cjs','verify.py','old-baseline.json','README.md'])testFiles[BASE+n]=pair(tracked(T,BASE+n));
 assert.deepEqual(sourceFiles[FIX],pair(tracked(T,FIX)));assert.equal(sourceFiles[FIX].sha256,old.fixture.sha256);
 return {host,build,runner:{runId,attempt,job},compileOrigin:origin.compileOrigin,origin:pair(ob),built,sourceFiles,testFiles,isOld};
}
async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{
  window.__r101FileSelections=[];window.__r101Clicks=[];window.__r101Pointers=[];window.__r101Input=[];window.__r101Keys=[];
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r101Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null,dragging:typeof gizmoDragging==='function'&&gizmoDragging(),owner:typeof gizmoDragOwner==='number'?gizmoDragOwner:null,captured:typeof gizmoDragOwner==='number'&&document.getElementById('viewport').hasPointerCapture(gizmoDragOwner)})}},true);
  document.addEventListener('keydown',e=>{window.__r101Keys.push({id:e.target?.id??'',key:e.key,trusted:e.isTrusted,dragging:typeof gizmoDragging==='function'&&gizmoDragging(),owner:typeof gizmoDragOwner==='number'?gizmoDragOwner:null,captured:typeof gizmoDragOwner==='number'&&document.getElementById('viewport').hasPointerCapture(gizmoDragOwner)})},true);
  document.addEventListener('input',e=>{if(e.target instanceof HTMLInputElement&&e.target.id)window.__r101Input.push({id:e.target.id,trusted:e.isTrusted,value:e.target.value})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r101FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r101Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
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
const pointers=(p,n)=>p.evaluate(n=>window.__r101Pointers.slice(n),n);
function typed(es,k,id,t){return es.some(x=>x.type===k&&x.id===id&&x.pointerType===t&&x.trusted===true)}

async function fileChooser(p,view,files){
 const n=await p.evaluate(()=>window.__r101FileSelections.length),pending=p.waitForEvent('filechooser');
 // Existing Open has legacy 38px desktop/44px mobile target; keep it distinct.
 const btn=p.locator('#open');await btn.scrollIntoViewIfNeeded();const at=await p.evaluate(()=>window.__r101Clicks.length);
 if(view==='mobile')await btn.tap();else{const f=await focus(p);if(f.id!=='open')await tabTo(p,'open',await p.evaluate(()=>!!(document.activeElement.compareDocumentPosition(document.getElementById('open'))&Node.DOCUMENT_POSITION_PRECEDING)));await p.keyboard.press('Enter')}
 const chooser=await pending;assert(chooser.isMultiple());const es=await p.evaluate(i=>window.__r101Clicks.slice(i),at);assert(es.length===1&&es[0].id==='open'&&es[0].trusted);
 await chooser.setFiles(files);if(files.length){await p.waitForFunction(i=>window.__r101FileSelections.length===i+1,n);assert.deepEqual(await p.evaluate(i=>window.__r101FileSelections[i],n),files.map(f=>({name:f.name,bytes:f.buffer.length})))}else await tick(p);
 return {event:es[0],files:files.map(f=>({name:f.name,bytes:f.buffer.length}))}
}
async function load(p,view,glb){const b=await state(p),a=await fileChooser(p,view,[{name:ASSET,mimeType:'model/gltf-binary',buffer:glb}]);await waitFrame(p,10,b.serial);await tick(p);return a}
async function state(p){
 const s=await p.evaluate(()=>{
  const g=id=>document.getElementById(id),button=id=>{const b=g(id);return{id,tag:b.tagName,disabled:b.disabled,tabIndex:b.tabIndex,aria:b.getAttribute('aria-disabled'),describedBy:b.getAttribute('aria-describedby'),label:b.getAttribute('aria-label')}}
  const details=g('scene-json-export-details');
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),owner:gizmoDragOwner,captured:gizmoDragOwner!==null&&vp.hasPointerCapture(gizmoDragOwner),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),physical:[g('cpu').width,g('cpu').height],
   tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,history:JSON.parse(studio.edit_history_preview_json()),undo:studio.can_undo(),redo:studio.can_redo(),
   gizmo:JSON.parse(studio.gizmo_state_json()),staticExport:studio.can_export_static_glb(),nativeReadiness:studio.static_glb_export_readiness(),branch:JSON.parse(studio.selected_branch_export_state_json()),
   translation:JSON.parse(studio.selected_local_translation_json()),tab:document.querySelector('.tabs [aria-selected=true]').id,
   hierarchy:[...document.querySelectorAll('#tree>[role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),hidden:x.hidden,expanded:x.getAttribute('aria-expanded'),level:x.getAttribute('aria-level'),tabIndex:x.tabIndex})),
   headers:{json:button('export-json'),glb:button('export-glb'),png:button('shot'),branch:button('export-selected-branch-glb'),jsonScope:g('scene-json-export-scope').textContent.trim(),glbScope:g('scene-glb-export-scope').textContent.trim(),glbHint:g('scene-glb-export-availability').textContent.trim(),branchHint:g('selected-branch-export-status').textContent.trim()},
   report:{open:details.open,hidden:details.hidden,summary:g('scene-json-export-details-toggle').textContent.trim(),empty:g('scene-json-export-empty').hidden,rows:[...g('scene-json-export-omissions').children].map(x=>({code:x.dataset.code,path:x.dataset.path,message:x.dataset.message,text:x.textContent.trim()}))},
   notice:{text:g('notice').textContent.trim(),hidden:g('notice').hidden,role:g('notice').getAttribute('role')},
   address:{path:location.pathname,search:location.search,hash:location.hash,length:history.length,nav:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   liveIds:[...document.querySelectorAll('[role=status],[aria-live]')].map(e=>e.id)};
 });return {...s,active:await focus(p)}
}
function historyState(s,undo,redo,nextUndo=null,nextRedo=null){assert.deepEqual(s.history,{undoCount:undo,redoCount:redo,nextUndo,nextRedo});assert.deepEqual([s.undo,s.redo],[undo>0,redo>0])}
function save(dir,name,b){fs.writeFileSync(path.join(dir,name),b,{flag:'wx'});return {file:name,...pair(b)}}
function bytes(r,d,k){return r[k]===null?null:REG(path.join(d,r[k].file))}
function rawEqual(a,b,d,ks=['pixels','png','document','packet','hierarchy','asset','branch']){for(const k of ks)assert.deepEqual(bytes(a,d,k),bytes(b,d,k),k)}
function document(r,d){return JSON.parse(bytes(r,d,'document'))}
function headerIdle(s){assert.equal(s.headers.jsonScope,SCOPE);assert.equal(s.headers.glbScope,GLB_SCOPE);assert.equal(s.headers.glbHint,s.staticExport?READY:UNSUPPORTED);assert.equal(s.headers.json.aria,null);assert.equal(s.headers.glb.aria,String(!s.staticExport));assert(!s.dragging&&!s.captured&&s.owner===null)}
function headerControls(s){for(const b of [s.headers.json,s.headers.glb,s.headers.png])assert.equal(b.disabled,false,b.id);assert.equal(s.headers.json.tabIndex,0);assert.equal(s.headers.glb.tabIndex,0);assert.equal(s.headers.png.tabIndex,0);assert.equal(s.headers.json.describedBy,'scene-json-export-scope');assert.equal(s.headers.glb.describedBy,'scene-glb-export-scope');assert.equal(s.headers.json.label,'Download static SceneDocument JSON');assert.equal(s.headers.glb.label,'Download visible static GLB');assert.equal(s.headers.glbScope,GLB_SCOPE);assert.equal(s.notice.role,'status')}
async function capture(p,dir,stem){
 await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const enc=v=>{let a='';for(let i=0;i<v.length;i+=16384)a+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(a)};
  const doc=studio.export_scene_json(),packet=studio.export_scene_json_packet(),branch=JSON.parse(studio.selected_branch_export_state_json()).nodeId;
  let denial=null;if(gizmoDragging()){const selected=JSON.parse(studio.scene_tree_json()).find(n=>n.selected);try{studio.export_selected_static_branch_glb(selected.id);denial='UNEXPECTED SUCCESS'}catch(e){denial=String(e)}}
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),pixels:enc(b),png:c.toDataURL('image/png').split(',')[1],document:doc,packet,hierarchy:JSON.stringify({tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json())}),asset:studio.can_export_static_glb()?enc(studio.export_static_glb()):null,branch:branch===null?null:enc(studio.export_selected_static_branch_glb(Number(branch))),denial}
 });assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);assert.equal(f.w,s.physical[0]);assert.equal(f.h,s.physical[1]);assert.equal(JSON.parse(f.packet).document,f.document);assert(Array.isArray(JSON.parse(f.packet).omissions));assert.deepEqual(JSON.parse(f.hierarchy),{tree:s.tree,parents:s.parents});
 const pix=Buffer.from(f.pixels,'base64'),png=Buffer.from(f.png,'base64');assert.equal(pix.length,f.w*f.h*4);assert(pix.some((x,i)=>x!==pix[i%4]));assert.equal(png.subarray(0,8).toString('hex'),'89504e470d0a1a0a');assert.equal(png.readUInt32BE(16),f.w);assert.equal(png.readUInt32BE(20),f.h);
 const x={state:s,nativeBranchDenial:f.denial,pixels:save(dir,stem+'.rgba',pix),png:save(dir,stem+'.png',png),document:save(dir,stem+'.json',Buffer.from(f.document)),packet:save(dir,stem+'.packet.json',Buffer.from(f.packet)),hierarchy:save(dir,stem+'.tree.json',Buffer.from(f.hierarchy)),asset:f.asset===null?null:save(dir,stem+'.glb',Buffer.from(f.asset,'base64')),branch:f.branch===null?null:save(dir,stem+'.branch.glb',Buffer.from(f.branch,'base64'))};
 headerControls(s);
 if(s.dragging){assert(s.owner!==null&&s.captured&&s.staticExport&&s.nativeReadiness==='ready'&&s.branch.nodeId===null&&x.branch===null&&/no active drag/.test(f.denial));assert(s.headers.branch.disabled&&s.headers.branch.tabIndex===-1&&s.headers.branch.aria==='true'&&s.headers.branchHint===BRANCH_DENY)}
 else{assert.equal(f.denial,null);headerIdle(s)}
 return x
}
async function keyboardFocus(p,id){
 const initial=await focus(p),reverse=await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id);
 const route=initial.id===id?{trace:[],active:initial}:await tabTo(p,id,reverse);
 assert(route.active.id===id&&route.active.focusVisible&&route.active.documentHasFocus);return {initial,reverse,...route}
}
async function action(p,view,id,render=true){
 const b=await state(p),n=await p.evaluate(()=>window.__r101Clicks.length);let route=null;
 if(view==='mobile'){await p.locator('#'+id).scrollIntoViewIfNeeded();await p.locator('#'+id).tap()}else{route=await keyboardFocus(p,id);await p.keyboard.press('Enter')}
 if(render)await waitFrame(p,10,b.serial);await tick(p);
 const events=await p.evaluate(n=>window.__r101Clicks.slice(n),n);assert(events.length===1&&events[0].id===id&&events[0].trusted&&(events[0].detail===0)===(view==='desktop'));return {route,event:events[0]}
}
async function exportAction(p,dir,view,id,label,expected,all,optional=false){
 const route=await keyboardFocus(p,id),before=await state(p),n=all.length,c0=await p.evaluate(()=>window.__r101Clicks.length),k0=await p.evaluate(()=>window.__r101Keys.length);
 // Binding issue is triggered by real keyboard activation, not DOM click,
 // even in mobile external-keyboard + actual touch capture.
 const pending=p.waitForEvent('download',{timeout:optional?1200:90000}).then(x=>({x}),e=>({e}));
 const key=id==='export-glb'?'Space':'Enter';await p.keyboard.press(key);
 const {x,e}=await pending;let download=null;
 if(e){assert(optional&&e.name==='TimeoutError');assert.equal(all.length,n)}
 else{assert.equal(all.length,n+1);assert.equal(await x.failure(),null);const fn=x.suggestedFilename();assert.equal(fn,expected.filename);const file=view+'-'+label+'.download.'+expected.ext;await x.saveAs(path.join(dir,file));const b=REG(path.join(dir,file));download={file,filename:fn,...pair(b)};if(expected.bytes!==null)assert.deepEqual(b,expected.bytes)}
 await tick(p);await p.waitForFunction(()=>!dirty&&!busy);const after=await state(p),events=await p.evaluate(n=>window.__r101Clicks.slice(n),c0),keys=await p.evaluate(n=>window.__r101Keys.slice(n),k0);
 assert(events.length===1&&events[0].id===id&&events[0].trusted&&events[0].detail===0);
 assert(keys.length===1&&keys[0].id===id&&keys[0].trusted&&keys[0].key===(key==='Space'?' ':key));
 assert.equal(after.active.id,id);assert(after.active.documentHasFocus&&after.active.focusVisible);assert.equal(before.owner,after.owner);assert.equal(before.dragging,after.dragging);
 for(const s of [before,after]){assert.equal(s.captured,s.dragging);assert.deepEqual(s.history,before.history)}
 assert.deepEqual(events[0].owner,before.owner);assert.deepEqual(keys[0].owner,before.owner);assert.equal(events[0].captured,before.captured);assert.equal(keys[0].captured,before.captured);assert.equal(events[0].dragging,before.dragging);assert.equal(keys[0].dragging,before.dragging);
 return {id,label,route,key,before,after,event:events[0],keyEvent:keys[0],download,downloadBefore:n,downloadAfter:all.length,timeoutMs:optional?1200:90000}
}
const jsonSpec=(row,dir)=>({filename:'Tria-Studio-'+(row.state.scene===0?'gltf-pbr-gallery':'local-asset')+'.json',ext:'json',bytes:bytes(row,dir,'document')});
const glbSpec=(row,dir)=>({filename:'Tria-Studio-local-asset.glb',ext:'glb',bytes:bytes(row,dir,'asset')});
const branchSpec=(row,dir)=>({filename:'Tria-Studio-selected-branch.glb',ext:'glb',bytes:bytes(row,dir,'branch')});
const pngSpec=()=>({filename:'Tria-Studio-local-asset.png',ext:'png',bytes:null});
function heldHeaderOld(s){return s.headers.jsonScope===SCOPE&&s.headers.glbHint===READY&&s.headers.json.aria!== 'true'&&s.headers.glb.aria==='false'}
function heldHeaderDesired(s){return s.headers.json.aria==='true'&&s.headers.glb.aria==='true'&&s.headers.glbHint===DENY&&s.headers.jsonScope.startsWith(SCOPE)&&s.headers.jsonScope.includes(DENY)}
function movedOnly(a,b,d){
 const x=document(a,d),y=document(b,d);assert.equal(x.nodes.length,2);assert.equal(y.nodes.length,2);assert.notDeepEqual(y.nodes[0].translation,x.nodes[0].translation);
 const z=JSON.parse(JSON.stringify(y));z.nodes[0].translation=x.nodes[0].translation;assert.deepEqual(z,x);assert.notDeepEqual(bytes(a,d,'asset'),bytes(b,d,'asset'));assert.notDeepEqual(bytes(a,d,'pixels'),bytes(b,d,'pixels'));
}
async function startGesture(p,c,view,dir,prior,put,hold){
 await p.locator('#viewport').scrollIntoViewIfNeeded();const pts=await pointerPoints(p,dir,prior),n=await p.evaluate(()=>window.__r101Pointers.length),cdp=view==='mobile'?await c.newCDPSession(p):null,ptr=cdp?'touch':'mouse';
 if(cdp)await touch(cdp,'touchStart',[pts.start]);else{await p.mouse.move(pts.start.x,pts.start.y);await p.mouse.down()}
 await tick(p);const ds=(await pointers(p,n)).filter(x=>x.type==='pointerdown'&&x.trusted&&x.target==='CANVAS');assert.equal(ds.length,1);const owner=ds[0].id;assert.equal(ds[0].pointerType,ptr);assert(await captured(p,owner)&&(await state(p)).dragging);
 if(cdp)await touch(cdp,'touchMove',[pts.end]);else await p.mouse.move(pts.end.x,pts.end.y);
 await p.waitForFunction(()=>gizmoDragging()&&!dirty&&!busy);const held=await put(hold);assert(held.state.dragging&&await captured(p,owner)&&typed(await pointers(p,n),'pointermove',owner,ptr));movedOnly(prior,held,dir);
 return {cdp,owner,ptr,n,pts,down:ds[0],held};
}
async function endGesture(p,g,view,put,name,commit){
 assert(await captured(p,g.owner)&&(await state(p)).dragging);let cancelRoute=null;
 if(commit){if(g.cdp)await touch(g.cdp,'touchEnd',[]);else await p.mouse.up()}
 else if(g.cdp)await touch(g.cdp,'touchCancel',[]);
 else{cancelRoute=await keyboardFocus(p,'viewport');assert(await captured(p,g.owner));await p.keyboard.press('Escape');await tick(p);await p.mouse.up()}
 await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&!busy);const row=await put(name);assert(!await captured(p,g.owner));const events=await pointers(p,g.n);
 assert(events.every(x=>x.trusted)&&typed(events,commit?'pointerup':g.cdp?'pointercancel':'pointerup',g.owner,g.ptr));
 if(g.cdp)await g.cdp.detach();
 return {row,proof:{points:g.pts,owner:g.owner,pointerType:g.ptr,down:g.down,events,captureAtStart:true,captureBeforeEnd:true,captureAfter:false,end:commit?'commit':g.cdp?'touchCancel':'Escape',cancelRoute}}
}
async function lane(browser,origin,url,view,w,h,signals,wire,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),caps={},actions={},all=[];p.on('download',x=>all.push(x.suggestedFilename()));
 const put=async n=>{assert(!(n in caps));const r=await capture(p,dir,view+'-'+n);historyState(r.state,...(['committed','committed-clean'].includes(n)?[1,0,'transform',null]:n==='undone'?[0,1,null,'transform']:[0,0]));assert.equal(r.state.dragging,HELD.has(n));return caps[n]=r};
 try{
  await p.goto(url,{waitUntil:'load'});await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin');assert(!builtin.state.staticExport&&builtin.asset===null&&builtin.branch===null);
  actions.builtinGlb=await exportAction(p,dir,view,'export-glb','builtin-glb',glbSpec(builtin,dir),all,true);assert(actions.builtinGlb.download===null&&actions.builtinGlb.after.notice.text===UNSUPPORTED);
  actions.builtinJson=await exportAction(p,dir,view,'export-json','builtin-json',jsonSpec(builtin,dir),all);
  actions.load=await load(p,view,wire);actions.select=await select(p,view,0);const selected=await put('selected');
  assert.deepEqual(selected.state.tree.map(x=>x.name),[LEFT,RIGHT]);assert.equal(selected.state.nativeName,LEFT);assert.equal(selected.state.picked,LEFT);assert(selected.state.staticExport&&selected.branch!==null&&!selected.state.gizmo.visible);
  const ids=selected.state.tree.map(x=>x.id);assert(ids.length===2&&ids.every(Number.isSafeInteger)&&ids[0]>0&&ids[1]>ids[0]);
  actions.idleJson=await exportAction(p,dir,view,'export-json','idle-json',jsonSpec(selected,dir),all);
  actions.idleGlb=await exportAction(p,dir,view,'export-glb','idle-glb',glbSpec(selected,dir),all);
  await goTab(p,'tab-tree',view);actions.idleBranch=await exportAction(p,dir,view,'export-selected-branch-glb','idle-branch',branchSpec(selected,dir),all);
  await goTab(p,'tab-scenes',view);actions.reportFocus=await keyboardFocus(p,'scene-json-export-details-toggle');assert(!(await state(p)).report.open);await p.keyboard.press('Enter');const opened=(await state(p)).report;assert(opened.open&&!opened.hidden);
  await goTab(p,'tab-inspector',view);actions.show=await action(p,view,'gizmo-visible');const ready=await put('ready');assert(ready.state.gizmo.visible&&ready.state.gizmo.hasTarget&&ready.state.report.open);rawEqual(selected,ready,dir,['document','packet','hierarchy','asset','branch']);
  const g=await startGesture(p,c,view,dir,ready,put,'held'),held=g.held;assert.deepEqual(held.state.report,opened);
  actions.heldJson=await exportAction(p,dir,view,'export-json','held-json',jsonSpec(held,dir),all,true);const hj=await put('held-json');rawEqual(held,hj,dir);
  actions.heldGlb=await exportAction(p,dir,view,'export-glb','held-glb',glbSpec(held,dir),all,true);const hg=await put('held-glb');rawEqual(held,hg,dir);
  actions.heldPng=await exportAction(p,dir,view,'shot','held-png',pngSpec(),all);const hp=await put('held-png');rawEqual(held,hp,dir,['pixels','document','packet','hierarchy','asset','branch']);
  assert.equal(g.owner,hp.state.owner);assert.deepEqual(held.state.address,hp.state.address);
  const leak=!!actions.heldJson.download&&!!actions.heldGlb.download;
  const guarded=!actions.heldJson.download&&!actions.heldGlb.download;
  assert(leak||guarded,'partial/ambiguous target cannot count as old red or desired green');
  for(const r of [held,hj,hg,hp])assert(leak?heldHeaderOld(r.state):heldHeaderDesired(r.state));
  if(leak){assert(!hj.state.report.open&&!hj.state.report.hidden);assert.notDeepEqual(hj.state.report,opened);assert.notDeepEqual(bytes(ready,dir,'document'),bytes(held,dir,'document'));assert.notDeepEqual(bytes(ready,dir,'asset'),bytes(held,dir,'asset'))}
  else{for(const r of [hj,hg,hp])assert.deepEqual(r.state.report,opened);for(const a of [actions.heldJson,actions.heldGlb])assert.equal(a.after.notice.text,DENY)}
  const cancelled=await endGesture(p,g,view,put,'cancelled',false);actions.cancel=cancelled.proof;rawEqual(ready,cancelled.row,dir,['document','packet','hierarchy','asset','branch']);
  actions.hide=await action(p,view,'gizmo-visible');const clean=await put('cancelled-clean');rawEqual(selected,clean,dir,['pixels','document','packet','hierarchy','asset','branch']);
  actions.cancelJson=await exportAction(p,dir,view,'export-json','cancel-json',jsonSpec(clean,dir),all);actions.cancelGlb=await exportAction(p,dir,view,'export-glb','cancel-glb',glbSpec(clean,dir),all);
  actions.show2=await action(p,view,'gizmo-visible');const ready2=await put('ready2');rawEqual(ready,ready2,dir,['document','packet','hierarchy','asset','branch']);
  const g2=await startGesture(p,c,view,dir,ready2,put,'held2'),commit=await endGesture(p,g2,view,put,'committed',true);actions.commit=commit.proof;rawEqual(g2.held,commit.row,dir,['document','packet','hierarchy','asset']);movedOnly(ready2,commit.row,dir);assert(leak?heldHeaderOld(g2.held.state):heldHeaderDesired(g2.held.state));
  actions.hide2=await action(p,view,'gizmo-visible');const committed=await put('committed-clean');assert(!committed.state.gizmo.visible);
  actions.commitJson=await exportAction(p,dir,view,'export-json','commit-json',jsonSpec(committed,dir),all);actions.commitGlb=await exportAction(p,dir,view,'export-glb','commit-glb',glbSpec(committed,dir),all);
  await goTab(p,'tab-tree',view);actions.undo=await action(p,view,'undo-edit');const undone=await put('undone');rawEqual(selected,undone,dir,['pixels','document','packet','hierarchy','asset','branch']);
  await p.waitForTimeout(1250);assert.equal(all.length,leak?11:9);assert.deepEqual(all,Object.values(actions).filter(a=>a.download).map(a=>a.download.filename));assert.deepEqual(Object.keys(caps),ROWS);
  const baseLive=builtin.state.liveIds;for(const r of Object.values(caps))assert.deepEqual(r.state.liveIds,baseLive);
  return {view,w,h,ids,caps,actions,downloadNames:all,downloadCount:all.length,oldLeaks:leak,targetPassed:guarded,skip}
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(url,{waitUntil:'load'});const a=await p.evaluate(({view,w,h})=>{const g=id=>document.getElementById(id),b=id=>{const x=g(id);return {tag:x.tagName,disabled:x.disabled,tabIndex:x.tabIndex,aria:x.getAttribute('aria-disabled'),describedBy:x.getAttribute('aria-describedby')}};return {view,w,h,json:b('export-json'),glb:b('export-glb'),png:b('shot'),jsonScope:g('scene-json-export-scope').textContent.trim(),glbScope:g('scene-glb-export-scope').textContent.trim(),glbHint:g('scene-glb-export-availability').textContent.trim(),reportHidden:g('scene-json-export-details').hidden,reportOpen:g('scene-json-export-details').open,skipHidden:g('studio-skip-viewport').hidden,liveIds:[...document.querySelectorAll('[role=status],[aria-live]')].map(x=>x.id)}},{view,w,h});
 assert.deepEqual(a.json,{tag:'BUTTON',disabled:false,tabIndex:0,aria:null,describedBy:'scene-json-export-scope'});assert.deepEqual(a.glb,{tag:'BUTTON',disabled:false,tabIndex:0,aria:'true',describedBy:'scene-glb-export-scope'});assert.deepEqual(a.png,{tag:'BUTTON',disabled:false,tabIndex:0,aria:null,describedBy:null});assert(a.reportHidden&&!a.reportOpen&&a.skipHidden&&a.jsonScope===SCOPE&&a.glbScope===GLB_SCOPE);return a
 }finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,8);const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),fb=tracked(T,FIX),f=JSON.parse(fb),wire=Buffer.from(f.wire.base64,'base64');assert.equal(f.schema,'tria-r97-history-preview-authored-wire-v1');assert.deepEqual(pair(wire),{bytes:f.wire.bytes,sha256:f.wire.sha256});const old=JSON.parse(tracked(T,BASE+'old-baseline.json'));assert.deepEqual(pair(wire),old.fixture.wire);
 const html=REG(path.join(P,'studio/index.html'));const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html)}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,wire,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.targetPassed===lanes[0].targetPassed));const targetPassed=lanes.every(x=>x.targetPassed);assert.equal(require('playwright/package.json').version,'1.62.1');console.log(JSON.stringify({schema:'tria-r101-studio-export-gesture-v1',source,targetPassed,fixtureSource:pair(fb),wire:pair(wire),browser:browser.version(),playwright:'1.62.1',lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R101_EXPORT_GESTURE_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
