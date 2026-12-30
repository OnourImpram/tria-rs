// Test-only, actual Studio controls; source/build roots may differ only with explicit verified origin.
'use strict';
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{gunzipSync}=require('node:zlib'),{execFileSync}=require('node:child_process');
const H=b=>createHash('sha256').update(b).digest('hex'),pair=b=>({bytes:b.length,sha256:H(b)});
const REG=p=>{A(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...args)=>execFileSync('git',['-C',r,...args],{maxBuffer:16*1024*1024});
const ROOT='R100Branch',CHILD='R100Child',PEER='R100Peer',ASSET='r100-redo-selection.glb';
const PFX='/tria-rs/',URLPATH=PFX+'studio/?scene=gltf-pbr-gallery&keep=opaque%20value#cpu';
const VIEWS=[['desktop',1440,900],['mobile',390,844]];
const WIRE_SHA='396154f1a756e4696fa01c5cfd62785a9bc0502dca780458c9d9e4cd14561b17';
const fixture='scripts/r100-studio-redo-selection/fixture.glb';
const testFiles=[fixture,'scripts/r100-studio-redo-selection/fixture.sha256','scripts/r100-studio-redo-selection/write_fixture.py','scripts/r100-studio-redo-selection/browser.cjs','scripts/r100-studio-redo-selection/verify.py','apps/studio/src/r100_redo_selection_tests.rs'];
const sourceFiles=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria-extras/src/history.rs','crates/tria-extras/src/gizmo.rs'];
const BASE='cbb08792f5fd235deb08765d616d39da9b6d7da5',BASE_TREE='17cec5b0d434d328a4d15879d3483603a9ee7715';
const NATIVE=testFiles.at(-1),LIB='apps/studio/src/lib.rs';
const REGISTRATION=Buffer.from('\n#[cfg(test)]\nmod r100_redo_selection_tests;\n');
const OLD_DIFF=['A\t'+NATIVE,'A\t'+fixture,'M\t'+LIB].sort();
function oldTestOnly(T,B,H){
 A.deepEqual(git(T,'rev-list','--parents','-n','1','HEAD').toString().trim().split(' ').slice(1),[BASE]);
 const diff=git(T,'diff','--name-status','--no-renames',BASE,'HEAD').toString().trim().split('\n').sort();A.deepEqual(diff,OLD_DIFF);
 for(const n of [NATIVE,fixture])A.deepEqual(git(T,'show','HEAD:'+n),git(H,'show','HEAD:'+n),n);
 const l=git(T,'show','HEAD:'+LIB);A.deepEqual(l,Buffer.concat([git(B,'show','HEAD:'+LIB),REGISTRATION]));
 return {diff,registration:pair(l),native:pair(git(T,'show','HEAD:'+NATIVE)),fixture:pair(git(T,'show','HEAD:'+fixture))};
}

function provenance(T,B,Hroot,P,bp,op) {
 const [commit,tree]=git(T,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [buildCommit,buildTree]=git(B,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 const [hostCommit,hostTree]=git(Hroot,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');
 A([commit,tree,buildCommit,buildTree,hostCommit,hostTree].every(v=>/^[a-f0-9]{40}$/.test(v)));
 A.equal(hostCommit,process.env.GITHUB_SHA);
 const runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 A(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 const files={};for(const [root,names]of [[Hroot,testFiles],[B,sourceFiles]]) {
  A.equal(git(root,'status','--porcelain','--untracked-files=no').length,0);
  for(const n of names){const b=REG(path.join(root,n));A.deepEqual(b,git(root,'show','HEAD:'+n));files[n]=pair(b)}
 }
 const html=REG(path.join(P,'studio/index.html')),bb=REG(bp),b=JSON.parse(bb);
 A(html.length<=8*1024*1024&&!html.includes(Buffer.from('__WASM__')));
 A.deepEqual([b.schema,b.kind,b.mode],['tria-build-input-binding-v1','studio','fresh_build']);
 A.deepEqual(b.outputs,{'dist/Tria-Studio.html':H(html)});
 const input=Object.fromEntries(Object.entries(b.inputs.files).sort(([a],[z])=>a<z?-1:a>z?1:0));
 A.equal(H(Buffer.from(JSON.stringify(input))),b.inputs.sha256);
 for(const [n,h]of Object.entries(input))A.equal(H(git(B,'show','HEAD:'+n)),h,n);
 const m=html.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);A(m);
 const wasm=gunzipSync(Buffer.from(m[1],'base64'),{maxOutputLength:64*1024*1024});
 A.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');A.equal(H(wasm),b.embedded_wasm_sha256);
 const built={...pair(html),binding:pair(bb),embeddedWasm:pair(wasm),inputCount:Object.keys(input).length,inputSha256:b.inputs.sha256};
 const ob=REG(op),o=JSON.parse(ob);
 A.equal(o.schema,'tria-r100-studio-redo-selection-origin-v1');
 A.deepEqual(o.source,{commit:buildCommit,tree:buildTree});A.deepEqual(o.studio,built);
 let testOnly=null;
 A.equal(git(T,'status','--porcelain','--untracked-files=no').length,0);
 if(o.mode==='reused_verified_main_diagnostics'){
  A.deepEqual([buildCommit,buildTree],[BASE,BASE_TREE]);A.notEqual(o.compileOrigin.runId,runId);
  A.deepEqual(o.compileOrigin,{runId:52824997757,attempt:1,job:'graphics-linux'});
  A.deepEqual(o.transport,{runId:52830746115,jobId:163539555638,artifactId:18273224053,bytes:11483058,sha256:'66e192d3ef4009fe5609bef1ffbb486b306f6a7b4d49aa7d78aa9512b29d1d59',originalArtifactId:18274120084,originalArtifactSha256:'fd0b9fd8146493a5c1bd34b2d0300f06b3d6dde403755dd9cbc778790930faae'});
  A.equal(built.sha256,'f044dda37d0d9699ee9bc114350d9f73b828c65f8d901d692a82387db2024af2');
  A.equal(built.binding.sha256,'21484141d16fd9af3813bc648ad8b972db01a4c30581c647f87106485d93b586');
  testOnly=oldTestOnly(T,B,Hroot);
 } else {
  A.equal(o.mode,'fresh_for_observation');A.deepEqual(o.compileOrigin,{runId,attempt,job});
  A.deepEqual([commit,tree],[buildCommit,buildTree]);A.deepEqual([hostCommit,hostTree],[commit,tree]);
 }
 return {commit,tree,buildCommit,buildTree,hostCommit,hostTree,runId,attempt,job,files,built,origin:pair(ob),testOnly};
}
async function context(browser,origin,view,w,h,signals) {
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',...(view==='mobile'?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);
 await p.addInitScript(()=>{
  window.__r100Events=[];window.__r100Files=[];
  const el=e=>{const q=e.target.closest?.('button,input,[role=treeitem]');return q?{id:q.id,nodeId:q.dataset.nodeId??null}:null};
  for(const type of ['click','input','change'])document.addEventListener(type,e=>{
   const q=el(e);if(!q)return;
   window.__r100Events.push({type,...q,trusted:e.isTrusted,detail:e.detail??null,pointerType:e.pointerType??null});
   if(type==='change'&&q.id==='file')window.__r100Files.push([...e.target.files].map(f=>({name:f.name,bytes:f.size})));
  },true);
 });
 p.on('pageerror',e=>signals.errors.push({view,kind:'pageerror',message:e.message}));
 p.on('console',m=>{if(m.type()==='error')signals.errors.push({view,kind:'console',message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({view,url:r.url()})});
 p.on('response',r=>{if(r.status()>=400)signals.http.push({view,url:r.url(),status:r.status()})});
 p.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({view,url:r.url(),error:r.failure()?.errorText})});
 return {p,c};
}
async function tick(p){await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))}
async function waitFrame(p,scene,previous=0) {
 await p.waitForFunction(({scene,previous})=>typeof studio!=='undefined'&&studio&&mode===scene&&
 document.getElementById('cpu').dataset.renderedScene===String(scene)&&Number(document.getElementById('cpu').dataset.renderSerial)>previous&&
 document.getElementById('backend').textContent==='CPU · Rust/WASM'&&!dirty&&!busy,{scene,previous});
 await tick(p);
}
async function state(p) {
 return p.evaluate(()=>{
  const g=id=>document.getElementById(id),cpu=g('cpu'),ids=['hide-selected','undo-edit','redo-edit','clear-pick','toggle-local-visibility'];
  return {scene:mode,t,yaw,pitch,zoom,playing,busy,dragging:gizmoDragging(),backend:g('backend').textContent,engine:g('engine').value,serial:Number(cpu.dataset.renderSerial),physical:[cpu.width,cpu.height],
   tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json()),nativeName:studio.selected_name(),nativeId:studio.selected_id(),picked:g('picked').textContent,
   preview:JSON.parse(studio.edit_history_preview_json()),undo:studio.can_undo(),redo:studio.can_redo(),
   gizmo:JSON.parse(studio.gizmo_state_json()),visibility:JSON.parse(studio.selected_local_visibility_json()),branch:JSON.parse(studio.selected_branch_export_state_json()),staticExport:studio.can_export_static_glb(),
   override:g('mat-enable').checked,scope:g('mat-override-scope').textContent,scopeRole:g('mat-override-scope').getAttribute('role'),overrideValues:['mat-rough','mat-metal','mat-coat','mat-sheen','mat-irid'].map(id=>Number(g(id).value)),
   tab:document.querySelector('.tabs [aria-selected=true]').id,rows:[...document.querySelectorAll('#tree > [role=treeitem]')].map(x=>({nodeId:Number(x.dataset.nodeId),selected:x.getAttribute('aria-selected'),hidden:x.hidden,tabIndex:x.tabIndex})),
   controls:Object.fromEntries(ids.map(id=>[id,{aria:g(id).getAttribute('aria-disabled'),disabled:g(id).disabled}])),
   address:{path:location.pathname,query:location.search,hash:location.hash,length:history.length,timeOrigin:performance.timeOrigin},layout:{document:document.documentElement.scrollWidth,viewport:innerWidth}};
 });
}
async function capture(p,dir,stem) {
 await p.waitForFunction(()=>!dirty&&!busy);
 const s=await state(p),raw=await p.evaluate(()=>{
  const c=document.getElementById('cpu'),pix=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const enc=v=>{let x='';for(let i=0;i<v.length;i+=16384)x+=String.fromCharCode(...v.subarray(i,i+16384));return btoa(x)};
  return {serial:Number(c.dataset.renderSerial),rgba:enc(pix),png:c.toDataURL('image/png').split(',')[1],
    document:studio.export_scene_json(),glb:enc(studio.export_static_glb()),
    hierarchy:JSON.stringify({tree:JSON.parse(studio.scene_tree_json()),parents:JSON.parse(studio.scene_tree_parents_json())})};
 });
 A.equal(raw.serial,s.serial);A(s.staticExport&&s.scene===10&&s.backend==='CPU · Rust/WASM'&&!s.busy&&!s.dragging);
 const pix=Buffer.from(raw.rgba,'base64');A.equal(pix.length,s.physical[0]*s.physical[1]*4);A(pix.some((x,i)=>x!==pix[i%4]));
 const data={rgba:pix,png:Buffer.from(raw.png,'base64'),json:Buffer.from(raw.document),glb:Buffer.from(raw.glb,'base64'),'tree.json':Buffer.from(raw.hierarchy)};
 A.deepEqual(JSON.parse(data['tree.json']),{tree:s.tree,parents:s.parents});
 const files={};for(const [kind,b]of Object.entries(data)){const file=stem+'.'+kind;fs.writeFileSync(path.join(dir,file),b,{flag:'wx'});files[kind]={file,...pair(b)}}
 return {state:s,files};
}
const bytes=(x,dir,k)=>REG(path.join(dir,x.files[k].file));
function same(a,b,dir,k=['rgba','json','glb','tree.json']){for(const n of k)A.deepEqual(bytes(a,dir,n),bytes(b,dir,n),n)}
function authored(a,b,dir){same(a,b,dir,['json','glb','tree.json'])}
function stack(s,u,r,nu,nr){A.deepEqual(s.preview,{undoCount:u,redoCount:r,nextUndo:nu,nextRedo:nr});A.deepEqual([s.undo,s.redo],[u>0,r>0])}
function none(s){return s.nativeName===''&&s.nativeId===0&&s.picked==='—'&&s.tree.every(n=>!n.selected)&&!s.gizmo.hasTarget&&s.branch.nodeId===null}
function selected(s,name){const n=s.tree.find(n=>n.name===name);A(n&&n.selected);A.equal(s.nativeName,name);A.equal(s.nativeId,n.id);A.equal(s.picked,name);A.deepEqual(s.tree.filter(n=>n.selected).map(n=>n.id),[n.id]);return n.id}
function onePeer(s){A.deepEqual(s.tree.map(x=>x.name),[PEER]);A.deepEqual(s.parents,[{nodeId:String(s.tree[0].id),parentId:null}]);A(s.tree.every(n=>n.visible))}
function globalScope(s){A(s.scope.startsWith('No selection: all eligible shaded scene draws.'));A.equal(s.scopeRole,'status')}
function oldStale(s,name){onePeer(s);globalScope(s);A(s.tree.every(n=>!n.selected));A.equal(s.nativeName,name);A.equal(s.picked,name);A(s.nativeId>0&&!s.tree.some(n=>n.id===s.nativeId));A(!s.gizmo.hasTarget&&s.branch.nodeId===null)}
async function eventCount(p){return p.evaluate(()=>window.__r100Events.length)}
async function eventSlice(p,i){return p.evaluate(i=>window.__r100Events.slice(i),i)}
async function activate(p,view,q,{kind='button',id=null,nodeId=null}={}) {
 await q.scrollIntoViewIfNeeded();
 const box=await q.boundingBox();A(box&&box.width>0&&box.height>0);
 const before=await eventCount(p);
 if(view==='mobile')await q.tap();else await q.press(kind==='checkbox'?'Space':'Enter');
 const events=await eventSlice(p,before),matching=events.filter(x=>x.id===id||nodeId!==null&&x.nodeId===String(nodeId));
 A(matching.some(x=>x.trusted&&x.type===(kind==='checkbox'?'input':'click')),JSON.stringify(matching));
 return {activation:view==='mobile'?'touch':'keyboard',target:id??String(nodeId),events:matching,box};
}
async function goTab(p,view,id) {
 const selected=await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id);
 if(selected===id)return;
 await activate(p,view,p.locator('#'+id),{id});
 A.equal(await p.evaluate(()=>document.querySelector('.tabs [aria-selected=true]').id),id);
}
async function button(p,view,id,tab='tab-tree') {
 await goTab(p,view,tab);const before=(await state(p)).serial;
 const q=p.locator('#'+id);A.notEqual(await q.getAttribute('aria-disabled'),'true');
 const act=await activate(p,view,q,{id});await waitFrame(p,10,before);
 return act;
}
async function choose(p,view,name) {
 await goTab(p,view,'tab-tree');const before=await state(p),n=before.tree.find(x=>x.name===name);A(n);
 const q=p.locator('#tree > [role=treeitem][data-node-id="'+n.id+'"]');
 const act=await activate(p,view,q,{nodeId:n.id});await waitFrame(p,10,before.serial);
 selected(await state(p),name);return act;
}
async function toggleOverride(p,view,enabled) {
 await goTab(p,view,'tab-inspector');const before=await state(p);A.equal(before.override,!enabled);
 const act=await activate(p,view,p.locator('#mat-enable'),{id:'mat-enable',kind:'checkbox'});
 await waitFrame(p,10,before.serial);A.equal((await state(p)).override,enabled);
 return act;
}
async function open(p,view,wire) {
 const previous=(await state(p)).serial,pending=p.waitForEvent('filechooser');
 const act=await activate(p,view,p.locator('#open'),{id:'open'});
 const chooser=await pending;A(chooser.isMultiple());
 await chooser.setFiles([{name:ASSET,mimeType:'model/gltf-binary',buffer:wire}]);
 await p.waitForFunction(()=>window.__r100Files.length===1);
 A.deepEqual(await p.evaluate(()=>window.__r100Files[0]),[{name:ASSET,bytes:wire.length}]);
 await waitFrame(p,10,previous);return act;
}
async function lane(browser,origin,url,view,w,h,signals,wire,dir) {
 const {p,c}=await context(browser,origin,view,w,h,signals),caps={},actions={};
 const put=async n=>{A(!(n in caps));return caps[n]=await capture(p,dir,view+'-'+n)};
 const act=async(n,id,tab)=>{actions[n]=await button(p,view,id,tab);return put(n)};
 const sel=async(n,name)=>{actions[n]=await choose(p,view,name);return put(n)};
 const ov=async(n,enabled)=>{actions[n]=await toggleOverride(p,view,enabled);return put(n)};
 try {
  await p.goto(url);await waitFrame(p,0);
  actions.load=await open(p,view,wire);const local=await put('local');A(none(local.state));A.deepEqual(local.state.tree.map(n=>n.name),[ROOT,CHILD,PEER]);stack(local.state,0,0,null,null);
  const ids=Object.fromEntries(local.state.tree.map(n=>[n.name,n.id]));
  A.deepEqual(local.state.parents,[{nodeId:String(ids[ROOT]),parentId:null},{nodeId:String(ids[CHILD]),parentId:String(ids[ROOT])},{nodeId:String(ids[PEER]),parentId:null}]);
  await sel('selected-root',ROOT);await act('gizmo-shown','gizmo-visible','tab-inspector');
  A(caps['gizmo-shown'].state.gizmo.visible);
  await ov('selected-override-on',true);
  const direct=await act('direct-hide-on','hide-selected');onePeer(direct.state);A(none(direct.state));globalScope(direct.state);stack(direct.state,1,0,'hide_subtree',null);A(direct.state.override&&direct.state.gizmo.visible);
  const off=await ov('direct-hide-off',false);authored(direct,off,dir);A.notDeepEqual(bytes(direct,dir,'rgba'),bytes(off,dir,'rgba'));
  same(direct,await ov('direct-override-restored',true),dir);
  const directPeer=await sel('direct-peer-selected',PEER);A(directPeer.state.gizmo.hasTarget);
  same(direct,await act('direct-clear','clear-pick'),dir);
  const results=[];
  for(const [tag,name]of [['root',ROOT],['child',CHILD]]) {
   const undone=await act(tag+'-undo','undo-edit');A.deepEqual(undone.state.tree.map(n=>n.name),[ROOT,CHILD,PEER]);A(none(undone.state));stack(undone.state,0,1,null,'hide_subtree');
   await sel(tag+'-reselected',name);
   const redo=await act(tag+'-redo','redo-edit');onePeer(redo.state);globalScope(redo.state);stack(redo.state,1,0,'hide_subtree',null);A(redo.state.override&&redo.state.gizmo.visible);authored(direct,redo,dir);
   const clean=none(redo.state);
   if(clean)same(direct,redo,dir);else{oldStale(redo.state,name);same(off,redo,dir)}
   results.push({target:tag,clean});
   const cleared=await act(tag+'-clear','clear-pick');A(none(cleared.state));same(direct,cleared,dir);stack(cleared.state,1,0,'hide_subtree',null);
  }
  A.equal(results[0].clean,results[1].clean);
  await act('peer-undo','undo-edit');await sel('peer-reselected',PEER);
  const peerRedo=await act('peer-redo','redo-edit');selected(peerRedo.state,PEER);A(peerRedo.state.gizmo.hasTarget);stack(peerRedo.state,1,0,'hide_subtree',null);
  same(directPeer,peerRedo,dir);
  await act('visibility-undo-delete','undo-edit');await ov('visibility-override-off',false);await sel('visibility-child',CHILD);
  const vis=await act('visibility-hidden','toggle-local-visibility');selected(vis.state,CHILD);A.deepEqual(vis.state.visibility,{nodeId:String(ids[CHILD]),localVisible:false,effectiveVisible:false});A(!vis.state.gizmo.hasTarget);stack(vis.state,1,0,'visibility',null);
  await act('visibility-undo','undo-edit');
  const vredo=await act('visibility-redo','redo-edit');selected(vredo.state,CHILD);A.deepEqual(vredo.state.visibility,vis.state.visibility);same(vis,vredo,dir);stack(vredo.state,1,0,'visibility',null);
  A(Object.values(caps).every(x=>x.state.layout.document<=w+1&&x.state.physical.every(n=>n>0)));
  return {view,w,h,ids,results,caps,actions};
 }finally{await c.close()}
}
async function main() {
 A.equal(process.argv.length,8);
 const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);
 A(!fs.existsSync(dir));fs.mkdirSync(dir);
 const Hroot=fs.realpathSync(process.env.TRIA_R100_PROOF_HOST||T);
 const source=provenance(T,B,Hroot,P,bp,op),wire=REG(path.join(T,fixture));
 A.equal(H(wire),WIRE_SHA);A.equal(wire.length,1328);
 const html=REG(path.join(P,'studio/index.html'));
 const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
  if(u.pathname!==PFX+'studio/'){res.writeHead(404).end('not found');return}res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html)});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
 const origin='http://127.0.0.1:'+server.address().port,url=origin+URLPATH,signals={errors:[],external:[],http:[]};let browser;
 try{A.equal(require('playwright/package.json').version,'1.62.1');browser=await require('playwright').chromium.launch({headless:true,args:['--no-sandbox']});
  const lanes=[];for(const [v,w,h]of VIEWS)lanes.push(await lane(browser,origin,url,v,w,h,signals,wire,dir));
  A.deepEqual(signals,{errors:[],external:[],http:[]});
  A(lanes.every(l=>l.results.every(x=>x.clean===lanes[0].results[0].clean)));
  const targetPassed=lanes.every(l=>l.results.every(x=>x.clean));
  console.log(JSON.stringify({schema:'tria-r100-studio-redo-selection-v1',source,wire:pair(wire),browser:browser.version(),playwright:'1.62.1',lanes,signals,targetPassed},null,2));
  if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R100_REDO_SETUP_FAILURE',e);process.exitCode=2});
