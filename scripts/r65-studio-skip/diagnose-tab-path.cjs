// R65 V4 diagnostic ONLY: actual natural Tab paths and separate explicit
// viewport focus/native CPU control. No old/desired classifier or UI changes.
// Uses the exact already-compiled pristine R64 Studio, not a rebuilt/mocked DOM.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {execFileSync}=require('node:child_process'),{createHash}=require('node:crypto');
const H=b=>createHash('sha256').update(b).digest('hex');
const pair=b=>({bytes:b.length,sha256:H(b)});
const BASE='22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b',TREE='932a4155d861d4b64e1c8369b5b5869dfced3be6';
const PREFIX='/tria-rs/',SKIP='studio-skip-viewport';
const ROUTES=[
 ['direct-cpu','desktop',1440,900,'studio/','physics-sandbox','#cpu',5,'6-DOF Physics Sandbox'],
 ['legacy-cpu','mobile',390,844,'','physical-pbr-matrix','#cpu',1,'Physical PBR Matrix'],
 ['legacy-webgl2','desktop',1440,900,'','gltf-pbr-gallery','#webgl2',0,'glTF PBR Gallery'],
 ['direct-auto','mobile',390,844,'studio/','physical-pbr-matrix','',1,'Physical PBR Matrix']
];
const QUERY=slug=>'?scene='+slug+'&keep=opaque%20value';
function regular(p){assert(fs.realpathSync(p)===p&&fs.statSync(p).isFile(),p);return fs.readFileSync(p)}
const git=(root,...a)=>execFileSync('git',['-C',root,...a],{maxBuffer:16*1024*1024});
async function active(p){return p.evaluate(()=>{
 const selector=e=>{
  if(!e||e===document.documentElement)return 'html';
  const siblings=Array.from(e.parentElement?.children||[]).filter(x=>x.localName===e.localName);
  return selector(e.parentElement)+' > '+e.localName+':nth-of-type('+(siblings.indexOf(e)+1)+')';
 };
 const e=document.activeElement;
 return {tag:e.tagName,id:e.id,path:selector(e),tabIndex:e.tabIndex,role:e.getAttribute('role'),
   type:e.getAttribute('type'),href:e.getAttribute('href'),ariaLabel:e.getAttribute('aria-label'),
   text:(e===document.body?'':(e.innerText||e.textContent||'')).trim().slice(0,100),
   focusVisible:e.matches(':focus-visible'),documentHasFocus:document.hasFocus(),
   inHeader:!!e.closest('header'),inViewport:!!e.closest('#viewport')};
})}
async function inventory(p){return p.evaluate(()=>{
 const selector=e=>{
  if(!e||e===document.documentElement)return 'html';
  const siblings=Array.from(e.parentElement?.children||[]).filter(x=>x.localName===e.localName);
  return selector(e.parentElement)+' > '+e.localName+':nth-of-type('+(siblings.indexOf(e)+1)+')';
 };
 const elements=Array.from(document.querySelectorAll('a[href],button,input,select,textarea,summary,[tabindex],iframe,[contenteditable]'));
 return elements.map((e,index)=>{
  const r=e.getBoundingClientRect(),cs=getComputedStyle(e);
  return {index,tag:e.tagName,id:e.id,path:selector(e),tabIndex:e.tabIndex,tabAttribute:e.getAttribute('tabindex'),
   type:e.getAttribute('type'),href:e.getAttribute('href'),role:e.getAttribute('role'),ariaLabel:e.getAttribute('aria-label'),
   text:(e.innerText||e.textContent||'').trim().slice(0,100),disabled:e.matches(':disabled'),
   hiddenAttribute:e.hidden===true,hiddenAncestor:!!e.closest('[hidden]'),inertAncestor:!!e.closest('[inert]'),
   display:cs.display,visibility:cs.visibility,clientRects:e.getClientRects().length,
   rect:{x:r.x,y:r.y,w:r.width,h:r.height},inHeader:!!e.closest('header'),inViewport:!!e.closest('#viewport')};
 });
})}
async function address(p){return p.evaluate(()=>({path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,
 navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin}))}
