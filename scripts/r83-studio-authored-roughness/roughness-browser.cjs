// R83 test-only: explicit authored roughness and transient override distinction.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual Studio selected unique static local GLB material roughness via explicit Stage history; transient override, full CPU RGBA and material-only exports';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r83_authored_roughness_tests.rs','scripts/r83-studio-authored-roughness/roughness-browser.cjs','scripts/r83-studio-authored-roughness/verify-roughness.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r83_authored_roughness_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r83-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{window.__r83FileSelections=[];window.__r83Clicks=[];window.__r83NameKeys=[];document.addEventListener('keydown',e=>{if(e.target.id==='authored-roughness')window.__r83NameKeys.push({key:e.key,ctrl:e.ctrlKey,trusted:e.isTrusted})},true);document.addEventListener('click',e=>{if(e.target.closest('#apply-authored-roughness'))window.__r83Clicks.push({id:e.target.closest('button').id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);document.addEventListener('change',e=>{if(e.target.id==='file')window.__r83FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)});p.setDefaultTimeout(90000);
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

const ROOT='R83Root',NAMES=[ROOT,'R83Unique','R83SharedA','R83SharedB'],ASSET='r83-roughness.glb',ANIMATED='r83-animated.glb',UNSUPPORTED='r83-unsupported.glb';
const GROUP='authored-roughness-controls',STATUS='authored-roughness-status',INPUT='authored-roughness',APPLY='apply-authored-roughness',FROM=.125,TO=.875;
async function state(p){
 const a=await p.evaluate(({group,status,input,apply})=>{
  const g=id=>document.getElementById(id),gr=g(group),st=g(status),field=g(input),button=g(apply);
  const read=typeof studio.selected_authored_roughness_json==='function'?JSON.parse(studio.selected_authored_roughness_json()):null;
  const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  const ctl=x=>x?{count:document.querySelectorAll('#'+x.id).length,tag:x.tagName,type:x.type,text:x.textContent.trim(),value:x.value,disabled:x.disabled,ariaDisabled:x.getAttribute('aria-disabled'),tabIndex:x.tabIndex,min:x.min??null,max:x.max??null,describedBy:x.getAttribute('aria-describedby'),visible:x.getClientRects().length>0,rect:rect(x)}:null;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,scope:g('mat-override-scope').textContent,
   undo:studio.can_undo(),redo:studio.can_redo(),staticExport:studio.can_export_static_glb(),clips:JSON.parse(studio.clips_json()),
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   tab:document.querySelector('.tabs [aria-selected=true]').id,physical:[g('cpu').width,g('cpu').height],gizmo:JSON.parse(studio.gizmo_state_json()),
   materialOverride:{enabled:g('mat-enable').checked,rough:g('mat-rough').value,metal:g('mat-metal').value,coat:g('mat-coat').value,sheen:g('mat-sheen').value,irid:g('mat-irid').value},
   settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,playLabel:g('play').getAttribute('aria-label')},
   hierarchy:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),tabIndex:x.tabIndex,label:x.lastElementChild.textContent,children:[...x.children].map(y=>y.tagName),labelChildren:x.lastElementChild.childElementCount})),
   nativeMethods:[typeof studio.selected_authored_roughness_json==='function',typeof studio.apply_selected_authored_roughness==='function'],native:read,
   controls:{group:!!gr,role:gr?.getAttribute('role')??null,label:gr?.getAttribute('aria-label')??null,hidden:gr?.hidden??null,visible:!!gr?.getClientRects().length,
    status:st?{role:st.getAttribute('role'),text:st.textContent.trim(),live:st.getAttribute('aria-live')}:null,
    input:ctl(field),inputLabels:field?[...field.labels].map(x=>x.textContent.trim()):null,apply:ctl(button)}};
 },{group:GROUP,status:STATUS,input:INPUT,apply:APPLY});return {...a,active:await focus(p)};
}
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
async function apply(p,view){
 const rect=await reach(p,view,APPLY),n=await p.evaluate(()=>window.__r83Clicks.length);
 if(view==='mobile')await p.locator('#'+APPLY).tap();else await p.keyboard.press('Enter');
 await tick(p);await p.waitForFunction(()=>!dirty&&!busy);const ev=await p.evaluate(n=>window.__r83Clicks.slice(n),n);
 assert.equal(ev.length,1);assert.equal(ev[0].id,APPLY);assert(ev[0].trusted);assert.equal(ev[0].detail===0,view==='desktop');
 const active=await focus(p);if(view==='desktop')focusTarget(active,APPLY);return {rect,activation:view==='mobile'?'touch':'keyboard',event:ev[0],focus:active};
}
function noChange(a,b,dir){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,dir)}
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
 const chooser=await pending;assert(chooser.isMultiple());const n=await p.evaluate(()=>window.__r83FileSelections.length);
 await chooser.setFiles({name,mimeType:'model/gltf-binary',buffer:glb});await p.waitForFunction(n=>window.__r83FileSelections.length===n+1,n);
 const f=await p.evaluate(n=>window.__r83FileSelections[n],n);assert.deepEqual(f,[{name,bytes:glb.length}]);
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
async function dragDeny(p,dir,view,node,before,caps){
 const d=JSON.parse(bytes(before,dir,'document')),result=await p.evaluate(({d,node})=>{
  // A direct native denial during a real existing native pointer transaction;
  // not a synthetic DOM event or a claimed mobile pointer gesture.
  const sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),
   cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{let len=Math.hypot(...a);return a.map(v=>v/len)};
  const cam=d.camera,origin=[-1.25,0,0],length=Math.max(.25,Math.min(10,Math.hypot(...sub(cam.eye,origin))*.18)),
   v=[origin[0],length*.65,0],front=unit(sub(cam.target,cam.eye)),right=unit(cross(front,cam.up)),up=cross(right,front),q=sub(v,cam.eye),z=dot(q,front),t=Math.tan(cam.fov_y/2),
   ndc=[dot(q,right)/(z*t*cam.aspect),dot(q,up)/(z*t)];
  studio.set_gizmo_visible(true);let started=false,ended=false,returned=null,threw=false,message=null;
  try{started=studio.gizmo_pointer_down(...ndc);if(started)try{returned=studio.apply_selected_authored_roughness(node,.125,.875)}catch(e){threw=true;message=String(e)}}
  finally{if(started)ended=studio.gizmo_pointer_up();studio.set_gizmo_visible(false)}
  return {ndc,started,ended,returned,threw,message};
 },{d,node});assert(result.started&&result.ended&&(result.threw||result.returned===false),result);
 assert(result.ndc.every(x=>Number.isFinite(x)&&Math.abs(x)<1));await tick(p);
 const row=await capture(p,dir,view+'-drag-denied');caps['drag-denied']=row;noChange(before,row,dir);return {name:'drag-denied',node,kind:'drag',expected:.125,value:.875,result};
}

