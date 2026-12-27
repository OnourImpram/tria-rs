// R77 test-only actual Studio shader ordinal editor.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const sha=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:sha(b)});
const PFX='/tria-rs/',Q='?scene=live-shader-graph&keep=opaque%20value',SCOPE='Actual CPU Studio canonical shader graph authoring and retained native WGSL; no GPU shader execution claim';
const VIEWS=[['desktop',1440,900],['mobile',390,844]],PRESETS=[[0,'hologram'],[4,'dissolve'],[6,'waves']];
const FILES=['apps/studio/index.html','apps/studio/node_editor.js','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r77_shader_editor_tests.rs','scripts/r77-studio-shader-editor/shader-editor-browser.cjs','scripts/r77-studio-shader-editor/verify-shader-editor.py'];
const REG=p=>{assert(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:16*1024*1024});
function provenance(T,B,P,bp,op){
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 assert.equal(commit,process.env.GITHUB_SHA);assert([commit,tree,buildCommit,buildTree].every(x=>/^[a-f0-9]{40}$/.test(x)));
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 assert(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const n of FILES){const root=(n.startsWith('apps/')&&!n.endsWith('r77_shader_editor_tests.rs'))?B:T,b=REG(path.join(root,n));assert.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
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
 const ob=REG(op),origin=JSON.parse(ob);assert.equal(origin.schema,'tria-r77-studio-build-origin-v1');
 assert.deepEqual(origin.source,{commit:buildCommit,tree:buildTree});assert.deepEqual(origin.studio,built);
 if(origin.mode==='reused_verified_main_pages')assert.notEqual(origin.compileOrigin.runId,runId);
 else {assert.equal(origin.mode,'fresh_for_observation');assert.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {commit,tree,buildCommit,buildTree,runId,attempt,job,files,built,origin:pair(ob)};
}

async function context(browser,origin,view,w,h,signals,noJs=false){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',javaScriptEnabled:!noJs,acceptDownloads:true,...(w<500?{hasTouch:true,isMobile:true}:{})});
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
async function tick(p){await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))}
async function waitFrame(p,previous=0){await p.waitForFunction(previous=>typeof studio!=='undefined'&&studio&&mode===7&&document.getElementById('cpu').dataset.renderedScene==='7'&&Number(document.getElementById('cpu').dataset.renderSerial)>previous&&document.getElementById('backend').textContent==='CPU · Rust/WASM',previous)}
async function state(p){return p.evaluate(()=>{
 const g=id=>document.getElementById(id),m=g('node-editor-mount'),svg=m.querySelector('svg');
 const boxes=[...(svg?.querySelectorAll('g[transform]')??[])].map(n=>({label:n.querySelector('text')?.textContent??'',sub:n.querySelectorAll('text')[1]?.textContent??'',transform:n.getAttribute('transform'),output:n.querySelectorAll('circle')[1]?.getAttribute('fill')==='#3ecf8e',nodeIndex:n.getAttribute('data-node-index')}));
 const wires=[...(svg?.querySelectorAll('path')??[])].map(n=>({d:n.getAttribute('d'),source:n.getAttribute('data-source-node'),target:n.getAttribute('data-target-node')}));
 const a=document.activeElement;return {graph:studio.shader_graph_json(),wgsl:studio.shader_wgsl(),display:g('wgsl-code').textContent,info:JSON.parse(studio.shader_info_json()),meta:g('shader-meta').textContent,stage:g('shader-stage').textContent,preset:g('shader-preset').value,scene:mode,playing,t,yaw,pitch,zoom,serial:Number(g('cpu').dataset.renderSerial),engine:g('engine').value,backend:g('backend').textContent,tree:JSON.parse(studio.scene_tree_json()),nativeName:studio.selected_name(),undo:studio.can_undo(),redo:studio.can_redo(),address:{path:location.pathname,search:location.search,hash:location.hash,history:history.length,nav:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin},boxes,wires,pickerCount:m.querySelectorAll('select[aria-label="Shader graph node"]').length,pickerValue:m.querySelector('select[aria-label="Shader graph node"]')?.value??null,numberInputs:[...m.querySelectorAll('input[type=number]')].map(x=>({label:x.getAttribute('aria-label')??x.labels?.[0]?.textContent??'',value:x.value})),active:{tag:a.tagName,id:a.id,label:a.getAttribute('aria-label'),focusVisible:a.matches(':focus-visible'),documentHasFocus:document.hasFocus()},hint:m.innerText};
 })}
function sameStable(a,b){for(const k of ['scene','playing','t','yaw','pitch','zoom','engine','backend','tree','nativeName','undo','redo','address'])assert.deepEqual(a[k],b[k],k)}
function equalSource(a,b){assert.equal(a.graph,b.graph);assert.equal(a.wgsl,b.wgsl);assert.equal(a.display,b.display)}
async function capture(p,dir,stem){const s=await state(p),f=await p.evaluate(()=>{
 const c=document.getElementById('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let raw='';for(let i=0;i<b.length;i+=16384)raw+=String.fromCharCode(...b.subarray(i,i+16384));return {w:c.width,h:c.height,serial:Number(c.dataset.renderSerial),raw:btoa(raw)};
 });const b=Buffer.from(f.raw,'base64');delete f.raw;assert.equal(b.length,f.w*f.h*4);assert(b.some((x,i)=>x!==b[i%4]));const files={};for(const [ext,bytes] of [['rgba',b],['json',Buffer.from(s.graph)],['wgsl',Buffer.from(s.wgsl)]]){const file=stem+'.'+ext;fs.writeFileSync(path.join(dir,file),bytes,{flag:'wx'});files[ext]={file,...pair(bytes)}}assert.equal(s.wgsl,s.display);return {state:s,pixels:f,files}}
function matches(c,name,native){assert.equal(c.state.graph,native[name].graph.toString());assert.equal(c.state.wgsl,native[name].wgsl.toString())}
async function setPreset(p,i){const before=await state(p);if(before.preset!==String(i)){await p.locator('#shader-preset').selectOption(String(i));await waitFrame(p,before.serial)}await tick(p)}
async function copyAndDownload(p,dir,stem,c){const source=c.state.wgsl;await p.locator('#copy-wgsl').press('Enter');await p.waitForFunction(()=>document.getElementById('shader-copy-status').textContent.includes('Copied generated WGSL'));const clipboard=await p.evaluate(()=>navigator.clipboard.readText());assert.equal(clipboard,source);const ev=p.waitForEvent('download');await p.locator('#download-wgsl').press('Enter');const item=await ev;assert.equal(await item.failure(),null);assert.equal(item.suggestedFilename(),'tria-generated.wgsl');const file=stem+'-download.wgsl';await item.saveAs(path.join(dir,file));const b=fs.readFileSync(path.join(dir,file));assert.equal(b.toString(),source);return {file,...pair(b),name:item.suggestedFilename(),clipboard:pair(Buffer.from(clipboard))}}
async function selectNode(p,n){const picker=p.getByRole('combobox',{name:'Shader graph node',exact:true});assert.equal(await picker.count(),1);await picker.focus();await picker.press('Home');for(let i=0;i<n;i++)await picker.press('ArrowDown');assert.equal(await picker.inputValue(),String(n));const s=await state(p);assert(s.active.focusVisible&&s.active.documentHasFocus);return s.active}
async function apply(p,labels,values,valid){const m=p.locator('#node-editor-mount'),before=await state(p);for(let i=0;i<labels.length;i++){const field=m.getByLabel(labels[i],{exact:true});assert.equal(await field.count(),1);await field.fill(values[i])}const button=m.getByRole('button',{name:'Apply',exact:true});assert.equal(await button.count(),1);await button.press('Enter');if(valid)await waitFrame(p,before.serial);await tick(p);return state(p)}
async function noJs(browser,origin,url,view,w,h,signals){const {p,c}=await context(browser,origin,view,w,h,signals,true);try{await p.goto(url,{waitUntil:'load'});return {view,w,h,shaderHidden:await p.locator('#ctx-shader').isHidden(),generated:await p.locator('#wgsl-code').textContent(),editorChildren:await p.locator('#node-editor-mount > *').count(),copyVisible:await p.locator('#copy-wgsl').isVisible(),downloadVisible:await p.locator('#download-wgsl').isVisible()}}finally{await c.close()}}
async function lane(browser,origin,url,view,w,h,signals,native,dir){const {p,c}=await context(browser,origin,view,w,h,signals);try{
 await c.grantPermissions(['clipboard-read','clipboard-write'],{origin});
 await p.goto(url,{waitUntil:'load'});await waitFrame(p);await tick(p);
 const pre=await state(p);assert(pre.scene===7&&!pre.playing);
 await p.keyboard.press('Tab');assert.equal((await state(p)).active.id,'studio-skip-viewport');await p.keyboard.press(view==='desktop'?'Enter':'Space');assert.equal((await state(p)).active.id,'viewport');
 const rows=[];
 for(const [i,name] of PRESETS){await setPreset(p,i);const b=await capture(p,dir,view+'-'+name+'-before');matches(b,name,native);const download=await copyAndDownload(p,dir,view+'-'+name,b);await p.locator('#node-editor-mount').getByRole('button',{name:'Reset Layout',exact:true}).press('Enter');await tick(p);const reset=await capture(p,dir,view+'-'+name+'-reset');equalSource(b.state,reset.state);sameStable(b.state,reset.state);assert.equal(b.files.rgba.sha256,reset.files.rgba.sha256);rows.push({i,name,b,reset,download})}
 await setPreset(p,0);const fresh=await capture(p,dir,view+'-fresh-hologram');matches(fresh,'hologram',native);
 const want=fresh.state.pickerCount===1&&fresh.state.boxes.every((b,i)=>b.label.startsWith('#'+i+' '))&&new Set(fresh.state.boxes.map(b=>b.transform)).size===21;
 const gs=p.locator('#node-editor-mount svg g[transform]');assert.equal(await gs.count(),21);
 const edits=[];let pointer;
 if(want){
  const pick=await selectNode(p,2);assert.equal(pick.tag,'SELECT');await apply(p,['Value'],['12'],true);const c1=await capture(p,dir,view+'-scalar');sameStable(fresh.state,c1.state);matches(c1,'scalar',native);edits.push({name:'scalar',pick,capture:c1});
  await apply(p,['Value'],['18'],true);const c2=await capture(p,dir,view+'-scalar-restore');matches(c2,'restored',native);edits.push({name:'scalar-restore',capture:c2});
  await gs.nth(15).click();await tick(p);pointer=await state(p);assert.equal(await p.getByRole('combobox',{name:'Shader graph node',exact:true}).inputValue(),'15');equalSource(c2.state,pointer);sameStable(c2.state,pointer);
  await apply(p,['X','Y','Z'],['0.25','0.5','0.75'],true);const c3=await capture(p,dir,view+'-vector');matches(c3,'vector',native);sameStable(fresh.state,c3.state);edits.push({name:'vector',capture:c3});
  await apply(p,['X','Y','Z'],['1e39','0.5','0.75'],false);const den=await capture(p,dir,view+'-denied');equalSource(c3.state,den.state);sameStable(c3.state,den.state);assert.equal(c3.state.serial,den.state.serial);assert.equal(c3.files.rgba.sha256,den.files.rgba.sha256);assert(/reject|finite|range|invalid/i.test(den.state.hint));edits.push({name:'denied',capture:den});
  await apply(p,['X','Y','Z'],['0.96','0.62','0.16'],true);const c4=await capture(p,dir,view+'-vector-restore');matches(c4,'restored',native);sameStable(fresh.state,c4.state);edits.push({name:'vector-restore',capture:c4});
 }else{
  assert.equal(fresh.state.pickerCount,0);assert(fresh.state.boxes.every(b=>b.label.startsWith('#undefined ')));assert.equal(new Set(fresh.state.boxes.map(b=>b.transform)).size,1);assert.equal(fresh.state.wires.length,0);
  await gs.last().click();await tick(p);pointer=await state(p);equalSource(fresh.state,pointer);sameStable(fresh.state,pointer);assert.equal(await p.locator('#node-editor-mount input[type=number]').count(),0);
 }
 const end=await capture(p,dir,view+'-end');sameStable(fresh.state,end.state);matches(end,'restored',native);
 return {view,w,h,want,rows,fresh,pointer,edits,end};
 }finally{await c.close()}}
async function main(){
 assert.equal(process.argv.length,9);const [T,B,P,bp,op,nativeDir]=process.argv.slice(2,8).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[8]);assert(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),oracle=REG(path.join(nativeDir,'oracle.json')),native={};for(const n of ['hologram','dissolve','waves','scalar','vector','restored'])native[n]={graph:REG(path.join(nativeDir,n+'.json')),wgsl:REG(path.join(nativeDir,n+'.wgsl'))};
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}assert.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(REG(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/'+Q+'#cpu',signals={errors:[],external:[],http:[]};
 const {chromium}=require('playwright');let browser;
 try{browser=await chromium.launch({headless:true,args:['--no-sandbox']});const lanes=[],controls=[];
 for(const [v,w,h] of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,native,dir));
 for(const [v,w,h] of VIEWS)controls.push(await noJs(browser,origin,url,v,w,h,signals));
 assert.deepEqual(signals,{errors:[],external:[],http:[]});assert(lanes.every(x=>x.want===lanes[0].want));const targetPassed=lanes.every(x=>x.want===true);
 console.log(JSON.stringify({schema:'tria-r77-studio-shader-editor-v1',scope:SCOPE,targetPassed,source,oracle:pair(oracle),browser:browser.version(),playwright:require('playwright/package.json').version,lanes,noJs:controls,signals},null,2));
 if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=2});
