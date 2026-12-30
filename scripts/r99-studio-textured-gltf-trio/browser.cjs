// R99 test-only: actual dedicated local textured glTF trio, preserved legacy chooser and current scene/recovery semantics.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual local textured glTF trio with separate chooser, exact existing local pair and embedded reference, bounded atomic rejection and raw CPU/SceneDocument evidence';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=["apps/studio/index.html","apps/studio/src/lib.rs","apps/studio/src/browser.rs","crates/tria/src/export.rs","crates/tria/src/import.rs","crates/tria-assets/src/lib.rs","crates/tria-assets/src/gltf/mod.rs","crates/tria-assets/src/gltf/raw.rs","crates/tria-assets/src/gltf/material.rs","apps/studio/src/r99_textured_gltf_trio_tests.rs","scripts/r99-studio-textured-gltf-trio/browser.cjs","scripts/r99-studio-textured-gltf-trio/verify.py","scripts/r99-studio-textured-gltf-trio/fixtures.json","scripts/r99-studio-textured-gltf-trio/desired-native.rs.txt","scripts/r96-studio-import-recovery/fixtures.json"];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('crates/')||n.startsWith('apps/')&&!n.endsWith('r99_textured_gltf_trio_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r99-studio-build-origin-v1');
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
  window.__r99FileSelections=[];window.__r99Clicks=[];window.__r99Pointers=[];window.__r99Input=[];window.__r99Reads=[];window.__r99Hold=null;
  const nativeRead=File.prototype.arrayBuffer;File.prototype.arrayBuffer=function(...args){const item={name:this.name,bytes:this.size};window.__r99Reads.push(item);const gate=window.__r99Hold;if(gate&&gate.name===this.name&&!gate.started){gate.started=true;return new Promise((resolve,reject)=>{gate.release=()=>{window.__r99Hold=null;nativeRead.apply(this,args).then(resolve,reject)}})}return nativeRead.apply(this,args)};
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('button')){const x=e.target.closest('button');if(x.id)window.__r99Clicks.push({id:x.id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null,activeId:document.activeElement?.id??null})}},true);
  document.addEventListener('input',e=>{if(e.target instanceof HTMLInputElement&&e.target.id)window.__r99Input.push({id:e.target.id,trusted:e.isTrusted,value:e.target.value})},true);
  document.addEventListener('change',e=>{if(['file','textured-gltf-file'].includes(e.target.id))window.__r99FileSelections.push({id:e.target.id,files:[...e.target.files].map(f=>({name:f.name,bytes:f.size}))})},true);
  for(const kind of ['pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(kind,e=>{if(e.target instanceof Element&&e.target.closest('#viewport'))window.__r99Pointers.push({type:kind,id:e.pointerId,pointerType:e.pointerType,x:e.clientX,y:e.clientY,target:e.target.tagName,trusted:e.isTrusted})},true);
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

const REGION='local-import-problem',MESSAGE='local-import-problem-message',RETRY='retry-local-import',DISMISS='dismiss-local-import';
const GROUP_IDS=[REGION,MESSAGE,RETRY,DISMISS],LABEL='Last local asset import problem';
const ACCEPT=['.bin','.exr','.glb','.gltf','.hdr','.obj','.otf','.ply','.ttf'];
const LEFT='R75PairRed',RIGHT='R75PairBlue',BIN='R75Geometry.bin',GLB='r75-embedded.glb',EXT='r75-paired.gltf';
const TRIO='r99-textured-trio.gltf',TPAIR='r99-textured-pair.gltf',EMBED='r99-textured-embedded.gltf',TBIN='R99Geometry.bin',PNG='R99Texture.png',TNODE='R99TexturedTile';
const TOPEN='open-textured-gltf',TSCOPE='textured-gltf-import-scope',TFILE='textured-gltf-file';
const TTEXT='Open one .gltf, its named .bin, and one named .png together. Files stay local. URLs, folders and other sidecars are not supported.';
const OLD_TRIPLE='Could not load asset: Choose exactly one .gltf and one .bin companion together.';
const OLD_IMAGE='Could not load asset: External images and other sidecars are not supported; choose one .gltf and its named .bin companion.';
const LEGACY_ROWS=['local','selected','edited','anchor','legacy-triple','legacy-image','legacy-cancel','legacy-pair','legacy-embedded','legacy-json','legacy-glb-denied','final-static','selected2','edited2','anchor2'];
const TARGET_DENIALS=['count-two','duplicate-role','oversized','wrong-name','case-name','short-bin','truncated-png','unused-png','mime-conflict','uri-path','uri-percent','uri-url','duplicate-image','malformed-json'];
const TARGET_ROWS=[...TARGET_DENIALS,'target-timeout','target-cancel','stale-edited','trio-first','trio-second','trio-json','trio-glb-denied'];
async function state(p){const a=await p.evaluate(ids=>{
 const g=id=>document.getElementById(id),[group,message,retry,dismiss]=ids.map(g);const tb=g('open-textured-gltf'),ts=g('textured-gltf-import-scope'),tf=g('textured-gltf-file');
 const button=b=>b?{tag:b.tagName,type:b.type,text:b.textContent.trim(),disabled:b.disabled,tabIndex:b.tabIndex,ariaDisabled:b.getAttribute('aria-disabled'),describedBy:b.getAttribute('aria-describedby'),visible:!!b.getClientRects().length}:null;
 return {scene:mode,name:g('name').textContent,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),physical:[g('cpu').width,g('cpu').height],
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
async function capture(p,dir,stem){await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p),f=await p.evaluate(()=>{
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
async function press(p,view,id,newControl=false){const geo=await prepareButton(p,view,id,newControl),n=await p.evaluate(()=>window.__r99Clicks.length);if(view==='mobile'){const b=await p.locator('#'+id).evaluate(e=>({aria:e.getAttribute('aria-disabled'),disabled:e.disabled}));if(b.aria==='true'&&!b.disabled&&id==='export-glb')await p.touchscreen.tap(geo.rect.x+geo.rect.w/2,geo.rect.y+geo.rect.h/2);else await p.locator('#'+id).tap()}else await p.keyboard.press('Enter');const es=await p.evaluate(n=>window.__r99Clicks.slice(n),n);assert.equal(es.length,1);assert(es[0].id===id&&es[0].trusted&&((es[0].detail===0)===(view==='desktop')));return {id,activation:view==='desktop'?'keyboard':'touch',event:es[0],...geo}}
function target(s,want){
 const t=s.trio;if(!want){assert.deepEqual(t,{counts:[0,0,0],method:false,button:null,scope:null,input:null});return}
 assert.deepEqual(t.counts,[1,1,1]);assert(t.method&&t.button.tag==='BUTTON'&&t.button.type==='button'&&t.button.text==='Open textured glTF');
 assert.equal(t.button.describedBy,TSCOPE);assert.equal(t.button.disabled,s.busy);assert.equal(t.button.ariaDisabled,String(s.busy));assert.equal(t.button.tabIndex,s.busy?-1:0);
 assert.deepEqual([t.scope.text,t.scope.live,t.scope.role],[TTEXT,null,null]);if(s.tab==='tab-scenes')assert(t.scope.visible&&t.button.visible);
 assert.deepEqual(t.input,{type:'file',hidden:true,accept:['.bin','.gltf','.png'],multiple:true});
}
function noFocusSteal(a,s){const id=a.beforeFilesFocus.id;assert(s.active.documentHasFocus&&![TFILE,'file'].includes(s.active.id));if(['open',TOPEN,RETRY].includes(id))assert.equal(s.active.id,id)}
function payload(name,b){return {name,mimeType:name.endsWith('.gltf')?'model/gltf+json':name.endsWith('.glb')?'model/gltf-binary':name.endsWith('.png')?'image/png':'application/octet-stream',buffer:b}}
async function choose(p,view,id,files,counter,route='legacy',paths=null){
 const n=counter.choosers,m=await p.evaluate(()=>({selections:window.__r99FileSelections.length,reads:window.__r99Reads.length})),pending=p.waitForEvent('filechooser');const action=await press(p,view,id,id===RETRY||id===TOPEN),fc=await pending;
 const input=await fc.element().evaluate(e=>({id:e.id,accept:e.accept.split(',').sort(),multiple:e.multiple})),expected=route==='trio'?{id:TFILE,accept:['.bin','.gltf','.png'],multiple:true}:{id:'file',accept:ACCEPT,multiple:true};
 assert.deepEqual(input,expected);assert(fc.isMultiple()&&counter.choosers===n+1);const beforeFilesFocus=await focus(p);
 await fc.setFiles(paths??files);const selected=files.map(f=>({name:f.name,bytes:f.bytes??f.buffer.length}));
 if(files.length){await p.waitForFunction(n=>window.__r99FileSelections.length===n+1,m.selections);const selection=await p.evaluate(n=>window.__r99FileSelections[n],m.selections);assert.deepEqual(selection,{id:expected.id,files:selected})}
 else {await tick(p);const after=await p.evaluate(n=>window.__r99FileSelections.slice(n),m.selections);assert(after.every(x=>x.id===expected.id&&x.files.length===0))}
 return {action,input,selected,beforeFilesFocus,chooserDelta:1,readStart:m.reads};
}
async function observedReads(p,a){a.reads=await p.evaluate(n=>window.__r99Reads.slice(n),a.readStart);return a}
async function success(p,view,id,files,counter,prior,name,route='legacy'){
 const a=await choose(p,view,id,files,counter,route);await p.waitForFunction(({prior,name})=>!busy&&mode===10&&document.getElementById('name').textContent===name&&Number(document.getElementById('cpu').dataset.renderSerial)>prior,{prior,name});await waitFrame(p,10,prior);await tick(p);await observedReads(p,a);assert.deepEqual(a.reads.slice().sort((x,y)=>x.name.localeCompare(y.name)),a.selected.slice().sort((x,y)=>x.name.localeCompare(y.name)));return a
}
async function deny(p,view,id,files,counter,message=null,route='legacy',paths=null){
 const a=await choose(p,view,id,files,counter,route,paths);await p.waitForFunction(x=>!busy&&!document.getElementById('notice').hidden&&(x===null?document.getElementById('notice').textContent.startsWith('Could not load asset: '):document.getElementById('notice').textContent===x),message);await tick(p);await observedReads(p,a);return a;
}
function textured(s){assert.equal(s.scene,10);assert(!s.staticExport&&s.readiness==='unsupported_source');assert.deepEqual(s.tree.map(({id,...v})=>v),[{name:TNODE,depth:0,visible:true,selected:false}]);const id=s.tree[0].id;assert(Number.isSafeInteger(id)&&id>0);assert.deepEqual(s.parents,[{nodeId:String(id),parentId:null}]);assert(!s.nativeName&&!s.undo&&!s.redo&&s.picked==='—'&&s.branch.nodeId===null);assert.deepEqual(s.history,{undoCount:0,redoCount:0,nextUndo:null,nextRedo:null});return id}
function colored(row,dir){
 const b=bytes(row,dir,'pixels'),n=[0,0,0,0];for(let i=0;i<b.length;i+=4){const [r,g,z]=b.subarray(i,i+3);n[0]+=Number(r>100&&r>2*g&&r>2*z);n[1]+=Number(g>100&&g>2*r&&g>2*z);n[2]+=Number(z>100&&z>2*r&&z>2*g);n[3]+=Number(r>100&&g>100&&r>2*z&&g>2*z)}assert(n.every(x=>x>8),n);return n
}
function texOmissions(row,dir){const p=JSON.parse(bytes(row,dir,'packet'));assert.equal(p.document,bytes(row,dir,'document').toString());assert(p.omissions.some(x=>x.code==='textures'&&x.path==='materials[0]'&&x.message.includes('not stored')));return p.omissions}
async function jsonDownload(p,view,row,dir,stem,counter){const old=counter.downloads,ready=p.waitForEvent('download'),a=await press(p,view,'export-json'),dl=await ready;assert.equal(await dl.failure(),null);assert.equal(dl.suggestedFilename(),'Tria-Studio-local-asset.json');const file=stem+'.download.json';await dl.saveAs(path.join(dir,file));const b=REG(path.join(dir,file));assert.deepEqual(b,bytes(row,dir,'document'));assert.equal(counter.downloads,old+1);const omissions=texOmissions(row,dir),got=await p.evaluate(()=>[...document.querySelectorAll('#scene-json-export-omissions li')].map(e=>({code:e.dataset.code,path:e.dataset.path,message:e.dataset.message})));assert.deepEqual(got,omissions);return {action:a,file,...pair(b),filename:dl.suggestedFilename(),omissions}}
async function selectLeft(p,view){await goTab(p,'tab-tree',view);const before=await state(p),id=before.tree[0].id;if(view==='mobile')await p.locator('#tree>[role=treeitem][data-node-id="'+id+'"]').tap();else{await tabTo(p,'clear-pick');await p.keyboard.press('Tab');await p.keyboard.press('Home');assert.equal((await focus(p)).nodeId,id);await p.keyboard.press('Enter')}await waitFrame(p,10,before.serial);await tick(p);return id}
async function translation(p,view){await goTab(p,'tab-inspector',view);const id='local-position-x',q=p.locator('#'+id);await q.scrollIntoViewIfNeeded();if(view==='mobile')await q.tap();else await tabTo(p,id,await p.evaluate(id=>!!(document.activeElement.compareDocumentPosition(document.getElementById(id))&Node.DOCUMENT_POSITION_PRECEDING),id));const n=await p.evaluate(()=>window.__r99Input.length),b=await state(p);await p.keyboard.press('Control+A');await p.keyboard.press('Backspace');await p.keyboard.type('-0.25');assert.equal(await q.inputValue(),'-0.25');await tick(p);assert.equal((await state(p)).serial,b.serial);const events=await p.evaluate(n=>window.__r99Input.slice(n),n);assert(events.length&&events.every(x=>x.id===id&&x.trusted)&&events.at(-1).value==='-0.25');const action=await press(p,view,'apply-local-translation',true);await waitFrame(p,10,b.serial);return {id,events,action}}
async function lane(browser,origin,url,view,w,h,signals,fixtures,legacy,dir){
 const {p,c}=await context(browser,origin,view,w,h,signals),counter={choosers:0,downloads:0};p.on('filechooser',()=>counter.choosers++);p.on('download',()=>counter.downloads++);
 const caps={},actions={},downloads={},witnesses={};let tmp=null;const put=async name=>{const a=await capture(p,dir,view+'-'+name);assert(!(name in caps));caps[name]=a;return a};
 const GLBf=payload(GLB,legacy[GLB]),tf=payload(TRIO,fixtures[TRIO]),bf=payload(TBIN,fixtures[TBIN]),pf=payload(PNG,fixtures[PNG]),pairf=payload(TPAIR,fixtures[TPAIR]),embeddedf=payload(EMBED,fixtures[EMBED]);
 const alter=(from,to)=>{const s=fixtures[TRIO].toString('utf8');assert.equal(s.split(from).length,2);return payload(TRIO,Buffer.from(s.replace(from,to)))};
 const actualGlbDenial=async(a,name)=>{const n=counter.downloads,act=await press(p,view,'export-glb');await tick(p);const after=await put(name);unchanged(a,after,dir);assert.equal(counter.downloads,n);assert.equal(after.state.notice.text,'Open a supported unanimated local static triangle-mesh GLB.');assert(!after.state.notice.hidden);return act};
 try{
  await p.goto(url,{waitUntil:'load'});await waitFrame(p,0);
  await p.keyboard.press('Tab');const skip=await focus(p);assert.equal(skip.id,SKIP);await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const cold=await state(p),want=cold.trio.method;target(cold,want);problem(cold,true);
  actions.local=await success(p,view,'open',[GLBf],counter,cold.serial,GLB);const local=await put('local'),ids=twin(local.state,true);target(local.state,want);problem(local.state,true);
  assert.equal(await selectLeft(p,view),ids[0]);const selected=await put('selected');assert(selected.state.translation.nodeId===String(ids[0])&&selected.state.branch.nodeId===String(ids[0]));
  actions.translate=await translation(p,view);const edited=await put('edited');assert(edited.state.undo&&!edited.state.redo);assert.deepEqual(edited.state.translation.translation,[-.25,0,0]);
  await goTab(p,'tab-tree',view);actions.undo=await press(p,view,'undo-edit',true);await waitFrame(p,10,edited.state.serial);const anchor=await put('anchor');assert(!anchor.state.undo&&anchor.state.redo&&anchor.state.nativeName===LEFT);rawEqual(selected,anchor,dir);
  actions['legacy-triple']=await deny(p,view,'open',[tf,bf,pf],counter,OLD_TRIPLE);assert.deepEqual(actions['legacy-triple'].reads,[]);let a=await put('legacy-triple');unchanged(anchor,a,dir);problem(a.state,true,OLD_TRIPLE);target(a.state,want);noFocusSteal(actions['legacy-triple'],a.state);
  actions['legacy-image']=await deny(p,view,RETRY,[tf,bf],counter,OLD_IMAGE);assert.deepEqual(actions['legacy-image'].reads,[{name:TRIO,bytes:tf.buffer.length}]);a=await put('legacy-image');unchanged(anchor,a,dir);problem(a.state,true,OLD_IMAGE);noFocusSteal(actions['legacy-image'],a.state);
  actions['legacy-cancel']=await choose(p,view,RETRY,[],counter);await observedReads(p,actions['legacy-cancel']);assert.deepEqual(actions['legacy-cancel'].reads,[]);a=await put('legacy-cancel');unchanged(anchor,a,dir);problem(a.state,true,OLD_IMAGE);noFocusSteal(actions['legacy-cancel'],a.state);
  actions['legacy-pair']=await success(p,view,RETRY,[pairf,bf],counter,a.state.serial,TPAIR);const paired=await put('legacy-pair'),pid=textured(paired.state);assert(pid>ids.at(-1));problem(paired.state,true);witnesses.pair=colored(paired,dir);texOmissions(paired,dir);
  actions['legacy-embedded']=await success(p,view,'open',[embeddedf],counter,paired.state.serial,EMBED);const embedded=await put('legacy-embedded'),eid=textured(embedded.state);assert(eid>pid);problem(embedded.state,true);rawEqual(paired,embedded,dir,['pixels','document','packet']);witnesses.embedded=colored(embedded,dir);assert.deepEqual(witnesses.pair,witnesses.embedded);
  downloads.legacy=await jsonDownload(p,view,embedded,dir,view+'-legacy',counter);a=await put('legacy-json');unchanged(embedded,a,dir);problem(a.state,true);
  actions['legacy-glb-denied']=await actualGlbDenial(a,'legacy-glb-denied');
  actions['final-static']=await success(p,view,'open',[GLBf],counter,a.state.serial,GLB);const final=await put('final-static'),last=twin(final.state,true);assert(last[0]>eid);rawEqual(local,final,dir,['pixels','document','packet','asset']);
  assert.equal(await selectLeft(p,view),last[0]);const selected2=await put('selected2');actions.translate2=await translation(p,view);const edited2=await put('edited2');assert(edited2.state.undo&&!edited2.state.redo);await goTab(p,'tab-tree',view);actions.undo2=await press(p,view,'undo-edit',true);await waitFrame(p,10,edited2.state.serial);const anchor2=await put('anchor2');assert(!anchor2.state.undo&&anchor2.state.redo&&anchor2.state.nativeName===LEFT);rawEqual(selected2,anchor2,dir);
  assert.deepEqual(Object.keys(caps),LEGACY_ROWS);assert(counter.choosers===7&&counter.downloads===1);
  if(want){
   await goTab(p,'tab-scenes',view);
   const plans=[
    ['count-two',[tf,bf],/exactly one|three/i,true],
    ['duplicate-role',[tf,bf,payload('Other.bin',bf.buffer)],/exactly one|three|png|role/i,true],
    ['oversized',[{name:TRIO,bytes:tf.buffer.length},{name:TBIN,bytes:bf.buffer.length},{name:PNG,bytes:64*1024*1024}],/64 MiB|limit/i,true],
    ['wrong-name',[tf,bf,payload('wrong.png',pf.buffer)],/name|companion|png/i,false],
    ['case-name',[tf,bf,payload('r99texture.png',pf.buffer)],/name|companion|png/i,false],
    ['short-bin',[tf,payload(TBIN,bf.buffer.subarray(0,407)),pf],/short|buffer|length|bin/i,false],
    ['truncated-png',[tf,bf,payload(PNG,pf.buffer.subarray(0,16))],/png|image|decode/i,false],
    ['unused-png',[alter(',"baseColorTexture":{"index":0}',''),bf,payload(PNG,pf.buffer.subarray(0,16))],/png|image|texture/i,false],
    ['mime-conflict',[alter('"mimeType":"image/png"','"mimeType":"image/jpeg"'),bf,pf],/png|mime|image/i,false],
    ['uri-path',[alter('"uri":"R99Texture.png"','"uri":"textures/R99Texture.png"'),bf,pf],/basename|path|local|filename|name/i,false],
    ['uri-percent',[alter('"uri":"R99Texture.png"','"uri":"textures%2FR99Texture.png"'),bf,pf],/basename|path|local|filename|name/i,false],
    ['uri-url',[alter('"uri":"R99Texture.png"','"uri":"https://example.invalid/R99Texture.png"'),bf,pf],/basename|path|local|filename|name|url/i,false],
    ['duplicate-image',[alter('"images":[{"uri":"R99Texture.png","mimeType":"image/png"}]','"images":[{"uri":"R99Texture.png","mimeType":"image/png"},{"uri":"R99Texture.png","mimeType":"image/png"}]'),bf,pf],/image|exactly one|duplicate/i,false],
    ['malformed-json',[payload(TRIO,Buffer.from('{')),bf,pf],/json|parse|syntax|expected|eof/i,false]];
   assert.deepEqual(plans.map(x=>x[0]),TARGET_DENIALS);
   for(const [name,files,error,zero]of plans){
    let paths=null;if(name==='oversized'){tmp=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'r99-trio-'));fs.writeFileSync(path.join(tmp,TRIO),tf.buffer);fs.writeFileSync(path.join(tmp,TBIN),bf.buffer);fs.writeFileSync(path.join(tmp,PNG),pf.buffer);fs.truncateSync(path.join(tmp,PNG),64*1024*1024);paths=[TRIO,TBIN,PNG].map(n=>path.join(tmp,n))}
    const act=await deny(p,view,TOPEN,files,counter,null,'trio',paths);actions[name]=act;
    if(zero)assert.deepEqual(act.reads,[]);else {assert(act.reads.length>=1&&act.reads.length<=3);assert(act.reads.every(r=>act.selected.some(s=>s.name===r.name&&s.bytes===r.bytes)));assert.equal(new Set(act.reads.map(r=>r.name)).size,act.reads.length)}
    a=await put(name);unchanged(anchor2,a,dir);assert(error.test(a.state.notice.text),a.state.notice.text);problem(a.state,true,a.state.notice.text);target(a.state,true);noFocusSteal(act,a.state);
    if(tmp){fs.rmSync(tmp,{recursive:true});tmp=null}
   }
   const msg=a.state.notice.text;await p.waitForFunction(()=>document.getElementById('notice').hidden);a=await put('target-timeout');unchanged(anchor2,a,dir);problem(a.state,true,msg);assert(a.state.notice.hidden);
   actions['target-cancel']=await choose(p,view,RETRY,[],counter,'trio');await observedReads(p,actions['target-cancel']);assert.deepEqual(actions['target-cancel'].reads,[]);a=await put('target-cancel');unchanged(anchor2,a,dir);problem(a.state,true,msg);noFocusSteal(actions['target-cancel'],a.state);
   await p.evaluate(n=>{assertUndefinedHold();function assertUndefinedHold(){if(window.__r99Hold!==null)throw Error('prior hold live')}window.__r99Hold={name:n,started:false,release:null}},TRIO);
   const stale=await choose(p,view,TOPEN,[tf,bf,pf],counter,'trio');actions.stale=stale;await p.waitForFunction(()=>busy&&window.__r99Hold?.started===true);
   const during=await state(p);assert(during.busy);target(during,true);assert(during.target.retry.disabled&&during.target.dismiss.disabled);assert.equal(during.history.redoCount,1);
   const nc=counter.choosers;actions.busyOpen=await press(p,view,'open');await tick(p);assert.equal(counter.choosers,nc);
   await goTab(p,'tab-tree',view);actions.staleRedo=await press(p,view,'redo-edit',true);const intervened=await state(p);assert(intervened.busy&&intervened.undo&&!intervened.redo&&intervened.history.undoCount===1&&intervened.nativeName===LEFT);assert.deepEqual(intervened.translation.translation,[-.25,0,0]);
   await p.evaluate(()=>{if(typeof window.__r99Hold?.release!=='function')throw Error('missing real held read');window.__r99Hold.release()});
   await p.waitForFunction(()=>!busy&&!document.getElementById('notice').hidden&&/stale|changed|again|superseded/i.test(document.getElementById('notice').textContent));
   await waitFrame(p,10,anchor2.state.serial);await observedReads(p,stale);assert(stale.reads.length>=1&&stale.reads.length<=3&&stale.reads[0].name===TRIO);assert(stale.reads.every(r=>stale.selected.some(s=>s.name===r.name&&s.bytes===r.bytes)));
   a=await put('stale-edited');stable(edited2.state,a.state);rawEqual(edited2,a,dir);assert(a.state.serial>anchor2.state.serial&&a.state.undo&&!a.state.redo);problem(a.state,true,a.state.notice.text);if(intervened.active.id==='redo-edit')assert.equal(a.state.active.id,'redo-edit');
   actions.staleEvidence={during,intervened,chooserDeltaBusy:0};await goTab(p,'tab-scenes',view);
   actions['trio-first']=await success(p,view,RETRY,[pf,bf,tf],counter,a.state.serial,TRIO,'trio');const first=await put('trio-first'),tid=textured(first.state);assert(tid>last.at(-1));rawEqual(embedded,first,dir,['pixels','document','packet']);problem(first.state,true);target(first.state,true);witnesses.first=colored(first,dir);assert.deepEqual(witnesses.first,witnesses.embedded);if(actions['trio-first'].beforeFilesFocus.id===RETRY)assert.equal(first.state.active.id,TOPEN);
   actions['trio-second']=await success(p,view,TOPEN,[tf,pf,bf],counter,first.state.serial,TRIO,'trio');const second=await put('trio-second'),tid2=textured(second.state);assert(tid2>tid);rawEqual(first,second,dir,['pixels','document','packet']);problem(second.state,true);target(second.state,true);witnesses.second=colored(second,dir);assert.deepEqual(witnesses.second,witnesses.embedded);
   downloads.trio=await jsonDownload(p,view,second,dir,view+'-trio',counter);a=await put('trio-json');unchanged(second,a,dir);assert.deepEqual(bytes(a,dir,'document'),bytes(embedded,dir,'document'));actions['trio-glb-denied']=await actualGlbDenial(a,'trio-glb-denied');
   assert.deepEqual(Object.keys(caps),[...LEGACY_ROWS,...TARGET_ROWS]);assert(counter.choosers===25&&counter.downloads===2);
  }
  return {view,w,h,want,cold,skip,ids,last,referenceIds:[pid,eid],caps,actions,downloads,witnesses,chooserCount:counter.choosers,downloadCount:counter.downloads};
 }finally{if(tmp)fs.rmSync(tmp,{recursive:true});await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(url,{waitUntil:'load'});const a=await p.evaluate(({view,w,h})=>{const ids=['open-textured-gltf','textured-gltf-import-scope','textured-gltf-file'],b=document.getElementById(ids[0]);return {view,w,h,counts:ids.map(id=>document.querySelectorAll('#'+id).length),hidden:ids.map(id=>!document.getElementById(id)?.getClientRects().length),button:b?{disabled:b.disabled,tabIndex:b.tabIndex,aria:b.getAttribute('aria-disabled')}:null,skipHidden:document.getElementById('studio-skip-viewport').hidden,noscript:document.querySelector('.no-script').textContent.trim()}},{view,w,h});return a}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,8);const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),fb=REG(path.join(T,'scripts/r99-studio-textured-gltf-trio/fixtures.json')),f=JSON.parse(fb),fixtures={};assert.equal(f.schema,'tria-r99-authored-local-textured-gltf-trio-v1');assert.deepEqual(Object.keys(f.files).sort(),[TBIN,PNG,TRIO,TPAIR,EMBED].sort());
 for(const[n,x]of Object.entries(f.files)){const b=Buffer.from(x.base64,'base64');assert.deepEqual(pair(b),{bytes:x.bytes,sha256:x.sha256});fixtures[n]=b}
 const lb=REG(path.join(T,'scripts/r96-studio-import-recovery/fixtures.json')),legacyDoc=JSON.parse(lb),legacy={};assert.equal(legacyDoc.schema,'tria-r96-admitted-r75-literal-wires-v1');for(const[n,x]of Object.entries(legacyDoc.files)){const b=Buffer.from(x.base64,'base64');assert.deepEqual(pair(b),{bytes:x.bytes,sha256:x.sha256});legacy[n]=b}
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];
  for(const[v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,fixtures,legacy,dir));
  for(const[v,w,h]of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));
  assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want);
  for(const n of controls){assert(n.skipHidden&&n.noscript.length>0&&n.hidden.every(Boolean));assert.deepEqual(n.counts,targetPassed?[1,1,1]:[0,0,0]);assert.deepEqual(n.button,targetPassed?{disabled:true,tabIndex:-1,aria:'true'}:null)}
  assert.equal(require('playwright/package.json').version,'1.62.1');
  console.log(JSON.stringify({schema:'tria-r99-studio-textured-gltf-trio-v1',scope:SCOPE,source,targetPassed,fixtureSource:pair(fb),legacyFixtureSource:pair(lb),wires:Object.fromEntries(Object.entries(fixtures).map(([n,b])=>[n,pair(b)])),browser:browser.version(),playwright:'1.62.1',lanes,noJs:controls,signals},null,2));
  if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R99_TEXTURED_GLTF_TRIO_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
