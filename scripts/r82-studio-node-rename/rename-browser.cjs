// R82 test-only: explicit accessible local node rename with native undo and exact exports.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual Studio exact selected visible static local GLB node name edit and native undo/redo; name-only exports and retained complete paused CPU pixels';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r82_node_rename_tests.rs','scripts/r82-studio-node-rename/rename-browser.cjs','scripts/r82-studio-node-rename/verify-rename.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r82_node_rename_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r82-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{window.__r82FileSelections=[];window.__r82Clicks=[];window.__r82NameKeys=[];document.addEventListener('keydown',e=>{if(e.target.id==='node-name')window.__r82NameKeys.push({key:e.key,ctrl:e.ctrlKey,trusted:e.isTrusted})},true);document.addEventListener('click',e=>{if(e.target.closest('#apply-node-name'))window.__r82Clicks.push({id:e.target.closest('button').id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);document.addEventListener('change',e=>{if(e.target.id==='file')window.__r82FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)});p.setDefaultTimeout(90000);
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

// R82 exact selected id/name readback and user actions.
const ROOT='R82Root',SAME='R82Duplicate',RENAMED='  Gövde "R82" <mesh> \\ 🧿  ',LIMIT='é'.repeat(128);
const ASSET='r82-node-rename.glb',ANIMATED='r82-animated.glb',GROUP='node-name-controls',STATUS='node-name-status',INPUT='node-name',APPLY='apply-node-name';
assert.equal(Buffer.byteLength(LIMIT),256);
async function state(p){
 const a=await p.evaluate(({group,status,input,apply})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status),field=g(input),button=g(apply);
  const read=typeof studio.selected_local_name_json==='function'?JSON.parse(studio.selected_local_name_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  const ctl=x=>x?{count:document.querySelectorAll('#'+x.id).length,tag:x.tagName,type:x.type,text:x.textContent.trim(),value:x.value,disabled:x.disabled,ariaDisabled:x.getAttribute('aria-disabled'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:rect(x)}:null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,scope:g('mat-override-scope').textContent,
   undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),clips:JSON.parse(studio.clips_json()),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,label:x.lastElementChild.textContent,children:[...x.children].map(y=>y.tagName),labelChildren:x.lastElementChild.childElementCount})),
   nativeMethods:[typeof studio.selected_local_name_json==='function',typeof studio.apply_selected_local_name==='function'],native:read,
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,visible:!!gr?.getClientRects().length,
    status:st?{role:st.getAttribute('role'),text:st.textContent.trim(),live:st.getAttribute('aria-live')}:null,
    input:ctl(field),inputLabels:field?[...field.labels].map(x=>x.textContent.trim()):null,apply:ctl(button)}};
 },{group:GROUP,status:STATUS,input:INPUT,apply:APPLY});return {...a,active:await focus(p)};
}
function authored(s,left=SAME,hidden=false){
 const names=hidden?[ROOT,SAME]:[ROOT,left,SAME];assert.deepEqual(s.tree.map(n=>n.name),names);
 assert.deepEqual(s.tree.map(n=>n.depth),hidden?[0,1]:[0,1,1]);assert(s.tree.every(n=>n.visible));
 const ids=s.tree.map(n=>n.id);assert(ids.every((x,i)=>Number.isSafeInteger(x)&&x>0&&(!i||x>ids[i-1])));
 assert.deepEqual(s.hierarchy.map(x=>x.id),ids);assert.deepEqual(s.hierarchy.map(x=>x.label),names);
 assert(s.hierarchy.every(x=>x.labelChildren===0&&x.children.join(',')==='SPAN,SPAN'));
 assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);return {root:ids[0],left:hidden?null:ids[1],right:ids.at(-1)};
}
function status(s,want,id=null,name=null,draft=name){
 const q=s.controls;assert.deepEqual(s.nativeMethods,[want,want]);
 if(!want){assert.equal(q.group,false);assert.equal(s.native,null);assert.equal(q.input,null);assert.equal(q.apply,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Rename selected node'&&q.hidden===false);
 assert(q.status&&q.status.role==='status'&&q.status.text);
 assert(q.input&&q.input.count===1&&q.input.tag==='INPUT'&&q.input.type==='text'&&q.input.describedBy?.split(/\s+/).includes(STATUS));
 assert.deepEqual(q.inputLabels,['Node name']);
 assert(q.apply&&q.apply.count===1&&q.apply.tag==='BUTTON'&&q.apply.type==='button'&&q.apply.text==='Apply name'&&q.apply.describedBy?.split(/\s+/).includes(STATUS)&&!q.apply.disabled);
 assert.deepEqual(s.native,id===null?null:{nodeId:String(id),name});
 assert.equal(q.input.disabled,id===null);assert.equal(q.apply.ariaDisabled,String(id===null));
 assert.equal(q.input.value,draft??'');
}
function stable(a,b,{selection=true,history=true,name=true}={}){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(selection){assert.deepEqual(a.gizmo,b.gizmo);assert.deepEqual(a.tree.map(n=>[n.id,n.depth,n.visible,n.selected]),b.tree.map(n=>[n.id,n.depth,n.visible,n.selected]))}
 if(selection&&name)for(const k of ['tree','nativeName','picked','scope','native','hierarchy'])assert.deepEqual(a[k],b[k],k);
}
function selected(s,id,name){assert.deepEqual(s.tree.filter(n=>n.selected).map(n=>n.id),[id]);assert.equal(s.nativeName,name);assert.equal(s.picked,name);assert.equal(s.hierarchy.find(n=>n.id===id).tabIndex,0);assert(s.scope.startsWith('Selected node: '+name+'. '))}
function nameDelta(a,b,dir,name){
 const d=JSON.parse(bytes(a,dir,'document')),e=JSON.parse(bytes(b,dir,'document'));assert.equal(d.nodes[1].name,SAME);assert.equal(e.nodes[1].name,name);e.nodes[1].name=SAME;assert.deepEqual(d,e);
 assert.deepEqual(bytes(a,dir,'pixels'),bytes(b,dir,'pixels'));assert.notDeepEqual(bytes(a,dir,'asset'),bytes(b,dir,'asset'));
}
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
async function typeName(p,view,value){
 const r=await reach(p,view,INPUT,(await focus(p)).id===APPLY);if(view==='mobile')await p.locator('#'+INPUT).tap();
 await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');if(value)await p.keyboard.insertText(value);
 assert.equal(await p.locator('#'+INPUT).inputValue(),value);return {rect:r,focus:await focus(p)};
}
async function apply(p,view){
 const rect=await reach(p,view,APPLY),n=await p.evaluate(()=>window.__r82Clicks.length);
 if(view==='mobile')await p.locator('#'+APPLY).tap();else await p.keyboard.press('Enter');
 await tick(p);await p.waitForFunction(()=>!dirty&&!busy);const ev=await p.evaluate(n=>window.__r82Clicks.slice(n),n);
 assert.equal(ev.length,1);assert.equal(ev[0].id,APPLY);assert(ev[0].trusted);assert.equal(ev[0].detail===0,view==='desktop');
 const active=await focus(p);if(view==='desktop')focusTarget(active,APPLY);return {rect,activation:view==='mobile'?'touch':'keyboard',event:ev[0],focus:active};
}
function noChange(a,b,dir){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,dir)}
async function deny(p,dir,view,name,node,kind,before,caps){
 const texts={valid:RENAMED,same:SAME,blank:'',space:' \t ',control:'x\n\0y',c1:'x\u0085y',over:LIMIT+'é'};
 const text=texts[kind]??RENAMED;const result=await p.evaluate(({node,kind,text})=>{
  try{return {returned:studio.apply_selected_local_name(kind==='nan'?NaN:node,text),threw:false}}
  catch(e){return {returned:null,threw:true,message:String(e)}}
 },{node,kind,text});assert(result.threw||result.returned===false,result);await tick(p);
 const row=await capture(p,dir,view+'-'+name);assert(!(name in caps));caps[name]=row;noChange(before,row,dir);
 return {name,node,kind,text,result};
}
async function dragDeny(p,dir,view,node,before,caps){
 const d=JSON.parse(bytes(before,dir,'document')),result=await p.evaluate(({d,node,text})=>{
  // A direct native denial during a real existing native pointer transaction;
  // not a synthetic DOM event or a claimed mobile pointer gesture.
  const sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),
   cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{let len=Math.hypot(...a);return a.map(v=>v/len)};
  const cam=d.camera,origin=[-.75,0,0],length=Math.max(.25,Math.min(10,Math.hypot(...sub(cam.eye,origin))*.18)),
   v=[origin[0],length*.65,0],front=unit(sub(cam.target,cam.eye)),right=unit(cross(front,cam.up)),up=cross(right,front),q=sub(v,cam.eye),z=dot(q,front),t=Math.tan(cam.fov_y/2),
   ndc=[dot(q,right)/(z*t*cam.aspect),dot(q,up)/(z*t)];
  studio.set_gizmo_visible(true);let started=false,ended=false,returned=null,threw=false,message=null;
  try{started=studio.gizmo_pointer_down(...ndc);if(started)try{returned=studio.apply_selected_local_name(node,text)}catch(e){threw=true;message=String(e)}}
  finally{if(started)ended=studio.gizmo_pointer_up();studio.set_gizmo_visible(false)}
  return {ndc,started,ended,returned,threw,message};
 },{d,node,text:RENAMED});assert(result.started&&result.ended&&(result.threw||result.returned===false),result);
 assert(result.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1));await tick(p);
 const row=await capture(p,dir,view+'-drag-denied');caps['drag-denied']=row;noChange(before,row,dir);return {name:'drag-denied',node,kind:'drag',text:RENAMED,result};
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
 assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);const b=Buffer.from(f.raw,'base64'),doc=Buffer.from(f.doc,'utf8');assert.equal(b.length,f.w*f.h*4);assert(b.some((x,i)=>x!==b[i%4]));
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
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r82FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r82FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r82FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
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
async function selectBuiltin(p,view){
 await goTab(p,'tab-tree',view);const b=await state(p),index=b.tree.findIndex(n=>n.visible&&n.name);
 assert(index>=0);const node=b.tree[index];assert(Number.isSafeInteger(node.id)&&node.id>=0);
 if(view==='mobile')await p.locator('#tree > [role=treeitem]').nth(index).tap();
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');for(let i=0;i<index;i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,node.id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter')}
 await waitFrame(p,0,b.serial);await tick(p);const a=await state(p);assert.equal(a.nativeName,node.name);assert.equal(a.picked,node.name);assert.deepEqual(a.tree.filter(n=>n.selected).map(n=>n.id),[node.id]);assert.equal(a.hierarchy.find(n=>n.id===node.id).tabIndex,0);
 if(view==='desktop')assert.equal(a.active.nodeId,node.id);return {nodeId:node.id,name:node.name,index,focus:a.active,activation:view==='mobile'?'touch':'keyboard'};
}
async function history(p,view,id){
 await goTab(p,'tab-tree',view);const b=await state(p);
 if(view==='mobile')await p.locator('#'+id).tap();else{await tabTo(p,id);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);await tick(p);const a=await state(p);if(view==='desktop')assert.equal(a.active.id,id);return {id,activation:view==='mobile'?'touch':'keyboard',focus:a.active};
}
async function lane(browser,origin,url,view,w,h,signals,glb,animated,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 const caps={},desired={},denials=[],downloads=[];const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);assert(skip.focusVisible);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin'),want=builtin.state.controls.group;assert(!builtin.state.staticExport&&!builtin.state.nativeName);status(builtin.state,want);
  const builtinSelection=await selectBuiltin(p,view),bs=await put('builtin-selected');assert(!bs.state.staticExport);status(bs.state,want);rawEqual(builtin,bs,dir,{pixels:false});
  if(want)denials.push(await deny(p,dir,view,'builtin-denied',builtinSelection.nodeId,'valid',bs,caps));
  const animatedFile=await load(p,view,animated,ANIMATED),anim=await put('animated');assert(!anim.state.staticExport&&anim.state.clips.length===1);status(anim.state,want);
  const animSelection=await select(p,view,1),animSel=await put('animated-selected');assert(!animSel.state.staticExport);status(animSel.state,want);rawEqual(anim,animSel,dir,{pixels:false});
  if(want)denials.push(await deny(p,dir,view,'animated-denied',animSelection.id,'valid',animSel,caps));
  const file=await load(p,view,glb),local=await put('local'),first=authored(local.state);assert(local.state.staticExport&&!local.state.nativeName&&!local.state.undo&&!local.state.redo&&!local.state.clips.length);status(local.state,want);
  if(want)denials.push(await deny(p,dir,view,'no-target-denied',first.left,'valid',local,caps));
  const leftPick=await select(p,view,1),left=await put('left');assert.equal(leftPick.id,first.left);status(left.state,want,first.left,SAME);
  const rightPick=await select(p,view,2),right=await put('right');assert.equal(rightPick.id,first.right);status(right.state,want,first.right,SAME);rawEqual(left,right,dir,{pixels:false});
  const pick=await select(p,view,1),selectedRow=await put('selected');assert.equal(pick.id,first.left);status(selectedRow.state,want,first.left,SAME);rawEqual(left,selectedRow,dir);
  downloads.push(...await downloadPair(p,dir,view,'before',selectedRow,counter));await goTab(p,'tab-tree',view);
  if(want){
   desired.blankDraft=await typeName(p,view,'');const blank=await put('draft-blank');noChange(selectedRow,blank,dir);status(blank.state,true,first.left,SAME,'');
   desired.blankApply=await apply(p,view);const blankDenied=await put('blank-ui-denied');noChange(selectedRow,blankDenied,dir);assert(/name|enter|blank/i.test(blankDenied.state.controls.status.text));
   await typeName(p,view,'keyboard probe');const n=await p.evaluate(()=>window.__r82NameKeys.length);
   for(const key of ['ArrowLeft','Delete','Control+z','z'])await p.keyboard.press(key);
   desired.keys=await p.evaluate(n=>window.__r82NameKeys.slice(n),n);assert(desired.keys.every(x=>x.trusted));assert.deepEqual(desired.keys.filter(x=>x.key!=='Control').map(x=>x.key),['ArrowLeft','Delete','z','z']);assert(desired.keys.some(x=>x.key==='z'&&x.ctrl));
   const keys=await put('draft-keys');noChange(selectedRow,keys,dir);
   desired.draft=await typeName(p,view,RENAMED);const draft=await put('draft-rename');noChange(selectedRow,draft,dir);status(draft.state,true,first.left,SAME,RENAMED);
   desired.apply=await apply(p,view);const renamed=await put('renamed');status(renamed.state,true,first.left,RENAMED);selected(renamed.state,first.left,RENAMED);assert.deepEqual(authored(renamed.state,RENAMED),first);stable(selectedRow.state,renamed.state,{history:false,name:false});assert(renamed.state.undo&&!renamed.state.redo);nameDelta(selectedRow,renamed,dir,RENAMED);
   downloads.push(...await downloadPair(p,dir,view,'renamed',renamed,counter));
   desired.undo=await history(p,view,'undo-edit');const undone=await put('undone');status(undone.state,true,first.left,SAME);selected(undone.state,first.left,SAME);assert(!undone.state.undo&&undone.state.redo);rawEqual(selectedRow,undone,dir);
   desired.redo=await history(p,view,'redo-edit');const redone=await put('redone');status(redone.state,true,first.left,RENAMED);selected(redone.state,first.left,RENAMED);assert(redone.state.undo&&!redone.state.redo);rawEqual(renamed,redone,dir);
   desired.restore=await history(p,view,'undo-edit');const restored=await put('restore-name');status(restored.state,true,first.left,SAME);selected(restored.state,first.left,SAME);assert(!restored.state.undo&&restored.state.redo);rawEqual(selectedRow,restored,dir);
   desired.sameApply=await apply(p,view);const same=await put('same-ui-denied');noChange(restored,same,dir);assert(!same.state.undo&&same.state.redo);
   for(const [name,node,kind] of [['wrong-id',first.right,'valid'],['unknown-id',Number.MAX_SAFE_INTEGER,'valid'],['negative-id',-1,'valid'],['fractional-id',first.left+.5,'valid'],['nan-id',null,'nan'],['same-name',first.left,'same'],['empty-name',first.left,'blank'],['blank-name',first.left,'space'],['control-name',first.left,'control'],['c1-name',first.left,'c1'],['over-limit',first.left,'over']])denials.push(await deny(p,dir,view,name,node,kind,restored,caps));
   denials.push(await dragDeny(p,dir,view,first.left,restored,caps));
   desired.limitDraft=await typeName(p,view,LIMIT);const limitDraft=await put('draft-limit');noChange(restored,limitDraft,dir);status(limitDraft.state,true,first.left,SAME,LIMIT);
   desired.limitApply=await apply(p,view);const limited=await put('limit-renamed');status(limited.state,true,first.left,LIMIT);selected(limited.state,first.left,LIMIT);assert(limited.state.undo&&!limited.state.redo);nameDelta(selectedRow,limited,dir,LIMIT);
   desired.limitUndo=await history(p,view,'undo-edit');const limitUndo=await put('limit-undo');status(limitUndo.state,true,first.left,SAME);assert(!limitUndo.state.undo&&limitUndo.state.redo);rawEqual(selectedRow,limitUndo,dir);
   desired.reimportDraft=await typeName(p,view,'discard this draft');
  }else{assert.equal(await p.locator('#'+GROUP).count(),0);assert.equal(await p.locator('#'+INPUT).count(),0);assert.equal(await p.locator('#'+APPLY).count(),0)}
  const refile=await load(p,view,glb),fresh=await put('fresh'),second=authored(fresh.state);assert(second.root>first.right);rawEqual(local,fresh,dir);status(fresh.state,want);assert(!fresh.state.undo&&!fresh.state.redo);
  const freshPick=await select(p,view,1),freshSel=await put('fresh-selected');assert.equal(freshPick.id,second.left);rawEqual(selectedRow,freshSel,dir);status(freshSel.state,want,second.left,SAME);
  if(want)denials.push(await deny(p,dir,view,'prior-id-denied',first.left,'valid',freshSel,caps));
  const hide=await history(p,view,'hide-selected'),hidden=await put('hidden');assert(hidden.state.nativeName===''&&hidden.state.undo&&!hidden.state.redo&&hidden.state.staticExport);assert.deepEqual(authored(hidden.state,SAME,true),{root:second.root,left:null,right:second.right});status(hidden.state,want);assert.notDeepEqual(bytes(local,dir,'pixels'),bytes(hidden,dir,'pixels'));
  if(want)denials.push(await deny(p,dir,view,'hidden-denied',second.left,'valid',hidden,caps));
  const undoHide=await history(p,view,'undo-edit'),restored=await put('restored');assert(restored.state.nativeName===''&&!restored.state.undo&&restored.state.redo);assert.deepEqual(authored(restored.state),second);rawEqual(fresh,restored,dir);status(restored.state,want);
  assert.equal(counter.count,want?4:2);return {view,w,h,want,skip,builtinSelection,animatedFile,animSelection,file,refile,leftPick,rightPick,pick,freshPick,hide,undoHide,first,second,caps,desired,denials,downloads,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,inputCount:await p.locator('#'+INPUT).count(),applyCount:await p.locator('#'+APPLY).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET)),animated=REG(path.join(nativeDir,ANIMATED));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,animated,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r82-studio-node-rename-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),nativeAnimated:pair(animated),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
