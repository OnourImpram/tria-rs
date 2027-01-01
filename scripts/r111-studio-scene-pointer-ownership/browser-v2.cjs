'use strict';
// Genuine trusted page-delivered Chromium mouse and key witness, fresh actual
// standalone CPU/WASM Studio, no physical GPU or OS shortcut claim.
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto');
const H=b=>createHash('sha256').update(b).digest('hex'),M=b=>({bytes:b.length,sha256:H(b)});
const read=p=>{A(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const segments=[
 ['scenes','const SCENES = [','// Exact scene-builder file'],
 ['replacement','function resetCamera() {','function resetGpuCanvas() {'],
 ['pointer','const pointers = new Map();','// Wire controls'],
 ['keyboard','// Keyboard shortcuts (1-9, 0 switch scenes;','new ResizeObserver('],
];
function getSegments(b){const s=b.toString('utf8');return Object.fromEntries(segments.map(([id,a,z])=>{A.equal(s.split(a).length,2);A.equal(s.split(z).length,2);A(s.indexOf(a)<s.indexOf(z));return [id,s.slice(s.indexOf(a),s.indexOf(z))]}))}
function write(dir,n,b){fs.writeFileSync(path.join(dir,n),b,{flag:'wx'});return{file:n,...M(b)}}
const same=(a,b)=>A.deepEqual(a,b);
// Entity IDs are allocated per Exhibit; cross-instance equivalence requires
// an identical ordered tree and exact own-ID resolution, not raw ID equality.
function crossInstanceSelection(s){
 const ids=s.tree.map(n=>n.id);A(ids.every(Number.isSafeInteger));A.equal(new Set(ids).size,ids.length);
 const tree=s.tree.map(n=>({name:n.name,depth:n.depth,visible:n.visible,selected:n.selected}));
 const selection=s.selection.map(n=>{
  const i=ids.indexOf(n.id);A(i>=0);A.equal(s.tree[i].name,n.name);A.equal(s.tree[i].selected,true);return i;
 });
 A.deepEqual(selection,tree.flatMap((n,i)=>n.selected===true?[i]:[]));
 return {tree,selection};
}

async function settle(p){await p.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))))}
async function ready(p,scene,serial=0){await p.waitForFunction(({scene,serial})=>{const c=$('cpu');return studio&&!busy&&!dirty&&!playing&&!document.hidden&&!c.hidden&&$('gpu').hidden&&$('backend').textContent==='CPU · Rust/WASM'&&mode===scene&&c.dataset.renderedScene===String(scene)&&Number(c.dataset.renderSerial)>serial},{scene,serial},{timeout:90000});await settle(p)}
async function install(p){
 await p.evaluate(()=>{
  const identities=new WeakMap();let next=0;const identity=x=>{if(!identities.has(x))identities.set(x,++next);return identities.get(x)};
  const q={events:[],seen:new Set()};
  q.snap=()=>{
   const c=$('cpu'),rect=vp.getBoundingClientRect(),tree=JSON.parse(studio.scene_tree_json());
   return {studio:identity(studio),scene:mode,camera:{yaw,pitch,zoom,t,playing},tree,selection:tree.filter(n=>n.selected===true).map(n=>({id:n.id,name:n.name})),selectedName:studio.selected_name(),picked:$('picked').textContent,
    history:JSON.parse(studio.edit_history_preview_json()),pointers:[...pointers.keys()],captured:[...q.seen].filter(id=>vp.hasPointerCapture(id)),gizmoOwner:gizmoDragOwner,moved,focus:document.activeElement.id,
    runtime:{backend:$('backend').textContent,serial:Number(c.dataset.renderSerial),renderedScene:c.dataset.renderedScene,visible:!c.hidden&&$('gpu').hidden&&!document.hidden,forcedCpu,width:c.width,height:c.height},
    rect:{x:rect.x,y:rect.y,width:rect.width,height:rect.height},address:{url:location.href,timeOrigin:performance.timeOrigin}};
  };
  for(const type of ['pointerdown','pointermove','pointerup','pointercancel','lostpointercapture','gotpointercapture'])window.addEventListener(type,e=>{
   if(e.type==='pointerdown')q.seen.add(e.pointerId);
   q.events.push({type:e.type,trusted:e.isTrusted,pointerId:e.pointerId,pointerType:e.pointerType,x:e.x,y:e.y,buttons:e.buttons,target:e.target.id,prevented:e.defaultPrevented});
  });
  window.addEventListener('keydown',e=>q.events.push({type:e.type,trusted:e.isTrusted,key:e.key,target:e.target.id,prevented:e.defaultPrevented,alt:e.altKey,ctrl:e.ctrlKey,meta:e.metaKey,shift:e.shiftKey}));
  Object.defineProperty(window,'__r111Pointer',{value:q});
 });
}
const snap=p=>p.evaluate(()=>window.__r111Pointer.snap());
const mark=p=>p.evaluate(()=>window.__r111Pointer.events.length);
async function events(p,n){return p.evaluate(n=>window.__r111Pointer.events.slice(n),n)}
function assertReady(s,scene){
 A.equal(s.scene,scene);A.equal(s.runtime.renderedScene,String(scene));A.equal(s.runtime.backend,'CPU · Rust/WASM');A(s.runtime.visible&&s.runtime.forcedCpu&&!s.camera.playing);A(s.runtime.serial>0&&s.runtime.width>0&&s.runtime.height>0);
}
async function capture(p,dir,name){
 const data=await p.evaluate(()=>{const s=window.__r111Pointer.snap(),c=$('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let encoded='';for(let i=0;i<b.length;i+=32768)encoded+=String.fromCharCode(...b.subarray(i,i+32768));return {state:s,rgba:btoa(encoded)}});
 const raw=Buffer.from(data.rgba,'base64');A.equal(raw.length,data.state.runtime.width*data.state.runtime.height*4);
 return {state:data.state,rgba:write(dir,name+'.rgba',raw)};
}
const cameraSelection=s=>({camera:s.camera,tree:s.tree,selection:s.selection,selectedName:s.selectedName,picked:s.picked,history:s.history});
function assertUnselected(s){A.deepEqual(s.selection,[]);A.equal(s.picked,'—')}
function assertOnlyPrincipalKey(events,key){const e=events.filter(x=>x.type==='keydown');A.deepEqual(e,[{type:'keydown',trusted:true,key,target:'viewport',prevented:true,alt:false,ctrl:false,meta:false,shift:false}])}
function assertDown(events){const down=events.filter(x=>x.type==='pointerdown');A.equal(down.length,1);A(down[0].trusted&&down[0].pointerType==='mouse'&&down[0].buttons===1&&down[0].target==='cpu');return down[0].pointerId}
function assertUp(events,id){const up=events.filter(x=>x.type==='pointerup');A.equal(up.length,1);A(up[0].trusted&&up[0].pointerType==='mouse'&&up[0].pointerId===id&&up[0].buttons===0)}
function assertOneHeld(s,id){A.deepEqual(s.pointers,[id]);A.deepEqual(s.captured,[id]);A.equal(s.gizmoOwner,null);A.equal(s.focus,'viewport')}
function assertReplacement(old,now,target){
 assertReady(now,target);A.notEqual(now.studio,old.studio);A.equal(now.focus,'viewport');A.equal(now.gizmoOwner,null);A(now.runtime.serial>old.runtime.serial);same(now.address,old.address);assertUnselected(now);A.equal(now.history.undoCount,0);A.equal(now.history.redoCount,0);
}
async function one(browser,origin,dir,kind,phase,signals){
 const initial=kind==='move'?0:1,target=kind==='move'?1:0,digit=String(target+1);
 const context=await browser.newContext({viewport:{width:1440,height:900},reducedMotion:'reduce'});
 try{
  await context.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
  const p=await context.newPage();p.setDefaultTimeout(90000);
  p.on('pageerror',e=>signals.pageErrors.push({kind,message:e.message}));p.on('console',e=>{if(e.type()==='error')signals.consoleErrors.push({kind,message:e.text()})});
  p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push(r.url())});
  p.on('requestfailed',r=>signals.requestFailed.push({url:r.url(),error:r.failure()?.errorText??null}));
  p.on('response',r=>{if(r.status()>=400)signals.http.push({url:r.url(),status:r.status()})});
  await p.goto(origin+'/tria-rs/studio/?scene='+['gltf-pbr-gallery','physical-pbr-matrix'][initial]+'&keep=r111-pointer#cpu',{waitUntil:'load'});
  await ready(p,initial);await install(p);
  const first=await capture(p,dir,kind+'-initial');assertUnselected(first.state);
  const rect=first.state.rect,x=Math.floor(rect.x+rect.width/2),y=Math.floor(rect.y+rect.height/2);
  await p.mouse.move(x,y);const start=await mark(p);await p.mouse.down();await settle(p);
  const held=await snap(p),downEvents=await events(p,start),id=assertDown(downEvents);assertOneHeld(held,id);A.equal(held.studio,first.state.studio);
  const keyStart=await mark(p);await p.keyboard.press(digit);await ready(p,target,held.runtime.serial);
  const before=await capture(p,dir,kind+'-replacement-before'),keyEvents=await events(p,keyStart);assertOnlyPrincipalKey(keyEvents,digit);assertReplacement(held,before.state,target);
  const actionStart=await mark(p);
  if(kind==='move')await p.mouse.move(x+38,y+22,{steps:1});
  await p.mouse.up();await ready(p,target);
  const after=await capture(p,dir,kind+'-replacement-after'),actionEvents=await events(p,actionStart);assertUp(actionEvents,id);
  if(kind==='move')A(actionEvents.some(e=>e.type==='pointermove'&&e.trusted&&e.pointerId===id&&e.buttons===1));
  A.deepEqual(after.state.pointers,[]);A.deepEqual(after.state.captured,[]);A.equal(after.state.studio,before.state.studio);same(after.state.address,before.state.address);
  // Fresh current gesture, using the same visible viewport. The release case
  // repeats centre selection on a newly reset gallery as a same-session hit oracle.
  const resetStart=await mark(p);await p.keyboard.press(digit);await ready(p,target,after.state.runtime.serial);
  const controlBefore=await capture(p,dir,kind+'-healthy-before'),resetEvents=await events(p,resetStart);assertOnlyPrincipalKey(resetEvents,digit);assertReplacement(after.state,controlBefore.state,target);
  const r=controlBefore.state.rect,cx=Math.floor(r.x+r.width/2),cy=Math.floor(r.y+r.height/2);
  await p.mouse.move(cx,cy);const healthyStart=await mark(p);await p.mouse.down();const healthyHeld=await snap(p);
  if(kind==='move')await p.mouse.move(cx+38,cy+22,{steps:1});
  await p.mouse.up();await ready(p,target);
  const controlAfter=await capture(p,dir,kind+'-healthy-after'),healthyEvents=await events(p,healthyStart),hid=assertDown(healthyEvents);assertOneHeld(healthyHeld,hid);assertUp(healthyEvents,hid);A.deepEqual(controlAfter.state.pointers,[]);A.deepEqual(controlAfter.state.captured,[]);A.equal(controlAfter.state.studio,controlBefore.state.studio);
  if(kind==='move'){
   A.notDeepEqual(controlAfter.state.camera,controlBefore.state.camera);A.notEqual(controlAfter.rgba.sha256,controlBefore.rgba.sha256);same(controlAfter.state.selection,controlBefore.state.selection);
  }else{
   A.equal(controlAfter.state.selection.length,1);A.notEqual(controlAfter.state.picked,'—');A.equal(controlAfter.state.selectedName,controlAfter.state.picked);same(controlAfter.state.camera,controlBefore.state.camera);
  }
  const record={kind,phase,id,first,held,downEvents,before,keyEvents,after,actionEvents,controlBefore,resetEvents,healthyHeld,controlAfter,healthyEvents};
  const raw=write(dir,kind+'.json',Buffer.from(JSON.stringify(record,null,2)+'\n'));
  // Desired policy vs exact witnessed historical behavior. No synthetic event
  // or ambiguous miss qualifies as OLD proof.
  const retired=before.state.pointers.length===0&&before.state.captured.length===0;
  if(phase==='new'){
   A(retired);same(cameraSelection(after.state),cameraSelection(before.state));A.equal(after.rgba.sha256,before.rgba.sha256);
  }else{
   A.deepEqual(before.state.pointers,[id]);A.deepEqual(before.state.captured,[id]);
   if(kind==='move'){
    A.notDeepEqual(after.state.camera,before.state.camera);A.notEqual(after.rgba.sha256,before.rgba.sha256);same(after.state.selection,before.state.selection);same(after.state.history,before.state.history);
    same(after.state.camera,controlAfter.state.camera);
   }else{
    same(after.state.camera,before.state.camera);A.equal(after.state.selection.length,1);A.notEqual(after.state.studio,controlAfter.state.studio);same(crossInstanceSelection(after.state),crossInstanceSelection(controlAfter.state));A.equal(after.state.picked,controlAfter.state.picked);A.equal(after.rgba.sha256,controlAfter.rgba.sha256);A.equal(before.rgba.sha256,controlBefore.rgba.sha256);same(after.state.history,before.state.history);
   }
  }
  return {kind,raw,status:phase==='old'?'expected_old_red':'desired_green'};
 }finally{await context.close()}
}
async function main(){
 A.equal(process.argv.length,6);const root=fs.realpathSync(process.argv[2]),htmlPath=fs.realpathSync(process.argv[3]),dir=path.resolve(process.argv[4]),phase=process.argv[5];A(['old','new'].includes(phase));fs.mkdirSync(dir);
 const source=read(path.join(root,'apps/studio/index.html')),html=read(htmlPath),a=getSegments(source),b=getSegments(html);same(a,b);
 if(phase==='old')A.equal(H(source),'8fd3e213bb5dd48ab51506f6296b9219ba15ed5ec3ffff44fa5ec24d337d445d');
 const sourceReceipt={template:M(source),studio:M(html),segments:Object.fromEntries(Object.entries(a).map(([id,k])=>[id,H(k)]))};
 const signals={pageErrors:[],consoleErrors:[],external:[],requestFailed:[],http:[]};
 const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico','/tria-rs/favicon.ico','/tria-rs/studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}if(u.pathname==='/tria-rs/studio/'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(html);return}res.writeHead(404).end('Not found')});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port;let browser;
 try{
  const{chromium}=require('playwright');browser=await chromium.launch({headless:true});A.equal(require('playwright/package.json').version,'1.62.1');A.equal(browser.version(),'151.0.7922.34');
  const cases=[];for(const kind of ['move','release'])cases.push(await one(browser,origin,dir,kind,phase,signals));
  A(Object.values(signals).every(v=>v.length===0),signals);const receipt={schema:'tria-r111-studio-scene-pointer-browser-v2',phase,source:sourceReceipt,browser:browser.version(),playwright:'1.62.1',cases,oldRed:phase==='old'?2:0,fixed:phase==='new'?2:0,healthy:2,signals,scope:'genuine trusted page-delivered mouse and keyboard, actual paused CPU/WASM camera and selection; no OS or physical GPU claim'};
  write(dir,'receipt.json',Buffer.from(JSON.stringify(receipt,null,2)+'\n'));console.log(JSON.stringify(receipt,null,2));
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R111_POINTER_BROWSER_FAILURE',e);process.exitCode=2});
