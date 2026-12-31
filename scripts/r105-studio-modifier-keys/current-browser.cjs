'use strict';
// Actual trusted DOM keyboard actions on current real CPU/WASM Studio.
// No OS shortcut/navigation claim and no programmatic shortcut dispatch.
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const H=b=>createHash('sha256').update(b).digest('hex'),M=b=>({bytes:b.length,sha256:H(b)});
const B='e962137a1b61ae4a4b923966d8e082dcef0f54ac',BT='5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0',PFX='/tria-rs/',CPU='CPU · Rust/WASM';
const ASSET='r105-modifier-proof.glb',OLD_NAME='R100Peer',NEW_NAME='R105 Unsaved Peer',FIXTURE='scripts/r100-studio-redo-selection/fixture.glb';
const cases=[
 ['ctrl-digit-local','local',[['Control+2','2',true,false,false,false]],true],
 ['ctrl-orbit','viewport',[['Control+ArrowRight','ArrowRight',true,false,false,false]],true],
 ['alt-orbit','viewport',[['Alt+ArrowUp','ArrowUp',false,false,true,false]],true],
 ['meta-orbit','viewport',[['Meta+ArrowLeft','ArrowLeft',false,true,false,false]],true],
 ['ctrl-alt-orbit','viewport',[['Control+Alt+ArrowDown','ArrowDown',true,false,true,false]],true],
 ['plain-digit','viewport',[['2','2',false,false,false,false]],false],
 ['plain-orbit','viewport',[['ArrowRight','ArrowRight',false,false,false,false]],false],
 ['edit-chords','local',[['Control+z','z',true,false,false,false],['Control+y','y',true,false,false,false],['Meta+z','z',false,true,false,false],['Meta+Shift+z','z',false,true,false,true]],false],
 ['input-focus','input',[['Control+a','a',true,false,false,false]],false],
];
const read=p=>{A(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:32*1024*1024,env:{...process.env,GIT_NO_LAZY_FETCH:'1',GIT_TERMINAL_PROMPT:'0'}});
function ct(r){const [commit,tree]=git(r,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');A.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);return{commit,tree}}
function provenance(host,base,pages,prep){
 const t=ct(host),b=ct(base),r=Number(process.env.GITHUB_RUN_ID),a=Number(process.env.GITHUB_RUN_ATTEMPT),j=process.env.GITHUB_JOB;
 A.equal(t.commit,process.env.GITHUB_SHA);A(Number.isSafeInteger(r)&&r>0&&Number.isSafeInteger(a)&&a>0&&/^[A-Za-z0-9_-]+$/.test(j));
 A.equal(b.tree,'4365a220c75166e19f65375b0b0345500288260a');A.notEqual(t.commit,b.commit);
 for(const x of [host,base])A.deepEqual(git(x,'rev-list','--parents','-n','1','HEAD').toString().trim().split(' ').slice(1),[B]);
 A.equal(git(base,'diff','--name-status',B,'HEAD').toString().trim(),'M\tapps/studio/index.html');
 const template=read(path.join(base,'apps/studio/index.html'));
 A(template.equals(git(base,'show','HEAD:apps/studio/index.html'))&&H(template)==='6dc60ba8657d4a67f44bf5ed6faa90f6046c025ae1f175734bd7dd43a2140b22');
 A.equal(H(read(path.join(host,'apps/studio/index.html'))),'6ccfa2942f7ca6fb7d642448c4f1f5cac4552dbe28e85d4fd863729bcd516954');
 const pb=read(prep),p=JSON.parse(pb),runner={runId:r,attempt:a,job:j};
 A.equal(p.schema,'tria-r105-modifier-current-prepared-v1');A.deepEqual(p.host,t);A.deepEqual(p.source,b);A.deepEqual(p.base,{commit:B,tree:BT});A.deepEqual(p.runner,runner);A.deepEqual(p.compileOrigin,runner);A.equal(p.reusedAcceptedMain,false);
 A.equal(p.template.sha256,H(template));A.equal(p.handlerBlockSha256,'d7b203c1a0f61829e16e1614fc8ba4cdd9d9dec220f896835988e52ace5d23bd');
 A.deepEqual(M(read(path.join(pages,'studio/index.html'))),{bytes:p.studio.bytes,sha256:p.studio.sha256});
 return {host:t,source:b,base:p.base,runner:p.runner,prepared:M(pb),compileOrigin:p.compileOrigin,studio:p.studio,acceptedOld:p.acceptedOld,reusedAcceptedMain:false};
}
async function settle(p){await p.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))))}
async function waitFrame(p,scene=null,prev=0){
 await p.waitForFunction(({scene,prev})=>{
  const c=$('cpu');return studio&&!busy&&!dirty&&!playing&&!document.hidden&&!c.hidden&&$('gpu').hidden&&$('backend').textContent==='CPU · Rust/WASM'&&c.dataset.renderedScene===String(mode)&&(scene===null||mode===scene)&&Number(c.dataset.renderSerial)>prev;
 },{scene,prev},{timeout:90000});await settle(p);
}
async function install(p){
 await p.evaluate(()=>{
  const ids=new WeakMap();let next=0;const identify=x=>{if(!ids.has(x))ids.set(x,++next);return ids.get(x)};
  const q={key:[],actions:[],files:[]};
  q.snapshot=()=>{
   const c=$('cpu'),a=document.activeElement,r=c.getBoundingClientRect(),input=a.tagName==='INPUT'||a.tagName==='TEXTAREA';
   return {studio:identify(studio),scene:mode,name:$('name').textContent,sceneButton:[...$('choices').children].map(x=>x.getAttribute('aria-pressed')),
    camera:{yaw,pitch,zoom,time:t,playing},tree:JSON.parse(studio.scene_tree_json()),selected:studio.selected_name(),selectedId:studio.selected_id(),picked:$('picked').textContent,
    history:JSON.parse(studio.edit_history_preview_json()),undo:studio.can_undo(),redo:studio.can_redo(),
    engine:$('engine').value,backend:$('backend').textContent,forcedCpu,dirty,busy,serial:Number(c.dataset.renderSerial),
    frame:{scene:c.dataset.renderedScene,hidden:c.hidden,gpuHidden:$('gpu').hidden,physical:[c.width,c.height],rect:[r.width,r.height],documentHidden:document.hidden},
    address:{path:location.pathname,query:location.search,hash:location.hash,length:history.length,timeOrigin:performance.timeOrigin,navigationEntries:performance.getEntriesByType('navigation').length},
    focus:{id:a.id,tag:a.tagName,documentHasFocus:document.hasFocus(),input:input?{value:a.value,start:a.selectionStart,end:a.selectionEnd}:null}};
  };
  window.addEventListener('keydown',e=>q.key.push({key:e.key,id:e.target.id,tag:e.target.tagName,trusted:e.isTrusted,repeat:e.repeat,prevented:e.defaultPrevented,ctrl:e.ctrlKey,meta:e.metaKey,alt:e.altKey,shift:e.shiftKey,altGraph:e.getModifierState('AltGraph')}));
  for(const type of ['click','input','change'])document.addEventListener(type,e=>{
   const t=e.target.closest?.('button,input,select,textarea,[role=treeitem]')??e.target;q.actions.push({type,id:t.id,nodeId:t.dataset?.nodeId??null,trusted:e.isTrusted});
   if(type==='change'&&t.id==='file')q.files.push([...t.files].map(f=>({name:f.name,bytes:f.size})));
  },true);
  Object.defineProperty(window,'__r105',{value:q});
 });
}
async function snap(p){return p.evaluate(()=>window.__r105.snapshot())}
async function viewport(p){
 await p.locator('#studio-skip-viewport').press('Enter');
 await settle(p);A.equal((await snap(p)).focus.id,'viewport');
}
async function local(p,wire){
 // Playwright memory file payloads dispatch synthetic change events. Use the exact
 // on-disk fixture instead; co-located Chromium receives native file paths.
 const tmp=fs.mkdtempSync(path.join(fs.realpathSync(require('node:os').tmpdir()),'r105-modifier-'));
 const upload=path.join(tmp,ASSET);
 try{
  fs.writeFileSync(upload,wire,{flag:'wx',mode:0o600});
  A(read(upload).equals(wire));A.equal(H(read(upload)),'396154f1a756e4696fa01c5cfd62785a9bc0502dca780458c9d9e4cd14561b17');
  return await localFromFile(p,wire,upload);
 }finally{fs.rmSync(tmp,{recursive:true,force:true})}
}
async function localFromFile(p,wire,upload){
 const start=(await snap(p)).serial,pending=p.waitForEvent('filechooser');
 await p.locator('#open').click();const chooser=await pending;A(chooser.isMultiple());
 await chooser.setFiles(upload);
 await p.waitForFunction(()=>window.__r105.files.length===1);
 A.deepEqual(await p.evaluate(()=>window.__r105.files[0]),[{name:ASSET,bytes:wire.length}]);
 await waitFrame(p,10,start);
 await p.locator('#tab-tree').click();
 const imported=await snap(p);A.deepEqual(imported.tree.map(x=>x.name),['R100Branch','R100Child',OLD_NAME]);
 const node=imported.tree.find(x=>x.name===OLD_NAME);A(node);
 await p.locator('#tree > [role=treeitem][data-node-id="'+node.id+'"]').click();
 await waitFrame(p,10);const selected=await snap(p);A.equal(selected.selected,OLD_NAME);A.equal(selected.selectedId,node.id);
 await p.locator('#node-name').fill(NEW_NAME);const pre=(await snap(p)).serial;
 await p.locator('#apply-node-name').click();await p.waitForFunction(name=>studio.selected_name()===name&&!dirty&&!busy,NEW_NAME);await waitFrame(p,10);
 const renamed=await snap(p);A.equal(renamed.serial,pre,'name-only apply does not request a frame');A.equal(renamed.selected,NEW_NAME);A(renamed.tree.some(n=>n.name===NEW_NAME));A.deepEqual(renamed.history,{undoCount:1,redoCount:0,nextUndo:'rename',nextRedo:null});
 await viewport(p);
 const records=await p.evaluate(()=>({actions:window.__r105.actions.slice(),files:window.__r105.files.slice()}));
 for(const id of ['open','tab-tree','apply-node-name','studio-skip-viewport'])A(records.actions.some(x=>x.type==='click'&&x.id===id&&x.trusted),id);
 A(records.actions.some(x=>x.type==='click'&&x.nodeId===String(node.id)&&x.trusted));
 A(records.actions.some(x=>x.type==='change'&&x.id==='file'&&x.trusted));
 return {imported,selected,renamed,records,fixture:M(wire)};
}
async function inputSetup(p){
 await p.locator('#tab-tree').click();const q=p.locator('#hierarchy-find');await q.fill('R105 keyboard control');await q.press('End');await settle(p);
 const state=await snap(p);A.equal(state.focus.id,'hierarchy-find');A.deepEqual(state.focus.input,{value:'R105 keyboard control',start:21,end:21});
 return {state,actions:await p.evaluate(()=>window.__r105.actions.slice())};
}
async function capture(p,dir,name){
 await waitFrame(p);
 const x=await p.evaluate(()=>{
  const s=window.__r105.snapshot(),c=$('cpu'),a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  let raw='';for(let i=0;i<a.length;i+=16384)raw+=String.fromCharCode(...a.subarray(i,i+16384));
  return {state:s,pixels:btoa(raw)};
 });
 const b=Buffer.from(x.pixels,'base64');const [w,h]=x.state.frame.physical;A(w>0&&h>0&&w<=720&&h<=720&&b.length===w*h*4);
 const colors=new Set();for(let i=0;i<b.length;i+=4)colors.add(b.readUInt32LE(i));A(colors.size>32);
 const n=name+'.rgba';fs.writeFileSync(path.join(dir,n),b,{flag:'wx'});
 return {state:x.state,pixels:{file:n,...M(b),width:w,height:h,colors:colors.size}};
}
function keyIs(e,s){return s[1].length===1?e.key.toLowerCase()===s[1].toLowerCase():e.key===s[1]}
async function perform(p,dir,name,s,before,required){
 await p.evaluate(()=>window.__r105.key.length=0);
 await p.keyboard.press(s[0]);await settle(p);
 const after=await capture(p,dir,name),events=await p.evaluate(()=>window.__r105.key.slice());
 const matches=events.filter(e=>keyIs(e,s));A.equal(matches.length,1,'trusted target key must reach the actual page exactly once');
 const e=matches[0],target=before.state.focus.id;
 A(e.trusted&&!e.repeat&&e.id===target&&e.tag===before.state.focus.tag);
 A.deepEqual([e.ctrl,e.meta,e.alt,e.shift],s.slice(2));
 A(events.every(x=>x.trusted&&!x.repeat));
 A.deepEqual(after.state.address,before.state.address,'no page navigation/reload');
 const status=required?(e.prevented?'old_modifier_consumed':'fixed_modifier_ignored'):'healthy';
 return {chord:s[0],principal:e,events,after,status};
}
async function one(browser,origin,dir,spec,wire,signals){
 const [id,setup,steps,required]=spec,c=await browser.newContext({viewport:{width:1280,height:800},reducedMotion:'reduce'});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);
 p.on('pageerror',e=>signals.pageErrors.push({id,message:e.message}));
 p.on('console',e=>{if(e.type()==='error'||e.type()==='warning')signals.console.push({id,type:e.type(),message:e.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({id,url:r.url()})});
 p.on('requestfailed',r=>signals.requestFailed.push({id,url:r.url(),error:r.failure()?.errorText??null}));
 p.on('response',r=>{if(r.status()>=400)signals.http.push({id,url:r.url(),status:r.status()})});
 try{
  const url=origin+PFX+'studio/?scene=gltf-pbr-gallery&keep=r105-modifier-proof#cpu';
  await p.goto(url,{waitUntil:'load'});await waitFrame(p,0);await install(p);
  let initial=await snap(p);A.equal(initial.focus.tag,'BODY');A.equal(initial.camera.playing,false);
  await p.keyboard.press('Tab');A.equal((await snap(p)).focus.id,'studio-skip-viewport');
  await p.keyboard.press('Enter');A.equal((await snap(p)).focus.id,'viewport');
  let setupTrace=null;
  if(setup==='local')setupTrace=await local(p,wire);
  if(setup==='input')setupTrace=await inputSetup(p);
  const before=await capture(p,dir,id+'-before');
  A.equal(before.state.focus.id,setup==='input'?'hierarchy-find':'viewport');
  const rawSteps=[];let prev=before;
  for(let i=0;i<steps.length;i++){const x=await perform(p,dir,id+'-step'+(i+1),steps[i],prev,required);rawSteps.push(x);prev=x.after}
  const result={id,setup,required,initial,setupTrace,before,steps:rawSteps,status:rawSteps[0].status};
  const trace=Buffer.from(JSON.stringify(result,null,2)+'\n');const f=id+'.json';fs.writeFileSync(path.join(dir,f),trace,{flag:'wx'});
  return {id,status:result.status,trace:{file:f,...M(trace)},frames:[before.pixels,...rawSteps.map(x=>x.after.pixels)]};
 }finally{await c.close()}
}
async function main(){
 A.equal(process.argv.length,7);const [host,base,pages,prep]=process.argv.slice(2,6).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[6]);fs.mkdirSync(dir,{recursive:false});
 const source=provenance(host,base,pages,prep),wire=read(path.join(base,FIXTURE));
 A.equal(H(wire),'396154f1a756e4696fa01c5cfd62785a9bc0502dca780458c9d9e4cd14561b17');A(wire.equals(git(base,'show','HEAD:'+FIXTURE)));
 const signal={pageErrors:[],console:[],external:[],requestFailed:[],http:[]},html=read(path.join(pages,'studio/index.html'));
 const server=http.createServer((req,res)=>{try{
  const u=new URL(req.url,'http://127.0.0.1');
  if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}
  A.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(html);
 }catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port;
 let browser;try{
  const {chromium}=require('playwright');browser=await chromium.launch({headless:true});
  A.equal(require('playwright/package.json').version,'1.62.1');A.equal(browser.version(),'151.0.7922.34');
  const outcomes=[];for(const c of cases)outcomes.push(await one(browser,origin,dir,c,wire,signal));
  const n=kind=>outcomes.filter(x=>x.status===kind).length,oldRed=n('old_modifier_consumed'),fixed=n('fixed_modifier_ignored'),healthy=n('healthy');
  A(healthy===4&&(oldRed===5&&fixed===0||oldRed===0&&fixed===5),'mixed/unexpected actual modifier results');
  A.deepEqual(signal.pageErrors,[]);A.deepEqual(signal.external,[]);A.deepEqual(signal.requestFailed,[]);A.deepEqual(signal.http,[]);A(signal.console.every(x=>x.type==='warning'),'unexpected console error');
  console.log(JSON.stringify({schema:'tria-r105-modifier-browser-v1',source,fixture:M(wire),browser:browser.version(),playwright:'1.62.1',viewport:[1280,800],oldRed,fixed,healthy,cases:outcomes,signals:signal,scope:'trusted page-delivered keyboard events, actual paused CPU/WASM visible canvas RGBA and native document/UI; no OS/browser-global shortcut claim or physical GPU'},null,2));if(oldRed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R105_MODIFIER_BROWSER_SETUP_FAILURE',e);process.exitCode=2});