function authored(s,hidden=false){
 const names=hidden?NAMES.slice(0,3):NAMES;assert.deepEqual(s.tree.map(n=>n.name),names);assert.deepEqual(s.tree.map(n=>n.depth),[0,...names.slice(1).map(()=>1)]);
 assert(s.tree.every(n=>n.visible));const ids=s.tree.map(n=>n.id);assert(ids.every((x,i)=>Number.isSafeInteger(x)&&x>0&&(!i||x>ids[i-1])));
 assert.deepEqual(s.hierarchy.map(x=>x.id),ids);assert.deepEqual(s.hierarchy.map(x=>x.label),names);assert.equal(s.hierarchy.filter(x=>x.tabIndex===0).length,1);
 return ids;
}
function status(s,want,id=null,value=null,draft=value){
 const q=s.controls;assert.deepEqual(s.nativeMethods,[want,want]);
 if(!want){assert.equal(q.group,false);assert.equal(s.native,null);assert.equal(q.input,null);assert.equal(q.apply,null);return}
 assert(q.group&&q.role==='group'&&q.label==='Authored roughness'&&q.hidden===!s.staticExport);
 assert(q.status&&q.status.role==='status'&&q.status.text);
 assert(q.input&&q.input.count===1&&q.input.tag==='INPUT'&&q.input.type==='number'&&q.input.min==='0'&&q.input.max==='1'&&q.input.describedBy?.split(/\s+/).includes(STATUS));
 assert.deepEqual(q.inputLabels,['Authored roughness']);
 assert(q.apply&&q.apply.count===1&&q.apply.tag==='BUTTON'&&q.apply.type==='button'&&q.apply.text==='Apply roughness'&&q.apply.describedBy?.split(/\s+/).includes(STATUS)&&!q.apply.disabled);
 assert.deepEqual(s.native,id===null?null:{nodeId:String(id),roughness:value});
 assert.equal(q.input.disabled,id===null);assert.equal(q.apply.ariaDisabled,String(id===null));assert.equal(q.apply.tabIndex,id===null?-1:0);
 assert.equal(q.input.value,draft===null?'':String(draft));
}
function stable(a,b,{selection=true,history=true,material=true,native=true}={}){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','backend','engine','staticExport','address','physical','settings','clips'])assert.deepEqual(a[k],b[k],k);
 if(history)for(const k of ['undo','redo'])assert.deepEqual(a[k],b[k],k);
 if(material)assert.deepEqual(a.materialOverride,b.materialOverride);
 if(selection){for(const k of ['gizmo','tree','nativeName','picked','scope','hierarchy'])assert.deepEqual(a[k],b[k],k);if(native)assert.deepEqual(a.native,b.native)}
}
function roughnessDelta(a,b,dir){
 const d=JSON.parse(bytes(a,dir,'document')),e=JSON.parse(bytes(b,dir,'document')),i=d.nodes[1].material,j=d.nodes[2].material;
 assert(i!==j&&d.nodes[3].material===j&&e.nodes[1].material===i&&e.nodes[2].material===e.nodes[3].material&&e.nodes[2].material===j);
 assert.equal(d.materials[i].roughness,FROM);assert.equal(e.materials[i].roughness,TO);
 assert.equal(d.materials[j].roughness,.5);e.materials[i].roughness=FROM;assert.deepEqual(d,e);
 assert.notDeepEqual(bytes(a,dir,'pixels'),bytes(b,dir,'pixels'));assert.notDeepEqual(bytes(a,dir,'asset'),bytes(b,dir,'asset'));
}
async function typeValue(p,view,value){
 const r=await reach(p,view,INPUT,(await focus(p)).id===APPLY);if(view==='mobile')await p.locator('#'+INPUT).tap();
 await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');if(value!=='')await p.keyboard.insertText(String(value));
 assert.equal(await p.locator('#'+INPUT).inputValue(),String(value));return {rect:r,focus:await focus(p)};
}
async function deny(p,dir,view,name,node,expected,value,before,caps,kind='ordinary'){
 const result=await p.evaluate(({node,expected,value,kind})=>{
  try{return {returned:studio.apply_selected_authored_roughness(kind==='nan-id'?NaN:node,kind==='nan-expected'?NaN:expected,kind==='nan-value'?NaN:kind==='infinite-value'?Infinity:value),threw:false}}
  catch(e){return {returned:null,threw:true,message:String(e)}}
 },{node,expected,value,kind});assert(result.threw||result.returned===false,result);await tick(p);
 const row=await capture(p,dir,view+'-'+name);assert(!(name in caps));caps[name]=row;noChange(before,row,dir);
 return {name,node,expected,value,kind,result};
}
async function temporaryOverride(p,view){
 await goTab(p,'tab-inspector',view);let before=await state(p);assert(!before.materialOverride.enabled);
 if(view==='mobile')await p.locator('#mat-enable').tap();else{await tabTo(p,'mat-enable');await p.keyboard.press('Space')}
 await waitFrame(p,10,before.serial);before=await state(p);
 // Use genuine sequential keyboard focus for the range on both routes.
 // A mobile tap may move the slider without giving it keyboard focus.
 await tabTo(p,'mat-rough');const focused=await focus(p);
 assert.equal(focused.id,'mat-rough',JSON.stringify({view,focused}));
 // Native range input, final dirty-drained render, no synthetic dispatch.
 await p.keyboard.press('End');for(let i=0;i<6;i++)await p.keyboard.press('ArrowLeft');
 await waitFrame(p,10,before.serial);const a=await state(p);
 assert(a.materialOverride.enabled&&Number(a.materialOverride.rough)===.88,JSON.stringify({view,focused,active:a.active,materialOverride:a.materialOverride}));return {activation:view==='mobile'?'touch-checkbox+keyboard-range':'keyboard',settings:a.materialOverride};
}
async function resetOverride(p,view){
 const b=await state(p);if(view==='mobile')await p.locator('#mat-reset').tap();else{await tabTo(p,'mat-reset',true);await p.keyboard.press('Enter')}
 await waitFrame(p,10,b.serial);assert(!(await state(p)).materialOverride.enabled);return {activation:view==='mobile'?'touch':'keyboard'};
}
async function lane(browser,origin,url,view,w,h,signals,glb,animated,unsupported,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={count:0};p.on('download',()=>counter.count++);
 const caps={},desired={},denials=[],downloads=[];const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);assert(skip.focusVisible);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const builtin=await put('builtin'),want=builtin.state.controls.group;assert(!builtin.state.staticExport&&!builtin.state.nativeName);status(builtin.state,want);
  const builtinSelection=await selectBuiltin(p,view),bs=await put('builtin-selected');status(bs.state,want);rawEqual(builtin,bs,dir,{pixels:false});
  if(want)denials.push(await deny(p,dir,view,'builtin-denied',builtinSelection.nodeId,FROM,TO,bs,caps));
  const animatedFile=await load(p,view,animated,ANIMATED),anim=await put('animated');assert(!anim.state.staticExport&&anim.state.clips.length===1);status(anim.state,want);
  const animSelection=await select(p,view,1),as=await put('animated-selected');status(as.state,want);rawEqual(anim,as,dir,{pixels:false});
  if(want)denials.push(await deny(p,dir,view,'animated-denied',animSelection.id,FROM,TO,as,caps));
  const unsupportedFile=await load(p,view,unsupported,UNSUPPORTED),us=await put('unsupported');assert(us.state.staticExport);status(us.state,want);authored(us.state);
  const blocked=[];
  for(const [i,label] of [[1,'multi'],[2,'unlit'],[3,'texture']]){
    const x=await select(p,view,i),r=await put(label);status(r.state,want);rawEqual(us,r,dir,{pixels:false});blocked.push(x);
    if(want)denials.push(await deny(p,dir,view,label+'-denied',x.id,i===1?FROM:.5,TO,r,caps));
  }
  const file=await load(p,view,glb),local=await put('local'),first=authored(local.state);assert(local.state.staticExport&&!local.state.nativeName&&!local.state.undo&&!local.state.redo&&!local.state.clips.length);status(local.state,want);
  if(want)denials.push(await deny(p,dir,view,'no-target-denied',first[1],FROM,TO,local,caps));
  const shared=[];
  for(const [i,label] of [[2,'shared-a'],[3,'shared-b']]){
   const x=await select(p,view,i),r=await put(label);status(r.state,want);rawEqual(local,r,dir,{pixels:false});shared.push(x);
   if(want)denials.push(await deny(p,dir,view,label+'-denied',x.id,.5,TO,r,caps));
  }
  const pick=await select(p,view,1),selectedRow=await put('selected');assert.equal(pick.id,first[1]);status(selectedRow.state,want,first[1],FROM);rawEqual(local,selectedRow,dir,{pixels:false});
  downloads.push(...await downloadPair(p,dir,view,'before',selectedRow,counter));await goTab(p,'tab-inspector',view);
  const tempAction=await temporaryOverride(p,view),temp=await put('temporary');status(temp.state,want);stable(selectedRow.state,temp.state,{material:false,native:false});rawEqual(selectedRow,temp,dir,{pixels:false});assert.notDeepEqual(bytes(selectedRow,dir,'pixels'),bytes(temp,dir,'pixels'));assert(!temp.state.undo&&!temp.state.redo);
  if(want)denials.push(await deny(p,dir,view,'temporary-denied',first[1],FROM,TO,temp,caps));
  const resetAction=await resetOverride(p,view),reset=await put('temporary-reset');status(reset.state,want,first[1],FROM);rawEqual(selectedRow,reset,dir);assert(!reset.state.undo&&!reset.state.redo);
  if(want){
   desired.blankDraft=await typeValue(p,view,'');const blank=await put('draft-blank');status(blank.state,true,first[1],FROM,'');noChange(reset,blank,dir);
   desired.blankApply=await apply(p,view);const blankDenied=await put('blank-ui-denied');noChange(reset,blankDenied,dir);
   await typeValue(p,view,FROM);const kn=await p.evaluate(()=>window.__r83NameKeys.length);
   for(const key of ['ArrowLeft','Delete','Control+z','z'])await p.keyboard.press(key);
   desired.keys=await p.evaluate(n=>window.__r83NameKeys.slice(n),kn);
   assert(desired.keys.every(x=>x.trusted)&&desired.keys.some(x=>x.key==='z'&&x.ctrl));assert.deepEqual(desired.keys.filter(x=>x.key!=='Control').map(x=>x.key),['ArrowLeft','Delete','z','z']);
   const keys=await put('draft-keys');noChange(reset,keys,dir);
   desired.draft=await typeValue(p,view,TO);const draft=await put('draft-value');status(draft.state,true,first[1],FROM,TO);noChange(reset,draft,dir);
   desired.apply=await apply(p,view);await waitFrame(p,10,reset.state.serial);const edited=await put('edited');status(edited.state,true,first[1],TO);selected(edited.state,first[1],NAMES[1]);assert.deepEqual(authored(edited.state),first);stable(reset.state,edited.state,{history:false,native:false});assert(edited.state.undo&&!edited.state.redo);roughnessDelta(reset,edited,dir);
   downloads.push(...await downloadPair(p,dir,view,'edited',edited,counter));
   desired.undo=await history(p,view,'undo-edit');const undone=await put('undone');status(undone.state,true,first[1],FROM);assert(!undone.state.undo&&undone.state.redo);rawEqual(reset,undone,dir);
   desired.redo=await history(p,view,'redo-edit');const redone=await put('redone');status(redone.state,true,first[1],TO);assert(redone.state.undo&&!redone.state.redo);rawEqual(edited,redone,dir);
   desired.restore=await history(p,view,'undo-edit');const restored=await put('restore-roughness');status(restored.state,true,first[1],FROM);assert(!restored.state.undo&&restored.state.redo);rawEqual(reset,restored,dir);
   await goTab(p,'tab-inspector',view);desired.sameApply=await apply(p,view);const same=await put('same-ui-denied');noChange(restored,same,dir);
   for(const [name,node,expected,value,kind] of [
    ['wrong-id',first[2],FROM,TO,'ordinary'],['unknown-id',Number.MAX_SAFE_INTEGER,FROM,TO,'ordinary'],['negative-id',-1,FROM,TO,'ordinary'],
    ['fractional-id',first[1]+.5,FROM,TO,'ordinary'],['unsafe-id',2**53,FROM,TO,'ordinary'],['nan-id',null,FROM,TO,'nan-id'],
    ['same-value',first[1],FROM,FROM,'ordinary'],['rounded-noop',first[1],FROM,FROM+2**-30,'ordinary'],['stale-expected',first[1],TO,.5,'ordinary'],
    ['negative-value',first[1],FROM,-.01,'ordinary'],['over-one',first[1],FROM,1.01,'ordinary'],['negative-rounded-zero',first[1],FROM,-(2**-150),'ordinary'],['over-one-rounded',first[1],FROM,1+2**-25,'ordinary'],['nan-expected',first[1],null,TO,'nan-expected'],
    ['nan-value',first[1],FROM,null,'nan-value'],['infinite-value',first[1],FROM,null,'infinite-value']])
      denials.push(await deny(p,dir,view,name,node,expected,value,restored,caps,kind));
   denials.push(await dragDeny(p,dir,view,first[1],restored,caps));
  }else{assert.equal(await p.locator('#'+GROUP).count(),0);assert.equal(await p.locator('#'+INPUT).count(),0);assert.equal(await p.locator('#'+APPLY).count(),0)}
  const refile=await load(p,view,glb),fresh=await put('fresh'),second=authored(fresh.state);assert(second[0]>first[3]);rawEqual(local,fresh,dir);status(fresh.state,want);assert(!fresh.state.undo&&!fresh.state.redo);
  const freshPick=await select(p,view,1),freshSel=await put('fresh-selected');assert.equal(freshPick.id,second[1]);rawEqual(reset,freshSel,dir);status(freshSel.state,want,second[1],FROM);
  if(want)denials.push(await deny(p,dir,view,'prior-id-denied',first[1],FROM,TO,freshSel,caps));
  const beforeHide=await select(p,view,3),hide=await history(p,view,'hide-selected'),hidden=await put('hidden');assert(hidden.state.nativeName===''&&hidden.state.undo&&!hidden.state.redo&&hidden.state.staticExport);assert.deepEqual(authored(hidden.state,true),second.slice(0,3));status(hidden.state,want);
  if(want)denials.push(await deny(p,dir,view,'hidden-denied',second[3],.5,TO,hidden,caps));
  const remaining=await select(p,view,2),rs=await put('remaining-shared');assert.equal(remaining.id,second[2]);status(rs.state,want);rawEqual(hidden,rs,dir,{pixels:false});
  if(want)denials.push(await deny(p,dir,view,'detached-share-denied',second[2],.5,TO,rs,caps));
  const undoHide=await history(p,view,'undo-edit'),restored=await put('restored-shared');assert(!restored.state.undo&&restored.state.redo);assert.deepEqual(authored(restored.state),second);status(restored.state,want);rawEqual(fresh,restored,dir,{pixels:false});
  assert.equal(counter.count,want?4:2);return {view,w,h,want,skip,builtinSelection,animatedFile,animSelection,unsupportedFile,blocked,file,refile,shared,pick,freshPick,beforeHide,hide,remaining,undoHide,first,second,tempAction,resetAction,caps,desired,denials,downloads,downloadCount:counter.count};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});const group=p.locator('#'+GROUP),count=await group.count();assert(count<=1);return {view,w,h,groupCount:count,hidden:count?await group.isHidden():true,inputCount:await p.locator('#'+INPUT).count(),applyCount:await p.locator('#'+APPLY).count(),skipHidden:await p.locator('#'+SKIP).isHidden()}}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),glb=REG(path.join(nativeDir,ASSET)),animated=REG(path.join(nativeDir,ANIMATED)),unsupported=REG(path.join(nativeDir,UNSUPPORTED));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,glb,animated,unsupported,dir));for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);console.log(JSON.stringify({schema:'tria-r83-studio-authored-roughness-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),nativeAsset:pair(glb),nativeAnimated:pair(animated),nativeUnsupported:pair(unsupported),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1}
 finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
