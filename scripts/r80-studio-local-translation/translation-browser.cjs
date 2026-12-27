// R80 test-only: actual local numeric translation and existing native history controls.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio selected static local GLB numeric translation and atomic native history; no world-space, animation, physics or GPU claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r80_local_translation_tests.rs','scripts/r80-studio-local-translation/translation-browser.cjs','scripts/r80-studio-local-translation/verify-translation.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r80_local_translation_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r80-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{window.__r80FileSelections=[];window.__r80Clicks=[];document.addEventListener('click',e=>{if(e.target.closest('#apply-local-translation'))window.__r80Clicks.push({trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);document.addEventListener('change',e=>{if(e.target.id==='file')window.__r80FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)});p.setDefaultTimeout(90000);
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

const PARENT='R80TranslationParent',CHILD='R80TranslationChild',ASSET='r80-local-translation.glb';
const BEFORE=[.75,.125,0],AFTER=[.375,-.25,0],PARENT_POS=[-.75,0,0];
const GROUP='local-translation-controls',STATUS='local-translation-status',APPLY='apply-local-translation',IDS=['local-position-x','local-position-y','local-position-z'];
async function state(p){
 const a=await p.evaluate(({group,status,apply,ids})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status),button=g(apply);
  const read=typeof studio.selected_local_translation_json==='function'?JSON.parse(studio.selected_local_translation_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  const ctl=x=>x?{count:document.querySelectorAll('#'+x.id).length,tag:x.tagName,type:x.type,value:x.value,disabled:x.disabled,ariaDisabled:x.getAttribute('aria-disabled'),label:x.labels?.[0]?.textContent.trim()??x.getAttribute('aria-label'),describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:rect(x)}:null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,notice:g('notice').textContent,physical:[g('cpu').width,g('cpu').height],
   gizmo:JSON.parse(studio.gizmo_state_json()),
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex})),
   nativeMethods:[typeof studio.selected_local_translation_json==='function',typeof studio.apply_selected_local_translation==='function'],native:read,
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,visible:!!gr?.getClientRects().length,
    status:st?{role:st.getAttribute('role'),text:st.textContent.trim()}:null,fields:ids.map(id=>ctl(g(id))),apply:button?{...ctl(button),text:button.textContent.trim()}:null}};
 },{group:GROUP,status:STATUS,apply:APPLY,ids:IDS});return {...a,active:await focus(p)};
}
function authored(s){
 assert.equal(s.tree.length,2);const [p,c]=s.tree;assert.deepEqual([p.name,p.depth,p.visible,c.name,c.depth,c.visible],[PARENT,0,true,CHILD,1,true]);
 assert(Number.isSafeInteger(p.id)&&Number.isSafeInteger(c.id)&&p.id>0&&c.id>p.id);
 assert.deepEqual(s.hierarchy.map(x=>x.id),[p.id,c.id]);return {parent:p.id,child:c.id};
}
function status(s,want,id=null,position=null){
 const q=s.controls;assert.deepEqual(s.nativeMethods,[want,want]);
 if(!want){assert.equal(q.group,false);assert.equal(s.native,null);assert.deepEqual(q.fields,[null,null,null]);assert.equal(q.apply,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Local translation'&&q.hidden===false);
 assert(q.status&&q.status.role==='status'&&q.status.text&&/local|select|static/i.test(q.status.text));
 assert.equal(q.fields.length,3);q.fields.forEach((f,i)=>{assert(f&&f.count===1&&f.tag==='INPUT'&&f.type==='number'&&f.label===['Local X','Local Y','Local Z'][i]&&f.describedBy?.split(/\s+/).includes(STATUS));assert.equal(f.disabled,id===null)});
 assert(q.apply&&q.apply.count===1&&q.apply.tag==='BUTTON'&&q.apply.type==='button'&&q.apply.text==='Apply local translation'&&q.apply.describedBy?.split(/\s+/).includes(STATUS));assert.equal(q.apply.disabled,false);
 if(id===null){assert.equal(s.native,null);assert.equal(q.apply.ariaDisabled,'true')}
 else{assert.deepEqual(s.native,{nodeId:String(id),translation:position});assert.deepEqual(q.fields.map(f=>Number(f.value)),position);assert(q.fields.every(f=>f.value!==''));assert.equal(q.apply.ariaDisabled,'false')}
}
function stable(a,b,selection=true,history=true){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','gizmo'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(selection)for(const k of ['tree','nativeName','picked'])assert.deepEqual(a[k],b[k],k);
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
function docPair(a,b,dir,position){
 const d=JSON.parse(bytes(a,dir,'document')),e=JSON.parse(bytes(b,dir,'document'));const p=d.nodes.find(x=>x.name===CHILD),q=e.nodes.find(x=>x.name===CHILD);
 assert.deepEqual(p.translation,BEFORE);assert.deepEqual(q.translation,position);q.translation=[...BEFORE];assert.deepEqual(d,e);
}
async function load(p,view,glb){
 const b=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r80FileSelections.length);
 await chooser.setFiles({name:ASSET,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r80FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r80FileSelections[n],n);assert.deepEqual(f,[{name:ASSET,bytes:glb.length}]);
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
 await goTab(p,'tab-tree',view);const b=await state(p),identity=authored(b),id=name===PARENT?identity.parent:identity.child;
 if(view==='mobile')await p.locator('#tree > [role=treeitem]').filter({hasText:name}).tap();
 else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');if(name===CHILD)await p.keyboard.press('ArrowDown');const f=await focus(p);assert.equal(f.nodeId,id);assert(f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter')}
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
function focusTarget(a,id){assert.equal(a.id,id);assert(a.focusVisible&&a.documentHasFocus);assert(a.rect.w>=44&&a.rect.h>=44&&a.rect.x>=-1&&a.rect.y>=-1&&a.rect.x+a.rect.w<=a.viewport[0]+1&&a.rect.y+a.rect.h<=a.viewport[1]+1,a)}
async function reach(p,view,id){
 const q=p.locator('#'+id);
 if(view==='mobile'){await q.scrollIntoViewIfNeeded();const r=await q.boundingBox();assert(r&&r.width>=44&&r.height>=44);return r}
 const f=await focus(p);if(f.id!==id){const order=[...IDS,APPLY],a=order.indexOf(f.id),b=order.indexOf(id);await tabTo(p,id,a>=0&&b>=0&&a>b)}
 const a=await focus(p);focusTarget(a,id);return a.rect;
}
async function typeField(p,view,id,value){
 const r=await reach(p,view,id);if(view==='mobile')await p.locator('#'+id).tap();await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');
 if(value!=='')await p.keyboard.type(value);
 assert.equal(await p.locator('#'+id).inputValue(),value);return r;
}
async function apply(p,view){
 const r=await reach(p,view,APPLY),n=await p.evaluate(()=>window.__r80Clicks.length);
 if(view==='mobile')await p.locator('#'+APPLY).tap();else await p.keyboard.press('Enter');
 await tick(p);
 const events=await p.evaluate(n=>window.__r80Clicks.slice(n),n);assert.equal(events.length,1);assert(events[0].trusted);assert.equal(events[0].detail===0,view==='desktop');return {rect:r,activation:view==='mobile'?'touch':'keyboard',event:events[0]};
}
async function history(p,view,id){
 await goTab(p,'tab-tree',view);const b=await state(p);
 if(view==='mobile')await p.locator('#'+id).tap();else{await tabTo(p,id);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);await tick(p);const a=await state(p);if(view==='desktop')assert.equal(a.active.id,id);return {id,activation:view==='mobile'?'touch':'keyboard',focus:a.active};
}
async function deny(p,dir,view,stem,node,action,before){
 const result=await p.evaluate(({node,action})=>{let v;
  try{const values=action==='nan'?[NaN,0,0]:action==='infinity'?[Infinity,0,0]:action==='overflow'?[1e40,0,0]:action==='unchanged'?[.75,.125,0]:[.375,-.25,0];v=studio.apply_selected_local_translation(node,...values);return {returned:v,threw:false}}
  catch(e){return {returned:null,threw:true,message:String(e)}}
 },{node,action});assert(result.threw||result.returned===false,result);await tick(p);
 const row=await capture(p,dir,view+'-'+stem);stable(before.state,row.state);assert.equal(row.state.serial,before.state.serial);rawEqual(before,row,dir);
 return {name:stem,node,action,result,capture:row};
}
async function lane(browser,origin,url,view,w,h,signals,glb,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals);let downloads=0;p.on('download',()=>downloads++);
 const caps={};const put=async n=>caps[n]=await capture(p,dir,view+'-'+n);
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin');assert(!builtin.state.staticExport&&!builtin.state.nativeName);const want=builtin.state.controls.group;assert.equal(typeof want,'boolean');status(builtin.state,want);
  const builtinSelection=await selectBuiltin(p,view),builtinSelected=await put('builtin-selected');assert(!builtinSelected.state.staticExport&&!builtinSelected.state.undo&&!builtinSelected.state.redo);status(builtinSelected.state,want);rawEqual(builtin,builtinSelected,dir,{pixels:false});
  const builtinDenial=want?await deny(p,dir,view,'builtin-denied',builtinSelection.nodeId,'unsupported',builtinSelected):null;
  if(builtinDenial){caps['builtin-denied']=builtinDenial.capture;status(builtinDenial.capture.state,true)}
  const file=await load(p,view,glb),local=await put('local'),first=authored(local.state);assert(local.state.staticExport&&!local.state.nativeName&&!local.state.undo&&!local.state.redo);status(local.state,want);
  const selection=await select(p,view,CHILD),child=await put('child');assert.equal(selection.id,first.child);status(child.state,want,first.child,BEFORE);
  const parentPick=await select(p,view,PARENT),parent=await put('parent');assert.equal(parentPick.id,first.parent);status(parent.state,want,first.parent,PARENT_POS);rawEqual(child,parent,dir,{pixels:false});
  const again=await select(p,view,CHILD),childAgain=await put('child-again');assert.equal(again.id,first.child);rawEqual(child,childAgain,dir);status(childAgain.state,want,first.child,BEFORE);
  const desired={},denials=[];
  await goTab(p,'tab-inspector',view);
  if(want){
   await reach(p,view,IDS[0]);await typeField(p,view,IDS[0],'');
   const invalid=await put('draft-invalid');stable(childAgain.state,invalid.state);assert.equal(invalid.state.serial,childAgain.state.serial);rawEqual(childAgain,invalid,dir);assert.equal(invalid.state.controls.fields[0].value,'');
   desired.blank=await apply(p,view);const denied=await put('denied-blank');stable(childAgain.state,denied.state);assert.equal(denied.state.serial,childAgain.state.serial);rawEqual(childAgain,denied,dir);assert(/invalid|finite|number|enter/i.test(denied.state.controls.status.text));
   const fieldRects=[];for(const [i,val] of ['0.375','-0.25','0'].entries())fieldRects.push(await typeField(p,view,IDS[i],val));
   desired.fieldRects=fieldRects;const draft=await put('draft-valid');stable(childAgain.state,draft.state);assert.equal(draft.state.serial,childAgain.state.serial);rawEqual(childAgain,draft,dir);assert.deepEqual(draft.state.controls.fields.map(f=>Number(f.value)),AFTER);assert.deepEqual(draft.state.native,{nodeId:String(first.child),translation:BEFORE});
   const before=draft.state.serial;desired.apply=await apply(p,view);await waitFrame(p,10,before);const moved=await put('applied');status(moved.state,true,first.child,AFTER);stable(childAgain.state,moved.state,true,false);assert(moved.state.undo&&!moved.state.redo);assert.notDeepEqual(bytes(childAgain,dir,'pixels'),bytes(moved,dir,'pixels'));assert.notDeepEqual(bytes(childAgain,dir,'asset'),bytes(moved,dir,'asset'));docPair(childAgain,moved,dir,AFTER);
   desired.undo=await history(p,view,'undo-edit');await goTab(p,'tab-inspector',view);const undone=await put('undone');assert(!undone.state.undo&&undone.state.redo);status(undone.state,true,first.child,BEFORE);rawEqual(childAgain,undone,dir);
   desired.redo=await history(p,view,'redo-edit');await goTab(p,'tab-inspector',view);const redone=await put('redone');assert(redone.state.undo&&!redone.state.redo);status(redone.state,true,first.child,AFTER);rawEqual(moved,redone,dir);
   desired.restore=await history(p,view,'undo-edit');await goTab(p,'tab-inspector',view);const restored=await put('restored-translation');assert(!restored.state.undo&&restored.state.redo);status(restored.state,true,first.child,BEFORE);rawEqual(childAgain,restored,dir);
   for(const [name,node,action] of [['stale-other',first.parent,'stale'],['unknown-id',Number.MAX_SAFE_INTEGER,'unknown'],['nan',first.child,'nan'],['infinity',first.child,'infinity'],['overflow',first.child,'overflow'],['unchanged',first.child,'unchanged']])denials.push(await deny(p,dir,view,name,node,action,restored));
  }else{assert.equal(await p.locator('#'+GROUP).count(),0);assert.equal(await p.locator('#'+APPLY).count(),0)}
  const refile=await load(p,view,glb),fresh=await put('fresh'),second=authored(fresh.state);assert(second.parent>first.child&&second.child>second.parent);rawEqual(local,fresh,dir);status(fresh.state,want);
  if(want)denials.push(await deny(p,dir,view,'no-target',first.child,'stale',fresh));
  const freshSelect=await select(p,view,CHILD),freshChild=await put('fresh-child');assert.equal(freshSelect.id,second.child);rawEqual(child,freshChild,dir);status(freshChild.state,want,second.child,BEFORE);
  const hide=await history(p,view,'hide-selected'),hidden=await put('hidden');assert(hidden.state.nativeName===''&&hidden.state.undo&&!hidden.state.redo&&hidden.state.staticExport);assert.deepEqual(hidden.state.tree.map(x=>x.name),[PARENT]);status(hidden.state,want);assert.notDeepEqual(bytes(local,dir,'pixels'),bytes(hidden,dir,'pixels'));
  const undoHide=await history(p,view,'undo-edit'),restored=await put('restored');assert(restored.state.nativeName===''&&!restored.state.undo&&restored.state.redo);assert.deepEqual(authored(restored.state),second);rawEqual(fresh,restored,dir);status(restored.state,want);
  assert.equal(downloads,0);return {view,w,h,want,skip,builtinSelection,builtinDenial,file,refile,selection,parentPick,again,freshSelect,hide,undoHide,first,second,caps,desired,denials,downloads};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,fieldCounts:await Promise.all(IDS.map(id=>p.locator('#'+id).count())),applyCount:await p.locator('#'+APPLY).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r80-studio-local-translation-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
