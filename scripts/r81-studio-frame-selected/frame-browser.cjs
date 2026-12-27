// R81 test-only: selected local mesh camera framing and previous-view restoration.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio camera-only framing of visible selected direct static local GLB mesh draws and exact paused prior view restoration; no scene edit or GPU claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r81_frame_selected_tests.rs','scripts/r81-studio-frame-selected/frame-browser.cjs','scripts/r81-studio-frame-selected/verify-frame.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r81_frame_selected_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r81-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{window.__r81FileSelections=[];window.__r81Clicks=[];document.addEventListener('click',e=>{if(e.target.closest('#frame-selected,#return-previous-view'))window.__r81Clicks.push({id:e.target.closest('button').id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);document.addEventListener('change',e=>{if(e.target.id==='file')window.__r81FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)});p.setDefaultTimeout(90000);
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

const PARENT='R81FrameParent',CHILD='R81FrameChild',EMPTY='R81FrameEmpty',ASSET='r81-frame-selected.glb';
const WHOLE=[1,0,0],CENTER=[6,0,0],GROUP='frame-selection-controls',STATUS='frame-selection-status',FRAME='frame-selected',RETURN='return-previous-view';
async function state(p){
 const a=await p.evaluate(({group,status,frame,back})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status);
  const read=typeof studio.frame_selection_state_json==='function'?JSON.parse(studio.frame_selection_state_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  const ctl=x=>x?{count:document.querySelectorAll('#'+x.id).length,tag:x.tagName,type:x.type,text:x.textContent.trim(),disabled:x.disabled,ariaDisabled:x.getAttribute('aria-disabled'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:rect(x)}:null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,timeval:g('timeval').textContent,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex})),
   nativeMethods:[typeof studio.frame_selection_state_json==='function',typeof studio.frame_selected_local_mesh==='function',typeof studio.restore_previous_view==='function'],native:read,
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,visible:!!gr?.getClientRects().length,
    status:st?{role:st.getAttribute('role'),text:st.textContent.trim()}:null,frame:ctl(g(frame)),back:ctl(g(back))}};
 },{group:GROUP,status:STATUS,frame:FRAME,back:RETURN});return {...a,active:await focus(p)};
}
function authored(s,hidden=false){
 const names=hidden?[PARENT,EMPTY]:[PARENT,CHILD,EMPTY];
 assert.deepEqual(s.tree.map(n=>n.name),names);assert.deepEqual(s.tree.map(n=>n.depth),hidden?[0,1]:[0,1,1]);assert(s.tree.every(n=>n.visible));
 const ids=s.tree.map(n=>n.id);assert(ids.every((x,i)=>Number.isSafeInteger(x)&&x>0&&(!i||x>ids[i-1])));
 assert.deepEqual(s.hierarchy.map(x=>x.id),ids);return Object.fromEntries(names.map((n,i)=>[n,ids[i]]));
}
function status(s,want,id=null,active=false){
 const q=s.controls;assert.deepEqual(s.nativeMethods,[want,want,want]);
 if(!want){assert.equal(q.group,false);assert.equal(s.native,null);assert.equal(q.frame,null);assert.equal(q.back,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Frame selection'&&q.hidden===false);
 assert(q.status&&q.status.role==='status'&&q.status.text&&/frame|view|select|mesh/i.test(q.status.text));
 for(const [button,text] of [[q.frame,'Frame selected'],[q.back,'Return to previous view']])assert(button&&button.count===1&&button.tag==='BUTTON'&&button.type==='button'&&button.text===text&&button.describedBy?.split(/\s+/).includes(STATUS)&&!button.disabled);
 assert.deepEqual(s.native,{nodeId:id===null?null:String(id),active});
 assert.equal(q.frame.ariaDisabled,String(id===null||active));assert.equal(q.back.ariaDisabled,String(!active));
}
function stable(a,b,{selection=true,view=true,history=true,framing=true,settings=true}={}){
 for(const k of ['scene','t','playing','busy','backend','engine','staticExport','address','physical'])assert.deepEqual(a[k],b[k],k);
 if(view)for(const k of ['yaw','pitch','zoom'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','nativeName','picked','gizmo'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(framing)assert.deepEqual(a.native,b.native);
 if(settings)assert.deepEqual(a.settings,b.settings);
}
async function capture(p,dir,stem){
 await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const encode=v=>{let raw='';for(let i=0;i<v.length;i+=16384)raw+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(raw)};
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:encode(b),doc:studio.export_scene_json(),glb:studio.can_export_static_glb()?encode(studio.export_static_glb()):null};
 });
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);const b=Buffer.from(f.raw,'base64'),doc=Buffer.from(f.doc,'utf8');assert.equal(b.length,f.w*f.h*4);assert(b.some((x,i)=>x!==b[i%4]));
 const pixels={file:stem+'.rgba',w:f.w,h:f.h,serial:f.serial,...pair(b)},document={file:stem+'.json',...pair(doc)};
 const glb=f.glb===null?null:Buffer.from(f.glb,'base64'),asset=glb===null?null:{file:stem+'.glb',...pair(glb)};
 const rows=[[pixels,b],[document,doc]];if(asset)rows.push([asset,glb]);
 for(const [r,v] of rows)fs.writeFileSync(path.join(dir,r.file),v,{flag:'wx'});
 return {state:s,pixels,document,asset};
}
function bytes(a,dir,k){return a[k]===null?null:REG(path.join(dir,a[k].file))}
function rawEqual(a,b,dir,{pixels=true}={}){for(const k of ['pixels','document','asset'])if(k!=='pixels'||pixels)assert.deepEqual(bytes(a,dir,k),bytes(b,dir,k),k)}
async function load(p,view,glb){
 const b=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r81FileSelections.length);
 await chooser.setFiles({name:ASSET,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r81FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r81FileSelections[n],n);assert.deepEqual(f,[{name:ASSET,bytes:glb.length}]);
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
async function select(p,view,name){
 await goTab(p,'tab-tree',view);const b=await state(p),identity=authored(b),id=identity[name];
 if(view==='mobile')await p.locator('#tree > [role=treeitem]').filter({hasText:name}).tap();
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');for(let i=0;i<[PARENT,CHILD,EMPTY].indexOf(name);i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);await tick(p);const s=await state(p);assert.equal(s.nativeName,name);assert.equal(s.picked,name);assert.deepEqual(s.tree.filter(n=>n.selected).map(n=>n.id),[id]);assert.equal(s.hierarchy.find(n=>n.id===id).tabIndex,0);if(view==='desktop')assert.equal(s.active.nodeId,id);return {id,focus:s.active,activation:view==='mobile'?'touch':'keyboard'};
}
async function selectBuiltin(p,view){
 await goTab(p,'tab-tree',view);const b=await state(p),index=b.tree.findIndex(n=>n.visible&&n.name);
 assert(index>=0);const node=b.tree[index];assert(Number.isSafeInteger(node.id)&&node.id>=0);
 if(view==='mobile')await p.locator('#tree > [role=treeitem]').nth(index).tap();
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');for(let i=0;i<index;i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,node.id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter')}
 await waitFrame(p,0,b.serial);await tick(p);const a=await state(p);assert.equal(a.nativeName,node.name);assert.equal(a.picked,node.name);assert.deepEqual(a.tree.filter(n=>n.selected).map(n=>n.id),[node.id]);assert.equal(a.hierarchy.find(n=>n.id===node.id).tabIndex,0);
 if(view==='desktop')assert.equal(a.active.nodeId,node.id);return {nodeId:node.id,name:node.name,index,focus:a.active,activation:view==='mobile'?'touch':'keyboard'};
}
function document(a,dir){return JSON.parse(bytes(a,dir,'document'))}
function target(a,dir,to){assert.deepEqual(document(a,dir).camera.target,to)}
function cameraOnly(a,b,dir){const d=document(a,dir),e=document(b,dir);assert.notDeepEqual(d.camera,e.camera);e.camera=d.camera;assert.deepEqual(d,e);assert.deepEqual(bytes(a,dir,'asset'),bytes(b,dir,'asset'))}
function focusTarget(a,id){assert.equal(a.id,id);assert(a.focusVisible&&a.documentHasFocus);assert(a.rect.w>=44&&a.rect.h>=44&&a.rect.x>=-1&&a.rect.y>=-1&&a.rect.x+a.rect.w<=a.viewport[0]+1&&a.rect.y+a.rect.h<=a.viewport[1]+1,a)}
async function activateFrame(p,view,id){
 const q=p.locator('#'+id);let rect,activation;
 if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);rect={x:r.x,y:r.y,w:r.width,h:r.height};activation='touch'}
 else{const f=await focus(p);if(f.id!==id)await tabTo(p,id,f.id===RETURN&&id===FRAME);const a=await focus(p);focusTarget(a,id);rect=a.rect;activation='keyboard'}
 const b=await state(p),n=await p.evaluate(()=>window.__r81Clicks.length);
 if(view==='mobile')await q.tap();else await p.keyboard.press('Enter');
 await waitFrame(p,10,b.serial);await tick(p);const ev=await p.evaluate(n=>window.__r81Clicks.slice(n),n);assert.equal(ev.length,1);assert.equal(ev[0].id,id);assert(ev[0].trusted);assert.equal(ev[0].detail===0,view==='desktop');
 const a=await focus(p);if(view==='desktop')focusTarget(a,id);return {id,rect,activation,event:ev[0],focus:a};
}
async function transport(p,view,id){
 const b=await state(p),q=p.locator('#'+id);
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
async function history(p,view,id){
 await goTab(p,'tab-tree',view);const b=await state(p);
 if(view==='mobile')await p.locator('#'+id).tap();else{await tabTo(p,id);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);await tick(p);const a=await state(p);if(view==='desktop')assert.equal(a.active.id,id);return {id,activation:view==='mobile'?'touch':'keyboard',focus:a.active};
}
async function deny(p,dir,view,name,node,kind,before,caps){
 const result=await p.evaluate(({node,kind})=>{
  try{let v=kind==='return'?studio.restore_previous_view():studio.frame_selected_local_mesh(kind==='nan'?NaN:node);return {returned:v,threw:false}}
  catch(e){return {returned:null,threw:true,message:String(e)}}
 },{node,kind});assert(result.threw||result.returned===false,result);await tick(p);
 const row=await capture(p,dir,view+'-'+name);assert(!(name in caps));caps[name]=row;stable(before.state,row.state);assert.equal(row.state.serial,before.state.serial);rawEqual(before,row,dir);
 return {name,node,kind,result};
}
async function centerPick(p,view){
 const viewport=p.locator('#viewport');await viewport.scrollIntoViewIfNeeded();
 const b=await state(p),r=await viewport.boundingBox();assert(r&&r.width>0&&r.height>0);
 const x=r.x+r.width/2,y=r.y+r.height/2,screen=p.viewportSize();
 assert(screen&&x>=0&&x<screen.width&&y>=0&&y<screen.height,'center pick must be inside the actual browser viewport');
 if(view==='mobile')await p.touchscreen.tap(x,y);else await p.mouse.click(x,y);
 await waitFrame(p,10,b.serial);await tick(p);const a=await state(p);assert.equal(a.nativeName,CHILD);return {activation:view==='mobile'?'touch':'pointer',x,y,viewport:r,selected:a.tree.find(n=>n.selected).id};
}
async function lane(browser,origin,url,view,w,h,signals,glb,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals);let downloads=0;p.on('download',()=>downloads++);
 const caps={},desired={},denials=[];const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin'),want=builtin.state.controls.group;assert(!builtin.state.staticExport&&!builtin.state.nativeName);status(builtin.state,want);
  const builtinSelection=await selectBuiltin(p,view),builtinSelected=await put('builtin-selected');assert(!builtinSelected.state.staticExport);status(builtinSelected.state,want);rawEqual(builtin,builtinSelected,dir,{pixels:false});
  if(want)denials.push(await deny(p,dir,view,'builtin-denied',builtinSelection.nodeId,'frame',builtinSelected,caps));
  const file=await load(p,view,glb),local=await put('local'),first=authored(local.state);assert(local.state.staticExport&&!local.state.nativeName&&!local.state.undo&&!local.state.redo);target(local,dir,WHOLE);status(local.state,want);
  if(want)denials.push(await deny(p,dir,view,'no-target-denied',first[CHILD],'frame',local,caps));
  const emptySelection=await select(p,view,EMPTY),empty=await put('empty');target(empty,dir,WHOLE);status(empty.state,want);rawEqual(local,empty,dir,{pixels:false});
  if(want)denials.push(await deny(p,dir,view,'empty-denied',first[EMPTY],'frame',empty,caps));
  const selection=await select(p,view,CHILD),child=await put('child');assert.equal(selection.id,first[CHILD]);target(child,dir,WHOLE);status(child.state,want,first[CHILD]);rawEqual(local,child,dir,{pixels:false});
  const prep1=await prepareView(p,view),zoomed=await put('zoomed');target(zoomed,dir,WHOLE);assert.notDeepEqual(bytes(child,dir,'pixels'),bytes(zoomed,dir,'pixels'));assert.deepEqual(bytes(child,dir,'asset'),bytes(zoomed,dir,'asset'));
  const reset=await transport(p,view,'reset'),resetRow=await put('reset');rawEqual(child,resetRow,dir);status(resetRow.state,want,first[CHILD]);
  const prep2=await prepareView(p,view),prepared=await put('prepared');rawEqual(zoomed,prepared,dir);status(prepared.state,want,first[CHILD]);
  await goTab(p,'tab-inspector',view);
  if(want){
   for(const [name,node,kind] of [['stale-denied',first[PARENT],'frame'],['unknown-denied',Number.MAX_SAFE_INTEGER,'frame'],['invalid-denied',null,'nan'],['inactive-return-denied',null,'return']])denials.push(await deny(p,dir,view,name,node,kind,prepared,caps));
   desired.frame=await activateFrame(p,view,FRAME);const framed=await put('framed');status(framed.state,true,first[CHILD],true);stable(prepared.state,framed.state,{view:false,framing:false});assert.equal(framed.state.zoom,1);assert.equal(framed.state.yaw,prepared.state.yaw);assert.equal(framed.state.pitch,prepared.state.pitch);target(framed,dir,CENTER);cameraOnly(prepared,framed,dir);assert.notDeepEqual(bytes(prepared,dir,'pixels'),bytes(framed,dir,'pixels'));
   denials.push(await deny(p,dir,view,'repeat-denied',first[CHILD],'frame',framed,caps));
   desired.center=await centerPick(p,view);const center=await put('center-picked');rawEqual(framed,center,dir);stable(framed.state,center.state);assert.equal(desired.center.selected,first[CHILD]);
   desired.activeZoom=await transport(p,view,'out');const activeZoom=await put('active-zoom');status(activeZoom.state,true,first[CHILD],true);target(activeZoom,dir,CENTER);cameraOnly(framed,activeZoom,dir);assert.notDeepEqual(bytes(framed,dir,'pixels'),bytes(activeZoom,dir,'pixels'));
   await goTab(p,'tab-inspector',view);desired.back=await activateFrame(p,view,RETURN);const returned=await put('returned');status(returned.state,true,first[CHILD]);stable(prepared.state,returned.state);rawEqual(prepared,returned,dir);
   denials.push(await deny(p,dir,view,'return-again-denied',null,'return',returned,caps));
   desired.frameReset=await activateFrame(p,view,FRAME);const frameReset=await put('framed-for-reset');rawEqual(framed,frameReset,dir);status(frameReset.state,true,first[CHILD],true);
   desired.reset=await transport(p,view,'reset');const resetAfter=await put('reset-after-frame');rawEqual(child,resetAfter,dir);status(resetAfter.state,true,first[CHILD]);
   await goTab(p,'tab-inspector',view);desired.frameReimport=await activateFrame(p,view,FRAME);const reimp=await put('framed-for-reimport');status(reimp.state,true,first[CHILD],true);target(reimp,dir,CENTER);cameraOnly(child,reimp,dir);
  }else{assert.equal(await p.locator('#'+GROUP).count(),0);assert.equal(await p.locator('#'+FRAME).count(),0);assert.equal(await p.locator('#'+RETURN).count(),0)}
  const refile=await load(p,view,glb),fresh=await put('fresh'),second=authored(fresh.state);assert(second[PARENT]>first[EMPTY]);rawEqual(local,fresh,dir);status(fresh.state,want);
  const freshSelect=await select(p,view,CHILD),freshChild=await put('fresh-child');assert.equal(freshSelect.id,second[CHILD]);rawEqual(child,freshChild,dir);status(freshChild.state,want,second[CHILD]);
  const hide=await history(p,view,'hide-selected'),hidden=await put('hidden');assert(hidden.state.nativeName===''&&hidden.state.undo&&!hidden.state.redo&&hidden.state.staticExport);authored(hidden.state,true);status(hidden.state,want);assert.notDeepEqual(bytes(local,dir,'pixels'),bytes(hidden,dir,'pixels'));
  if(want)denials.push(await deny(p,dir,view,'hidden-denied',second[CHILD],'frame',hidden,caps));
  const undoHide=await history(p,view,'undo-edit'),restored=await put('restored');assert(restored.state.nativeName===''&&!restored.state.undo&&restored.state.redo);assert.deepEqual(authored(restored.state),second);rawEqual(fresh,restored,dir);status(restored.state,want);
  assert.equal(downloads,0);return {view,w,h,want,skip,builtinSelection,file,refile,emptySelection,selection,prep1,reset,prep2,freshSelect,hide,undoHide,first,second,caps,desired,denials,downloads};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,frameCount:await p.locator('#'+FRAME).count(),returnCount:await p.locator('#'+RETURN).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r81-studio-frame-selected-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
