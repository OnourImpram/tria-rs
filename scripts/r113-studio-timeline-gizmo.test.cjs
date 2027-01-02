'use strict';
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {test}=require('node:test'),{createHash}=require('node:crypto');
const src=fs.readFileSync(process.env.TRIA_R113_STUDIO_SOURCE||path.join(__dirname,'../apps/studio/index.html')),text=src.toString('utf8'),H=b=>createHash('sha256').update(b).digest('hex');
const marks=[['scenes','const SCENES = [','// Exact scene-builder file'],['state','let t = 0, yaw =','const forcedCpu ='],['timeline','function syncTimelinePosition() {','function syncSelectedClipRange() {'],['render','function renderFrame() {','// Orbit, zoom, gizmo manipulation'],['pointer','// Orbit, zoom, gizmo manipulation','// Wire controls'],['transport', "$('play').onclick =", "$('engine').onchange ="]];
const blocks=marks.map(([id,a,b])=>{A.equal(text.split(a).length,2,id);A.equal(text.split(b).length,2,id);A(text.indexOf(a)<text.indexOf(b));return[id,text.slice(text.indexOf(a),text.indexOf(b))]});
console.log('R113_TIMELINE_SOURCE '+JSON.stringify({sourceSHA256:H(src),segments:Object.fromEntries(blocks.map(([i,b])=>[i,H(b)]))}));
function harness(mode=10){
 const updates=[],moves=[],captures=new Set(),controls=new Map(),signals=[];let ctx;
 const $=id=>{if(!controls.has(id))controls.set(id,{id,value:'',textContent:'',hidden:false,dataset:{},width:4,height:3,setAttribute(){}});return controls.get(id)};
 $('speed').value='1';$('light').value='-16';$('engine').value='cpu';$('scrub').max='10';
 const vp={getBoundingClientRect:()=>({width:4,height:3,left:0,top:0}),focus(){},setPointerCapture:id=>captures.add(id),hasPointerCapture:id=>captures.has(id),releasePointerCapture:id=>captures.delete(id),addEventListener(){}};
 const native={update(w,h,t,yaw,pitch,zoom){updates.push({w,h,t,yaw,pitch,zoom})},cpu(w,h){return new Uint8Array(w*h*4)},gizmo_pointer_down(){return true},gizmo_pointer_move(){moves.push({...updates.at(-1)});return true},gizmo_pointer_up(){return true},gizmo_pointer_cancel(){return true}};
 const noops=['updateAdvancedPostStatus','updateTelemetryUI','updatePlayIcon','invalidatePendingLegacyImport','syncGizmoControls','syncStaticGlbExport','syncSceneEditActions','syncLocalTranslationControls','syncLocalScaleControls','syncLocalRotationControls','syncImportedTransformControls','syncFrameSelectionControls','syncLocalNameControls','syncLocalVisibilityControls','syncAuthoredRoughnessControls','syncAuthoredBaseColorControls','syncAuthoredMetallicControls','syncClipPreviewControls'];
 ctx=vm.createContext({$,vp,__native:native,matchMedia:()=>({matches:true}),devicePixelRatio:1,performance:{now:()=>1},document:{hidden:false},requestAnimationFrame(){},cpuCtx:{putImageData(){}},ImageData:class{},clamp:(x,a,b)=>Math.max(a,Math.min(b,x)),signal:(...a)=>signals.push(a),fmtErr:e=>e.message,...Object.fromEntries(noops.map(k=>[k,()=>{}]))});
 const run=s=>vm.runInContext(s,ctx);for(const [id,b] of blocks)vm.runInContext(b,ctx,{filename:'literal-studio-'+id+'.js'});
 run('studio=__native;mode='+mode+';gpu=null;renderFrame()');
 const event={target:{tagName:'CANVAS'},button:0,buttons:1,pointerId:7,x:2,y:1.5};
 const snap=()=>({t:run('t'),playing:run('playing'),owner:run('gizmoDragOwner'),serial:run('renderSerial'),last:{...updates.at(-1)},moves:moves.map(x=>({...x})),signals:[...signals]});
 return {snap,down(){vp.onpointerdown(event);run('renderFrame()')},move(){vp.onpointermove({...event,y:1.1});run('renderFrame()')},up(){vp.onpointerup(event);run('renderFrame()')},cancel(){vp.onpointercancel(event);run('renderFrame()')},scrub(t){$('scrub').value=String(t);$('scrub').oninput();run('renderFrame()')},play(){ $('play').onclick() },tick(n){run('tick('+n+')')}};
}
const log=(label,row)=>console.log('R113_TIMELINE_ROW '+JSON.stringify({label,...row}));
function heldRoute(route){const f=harness();f.down();f.move();const before=f.snap();A.equal(before.owner,7);if(route==='scrub')f.scrub(2);else{f.play();f.tick(1000);f.tick(1100);f.tick(1200);A.equal(f.snap().playing,true);f.play()}const at=f.snap();A(at.t>before.t);A.equal(at.owner,7);A.equal(at.last.t,at.t);f.move();const moved=f.snap();f.up();const released=f.snap();A.equal(released.owner,null);A.equal(released.last.yaw,.65+released.t*.22);log('held-'+route,{before,at,moved,released});A.equal(at.last.yaw,before.last.yaw);A.equal(moved.moves.at(-1).yaw,before.last.yaw);A.deepEqual(at.signals,[]);}
test('R113_REQUIRED held scrub advances time without changing captured camera basis',()=>heldRoute('scrub'));
test('R113_REQUIRED live playback advances time without changing captured camera basis',()=>heldRoute('playback'));
test('R113_POSITIVE idle local timeline still orbits and scrubs',()=>{const f=harness(),before=f.snap();f.scrub(2);const after=f.snap();A.equal(after.last.yaw,.65+.44);A.equal(after.t,2);A.equal(after.owner,null);log('idle-local',{before,after})});
test('R113_POSITIVE nonlocal timeline preserves camera yaw',()=>{const f=harness(0),before=f.snap();f.scrub(2);const after=f.snap();A.equal(after.last.yaw,before.last.yaw);A.equal(after.t,2);log('nonlocal',{before,after})});
test('R113_POSITIVE cancel clears ownership and resumes normal local timeline camera',()=>{const f=harness();f.down();f.scrub(2);f.cancel();const after=f.snap();A.equal(after.owner,null);A.equal(after.last.yaw,.65+.44);f.scrub(3);const fresh=f.snap();A.equal(fresh.last.yaw,.65+.66);log('cancel',{after,fresh})});
