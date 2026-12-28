// R88 test-only: genuine local clip preview policy observations and exact retained default controls.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio explicit local clip preview policies, unchanged default PingPong and scene clock; no new mixer, autoplay stop, authored-animation export or GPU parity claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r88_clip_preview_tests.rs','scripts/r88-studio-clip-preview/clip-preview-browser.cjs','scripts/r88-studio-clip-preview/verify-clip-preview.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r88_clip_preview_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
 for(const r of [T,B])assert.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);
 const studio=REG(path.join(P,'studio/index.html')),bb=REG(bp),record=JSON.parse(bb);
 assert(studio.length<=8*1024*1024&&!studio.includes(Buffer.from('__WASM__')));
 assert.deepEqual([record.schema,record.kind,record.mode],['tria-build-input-binding-v1','studio','fresh_build']);
 const inputs=Object.fromEntries(Object.entries(record.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
 assert.equal(sha(Buffer.from(JSON.stringify(inputs))),record.inputs.sha256);
 for(const [n,h] of Object.entries(inputs)){assert.equal(sha(git(B,'show','HEAD:'+n)),h,n);assert.equal(sha(REG(path.join(B,n))),h,n)}
 assert.deepEqual(record.outputs,{'dist/Tria-Studio.html':sha(studio)});
 const m=studio.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);assert(m);
 const wasm=gunzipSync(Buffer.from(m[1],'base64'),{maxOutputLength:64*1024*1024});assert.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');assert.equal(sha(wasm),record.embedded_wasm_sha256);
 const built={...pair(studio),bindingSha256:sha(bb),bindingBytes:bb.length,embeddedWasmSha256:record.embedded_wasm_sha256,inputCount:Object.keys(inputs).length,inputSha256:record.inputs.sha256};
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r88-studio-build-origin-v1');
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
  window.__r88FileSelections=[];window.__r88PreviewEvents=[];window.__r88PreviewPointers=[];window.__r88InspectorTabKeys=[];
  document.addEventListener('keydown',e=>{if(e.target.id==='tab-inspector'&&e.key==='Tab')window.__r88InspectorTabKeys.push({key:e.key,id:e.target.id,shift:e.shiftKey,trusted:e.isTrusted})},true);
  document.addEventListener('change',e=>{if(e.target.id==='file')window.__r88FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true);
  const target=e=>{const b=e.target.closest?.('button');return b&&/^clip-preview-(?:ping-pong|repeat|hold)$/.test(b.id)?b.id:null};
  document.addEventListener('click',e=>{const id=target(e);if(id)window.__r88PreviewEvents.push({id,trusted:e.isTrusted,detail:e.detail,pointerType:e.pointerType??null})},true);
  for(const type of ['pointerdown','pointerup'])document.addEventListener(type,e=>{const id=target(e);if(id)window.__r88PreviewPointers.push({id,type,pointerId:e.pointerId,pointerType:e.pointerType,trusted:e.isTrusted})},true);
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


const CLIPS=[{index:0,name:'Short 1s',duration:1},{index:1,name:'Long 2s',duration:2}], MODES=['ping-pong','repeat','hold'];
const CONTROL='clip-preview-controls', BUTTONS=MODES.map(m=>'clip-preview-'+m);
async function state(p){
 const r=await p.evaluate(({CONTROL,BUTTONS})=>{
  const g=id=>document.getElementById(id),scrub=g('scrub'),sel=g('clip'),grp=g(CONTROL),rr=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
  const d=JSON.parse(studio.export_scene_json()),node=d.nodes.find(n=>n.name==='R88AnimatedTriangle'),anchor=d.nodes.find(n=>n.name==='R88StaticTriangle');
  const nativeRead=typeof studio.clip_preview_state_json==='function',nativeSet=typeof studio.set_clip_preview_policy==='function';
  return {scene:mode,sceneName:g('name').textContent,nativeClips:JSON.parse(studio.clips_json()),
   clipRowHidden:g('clip-row').hidden,clipValue:sel.value,options:[...sel.options].map(x=>({value:x.value,text:x.textContent})),
   rail:{min:Number(scrub.min),max:Number(scrub.max),step:Number(scrub.step),value:Number(scrub.value),type:scrub.type,ariaLabel:scrub.getAttribute('aria-label')},
   timeText:g('timeval').textContent,playLabel:g('play').getAttribute('aria-label'),t,yaw,pitch,zoom,playing,busy,dirty,
   node:node?.translation??null,anchor:anchor?.translation??null,nativeRead,nativeSet,preview:nativeRead?JSON.parse(studio.clip_preview_state_json()):null,
   controls:grp?{group:true,hidden:grp.hidden,role:grp.getAttribute('role'),label:grp.getAttribute('aria-label'),visible:grp.getBoundingClientRect().width>0,
    buttons:BUTTONS.map(id=>{const e=g(id);return e?{id,tag:e.tagName,type:e.type,text:e.textContent.trim(),pressed:e.getAttribute('aria-pressed'),disabled:e.disabled,ariaDisabled:e.getAttribute('aria-disabled'),tabIndex:e.tabIndex,rect:rr(e)}:null})}:{group:false,hidden:null,role:null,label:null,visible:false,buttons:[]},
   nativeName:studio.selected_name(),tree:JSON.parse(studio.scene_tree_json()),history:{undo:studio.can_undo(),redo:studio.can_redo()},
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   nativeStaticExport:studio.can_export_static_glb(),ariaStaticExport:g('export-glb').getAttribute('aria-disabled'),selectedTab:document.querySelector('.tabs [aria-selected=true]').id};
 },{CONTROL,BUTTONS});return {...r,active:await focus(p)};
}
function stable(a,b){
 for(const k of ['scene','sceneName','nativeClips','clipRowHidden','options','yaw','pitch','zoom','playing','busy','dirty','nativeName','tree','history','address','backend','engine','nativeStaticExport','ariaStaticExport','selectedTab'])assert.deepEqual(a[k],b[k],k);
}
function previewStatus(s,want,expected=null){
 assert.equal(s.nativeRead,want);assert.equal(s.nativeSet,want);assert.equal(s.controls.group,want);
 if(!want){assert.equal(s.preview,null);assert.equal(s.controls.visible,false);assert.deepEqual(s.controls.buttons,[]);return}
 assert.deepEqual(s.preview,expected);
 const c=s.controls;assert.equal(c.hidden,expected===null);assert.equal(c.visible,!!expected&&s.selectedTab==='tab-inspector');assert.equal(c.role,'group');assert.equal(c.label,'Animation preview policy');assert.equal(c.buttons.length,3);
 for(const [i,b] of c.buttons.entries()){
  assert(b&&b.id===BUTTONS[i]&&b.tag==='BUTTON'&&b.type==='button');assert.equal(b.pressed,String(expected?.mode===MODES[i]));
  if(expected){assert.equal(b.disabled,false);assert.notEqual(b.ariaDisabled,'true');assert.equal(b.tabIndex,0);if(c.visible)assert(Math.min(b.rect.w,b.rect.h)>=44)}
 }
}
async function capture(p,dir,n){
 await tick(p);await p.waitForFunction(()=>!dirty&&!busy);const s=await state(p);
 const r=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const enc=v=>{let raw='';for(let i=0;i<v.length;i+=16384)raw+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(raw)};
  const doc=studio.export_scene_json(),packet=JSON.parse(studio.export_scene_json_packet());
  return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:enc(b),document:doc,packet,
          asset:studio.can_export_static_glb()?enc(studio.export_static_glb()):null};
 });
 const rgba=Buffer.from(r.raw,'base64'),doc=Buffer.from(r.document,'utf8'),glb=r.asset===null?null:Buffer.from(r.asset,'base64');
 assert.equal(rgba.length,r.w*r.h*4);assert(rgba.some((x,i)=>x!==rgba[i%4]));assert.equal(s.serial,r.serial);assert.equal(s.scene,r.scene);
 assert(Number.isSafeInteger(s.serial)&&s.serial>0&&s.backend==='CPU · Rust/WASM'&&s.engine==='cpu'&&!s.dirty&&!s.busy);assert.equal(r.packet.document,r.document);assert(Array.isArray(r.packet.omissions));
 const pixels={w:r.w,h:r.h,scene:r.scene,serial:r.serial,file:n+'.rgba',...pair(rgba)},document={file:n+'.json',...pair(doc)},asset=glb&&{file:n+'.glb',...pair(glb)};
 for(const [row,b] of [[pixels,rgba],[document,doc],[asset,glb]])if(row)fs.writeFileSync(path.join(dir,row.file),b,{flag:'wx'});
 return {state:s,pixels,document,asset,omissions:r.packet.omissions};
}
function bytes(a,dir,k){return a[k]===null?null:REG(path.join(dir,a[k].file))}
function equalRaw(a,b,dir){for(const k of ['pixels','document','asset'])assert.deepEqual(bytes(a,dir,k),bytes(b,dir,k),k);assert.deepEqual(a.omissions,b.omissions)}
function sameClock(a,b,dir,changed){
 stable(a.state,b.state);
 for(const k of ['t','timeText','rail','clipValue','playLabel','anchor'])assert.deepEqual(a.state[k],b.state[k],k);
 const x=JSON.parse(bytes(a,dir,'document')),y=JSON.parse(bytes(b,dir,'document'));
 const moving=y.nodes.find(n=>n.name==='R88AnimatedTriangle');assert(moving);moving.translation=x.nodes.find(n=>n.name==='R88AnimatedTriangle').translation;
 assert.deepEqual(x,y);assert.deepEqual(a.omissions,b.omissions);assert.equal(a.asset,null);assert.equal(b.asset,null);
 if(changed)assert.notDeepEqual(bytes(a,dir,'pixels'),bytes(b,dir,'pixels'));
}
async function load(p,view,name,b){
 const before=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const f=await pending;assert(f.isMultiple());
 const n=await p.evaluate(()=>window.__r88FileSelections.length);await f.setFiles({name,mimeType:'model/gltf-binary',buffer:b});
 await p.waitForFunction(n=>window.__r88FileSelections.length===n+1,n);
 const selected=await p.evaluate(n=>window.__r88FileSelections[n],n);assert.deepEqual(selected,[{name,bytes:b.length}]);
 await waitFrame(p,10,before.serial);await p.waitForFunction(()=>!busy&&!dirty);await tick(p);
 return selected;
}
async function selectClip(p,dir,view,name,key){
 const before=await state(p);assert.equal(before.active.id,'clip');
 await p.keyboard.press(key);await waitFrame(p,10,before.serial);await tick(p);
 const a=await capture(p,dir,view+'-'+name);stable(before,a.state);assert.equal(a.state.active.id,'clip');assert.equal(a.state.t,before.t);return a;
}
async function seek(p,dir,view,name,key,left=0,expected){
 const before=await state(p);assert.equal(before.active.id,'scrub');
 await p.keyboard.press(key);for(let i=0;i<left;i++)await p.keyboard.press('ArrowLeft');
 await p.waitForFunction(x=>t===x&&!dirty&&!busy,expected);
 if(expected!==before.t)await waitFrame(p,10,before.serial);
 const a=await capture(p,dir,view+'-'+name);stable(before,a.state);assert.equal(a.state.active.id,'scrub');assert.equal(a.state.rail.value,expected);assert.equal(a.state.t,expected);return a;
}
async function activation(p,view,id){
 const q=p.locator('#'+id);
 if(view==='desktop'){await tabTo(p,id);const f=await focus(p);assert(f.rect.w>=44&&f.rect.h>=44&&f.focusVisible&&f.documentHasFocus);await p.keyboard.press('Enter');return {activation:'keyboard',focus:f}}
 await q.scrollIntoViewIfNeeded();const r=await q.boundingBox(),s=p.viewportSize();assert(r&&r.width>=44&&r.height>=44&&r.x+r.width/2>=0&&r.x+r.width/2<=s.width&&r.y+r.height/2>=0&&r.y+r.height/2<=s.height);
 await q.tap();return {activation:'touch',rect:r,viewport:s};
}
async function policy(p,dir,view,name,next,base,caps,acts){
 const before=await state(p),id='clip-preview-'+next;assert.notEqual(before.preview.mode,next);
 const starts=await p.evaluate(()=>({clicks:window.__r88PreviewEvents.length,pointers:window.__r88PreviewPointers.length})),hit=await activation(p,view,id);
 await waitFrame(p,10,before.serial);await tick(p);
 const actual=await capture(p,dir,view+'-'+name),observed=await p.evaluate(({clicks,pointers})=>({events:window.__r88PreviewEvents.slice(clicks),pointerEvents:window.__r88PreviewPointers.slice(pointers)}),starts),{events,pointerEvents}=observed;
 assert.equal(events.length,1);const ev=events[0];assert(ev.id===id&&ev.trusted===true&&((ev.detail===0)===(view==='desktop')));
 previewStatus(actual.state,true,{clipIndex:Number(before.clipValue),mode:next});
 sameClock(base,actual,dir,false);assert(actual.state.serial>before.serial);
 caps[name]=actual;acts.push({name,next,beforeMode:before.preview.mode,event:ev,pointerEvents,...hit});return actual;
}
async function deny(p,view,label,clip,expected,next,base,caps,dir,kind='semantic'){
 const result=await p.evaluate(({clip,expected,next,kind})=>{
  const bad={negative:-1,fractional:1.5,oversize:2**53,nan:NaN,infinite:Infinity};
  try{return {returned:studio.set_clip_preview_policy(kind in bad?bad[kind]:clip,expected,next),error:null}}catch(e){return {returned:null,error:String(e)}}
 },{clip,expected,next,kind});
 if(kind==='semantic')assert.deepEqual(result,{returned:false,error:null});else assert(result.returned===null&&/non-negative safe integer/i.test(result.error),result);
 const after=await capture(p,dir,view+'-'+label);caps[label]=after;
 stable(base.state,after.state);for(const k of ['serial','t','timeText','rail','clipValue','preview','nativeRead','nativeSet','node','anchor','playLabel'])assert.deepEqual(base.state[k],after.state[k],k);
 if(base.state.preview===null)previewStatus(after.state,true);
 equalRaw(base,after,dir);return {label,clip,expected,next,kind,result,base:base.pixels.file};
}
async function lane(browser,origin,url,view,w,h,signals,files,dir){
 const {c,p}=await context(browser,origin,view,w,h,signals),caps={},acts=[],denials=[];let downloads=0;p.on('download',()=>downloads++);
 const save=async n=>caps[n]=await capture(p,dir,view+'-'+n);
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const first=await focus(p);assert.equal(first.id,SKIP);
  await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const cold=await save('builtin');assert.equal(cold.state.playing,false);assert.equal(cold.state.rail.max,10);
  const want=cold.state.nativeRead;previewStatus(cold.state,want);
  if(want)denials.push(await deny(p,view,'builtin-deny',0,'ping-pong','repeat',cold,caps,dir));
  const chosen=p.locator('#choices button').nth(4),beforeBuiltin=await state(p);
  if(view==='mobile'){await chosen.scrollIntoViewIfNeeded();await chosen.tap()}else await chosen.click();
  await waitFrame(p,4,beforeBuiltin.serial);const builtAnim=await save('builtin-animated');assert(builtAnim.state.nativeClips.length>0);previewStatus(builtAnim.state,want);
  if(want)denials.push(await deny(p,view,'builtin-animated-deny',0,'ping-pong','repeat',builtAnim,caps,dir));
  const loaded=await load(p,view,'r88-two-clips.glb',files.multi);assert.deepEqual((await state(p)).nativeClips,CLIPS);
  // Preserve the native Inspector tab route: clip remains the first focusable input.
  await tabTo(p,'tab-scenes');await p.keyboard.press('ArrowRight');assert.equal((await focus(p)).id,'tab-inspector');
  await p.keyboard.press('Tab');assert.equal((await focus(p)).id,'clip');const initial=await save('initial');
  previewStatus(initial.state,want,want?{clipIndex:0,mode:'ping-pong'}:null);
  assert.equal(initial.state.clipValue,'0');assert.equal(initial.state.rail.max,2);assert.equal(initial.state.t,0);
  const long=caps['long-zero']=await selectClip(p,dir,view,'long-zero','ArrowDown');assert.equal(long.state.clipValue,'1');assert.equal(long.state.rail.max,4);
  await tabTo(p,'scrub',true);const mid=caps['long-mid']=await seek(p,dir,view,'long-mid','End',75,2.5);
  assert.deepEqual(mid.state.node,[.375,0,0]);
  if(want){
   const repeat=await policy(p,dir,view,'repeat-mid','repeat',mid,caps,acts);
   const hold=await policy(p,dir,view,'hold-mid','hold',repeat,caps,acts);
   sameClock(mid,repeat,dir,true);sameClock(mid,hold,dir,true);sameClock(repeat,hold,dir,true);
   for(const [label,clip,ex,nx,kind]of [
    ['wrong-clip',0,'hold','repeat','semantic'],['out-of-range',2,'hold','repeat','semantic'],
    ['wrong-expected',1,'ping-pong','repeat','semantic'],['no-op',1,'hold','hold','semantic'],
    ['invalid-mode',1,'hold','unsupported','semantic'],['invalid-expected',1,'unsupported','repeat','semantic'],
    ['negative-clip',1,'hold','repeat','negative'],['fractional-clip',1,'hold','repeat','fractional'],
    ['oversize-clip',1,'hold','repeat','oversize'],['nan-clip',1,'hold','repeat','nan'],['infinite-clip',1,'hold','repeat','infinite']
   ])denials.push(await deny(p,view,label,clip,ex,nx,hold,caps,dir,kind));
   await tabTo(p,'clip',true);const short=caps['short-hold']=await selectClip(p,dir,view,'short-hold','ArrowUp');previewStatus(short.state,true,{clipIndex:0,mode:'hold'});
   denials.push(await deny(p,view,'stale-clip',1,'hold','repeat',short,caps,dir));
   const longAgain=caps['long-hold-return']=await selectClip(p,dir,view,'long-hold-return','ArrowDown');previewStatus(longAgain.state,true,{clipIndex:1,mode:'hold'});equalRaw(hold,longAgain,dir);
   const back=await policy(p,dir,view,'back-ping-mid','ping-pong',longAgain,caps,acts);sameClock(mid,back,dir,false);equalRaw(mid,back,dir);
  }
  await tabTo(p,'scrub',true);const end=caps['long-return']=await seek(p,dir,view,'long-return','End',0,4);
  if(want){
   const holdEnd=await policy(p,dir,view,'hold-end','hold',end,caps,acts);sameClock(end,holdEnd,dir,true);
   const repeatEnd=await policy(p,dir,view,'repeat-end','repeat',holdEnd,caps,acts);sameClock(end,repeatEnd,dir,false);equalRaw(end,repeatEnd,dir);
   const pingEnd=await policy(p,dir,view,'back-ping-end','ping-pong',repeatEnd,caps,acts);equalRaw(end,pingEnd,dir);
  }
  await tabTo(p,'clip');const short=caps['short-late']=await selectClip(p,dir,view,'short-late','ArrowUp');
  assert.equal(short.state.t,4);assert.equal(short.state.rail.max,2);assert.equal(short.state.rail.value,0);
  if(want)await policy(p,dir,view,'short-hold-late','hold',short,caps,acts);
  const singleFiles=await load(p,view,'r88-one-clip.glb',files.one),single=await save('single');assert.deepEqual(single.state.nativeClips,[CLIPS[0]]);
  previewStatus(single.state,want,want?{clipIndex:0,mode:'ping-pong'}:null);
  const noneFiles=await load(p,view,'r88-no-clips.glb',files.none),none=await save('none');assert.deepEqual(none.state.nativeClips,[]);previewStatus(none.state,want);
  if(want)denials.push(await deny(p,view,'none-deny',0,'ping-pong','hold',none,caps,dir));
  // The unavailable policy group must not intercept ordinary sequential keyboard navigation.
  // A genuine Tab on the selected Inspector tab reaches the existing speed range, in both viewports.
  const retained=want?caps['none-deny'].state:none.state,navBefore=await state(p);
  const checkNavState=(a,b)=>{stable(a,b);for(const k of ['serial','t','timeText','rail','clipValue','preview','nativeRead','nativeSet','node','anchor','playLabel'])assert.deepEqual(a[k],b[k],k);previewStatus(b,want)};
  checkNavState(retained,navBefore);assert.equal(navBefore.selectedTab,'tab-inspector');
  await tabTo(p,'tab-inspector');const from=await focus(p);
  assert(from.id==='tab-inspector'&&from.tag==='BUTTON'&&from.focusVisible&&from.documentHasFocus);
  const keyStart=await p.evaluate(()=>window.__r88InspectorTabKeys.length);
  await p.keyboard.press('Tab');const to=await focus(p);
  const keys=await p.evaluate(n=>window.__r88InspectorTabKeys.slice(n),keyStart),navAfter=await state(p);
  assert.deepEqual(keys,[{key:'Tab',id:'tab-inspector',shift:false,trusted:true}]);
  assert(to.id==='speed'&&to.tag==='INPUT'&&to.focusVisible&&to.documentHasFocus&&navAfter.active.id==='speed');
  checkNavState(navBefore,navAfter);
  const noneNavigation={before:navBefore,from,to,keys,after:navAfter};
  const reloaded=await load(p,view,'r88-two-clips.glb',files.multi),fresh=await save('fresh');previewStatus(fresh.state,want,want?{clipIndex:0,mode:'ping-pong'}:null);
  assert.equal(downloads,0);return {view,w,h,want,first,loaded,singleFiles,noneFiles,reloaded,captures:caps,activations:acts,denials,noneNavigation,downloads};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {c,p}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(url);return await p.evaluate(({view,w,h,id})=>({view,w,h,skipHidden:document.getElementById('studio-skip-viewport').hidden,clipRowHidden:document.getElementById('clip-row').hidden,previewCount:document.querySelectorAll('#'+id).length,previewHidden:document.getElementById(id)?.hidden??true,railMax:Number(document.getElementById('scrub').max),noscript:document.querySelector('noscript').textContent.trim()}),{view,w,h,id:CONTROL})}finally{await c.close()}
}
async function main(){
 const [T,B,P,bp,op,native,dir]=process.argv.slice(2).map(x=>path.resolve(x));assert(T&&B&&P&&bp&&op&&native&&dir&&!fs.existsSync(dir));
 fs.mkdirSync(dir);const source=provenance(T,B,P,bp,op),oracle=REG(path.join(native,'oracle.json')),files={multi:REG(path.join(native,'r88-two-clips.glb')),one:REG(path.join(native,'r88-one-clip.glb')),none:REG(path.join(native,'r88-no-clips.glb'))};assert.equal(JSON.parse(oracle).schema,'tria-r88-native-clip-preview-v1');
 const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://localhost');let n;try{n=decodeURIComponent(u.pathname.slice(PFX.length));if(!u.pathname.startsWith(PFX))throw Error();if(!n||n.endsWith('/'))n+='index.html';let f=path.resolve(P,n);if(!f.startsWith(P+path.sep)||!fs.statSync(f).isFile())throw Error();const ext=path.extname(f);res.setHeader('Content-Type',ext==='.html'?'text/html; charset=utf-8':ext==='.js'?'text/javascript':ext==='.css'?'text/css':'application/octet-stream');res.end(fs.readFileSync(f));}catch{res.statusCode=404;res.end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{
  browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];
  for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,files,dir));
  for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));
  assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));
  const targetPassed=lanes.every(x=>x.want===true);
  console.log(JSON.stringify({schema:'tria-r88-studio-clip-preview-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),fixtures:Object.fromEntries(Object.entries(files).map(([k,v])=>[k,pair(v)])),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));
  if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e.stack||e);process.exitCode=2});
