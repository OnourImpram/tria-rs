// R75 test-only: genuine local paired glTF companion import; no product mutation.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=gltf-pbr-gallery&keep=opaque%20value',SKIP='studio-skip-viewport';
const SCOPE='Actual CPU Studio literal local glTF companion admission, atomic invalid pair denial and existing standalone controls';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],NAMES={1:'Physical PBR Matrix',7:'Live Shader Graph'};
const FILES=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r75_local_gltf_pair_tests.rs','scripts/r75-studio-local-pair/pair-browser.cjs','scripts/r75-studio-local-pair/verify-pair.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r75_local_gltf_pair_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r75-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,...(w<500?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();
 if(!noJs)await p.addInitScript(()=>{window.__r75FileSelections=[];document.addEventListener('change',e=>{if(e.target.id==='file')window.__r75FileSelections.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})))},true)});p.setDefaultTimeout(90000);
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

const IDS=['local-pair-import-scope'],LEFT='R75PairRed',RIGHT='R75PairBlue',BIN='R75Geometry.bin';
const SCOPE_TEXT='Open one supported local asset, or a .gltf and its single named .bin companion together. Files stay local. URLs, folders and other sidecars are not supported.';
const OLD_ACCEPT=['.glb','.gltf','.obj','.ply','.hdr','.exr','.ttf','.otf'].sort();
async function state(p){
 const x=await p.evaluate(ids=>{
  const g=id=>document.getElementById(id),scope=g(ids[0]),open=g('open');
  return {scene:mode,name:g('name').textContent,nativeName:studio.selected_name(),tree:JSON.parse(studio.scene_tree_json()),picked:g('picked').textContent,
   history:{undo:studio.can_undo(),redo:studio.can_redo()},camera:{yaw,pitch,zoom,t,playing},engine:g('engine').value,backend:g('backend').textContent,
   address:{path:location.pathname,search:location.search,hash:location.hash,historyLength:history.length,navigationEntries:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},
   selectedTab:document.querySelector('.tabs button[aria-selected=true]').id,skipCount:document.querySelectorAll('#studio-skip-viewport').length,
   exportGlb:{count:document.querySelectorAll('#export-glb').length,ariaDisabled:g('export-glb').getAttribute('aria-disabled'),native:studio.can_export_static_glb()},
   jsonControl:{count:document.querySelectorAll('#export-json').length,ariaLabel:g('export-json').getAttribute('aria-label')},pngCount:document.querySelectorAll('#shot').length,
   target:{counts:ids.map(id=>document.querySelectorAll('#'+id).length),describedBy:open.getAttribute('aria-describedby'),scope:scope?.textContent.trim()??null,scopeVisible:!!scope?.getClientRects().length},
   serial:Number(g('cpu').dataset.renderSerial),sceneSerial:Number(g('cpu').dataset.renderedScene),busy,
   notice:{text:g('notice').textContent.trim(),hidden:g('notice').hidden}};
 },IDS);return {...x,active:await focus(p)};
}
const K=['scene','name','nativeName','tree','picked','history','camera','engine','backend','address','selectedTab','skipCount','exportGlb','jsonControl','pngCount','serial','sceneSerial','busy'];
function stable(a,b){for(const k of K)assert.deepEqual(a[k],b[k],k);assert(!a.busy&&!a.camera.playing&&a.backend==='CPU · Rust/WASM')}
function scope(s,want){
 const t=s.target;
 if(!want)assert.deepEqual(t,{counts:[0],describedBy:null,scope:null,scopeVisible:false});
 else {assert.deepEqual([t.counts,t.describedBy,t.scope],[[1],IDS[0],SCOPE_TEXT]);if(s.selectedTab==='tab-scenes')assert(t.scopeVisible);}
}
function exportsOk(s,glb){assert.deepEqual(s.exportGlb,{count:1,ariaDisabled:String(!glb),native:glb});assert.deepEqual(s.jsonControl,{count:1,ariaLabel:'Download static SceneDocument JSON'});assert.equal(s.pngCount,1);}
function treeSem(s){const nodes=s.tree;assert(nodes.every(n=>Number.isSafeInteger(n.id)&&n.id>=0));assert.equal(new Set(nodes.map(n=>n.id)).size,nodes.length);return nodes.map(({id,...v})=>v)}
function exactTwinTree(s){assert.deepEqual(treeSem(s),[{name:LEFT,depth:0,visible:true,selected:false},{name:RIGHT,depth:0,visible:true,selected:false}]);assert(!s.nativeName&&!s.history.undo&&!s.history.redo&&s.scene===10&&s.picked==='—');}
async function pixels(p,dir,name){
 const r=await p.evaluate(()=>{const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));return {w:c.width,h:c.height,scene:Number(c.dataset.renderedScene),serial:Number(c.dataset.renderSerial),raw:btoa(raw)}});
 const x=Buffer.from(r.raw,'base64');assert.equal(x.length,r.w*r.h*4);assert(x.some((v,i)=>v!==x[i%4]));fs.writeFileSync(path.join(dir,name),x,{flag:'wx'});delete r.raw;return {...r,file:name,...pair(x)};
}
async function doc(p,dir,name){const b=Buffer.from(await p.evaluate(()=>studio.export_scene_json()),'utf8');assert.equal(JSON.parse(b.toString()).version,'1.0.0');fs.writeFileSync(path.join(dir,name),b,{flag:'wx'});return {file:name,...pair(b)};}
const read=(dir,p)=>REG(path.join(dir,p.file));
async function activate(p,view,id){if(view==='mobile')await p.locator('#'+id).tap();else await p.locator('#'+id).click();}
function payload(name,b){return {name,mimeType:name.endsWith('.gltf')?'model/gltf+json':name.endsWith('.glb')?'model/gltf-binary':'application/octet-stream',buffer:b};}
async function choose(p,view,id,files,want){
 const n=await p.evaluate(()=>window.__r75FileSelections.length),pending=p.waitForEvent('filechooser');await activate(p,view,id);const fc=await pending;
 const c=await p.evaluate(()=>{const e=document.getElementById('file');return {accept:e.accept.split(',').sort(),multiple:e.multiple};});
 const f=await focus(p);assert.equal(fc.isMultiple(),c.multiple);
 if(id==='open')assert.deepEqual(c,{accept:want?[...OLD_ACCEPT,'.bin'].sort():OLD_ACCEPT,multiple:want});
 else assert.deepEqual(c,{accept:id==='load-ply'?['.ply']:['.exr','.hdr'],multiple:false});
 await fc.setFiles(files);
 if(files.length){await p.waitForFunction(n=>window.__r75FileSelections.length===n+1,n);
  const selected=await p.evaluate(n=>window.__r75FileSelections[n],n);assert.deepEqual(selected,files.map(x=>({name:x.name,bytes:x.buffer.length})));return {...c,selected,active:f};}
 return {...c,selected:[],active:f};
}
function errorFor(kind,want,notice){
 assert(!notice.hidden&&notice.text.startsWith('Could not load asset: '));
 const t=notice.text.toLowerCase();
 if(kind==='missing'){assert(t.includes(BIN.toLowerCase()));if(want)assert(/choose|select/.test(t)&&t.includes('.bin'));else assert.equal(notice.text,'Could not load asset: missing resource "'+BIN+'"');}
 else if(kind==='wrong')assert(t.includes(BIN.toLowerCase())&&t.includes('wrong.bin'));
 else if(kind==='duplicate'||kind==='extra')assert(t.includes('exactly one .gltf and one .bin'));
 else if(kind==='path'||kind==='url')assert(t.includes('plain local .bin filename'));
 else if(kind==='short')assert(t.includes(BIN.toLowerCase())&&/length|short|truncated|buffer/.test(t));
 else assert.fail(kind);
}
async function success(p,view,dir,files,want,kind,name,eligible){
 const before=await state(p),chooser=await choose(p,view,'open',files,want);
 await p.waitForFunction(({prior,name})=>!busy&&mode===10&&document.getElementById('name').textContent===name&&Number(document.getElementById('cpu').dataset.renderSerial)>prior,{prior:before.serial,name});await waitFrame(p,10,before.serial);await tick(p);
 const after=await state(p);exactTwinTree(after);exportsOk(after,eligible);scope(after,want);assert(after.name===name&&after.serial>before.serial&&!after.busy&&!after.camera.playing);
 assert.deepEqual(after.address,before.address);assert(after.active.documentHasFocus&&after.active.id!=='file');
 return {kind,before,after,chooser,pixels:await pixels(p,dir,view+'-'+kind+'.rgba'),document:await doc(p,dir,view+'-'+kind+'.json')};
}
async function reject(p,view,dir,files,want,kind){
 const before=await state(p),beforePixels=await pixels(p,dir,view+'-'+kind+'-before.rgba'),chooser=await choose(p,view,'open',files,want);
 await p.waitForFunction(()=>!busy&&!document.getElementById('notice').hidden&&document.getElementById('notice').textContent.startsWith('Could not load asset: '));await tick(p);
 const after=await state(p),afterPixels=await pixels(p,dir,view+'-'+kind+'-after.rgba');
 stable(before,after);errorFor(kind,want,after.notice);assert.deepEqual(read(dir,beforePixels),read(dir,afterPixels));assert(after.active.documentHasFocus&&after.active.id!=='file');if(chooser.active.id==='open')assert.equal(after.active.id,'open');
 return {kind,before,after,beforePixels,afterPixels,chooser};
}
async function switchBuiltin(p,view,scene){const prior=(await state(p)).serial,b=p.locator('#choices button').nth(scene);if(view==='mobile')await b.tap();else await b.click();await waitFrame(p,scene,prior);await tick(p)}
async function anchor(p,view){
 await activate(p,view,'tab-tree');assert.equal((await state(p)).selectedTab,'tab-tree');
 const row=p.locator('#tree > [role=treeitem]').filter({hasText:RIGHT});assert.equal(await row.count(),1);
 let prior=(await state(p)).serial;if(view==='mobile')await row.tap();else await row.click();await waitFrame(p,10,prior);
 for(const id of ['hide-selected','undo-edit']){prior=(await state(p)).serial;await activate(p,view,id);await waitFrame(p,10,prior);}
 const left=p.locator('#tree > [role=treeitem]').filter({hasText:LEFT});prior=(await state(p)).serial;if(view==='mobile')await left.tap();else await left.click();await waitFrame(p,10,prior);await tick(p);
 const s=await state(p);assert.equal(s.nativeName,LEFT);assert.deepEqual(s.history,{undo:false,redo:true});assert.equal(s.tree.find(n=>n.name===LEFT).selected,true);return s;
}
async function specialty(p,view,dir,want,id){
 const b=await state(p),bp=await pixels(p,dir,view+'-'+id+'-before.rgba'),c=await choose(p,view,id,[],want);await tick(p);
 const a=await state(p),ap=await pixels(p,dir,view+'-'+id+'-after.rgba');stable(b,a);assert.deepEqual(read(dir,bp),read(dir,ap));return {id,before:b,after:a,beforePixels:bp,afterPixels:ap,chooser:c};
}
async function lane(browser,origin,dir,v,signals,f){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals);let downloads=0;p.on('download',()=>downloads++);
 try{
  await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});await waitFrame(p,0);await tick(p);
  const cold=await state(p),want=cold.target.counts[0]===1;scope(cold,want);exportsOk(cold,false);assert(cold.active.tag==='BODY'&&!cold.camera.playing);
  await p.keyboard.press('Tab');const first=await focus(p);assert(first.id===SKIP&&first.focusVisible);
  await p.keyboard.press(view==='desktop'?'Enter':'Space');const viewport=await focus(p);assert.equal(viewport.id,'viewport');
  const glb=payload('r75-embedded.glb',f.glb),emb=payload('r75-embedded.gltf',f.emb),ext=payload('r75-paired.gltf',f.ext),bin=payload(BIN,f.bin);
  const twin=await success(p,view,dir,[glb],want,'twin','r75-embedded.glb',true);
  const anchorState=await anchor(p,view),denied=[];
  denied.push(await reject(p,view,dir,[ext],want,'missing'));
  const pairs=[];
  if(want){
   denied.push(await reject(p,view,dir,[ext,payload('wrong.bin',f.bin)],want,'wrong'));
   denied.push(await reject(p,view,dir,[ext,bin,bin],want,'duplicate'));
   denied.push(await reject(p,view,dir,[ext,bin,payload('extra.bin',f.bin)],want,'extra'));
   const uri=(n)=>payload('r75-paired.gltf',Buffer.from(f.ext.toString().replace('"R75Geometry.bin"',JSON.stringify(n))));
   denied.push(await reject(p,view,dir,[uri('../'+BIN),bin],want,'path'));
   denied.push(await reject(p,view,dir,[uri('https://example.invalid/'+BIN),bin],want,'url'));
   denied.push(await reject(p,view,dir,[ext,payload(BIN,f.bin.subarray(0,f.bin.length-1))],want,'short'));
   for(const [kind,files] of [['pair-forward',[ext,bin]],['pair-reverse',[bin,ext]]]){
    pairs.push(await success(p,view,dir,files,want,kind,'r75-paired.gltf',false));
   }
  }
  const embedded=await success(p,view,dir,[emb],want,'embedded','r75-embedded.gltf',false);
  const recovery=await success(p,view,dir,[glb],want,'recovery','r75-embedded.glb',true);
  for(const row of [...pairs,embedded,recovery]){
   assert.deepEqual(read(dir,row.pixels),read(dir,twin.pixels));
   assert.deepEqual(read(dir,row.document),read(dir,twin.document));
  }
  await activate(p,view,'tab-inspector');const hdr=await specialty(p,view,dir,want,'load-hdr');
  await activate(p,view,'tab-scenes');await switchBuiltin(p,view,6);const ply=await specialty(p,view,dir,want,'load-ply');
  assert.equal(downloads,0);
  return {view,w,h,want,cold,first,viewport,twin,anchor:anchorState,denied,pairs,embedded,recovery,specialty:[hdr,ply],downloadCount:downloads};
 }finally{await c.close()}
}
async function noJS(browser,origin,v,signals){
 const [view,w,h]=v,{c,p}=await context(browser,origin,view,w,h,signals,true);
 try{await p.goto(origin+PFX+'studio/'+Q+'#cpu',{waitUntil:'load'});return await p.evaluate(({view,w,h,id})=>({view,w,h,count:document.querySelectorAll('#'+id).length,scope:document.getElementById(id)?.textContent.trim()??null,describedBy:document.getElementById('open').getAttribute('aria-describedby'),skipHidden:document.getElementById('studio-skip-viewport').hidden,noscript:document.querySelector('.no-script').textContent.trim()}),{view,w,h,id:IDS[0]})}finally{await c.close()}
}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,oracleDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(oracleDir,'oracle.json')),o=JSON.parse(oracle),f={ext:REG(path.join(oracleDir,'r75-paired.gltf')),bin:REG(path.join(oracleDir,BIN)),emb:REG(path.join(oracleDir,'r75-embedded.gltf')),glb:REG(path.join(oracleDir,'r75-embedded.glb'))};
 assert.equal(o.schema,'tria-r75-native-local-pair-oracle-v1');assert(o.missingResource&&o.shortCompanionDenied&&o.studioBinaryOnlyExportRetained);
 const pw=require(require.resolve('playwright',{paths:[T,__dirname]})),playwright=require(require.resolve('playwright/package.json',{paths:[T,__dirname]})).version;assert.equal(playwright,'1.62.1');
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end()}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
 try{browser=await pw.chromium.launch({headless:true});const lanes=[],noJs=[];for(const v of VIEWS)lanes.push(await lane(browser,origin,dir,v,signals,f));for(const v of VIEWS)noJs.push(await noJS(browser,origin,v,signals));
 const want=lanes.every(x=>x.want);assert(want||lanes.every(x=>!x.want),'mixed local-pair UI');
 process.stdout.write(JSON.stringify({schema:'tria-r75-studio-local-pair-v1',scope:SCOPE,source,oracle:pair(oracle),fixtures:Object.fromEntries(Object.entries(f).map(([k,b])=>[k,pair(b)])),playwright,browser:browser.version(),lanes,noJs,signals,targetPassed:want},null,2)+'\n');process.exitCode=want?0:1;
 }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
}
if(require.main===module)main().catch(e=>{console.error('R75_LOCAL_PAIR_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
