// R102 normalized-v2 hosted CURRENT proof; exact accepted local OLD scenario block.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Legacy asynchronous local scene replacement after later authored edit or captured gesture: actual ownership and non-destructive recovery';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const BASE='scripts/r102-studio-legacy-import-transaction/',FIX='scripts/r96-studio-import-recovery/fixtures.json',HDR_SRC='apps/studio/src/r86_local_ibl_tests.rs';
const PRODUCT=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs'];
const NORMAL=BASE+'normalized-v2/';
const FILES=[...PRODUCT,FIX,HDR_SRC,BASE+'old-baseline.json',BASE+'browser.cjs',BASE+'verify.py',BASE+'README.md',NORMAL+'browser.cjs',NORMAL+'verify.py',NORMAL+'README.md',NORMAL+'source-check.cjs',NORMAL+'prepare-current.py',NORMAL+'run-current.sh'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=PRODUCT.includes(n)?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
 const oldBytes=REG(path.join(T,BASE+'old-baseline.json')),old=JSON.parse(oldBytes);
 assert.equal(sha(oldBytes),'e2da87f6a990bff88d8d1d9d864ca60674697e03e4a60b21f03b2fbe78b4a832');assert.equal(old.schema,'tria-r102-studio-legacy-import-old-baseline-v1');
 assert.deepEqual(pair(REG(path.join(B,FIX))),files[FIX]);assert.deepEqual(old.fixture.source,files[FIX]);
 assert.deepEqual(old.fixture.hdrSource,files[HDR_SRC]);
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
 const ob=REG(op),origin=JSON.parse(ob);
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 const isOld=buildCommit===old.source.commit;
 if(isOld){assert.deepEqual(ob,oldBytes);assert.deepEqual(built,old.studio);assert.notEqual(origin.compileOrigin.runId,runId);assert.deepEqual(Object.fromEntries(PRODUCT.map(n=>[n,files[n]])),old.sourceFiles)}
 else{assert.equal(origin.schema,'tria-r102-studio-legacy-import-current-origin-v2');assert.equal(origin.mode,'fresh_for_observation');assert.equal(origin.normalization,'gizmo-overlay-paired-hidden-full-frame-v2');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob),compileOrigin:origin.compileOrigin,isOld,normalization:'gizmo-overlay-paired-hidden-full-frame-v2'};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{
  window.__r102FileSelections=[];window.__r102Clicks=[];window.__r102Pointers=[];window.__r102Input=[];window.__r102Reads=[];window.__r102Hold=null;window.__r102Resolved=[];
  const nativeRead=File.prototype.arrayBuffer;File.prototype.arrayBuffer=function(...args){const item={name:this.name,bytes:this.size};window.__r102Reads.push(item);const gate=window.__r102Hold;if(gate&&gate.name===this.name&&!gate.started){gate.started=true;return new Promise((resolve,reject)=>{gate.release=()=>{window.__r102Hold=null;nativeRead.apply(this,args).then(b=>{const a=new Uint8Array(b);let raw='';for(let i=0;i<a.length;i+=16384)raw+=String.fromCharCode(...a.subarray(i,i+16384));window.__r102Resolved.push({name:item.name,bytes:a.length,base64:btoa(raw)});resolve(b)},reject)}})}return nativeRead.apply(this,args)};
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r102Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null,activeId:document.activeElement?.id??null})}},true);
  document.addEventListener('input',e=>{if(e.target instanceof HTMLInputElement&&e.target.id)window.__r102Input.push({id:e.target.id,trusted:e.isTrusted,value:e.target.value})},true);
  document.addEventListener('change',e=>{if(['file','textured-gltf-file'].includes(e.target.id))window.__r102FileSelections.push({id:e.target.id,files:[...e.target.files].map(f=>({name:f.name,bytes:f.size}))})},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r102Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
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
async function waitFrame(p,scene,previous=0,pending=false){await p.waitForFunction(({scene,previous,pending})=>typeof studio!=='undefined'&&studio&&mode===scene&&
 document.getElementById('cpu').dataset.renderedScene===String(scene)&&Number(document.getElementById('cpu').dataset.renderSerial)>previous&&
 document.getElementById('backend').textContent==='CPU · Rust/WASM'&&!dirty&&busy===pending,{scene,previous,pending})}

const REGION='local-import-problem',MESSAGE='local-import-problem-message',RETRY='retry-local-import',DISMISS='dismiss-local-import';
const GROUP_IDS=[REGION,MESSAGE,RETRY,DISMISS],LABEL='Last local asset import problem';
const ACCEPT=['.bin','.exr','.glb','.gltf','.hdr','.obj','.otf','.ply','.ttf'];
const LEFT='R75PairRed',RIGHT='R75PairBlue',BIN='R75Geometry.bin',GLB='r75-embedded.glb',EXT='r75-paired.gltf';
const TOPEN='open-textured-gltf',TSCOPE='textured-gltf-import-scope',TFILE='textured-gltf-file';
async function state(p){const a=await p.evaluate(ids=>{
 const g=id=>document.getElementById(id),[group,message,retry,dismiss]=ids.map(g);const tb=g('open-textured-gltf'),ts=g('textured-gltf-import-scope'),tf=g('textured-gltf-file');
 const button=b=>b?{tag:b.tagName,type:b.type,text:b.textContent.trim(),disabled:b.disabled,tabIndex:b.tabIndex,ariaDisabled:b.getAttribute('aria-disabled'),describedBy:b.getAttribute('aria-describedby'),visible:!!b.getClientRects().length}:null;
 return {scene:mode,name:g('name').textContent,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),owner:gizmoDragOwner,captured:gizmoDragOwner!==null&&vp.hasPointerCapture(gizmoDragOwner),iblNative:JSON.parse(studio.local_ibl_state_json()),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),physical:[g('cpu').width,g('cpu').height],
 tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),picked:g('picked').textContent,undo:studio.can_undo(),redo:studio.can_redo(),history:JSON.parse(studio.edit_history_preview_json()),staticExport:studio.can_export_static_glb(),readiness:studio.static_glb_export_readiness(),
 branch:JSON.parse(studio.selected_branch_export_state_json()),translation:JSON.parse(studio.selected_local_translation_json()),restoreNative:JSON.parse(studio.selected_imported_transform_json()),gizmo:JSON.parse(studio.gizmo_state_json()),
 direct:JSON.parse(studio.frame_selection_state_json()),groupFrame:JSON.parse(studio.frame_group_selection_state_json()),address:{path:location.pathname,search:location.search,hash:location.hash,length:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
 settings:{light:g('light').value,elev:g('elev').value,ibl:g('ibl').value,speed:g('speed').value,scrub:g('scrub').value,timeval:g('timeval').textContent},tab:document.querySelector('.tabs [aria-selected=true]').id,
 hierarchy:[...document.querySelectorAll('#tree>[role=treeitem]')].map(x=>({id:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),hidden:x.hidden,expanded:x.getAttribute('aria-expanded'),level:x.getAttribute('aria-level'),tabIndex:x.tabIndex})),
 notice:{text:g('notice').textContent.trim(),hidden:g('notice').hidden,role:g('notice').getAttribute('role')},openDescribedBy:g('open').getAttribute('aria-describedby'),scope:g('local-pair-import-scope').textContent.trim(),
 trio:{counts:['open-textured-gltf','textured-gltf-import-scope','textured-gltf-file'].map(id=>document.querySelectorAll('#'+id).length),method:typeof studio.load_gltf_trio==='function',button:button(tb),scope:ts?{text:ts.textContent.trim(),live:ts.getAttribute('aria-live'),role:ts.getAttribute('role'),visible:!!ts.getClientRects().length}:null,input:tf?{type:tf.type,hidden:tf.hidden,accept:tf.accept.split(',').sort(),multiple:tf.multiple}:null},target:{counts:ids.map(id=>document.querySelectorAll('#'+id).length),group:group?{hidden:group.hidden,visible:!!group.getClientRects().length,role:group.getAttribute('role'),label:group.getAttribute('aria-label'),live:group.getAttribute('aria-live'),liveDescendants:group.querySelectorAll('[aria-live], [role=status], [role=alert]').length}:null,
 message:message?{text:message.textContent.trim(),role:message.getAttribute('role'),live:message.getAttribute('aria-live')}:null,retry:button(retry),dismiss:button(dismiss)}};
 },GROUP_IDS);return {...a,active:await focus(p)}}
