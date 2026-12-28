// R84 test-only: native hierarchy search moves focus without selecting; ordinary hierarchy, history and exports remain exact.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual Studio accessible hierarchy find/jump; native selection only on existing activation, full scene and pixel preservation';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r84_hierarchy_find_tests.rs','scripts/r84-studio-hierarchy-find/find-browser.cjs','scripts/r84-studio-hierarchy-find/verify-find.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r84_hierarchy_find_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r84-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{window.__r84FileSelections=[];window.__r84FindEvents=[];window.__r84Keys=[];document.addEventListener('keydown',e=>{if(e.target.id==='hierarchy-find')window.__r84Keys.push({key:e.key,ctrl:e.ctrlKey,trusted:e.isTrusted})},true);document.addEventListener('click',e=>{const x=e.target.closest('#hierarchy-find-prev,#hierarchy-find-next');if(x)window.__r84FindEvents.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);document.addEventListener('change',e=>{if(e.target.id==='file')window.__r84FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)});p.setDefaultTimeout(90000);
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

const NAMES=['R84Left','R84Valve','R84ValveExtra','R84Right','R84Valve','R84 <mesh> "Ω"','R84Other'];
const ASSET='r84-hierarchy.glb',GROUP='hierarchy-find-controls',INPUT='hierarchy-find',STATUS='hierarchy-find-status',PREV='hierarchy-find-prev',NEXT='hierarchy-find-next';
async function state(p){
 const a=await p.evaluate(({group,input,status,prev,next})=>{
  const g=id=>document.getElementById(id),gr=g(group),field=g(input),st=g(status),pb=g(prev),nb=g(next);
  const ctl=x=>{if(!x)return null;const r=x.getBoundingClientRect();return {id:x.id,tag:x.tagName,type:x.type,value:x.value,text:x.textContent.trim(),disabled:x.disabled,tabIndex:x.tabIndex,ariaDisabled:x.getAttribute('aria-disabled'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:{x:r.x,y:r.y,w:r.width,h:r.height}}};
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,scope:g('mat-override-scope').textContent,
   undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),clips:JSON.parse(studio.clips_json()),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,level:x.getAttribute('aria-level'),label:x.lastElementChild.textContent,labelChildren:x.lastElementChild.childElementCount})),
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,visible:!!gr?.getClientRects().length,
    input:ctl(field),inputLabels:field?[...field.labels].map(x=>x.textContent.trim()):null,status:st?{role:st.getAttribute('role'),text:st.textContent.trim(),live:st.getAttribute('aria-live')}:null,prev:ctl(pb),next:ctl(nb)}};
 },{group:GROUP,input:INPUT,status:STATUS,prev:PREV,next:NEXT});return {...a,active:await focus(p)};
}
function authored(s,hidden=false){
 const indices=hidden?[0,1,2,3,5,6]:[0,1,2,3,4,5,6],names=indices.map(i=>NAMES[i]),depths=indices.map(i=>[0,1,1,0,1,1,1][i]);
 assert.deepEqual(s.tree.map(n=>n.name),names);assert.deepEqual(s.tree.map(n=>n.depth),depths);assert(s.tree.every(n=>n.visible));
 const ids=s.tree.map(n=>n.id);assert(ids.every((x,i)=>Number.isSafeInteger(x)&&x>0&&(!i||x>ids[i-1])));
 assert.deepEqual(s.hierarchy.map(n=>n.id),ids);assert.deepEqual(s.hierarchy.map(n=>n.label),names);assert.deepEqual(s.hierarchy.map(n=>n.level),depths.map(x=>String(x+1)));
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
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r84FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r84FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r84FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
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
 const n=await p.evaluate(()=>window.__r84FindEvents.length);
 if(view==='mobile')await p.locator('#'+id).tap();else await p.keyboard.press('Enter');
 await tick(p);const ev=await p.evaluate(n=>window.__r84FindEvents.slice(n),n);assert.equal(ev.length,1);assert(ev[0].trusted&&ev[0].id===id);assert.equal(ev[0].detail===0,view==='desktop');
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
async function lane(browser,origin,url,view,w,h,signals,glb,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 const caps={},actions={},downloads=[];const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);assert(skip.focusVisible);await p.keyboard.press('Enter');
  await goTab(p,'tab-tree',view);const builtin=await put('builtin'),want=builtin.state.controls.group;controls(builtin.state,want);assert(!builtin.state.staticExport);
  const file=await load(p,view,glb);await goTab(p,'tab-tree',view);const local=await put('local'),first=authored(local.state);assert(local.state.staticExport&&!local.state.nativeName&&!local.state.undo&&!local.state.redo);controls(local.state,want);
  const legacyTab=await checkLegacyTab(p,view);
  const leftPick=await select(p,view,1),left=await put('left');assert.equal(leftPick.id,first[1]);
  const rightPick=await select(p,view,4),right=await put('right');assert.equal(rightPick.id,first[4]);rawEqual(left,right,dir,{pixels:false});
  const pick=await select(p,view,1),before=await put('selected');assert.equal(pick.id,first[1]);rawEqual(left,before,dir);
  downloads.push(...await downloadPair(p,dir,view,'before',before,counter));
  if(want){
   actions.query=await typeQuery(p,view,'r84vAlVe');const typed=await put('query');controls(typed.state,true,'r84vAlVe',3);noChange(before,typed,dir);assert.equal(typed.state.active.id,INPUT);
   for(const [key,ctl,id] of [['next-first',NEXT,first[1]],['next-extra',NEXT,first[2]],['next-second',NEXT,first[4]],['next-wrap',NEXT,first[1]],['prev-wrap',PREV,first[4]]]){
    actions[key]=await jump(p,view,ctl,id);const row=await put(key);controls(row.state,true,'r84vAlVe',3);noChange(before,row,dir);
   }
   actions.activate={id:first[4],activation:view==='desktop'?'keyboard':'touch',before:await focus(p)};
   await activateFocused(p,view,first[4]);const activate=await put('activate-second');selected(activate.state,first[4],NAMES[4]);rawEqual(right,activate,dir);controls(activate.state,true,'r84vAlVe',3);
   actions.special=await typeQuery(p,view,'<mesh>');const special=await put('literal-query');controls(special.state,true,'<mesh>',1);noChange(activate,special,dir);
   actions.literal=await jump(p,view,NEXT,first[5]);const literal=await put('literal-jump');noChange(activate,literal,dir);
   actions.none=await typeQuery(p,view,'absent-R84');const none=await put('none');controls(none.state,true,'absent-R84',0);noChange(activate,none,dir);
   await p.keyboard.press('Tab');const forward=await focus(p);assert.equal(forward.id,'clear-pick');await p.keyboard.press('Shift+Tab');const back=await focus(p);assert.equal(back.id,INPUT);actions.noneTab={forward,back};const noneFocus=await put('none-focus');noChange(none,noneFocus,dir);controls(noneFocus.state,true,'absent-R84',0);
   const keysStart=await p.evaluate(()=>window.__r84Keys.length);for(const key of ['ArrowLeft','Delete','Control+z','z'])await p.keyboard.press(key);
   actions.keys=await p.evaluate(n=>window.__r84Keys.slice(n),keysStart);assert(actions.keys.every(x=>x.trusted));assert.deepEqual(actions.keys.filter(x=>x.key!=='Control').map(x=>x.key),['ArrowLeft','Delete','z','z']);assert(actions.keys.some(x=>x.key==='z'&&x.ctrl));
   const keys=await put('query-keys');assert.equal(keys.state.active.id,INPUT);noChange(activate,keys,dir);
   actions.clear=await typeQuery(p,view,'');const cleared=await put('query-clear');controls(cleared.state,true,'',0);noChange(activate,cleared,dir);
   actions.retained=await typeQuery(p,view,'R84Valve');const retained=await put('retained-query');controls(retained.state,true,'R84Valve',3);noChange(activate,retained,dir);
  }else{
   controls(before.state,false);
   const normal=await select(p,view,4);assert.equal(normal.id,first[4]);
  }
  const selectedRight=await put('selected-right');rawEqual(right,selectedRight,dir);
  const hide=await history(p,view,'hide-selected'),hidden=await put('hidden');assert.deepEqual(authored(hidden.state,true),first.filter((_,i)=>i!==4));assert(hidden.state.nativeName===''&&hidden.state.undo&&!hidden.state.redo);assert.notDeepEqual(bytes(local,dir,'pixels'),bytes(hidden,dir,'pixels'));controls(hidden.state,want,want?'R84Valve':'',want?2:0);
  const undo=await history(p,view,'undo-edit'),restored=await put('restored');assert.deepEqual(authored(restored.state),first);assert(restored.state.nativeName===''&&!restored.state.undo&&restored.state.redo);rawEqual(local,restored,dir);controls(restored.state,want,want?'R84Valve':'',want?3:0);
  const refile=await load(p,view,glb);await goTab(p,'tab-tree',view);const fresh=await put('fresh'),second=authored(fresh.state);assert(second[0]>first.at(-1));rawEqual(local,fresh,dir);controls(fresh.state,want);assert(!fresh.state.undo&&!fresh.state.redo);
  const reselect=await select(p,view,4),freshSelected=await put('fresh-selected');assert.equal(reselect.id,second[4]);rawEqual(right,freshSelected,dir);
  downloads.push(...await downloadPair(p,dir,view,'fresh',freshSelected,counter));assert.equal(counter.count,4);
  return {view,w,h,want,skip,file,refile,legacyTab,first,second,leftPick,rightPick,pick,reselect,hide,undo,caps,actions,downloads,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,inputCount:await p.locator('#'+INPUT).count(),prevCount:await p.locator('#'+PREV).count(),nextCount:await p.locator('#'+NEXT).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r84-studio-hierarchy-find-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
