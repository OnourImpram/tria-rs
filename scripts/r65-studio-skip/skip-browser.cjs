// R65 TEST ONLY. Real first-tab routing and native CPU health, never GPU
// availability certification. Requires root-approved fresh exact Pages build.
const assert=require('node:assert/strict');
const fs=require('node:fs');const path=require('node:path');const http=require('node:http');
const {createHash}=require('node:crypto');const {execFileSync}=require('node:child_process');
const sha=b=>createHash('sha256').update(b).digest('hex');
const PREFIX='/tria-rs/',SKIP='studio-skip-viewport';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const ROUTES=[
 ['direct-cpu','desktop',1440,900,'studio/','physics-sandbox','#cpu',5,'6-DOF Physics Sandbox','Enter'],
 ['legacy-cpu','mobile',390,844,'','physical-pbr-matrix','#cpu',1,'Physical PBR Matrix','Space'],
 ['legacy-webgl2','desktop',1440,900,'','gltf-pbr-gallery','#webgl2',0,'glTF PBR Gallery','Enter'],
 ['direct-auto','mobile',390,844,'studio/','physical-pbr-matrix','',1,'Physical PBR Matrix','Space']
];
const QUERY=slug=>'?scene='+slug+'&keep=opaque%20value';
const MIME={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.png':'image/png','.webp':'image/webp','.svg':'image/svg+xml','.glb':'model/gltf-binary','.txt':'text/plain; charset=utf-8'};
function pair(b){return {bytes:b.length,sha256:sha(b)}}
function getRegular(p){assert(fs.realpathSync(p)===p&&fs.statSync(p).isFile(),p);return fs.readFileSync(p)}
async function context(browser,origin,label,w,h,signals,noJS=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJS,
    ...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);
 p.on('pageerror',e=>signals.errors.push({label,kind:'pageerror',message:e.message}));
 p.on('console',m=>{if(m.type()==='error')signals.errors.push({label,kind:'console',message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({label,url:r.url()})});
 p.on('response',r=>{if(r.status()>=400)signals.http.push({label,url:r.url(),status:r.status()})});
 p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({label,url:r.url(),error:r.failure()?.errorText})});
 return {c,p};
}
async function active(p){return p.evaluate(()=>{
 const selector=e=>{
  if(!e||e===document.documentElement)return 'html';
  const siblings=Array.from(e.parentElement?.children||[]).filter(x=>x.localName===e.localName);
  return selector(e.parentElement)+' > '+e.localName+':nth-of-type('+(siblings.indexOf(e)+1)+')';
 };
 const a=document.activeElement;
 return {id:a.id,tag:a.tagName,cls:typeof a.className==='string'?a.className:'',
   text:(a===document.body?'':(a.innerText||a.textContent||'')).trim().slice(0,100),
   href:a.getAttribute('href'),inHeader:!!a.closest('header'),inMain:!!a.closest('main'),focusVisible:a.matches(':focus-visible'),
   path:selector(a),documentHasFocus:document.hasFocus()};
})}
async function address(p){return p.evaluate(()=>({path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,
 navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin}))}