function problem(s,want,message=null){assert.equal(s.notice.role,'status');assert.equal(s.openDescribedBy,'local-pair-import-scope');assert.equal(s.scope,'Open one supported local asset, or a .gltf and its single named .bin companion together. Files stay local. URLs, folders and other sidecars are not supported.');const q=s.target;
 if(!want){assert.deepEqual(q,{counts:[0,0,0,0],group:null,message:null,retry:null,dismiss:null});return}
 const visible=message!==null;assert.deepEqual(q.counts,[1,1,1,1]);assert.deepEqual(q.group,{hidden:!visible,visible,role:'region',label:LABEL,live:null,liveDescendants:0});assert.equal(q.message.text,message??'');assert.equal(q.message.role,null);assert.equal(q.message.live,null);
 for(const [b,label]of [[q.retry,'Choose files again'],[q.dismiss,'Dismiss']]){assert(b&&b.tag==='BUTTON'&&b.type==='button'&&b.text===label&&b.disabled===(!visible||s.busy)&&b.tabIndex===(visible&&!s.busy?0:-1)&&b.ariaDisabled===String(!visible||s.busy)&&b.describedBy?.split(/\s+/).includes(MESSAGE)&&b.visible===visible)}
 if(!visible)assert(![RETRY,DISMISS].includes(s.active.id));
}
function stable(a,b,{selection=true}={}){for(const k of ['scene','name','t','yaw','pitch','zoom','playing','busy','dragging','backend','engine','physical','staticExport','address','settings','direct','groupFrame'])assert.deepEqual(a[k],b[k],k);
 for(const k of ['undo','redo','tree','parents','nativeName','picked','branch','translation','restoreNative','gizmo','history','readiness'])if(selection)assert.deepEqual(a[k],b[k],k);
 if(selection)assert.deepEqual(a.hierarchy.map(({tabIndex,...x})=>x),b.hierarchy.map(({tabIndex,...x})=>x));
 assert(!b.busy&&!b.playing&&!b.dragging&&b.backend==='CPU · Rust/WASM')}