async function state(p){return p.evaluate(()=>({
 scene:mode,name:document.getElementById('name').textContent,picked:document.getElementById('picked').textContent,
 tree:JSON.parse(studio.scene_tree_json()),camera:{yaw,pitch,zoom,time:t,playing},engine:document.getElementById('engine').value,
 preference:document.getElementById('preset-share-startup').value,backend:document.getElementById('backend').textContent,
 forcedCpu,forcedWebGl2
}))}
async function native(p,id,name,previous=0){
 await p.waitForFunction(({id,name,previous})=>{
  const c=document.getElementById('cpu');
  return c&&!c.hidden&&c.width>0&&c.height>0&&c.dataset.renderedScene===String(id)&&Number(c.dataset.renderSerial)>previous&&
    document.getElementById('backend')?.textContent==='CPU · Rust/WASM'&&document.getElementById('name')?.textContent===name;
 },{id,name,previous},{timeout:90000});
 return p.evaluate(async()=>{
  const c=document.getElementById('cpu'),bytes=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const colors=new Set();for(let i=0;i<bytes.length;i+=4)colors.add((bytes[i]<<24)|(bytes[i+1]<<16)|(bytes[i+2]<<8)|bytes[i+3]);
  const sum=await crypto.subtle.digest('SHA-256',bytes);
  return {scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),name:document.getElementById('name').textContent,
    backend:document.getElementById('backend').textContent,w:c.width,h:c.height,uniqueColors:colors.size,
    rgbaSha256:[...new Uint8Array(sum)].map(n=>n.toString(16).padStart(2,'0')).join('')};
 });
}
async function observe(browser,base,origin,spec,signals){
 const [label,view,w,h,entry,slug,hash,id,name]=spec;
 const row={label,view,w,h,entry,slug,hash,id,name,requested:base+entry+QUERY(slug)+hash,
   route:null,initial:null,inventory:[],viewport:null,skipCount:null,initialFocus:null,initialCpu:null,
   tabs:[],termination:null,afterNatural:null,afterNaturalFocus:null,afterNaturalState:null,afterNaturalCpu:null,
   inventoryAfter:[],positive:null,error:null};
 let c,p;
 try{
  c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',...(w<500?{hasTouch:true,isMobile:true}:{})});
  await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
  p=await c.newPage();p.setDefaultTimeout(90000);
  p.on('pageerror',e=>signals.errors.push({label,kind:'pageerror',message:e.message}));
  p.on('console',m=>{if(m.type()==='error')signals.errors.push({label,kind:'console',message:m.text()})});
  p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({label,url:r.url()})});
  p.on('response',r=>{if(r.status()>=400)signals.http.push({label,url:r.url(),status:r.status()})});
  p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({label,url:r.url(),error:r.failure()?.errorText})});
  await p.goto(row.requested,{waitUntil:'load'});
  await p.waitForURL(u=>u.pathname===PREFIX+'studio/'&&u.search===QUERY(slug)&&u.hash===hash);
  await p.waitForFunction(({id,name})=>typeof studio!=='undefined'&&studio&&document.getElementById('name')?.textContent===name&&
   [...document.querySelectorAll('canvas')].some(c=>!c.hidden&&c.dataset.renderedScene===String(id)&&Number(c.dataset.renderSerial)>0),{id,name});
  row.route=await address(p);row.initial=await state(p);row.inventory=await inventory(p);
  row.viewport=row.inventory.find(x=>x.id==='viewport')||null;
  row.skipCount=await p.locator('#'+SKIP).count();row.initialFocus=await active(p);
  if(hash==='#cpu')row.initialCpu=await native(p,id,name);
  const seen=new Map();
  for(let i=1;i<=128;i++){
   await p.keyboard.press('Tab');
   const a=await active(p);row.tabs.push({step:i,active:a});
   // Record exact actual duplicate location/document focus, not guessed IDs.
   const signature=a.path+'|'+a.documentHasFocus;
   if(a.id==='viewport'){row.termination={reason:'viewport',step:i,firstAt:null};break;}
   if(seen.has(signature)){row.termination={reason:'cycle',step:i,firstAt:seen.get(signature)};break;}
   seen.set(signature,i);
  }
  if(!row.termination)row.termination={reason:'limit',step:128,firstAt:null};
  row.afterNatural=await address(p);row.afterNaturalFocus=await active(p);row.afterNaturalState=await state(p);
  row.inventoryAfter=await inventory(p);
  if(hash==='#cpu')row.afterNaturalCpu=await native(p,id,name);
  // The old natural path is diagnostic; explicit DOM focus is separately
  // labelled and proves only existing interactive native viewport behavior.
  if(hash!=='#cpu')await p.locator('#engine').selectOption('cpu');
  const f=await native(p,id,name),before=await state(p),focusBefore=await active(p);
  await p.locator('#viewport').focus();
  const focused=await active(p);
  await p.keyboard.press('ArrowRight');
  const after=await native(p,id,name,f.serial),afterState=await state(p),afterFocus=await active(p);
  row.positive={method:'explicit existing viewport DOM focus; then real ArrowRight',focusBefore,focused,focusAfter:afterFocus,
   cameraBefore:before,cameraAfter:afterState,cpuBefore:f,cpuAfter:after,addressAfter:await address(p),
   ok:focused.id==='viewport'&&afterFocus.id==='viewport'&&after.uniqueColors>32&&f.uniqueColors>32&&
    after.serial>f.serial&&f.rgbaSha256!==after.rgbaSha256&&before.camera.yaw!==afterState.camera.yaw};
 }catch(e){
  row.error=String(e?.stack||e);
  if(p&&!p.isClosed()){
   try{row.failureFocus=await active(p);}catch{}
   try{row.failureAddress=await address(p);}catch{}
   try{row.failureInventory=await inventory(p);}catch{}
  }
 }finally{if(c)await c.close();}
 return row;
}
async function main(){
 assert.equal(process.argv.length,6,'Usage: node diagnose-tab-path.cjs TEST_SOURCE BUILD_SOURCE PAGES BINDING.json');
 const test=fs.realpathSync(process.argv[2]),source=fs.realpathSync(process.argv[3]),pages=fs.realpathSync(process.argv[4]),bindingPath=fs.realpathSync(process.argv[5]);
 const commit=git(test,'rev-parse','HEAD').toString().trim(),tree=git(test,'rev-parse','HEAD^{tree}').toString().trim();
 assert.equal(commit,process.env.GITHUB_SHA);
 assert.equal(git(source,'rev-parse','HEAD').toString().trim(),BASE);
 assert.equal(git(source,'rev-parse','HEAD^{tree}').toString().trim(),TREE);
 const host={commit,tree,buildCommit:BASE,buildTree:TREE,buildRunId:Number(process.env.GITHUB_RUN_ID),
  buildAttempt:Number(process.env.GITHUB_RUN_ATTEMPT),buildJob:process.env.GITHUB_JOB};
 assert(Number.isSafeInteger(host.buildRunId)&&host.buildRunId>0&&Number.isSafeInteger(host.buildAttempt)&&host.buildAttempt>0);
 const old=regular(path.join(test,'scripts/r65-studio-skip/skip-browser.cjs'));
 assert.equal(H(old),'ef00c170cc7368557774d5a4d8f838d47eb1bcec037b24474db346921b44c55e');
 assert.equal(H(regular(path.join(test,'scripts/r65-studio-skip/verify-skip.py'))),'4b667b72af525c641990d660379881a69062c4e928027bde63ef17bf2cf58fdb');
 const tested={};
 for(const n of ['scripts/r65-studio-skip/skip-browser.cjs','scripts/r65-studio-skip/verify-skip.py',
  'scripts/r65-studio-skip/diagnose-tab-path.cjs','scripts/r65-studio-skip/verify-tab-diagnostic.py']){
  const b=regular(path.join(test,n));assert.deepEqual(b,git(test,'show','HEAD:'+n));tested[n]=pair(b);
 }
 const html=regular(path.join(pages,'studio/index.html')),bb=regular(bindingPath);
 assert.deepEqual(pair(html),{bytes:3297532,sha256:'428fc37041096b53c11691f5efecb0287e79b7bf9a01ab7b878211fdbb98183f'});
 assert.deepEqual(pair(bb),{bytes:25541,sha256:'cab9b6c1d0f54854e0265fa79651f9289d07965581b58453f8df48c3e58b6f30'});
 const binding=JSON.parse(bb);assert.equal(binding.kind,'studio');assert.equal(binding.mode,'fresh_build');
 assert.equal(binding.inputs.sha256,'bb2b425029d943ba6ef5c2e71c3871794b13f2780c7da50b9743128d485dc22e');
 const inputs=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
 assert.equal(H(Buffer.from(JSON.stringify(inputs))),binding.inputs.sha256);assert.equal(Object.keys(inputs).length,215);
 for(const [n,h] of Object.entries(inputs))assert.equal(H(git(source,'show','HEAD:'+n)),h,n);
 assert.deepEqual(binding.outputs,{'dist/Tria-Studio.html':H(html)});
 for(const n of ['index.html','landing.css','landing.js'])assert.deepEqual(regular(path.join(pages,n)),regular(path.join(source,'apps/site',n)));
 const MIME={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.png':'image/png','.webp':'image/webp','.svg':'image/svg+xml','.glb':'model/gltf-binary','.txt':'text/plain; charset=utf-8'};
 const server=http.createServer((req,res)=>{
  try{
   const u=new URL(req.url,'http://127.0.0.1');
   if(['/favicon.ico',PREFIX+'favicon.ico',PREFIX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return;}
   assert(u.pathname.startsWith(PREFIX));let n=decodeURIComponent(u.pathname.slice(PREFIX.length));if(!n||n.endsWith('/'))n+='index.html';
   const f=path.resolve(pages,n);assert(f.startsWith(pages+path.sep));const data=regular(f),type=MIME[path.extname(f)];assert(type);
   res.writeHead(200,{'Content-Type':type,'Cache-Control':'no-store'}).end(data);
  }catch{res.writeHead(404).end();}
 });
 const pw=require(require.resolve('playwright',{paths:[test,__dirname]})),version=require(require.resolve('playwright/package.json',{paths:[test,__dirname]})).version;
 assert.equal(version,'1.62.1');await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,base=origin+PREFIX;
 let browser;const signals={errors:[],external:[],http:[]};
 try{
  browser=await pw.chromium.launch({headless:true});
  const out={schema:'tria-r65-studio-tab-diagnostic-v1',scope:'Diagnostic only: actual finite natural Tab paths and separate explicit native viewport positive, no old/desired claim',
   host,compileOrigin:{runId:51910477125,jobId:160494371844,artifactId:17897727140},
   studio:pair(html),binding:pair(bb),fixturePins:tested,playwright:version,browser:browser.version(),routes:[],signals};
  for(const spec of ROUTES)out.routes.push(await observe(browser,base,origin,spec,signals));
  out.completed=out.routes.every(r=>r.error===null&&r.termination&&r.positive?.ok)&&Object.values(signals).every(x=>x.length===0);
  process.stdout.write(JSON.stringify(out,null,2)+'\n');
  process.exitCode=out.completed?0:2;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok));}
}
main().catch(e=>{console.error('R65_TAB_DIAGNOSTIC_SETUP_FAILURE',e);process.exitCode=2});
