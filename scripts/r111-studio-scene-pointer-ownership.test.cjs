'use strict';
// Controlled OLD/NEW witness evaluating literal current Studio source; not a
// browser/physical-pointer test. Native renderer calls are explicit spies.
const A=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const {test}=require('node:test'),{createHash}=require('node:crypto');
const source=fs.readFileSync(process.env.TRIA_R111_STUDIO_SOURCE||path.join(__dirname,'../apps/studio/index.html'));
const text=source.toString('utf8'), H=b=>createHash('sha256').update(b).digest('hex');
const markers=[
 ['scenes','const SCENES = [','// Exact scene-builder file'],
 ['replacement','function resetCamera() {','function resetGpuCanvas() {'],
 ['pointer','const pointers = new Map();','// Wire controls'],
 ['legacy-classification','let pendingLegacyImport = null;','function syncTexturedGltfControl() {'],
 ['legacy-request','async function loadAssetFiles(files) {','function chooseLocalTexturedTrio(files) {'],
 ['keyboard','// Keyboard shortcuts (1-9, 0 switch scenes;','new ResizeObserver('],
];
const blocks=markers.map(([id,a,b])=>{A.equal(text.split(a).length,2,id);A.equal(text.split(b).length,2,id);A(text.indexOf(a)<text.indexOf(b));return [id,text.slice(text.indexOf(a),text.indexOf(b))]});
console.log('R111_STUDIO_POINTER_SOURCE '+JSON.stringify({sourceSha256:H(source),segments:Object.fromEntries(blocks.map(([id,b])=>[id,H(b)]))}));

