// R76 test-only: actual imported clip timeline and selected-duration native bounds.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio selected animation clip timeline cycle and retained native controls';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r76_clip_timeline_tests.rs','scripts/r76-studio-clip-timeline/clip-timeline-browser.cjs','scripts/r76-studio-clip-timeline/verify-clip-timeline.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r76_clip_timeline_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r76-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{window.__r76FileSelections=[];document.addEventListener('change',e=>{if(e.target.id==='file')window.__r76FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)});p.setDefaultTimeout(90000);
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
 document.getElementById('backend').textContent==='CPU · Rust/WASM',{scene,previous})}

const CLIPS=[{index:0,name:'Short 1s',duration:1},{index:1,name:'Long 3s',duration:3}];
async function state(p){
 const r=await p.evaluate(()=>{
  const g=id=>document.getElementById(id),scrub=g('scrub'),sel=g('clip');
  const d=JSON.parse(studio.export_scene_json()),node=d.nodes.find(n=>n.name==='R76AnimatedTriangle'),anchor=d.nodes.find(n=>n.name==='R76StaticTriangle');
  return {scene:mode,sceneName:g('name').textContent,nativeClips:JSON.parse(studio.clips_json()),
   clipRowHidden:g('clip-row').hidden,clipValue:sel.value,options:[...sel.options].map(x=>({value:x.value,text:x.textContent})),
   rail:{min:Number(scrub.min),max:Number(scrub.max),step:Number(scrub.step),value:Number(scrub.value),type:scrub.type,ariaLabel:scrub.getAttribute('aria-label')},
   timeText:g('timeval').textContent,playLabel:g('play').getAttribute('aria-label'),t,yaw,pitch,zoom,playing,busy,
   node:node?.translation??null,anchor:anchor?.translation??null,
   nativeName:studio.selected_name(),tree:JSON.parse(studio.scene_tree_json()),history:{undo:studio.can_undo(),redo:studio.can_redo()},
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   backend:g('backend').textContent,engine:g('engine').value,serial:Number(g('cpu').dataset.renderSerial),
   nativeStaticExport:studio.can_export_static_glb(),ariaStaticExport:g('export-glb').getAttribute('aria-disabled'),selectedTab:document.querySelector('.tabs [aria-selected=true]').id};
 });return {...r,active:await focus(p)};
}
function stable(a,b){
 for(const k of ['scene','sceneName','nativeClips','clipRowHidden','options','yaw','pitch','zoom','playing','busy','nativeName','tree','history','address','backend','engine','nativeStaticExport','ariaStaticExport','selectedTab'])assert.deepEqual(a[k],b[k],k);
}
async function capture(p,dir,n){
 const s=await state(p);
 const r=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));
  // Actual exported native bytes are read only, no synthetic frame or UI event.
  return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:btoa(raw),document:studio.export_scene_json()};
 });
 const rgba=Buffer.from(r.raw,'base64'),doc=Buffer.from(r.document,'utf8');
 assert.equal(rgba.length,r.w*r.h*4);assert(rgba.some((x,i)=>x!==rgba[i%4]));assert.equal(s.serial,r.serial);
 const rf=n+'.rgba',jf=n+'.json';fs.writeFileSync(path.join(dir,rf),rgba,{flag:'wx'});fs.writeFileSync(path.join(dir,jf),doc,{flag:'wx'});
 return {state:s,pixels:{w:r.w,h:r.h,scene:r.scene,serial:r.serial,file:rf,...pair(rgba)},document:{file:jf,...pair(doc)}};
}
async function load(p,view,name,b){
 const before=await state(p),pending=p.waitForEvent('filechooser');
 if(view==='mobile')await p.locator('#open').tap();else await p.locator('#open').click();
 const f=await pending;assert(f.isMultiple());
 const n=await p.evaluate(()=>window.__r76FileSelections.length);await f.setFiles({name,mimeType:'model/gltf-binary',buffer:b});
 await p.waitForFunction(n=>window.__r76FileSelections.length===n+1,n);
 const selected=await p.evaluate(n=>window.__r76FileSelections[n],n);assert.deepEqual(selected,[{name,bytes:b.length}]);
 await waitFrame(p,10,before.serial);await p.waitForFunction(()=>!busy);await tick(p);
 return selected;
}
async function clip(p,dir,view,name,key){
 const before=await state(p);assert.equal(before.active.id,'clip');
 await p.keyboard.press(key);await waitFrame(p,10,before.serial);await tick(p);
 const a=await capture(p,dir,view+'-'+name);stable(before,a.state);assert.equal(a.state.active.id,'clip');assert.equal(a.state.t,before.t);return a;
}
async function seek(p,dir,view,name,key){
 const before=await state(p),f=await focus(p);assert.equal(f.id,'scrub');
 await p.keyboard.press(key);
 const expected=key==='End'?before.rail.max:key==='Home'?0:before.rail.value;
 if(expected!==before.rail.value)await waitFrame(p,10,before.serial);
 await tick(p);const a=await capture(p,dir,view+'-'+name);stable(before,a.state);assert.equal(a.state.active.id,'scrub');assert.equal(a.state.rail.value,expected);assert.equal(a.state.t,expected);return a;
}
async function lane(browser,origin,url,view,w,h,signals,files,dir){
 const {c,p}=await context(browser,origin,view,w,h,signals);
 let downloads=0;p.on('download',()=>downloads++);
 try{
  await p.goto(url);await waitFrame(p,0);await p.keyboard.press('Tab');const first=await focus(p);assert.equal(first.id,SKIP);
  await p.keyboard.press('Enter');assert.equal((await focus(p)).id,'viewport');
  const cold=await state(p);assert.equal(cold.playing,false);assert.equal(cold.rail.max,10);
  const loaded=await load(p,view,'r76-two-clips.glb',files.multi);assert.deepEqual((await state(p)).nativeClips,CLIPS);
  // The real Inspector tab activates via native keyboard from its Scenes sibling.
  await tabTo(p,'tab-scenes');await p.keyboard.press('ArrowRight');assert.equal((await focus(p)).id,'tab-inspector');
  await p.keyboard.press('Tab');assert.equal((await focus(p)).id,'clip');const initial=await capture(p,dir,view+'-initial');
  assert.equal(initial.state.clipValue,'0');assert.equal(initial.state.rail.max,2);assert.equal(initial.state.t,0);
  const long=await clip(p,dir,view,'long','ArrowDown');assert.equal(long.state.clipValue,'1');
  const want=long.state.rail.max===6;assert(want||long.state.rail.max===2,'unexpected actual max');
  const toRail=await tabTo(p,'scrub',true);assert.equal(toRail.active.id,'scrub');
  const end=await seek(p,dir,view,'long-end','End');const home=await seek(p,dir,view,'long-home','Home');const revisit=await seek(p,dir,view,'long-end-repeat','End');
  assert.deepEqual(REG(path.join(dir,end.pixels.file)),REG(path.join(dir,revisit.pixels.file)));assert.deepEqual(REG(path.join(dir,end.document.file)),REG(path.join(dir,revisit.document.file)));
  await tabTo(p,'clip');const short=await clip(p,dir,view,'short-return','ArrowUp');assert.equal(short.state.clipValue,'0');assert.equal(short.state.rail.max,2);
  // No implicit time reset; a native clip change should not alter camera controls or history.
  assert.equal(short.state.t,revisit.state.t);
  const singleFiles=await load(p,view,'r76-one-clip.glb',files.one);
  const single=await capture(p,dir,view+'-single');assert.deepEqual(single.state.nativeClips,[CLIPS[0]]);assert.equal(single.state.rail.max,2);
  const noneFiles=await load(p,view,'r76-no-clips.glb',files.none);
  const none=await capture(p,dir,view+'-none');assert.deepEqual(none.state.nativeClips,[]);assert.equal(none.state.rail.max,10);assert(none.state.clipRowHidden);
  assert.equal(downloads,0);return {view,w,h,want,first,cold,loaded,initial,long,end,home,revisit,short,singleFiles,single,noneFiles,none,downloads};
 }finally{await c.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {c,p}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(url);return await p.evaluate(({view,w,h})=>({view,w,h,skipHidden:document.getElementById('studio-skip-viewport').hidden,clipRowHidden:document.getElementById('clip-row').hidden,railMax:Number(document.getElementById('scrub').max),noscript:document.querySelector('noscript').textContent.trim()}),{view,w,h})}finally{await c.close()}
}
async function main(){
 const [T,B,P,bp,op,native,dir]=process.argv.slice(2).map(x=>path.resolve(x));assert(T&&B&&P&&bp&&op&&native&&dir&&!fs.existsSync(dir));
 fs.mkdirSync(dir);const source=provenance(T,B,P,bp,op),oracle=REG(path.join(native,'oracle.json')),files={multi:REG(path.join(native,'r76-two-clips.glb')),one:REG(path.join(native,'r76-one-clip.glb')),none:REG(path.join(native,'r76-no-clips.glb'))};assert.equal(JSON.parse(oracle).schema,'tria-r76-native-clip-timeline-v1');
 const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://localhost');let n;try{n=decodeURIComponent(u.pathname.slice(PFX.length));if(!u.pathname.startsWith(PFX))throw Error();if(!n||n.endsWith('/'))n+='index.html';let f=path.resolve(P,n);if(!f.startsWith(P+path.sep)||!fs.statSync(f).isFile())throw Error();const ext=path.extname(f);res.setHeader('Content-Type',ext==='.html'?'text/html; charset=utf-8':ext==='.js'?'text/javascript':ext==='.css'?'text/css':'application/octet-stream');res.end(fs.readFileSync(f));}catch{res.statusCode=404;res.end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{
  browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];
  for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,files,dir));
  for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));
  assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));
  const targetPassed=lanes.every(x=>x.want===true);
  console.log(JSON.stringify({schema:'tria-r76-studio-clip-timeline-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),fixtures:Object.fromEntries(Object.entries(files).map(([k,v])=>[k,pair(v)])),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));
  if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e.stack||e);process.exitCode=2});
