'use strict';
// Real accepted CPU/WASM page, real trusted mouse, CDP touch and keyboard.
// Observer reads native state and canvas bytes; no product handler is replaced.
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http'),os=require('node:os');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const H=b=>createHash('sha256').update(b).digest('hex'),M=b=>({bytes:b.length,sha256:H(b)});
const B='827fcf19ead697b1dbd6f53f69fdf1b98658bb22',BT='63e7d0e4fb8154e955d89b589541c2beff28cde1',BASE='scripts/r106-studio-gizmo-config/',NAME='r106-gizmo-config.glb',TARGET='R106Rotated',PEER='R106Peer',CPU='CPU · Rust/WASM',PFX='/tria-rs/';
const cases=[['desktop-control','desktop','control'],['desktop-keys','desktop','keys'],['desktop-toolbar','desktop','toolbar'],['mobile-control','mobile','control'],['mobile-keys','mobile','keys'],['desktop-escape','desktop','escape'],['mobile-cancel','mobile','cancel']];
const read=p=>{A(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:32*1024*1024,env:{...process.env,GIT_NO_LAZY_FETCH:'1',GIT_TERMINAL_PROMPT:'0'}});
function ct(r){const [commit,tree]=git(r,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');A.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);return{commit,tree}}
function provenance(t,b,p,prep){
 const host=ct(t),source=ct(b),q=read(prep),v=JSON.parse(q),runner={runId:Number(process.env.GITHUB_RUN_ID),attempt:Number(process.env.GITHUB_RUN_ATTEMPT),job:process.env.GITHUB_JOB};
 A.equal(host.commit,process.env.GITHUB_SHA);A.equal(source.tree,'39224e2dc02c04f87efddf939c4ae5a66b45de55');A.notEqual(source.commit,host.commit);
 for(const r of [t,b])A.deepEqual(git(r,'rev-list','--parents','-n','1','HEAD').toString().trim().split(' ').slice(1),[B]);
 A.deepEqual(v.host,host);A.deepEqual(v.source,source);A.deepEqual(v.runner,runner);A.deepEqual(v.compileOrigin,runner);A.equal(v.schema,'tria-r106-gizmo-config-current-prepared-v1');A.equal(v.reusedCurrentPagesBuild,true);
 A.deepEqual(M(read(path.join(p,'studio/index.html'))),{bytes:v.studio.bytes,sha256:v.studio.sha256});
 return {host,source,runner,prepared:M(q),compileOrigin:v.compileOrigin,studio:v.studio,acceptedOrigin:v.acceptedOrigin,acceptedOld:v.acceptedOld,fixture:v.fixture,reusedCurrentPagesBuild:true};
}
const settle=p=>p.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))));
async function wait(p,scene=10,prev=-1){
 await p.waitForFunction(({scene,prev})=>{const c=$('cpu');return studio&&!busy&&!dirty&&!playing&&!document.hidden&&!c.hidden&&$('gpu').hidden&&$('backend').textContent==='CPU · Rust/WASM'&&c.dataset.renderedScene===String(scene)&&mode===scene&&Number(c.dataset.renderSerial)>prev;},{scene,prev},{timeout:90000});
 await settle(p);
}
async function install(p){
 await p.evaluate(()=>{
  const q={events:[],files:[]};const oid=()=>gizmoDragOwner;const ids=new WeakMap();let nextId=0;const ident=x=>{if(!ids.has(x))ids.set(x,++nextId);return ids.get(x)};const domPath=e=>!e||e===document.documentElement?'html':domPath(e.parentElement)+' > '+e.localName+':nth-of-type('+([...e.parentElement.children].filter(x=>x.localName===e.localName).indexOf(e)+1)+')';
  const control=id=>{const e=$(id);return {value:e.value,disabled:e.disabled,aria:e.getAttribute('aria-disabled'),tabIndex:e.tabIndex,pressed:e.getAttribute('aria-pressed'),text:e.tagName==='BUTTON'?e.textContent:null}};
  q.snapshot=()=>{
   const c=$('cpu'),a=document.activeElement,owner=oid();
   return {studio:ident(studio),scene:mode,t,yaw,pitch,zoom,playing,busy,dirty,dragging:gizmoDragging(),owner,captured:owner!==null&&vp.hasPointerCapture(owner),
    native:JSON.parse(studio.gizmo_state_json()),tree:JSON.parse(studio.scene_tree_json()),selected:studio.selected_name(),selectedId:studio.selected_id(),picked:$('picked').textContent,
    imported:JSON.parse(studio.selected_imported_transform_json()),history:JSON.parse(studio.edit_history_preview_json()),undo:studio.can_undo(),redo:studio.can_redo(),
    serial:Number(c.dataset.renderSerial),frame:{scene:c.dataset.renderedScene,physical:[c.width,c.height],hidden:c.hidden,gpuHidden:$('gpu').hidden},
    controls:{mode:control('gizmo-mode'),space:control('gizmo-space'),visible:control('gizmo-visible'),status:$('gizmo-effective').textContent},
    focus:{id:a.id,node:a.dataset?.nodeId??null,tag:a.tagName,path:domPath(a),has:document.hasFocus()},backend:$('backend').textContent,engine:$('engine').value,
    address:{path:location.pathname,query:location.search,hash:location.hash,nav:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin}};
  };
  const event=e=>{const owner=oid(),x=e.target.closest?.('button,input,select,textarea,[role=treeitem]')??e.target;
   q.events.push({type:e.type,id:x.id??'',tag:x.tagName??'',node:x.dataset?.nodeId??null,trusted:e.isTrusted,key:e.key??null,prevented:e.defaultPrevented,
    pointer:Number.isInteger(e.pointerId)?e.pointerId:null,pointerType:e.pointerType??null,x:Number.isFinite(e.clientX)?e.clientX:null,y:Number.isFinite(e.clientY)?e.clientY:null,
    value:x.tagName==='SELECT'?x.value:null,owner,captured:owner!==null&&vp.hasPointerCapture(owner)});
   if(e.type==='change'&&x.id==='file')q.files.push([...x.files].map(f=>({name:f.name,bytes:f.size})));
  };
  for(const k of ['click','input','change','focusin','focusout','pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(k,event,true);
  window.addEventListener('keydown',event);
  Object.defineProperty(window,'__r106',{value:q});
 });
}
const snap=p=>p.evaluate(()=>window.__r106.snapshot());
const mark=p=>p.evaluate(()=>window.__r106.events.length);
const events=(p,n)=>p.evaluate(n=>window.__r106.events.slice(n),n);
const fence=(p,prev=-1)=>wait(p,10,prev);
function hist(s,u,r=0){A.deepEqual(s.history,{undoCount:u,redoCount:r,nextUndo:u?'transform':null,nextRedo:r?'transform':null});A.deepEqual([s.undo,s.redo],[u>0,r>0])}
function config(s,m='Translate',space='World',visible=true){
 A.deepEqual(s.native,{mode:m,requestedSpace:space,effectiveSpace:m==='Scale'?'Local':space,visible,hasTarget:true});
 A.equal(s.controls.mode.value,{Translate:'0',Rotate:'1',Scale:'2'}[m]);A.equal(s.controls.space.value,space==='Local'?'1':'0');A.equal(s.controls.visible.pressed,String(visible));A(s.controls.status.includes('Effective axes: '+s.native.effectiveSpace));
}
const same=(a,b)=>A.deepEqual(a,b);
function tabkey(s){return s.focus.path}
async function tabTo(p,id,reverse=false){
 const route=[],seen=new Set();let s=await snap(p);
 for(let i=0;i<192&&s.focus.id!==id;i++){
  await p.keyboard.press(reverse?'Shift+Tab':'Tab');s=await snap(p);const key=tabkey(s);A(!seen.has(key),'Tab cycle before '+id);seen.add(key);route.push(s.focus);
 }
 A.equal(s.focus.id,id);A(s.focus.has);return route;
}
async function viewport(p){
 await p.locator('#studio-skip-viewport').press('Enter');await settle(p);A.equal((await snap(p)).focus.id,'viewport');
}
async function activate(p,view,id){
 const q=p.locator('#'+id);await q.scrollIntoViewIfNeeded();
 if(view==='mobile')await q.tap();else await q.click();
}
async function setup(p,view,upload,wire){
 await wait(p,0); // actual initial showcase at scene 0
 const before=(await snap(p)).serial,n=await mark(p),pending=p.waitForEvent('filechooser');await activate(p,view,'open');const chooser=await pending;A(chooser.isMultiple());await chooser.setFiles(upload);await p.waitForFunction(()=>window.__r106.files.length===1);await fence(p,before);
 A.deepEqual(await p.evaluate(()=>window.__r106.files[0]),[{name:NAME,bytes:wire.length}]);
 await activate(p,view,'tab-tree');const scene=await snap(p);A.deepEqual(scene.tree.map(x=>x.name),[TARGET,PEER]);const node=scene.tree[0];
 const row=p.locator('#tree > [role=treeitem][data-node-id="'+node.id+'"]');await row.scrollIntoViewIfNeeded();if(view==='mobile')await row.tap();else await row.click();
 await fence(p,scene.serial);const selected=await snap(p);A.equal(selected.selected,TARGET);A.equal(selected.selectedId,node.id);A.equal(selected.imported.nodeId,String(node.id));A(selected.imported.current.rotation[2]>.59&&selected.imported.current.rotation[3]>.79);hist(selected,0);
 await activate(p,view,'tab-inspector');const b=await snap(p);await activate(p,view,'gizmo-visible');await fence(p,b.serial);const visible=await snap(p);config(visible);hist(visible,0);
 const ev=await events(p,n);for(const id of ['open','tab-tree','tab-inspector','gizmo-visible'])A(ev.some(x=>x.type==='click'&&x.id===id&&x.trusted),id);
 A(ev.some(x=>x.type==='change'&&x.id==='file'&&x.trusted));A(ev.some(x=>x.type==='click'&&x.node===String(node.id)&&x.trusted));
 return {selected,visible,events:ev,files:await p.evaluate(()=>window.__r106.files.slice()),fixture:M(wire)};
}
function save(raw,name,b){fs.writeFileSync(path.join(raw,name),b,{flag:'wx'});return{file:name,...M(b)}}
async function capture(p,raw,stem){
 await fence(p);const row=await p.evaluate(()=>{
  const s=window.__r106.snapshot(),c=$('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  const doc=studio.export_scene_json();let enc='';for(let i=0;i<b.length;i+=16384)enc+=String.fromCharCode(...b.subarray(i,i+16384));
  return {state:s,doc,rgba:btoa(enc)};
 });
 const s=row.state,b=Buffer.from(row.rgba,'base64'),d=Buffer.from(row.doc,'utf8');A.equal(b.length,s.frame.physical[0]*s.frame.physical[1]*4);A(b.every((x,i)=>i%4!==3||x===255));A(b.some((x,i)=>i%4!==3&&x!==b[i%4]));
 A.equal(s.scene,10);A.equal(s.frame.scene,'10');A.equal(s.backend,CPU);A(!s.dirty&&!s.busy&&!s.playing&&!s.frame.hidden&&s.frame.gpuHidden);A.equal(s.selected,TARGET);A.equal(s.captured,s.dragging);
 const doc=JSON.parse(d);A.equal(doc.nodes.length,2);A.deepEqual(doc.nodes.map(n=>n.name),[TARGET,PEER]);A.deepEqual(doc.nodes[0].translation.map(x=>Math.fround(x===0?0:x)),s.imported.current.translation.map(x=>Math.fround(x===0?0:x)));
 return {state:s,pixel:save(raw,stem+'.rgba',b),document:save(raw,stem+'.json',d)};
}
const rb=(r,raw,k)=>read(path.join(raw,r[k].file)),doc=(r,raw)=>JSON.parse(rb(r,raw,'document'));
function eqRaw(a,b,raw,kind='both'){if(kind!=='document')same(rb(a,raw,'pixel'),rb(b,raw,'pixel'));if(kind!=='pixel')same(rb(a,raw,'document'),rb(b,raw,'document'))}
function changedPixel(a,b,raw){A(!rb(a,raw,'pixel').equals(rb(b,raw,'pixel')),'expected literal different frame')}
function translationOnly(a,b,raw){
 const x=doc(a,raw),y=doc(b,raw);A.notDeepEqual(x.nodes[0].translation,y.nodes[0].translation);const v=y.nodes[0].translation,w=x.nodes[0].translation;A(Math.abs(v[0]-w[0])<=1e-6&&Math.abs(v[2]-w[2])<=1e-6&&Math.abs(v[1]-w[1])>.01);
 y.nodes[0].translation=x.nodes[0].translation;A.deepEqual(y,x);changedPixel(a,b,raw);
}
function camProjection(doc,v){
 const c=doc.camera,sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>a.map(x=>x/Math.hypot(...a));
 const front=unit(sub(c.target,c.eye)),right=unit(cross(front,c.up)),up=cross(right,front),q=sub(v,c.eye),z=dot(q,front),t=Math.tan(c.fov_y/2);
 return [dot(q,right)/(z*t*c.aspect),dot(q,up)/(z*t),z];
}
async function pointerPoints(p,raw,ready){
 const d=doc(ready,raw),o=d.nodes[0].translation,c=d.camera,l=Math.max(.25,Math.min(10,Math.hypot(...c.eye.map((x,i)=>x-o[i]))*.18));
 const ndc=[.65,1.05,1.35].map(k=>camProjection(d,[o[0],o[1]+l*k,o[2]]));
 const q=await p.evaluate(ndc=>{const r=vp.getBoundingClientRect();return ndc.map(v=>{const x=r.x+(v[0]+1)*r.width/2,y=r.y+(1-v[1])*r.height/2;return {x,y,ndc:v,hit:document.elementFromPoint(x,y)?.tagName}})},ndc);
 A.deepEqual(q.map(x=>x.hit),['CANVAS','CANVAS','CANVAS']);A(Math.hypot(q[0].x-q[1].x,q[0].y-q[1].y)>4&&Math.hypot(q[1].x-q[2].x,q[1].y-q[2].y)>3);return q;
}
const touch=(cdp,type,points)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:points.map(v=>({id:11,x:v.x,y:v.y,radiusX:2,radiusY:2,force:.8}))});
async function begin(p,c,view,raw,ready,put){
 await p.locator('#viewport').scrollIntoViewIfNeeded();const points=await pointerPoints(p,raw,ready),n=await mark(p),cdp=view==='mobile'?await c.newCDPSession(p):null;
 if(cdp)await touch(cdp,'touchStart',[points[0]]);else{await p.mouse.move(points[0].x,points[0].y);await p.mouse.down()}
 await settle(p);const down=(await events(p,n)).filter(x=>x.type==='pointerdown');A.equal(down.length,1);A(down[0].trusted&&down[0].tag==='CANVAS'&&down[0].pointerType===(cdp?'touch':'mouse'));
 const s=await snap(p),owner=down[0].pointer;A(s.dragging&&s.captured&&s.owner===owner&&s.focus.id==='viewport');const ptr=cdp?'touch':'mouse';
 async function move(i){const b=await snap(p);if(cdp)await touch(cdp,'touchMove',[points[i]]);else await p.mouse.move(points[i].x,points[i].y);await fence(p,b.serial)}
 await move(1);const held=await put('held1');config(held.state);hist(held.state,0);A(held.state.dragging&&held.state.owner===owner);translationOnly(ready,held,raw);
 return {owner,ptr,points,n,cdp,move,held};
}
function held(s,g){A(s.dragging&&s.captured&&s.owner===g.owner);hist(s,0)}
async function key(p,g,key){
 const before=await snap(p);held(before,g);A.equal(before.focus.id,'viewport');const n=await mark(p);await p.keyboard.press(key);await fence(p);const e=(await events(p,n)).filter(x=>x.type==='keydown');
 A.equal(e.length,1);A(e[0].trusted&&e[0].id==='viewport'&&e[0].key===key&&e[0].owner===g.owner&&e[0].captured);held(await snap(p),g);return e;
}
async function toolbar(p,g,id,selectKey){
 const before=await snap(p);held(before,g);const control=id==='gizmo-mode'?before.controls.mode:before.controls.space,n=await mark(p);
 let route,blocked=control.disabled;
 if(blocked){
  // Actual Tab traversal must skip native-disabled select. The source's
  // focusable visibility button remains the documented next interaction.
  route=await tabTo(p,'gizmo-visible');A(!route.some(f=>f.id===id));
 }else{
  route=await tabTo(p,id,before.focus.id==='gizmo-space'&&id==='gizmo-mode');await p.keyboard.press(selectKey);
 }
 await fence(p);const after=await snap(p),ev=await events(p,n);held(after,g);
 if(!blocked){A(ev.some(e=>e.type==='keydown'&&e.id===id&&e.key===selectKey&&e.trusted&&e.owner===g.owner));A(ev.some(e=>e.type==='change'&&e.id===id&&e.trusted&&e.owner===g.owner));}
 else A(!ev.some(e=>e.id===id&&['input','change','keydown'].includes(e.type)));
 return {id,blocked,route,events:ev};
}
async function visibility(p,g){
 const n=await mark(p),route=await tabTo(p,'gizmo-visible');const b=await snap(p);held(b,g);A.equal(b.focus.id,'gizmo-visible');
 await p.keyboard.press('Enter');await fence(p);const ev=await events(p,n),after=await snap(p);held(after,g);
 A(ev.some(e=>e.type==='keydown'&&e.id==='gizmo-visible'&&e.key==='Enter'&&e.trusted&&e.owner===g.owner));A(ev.some(e=>e.type==='click'&&e.id==='gizmo-visible'&&e.trusted&&e.owner===g.owner));
 return {route,events:ev};
}
async function end(p,g,kind,put){
 const s=await snap(p);held(s,g);let cancelEvents=[];
 if(kind==='escape'){
  // Tab/blur must not retire capture. Then actual skip link restores viewport
  // focus, and a real Escape performs the existing native rollback.
  await tabTo(p,'gizmo-visible');held(await snap(p),g);await viewport(p);held(await snap(p),g);
  const n=await mark(p);await p.keyboard.press('Escape');await settle(p);cancelEvents=await events(p,n);A(cancelEvents.some(e=>e.type==='keydown'&&e.key==='Escape'&&e.trusted&&e.id==='viewport'));
  await p.mouse.up();
 } else if(g.cdp) await touch(g.cdp,kind==='cancel'?'touchCancel':'touchEnd',[]);
 else await p.mouse.up();
 await p.waitForFunction(()=>!gizmoDragging()&&!dirty&&!busy);const row=await put('released'),ev=await events(p,g.n);
 A(!row.state.dragging&&!row.state.captured&&row.state.owner===null);A(ev.some(e=>e.type===(kind==='cancel'?'pointercancel':'pointerup')&&e.pointer===g.owner&&e.pointerType===g.ptr&&e.trusted));
 A(ev.some(e=>e.type==='gotpointercapture'&&e.pointer===g.owner&&e.trusted));A(ev.some(e=>e.type==='lostpointercapture'&&e.pointer===g.owner&&e.trusted));
 if(g.cdp)await g.cdp.detach();return {row,proof:{owner:g.owner,pointerType:g.ptr,points:g.points,events:ev,cancelEvents,kind}};
}
async function idleKey(p,k,put,name){
 await viewport(p);const n=await mark(p),s=await snap(p);await p.keyboard.press(k);await fence(p,s.serial);const row=await put(name),ev=(await events(p,n)).filter(x=>x.type==='keydown');A(ev.length===1&&ev[0].id==='viewport'&&ev[0].key===k&&ev[0].trusted&&ev[0].owner===null);return {row,events:ev};
}
async function clean(p,view,put,name){
 const b=await snap(p);if(b.native.visible){await activate(p,view,'gizmo-visible');await fence(p,b.serial)}else await fence(p);
 const row=await put(name);A(!row.state.native.visible);return row;
}
async function lane(browser,origin,url,name,view,kind,upload,wire,raw,signals){
 const mobile=view==='mobile',size=mobile?{width:390,height:844}:{width:1440,height:900},c=await browser.newContext({viewport:size,reducedMotion:'reduce',...(mobile?{isMobile:true,hasTouch:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);
 p.on('pageerror',e=>signals.errors.push({name,message:e.message}));p.on('console',m=>{if(m.type()==='error')signals.errors.push({name,message:m.text()})});p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push(r.url())});p.on('response',r=>{if(r.status()>=400)signals.http.push({url:r.url(),status:r.status()})});
 const caps={},actions={};const put=async n=>{A(!(n in caps));return caps[n]=await capture(p,raw,name+'-'+n)};
 try{
  await p.goto(url,{waitUntil:'load'});await wait(p,0);await install(p);
  actions.setup=await setup(p,view,upload,wire);const ready=await put('ready');config(ready.state);hist(ready.state,0);
  const g=await begin(p,c,view,raw,ready,put);let target=null;
  if(kind==='keys'){
   for(const k of ['x','e','s','g']){actions[k]=await key(p,g,k);await put('key-'+k)}
   const keys=['x','e','s','g'].map(k=>caps['key-'+k]);
   const frozen=keys.every(r=>r.state.native.mode==='Translate'&&r.state.native.requestedSpace==='World'&&r.state.native.visible);
   const old=[['Translate','Local'],['Rotate','Local'],['Scale','Local'],['Translate','Local']].every(([m,s],i)=>keys[i].state.native.mode===m&&keys[i].state.native.requestedSpace===s&&keys[i].state.native.visible);
   A(frozen!==old,'ambiguous key route');target=frozen;
   for(const r of keys){held(r.state,g);eqRaw(g.held,r,raw,'document');if(frozen)eqRaw(g.held,r,raw); }
   if(old){changedPixel(g.held,keys[0],raw);changedPixel(keys[0],keys[1],raw);changedPixel(keys[1],keys[2],raw);changedPixel(keys[2],keys[3],raw)}
  }else if(kind==='toolbar'){
   actions.space=await toolbar(p,g,'gizmo-space','End');const space=await put('toolbar-space');
   actions.mode=await toolbar(p,g,'gizmo-mode','End');const mode=await put('toolbar-mode');
   actions.visibility=await visibility(p,g);const v=await put('toolbar-visibility');
   const frozen=[space,mode,v].every(r=>r.state.native.mode==='Translate'&&r.state.native.requestedSpace==='World'&&r.state.native.visible);
   const old=space.state.native.mode==='Translate'&&space.state.native.requestedSpace==='Local'&&mode.state.native.mode==='Scale'&&mode.state.native.requestedSpace==='Local'&&!v.state.native.visible;
   A(frozen!==old,'ambiguous toolbar route');target=frozen;
   A.equal(actions.space.blocked,frozen);A.equal(actions.mode.blocked,frozen);
   for(const r of [space,mode,v]){held(r.state,g);eqRaw(g.held,r,raw,'document');if(frozen)eqRaw(g.held,r,raw);}
   if(old){changedPixel(g.held,space,raw);changedPixel(space,mode,raw);changedPixel(mode,v,raw)}
   if(frozen)A.equal(v.state.controls.visible.aria,'true');
  }
  const cancelling=kind==='escape'||kind==='cancel';
  if(!cancelling){await g.move(2);const r=await put('held2');held(r.state,g);
   if(kind==='toolbar'&&target===false){eqRaw(caps['toolbar-visibility'],r,raw);eqRaw(g.held,r,raw,'document')}
   else translationOnly(g.held,r,raw);
  }
  const e=await end(p,g,cancelling?kind:'commit',put);actions.end=e.proof;
  if(cancelling){hist(e.row.state,0);eqRaw(ready,e.row,raw,'document');config(e.row.state)}
  else{hist(e.row.state,1);eqRaw(caps.held2,e.row,raw,'document')}
  // After release controls must be usable again. This is independently
  // asserted on both views' no-key baseline, after successful commit.
  A(!e.row.state.controls.mode.disabled&&!e.row.state.controls.space.disabled&&e.row.state.controls.visible.aria==='false');
  let idle=[];
  if(kind==='control'){
   const i1=await idleKey(p,'e',put,'idle-e');config(i1.row.state,'Rotate','World');hist(i1.row.state,1);eqRaw(e.row,i1.row,raw,'document');changedPixel(e.row,i1.row,raw);
   const i2=await idleKey(p,'x',put,'idle-x');config(i2.row.state,'Rotate','Local');hist(i2.row.state,1);eqRaw(i1.row,i2.row,raw,'document');changedPixel(i1.row,i2.row,raw);
   const i3=await idleKey(p,'s',put,'idle-s');config(i3.row.state,'Scale','Local');hist(i3.row.state,1);eqRaw(i2.row,i3.row,raw,'document');changedPixel(i2.row,i3.row,raw);
   const i4=await idleKey(p,'g',put,'idle-g');config(i4.row.state,'Translate','Local');hist(i4.row.state,1);eqRaw(i3.row,i4.row,raw,'document');changedPixel(i3.row,i4.row,raw);
   idle=[i1.events,i2.events,i3.events,i4.events];
  }
  const cleaned=await clean(p,view,put,'clean');eqRaw(e.row,cleaned,raw,'document');
  if(!cancelling){await activate(p,view,'tab-tree');const b=await snap(p);await activate(p,view,'undo-edit');await fence(p,b.serial);const undone=await put('undone');hist(undone.state,0,1);eqRaw(ready,undone,raw,'document');A(!undone.state.native.visible)}
  return {name,view,kind,size,target,caps,actions,idle,events:await p.evaluate(()=>window.__r106.events.slice())};
 }finally{await c.close()}
}
async function main(){
 A.equal(process.argv.length,7);const [T,BP,P,prep]=process.argv.slice(2,6).map(x=>fs.realpathSync(x)),raw=path.resolve(process.argv[6]);A(!fs.existsSync(raw));fs.mkdirSync(raw);
 const source=provenance(T,BP,P,prep),wire=read(path.join(T,BASE,'fixture.glb'));A.deepEqual(M(wire),source.fixture);A.equal(H(wire),'c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f');
 const dir=fs.mkdtempSync(path.join(fs.realpathSync(os.tmpdir()),'r106-gizmo-')),upload=path.join(dir,NAME);fs.writeFileSync(upload,wire,{flag:'wx',mode:0o600});A(read(upload).equals(wire));
 const html=read(path.join(P,'studio/index.html'));const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}A.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html)}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/?scene=gltf-pbr-gallery#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{
  browser=await chromium.launch({headless:true,args:['--no-sandbox']});const records=[];for(const [name,view,kind]of cases){const w=await lane(browser,origin,url,name,view,kind,upload,wire,raw,signals);const trace=save(raw,name+'.trace.json',Buffer.from(JSON.stringify(w)));records.push({name,view,kind,target:w.target,trace});}
  A.deepEqual(signals,{errors:[],external:[],http:[]});A.equal(require('playwright/package.json').version,'1.62.1');
  const targets=records.filter(x=>x.target!==null);A.equal(targets.length,3);A(targets.every(x=>x.target===targets[0].target),'mixed target outcomes');
  const passed=targets.every(x=>x.target===true);console.log(JSON.stringify({schema:'tria-r106-gizmo-config-browser-v1',source,browser:browser.version(),playwright:'1.62.1',fixture:M(wire),records,signals,targetPassed:passed},null,2));if(!passed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r));fs.rmSync(dir,{recursive:true,force:true})}
}
main().catch(e=>{console.error('R106_GIZMO_CONFIG_SETUP_FAILURE',e);process.exitCode=2});