async function access(p,selector){return p.locator(selector).evaluate(e=>{
 const cs=getComputedStyle(e),r=e.getBoundingClientRect();
 const rgba=v=>{const a=v.match(/[\d.]+/g).map(Number);return [...a.slice(0,3),a[3]??1]};
 const over=(f,b)=>[...f.slice(0,3).map((v,i)=>v*f[3]+b[i]*(1-f[3])),1];
 const bg=n=>{if(!n)return [0,0,0,1];const c=rgba(getComputedStyle(n).backgroundColor);return c[3]===1?c:over(c,bg(n.parentElement))};
 const lum=a=>a.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
  .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
 const ratio=(a,b)=>(Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
 const duration=v=>Math.max(...v.split(',').map(s=>Number.parseFloat(s)*(s.trim().endsWith('ms')?1:1000)));
 return {rect:{x:r.x,y:r.y,width:r.width,height:r.height},viewport:[innerWidth,innerHeight],scrollWidth:document.documentElement.scrollWidth,
   visibility:cs.visibility,display:cs.display,focusVisible:e.matches(':focus-visible'),outlineStyle:cs.outlineStyle,
   outlineWidth:Number.parseFloat(cs.outlineWidth),outlineContrast:ratio(rgba(cs.outlineColor),bg(e)),
   outlineParentContrast:ratio(rgba(cs.outlineColor),bg(e.parentElement)),textContrast:ratio(rgba(cs.color),bg(e)),
   transitionMs:duration(cs.transitionDuration),fullyVisible:r.x>=-1&&r.y>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1};
})}
async function landing(browser,base,origin,label,w,h,signals,noJS=false){
 const {c,p}=await context(browser,origin,label,w,h,signals,noJS);
 try{
  await p.goto(base+'?keep=opaque%20value',{waitUntil:'load'});
  const before=await address(p);
  assert.equal(await p.locator('.skip-link').count(),1);
  assert.equal(await p.locator('#demo-stage iframe').count(),0);
  await p.keyboard.press('Tab');const first=await active(p);
  assert.equal(first.cls,'skip-link');assert.equal(first.href,'#main');assert(first.focusVisible);
  const focused=await access(p,'.skip-link');assert(focused.fullyVisible);
  await p.keyboard.press('Enter');
  await p.waitForFunction(()=>location.hash==='#main');
  const activated=await active(p),after=await address(p);
  await p.keyboard.press('Tab');const next=await active(p);
  assert(next.inMain&&!next.inHeader&&next.href==='studio/','Existing native landing bypass must skip header controls');
  assert.equal(after.path,before.path);assert.equal(after.search,before.search);assert.equal(after.timeOrigin,before.timeOrigin);
  assert.equal(await p.locator('#demo-stage iframe').count(),0);
  assert.equal(await p.locator('#gallery-grid .scene-card').count(),10);
  await p.goto(base+'?keep=opaque%20value#quickstart',{waitUntil:'load'});
  const anchor=await address(p);assert.equal(anchor.hash,'#quickstart');assert.equal(await p.locator('#quickstart').count(),1);
  return {label,w,h,noJS,before,first,focused,activated,after,next,anchor,staticScenes:10,iframeBeforeUserStart:false};
 } finally{await c.close()}
}
async function nativeFrame(p,id,name,previous=0){
 await p.waitForFunction(({id,name,previous})=>{
  const c=document.getElementById('cpu');
  return c&&!c.hidden&&c.width>0&&c.height>0&&c.dataset.renderedScene===String(id)&&Number(c.dataset.renderSerial)>previous&&
    document.getElementById('backend')?.textContent==='CPU · Rust/WASM'&&document.getElementById('name')?.textContent===name;
 },{id,name,previous});
 const r=await p.evaluate(async()=>{
  const c=document.getElementById('cpu');const bytes=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const colors=new Set();for(let i=0;i<bytes.length;i+=4)colors.add((bytes[i]<<24)|(bytes[i+1]<<16)|(bytes[i+2]<<8)|bytes[i+3]);
  const sum=await crypto.subtle.digest('SHA-256',bytes);
  return {scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),backend:document.getElementById('backend').textContent,
   name:document.getElementById('name').textContent,w:c.width,h:c.height,uniqueColors:colors.size,
   rgbaSha256:[...new Uint8Array(sum)].map(n=>n.toString(16).padStart(2,'0')).join('')};
 });
 assert(r.uniqueColors>32&&r.serial>previous);
 return r;
}
async function state(p){return p.evaluate(()=>({
 scene:mode,name:document.getElementById('name').textContent,picked:document.getElementById('picked').textContent,
 tree:JSON.parse(studio.scene_tree_json()),camera:{yaw,pitch,zoom,time:t,playing},engine:document.getElementById('engine').value,
 preference:document.getElementById('preset-share-startup').value,backend:document.getElementById('backend').textContent,
 forcedCpu,forcedWebGl2
}))}
async function studioRoute(browser,base,origin,spec,signals){
 const [label,view,w,h,entry,slug,hash,id,name,key]=spec;
 const {c,p}=await context(browser,origin,label,w,h,signals);
 try{
  await p.goto(base+entry+QUERY(slug)+hash,{waitUntil:'load'});
  await p.waitForURL(u=>u.pathname===PREFIX+'studio/'&&u.search===QUERY(slug)&&u.hash===hash);
  // Wait actual first successful render, whether GPU or CPU. No adapter claim.
  await p.waitForFunction(({id,name})=>typeof studio!=='undefined'&&studio&&
   document.getElementById('name')?.textContent===name&&
   [...document.querySelectorAll('canvas')].some(c=>!c.hidden&&c.dataset.renderedScene===String(id)&&Number(c.dataset.renderSerial)>0),
   {id,name});
  const route=await address(p),initial=await state(p);
  assert.equal(initial.forcedCpu,hash==='#cpu');assert.equal(initial.forcedWebGl2,hash==='#webgl2');
  assert.equal(initial.preference,hash==='#cpu'?'cpu':hash==='#webgl2'?'webgl2':'auto');
  assert(!initial.camera.playing);
  const firstBefore=await active(p);assert.equal(firstBefore.tag,'BODY','No initial focus stolen by startup');
  const cpuBefore=hash==='#cpu'?await nativeFrame(p,id,name):null;
  const skip=p.locator('#'+SKIP);
  const count=await skip.count();assert(count<=1);
  await p.keyboard.press('Tab');const first=await active(p);
  let bypass=null,tabPath=[],destination;
  if(count===1){
   assert.equal(first.id,SKIP);assert.equal(first.tag,'BUTTON');assert(first.focusVisible);
   const focused=await access(p,'#'+SKIP);
   await p.keyboard.press('Tab');const header=await active(p);
   assert.equal(header.id,'home-link');assert(header.inHeader);
   await p.keyboard.press('Shift+Tab');const returned=await active(p);assert.equal(returned.id,SKIP);
   const beforeActivation=await address(p),beforeState=await state(p);
   await p.keyboard.press(key);
   destination=await active(p);assert.equal(destination.id,'viewport');
   const afterActivation=await address(p),afterState=await state(p);
   bypass={key,focused,header,returned,beforeActivation,afterActivation,beforeState,afterState};
  }else{
   // V4 actual #cpu starts AFTER the canvas fragment, not at the header.
   // Capture the exact natural path; the independent guard compares every
   // observed route-specific identity, including anonymous controls and
   // the document focus cycle. Never skip or guess the old path.
   tabPath.push(first);const seen=new Set([first.path+'|'+first.documentHasFocus]);
   while(tabPath.length<128&&tabPath.at(-1).id!=='viewport'){
    await p.keyboard.press('Tab');const a=await active(p);tabPath.push(a);
    const k=a.path+'|'+a.documentHasFocus;
    assert(!seen.has(k),'Natural focus repeated before viewport: '+JSON.stringify({label,tabPath}));
    seen.add(k);
   }
   destination=tabPath.at(-1);assert.equal(destination.id,'viewport','Existing viewport not keyboard reachable: '+JSON.stringify({label,tabPath}));
  }
  const afterNavigation=await address(p),afterState=await state(p);
  const destinationAccess=await access(p,'#viewport');
  const cpuAfter=hash==='#cpu'?await nativeFrame(p,id,name):null;
  // Preserve the genuinely available existing engine choice: explicitly
  // select native CPU after non-CPU route proof; no fallback simulation.
  if(hash!=='#cpu')await p.locator('#engine').selectOption('cpu');
  const cpuControl=await nativeFrame(p,id,name);
  // Route probe first; actual keyboard orbit independently on CPU viewport.
  // In non-CPU routes the explicit user backend selector may have focused;
  // click-free DOM focus just for this existing positive control, not first-tab.
  if(hash!=='#cpu')await p.locator('#viewport').focus();
  const orbitBefore=await state(p);await p.keyboard.press('ArrowRight');
  const orbit=await nativeFrame(p,id,name,cpuControl.serial);
  const orbitAfter=await state(p),finalAddress=await address(p);
  assert.notEqual(orbitAfter.camera.yaw,orbitBefore.camera.yaw);
  assert.notEqual(orbit.rgbaSha256,cpuControl.rgbaSha256);
  return {label,view,w,h,entry,slug,hash,id,name,key,route,initial,firstBefore,first,count,tabPath,bypass,destination,destinationAccess,
    afterNavigation,afterState,cpuBefore,cpuAfter,cpuControl,orbitBefore,orbit,orbitAfter,finalAddress};
 } finally{await c.close()}
}
async function noScript(browser,base,origin,signals){
 const {c,p}=await context(browser,origin,'studio-no-js',390,844,signals,true);
 try{
  await p.goto(base+'studio/'+QUERY('physics-sandbox')+'#cpu',{waitUntil:'load'});
  const before=await address(p);
  assert(await p.locator('.no-script').isVisible());
  const notice=await p.locator('.no-script').innerText();
  assert(notice.includes('Enable JavaScript and WebAssembly'));
  const skip=p.locator('#'+SKIP);const count=await skip.count();assert(count<=1);
  const visible=count?await skip.isVisible():false;assert(!visible);
  await p.keyboard.press('Tab');const first=await active(p);
  const after=await address(p);assert.deepEqual(after,before);
  return {before,after,count,visible,first,notice};
 }finally{await c.close()}
}
function target(r){
 const s=r.bypass,a=s?.focused;
 return r.count===1&&r.first.id===SKIP&&r.destination.id==='viewport'&&r.destination.focusVisible&&
   a.fullyVisible&&a.focusVisible&&a.rect.width>=44&&a.rect.height>=44&&a.outlineWidth>=2&&
   a.outlineStyle!=='none'&&a.outlineContrast>=3&&a.outlineParentContrast>=3&&a.textContrast>=4.5&&a.transitionMs===0&&
   r.destinationAccess.focusVisible&&r.destinationAccess.outlineWidth>=2&&
   JSON.stringify(s.beforeActivation)===JSON.stringify(s.afterActivation)&&
   JSON.stringify(s.beforeState)===JSON.stringify(s.afterState);
}
async function main(){
 assert.equal(process.argv.length,6,'Usage: node skip-browser.cjs TEST_SOURCE BUILD_SOURCE PAGES STUDIO_FRESH_BINDING.json');
 const testSource=fs.realpathSync(process.argv[2]),buildSource=fs.realpathSync(process.argv[3]);
 const pages=fs.realpathSync(process.argv[4]),reportPath=fs.realpathSync(process.argv[5]);
 const git=(root,...a)=>execFileSync('git',['-C',root,...a],{maxBuffer:16*1024*1024});
 const commit=git(testSource,'rev-parse','HEAD').toString().trim(),tree=git(testSource,'rev-parse','HEAD^{tree}').toString().trim();
 const buildCommit=git(buildSource,'rev-parse','HEAD').toString().trim(),buildTree=git(buildSource,'rev-parse','HEAD^{tree}').toString().trim();
 const G=/^[0-9a-f]{40}$/,H=/^[0-9a-f]{64}$/;assert([commit,tree,buildCommit,buildTree].every(x=>G.test(x)));
 assert.equal(commit,process.env.GITHUB_SHA,'Actual hosted test checkout pin is required');
 const buildRunId=Number(process.env.GITHUB_RUN_ID),buildAttempt=Number(process.env.GITHUB_RUN_ATTEMPT),buildJob=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(buildRunId)&&buildRunId>0&&Number.isSafeInteger(buildAttempt)&&buildAttempt>0&&/^[A-Za-z0-9_-]+$/.test(buildJob));
 const sr={};
 for(const n of ['apps/site/index.html','apps/site/landing.css','apps/site/landing.js','apps/studio/index.html','scripts/r65-studio-skip/skip-browser.cjs','scripts/r65-studio-skip/verify-skip.py','scripts/r65-studio-skip/old-tab-trace.json']){
  const root=n.startsWith('apps/')?buildSource:testSource;
  const b=getRegular(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));sr[n]=pair(b);
 }
 for(const n of ['index.html','landing.css','landing.js'])assert.deepEqual(getRegular(path.join(pages,n)),getRegular(path.join(buildSource,'apps/site',n)));
 const studio=getRegular(path.join(pages,'studio/index.html'));assert(studio.length<=8*1024*1024&&!studio.includes(Buffer.from('__WASM__')));
 const bb=getRegular(reportPath),binding=JSON.parse(bb);
 assert.equal(binding.schema,'tria-build-input-binding-v1');assert.equal(binding.kind,'studio');assert.equal(binding.mode,'fresh_build');
 const files=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
 assert.equal(sha(Buffer.from(JSON.stringify(files))),binding.inputs.sha256);
 assert(Object.keys(files).length>0&&H.test(binding.embedded_wasm_sha256));
 for(const [n,h] of Object.entries(files))assert.equal(sha(git(buildSource,'show','HEAD:'+n)),h,n);
 assert.deepEqual(binding.outputs,{'dist/Tria-Studio.html':sha(studio)});
 const match=studio.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);assert(match);
 const wasm=require('node:zlib').gunzipSync(Buffer.from(match[1],'base64'),{maxOutputLength:64*1024*1024});assert.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');assert.equal(sha(wasm),binding.embedded_wasm_sha256);
 const pw=require(require.resolve('playwright',{paths:[testSource,__dirname]}));
 const playwright=require(require.resolve('playwright/package.json',{paths:[testSource,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{
  try {
   const u=new URL(req.url,'http://127.0.0.1');
   if(['/favicon.ico',PREFIX+'favicon.ico',PREFIX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
   assert(u.pathname.startsWith(PREFIX));let n=decodeURIComponent(u.pathname.slice(PREFIX.length));if(!n||n.endsWith('/'))n+='index.html';
   const f=path.resolve(pages,n);assert(f.startsWith(pages+path.sep));const b=getRegular(f);const type=MIME[path.extname(f)];assert(type);
   res.writeHead(200,{'Content-Type':type,'Cache-Control':'no-store'}).end(b);
  }catch{res.writeHead(404).end()}
 });
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,base=origin+PREFIX;let browser;
 const signals={errors:[],external:[],http:[]};
 try{
  browser=await pw.chromium.launch({headless:true});
  const out={schema:'tria-r65-studio-skip-v1',scope:'Actual native Studio keyboard bypass and startup route preservation; no GPU availability certification',
   source:{commit,tree,buildCommit,buildTree,buildRunId,buildAttempt,buildJob,files:sr,studio:pair(studio),binding:pair(bb),
     studioInputCount:Object.keys(files).length,studioInputSha256:binding.inputs.sha256,embeddedWasmSha256:binding.embedded_wasm_sha256},
   playwright,browser:browser.version(),landings:[],routes:[],noJS:null,signals};
  for(const [l,w,h] of VIEWS)out.landings.push(await landing(browser,base,origin,'landing-'+l,w,h,signals));
  out.landings.push(await landing(browser,base,origin,'landing-no-js',390,844,signals,true));
  for(const s of ROUTES)out.routes.push(await studioRoute(browser,base,origin,s,signals));
  out.noJS=await noScript(browser,base,origin,signals);
  assert.deepEqual(signals,{errors:[],external:[],http:[]});
  out.targetPassed=out.routes.every(target)&&out.noJS.count===1;
  process.stdout.write(JSON.stringify(out,null,2)+'\n');
  process.exitCode=out.targetPassed?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R65_SKIP_SETUP_OR_CONTROL_FAILURE',e);process.exitCode=2});
module.exports={target};