function harness({gizmo=false}={}){
 const events=[], natives=[], captures=new Set(), controls=new Map(), listeners={};
 let ctx, next=0, rejectConstructor=false;
 const ctrl=id=>{if(!controls.has(id))controls.set(id,{id,value:'',textContent:'',checked:false,setAttribute(){},getAttribute(){return null}});return controls.get(id)};
 const run=code=>vm.runInContext(code,ctx), copy=x=>JSON.parse(JSON.stringify(x));
 const vp={id:'viewport',focus(){},closest(){return null},setPointerCapture(id){A(!captures.has(id));captures.add(id);events.push({kind:'capture',id})},
  hasPointerCapture:id=>captures.has(id),
  releasePointerCapture(id){A(captures.has(id));events.push({kind:'release',id,pointers:copy(run('[...pointers.keys()]')),owner:run('gizmoDragOwner')});captures.delete(id);vp.onlostpointercapture({pointerId:id});},
  getBoundingClientRect(){return {left:0,top:0,width:400,height:300}},addEventListener(){}};
 class Native {
  constructor(scene){if(rejectConstructor)throw Error('fixture constructor rejected');this.scene=scene;this.serial=++next;this.picks=[];this.freed=false;this.gizmo=gizmo&&this.serial===1;this.gizmoEvents=[];this.loads=[];natives.push(this)}
  free(){A(!this.freed);this.freed=true;events.push({kind:'free',serial:this.serial})}
  restore_previous_view(){}
  gizmo_pointer_down(x,y){this.gizmoEvents.push(['down',x,y]);return this.gizmo}
  gizmo_pointer_move(x,y){this.gizmoEvents.push(['move',x,y]);return true}
  gizmo_pointer_cancel(){this.gizmoEvents.push(['cancel']);return true}
  gizmo_pointer_up(){this.gizmoEvents.push(['up']);return true}
  pick(x,y){this.picks.push([x,y]);return 'picked-'+this.serial}
  edit_history_preview_json(){return '{"undoCount":0,"redoCount":0,"nextUndo":null,"nextRedo":null}'}
  load(name,data){this.loads.push(name);if(name==='reject.glb')throw Error('fixture load rejected');const hdr=String.fromCharCode(...data.subarray(0,10)).startsWith('#?RADIANCE');if(hdr)return 'HDR:fixture';return 'local fixture loaded'}
 }
 const initial=new Native(0);
 const noops=['clearSceneJsonReport','syncHierarchyFind','syncLighting','syncFrameSelectionControls','updatePresetShare','updatePresetSource','syncPostProcess','syncMaterial','updateContextPanels','refreshClips','refreshShaderPanel','refreshTree','resetShaderRetrievalStatus','syncGizmoControls','syncStaticGlbExport','syncSceneEditActions','syncLocalTranslationControls','syncLocalScaleControls','syncLocalRotationControls','syncImportedTransformControls','syncLocalNameControls','syncLocalVisibilityControls','syncAuthoredRoughnessControls','syncAuthoredBaseColorControls','syncAuthoredMetallicControls','syncClipPreviewControls','syncLocalIblControls','syncLocalImportProblem','clearLocalImportProblem'];
 ctx=vm.createContext({
  vp,$:ctrl,studio:initial,wasm_bindgen:{Studio:Native},mode:0,yaw:.65,pitch:.28,zoom:1,t:0,dirty:false,busy:false,
  previousFrameOrbit:null,treeFocusId:null,treeCollapsed:new Set(),hierarchyFindRows:[],choiceButtons:Array.from({length:10},()=>({setAttribute(){}})),
  clamp:(x,a,b)=>Math.min(b,Math.max(a,x)),fmtErr:e=>e.message,signal:s=>events.push({kind:'signal',text:s}),
  addEventListener:(name,fn)=>{A(!listeners[name]);listeners[name]=fn},LOCAL_ASSET_BYTES:64*1024*1024,
  preserveLocalImportFocus:()=>()=>events.push({kind:'restore-import-focus'}),
  fileExtension:f=>f.name.slice(f.name.lastIndexOf('.')).toLowerCase(),
  predecodeAvifInGltf:async(_,raw)=>raw,
  reportLocalImportFailure:s=>events.push({kind:'import-failure',text:s}),
  localBinName:()=>false,
  ...Object.fromEntries(noops.map(n=>[n,()=>{}])),
 });
 for(const [id,block] of blocks)vm.runInContext(block,ctx,{filename:'literal-studio-'+id+'.js'});
 const snapshot=()=>({...copy(run('({mode,camera:[yaw,pitch,zoom,t],studio:studio.serial,pointers:[...pointers.keys()],gizmo:gizmoDragOwner,moved,picked:$("picked").textContent,dirty,busy})')),capture:[...captures],picks:copy(ctx.studio.picks),gizmoEvents:copy(ctx.studio.gizmoEvents),releases:copy(events.filter(e=>e.kind==='release'))});
 const event=(id,x=200,y=150,buttons=1)=>({pointerId:id,x,y,buttons,button:0,target:{tagName:'CANVAS'}});
 const down=(id=7,x=200,y=150)=>vp.onpointerdown(event(id,x,y));
 const move=(id=7,x=238,y=172)=>vp.onpointermove(event(id,x,y));
 function up(id=7,x=200,y=150){vp.onpointerup(event(id,x,y,0));if(captures.has(id))vp.releasePointerCapture(id)}
 function key(k){let prevented=0;listeners.keydown({target:vp,key:k,altKey:false,ctrlKey:false,metaKey:false,shiftKey:false,getModifierState:()=>false,preventDefault(){prevented++}});A.equal(prevented,1)}
 async function local(name,header='glTF'){const data=Uint8Array.from(Buffer.from(header));await ctx.loadAssetFiles([{name,size:data.length,webkitRelativePath:'',arrayBuffer:async()=>data.buffer}])}
 function replace(route){if(route==='preset'){key('2');return}return local('accepted.glb')}
 return {snapshot,down,move,up,key,local,replace,events,natives,setBusy:v=>{ctx.busy=v},rejectConstructor:()=>{rejectConstructor=true}};
}
const report=(label,row)=>console.log('R111_POINTER_OWNERSHIP '+JSON.stringify({label,...row}));
function admission(f,ids){const s=f.snapshot();A.deepEqual(s.pointers,ids);A.deepEqual(s.capture,ids);A.equal(s.gizmo,null)}
function retired(s,ids){
 A.deepEqual(s.pointers,[]);A.deepEqual(s.capture,[]);A.equal(s.gizmo,null);
 A.deepEqual(s.releases,ids.map(id=>({kind:'release',id,pointers:[],owner:null})));
}
function unchanged(a,b){A.deepEqual(b.camera,a.camera);A.deepEqual(b.picks,a.picks);A.equal(b.picked,a.picked);A.equal(b.mode,a.mode);A.equal(b.studio,a.studio)}