async function capture(p,dir,stem){await p.waitForFunction(()=>!dirty);const s=await state(p),f=await p.evaluate(()=>{
 const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data,enc=v=>{let raw='';for(let i=0;i<v.length;i+=16384)raw+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(raw)};
 const branch=JSON.parse(studio.selected_branch_export_state_json()).nodeId;
 return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),raw:enc(b),doc:studio.export_scene_json(),packet:studio.export_scene_json_packet(),tree:JSON.stringify({tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json())}),glb:studio.can_export_static_glb()?enc(studio.export_static_glb()):null,branch:branch===null?null:enc(studio.export_selected_static_branch_glb(Number(branch)))}
 });assert.equal(f.serial,s.serial);assert.equal(f.scene,s.scene);const raw=Buffer.from(f.raw,'base64');assert.equal(raw.length,f.w*f.h*4);assert(raw.some((x,i)=>x!==raw[i%4]));
 const files={};for(const [key,ext,b]of [['pixels','rgba',raw],['document','json',Buffer.from(f.doc)],['packet','packet.json',Buffer.from(f.packet)],['hierarchy','tree.json',Buffer.from(f.tree)],['asset','glb',f.glb===null?null:Buffer.from(f.glb,'base64')],['branch','branch.glb',f.branch===null?null:Buffer.from(f.branch,'base64')]]){if(b===null){files[key]=null;continue}const file=stem+'.'+ext;fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});files[key]={file,...pair(b),...(key==='pixels'?{w:f.w,h:f.h,serial:f.serial}:{})}}
 assert.deepEqual(JSON.parse(f.tree),{tree:s.tree,parents:s.parents});const pack=JSON.parse(f.packet);assert.equal(pack.document,f.doc);assert(Array.isArray(pack.omissions));return {state:s,...files}}
