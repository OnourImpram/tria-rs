// Supplemental R65 desired-only native browser proof. The formal V5/V6
// runner and independent comparator remain separate and run first.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PREFIX='/tria-rs/',SKIP='studio-skip-viewport';
const ROUTES=[
 ['direct-cpu',1440,900,'studio/','physics-sandbox','#cpu',5,'6-DOF Physics Sandbox','Enter'],
 ['legacy-cpu',390,844,'','physical-pbr-matrix','#cpu',1,'Physical PBR Matrix','Space'],
 ['legacy-webgl2',1440,900,'','gltf-pbr-gallery','#webgl2',0,'glTF PBR Gallery','Enter'],
 ['direct-auto',390,844,'studio/','physical-pbr-matrix','',1,'Physical PBR Matrix','Space']
];
const SCOPE='Actual single native Studio bypass identity, sequential focus and external control focus retention';
const MIME={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.png':'image/png','.webp':'image/webp','.svg':'image/svg+xml','.glb':'model/gltf-binary','.txt':'text/plain; charset=utf-8'};
const getRegular=p=>{assert(fs.realpathSync(p)===p&&fs.statSync(p).isFile(),p);return fs.readFileSync(p)};
const git=(root,...a)=>execFileSync('git',['-C',root,...a],{maxBuffer:16*1024*1024});
async function address(p){return p.evaluate(()=>({path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,
 navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin}))}
async function active(p){return p.evaluate(()=>({id:document.activeElement.id,tag:document.activeElement.tagName,
 focusVisible:document.activeElement.matches(':focus-visible'),documentHasFocus:document.hasFocus()}))}
async function place(p,handle){return p.evaluate(e=>{
 const style=getComputedStyle(e);
 return {same:document.getElementById('studio-skip-viewport')===e,count:document.querySelectorAll('#studio-skip-viewport').length,
  tag:e.tagName,type:e.type,text:e.textContent.trim(),parent:e.parentElement===document.body?'BODY':e.parentElement.id,
  beforeHeader:e.nextElementSibling===document.querySelector('header'),afterCPU:e.previousElementSibling===document.getElementById('cpu'),
  hidden:e.hidden,position:style.position,opacity:style.opacity,pointerEvents:style.pointerEvents,clipPath:style.clipPath};
},handle)}
async function shot(p,h){return {address:await address(p),active:await active(p),placement:await place(p,h)}}
async function waitNative(p,id,name,onlyCpu=false){
 await p.waitForFunction(({id,name,onlyCpu})=>typeof studio!=='undefined'&&studio&&
  document.getElementById('name')?.textContent===name&&
  [...document.querySelectorAll('canvas')].some(c=>!c.hidden&&c.dataset.renderedScene===String(id)&&Number(c.dataset.renderSerial)>0&&(!onlyCpu||c.id==='cpu'&&document.getElementById('backend').textContent==='CPU · Rust/WASM')),{id,name,onlyCpu});
}
async function cpuFrame(p,id,name){
 await waitNative(p,id,name,true);
 return p.evaluate(async()=>{
  const c=document.getElementById('cpu'),bytes=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const colors=new Set();for(let i=0;i<bytes.length;i+=4)colors.add((bytes[i]<<24)|(bytes[i+1]<<16)|(bytes[i+2]<<8)|bytes[i+3]);
  const sum=await crypto.subtle.digest('SHA-256',bytes);
  return {scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),backend:document.getElementById('backend').textContent,
   name:document.getElementById('name').textContent,w:c.width,h:c.height,uniqueColors:colors.size,
   rgbaSha256:[...new Uint8Array(sum)].map(n=>n.toString(16).padStart(2,'0')).join('')};
 });
}
async function external(p,h,id,name){
 // Real browser pointer click on the live canvas, followed by an ordinary
 // native keyboard selection of the last backend option, CPU. The change
 // may be a no-op on forced CPU, but focus must remain on the native control.
 const target=p.locator('#viewport canvas:not([hidden])');assert.equal(await target.count(),1);
 const canvas=await target.getAttribute('id');assert(['cpu','gpu'].includes(canvas));
 await target.click({position:{x:60,y:100}});
 const pointer=await shot(p,h);assert.equal(pointer.active.id,'viewport');
 const engine=p.locator('#engine'),beforeEngine=await engine.inputValue();
 await engine.press('End');assert.equal(await engine.inputValue(),'cpu');
 const frame=await cpuFrame(p,id,name);assert(frame.uniqueColors>32);
 const backend=await shot(p,h);assert.equal(backend.active.id,'engine');
 return {canvas,pointer,beforeEngine,afterEngine:await engine.inputValue(),backend,frame};
}
async function route(browser,base,origin,spec,signals,cold=false){
 const [label,w,h,entry,slug,hash,id,name,key]=spec;
 const context=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',...(w<500?{hasTouch:true,isMobile:true}:{})});
 await context.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await context.newPage();p.setDefaultTimeout(90000);
 const signalLabel=cold?label+'-cold-external':label;
 p.on('pageerror',e=>signals.errors.push({label:signalLabel,kind:'pageerror',message:e.message}));
 p.on('console',m=>{if(m.type()==='error')signals.errors.push({label:signalLabel,kind:'console',message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({label:signalLabel,url:r.url()})});
 p.on('response',r=>{if(r.status()>=400)signals.http.push({label:signalLabel,url:r.url(),status:r.status()})});
 p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({label:signalLabel,url:r.url(),error:r.failure()?.errorText})});
 try{
  const q='?scene='+slug+'&keep=opaque%20value';
  await p.goto(base+entry+q+hash,{waitUntil:'load'});
  await p.waitForURL(u=>u.pathname===PREFIX+'studio/'&&u.search===q&&u.hash===hash);
  await waitNative(p,id,name);
  const skip=p.locator('#'+SKIP);assert.equal(await skip.count(),1);
  const handle=await skip.elementHandle();assert(handle);
  const initial=await shot(p,handle);assert.equal(initial.active.tag,'BODY');
  const supportsMoveBefore=await p.evaluate(()=>typeof document.body.moveBefore==='function');
  if(cold)return {label,w,h,cold,supportsMoveBefore,initial,external:await external(p,handle,id,name)};
  await p.keyboard.press('Tab');const first=await shot(p,handle);assert.equal(first.active.id,SKIP);
  await p.keyboard.press('Tab');const header=await shot(p,handle);assert.equal(header.active.id,'home-link');
  await p.keyboard.press('Shift+Tab');const returned=await shot(p,handle);assert.equal(returned.active.id,SKIP);
  await p.keyboard.press(key);const viewport=await shot(p,handle);assert.equal(viewport.active.id,'viewport');
  await p.keyboard.press('Tab');const afterViewport=await shot(p,handle);assert.equal(afterViewport.active.id,'play');
  await p.keyboard.press('Shift+Tab');const backViewport=await shot(p,handle);assert.equal(backViewport.active.id,'viewport');
  return {label,w,h,cold,supportsMoveBefore,key,initial,first,header,returned,viewport,afterViewport,backViewport,
   external:await external(p,handle,id,name)};
 }finally{await context.close()}
}
async function main(){
 assert.equal(process.argv.length,7,'Usage: node skip-desired-browser.cjs TEST_SOURCE BUILD_SOURCE PAGES BINDING BASE_RAW');
 const [test,build,pages,bindingPath,baseRawPath]=process.argv.slice(2).map(v=>fs.realpathSync(v));
 const br=getRegular(baseRawPath),prior=JSON.parse(br),pin=prior.source;
 assert(prior.targetPassed===true&&prior.routes.length===4&&prior.scope==='Actual native Studio keyboard bypass and startup route preservation; no GPU availability certification');
 assert.equal(pin.commit,process.env.GITHUB_SHA);
 assert.equal(pin.commit,git(test,'rev-parse','HEAD').toString().trim());assert.equal(pin.tree,git(test,'rev-parse','HEAD^{tree}').toString().trim());
 assert.equal(pin.buildCommit,git(build,'rev-parse','HEAD').toString().trim());assert.equal(pin.buildTree,git(build,'rev-parse','HEAD^{tree}').toString().trim());
 assert.equal(pin.buildRunId,Number(process.env.GITHUB_RUN_ID));assert.equal(pin.buildAttempt,Number(process.env.GITHUB_RUN_ATTEMPT));assert.equal(pin.buildJob,process.env.GITHUB_JOB);
 assert.deepEqual(pin.studio,pair(getRegular(path.join(pages,'studio/index.html'))));assert.deepEqual(pin.binding,pair(getRegular(bindingPath)));
 const files={};
 for(const n of ['scripts/r65-studio-skip/skip-desired-browser.cjs','scripts/r65-studio-skip/verify-skip-desired.py']){
   const data=getRegular(path.join(test,n));assert.deepEqual(data,git(test,'show','HEAD:'+n));files[n]=pair(data);
 }
 const pw=require(require.resolve('playwright',{paths:[test,__dirname]}));
 const playwright=require(require.resolve('playwright/package.json',{paths:[test,__dirname]})).version;assert.equal(playwright,prior.playwright);
 const server=http.createServer((req,res)=>{
  try{
   const u=new URL(req.url,'http://127.0.0.1');
   if(['/favicon.ico',PREFIX+'favicon.ico',PREFIX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
   assert(u.pathname.startsWith(PREFIX));let n=decodeURIComponent(u.pathname.slice(PREFIX.length));if(!n||n.endsWith('/'))n+='index.html';
   const f=path.resolve(pages,n);assert(f.startsWith(pages+path.sep));const b=getRegular(f);assert(MIME[path.extname(f)]);
   res.writeHead(200,{'Content-Type':MIME[path.extname(f)],'Cache-Control':'no-store'}).end(b);
  }catch{res.writeHead(404).end()}
 });
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,base=origin+PREFIX,signals={errors:[],external:[],http:[]};
 let browser;
 try{
  browser=await pw.chromium.launch({headless:true});assert.equal(browser.version(),prior.browser);
  const out={schema:'tria-r65-studio-skip-desired-v1',scope:SCOPE,source:pin,baseRaw:pair(br),files,playwright,browser:browser.version(),routes:[],coldExternal:[],signals};
  for(const spec of ROUTES)out.routes.push(await route(browser,base,origin,spec,signals));
  for(const spec of ROUTES.slice(0,2))out.coldExternal.push(await route(browser,base,origin,spec,signals,true));
  assert.deepEqual(signals,{errors:[],external:[],http:[]});
  process.stdout.write(JSON.stringify(out,null,2)+'\n');
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R65_SKIP_DESIRED_SUPPLEMENTAL_FAILURE',e);process.exitCode=2});
