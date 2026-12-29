// R92 test-only: view-only hierarchy disclosure and trusted structural navigation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual Studio view-only hierarchy branch disclosure and parent-child navigation; preserved authoritative local visibility, selection, Find, history, CPU and complete exports';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r92_hierarchy_disclosure_tests.rs','scripts/r92-studio-hierarchy-disclosure/browser.cjs','scripts/r92-studio-hierarchy-disclosure/verify.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r92_hierarchy_disclosure_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r92-studio-build-origin-v1');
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
  window.__r92FileSelections=[];window.__r92Events=[];
  document.addEventListener('keydown',e=>{const x=e.target.closest('#tree > [role=treeitem]');if(x)window.__r92Events.push({kind:'keydown',nodeId:Number(x.dataset.nodeId),key:e.key,trusted:e.isTrusted})},true);
  document.addEventListener('click',e=>{const b=e.target.closest('button');if(b)window.__r92Events.push({kind:'click',id:b.id,nodeId:b.dataset.nodeId===undefined?null:Number(b.dataset.nodeId),trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r92FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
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

const NAMES=["R92Root","R92BranchA","R92Valve","R92Deep00","R92Deep01","R92Deep02","R92Deep03","R92Deep04","R92Deep05","R92Deep06","R92Deep07","R92Deep08","R92Deep09","R92Deep10","R92Deep11","R92Deep12","R92Deep13","R92Deep14","R92Deep15","R92Deep16","R92Deep17","R92Needle","R92Side","R92BranchB","R92Needle","R92Peer"];
const PARENTS=[null,0,1,1,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,1,0,23,null],DEPTH=[0,1,2,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,2,1,2,0];
const ASSET='r92-hierarchy-disclosure.glb',GROUP='hierarchy-disclosure-controls',TOGGLE='toggle-hierarchy-branch',STATUS='hierarchy-disclosure-status',INPUT='hierarchy-find',FINDSTATUS='hierarchy-find-status',PREV='hierarchy-find-prev',NEXT='hierarchy-find-next';
const COMMON=['builtin','local','root-focus','left-root','right-root','right-child','left-child','find-none','find-query','find-first','find-next','find-wrap','selected-deep','cleared','branch-selected','visibility-hidden','visibility-restored','deleted','restored','fresh'];
const DESIRED=['branch-open','leaf-focus','parent-focus','branch-collapsed','deep-parent','deep-child','fold-selected','unfold-selected','two-folds'];
async function state(p){
 const a=await p.evaluate(({group,toggle,status,input,fs,prev,next})=>{
  const g=id=>document.getElementById(id),gr=g(group),b=g(toggle),st=g(status);
  const ctl=x=>{if(!x)return null;const r=x.getBoundingClientRect();return {id:x.id,tag:x.tagName,type:x.type,value:x.value,text:x.textContent.trim(),disabled:x.disabled,tabIndex:x.tabIndex,ariaDisabled:x.getAttribute('aria-disabled'),ariaExpanded:x.getAttribute('aria-expanded'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:{x:r.x,y:r.y,w:r.width,h:r.height}}};
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,scope:g('mat-override-scope').textContent,
   undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),clips:JSON.parse(studio.clips_json()),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value},
   parentMethod:typeof studio.scene_tree_parents_json==='function',parents:typeof studio.scene_tree_parents_json==='function'?JSON.parse(studio.scene_tree_parents_json()):null,
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,level:x.getAttribute('aria-level'),expanded:x.getAttribute('aria-expanded'),hidden:x.hidden,visible:x.getClientRects().length>0,label:x.lastElementChild.textContent})),
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,status:st?{role:st.getAttribute('role'),text:st.textContent.trim(),live:st.getAttribute('aria-live')}:null,toggle:ctl(b)},
   find:{query:g(input).value,status:g(fs).textContent.trim(),prevDisabled:g(prev).disabled,nextDisabled:g(next).disabled}};
 },{group:GROUP,toggle:TOGGLE,status:STATUS,input:INPUT,fs:FINDSTATUS,prev:PREV,next:NEXT});return {...a,active:await focus(p)};
}
function authored(s,known=null,{hiddenBranch=false,deleted=false,folds=[],focusId=null,selectedId=null,want=false}={}){
 const indexes=Array.from({length:26},(_,i)=>i).filter(i=>!deleted||i!==23&&i!==24),ids=s.tree.map(n=>n.id);
 assert(ids.every((id,i)=>Number.isSafeInteger(id)&&id>0&&(!i||id>ids[i-1])));assert.equal(ids.length,indexes.length);
 const full=known||ids;assert.equal(full.length,26);assert.deepEqual(ids,indexes.map(i=>full[i]));
 assert.deepEqual(s.tree,indexes.map(i=>({id:full[i],name:NAMES[i],depth:Math.min(DEPTH[i],17),visible:!(hiddenBranch&&i===23),selected:full[i]===selectedId})));
 assert.equal(s.parentMethod,want);assert.equal(s.controls.group,want);
 if(want)assert.deepEqual(s.parents,indexes.map(i=>({nodeId:String(full[i]),parentId:PARENTS[i]===null?null:String(full[PARENTS[i]])})));else assert.equal(s.parents,null);
 const set=new Set(folds);
 const vis=i=>{for(let p=PARENTS[i];p!==null;p=PARENTS[p])if(set.has(p))return false;return true};
 const rows=s.hierarchy;assert.deepEqual(rows.map(x=>x.id),ids);
 for(let k=0;k<rows.length;k++){
  const i=indexes[k],r=rows[k],branch=indexes.some(j=>PARENTS[j]===i),visible=!want||vis(i);
  assert.equal(r.selected,String(full[i]===selectedId));assert.equal(r.level,String((want?DEPTH[i]:Math.min(DEPTH[i],17))+1));
  assert.equal(r.expanded,want&&branch?String(!set.has(i)):null);assert.equal(r.hidden,!visible);assert.equal(r.visible,visible);assert.equal(r.label,NAMES[i]+(hiddenBranch&&i===23?' (culled)':''));
  assert([-1,0].includes(r.tabIndex));if(!visible)assert.equal(r.tabIndex,-1);
 }
 const stops=rows.filter(x=>x.tabIndex===0);assert.equal(stops.length,1);assert(stops[0].visible);
 if(focusId!==null){assert.equal(stops[0].id,focusId);assert.equal(s.active.nodeId,focusId);assert(s.active.documentHasFocus)}
 const c=s.controls;const si=indexes.find(i=>full[i]===selectedId),selectedBranch=si!==undefined&&indexes.some(j=>PARENTS[j]===si);
 if(want){
  assert(c.role==='group'&&c.label==='Hierarchy disclosure'&&c.status?.role==='status'&&c.status.live==='polite'&&c.status.text);
  assert(c.toggle?.tag==='BUTTON'&&c.toggle.type==='button'&&c.toggle.describedBy?.split(/\s+/).includes(STATUS));
  if(selectedBranch){assert(!c.hidden&&!c.toggle.disabled&&c.toggle.ariaDisabled==='false'&&c.toggle.tabIndex===0);assert.equal(c.toggle.ariaExpanded,String(!set.has(si)));assert.equal(c.toggle.text,set.has(si)?'Expand selected branch':'Collapse selected branch')}
  else{assert(c.toggle.ariaDisabled==='true'&&(c.toggle.disabled||c.toggle.tabIndex===-1))}
 }else{assert(c.toggle===null&&c.status===null)}
 return full;
}
function stable(a,b,{selection=true,history=true}={}){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['gizmo','tree','nativeName','picked','scope','parents','parentMethod'])assert.deepEqual(a[k],b[k],k);
}
function noChange(a,b,dir){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,dir)}
function selected(s,id,name){assert.deepEqual(s.tree.filter(n=>n.selected).map(n=>n.id),[id]);assert.equal(s.nativeName,name);assert.equal(s.picked,name)}
async function eventMark(p){return p.evaluate(()=>window.__r92Events.length)}
async function clickEvent(p,n,id,node=null){const q=await p.evaluate(n=>window.__r92Events.slice(n),n);const x=q.filter(e=>e.kind==='click'&&(node===null?e.id===id:e.nodeId===node));assert.equal(x.length,1);assert(x[0].trusted);return x[0]}
async function key(p,k){const active=await focus(p),n=await eventMark(p);assert(active.nodeId!==null);await p.keyboard.press(k);await tick(p);const q=await p.evaluate(n=>window.__r92Events.slice(n),n),x=q.filter(e=>e.kind==='keydown'&&e.key===k);assert.equal(x.length,1);assert(x[0].trusted&&x[0].nodeId===active.nodeId);return {event:x[0],from:active.nodeId,to:(await focus(p)).nodeId}}
async function focusTree(p,view){await goTab(p,'tab-tree',view);await tabTo(p,'clear-pick');await p.keyboard.press('Tab');assert((await focus(p)).nodeId!==null)}
async function select(p,view,index){
 await goTab(p,'tab-tree',view);const before=await state(p),node=before.tree[index];assert(node&&Number.isSafeInteger(node.id)&&node.id>=0);
 let n;
 if(view==='mobile'){const q=p.locator('#tree > [data-node-id="'+node.id+'"]');await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);n=await eventMark(p);await q.tap()}
 else{await focusTree(p,view);await p.keyboard.press('Home');const vis=before.hierarchy.filter(x=>x.visible);const j=vis.findIndex(x=>x.id===node.id);assert(j>=0);for(let i=0;i<j;i++)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,node.id);assert(f.focusVisible&&f.documentHasFocus);n=await eventMark(p);await p.keyboard.press('Enter')}
 await waitFrame(p,before.scene,before.serial);await tick(p);const s=await state(p);selected(s,node.id,node.name);const event=await clickEvent(p,n,'',node.id);assert.equal(event.detail===0,view==='desktop');return {index,id:node.id,name:node.name,event,activation:view==='mobile'?'touch':'keyboard'};
}
function findState(s,query,count){assert.equal(s.find.query,query);assert(new RegExp('(?:^|\\D)'+count+' match'+(count===1?'':'es')+'(?:$|\\W)','i').test(s.find.status));assert.equal(s.find.prevDisabled,count===0);assert.equal(s.find.nextDisabled,count===0)}
function focusTarget(a,id,view,want){assert.equal(a.id,id);assert(a.focusVisible&&a.documentHasFocus);const minHeight=view==='desktop'&&want===false&&id==='clear-pick'?34:44;assert(a.rect.w>=44&&a.rect.h>=minHeight&&a.rect.x>=-1&&a.rect.y>=-1&&a.rect.x+a.rect.w<=a.viewport[0]+1&&a.rect.y+a.rect.h<=a.viewport[1]+1,a)}
async function reach(p,view,id,reverse=false,want=true){
 const q=p.locator('#'+id);if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);const screen=p.viewportSize();assert(r.x+r.width/2>=0&&r.x+r.width/2<=screen.width&&r.y+r.height/2>=0&&r.y+r.height/2<=screen.height);return r}
 const f=await focus(p);if(f.id!==id)await tabTo(p,id,reverse);const a=await focus(p);focusTarget(a,id,view,want);return {x:a.rect.x,y:a.rect.y,width:a.rect.w,height:a.rect.h};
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
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r92FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r92FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r92FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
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
 const active=await focus(p),rect=await reach(p,view,id,active.nodeId!==null),n=await eventMark(p);
 if(view==='mobile')await p.locator('#'+id).tap();else await p.keyboard.press('Enter');
 await tick(p);const event=await clickEvent(p,n,id);assert.equal(event.detail===0,view==='desktop');const f=await focus(p);assert.equal(f.nodeId,expect);assert(f.documentHasFocus);if(view==='desktop')assert(f.focusVisible);
 const s=await state(p);assert.deepEqual(s.hierarchy.filter(x=>x.tabIndex===0).map(x=>x.id),[expect]);return {id,rect,event,focus:f,expected:expect};
}
async function activate(p,view,id,serial){
 const n=await eventMark(p);assert.equal((await focus(p)).nodeId,id);
 if(view==='mobile')await p.locator('#tree > [data-node-id="'+id+'"]').tap();else await p.keyboard.press('Enter');
 await waitFrame(p,10,serial);await tick(p);const event=await clickEvent(p,n,'',id);assert.equal(event.detail===0,view==='desktop');return {event,id,activation:view==='mobile'?'touch':'keyboard'};
}
async function action(p,view,id,mutates=true){
 await goTab(p,'tab-tree',view);const before=await state(p);const rect=await reach(p,view,id,false,before.parentMethod),n=await eventMark(p);
 if(view==='mobile'){const hit=await p.evaluate(({id,x,y})=>document.elementFromPoint(x,y)?.closest('button')?.id===id,{id,x:rect.x+rect.width/2,y:rect.y+rect.height/2});assert(hit);await p.locator('#'+id).tap()}else await p.keyboard.press('Enter');
 if(mutates)await waitFrame(p,10,before.serial);await tick(p);const event=await clickEvent(p,n,id);assert.equal(event.detail===0,view==='desktop');return {id,rect,event,activation:view==='mobile'?'touch':'keyboard'};
}
async function legacyTab(p,view){
 await goTab(p,'tab-tree',view);await tabTo(p,'clear-pick');await p.keyboard.press('Tab');const row=await focus(p);assert(row.nodeId!==null&&row.focusVisible);
 await p.keyboard.press('Tab');const next=await focus(p);assert.equal(next.tag,'SUMMARY');await p.keyboard.press('Shift+Tab');const ret=await focus(p);assert.equal(ret.nodeId,row.nodeId);
 await p.keyboard.press('Shift+Tab');const clear=await focus(p);assert.equal(clear.id,'clear-pick');return {row,next,ret,clear};
}
async function lane(browser,origin,url,view,w,h,signals,glb,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 const caps={},actions={},downloads=[],files=[];const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);assert(skip.focusVisible);await p.keyboard.press('Enter');
  await goTab(p,'tab-tree',view);const builtin=await put('builtin'),want=builtin.state.parentMethod;assert.equal(builtin.state.controls.group,want);assert(!builtin.state.staticExport);
  files.push(await load(p,view,glb));await goTab(p,'tab-tree',view);const local=await put('local'),ids=authored(local.state,null,{want});assert(!local.state.nativeName&&!local.state.undo&&!local.state.redo&&local.state.staticExport);
  actions.legacy=await legacyTab(p,view);await focusTree(p,view);await p.keyboard.press('Home');
  const rf=await put('root-focus');authored(rf.state,ids,{want,focusId:ids[0]});noChange(local,rf,dir);
  actions.leftRoot=await key(p,'ArrowLeft');const lr=await put('left-root');authored(lr.state,ids,{want,folds:want?[0]:[],focusId:ids[0]});noChange(local,lr,dir);
  actions.rightRoot=await key(p,'ArrowRight');const rr=await put('right-root');authored(rr.state,ids,{want,focusId:ids[0]});noChange(local,rr,dir);
  actions.rightChild=await key(p,'ArrowRight');const rc=await put('right-child');authored(rc.state,ids,{want,focusId:ids[want?1:0]});noChange(local,rc,dir);
  actions.leftChild=await key(p,'ArrowLeft');const lc=await put('left-child');authored(lc.state,ids,{want,focusId:ids[want?1:0],folds:want?[1]:[]});noChange(local,lc,dir);
  if(want){
   actions.branchOpen=await key(p,'ArrowRight');const bo=await put('branch-open');authored(bo.state,ids,{want,focusId:ids[1]});noChange(local,bo,dir);
   actions.leafFocus=await key(p,'ArrowRight');const lf=await put('leaf-focus');authored(lf.state,ids,{want,focusId:ids[2]});noChange(local,lf,dir);
   actions.parentFocus=await key(p,'ArrowLeft');const pf=await put('parent-focus');authored(pf.state,ids,{want,focusId:ids[1]});noChange(local,pf,dir);
   actions.branchCollapse=await key(p,'ArrowLeft');const bc=await put('branch-collapsed');authored(bc.state,ids,{want,focusId:ids[1],folds:[1]});noChange(local,bc,dir);
  }
  actions.none=await typeQuery(p,view,'absent-R92');await p.keyboard.press('Tab');const nc=await focus(p);assert.equal(nc.id,'clear-pick');await p.keyboard.press('Shift+Tab');const ni=await focus(p);assert.equal(ni.id,INPUT);actions.noneTab={clear:nc,input:ni};
  const none=await put('find-none');findState(none.state,'absent-R92',0);authored(none.state,ids,{want,folds:want?[1]:[]});noChange(local,none,dir);
  actions.query=await typeQuery(p,view,'r92nEeDlE');const query=await put('find-query');findState(query.state,'r92nEeDlE',2);authored(query.state,ids,{want,folds:want?[1]:[]});noChange(local,query,dir);
  actions.first=await jump(p,view,NEXT,ids[21]);const first=await put('find-first');findState(first.state,'r92nEeDlE',2);authored(first.state,ids,{want,focusId:ids[21]});noChange(local,first,dir);
  actions.next=await jump(p,view,NEXT,ids[24]);const next=await put('find-next');authored(next.state,ids,{want,focusId:ids[24]});noChange(local,next,dir);
  actions.wrap=await jump(p,view,NEXT,ids[21]);const wrap=await put('find-wrap');authored(wrap.state,ids,{want,focusId:ids[21]});noChange(local,wrap,dir);
  if(want){
   actions.deepParent=await key(p,'ArrowLeft');const dp=await put('deep-parent');authored(dp.state,ids,{want,focusId:ids[20]});noChange(local,dp,dir);
   actions.deepChild=await key(p,'ArrowRight');const dc=await put('deep-child');authored(dc.state,ids,{want,focusId:ids[21]});noChange(local,dc,dir);
  }
  actions.activate=await activate(p,view,ids[21],wrap.state.serial);const deep=await put('selected-deep');selected(deep.state,ids[21],NAMES[21]);authored(deep.state,ids,{want,selectedId:ids[21]});rawEqual(local,deep,dir,{pixels:false});
  actions.clear=await action(p,view,'clear-pick');const clear=await put('cleared');authored(clear.state,ids,{want});rawEqual(local,clear,dir);assert(!clear.state.undo&&!clear.state.redo);
  actions.branch=await select(p,view,23);const branch=await put('branch-selected');authored(branch.state,ids,{want,selectedId:ids[23]});rawEqual(local,branch,dir,{pixels:false});downloads.push(...await downloadPair(p,dir,view,'before',branch,counter));
  if(want){
   actions.fold=await action(p,view,TOGGLE,false);const fold=await put('fold-selected');authored(fold.state,ids,{want,selectedId:ids[23],folds:[23]});noChange(branch,fold,dir);
   actions.unfold=await action(p,view,TOGGLE,false);const un=await put('unfold-selected');authored(un.state,ids,{want,selectedId:ids[23]});noChange(branch,un,dir);
   actions.foldAgain=await action(p,view,TOGGLE,false);await focusTree(p,view);await p.keyboard.press('Home');actions.focusA=await key(p,'ArrowRight');actions.foldA=await key(p,'ArrowLeft');
   const two=await put('two-folds');authored(two.state,ids,{want,selectedId:ids[23],focusId:ids[1],folds:[1,23]});noChange(branch,two,dir);
  }
  actions.hide=await action(p,view,'toggle-local-visibility');const vh=await put('visibility-hidden');authored(vh.state,ids,{want,selectedId:ids[23],hiddenBranch:true,folds:want?[1,23]:[]});assert(vh.state.undo&&!vh.state.redo);assert.notDeepEqual(bytes(vh,dir,'asset'),bytes(branch,dir,'asset'));
  actions.visibilityUndo=await action(p,view,'undo-edit');const vr=await put('visibility-restored');authored(vr.state,ids,{want,selectedId:ids[23],folds:want?[1,23]:[]});rawEqual(branch,vr,dir);assert(!vr.state.undo&&vr.state.redo);
  actions.delete=await action(p,view,'hide-selected');const del=await put('deleted');authored(del.state,ids,{want,deleted:true,folds:want?[1]:[]});assert(del.state.undo&&!del.state.redo);assert.notDeepEqual(bytes(del,dir,'document'),bytes(local,dir,'document'));assert.notDeepEqual(bytes(del,dir,'asset'),bytes(local,dir,'asset'));
  actions.undo=await action(p,view,'undo-edit');const restored=await put('restored');authored(restored.state,ids,{want,folds:want?[1]:[]});rawEqual(local,restored,dir);assert(!restored.state.undo&&restored.state.redo);
  files.push(await load(p,view,glb));await goTab(p,'tab-tree',view);const fresh=await put('fresh'),freshIds=authored(fresh.state,null,{want});assert(freshIds[0]>ids[25]&&!fresh.state.undo&&!fresh.state.redo);findState(fresh.state,'',0);rawEqual(local,fresh,dir);
  assert.equal(counter.count,2);assert.deepEqual(Object.keys(caps).sort(),[...COMMON,...(want?DESIRED:[])].sort());
  return {view,w,h,want,skip,files,ids,freshIds,caps,actions,downloads,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,toggleCount:await p.locator('#'+TOGGLE).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET));
 assert.deepEqual(pair(glb),{"bytes":2228,"sha256":"e72aa56cefd3f583f23260d4c340bb72d0fb7f991f018f5af7fae8216388918d"});
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r92-studio-hierarchy-disclosure-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