test('R111_REQUIRED held ordinary move cannot orbit or pinch a replacement scene',async()=>{
 const rows=[];
 for(const [route,ids] of [['preset',[7]],['legacy',[7]],['preset',[7,8]]]){
  const f=harness();f.down();if(ids.length===2)f.down(8,250,160);admission(f,ids);
  await f.replace(route);const before=f.snapshot();A.equal(before.mode,route==='preset'?1:10);
  f.move();const after=f.snapshot();for(const id of ids)f.up(id);
  rows.push({route,ids,before,after,final:f.snapshot()});
 }
 for(const row of rows)report('replacement-move',row);
 for(const row of rows){retired(row.before,row.ids);unchanged(row.before,row.after);unchanged(row.before,row.final)}
});
test('R111_REQUIRED unmodified pointer release cannot pick a replacement scene',async()=>{
 const rows=[];
 for(const route of ['preset','legacy']){
  const f=harness();f.down();admission(f,[7]);await f.replace(route);const before=f.snapshot();
  f.up();rows.push({route,before,after:f.snapshot()});
 }
 for(const row of rows)report('replacement-release',row);
 for(const row of rows){retired(row.before,[7]);unchanged(row.before,row.after)}
});
test('R111_POSITIVE ordinary down/up still picks the current scene',()=>{
 const f=harness();f.down();admission(f,[7]);f.up();const s=f.snapshot();A.equal(s.picks.length,1);A.equal(s.picked,'picked-1');A.deepEqual(s.pointers,[]);report('ordinary-pick',s);
});
test('R111_POSITIVE ordinary orbit still changes only the current camera',()=>{
 const f=harness();f.down();const before=f.snapshot();f.move();f.up();const after=f.snapshot();A.notDeepEqual(after.camera,before.camera);A.deepEqual(after.picks,[]);report('ordinary-orbit',after);
});
test('R111_POSITIVE same-scene two-pointer pinch still changes zoom',()=>{
 const f=harness();f.down();f.down(8,250,160);admission(f,[7,8]);const before=f.snapshot();f.move();f.up();f.up(8);const after=f.snapshot();A.notEqual(after.camera[2],before.camera[2]);A.deepEqual(after.camera.slice(0,2),before.camera.slice(0,2));A.deepEqual(after.picks,[]);report('ordinary-pinch',after);
});
test('R111_POSITIVE fresh pointer after a replacement still picks the new scene',()=>{
 const f=harness();f.key('2');const before=f.snapshot();f.down();f.up();const after=f.snapshot();A.equal(before.mode,1);A.equal(after.picks.length,1);A.equal(after.picked,'picked-2');report('fresh-pick',after);
});
test('R111_POSITIVE already owned gizmo capture is retired on replacement',()=>{
 const f=harness({gizmo:true});f.down();A.equal(f.snapshot().gizmo,7);f.key('2');const current=f.snapshot();retired(current,[7]);f.move();f.up();unchanged(current,f.snapshot());A(f.natives[0].freed);A.deepEqual(f.snapshot().gizmoEvents,[]);A.equal(f.natives[0].gizmoEvents.length,1);report('legacy-gizmo-retirement',f.snapshot());
});
test('R111_POSITIVE a busy or rejected preset switch does not retire current ordinary pointer',()=>{
 for(const cause of ['busy','constructor']){
  const f=harness();f.down();
  if(cause==='busy')f.setBusy(true);else f.rejectConstructor();f.key('2');admission(f,[7]);
  f.setBusy(false);const before=f.snapshot();A.equal(before.mode,0);A.equal(before.studio,1);f.move();f.up();const after=f.snapshot();A.notDeepEqual(after.camera,before.camera);report('rejected-switch',{cause,after});
 }
});
test('R111_POSITIVE in-place Radiance magic hydration retains ordinary gesture even with misleading file extension',async()=>{
 const f=harness();f.down();await f.local('probe.glb','#?RADIANCE');admission(f,[7]);const before=f.snapshot();A.equal(before.mode,0);A.equal(before.studio,1);A.deepEqual(f.natives[0].loads,['probe.glb']);A(f.events.some(e=>e.kind==='signal'&&e.text.startsWith('Loaded HDR/EXR')));f.move();f.up();const after=f.snapshot();A.notDeepEqual(after.camera,before.camera);report('in-place-hdr',after);
});
test('R111_POSITIVE failed local asset request retains ordinary gesture',async()=>{
 const f=harness();f.down();await f.local('reject.glb');admission(f,[7]);const before=f.snapshot();A.equal(before.mode,0);A.equal(before.studio,1);A(f.events.some(e=>e.kind==='import-failure'));f.move();f.up();const after=f.snapshot();A.notDeepEqual(after.camera,before.camera);report('rejected-local',after);
});