const bytes=(r,d,k)=>r[k]===null?null:REG(path.join(d,r[k].file));
function rawEqual(a,b,d,keys=['pixels','document','packet','hierarchy','asset','branch']){for(const k of keys)assert.deepEqual(bytes(a,d,k),bytes(b,d,k),k)}
function unchanged(a,b,d){stable(a.state,b.state);assert.equal(a.state.serial,b.state.serial);rawEqual(a,b,d)}
function twin(s,glb){assert.equal(s.scene,10);assert.equal(s.staticExport,glb);assert.deepEqual(s.tree.map(({id,...v})=>v),[{name:LEFT,depth:0,visible:true,selected:false},{name:RIGHT,depth:0,visible:true,selected:false}]);const ids=s.tree.map(n=>n.id);assert(ids.every((n,i)=>Number.isSafeInteger(n)&&n>0&&(!i||n>ids[i-1])));assert.deepEqual(s.parents,ids.map(n=>({nodeId:String(n),parentId:null})));assert(!s.nativeName&&!s.undo&&!s.redo&&s.picked==='—'&&s.branch.nodeId===null);return ids}
async function goTab(p,id,view){const current=await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id),ids=['tab-scenes','tab-inspector','tab-tree'];if(view==='mobile'){await p.locator('#'+id).tap();assert.equal((await state(p)).tab,id);return}const from=ids.indexOf(current),to=ids.indexOf(id);assert(from>=0&&to>=0);let f=await focus(p);if(f.id!==current)await tabTo(p,current,f.path.includes('aside')&&f.id!==SKIP);for(let i=from;i!==to;i+=from<to?1:-1)await p.keyboard.press(from<to?'ArrowRight':'ArrowLeft');assert.equal((await focus(p)).id,id);assert.equal((await state(p)).tab,id)}
async function hit(p,id){return p.evaluate(id=>{const b=document.getElementById(id),r=b.getBoundingClientRect(),v={x:r.x,y:r.y,w:r.width,h:r.height};return {rect:v,viewport:[innerWidth,innerHeight],scrollWidth:document.documentElement.scrollWidth,centerHit:document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button')?.id===id}},id)}
async function prepareButton(p,view,id,newControl=false){const q=p.locator('#'+id);await q.scrollIntoViewIfNeeded();
 if(view==='desktop'){const f=await focus(p);if(f.id!==id)await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const a=await focus(p);assert(a.id===id&&a.focusVisible&&a.documentHasFocus&&a.outlineStyle!=='none'&&a.outlineWidth>=2)}
 const geo=await hit(p,id),r=geo.rect;assert(r.w>=44&&r.h>=(newControl||view==='mobile'?44:38)&&r.x>=-1&&r.y>=-1&&r.x+r.w<=geo.viewport[0]+1&&r.y+r.h<=geo.viewport[1]+1&&geo.scrollWidth<=geo.viewport[0]+1&&geo.centerHit);return {...geo,focus:await focus(p)}}
async function press(p,view,id,newControl=false){const geo=await prepareButton(p,view,id,newControl),n=await p.evaluate(()=>window.__r102Clicks.length);if(view==='mobile'){const b=await p.locator('#'+id).evaluate(e=>({aria:e.getAttribute('aria-disabled'),disabled:e.disabled}));if(b.aria==='true'&&!b.disabled&&id==='export-glb')await p.touchscreen.tap(geo.rect.x+geo.rect.w/2,geo.rect.y+geo.rect.h/2);else await p.locator('#'+id).tap()}else await p.keyboard.press('Enter');const es=await p.evaluate(n=>window.__r102Clicks.slice(n),n);assert.equal(es.length,1);assert(es[0].id===id&&es[0].trusted&&((es[0].detail===0)===(view==='desktop')));return {id,activation:view==='desktop'?'keyboard':'touch',event:es[0],...geo}}
function payload(name,b){return {name,mimeType:name.endsWith('.gltf')?'model/gltf+json':name.endsWith('.glb')?'model/gltf-binary':name.endsWith('.png')?'image/png':'application/octet-stream',buffer:b}}
async function choose(p,view,id,files,counter,route='legacy',paths=null){
 const n=counter.choosers,m=await p.evaluate(()=>({selections:window.__r102FileSelections.length,reads:window.__r102Reads.length})),pending=p.waitForEvent('filechooser');const action=await press(p,view,id,id===RETRY||id===TOPEN),fc=await pending;
 const input=await fc.element().evaluate(e=>({id:e.id,accept:e.accept.split(',').sort(),multiple:e.multiple})),expected=route==='trio'?{id:TFILE,accept:['.bin','.gltf','.png'],multiple:true}:{id:'file',accept:ACCEPT,multiple:true};
 assert.deepEqual(input,expected);assert(fc.isMultiple()&&counter.choosers===n+1);const beforeFilesFocus=await focus(p);
 await fc.setFiles(paths??files);const selected=files.map(f=>({name:f.name,bytes:f.bytes??f.buffer.length}));
 if(files.length){await p.waitForFunction(n=>window.__r102FileSelections.length===n+1,m.selections);const selection=await p.evaluate(n=>window.__r102FileSelections[n],m.selections);assert.deepEqual(selection,{id:expected.id,files:selected})}
 else {await tick(p);const after=await p.evaluate(n=>window.__r102FileSelections.slice(n),m.selections);assert(after.every(x=>x.id===expected.id&&x.files.length===0))}
 return {action,input,selected,beforeFilesFocus,chooserDelta:1,readStart:m.reads};
}
async function observedReads(p,a){a.reads=await p.evaluate(n=>window.__r102Reads.slice(n),a.readStart);return a}
async function success(p,view,id,files,counter,prior,name,route='legacy'){
 const a=await choose(p,view,id,files,counter,route);await p.waitForFunction(({prior,name})=>!busy&&mode===10&&document.getElementById('name').textContent===name&&Number(document.getElementById('cpu').dataset.renderSerial)>prior,{prior,name});await waitFrame(p,10,prior);await tick(p);await observedReads(p,a);assert.deepEqual(a.reads.slice().sort((x,y)=>x.name.localeCompare(y.name)),a.selected.slice().sort((x,y)=>x.name.localeCompare(y.name)));return a
}
async function deny(p,view,id,files,counter,message=null,route='legacy',paths=null){
 const a=await choose(p,view,id,files,counter,route,paths);await p.waitForFunction(x=>!busy&&!document.getElementById('notice').hidden&&(x===null?document.getElementById('notice').textContent.startsWith('Could not load asset: '):document.getElementById('notice').textContent===x),message);await tick(p);await observedReads(p,a);return a;
}
async function selectLeft(p,view){await goTab(p,'tab-tree',view);const before=await state(p),id=before.tree[0].id;if(view==='mobile')await p.locator('#tree>[role=treeitem][data-node-id="'+id+'"]').tap();else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');assert.equal((await focus(p)).nodeId,id);await p.keyboard.press('Enter')}await waitFrame(p,10,before.serial);await tick(p);return id}
async function translation(p,view){await goTab(p,'tab-inspector',view);const id='local-position-x',q=p.locator('#'+id);await q.scrollIntoViewIfNeeded();if(view==='mobile')await q.tap();else await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const n=await p.evaluate(()=>window.__r102Input.length),b=await state(p);await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');await p.keyboard.type('-0.25');assert.equal(await q.inputValue(),'-0.25');await tick(p);assert.equal((await state(p)).serial,b.serial);const events=await p.evaluate(n=>window.__r102Input.slice(n),n);assert(events.length&&events.every(x=>x.id===id&&x.trusted)&&events.at(-1).value==='-0.25');const action=await press(p,view,'apply-local-translation',true);await waitFrame(p,10,b.serial);return {id,events,action}}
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
const pointers=(p,n)=>p.evaluate(n=>window.__r102Pointers.slice(n),n);
function typed(es,k,id,t){return es.some(x=>x.type===k&&x.id===id&&x.pointerType===t&&x.trusted===true)}

async function keyboardFocus(p,id){
 const initial=await focus(p),reverse=await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id);
 const route=initial.id===id?{trace:[],active:initial}:await tabTo(p,id,reverse);
 assert(route.active.id===id&&route.active.focusVisible&&route.active.documentHasFocus);return {initial,reverse,...route}
}
function movedOnly(a,b,d){
 const x=document(a,d),y=document(b,d);assert.equal(x.nodes.length,2);assert.equal(y.nodes.length,2);assert.notDeepEqual(y.nodes[0].translation,x.nodes[0].translation);
 const z=JSON.parse(JSON.stringify(y));z.nodes[0].translation=x.nodes[0].translation;assert.deepEqual(z,x);assert.notDeepEqual(bytes(a,d,'asset'),bytes(b,d,'asset'));assert.notDeepEqual(bytes(a,d,'pixels'),bytes(b,d,'pixels'));
}
async function startGesture(p,c,view,dir,prior,put,hold){
 await p.locator('#viewport').scrollIntoViewIfNeeded();const pts=await pointerPoints(p,dir,prior),n=await p.evaluate(()=>window.__r102Pointers.length),cdp=view==='mobile'?await c.newCDPSession(p):null,ptr=cdp?'touch':'mouse';
 if(cdp)await touch(cdp,'touchStart',[pts.start]);else{await p.mouse.move(pts.start.x,pts.start.y);await p.mouse.down()}
 await tick(p);const ds=(await pointers(p,n)).filter(x=>x.type==='pointerdown'&&x.trusted&&x.target==='CANVAS');assert.equal(ds.length,1);const owner=ds[0].id;assert.equal(ds[0].pointerType,ptr);assert(await captured(p,owner)&&(await state(p)).dragging);
 if(cdp)await touch(cdp,'touchMove',[pts.end]);else await p.mouse.move(pts.end.x,pts.end.y);
 await p.waitForFunction(()=>gizmoDragging()&&!dirty&&busy);const held=await put(hold);assert(held.state.dragging&&await captured(p,owner)&&typed(await pointers(p,n),'pointermove',owner,ptr));movedOnly(prior,held,dir);
 return {cdp,owner,ptr,n,pts,down:ds[0],held};
}
async function endGesture(p,g,view,put,name,commit){
 assert(await captured(p,g.owner)&&(await state(p)).dragging);let cancelRoute=null;
 if(commit){if(g.cdp)await touch(g.cdp,'touchEnd',[]);else await p.mouse.up()}
 else if(g.cdp)await touch(g.cdp,'touchCancel',[]);
 else{cancelRoute=await keyboardFocus(p,'viewport');assert(await captured(p,g.owner));await p.keyboard.press('Escape');await tick(p);await p.mouse.up()}
 await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&busy);const row=await put(name);assert(!await captured(p,g.owner));const events=await pointers(p,g.n);
 assert(events.every(x=>x.trusted)&&typed(events,commit?'pointerup':g.cdp?'pointercancel':'pointerup',g.owner,g.ptr));
 if(g.cdp)await g.cdp.detach();
 return {row,proof:{points:g.pts,owner:g.owner,pointerType:g.ptr,down:g.down,events,captureAtStart:true,captureBeforeEnd:true,captureAfter:false,end:commit?'commit':g.cdp?'touchCancel':'Escape',cancelRoute}}
}
const INCOMING='r102-incoming.glb',HDR='r102-ambient.hdr',HDR_MAGIC='r102-ambient-magic.glb';
const STALE='Could not load asset: The scene changed while reading these files. Choose the local asset again.';
const WRONG='Could not load asset: Choose the named .bin companion "R75Geometry.bin", not "wrong.bin".';
const CASES=['pair-redo','single-redo','pair-aba','single-cancelled-gesture'];
const document=(r,d)=>JSON.parse(bytes(r,d,'document'));
function historyState(s,u,r){assert.deepEqual(s.history,{undoCount:u,redoCount:r,nextUndo:u?'transform':null,nextRedo:r?'transform':null});assert.deepEqual([s.undo,s.redo],[u>0,r>0])}
function authored(s,x,y=0){assert.equal(s.name,GLB);assert(s.staticExport&&s.nativeName===LEFT&&s.picked===LEFT&&s.translation.nodeId===String(s.tree[0].id));assert.deepEqual(s.translation.translation,[x,y,0]);assert.deepEqual(s.tree.filter(n=>n.selected).map(n=>n.id),[s.tree[0].id])}
function retainedState(a,b,overlay=null){
 const x=a.state,y=b.state;
 for(const k of ['scene','name','t','yaw','pitch','zoom','playing','dragging','owner','captured','backend','engine','physical','staticExport','address','settings','direct','groupFrame','undo','redo','tree','parents','nativeName','picked','branch','translation','restoreNative','gizmo','history','readiness']){
  if(k==='gizmo'&&overlay!==null){const {visible:av,...ag}=x.gizmo,{visible:bv,...bg}=y.gizmo;assert.deepEqual([av,bv],overlay);assert.deepEqual(ag,bg,k);assert(ag.hasTarget&&bg.hasTarget)}
  else assert.deepEqual(x[k],y[k],k);
 }
 assert.deepEqual(x.hierarchy.map(({tabIndex,...v})=>v),y.hierarchy.map(({tabIndex,...v})=>v));
}
function retained(a,b,d,{environment=false}={}){
 const x=a.state,y=b.state;
 retainedState(a,b);
 if(!environment){assert.deepEqual(x.iblNative,y.iblNative);rawEqual(a,b,d)}
 else {
  const q=document(a,d),z=document(b,d);for(const k of ['environment','sky']){delete q[k];delete z[k]}assert.deepEqual(q,z);
  rawEqual(a,b,d,['hierarchy','asset','branch']);assert(y.serial>x.serial); // Unlit R75 geometry need not change pixels merely because IBL changes.
  assert.deepEqual(y.iblNative,{custom:true,width:4,height:2});
  const omission=JSON.parse(bytes(b,d,'packet')).omissions.filter(o=>o.code==='environment_image');
  assert.deepEqual(omission,[{code:'environment_image',path:'stage',message:'the HDR environment image is not stored'}]);
 }
}
// Two full unmodified frames deliberately differ in UI overlay/hover;
// all five non-raster wires and authoritative scene state still agree.
// The paired hidden-to-hidden observation retains full six-wire equality.
function visualOverlayPair(a,b,d,from,to){
 retainedState(a,b,[from,to]);assert.deepEqual(a.state.iblNative,b.state.iblNative);
 rawEqual(a,b,d,['document','packet','hierarchy','asset','branch']);
 assert.notDeepEqual(bytes(a,d,'pixels'),bytes(b,d,'pixels'),'actual visible gizmo overlay difference');
}
async function heldGate(p,h){
 const q=await p.evaluate(()=>({name:window.__r102Hold?.name,started:window.__r102Hold?.started,releaseReady:typeof window.__r102Hold?.release==='function',resolved:window.__r102Resolved.length,busy}));
 assert.deepEqual(q,{name:h.heldName,started:true,releaseReady:true,resolved:h.resolveStart,busy:true});return q;
}
async function hideHeldOverlay(p,view,h,dir,tag,actions,put,hidden,visible){
 const before=await heldGate(p,h);await goTab(p,'tab-inspector',view);const b=await state(p);
 assert(b.busy&&!b.dragging&&b.gizmo.visible&&b.serial===visible.state.serial);
 actions[tag+'-hide']=await press(p,view,'gizmo-visible',true);
 await waitFrame(p,10,b.serial,true);
 const row=await put(tag+'-intervened'),after=await heldGate(p,h);
 assert(row.state.busy&&!row.state.dragging&&!row.state.gizmo.visible&&row.state.serial>b.serial);
 visualOverlayPair(visible,row,dir,true,false);retained(hidden,row,dir);historyState(row.state,0,1);
 return {row,gate:{before,after}};
}
function fresh(row,reference,prior,dir,name,pairFile){
 const s=row.state,ids=twin(s,!pairFile);assert.equal(s.name,name);historyState(s,0,0);
 assert.deepEqual(document(row,dir).nodes[0].translation,[-.625,0,0]);assert(ids[0]>prior.state.tree.at(-1).id);
 rawEqual(reference,row,dir,['pixels','document','packet','asset']);assert.equal(row.branch,null);problem(s,true);
 assert(s.iblNative.custom===false&&!s.busy&&!s.dragging);return ids
}
async function editHistory(p,view,id,pending){
 await goTab(p,'tab-tree',view);const b=await state(p);assert.equal(b.busy,pending);
 assert.equal(await p.locator('#'+id).getAttribute('aria-disabled'),'false');
 const action=await press(p,view,id,true);await waitFrame(p,10,b.serial,pending);await tick(p);return action
}
async function hold(p,view,files,counter,name){
 assert.equal(await p.evaluate(()=>window.__r102Hold),null);
 const r=await p.evaluate(name=>{window.__r102Hold={name,started:false,release:null};return window.__r102Resolved.length},name);
 const action=await choose(p,view,'open',files,counter);
 await p.waitForFunction(name=>busy&&window.__r102Hold?.name===name&&window.__r102Hold.started&&typeof window.__r102Hold.release==='function',name);
 await tick(p);await observedReads(p,action);
 assert.deepEqual(action.reads,action.selected);
 assert.equal(action.reads.at(-1).name,name);assert.equal(await p.evaluate(()=>window.__r102Resolved.length),r);
 return {action,heldName:name,resolveStart:r,busy:true,actualReadStarted:true}
}
async function release(p,h,wire){
 await p.evaluate(()=>{const gate=window.__r102Hold;gate.release()});
 await p.waitForFunction(r=>!busy&&!dirty&&window.__r102Hold===null&&window.__r102Resolved.length===r+1,h.resolveStart);
 await tick(p);const record=await p.evaluate(r=>window.__r102Resolved[r],h.resolveStart);
 assert.deepEqual({name:record.name,bytes:record.bytes},{name:h.heldName,bytes:wire.length});assert.deepEqual(Buffer.from(record.base64,'base64'),wire);
 await observedReads(p,h.action);assert.deepEqual(h.action.reads,h.action.selected);
 return {name:record.name,...pair(Buffer.from(record.base64,'base64')),base64:record.base64,actualOriginalRead:true}
}
async function lane(browser,origin,url,view,w,h,signals,fixtures,hdr,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={choosers:0,downloads:0},caps={},actions={},cases={};
 p.on('filechooser',()=>counter.choosers++);p.on('download',()=>counter.downloads++);
 const put=async n=>{assert(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 const single=[payload(INCOMING,fixtures[GLB])],paired=[payload(EXT,fixtures[EXT]),payload(BIN,fixtures[BIN])],original=[payload(GLB,fixtures[GLB])];
 async function anchor(tag,gizmo=false){
  const b=await state(p);actions[tag+'-source-load']=await success(p,view,'open',original,counter,b.serial,GLB);
  await selectLeft(p,view);actions[tag+'-translate']=await translation(p,view);const edited=await put(tag+'-edited');authored(edited.state,-.25);historyState(edited.state,1,0);
  actions[tag+'-undo']=await editHistory(p,view,'undo-edit',false);
  if(gizmo){await goTab(p,'tab-inspector',view);const hidden=await put(tag+'-anchor-hidden');authored(hidden.state,-.625);historyState(hidden.state,0,1);assert(!hidden.state.busy&&!hidden.state.gizmo.visible);problem(hidden.state,true);
   actions[tag+'-show']=await press(p,view,'gizmo-visible',true);await waitFrame(p,10,hidden.state.serial)}
  const a=await put(tag+'-anchor');authored(a.state,-.625);historyState(a.state,0,1);assert.equal(a.state.gizmo.visible,gizmo);
  if(gizmo){assert(a.state.serial>caps[tag+'-anchor-hidden'].state.serial);visualOverlayPair(caps[tag+'-anchor-hidden'],a,dir,false,true)}
  assert(!a.state.busy&&!a.state.dragging&&a.state.iblNative.custom===false);problem(a.state,true);return a
 }
 try{
  await p.goto(url,{waitUntil:'load'});await waitFrame(p,0);await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  actions['reference-single']=await success(p,view,'open',single,counter,(await state(p)).serial,INCOMING);const rs=await put('reference-single');twin(rs.state,true);historyState(rs.state,0,0);problem(rs.state,true);
  actions.wrong=await deny(p,view,'open',[paired[0],payload('wrong.bin',fixtures[BIN])],counter,WRONG);const wrong=await put('wrong');unchanged(rs,wrong,dir);problem(wrong.state,true,WRONG);assert.deepEqual(actions.wrong.reads,[{name:EXT,bytes:fixtures[EXT].length}]);
  actions.cancel=await choose(p,view,RETRY,[],counter);await observedReads(p,actions.cancel);assert.deepEqual(actions.cancel.reads,[]);const cancelled=await put('cancel');unchanged(wrong,cancelled,dir);problem(cancelled.state,true,WRONG);
  actions['reference-pair']=await success(p,view,RETRY,paired,counter,cancelled.state.serial,EXT);const rp=await put('reference-pair');twin(rp.state,false);historyState(rp.state,0,0);problem(rp.state,true);rawEqual(rs,rp,dir,['pixels','document']);
  for(const tag of CASES){
   const isPair=tag.startsWith('pair-'),gesture=tag.endsWith('gesture'),aba=tag.endsWith('aba'),a=await anchor(tag,gesture);
   const h=await hold(p,view,isPair?paired:single,counter,isPair?BIN:INCOMING);
   const held=await put(tag+'-held');assert(held.state.busy&&!held.state.dragging&&held.state.serial===a.state.serial);retained(a,held,dir);
   let intervened,gestureProof=null;
   if(gesture){
    const g=await startGesture(p,c,view,dir,held,put,tag+'-drag');assert(g.held.state.busy&&g.held.state.captured);historyState(g.held.state,0,1);
    const end=await endGesture(p,g,view,put,tag+'-cancelled-visible',false);
    assert(end.row.state.busy&&!end.row.state.dragging&&!end.row.state.captured&&end.row.state.serial>g.held.state.serial);
    visualOverlayPair(held,end.row,dir,true,true);historyState(end.row.state,0,1);
    const normalized=await hideHeldOverlay(p,view,h,dir,tag,actions,put,caps[tag+'-anchor-hidden'],end.row);
    intervened=normalized.row;gestureProof={...end.proof,overlayGate:normalized.gate};
   }else{
    actions[tag+'-redo']=await editHistory(p,view,'redo-edit',true);const redone=await put(tag+'-redone');authored(redone.state,-.25);historyState(redone.state,1,0);rawEqual(caps[tag+'-edited'],redone,dir);
    assert.notDeepEqual(bytes(held,dir,'document'),bytes(redone,dir,'document'));assert.notDeepEqual(bytes(held,dir,'pixels'),bytes(redone,dir,'pixels'));
    if(aba){actions[tag+'-undo-aba']=await editHistory(p,view,'undo-edit',true);intervened=await put(tag+'-intervened');authored(intervened.state,-.625);historyState(intervened.state,0,1);retained(held,intervened,dir)}
    else intervened=redone;
   }
   assert(intervened.state.busy&&!intervened.state.dragging);
   const released=await release(p,h,isPair?fixtures[BIN]:fixtures[GLB]);const result=await put(tag+'-result');
   assert(!result.state.busy&&!result.state.dragging&&!result.state.captured);
   const desired=result.state.target.message.text===STALE;
   if(desired){retained(intervened,result,dir);assert.equal(intervened.state.serial,result.state.serial);problem(result.state,true,STALE);assert.equal(result.state.notice.text,STALE);assert(!result.state.notice.hidden);assert.equal(result.state.active.id,intervened.state.active.id)}
   else {fresh(result,isPair?rp:rs,intervened,dir,isPair?EXT:INCOMING,isPair);assert(result.state.serial>intervened.state.serial);assert(!result.state.notice.text.startsWith('Could not load asset:'))}
   cases[tag]={hold:h,release:released,gesture:gestureProof,intervened:gesture||aba?tag+'-intervened':tag+'-redone',result:desired?'retained':'legacy_replaced'};
   if(tag==='pair-redo'){
    actions.rehabilitate=await success(p,view,desired?RETRY:'open',paired,counter,result.state.serial,EXT);const rehab=await put('rehabilitate');fresh(rehab,rp,result,dir,EXT,true);
   }
  }
  // Healthy negative control: Hide while the real read is pending, without
  // accepting any later gesture or authored edit, must not invalidate it.
  const oa=await anchor('overlay-only',true),pointerStart=await p.evaluate(()=>window.__r102Pointers.length),oh=await hold(p,view,single,counter,INCOMING);
  const oheld=await put('overlay-only-held');assert(oheld.state.busy&&oheld.state.serial===oa.state.serial);retained(oa,oheld,dir);
  const on=await hideHeldOverlay(p,view,oh,dir,'overlay-only',actions,put,caps['overlay-only-anchor-hidden'],oheld);
  const pointerEvents=await pointers(p,pointerStart);assert(pointerEvents.every(x=>x.trusted&&!['pointerdown','gotpointercapture'].includes(x.type)));
  const orel=await release(p,oh,fixtures[GLB]),ores=await put('overlay-only-result');
  fresh(ores,rs,on.row,dir,INCOMING,false);assert(ores.state.serial>on.row.state.serial);assert(!ores.state.notice.text.startsWith('Could not load asset:'));
  actions['overlay-only-load']={hold:oh,release:orel,overlayGate:on.gate,pointerStart,pointerEvents};
  // HDR/EXR in-place native import is outside replacement invalidation. Verify
  // both legacy extension and actual Radiance signature (with misleading .glb).
  const idle=await anchor('hdr-idle');const hi=await choose(p,view,'open',[payload(HDR,hdr)],counter);
  await p.waitForFunction(()=>!busy&&!dirty&&document.getElementById('notice').textContent.startsWith('Loaded HDR/EXR IBL environment map (4x2)'));
  await observedReads(p,hi);actions['hdr-idle-load']=hi;assert.deepEqual(hi.reads,hi.selected);
  const adopted=await put('hdr-idle-adopted');retained(idle,adopted,dir,{environment:true});problem(adopted.state,true);historyState(adopted.state,0,1);
  const ha=await anchor('hdr-magic'),hh=await hold(p,view,[payload(HDR_MAGIC,hdr)],counter,HDR_MAGIC);
  const hheld=await put('hdr-magic-held');retained(ha,hheld,dir);
  actions['hdr-magic-redo']=await editHistory(p,view,'redo-edit',true);const he=await put('hdr-magic-redone');authored(he.state,-.25);historyState(he.state,1,0);
  const hr=await release(p,hh,hdr);const done=await put('hdr-magic-result');retained(he,done,dir,{environment:true});problem(done.state,true);assert(done.state.notice.text.startsWith('Loaded HDR/EXR IBL environment map (4x2)'));assert.equal(done.state.active.id,he.state.active.id);actions['hdr-magic-load']={hold:hh,release:hr};
  assert(counter.downloads===0);
  const results=Object.values(cases).map(x=>x.result);assert(results.every(x=>x===results[0]),'partial/mixed product outcome');
  return {view,w,h,skip,caps,actions,cases,chooserCount:counter.choosers,downloads:counter.downloads,targetPassed:results[0]==='retained'}
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {c,p}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});return await p.evaluate(ids=>({count:ids.map(id=>document.querySelectorAll('#'+id).length),hidden:ids.map(id=>!document.getElementById(id).getClientRects().length),script:document.querySelector('.no-script').textContent.trim()}),GROUP_IDS)}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,8);const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),fb=REG(path.join(T,FIX)),f=JSON.parse(fb),old=JSON.parse(REG(path.join(T,BASE+'old-baseline.json'))),fixtures={};
 assert.equal(f.schema,'tria-r96-admitted-r75-literal-wires-v1');assert.deepEqual(Object.keys(f.files).sort(),[BIN,GLB,EXT].sort());for(const [n,x]of Object.entries(f.files)){const b=Buffer.from(x.base64,'base64');assert.deepEqual(pair(b),{bytes:x.bytes,sha256:x.sha256});fixtures[n]=b}
 const hdr=Buffer.concat([Buffer.from('#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2 +X 4\n'),Buffer.from(Array(4).fill([224,24,16,131,200,32,24,131]).flat())]);assert.deepEqual(pair(hdr),old.fixture.hdrWire);
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,fixtures,hdr,dir));for(const [v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));
  assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.targetPassed===lanes[0].targetPassed));const targetPassed=lanes.every(x=>x.targetPassed);assert.equal(require('playwright/package.json').version,'1.62.1');assert.equal(browser.version(),'151.0.7922.34');
  console.log(JSON.stringify({schema:'tria-r102-studio-legacy-import-transaction-v2',scope:SCOPE,source,targetPassed,fixtureSource:pair(fb),wires:{...Object.fromEntries(Object.entries(fixtures).map(([n,b])=>[n,pair(b)])),[HDR]:pair(hdr)},browser:browser.version(),playwright:'1.62.1',lanes,noJs:controls,signals},null,2));
  if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}}
main().catch(e=>{console.error('R102_LEGACY_IMPORT_TRANSACTION_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
