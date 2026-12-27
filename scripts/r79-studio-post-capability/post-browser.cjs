// R79 test-only: actual Studio requested/effective post capability, CPU and fenced WebGL2.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=physical-pbr-matrix&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual Studio CPU and genuine fenced WebGL2 requested/effective post capability; no WebGPU or physical-GPU claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r79_post_capability_tests.rs','scripts/r79-studio-post-capability/post-browser.cjs','scripts/r79-studio-post-capability/verify-post.py','scripts/browser-launch.cjs','scripts/studio-gpu-fence.cjs','scripts/browser-evidence.cjs'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r79_post_capability_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r79-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 p.setDefaultTimeout(90000);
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
async function waitFrame(p,scene,previous=0){await p.waitForFunction(({scene,previous})=>typeof studio!=='undefined'&&studio&&mode===scene&&!dirty&&!playing&&
 document.getElementById('cpu').dataset.renderedScene===String(scene)&&Number(document.getElementById('cpu').dataset.renderSerial)>previous&&
 document.getElementById('backend').textContent==='CPU · Rust/WASM',{scene,previous})}

const IDS=['pp-taa','pp-ssr','pp-volfog'],FLAGS=['taa_enabled','ssr_enabled','volumetric_fog_enabled'];
const STATUS='advanced-post-status';
async function gpuWait(p,previous=0){
 await p.waitForFunction(prev=>typeof studio!=='undefined'&&studio&&mode===1&&gpu&&gpuState==='Ready'&&gpu.tier()==='webgl2'&&document.getElementById('engine').value==='auto'&&!document.getElementById('gpu').hidden&&document.getElementById('gpu').dataset.renderedScene==='1'&&Number(document.getElementById('gpu').dataset.renderSerial)>prev&&document.getElementById('backend').textContent.startsWith('WebGL2'),previous);
}
async function state(p){
 const s=await p.evaluate(({ids,status})=>{
  const g=id=>document.getElementById(id),group=g(status),active=group?getComputedStyle(group):null;
  const checks=ids.map(id=>{const c=g(id),d=g(id+'-support'),labels=[...c.labels].map(x=>x.textContent.trim());
   return {id,type:c.type,checked:c.checked,disabled:c.disabled,labels,describedBy:(c.getAttribute('aria-describedby')||'').split(/\s+/).filter(Boolean),
    associated:d?{id:d.id,text:d.textContent.trim(),capability:d.dataset.capability??null,requested:d.dataset.requested??null,effective:d.dataset.effective??null,rect:[d.getBoundingClientRect().width,d.getBoundingClientRect().height]}:null};
  });
  const cpu=g('cpu'),canvas=g('gpu'),activeCanvas=cpu.hidden?canvas:cpu;
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,backend:g('backend').textContent,engine:g('engine').value,gpuTier:gpu?.tier()??null,gpuState,serial:Number(activeCanvas.dataset.renderSerial),canvas:activeCanvas.id,physical:[activeCanvas.width,activeCanvas.height],tree:JSON.parse(studio.scene_tree_json()),selected:studio.selected_name(),undo:studio.can_undo(),redo:studio.can_redo(),exposure:Number(g('pp-exp').value),tone:g('tonemap').value,exposureLabel:g('pp-exp-val').value,
   checks,group:group?{role:group.getAttribute('role'),live:group.getAttribute('aria-live'),atomic:group.getAttribute('aria-atomic'),route:group.dataset.renderBackend??null,hidden:group.hidden,visible:active.visibility!=='hidden'&&active.display!=='none'&&group.getClientRects().length>0,text:group.textContent.trim()}:null,
   tab:document.querySelector('.tabs [aria-selected=true]').id,
   address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,navigation:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin}};
 },{ids:IDS,status:STATUS});return {...s,active:await focus(p)};
}
function baseAssertion(s){
 assert(s.scene===1&&s.t===0&&!s.playing&&!s.busy&&!s.undo&&!s.redo&&s.selected==='');assert(s.tree.length>0);assert.equal(s.tab,'tab-inspector');
 assert.deepEqual(s.checks.map(x=>x.type),['checkbox','checkbox','checkbox']);assert(s.checks.every(x=>!x.disabled&&x.labels.length===1));
 assert(s.checks[0].labels[0].includes('TAA')&&s.checks[1].labels[0].includes('SSR')&&s.checks[2].labels[0].includes('Froxel'));
 assert.equal(s.exposureLabel,s.exposure.toFixed(2));assert.equal(s.address.path,PFX+'studio/');assert.equal(s.address.search,Q);assert.equal(s.address.navigation,1);
 assert(s.active.scrollWidth<=s.active.viewport[0]+1);
}
function absence(s){assert.equal(s.group,null);assert(s.checks.every(x=>x.associated===null&&!x.describedBy.includes(x.id+'-support')));}
function target(s){
 assert(s.group&&s.group.role==='status'&&s.group.live==='polite'&&s.group.atomic==='true'&&!s.group.hidden&&s.group.visible&&s.group.text);
 const route=s.canvas==='cpu'?'cpu':'webgl2';assert.equal(s.group.route,route);
 assert(route==='cpu'?s.backend==='CPU · Rust/WASM':s.backend.startsWith('WebGL2')&&s.gpuTier==='webgl2');
 for(let i=0;i<3;i++){
  const c=s.checks[i],v=c.associated;assert(v&&c.describedBy.includes(v.id)&&v.id===c.id+'-support'&&v.text&&v.rect.every(x=>x>0));
  const cap=route==='webgl2'&&i===2?'fallback':'unavailable';assert.equal(v.capability,cap);assert.equal(v.requested,String(c.checked));assert.equal(v.effective,c.checked?cap:'off');
  assert.match(v.text,route==='cpu'?/CPU/i:/WebGL2/i);
  assert.match(v.text,cap==='fallback'?/fallback|approximate/i:/not (rendered|available|supported)|unavailable|bypassed/i);
  assert.match(v.text,c.checked?/requested/i:/off|not requested/i);
  if(cap==='fallback')assert.match(v.text,/fog/i);
 }
}
function observed(s,want){baseAssertion(s);if(want)target(s);else absence(s);}
function write(dir,name,b){const p=path.join(dir,name);assert(!fs.existsSync(p));fs.writeFileSync(p,b);return {file:name,...pair(b)}}
async function doc(p,dir,name){
 const s=await p.evaluate(()=>studio.export_scene_json());const b=Buffer.from(s,'utf8'),d=JSON.parse(s);
 assert.equal(d.version,'1.0.0');assert.equal(d.time,0);assert(d.nodes.length>0);
 return {record:write(dir,name+'.json',b),value:d};
}
function flags(d,req,exp){assert.deepEqual(FLAGS.map(k=>d.post_process[k]),req);assert.equal(d.post_process.exposure,exp)}
function inverse(d){const a=structuredClone(d);for(const f of FLAGS)a.post_process[f]=false;a.post_process.exposure=1.05;return a}
function inverseCross(d){const x=inverse(d);delete x.camera.aspect;return x}
function stable(a,b,cross=false){
 for(const k of ['scene','t','yaw','pitch','zoom','playing','busy','tree','selected','undo','redo','address','tone'])assert.deepEqual(a[k],b[k],k);
 if(!cross){for(const k of ['backend','engine','canvas','physical'])assert.deepEqual(a[k],b[k],k)}
}
async function cpuCapture(p,dir,name,previous=0){
 await waitFrame(p,1,previous);const s=await state(p),capture=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),q=c.getContext('2d').getImageData(0,0,c.width,c.height);
  let b='';for(let i=0;i<q.data.length;i+=16384)b+=String.fromCharCode(...q.data.subarray(i,i+16384));
  return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),b:btoa(b)}
 });
 const b=Buffer.from(capture.b,'base64');assert.equal(b.length,capture.w*capture.h*4);assert(b.some((v,i)=>v!==b[i%4]));assert.equal(capture.serial,s.serial);
 const d=await doc(p,dir,name);return {state:s,pixels:{...write(dir,name+'.rgba',b),w:capture.w,h:capture.h,serial:capture.serial},document:d.record,value:d.value};
}
async function gpuCapture(p,dir,name,tools,previous=0){
 await gpuWait(p,previous);const backend=(await state(p)).backend;
 // Existing official actual native fence + fresh presentation + nonblank capture; keep honest attempts.
 const out=path.join(dir,name+'.png');assert(!fs.existsSync(out));
 const pixels=await tools.inspectStudioCanvas(p,p.locator('#gpu'),out,1,backend,[]);
 assert.equal(pixels.gpuFence.kind,'webgl2');const b=REG(out);assert.equal(pixels.sha256,sha(b));
 const rejected=[];for(let i=1;i<pixels.captureAttempts;i++){const n=name+'-attempt'+i+'.png',p=path.join(dir,n);if(fs.existsSync(p))rejected.push({file:n,...pair(REG(p))});}
 const s=await state(p);assert.equal(s.serial,pixels.renderSerial);assert.equal(s.canvas,'gpu');
 const d=await doc(p,dir,name);return {state:s,pixels:{file:name+'.png',...pair(b),actual:pixels,rejected},document:d.record,value:d.value};
}
function record(c){const {value,...rest}=c;return rest}
async function toggle(p,id,view,reverse=false){
 const a=await focus(p);let activation;
 if(view==='mobile'){await p.locator('#'+id).tap();activation='touch'}
 else{await tabTo(p,id,reverse);await p.keyboard.press('Space');activation='keyboard';const z=await focus(p);assert(z.id===id&&z.focusVisible&&z.documentHasFocus)}
 return {id,activation,before:a,after:await focus(p)};
}
async function selectEngine(p,value){
 await tabTo(p,'engine',true);await p.keyboard.press(value==='cpu'?'End':'Home');
 // Native select keyboard change, no synthetic dispatch or popup-opening Enter.
 await p.waitForFunction(v=>document.getElementById('engine').value===v,value);return await focus(p);
}
async function exposure(p,low){
 await tabTo(p,'pp-exp');await p.keyboard.press('Home');if(!low)for(let i=0;i<17;i++)await p.keyboard.press('ArrowRight');
 const id=await focus(p);assert(id.id==='pp-exp'&&id.focusVisible&&id.documentHasFocus);
}
async function cpuLane(browser,origin,url,view,w,h,signals,dir){
 const {c,p}=await context(browser,origin,view,w,h,signals);let downloads=0;p.on('download',()=>downloads++);
 try{
  await p.goto(url+'#cpu',{waitUntil:'load'});await waitFrame(p,1);await p.locator('#tab-inspector').click();
  const before=await cpuCapture(p,dir,view+'-before'),want=before.state.group!==null;observed(before.state,want);flags(before.value,[false,false,false],1.05);
  const rows=[{name:'before',capture:record(before)}];let prior=before;
  for(let i=0;i<3;i++){const action=await toggle(p,IDS[i],view),q=await cpuCapture(p,dir,view+'-request-'+i,prior.state.serial);observed(q.state,want);stable(before.state,q.state);flags(q.value,[0,1,2].map(j=>j<=i),1.05);assert.deepEqual(inverse(q.value),before.value);assert.equal(q.pixels.sha256,before.pixels.sha256);rows.push({name:'request-'+i,capture:record(q),action});prior=q;}
  await exposure(p,true);const low=await cpuCapture(p,dir,view+'-exposure-low',prior.state.serial);observed(low.state,want);stable(before.state,low.state);flags(low.value,[true,true,true],.2);assert.deepEqual(inverse(low.value),before.value);assert.notEqual(low.pixels.sha256,before.pixels.sha256);rows.push({name:'exposure-low',capture:record(low)});
  await exposure(p,false);const restored=await cpuCapture(p,dir,view+'-exposure-restored',low.state.serial);observed(restored.state,want);stable(before.state,restored.state);flags(restored.value,[true,true,true],1.05);assert.equal(restored.pixels.sha256,before.pixels.sha256);assert.equal(restored.document.sha256,prior.document.sha256);rows.push({name:'exposure-restored',capture:record(restored)});
  let last=restored;
  for(let i=2;i>=0;i--){const action=await toggle(p,IDS[i],view,true),q=await cpuCapture(p,dir,view+'-off-'+i,last.state.serial);observed(q.state,want);stable(before.state,q.state);flags(q.value,[0,1,2].map(j=>j<i),1.05);assert.deepEqual(inverse(q.value),before.value);assert.equal(q.pixels.sha256,before.pixels.sha256);rows.push({name:'off-'+i,capture:record(q),action});last=q;}
  assert.equal(last.document.sha256,before.document.sha256);assert.equal(downloads,0);return {view,w,h,want,rows,downloads};
 }finally{await c.close()}
}
async function webglLane(chromium,T,origin,url,signals,dir){
 const {nativeFenceLaunchOptions}=require(path.join(T,'scripts/browser-launch.cjs')),fence=require(path.join(T,'scripts/studio-gpu-fence.cjs')),tools=require(path.join(T,'scripts/browser-evidence.cjs'));
 const launch=nativeFenceLaunchOptions('webgl2',process.platform,process.env),browser=await chromium.launch(launch.options);
 const view='webgl2',w=1280,h=937;const {c,p}=await context(browser,origin,view,w,h,signals);let downloads=0;p.on('download',()=>downloads++);
 try{
  await fence.installStudioGpuFence(p);await p.goto(url+'#webgl2',{waitUntil:'load'});await gpuWait(p);await p.locator('#tab-inspector').click();
  const g0=await gpuCapture(p,dir,'webgl2-gpu-before',tools),want=g0.state.group!==null;observed(g0.state,want);flags(g0.value,[false,false,false],1.05);
  const adapter=await p.evaluate(()=>{const gl=document.getElementById('gpu').getContext('webgl2');if(!(gl instanceof WebGL2RenderingContext)||gl.isContextLost())throw Error('No live native WebGL2');const debug=gl.getExtension('WEBGL_debug_renderer_info');return {version:gl.getParameter(gl.VERSION),renderer:gl.getParameter(gl.RENDERER),unmaskedRenderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):null}});
  assert.match(adapter.version,/WebGL 2/);assert.match(adapter.unmaskedRenderer??'',/SwiftShader/i);
  const rows=[{name:'gpu-before',capture:record(g0)}];
  const focusCpu=await selectEngine(p,'cpu'),c0=await cpuCapture(p,dir,'webgl2-cpu-before');observed(c0.state,want);stable(g0.state,c0.state,true);flags(c0.value,[false,false,false],1.05);assert.deepEqual(inverseCross(c0.value),inverseCross(g0.value));rows.push({name:'cpu-before',capture:record(c0),focus:focusCpu});
  let prior=c0;
  for(let i=0;i<3;i++){const action=await toggle(p,IDS[i],view),q=await cpuCapture(p,dir,'webgl2-request-'+i,prior.state.serial);observed(q.state,want);stable(c0.state,q.state);flags(q.value,[0,1,2].map(j=>j<=i),1.05);assert.deepEqual(inverse(q.value),c0.value);assert.equal(q.pixels.sha256,c0.pixels.sha256);rows.push({name:'request-'+i,capture:record(q),action});prior=q}
  const focusGpu=await selectEngine(p,'auto'),g1=await gpuCapture(p,dir,'webgl2-gpu-requested',tools);observed(g1.state,want);stable(g0.state,g1.state);flags(g1.value,[true,true,true],1.05);assert.deepEqual(inverse(g1.value),g0.value);rows.push({name:'gpu-requested',capture:record(g1),focus:focusGpu});
  await selectEngine(p,'cpu');const c1=await cpuCapture(p,dir,'webgl2-cpu-restored');observed(c1.state,want);stable(c0.state,c1.state);flags(c1.value,[true,true,true],1.05);assert.equal(c1.pixels.sha256,prior.pixels.sha256);assert.equal(c1.document.sha256,prior.document.sha256);rows.push({name:'cpu-restored',capture:record(c1)});
  assert.equal(downloads,0);return {view,w,h,want,rows,downloads,adapter,browser:browser.version(),profile:launch.profile,mode:launch.mode,headless:launch.options.headless,args:launch.options.args};
 }finally{await c.close();await browser.close()}
}
async function noJs(browser,origin,url,view,w,h,signals){
 const {p,c}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(url+'#cpu',{waitUntil:'load'});return await p.evaluate(({ids,status,view,w,h})=>{
  const g=document.getElementById(status);
  return {view,w,h,groupCount:document.querySelectorAll('#'+status).length,hidden:g?.hidden??true,route:g?.dataset.renderBackend??null,backend:document.getElementById('backend').textContent,scopeIds:ids.map(id=>document.querySelectorAll('#'+id+'-support').length)};
 },{ids:IDS,status:STATUS,view,w,h})}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json'));
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q,signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{
  browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];
  for(const [v,w,h] of VIEWS)lanes.push(await cpuLane(browser,origin,url,v,w,h,signals,dir));
  for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));
  const gpu=await webglLane(chromium,T,origin,url,signals,dir);assert.deepEqual(signals,{errors:[],external:[],http:[]});
  assert(lanes.every(x=>x.want===gpu.want));const targetPassed=lanes.every(x=>x.want)&&gpu.want;
  console.log(JSON.stringify({schema:'tria-r79-studio-post-capability-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,gpu,noJs:controls,signals},null,2));if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
