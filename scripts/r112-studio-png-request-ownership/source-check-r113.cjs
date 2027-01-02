'use strict';
// Literal source VM witness: controlled native draw, canvas encode and download spies.
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {test}=require('node:test'),{createHash}=require('node:crypto');
const source=fs.readFileSync(process.env.TRIA_R112_STUDIO_SOURCE||path.join(__dirname,'../../apps/studio/index.html'));
const text=source.toString('utf8'),H=b=>createHash('sha256').update(b).digest('hex');
const markers=[['scenes','const SCENES = [','// Exact scene-builder file'],['state','let t = 0, yaw =','const forcedCpu ='],['replacement','function resetCamera() {','function resetGpuCanvas() {'],['render','function renderFrame() {','function tick(now) {'],['shot-handler',"$('shot').onclick =","$('play').onclick ="]];
const blocks=markers.map(([id,a,b])=>{A.equal(text.split(a).length,2,id);A.equal(text.split(b).length,2,id);A(text.indexOf(a)<text.indexOf(b));return[id,text.slice(text.indexOf(a),text.indexOf(b))]});
console.log('R112_STUDIO_PNG_SOURCE '+JSON.stringify({sourceSha256:H(source),segments:Object.fromEntries(blocks.map(([id,b])=>[id,H(b)]))}));
function harness({gpuEnabled=false,gizmo=false}={}){
 const controls=new Map(),downloads=[],signals=[],encodes=[],draws=[],urls=new Map();let ctx,serial=0,rejectConstructor=false,skipNext=false,cpuPending=null,encodePending=[];
 const copy=x=>JSON.parse(JSON.stringify(x)),run=s=>vm.runInContext(s,ctx);
 const ctrl=id=>{if(!controls.has(id))controls.set(id,{id,value:'',textContent:'',checked:false,hidden:false,dataset:{},setAttribute(){}});return controls.get(id)};
 const vp={getBoundingClientRect:()=>({width:4,height:3}),hasPointerCapture:()=>false,releasePointerCapture(){throw Error('unowned capture')}};
 const cpu=ctrl('cpu'),gpu=ctrl('gpu');
 for(const c of [cpu,gpu]){
  c.width=4;c.height=3;c.frame=null;
  c.toBlob=(cb,type)=>{A.equal(type,'image/png');A(c.frame);const frame=copy(c.frame);encodes.push({canvas:c.id,frame});encodePending.push(()=>cb({frame,size:4}))};
 }
 class Native{
  constructor(scene){if(rejectConstructor)throw Error('fixture constructor rejected');this.scene=scene;this.serial=++serial;this.freed=false}
  free(){A(!this.freed);this.freed=true}
  restore_previous_view(){}
  update(){A(!this.freed)}
  cpu(w,h){A(!this.freed);cpuPending={scene:this.scene,serial:this.serial};return new Uint8Array(w*h*4)}
 }
 const backend={draw(native){draws.push({scene:native.scene,serial:native.serial,skipped:skipNext});if(skipNext){skipNext=false;return false}gpu.frame={scene:native.scene,serial:native.serial};return true}};
 const noops=['clearSceneJsonReport','syncHierarchyFind','syncLighting','syncFrameSelectionControls','updatePresetShare','updatePresetSource','syncPostProcess','syncMaterial','updateContextPanels','refreshClips','refreshShaderPanel','refreshTree','resetShaderRetrievalStatus','updateAdvancedPostStatus','updateTelemetryUI'];
 ctx=vm.createContext({__backend:backend,$:ctrl,vp,wasm_bindgen:{Studio:Native},matchMedia:()=>({matches:true}),devicePixelRatio:1,performance:{now:()=>1},
  previousFrameOrbit:null,treeFocusId:null,treeCollapsed:new Set(),hierarchyFindRows:[],choiceButtons:Array.from({length:10},()=>({setAttribute(){}})),
  pointers:new Map(),lastOrbitYaw:null,capturedOrbitYaw:null,gizmoDragOwner:gizmo?7:null,moved:false,gizmoDragging:()=>ctx.gizmoDragOwner!==null,dropGizmoOwner:()=>{ctx.gizmoDragOwner=null;ctx.capturedOrbitYaw=null;return true},
  cpuCtx:{putImageData(){A(cpuPending);cpu.frame=copy(cpuPending)}},ImageData:class {},
  URL:{createObjectURL(blob){const url='blob:'+urls.size;urls.set(url,blob);return url},revokeObjectURL(){}},
  document:{createElement(tag){A.equal(tag,'a');return{click(){downloads.push({filename:this.download,frame:copy(urls.get(this.href).frame)})}}}},
  setTimeout(){},signal:(text,ok)=>signals.push({text,ok}),fmtErr:e=>e.message,useCpuOnly(){throw Error('unexpected GPU exception')},
  ...Object.fromEntries(noops.map(n=>[n,()=>{}]))});
 for(const [id,b] of blocks)vm.runInContext(b,ctx,{filename:'literal-studio-'+id+'.js'});
 run('studio = new wasm_bindgen.Studio(0);'); // use lexical production declaration, not an object shadow
 run('gpu = '+(gpuEnabled?'__backend':'null'));ctrl('engine').value=gpuEnabled?'auto':'cpu';ctrl('light').value='-16';
 return {shot:()=>ctrl('shot').onclick(),render:()=>run('renderFrame()'),select:i=>run('selectScene('+i+')'),
  flush(){while(encodePending.length)encodePending.shift()()},skip:()=>{skipNext=true},busy:v=>run('busy = '+v),reject:()=>{rejectConstructor=true},
  state:()=>({mode:run('mode'),serial:run('studio.serial'),renderSerial:run('renderSerial'),dirty:run('dirty'),gizmo:ctx.gizmoDragOwner,downloads:copy(downloads),encodes:copy(encodes),draws:copy(draws),signals:copy(signals)})};
}
const report=(label,row)=>console.log('R112_PNG_REQUEST '+JSON.stringify({label,...row}));
const gallery='Tria-Studio-gltf-pbr-gallery.png',matrix='Tria-Studio-physical-pbr-matrix.png';
function expected(filename,scene,serial){return{filename,frame:{scene,serial}}}
test('R112_REQUIRED pending PNG must not download the successful replacement Exhibit',()=>{
 const rows=[];
 for(const route of ['cpu-before-render','gpu-skipped','same-preset-new-exhibit']){
  const f=harness({gpuEnabled:route==='gpu-skipped'});f.render();const initial=f.state();f.shot();
  if(route==='gpu-skipped'){f.skip();f.render();A.equal(f.state().renderSerial,initial.renderSerial);A.deepEqual(f.state().encodes,[])}
  const target=route==='same-preset-new-exhibit'?0:1;f.select(target);A.equal(f.state().mode,target);A.notEqual(f.state().serial,initial.serial);
  f.render();f.flush();const replaced=f.state();
  f.shot();f.render();f.flush();const fresh=f.state();rows.push({route,initial,replaced,fresh});
 }
 for(const row of rows)report('replacement',row);
 for(const {route,replaced,fresh} of rows){
  A.deepEqual(replaced.encodes,[]);A.deepEqual(replaced.downloads,[]);
  const target=route==='same-preset-new-exhibit'?0:1;A.deepEqual(fresh.downloads,[expected(target===0?gallery:matrix,target,2)]);
 }
});
test('R112_POSITIVE pending PNG survives same Exhibit skipped GPU draw exactly once',()=>{
 const f=harness({gpuEnabled:true});f.render();f.shot();const before=f.state();f.skip();f.render();const skipped=f.state();
 A.equal(skipped.renderSerial,before.renderSerial);A.deepEqual(skipped.encodes,[]);f.render();f.flush();f.render();f.flush();
 const after=f.state();A.deepEqual(after.downloads,[expected(gallery,0,1)]);A.equal(after.encodes.length,1);report('same-exhibit-retry',{before,skipped,after});
});
test('R112_POSITIVE rejected replacement preserves still-current PNG request',()=>{
 for(const cause of ['busy','constructor']){
  const f=harness();f.render();f.shot();if(cause==='busy')f.busy(true);else f.reject();f.select(1);f.busy(false);
  A.equal(f.state().mode,0);A.equal(f.state().serial,1);f.render();f.flush();const after=f.state();A.deepEqual(after.downloads,[expected(gallery,0,1)]);report('rejected-replacement',{cause,after});
 }
});
test('R112_POSITIVE already encoded old Exhibit PNG keeps correct original name',()=>{
 const f=harness();f.render();f.shot();f.render();A.equal(f.state().encodes.length,1);A.deepEqual(f.state().downloads,[]);
 f.select(1);f.render();f.flush();const after=f.state();A.deepEqual(after.downloads,[expected(gallery,0,1)]);report('already-encoded',{after});
});
test('R112_POSITIVE diagnostic PNG remains available while gizmo captured',()=>{
 const f=harness({gizmo:true});f.render();f.shot();f.render();f.flush();const after=f.state();
 A.equal(after.gizmo,7);A.deepEqual(after.downloads,[expected(gallery,0,1)]);report('held-gizmo-diagnostic',{after});
});
