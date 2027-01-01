'use strict';
// Real accepted CPU/WASM page, real trusted mouse, CDP touch and keyboard.
// Observer reads native state and canvas bytes; no product handler is replaced.
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http'),os=require('node:os');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const H=b=>createHash('sha256').update(b).digest('hex'),M=b=>({bytes:b.length,sha256:H(b)});
const B='0e579d037f6efdcce8376e1d4838f16261943333',BT='10c59554dfed2a94ade304525ba84038a31d1d37',BASE='scripts/r107-studio-gizmo-camera/',NAME='r107-gizmo-camera.glb',TARGET='R106Rotated',PEER='R106Peer',CPU='CPU · Rust/WASM',PFX='/tria-rs/';
const cases=[['desktop-control','desktop','control'],['desktop-wheel','desktop','wheel'],['desktop-keys','desktop','keys'],['desktop-toolbar','desktop','toolbar'],['mobile-control','mobile','control'],['mobile-keys','mobile','keys'],['desktop-escape','desktop','escape'],['mobile-cancel','mobile','cancel']];
const read=p=>{A(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...a)=>execFileSync('git',['-C',r,...a],{maxBuffer:32*1024*1024,env:{...process.env,GIT_NO_LAZY_FETCH:'1',GIT_TERMINAL_PROMPT:'0'}});
function ct(r){const [commit,tree]=git(r,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');A.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);return{commit,tree}}
function provenance(t,b,p,prep){
 const host=ct(t),source=ct(b),q=read(prep),v=JSON.parse(q),runner={runId:Number(process.env.GITHUB_RUN_ID),attempt:Number(process.env.GITHUB_RUN_ATTEMPT),job:process.env.GITHUB_JOB};
 A.equal(host.commit,process.env.GITHUB_SHA);A.equal(source.tree,'b08c3a0da8be2025facaed47e19689a3d3102045');A.notEqual(source.commit,host.commit);
 for(const r of [t,b])A.deepEqual(git(r,'rev-list','--parents','-n','1','HEAD').toString().trim().split(' ').slice(1),[B]);
 A.deepEqual(v.host,host);A.deepEqual(v.source,source);A.deepEqual(v.runner,runner);A.deepEqual(v.compileOrigin,runner);A.equal(v.schema,'tria-r107-gizmo-camera-current-prepared-v1');A.equal(v.reusedAcceptedMain,false);A.equal(v.reusedCurrentPagesBuild,true);
 A.deepEqual(M(read(path.join(p,'studio/index.html'))),{bytes:v.studio.bytes,sha256:v.studio.sha256});
 return {host,source,runner,prepared:M(q),compileOrigin:v.compileOrigin,studio:v.studio,acceptedOrigin:v.acceptedOrigin,acceptedOld:v.acceptedOld,fixture:v.fixture,reusedCurrentPagesBuild:true,reusedAcceptedMain:false};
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
    serial:Number(c.dataset.renderSerial),rect:(()=>{const r=vp.getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height}})(),frame:{scene:c.dataset.renderedScene,physical:[c.width,c.height],hidden:c.hidden,gpuHidden:$('gpu').hidden},
    cameraControls:{out:control('out'),in:control('in'),reset:control('reset')},controls:{mode:control('gizmo-mode'),space:control('gizmo-space'),visible:control('gizmo-visible'),status:$('gizmo-effective').textContent},
    focus:{id:a.id,node:a.dataset?.nodeId??null,tag:a.tagName,path:domPath(a),has:document.hasFocus()},backend:$('backend').textContent,engine:$('engine').value,
    address:{path:location.pathname,query:location.search,hash:location.hash,nav:performance.getEntriesByType('navigation').length,timeOrigin:performance.timeOrigin}};
  };
  const event=e=>{const owner=oid(),x=e.target.closest?.('button,input,select,textarea,[role=treeitem]')??e.target;
   q.events.push({type:e.type,id:x.id??'',tag:x.tagName??'',node:x.dataset?.nodeId??null,trusted:e.isTrusted,key:e.key??null,prevented:e.defaultPrevented,
    pointer:Number.isInteger(e.pointerId)?e.pointerId:null,pointerType:e.pointerType??null,x:Number.isFinite(e.clientX)?e.clientX:null,y:Number.isFinite(e.clientY)?e.clientY:null,
    deltaY:Number.isFinite(e.deltaY)?e.deltaY:null,deltaMode:Number.isInteger(e.deltaMode)?e.deltaMode:null,value:x.tagName==='SELECT'?x.value:null,owner,captured:owner!==null&&vp.hasPointerCapture(owner)});
   if(e.type==='change'&&x.id==='file')q.files.push([...x.files].map(f=>({name:f.name,bytes:f.size})));
  };
  for(const k of ['click','input','change','focusin','focusout','pointerdown','pointermove','pointerup','pointercancel','gotpointercapture','lostpointercapture'])document.addEventListener(k,event,true);
  window.addEventListener('keydown',event);window.addEventListener('wheel',event);
  Object.defineProperty(window,'__r107',{value:q});
 });
}
const snap=p=>p.evaluate(()=>window.__r107.snapshot());
const mark=p=>p.evaluate(()=>window.__r107.events.length);
const events=(p,n)=>p.evaluate(n=>window.__r107.events.slice(n),n);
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
 const before=(await snap(p)).serial,n=await mark(p),pending=p.waitForEvent('filechooser');await activate(p,view,'open');const chooser=await pending;A(chooser.isMultiple());await chooser.setFiles(upload);await p.waitForFunction(()=>window.__r107.files.length===1);await fence(p,before);
 A.deepEqual(await p.evaluate(()=>window.__r107.files[0]),[{name:NAME,bytes:wire.length}]);
 await activate(p,view,'tab-tree');const scene=await snap(p);A.deepEqual(scene.tree.map(x=>x.name),[TARGET,PEER]);const node=scene.tree[0];
 const row=p.locator('#tree > [role=treeitem][data-node-id="'+node.id+'"]');await row.scrollIntoViewIfNeeded();if(view==='mobile')await row.tap();else await row.click();
 await fence(p,scene.serial);const selected=await snap(p);A.equal(selected.selected,TARGET);A.equal(selected.selectedId,node.id);A.equal(selected.imported.nodeId,String(node.id));A(selected.imported.current.rotation[2]>.59&&selected.imported.current.rotation[3]>.79);hist(selected,0);
 await activate(p,view,'tab-inspector');const b=await snap(p);await activate(p,view,'gizmo-visible');await fence(p,b.serial);const visible=await snap(p);config(visible);hist(visible,0);
 const ev=await events(p,n);for(const id of ['open','tab-tree','tab-inspector','gizmo-visible'])A(ev.some(x=>x.type==='click'&&x.id===id&&x.trusted),id);
 A(ev.some(x=>x.type==='change'&&x.id==='file'&&x.trusted));A(ev.some(x=>x.type==='click'&&x.node===String(node.id)&&x.trusted));
 return {selected,visible,events:ev,files:await p.evaluate(()=>window.__r107.files.slice()),fixture:M(wire)};
}
function save(raw,name,b){fs.writeFileSync(path.join(raw,name),b,{flag:'wx'});return{file:name,...M(b)}}
async function capture(p,raw,stem){
 await fence(p);const row=await p.evaluate(()=>{
  const s=window.__r107.snapshot(),c=$('cpu'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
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
 await p.locator('#viewport').scrollIntoViewIfNeeded();const points=await pointerPoints(p,raw,ready),rect=(await snap(p)).rect,n=await mark(p),cdp=view==='mobile'?await c.newCDPSession(p):null;
 if(cdp)await touch(cdp,'touchStart',[points[0]]);else{await p.mouse.move(points[0].x,points[0].y);await p.mouse.down()}
 await settle(p);const down=(await events(p,n)).filter(x=>x.type==='pointerdown');A.equal(down.length,1);A(down[0].trusted&&down[0].tag==='CANVAS'&&down[0].pointerType===(cdp?'touch':'mouse'));
 const s=await snap(p),owner=down[0].pointer;A(s.dragging&&s.captured&&s.owner===owner&&s.focus.id==='viewport');const ptr=cdp?'touch':'mouse';
 const motion=[];
 async function move(i){
  const b=await snap(p),m=await mark(p);
  if(cdp)await touch(cdp,'touchMove',[points[i]]);else await p.mouse.move(points[i].x,points[i].y);
  await fence(p,b.serial);
  const ev=(await events(p,m)).filter(e=>e.type==='pointermove'&&e.pointer===owner&&e.pointerType===ptr&&e.trusted&&Math.abs(e.x-points[i].x)<=2&&Math.abs(e.y-points[i].y)<=2);
  A(ev.length>0,'actual pointer endpoint');motion.push({index:i,rect:b.rect,event:ev.at(-1)});
 }
 await move(1);const held=await put('held1');config(held.state);hist(held.state,0);A(held.state.dragging&&held.state.owner===owner);translationOnly(ready,held,raw);
 return {owner,ptr,points,rect,down:down[0],motion,n,cdp,move,held};
}
function held(s,g){A(s.dragging&&s.captured&&s.owner===g.owner);hist(s,0)}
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
 if(g.cdp)await g.cdp.detach();return {row,proof:{owner:g.owner,pointerType:g.ptr,points:g.points,rect:g.rect,down:g.down,motion:g.motion,events:ev,cancelEvents,kind}};
}
async function clean(p,view,put,name){
 const b=await snap(p);if(b.native.visible){await activate(p,view,'gizmo-visible');await fence(p,b.serial)}else await fence(p);
 const row=await put(name);A(!row.state.native.visible);return row;
}
const C=s=>({yaw:s.yaw,pitch:s.pitch,zoom:s.zoom,t:s.t}),D=r=>r.state.cameraControls;
const cp=(r,raw)=>doc(r,raw).camera;
const scene=(r,raw)=>{const q=doc(r,raw);delete q.camera;return q};
const cameraSame=(a,b,raw)=>{same(C(a.state),C(b.state));same(cp(a,raw),cp(b,raw))};
const sceneSame=(a,b,raw)=>same(scene(a,raw),scene(b,raw));
function cameraChanged(a,b,raw){A.notDeepEqual(C(a.state),C(b.state));A.notDeepEqual(cp(a,raw),cp(b,raw));sceneSame(a,b,raw);changedPixel(a,b,raw)}
function motionOnly(a,b,raw,allowSame=false){
 const x=scene(a,raw),y=scene(b,raw),u=x.nodes[0].translation,v=y.nodes[0].translation;
 A(Math.abs(u[0]-v[0])<=1e-6&&Math.abs(u[2]-v[2])<=1e-6,'world Y only');y.nodes[0].translation=u;same(x,y);
 if(!allowSame){A(Math.abs(u[1]-v[1])>.01);changedPixel(a,b,raw)}
}
function cameraControls(s,locked){for(const x of Object.values(s.cameraControls)){A(!x.disabled&&x.tabIndex===0,'camera buttons preserve Tab route');if(locked===null)continue;A.equal(x.aria==='true',locked,'actual camera availability')}}
function expectedCamera(s,act,reset){
 const v={...C(s)},clamp=(x,lo,hi)=>Math.max(lo,Math.min(hi,x));
 if(act==='wheel')v.zoom=clamp(v.zoom*Math.exp(.16),.22,3.6);
 else if(act==='ArrowRight')v.yaw-=14*.0085;
 else if(act==='ArrowUp')v.pitch=clamp(v.pitch+12*.0085,-1.5,1.5);
 else if(act==='ArrowLeft')v.yaw+=14*.0085;
 else if(act==='equal')v.zoom=clamp(v.zoom*.85,.22,3.6);
 else if(act==='minus'||act==='out')v.zoom=clamp(v.zoom*1.18,.22,3.6);
 else if(act==='in')v.zoom=clamp(v.zoom*(1/1.18),.22,3.6);
 else if(act==='r'||act==='reset')return C(reset);
 else A.fail('unknown camera action '+act);
 return v;
}
function approxCamera(actual,want){for(const k of ['yaw','pitch','zoom','t'])A(Math.abs(actual[k]-want[k])<1e-12,k+' '+actual[k]+' '+want[k])}
async function viewportKey(p,key,owner=null){
 const b=await snap(p);A.equal(b.focus.id,'viewport');const n=await mark(p);
 await p.keyboard.press(key);await fence(p);
 const ev=(await events(p,n)).filter(q=>q.type==='keydown');
 A(ev.length===1&&ev[0].trusted&&ev[0].id==='viewport'&&ev[0].key===key&&ev[0].owner===owner&&ev[0].captured===(owner!==null)&&ev[0].prevented===true);
 return {events:ev};
}
async function wheel(p,owner=null){
 const n=await mark(p);await p.mouse.wheel(0,160);await p.waitForFunction(n=>window.__r107.events.slice(n).some(e=>e.type==='wheel'),n);await fence(p);
 const ev=(await events(p,n)).filter(q=>q.type==='wheel');A(ev.length===1&&ev[0].trusted&&ev[0].owner===owner&&ev[0].captured===(owner!==null)&&ev[0].deltaY===160&&ev[0].deltaMode===0&&ev[0].prevented===true);
 return {events:ev};
}
async function cameraButton(p,view,id,owner=null){
 const b=await snap(p),n=await mark(p);let route=[];
 // Captured pointer must stay the only pointer. Activate actual keyboard
 // focusable buttons, not an injected click or second mouse pointer.
 if(owner!==null||view==='desktop'){
  route=await tabTo(p,id);await p.keyboard.press('Enter');
 }else await activate(p,view,id);
 await fence(p);const ev=await events(p,n);
 A(ev.some(q=>q.type==='click'&&q.id===id&&q.trusted&&q.owner===owner&&q.captured===(owner!==null)),'trusted camera button '+id);
 if(owner!==null||view==='desktop')A(ev.some(q=>q.type==='keydown'&&q.id===id&&q.key==='Enter'&&q.trusted&&q.owner===owner&&q.captured===(owner!==null)));
 A.equal((await snap(p)).owner,owner);return {route,events:ev};
}
const HELD_OPS={wheel:['wheel'],keys:['ArrowRight','ArrowUp','equal','minus','r'],toolbar:['out','in','reset']};
async function preCamera(p,put,initial){
 // All mouse and touch contexts acquire the same non-default initial camera
 // within each view. Consequently reset is an observable target, never a no-op.
 await viewport(p);const before=await snap(p),a=await viewportKey(p,'ArrowRight'),one=await snap(p);approxCamera(C(one),expectedCamera(before,'ArrowRight',initial));
 const z=await viewportKey(p,'-'),two=await snap(p);approxCamera(C(two),expectedCamera(one,'minus',initial));
 A.notDeepEqual(C(before),C(two));return {before,one,two,events:[...a.events,...z.events]};
}
async function captureAction(p,g,view,act,previous,put,initial,raw){
 held(previous.state,g);const want=expectedCamera(previous.state,act,initial);
 let action;
 if(act==='wheel')action=await wheel(p,g.owner);
 else if(['out','in','reset'].includes(act))action=await cameraButton(p,view,act,g.owner);
 else action=await viewportKey(p,{equal:'=',minus:'-'}[act]??act,g.owner);
 const row=await put('act-'+act);held(row.state,g);config(row.state);
 sceneSame(previous,row,raw);
 const frozen=JSON.stringify(C(row.state))===JSON.stringify(C(previous.state));
 if(frozen){cameraSame(previous,row,raw);eqRaw(previous,row,raw);cameraControls(row.state,true)}
 else {approxCamera(C(row.state),want);cameraChanged(previous,row,raw);cameraControls(row.state,false)}
 return {row,action:{act,frozen,expected:want,events:action.events,route:action.route??[]}};
}
async function idleActions(p,view,prev,put,initial,raw){
 const actions={};await viewport(p);let before=prev;
 const i=await viewportKey(p,'ArrowLeft');let r=await put('idle-orbit');cameraChanged(before,r,raw);approxCamera(C(r.state),expectedCamera(before.state,'ArrowLeft',initial));cameraControls(r.state,false);actions.orbit=i;before=r;
 if(view==='desktop'){await p.locator('#viewport').scrollIntoViewIfNeeded();const q=await p.evaluate(()=>{const v=vp.getBoundingClientRect();return{x:v.x+v.width*.45,y:v.y+v.height*.47}});await p.mouse.move(q.x,q.y);actions.zoom=await wheel(p)}
 else actions.zoom=await cameraButton(p,view,'out');
 r=await put('idle-zoom');cameraChanged(before,r,raw);approxCamera(C(r.state),expectedCamera(before.state,view==='desktop'?'wheel':'out',initial));before=r;
 await viewport(p);actions.reset=await cameraButton(p,view,'reset');r=await put('idle-reset');cameraChanged(before,r,raw);approxCamera(C(r.state),C(initial));cameraControls(r.state,false);
 return actions;
}
async function lane(browser,origin,url,name,view,kind,upload,wire,raw,signals){
 const mobile=view==='mobile',size=mobile?{width:390,height:844}:{width:1440,height:900};
 const c=await browser.newContext({viewport:size,reducedMotion:'reduce',...(mobile?{isMobile:true,hasTouch:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);
 p.on('pageerror',e=>signals.errors.push({name,message:e.message}));p.on('console',m=>{if(m.type()==='error')signals.errors.push({name,message:m.text()})});p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push(r.url())});p.on('response',r=>{if(r.status()>=400)signals.http.push({url:r.url(),status:r.status()})});
 const caps={},actions={};const put=async n=>{A(!(n in caps));return caps[n]=await capture(p,raw,name+'-'+n)};
 try{
  await p.goto(url,{waitUntil:'load'});await wait(p,0);await install(p);actions.setup=await setup(p,view,upload,wire);const initial=actions.setup.visible;
  actions.preCamera=await preCamera(p,put,initial);const ready=await put('ready');config(ready.state);hist(ready.state,0);cameraControls(ready.state,false);
  const g=await begin(p,c,view,raw,ready,put);cameraSame(ready,g.held,raw);let target=null,prev=g.held;
  const ops=HELD_OPS[kind]??[];actions.camera=[];
  for(const op of ops){const q=await captureAction(p,g,view,op,prev,put,initial,raw);actions.camera.push(q.action);prev=q.row}
  if(ops.length){target=actions.camera.every(x=>x.frozen);A(target||actions.camera.every(x=>!x.frozen),'ambiguous mixed camera outcome');cameraControls(g.held.state,target)}
  const cancelling=kind==='escape'||kind==='cancel';
  if(!cancelling){await g.move(2);const r=await put('held2');held(r.state,g);cameraSame(prev,r,raw);motionOnly(prev,r,raw,ops.length>0&&!target)}
  const e=await end(p,g,cancelling?kind:'commit',put);actions.end=e.proof;cameraControls(e.row.state,false);
  if(cancelling){hist(e.row.state,0);cameraSame(ready,e.row,raw);eqRaw(ready,e.row,raw,'document');config(e.row.state)}
  else{hist(e.row.state,1);eqRaw(caps.held2,e.row,raw,'document')}
  const cleaned=await clean(p,view,put,'clean');eqRaw(e.row,cleaned,raw,'document');
  let after=cleaned;
  if(!cancelling){await activate(p,view,'tab-tree');const b=await snap(p);await activate(p,view,'undo-edit');await fence(p,b.serial);const undone=await put('undone');hist(undone.state,0,1);sceneSame(ready,undone,raw);cameraSame(cleaned,undone,raw);A(!undone.state.native.visible);after=undone}
  if(kind==='control'||cancelling)actions.idle=await idleActions(p,view,after,put,initial,raw);
  return {name,view,kind,size,target,caps,actions,events:await p.evaluate(()=>window.__r107.events.slice())};
 }finally{await c.close()}
}
function compare(b,r,raw){
 same(b.actions.end.points,r.actions.end.points);
 same(b.actions.end.rect,r.actions.end.rect);
 for(const k of ['ready','held1'])eqRaw(b.caps[k],r.caps[k],raw);
 const samePose=JSON.stringify(scene(b.caps.held2,raw))===JSON.stringify(scene(r.caps.held2,raw));
 const sameCamera=JSON.stringify(cp(b.caps.held2,raw))===JSON.stringify(cp(r.caps.held2,raw));
 const dy=doc(r.caps.held2,raw).nodes[0].translation[1]-doc(b.caps.held2,raw).nodes[0].translation[1];
 if(r.target){for(const k of ['held2','released','clean','undone'])eqRaw(b.caps[k],r.caps[k],raw);A(samePose&&sameCamera)}
 else A(!sameCamera,'old actual camera divergence');
 return {target:r.name,baseline:b.name,sameCamera,samePose,dy,sceneDiverged:!samePose,actualDisplacementDifference:Math.abs(dy)};
}
async function main(){
 A.equal(process.argv.length,7);const [T,BP,P,prep]=process.argv.slice(2,6).map(x=>fs.realpathSync(x)),raw=path.resolve(process.argv[6]);A(!fs.existsSync(raw));fs.mkdirSync(raw);
 const source=provenance(T,BP,P,prep),wire=read(path.join(T,BASE,'fixture.glb'));A.deepEqual(M(wire),source.fixture);A.equal(H(wire),'c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f');
 const dir=fs.mkdtempSync(path.join(fs.realpathSync(os.tmpdir()),'r107-gizmo-camera-')),upload=path.join(dir,NAME);fs.writeFileSync(upload,wire,{flag:'wx',mode:0o600});A(read(upload).equals(wire));
 const html=read(path.join(P,'studio/index.html'));const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}A.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(html)}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port,url=origin+PFX+'studio/?scene=gltf-pbr-gallery#cpu',signals={errors:[],external:[],http:[]};const {chromium}=require('playwright');let browser;
 try{
  browser=await chromium.launch({headless:true,args:['--no-sandbox']});const records=[],observed=[];
  for(const [name,view,kind]of cases){const w=await lane(browser,origin,url,name,view,kind,upload,wire,raw,signals);observed.push(w);const trace=save(raw,name+'.trace.json',Buffer.from(JSON.stringify(w)));records.push({name,view,kind,target:w.target,trace});}
  A.deepEqual(signals,{errors:[],external:[],http:[]});A.equal(require('playwright/package.json').version,'1.62.1');
  const targets=observed.filter(x=>x.target!==null);A.equal(targets.length,4);A(targets.every(x=>x.target===targets[0].target),'mixed target outcomes');
  const passed=targets.every(x=>x.target===true),comparisons=targets.map(x=>compare(observed.find(b=>b.view===x.view&&b.kind==='control'),x,raw));
  // Camera-only failure and authored transform failure are separate facts.
  // OLD must demonstrate at least one authored displacement divergence;
  // otherwise this is not an admitted scene-transaction correction.
  if(!passed)A(comparisons.some(x=>x.sceneDiverged&&x.actualDisplacementDifference>1e-4),'no material authored divergence');
  console.log(JSON.stringify({schema:'tria-r107-gizmo-camera-browser-v1',source,browser:browser.version(),playwright:'1.62.1',fixture:M(wire),records,comparisons,signals,targetPassed:passed},null,2));if(!passed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r));fs.rmSync(dir,{recursive:true,force:true})}
}
main().catch(e=>{console.error('R107_GIZMO_CAMERA_SETUP_FAILURE',e);process.exitCode=2});
