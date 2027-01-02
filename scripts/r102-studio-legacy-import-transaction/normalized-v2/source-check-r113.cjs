'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
assert.equal(process.argv.length,3);
const b=fs.readFileSync(process.argv[2]),src=b.toString('utf8');
const sourceSha256=require('node:crypto').createHash('sha256').update(b).digest('hex');
const extract=(s,a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i);assert(i>=0&&j>i&&s.indexOf(a,i+a.length)<0,a);return s.slice(i,j)};
const literalGuard=extract(src,'let pendingLegacyImport = null;','function syncTexturedGltfControl()');
const actualLoad=extract(src,'async function loadAssetFiles(files) {','function chooseLocalTexturedTrio(files) {');
const actualEdit=extract(src,'function runSceneEdit(kind) {','// The native gizmo owns effective axes');
const actualPointer=extract(src,'vp.onpointerdown = e => {','vp.onpointermove = e => {');
// Current R109 exposes one additional authored material control. The original
// R102 historical observer is immutable; check the exact new dependency explicitly.
assert.equal((actualLoad.match(/syncAuthoredMetallicControls\(\);/g)||[]).length,2);
assert.equal((actualPointer.match(/syncAuthoredMetallicControls\(\);/g)||[]).length,1);
assert.equal((actualPointer.match(/capturedOrbitYaw = mode === 10 \? lastOrbitYaw : null;/g)||[]).length,1);
const actualToggle=extract(src,"$('gizmo-visible').onclick = () => {","$('clear-pick').onclick = () => {");
const pureUnchanged=[
 ['function watchTexturedImportInteraction() {','texturedGltfOpen.onclick = openTexturedGltfChooser;'],
 ['async function predecodeAvifInGltf(name, rawBytes) {','// Local asset loading:'],
 ["$('gizmo-visible').onclick = () => {","$('clear-pick').onclick = () => {"]
];
for(const [a,b]of pureUnchanged)assert(extract(src,a,b).length>0,'retained source route '+a);
assert.equal((src.match(/invalidatePendingLegacyImport\(\);/g)||[]).length,2);
assert(actualEdit.includes('invalidatePendingTexturedImport();\n    invalidatePendingLegacyImport();'));
assert(actualPointer.includes('if (studio.gizmo_pointer_down(ndcX, ndcY)) {\n        // Accepted capture'));
const STALE='Could not load asset: The scene changed while reading these files. Choose the local asset again.';
const mkGate=()=>{let resolve;const promise=new Promise(r=>resolve=r);return{promise,resolve,started:false}};
const f=(name,bytes,gate=null)=>({name,size:bytes.length,webkitRelativePath:'',reads:0,async arrayBuffer(){this.reads++;if(gate){gate.started=true;await gate.promise}return Uint8Array.from(bytes).buffer}});
const ascii=s=>Buffer.from(s,'ascii');
const isIblNative=(name,data)=>['.hdr','.exr'].some(x=>name.replace(/[A-Z]/g,c=>c.toLowerCase()).endsWith(x))||ascii('#?RADIANCE').equals(Buffer.from(data).subarray(0,10))||ascii('#?RGBE').equals(Buffer.from(data).subarray(0,6))||Buffer.from([0x76,0x2f,0x31,0x01]).equals(Buffer.from(data).subarray(0,4));
const noops=['syncLocalImportProblem','syncStaticGlbExport','syncLocalTranslationControls','syncLocalScaleControls','syncLocalRotationControls','syncImportedTransformControls','syncFrameSelectionControls','syncLocalNameControls','syncLocalVisibilityControls','syncAuthoredRoughnessControls','syncAuthoredBaseColorControls','syncLocalIblControls','syncClipPreviewControls','syncGizmoGestureControls','refreshTree','clearSceneJsonReport'];
function fixture(){
 let h='anchor',drag=false,accept=true,editAllowed=true,visible=true,predecodeGate=null;
 const writes=[],errors=[],notes=[],controls=new Map(),events=[],metallicSyncs=[];
 let focusRestores=0,successes=0,texturedInvalidations=0;
 const native={
  edit_history_preview_json:()=>h,selected_name:()=> 'left',
  undo(){if(!editAllowed)return false;h='anchor';return true},
  redo(){if(!editAllowed)return false;h='redone';return true},
  delete_selected(){if(!editAllowed)return false;h='deleted';return true},
  gizmo_pointer_down(){if(!accept)return false;drag=true;return true},
  set_gizmo_visible(v){visible=v},
  load(name,data){writes.push({route:isIblNative(name,data)?'ibl':'single',name,receiver:this});return isIblNative(name,data)?'HDR:4x2':''},
  load_gltf_pair(name,data,binName,bin){writes.push({route:'pair',name,binName,receiver:this});return ''}
 };
 const ctrl=id=>{if(!controls.has(id))controls.set(id,{});return controls.get(id)};
 const ctx=vm.createContext({Uint8Array,studio:native,mode:10,busy:false,gizmoDragOwner:null,lastOrbitYaw:.65,capturedOrbitYaw:null,pointers:new Map(),moved:false,dirty:false,LOCAL_ASSET_BYTES:64*1024*1024,SCENES:Array.from({length:11},()=>['old']),$ : ctrl,
   vp:{focus(){},setPointerCapture(){},hasPointerCapture(){return true}},pointerNdc:()=>[0,0],gizmoDragging:()=>drag,
   invalidatePendingTexturedImport:()=>texturedInvalidations++,
   dropGizmoOwner(){return false},
   fmtErr:e=>e.message,signal:m=>notes.push(m),reportLocalImportFailure:m=>errors.push(m),clearLocalImportProblem:()=>successes++,
   preserveLocalImportFocus:()=>()=>focusRestores++,syncSceneHeader:m=>events.push(m),
   fileExtension:file=>path.extname(file.name).toLowerCase(),localBinName:name=>/^[A-Za-z0-9_.-]+\.bin$/i.test(name),
   chooseLocalPair(files){if(files.length!==2)throw new Error('pair count');return {file:files.find(x=>x.name.endsWith('.gltf')),companion:files.find(x=>x.name.endsWith('.bin'))}},
   validateLocalPair(raw,companion){if(companion.name!=='R75Geometry.bin')throw new Error('Choose the named .bin companion "R75Geometry.bin", not "'+companion.name+'".')},
   async predecodeAvifInGltf(name,raw){if(predecodeGate){predecodeGate.started=true;await predecodeGate.promise}return raw},
   readGizmoState:()=>({visible,hasTarget:true}),syncGizmoControls:()=>({visible,mode:'Translate',effectiveSpace:'World'})
 });
 for(const n of noops)ctx[n]=()=>{};
 // The other material controls remain controlled stubs: this one records
 // lifecycle invocations, including accepted pointer capture inside a catch.
 ctx.syncAuthoredMetallicControls=()=>metallicSyncs.push(ctx.busy);
 vm.runInContext(literalGuard+'\n'+actualLoad+'\n'+actualEdit+'\n'+actualPointer+'\n'+actualToggle,ctx);
 return {ctx,native,writes,errors,notes,events,metallicSyncs,get:()=>({busy:ctx.busy,pending:vm.runInContext('pendingLegacyImport',ctx),focusRestores,successes,texturedInvalidations,history:h,visible}),run:files=>ctx.loadAssetFiles(files),edit:k=>ctx.runSceneEdit(k),capture:()=>ctx.vp.onpointerdown({target:{tagName:'CANVAS'},button:0,pointerId:3}),cancel:()=>{drag=false;ctx.gizmoDragOwner=null;ctx.pointers.clear()},hide:()=>ctrl('gizmo-visible').onclick(),setHistory:v=>h=v,setDrag:v=>drag=v,accept:v=>accept=v,allowed:v=>editAllowed=v,predecode:g=>predecodeGate=g};
}
async function wait(g){for(let i=0;i<30&&!g.started;i++)await new Promise(resolve=>setImmediate(resolve));assert(g.started,'actual source reached awaited gate')}
function settled(c){const s=c.get();assert.equal(s.busy,false);assert.equal(s.pending,null);assert.equal(s.focusRestores,1);assert.equal(c.metallicSyncs[0],true);assert.equal(c.metallicSyncs.at(-1),false);assert(c.metallicSyncs.length>=2);return s}
function denied(c){assert.deepEqual(c.errors,[STALE]);assert.equal(c.writes.length,0);assert.equal(settled(c).successes,0)}
function imported(c,route){assert.deepEqual(c.errors,[]);assert.equal(c.writes.length,1);assert.equal(c.writes[0].route,route);assert.equal(c.writes[0].receiver,c.native);assert.equal(settled(c).successes,1)}
const tests=[];
const test=(name,fn)=>tests.push([name,fn]);
const single=(g=null,name='asset.glb',bytes=ascii('glTF'))=>f(name,bytes,g);
const pair=(g=null)=>[f('asset.gltf',ascii('{}')),f('R75Geometry.bin',ascii('bin'),g)];
test('dispatch parity: explicit, magic, truncation, ordinary and near-miss prefixes',()=>{
 const c=fixture();for(const [name,b]of [
 ['map.HDR',Buffer.alloc(0)],['map.ExR',Buffer.alloc(0)],['asset.glb',ascii('#?RADIANCE')],['asset.Gltf',ascii('#?RGBE')],['asset.ply',Buffer.from([0x76,0x2f,0x31,0x01])],
 ['asset.glb',ascii('#?RADIAN')],['asset.glb',ascii('x#?RGBE')],['asset.glb',Buffer.from([0x76,0x2f,0x31])],['asset.glb',Buffer.from([0x76,0x2f,0x31,0x00])],['a.hdr.glb',ascii('{}')],['normal.obj',ascii('v 1 2 3')],['foo.OTF',ascii('x')],['foo.glb',ascii('glTF')],['foo.gltf',ascii('#?RADIANCEwhatever')]
 ])assert.equal(c.ctx.legacyLocalIbl(name,new Uint8Array(b)),isIblNative(name,b),name)
});
test('ordinary single',async()=>{const c=fixture();await c.run([single()]);imported(c,'single')});
test('ordinary pair',async()=>{const c=fixture();await c.run(pair());imported(c,'pair')});
for(const k of ['redo','undo','hide'])test('accepted '+k+' during single read invalidates',async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g)]);await wait(g);c.edit(k);g.resolve();await p;denied(c)});
test('pair companion read redone then undo ABA still stale',async()=>{const c=fixture(),g=mkGate(),p=c.run(pair(g));await wait(g);c.edit('redo');c.edit('undo');assert.equal(c.get().history,'anchor');g.resolve();await p;denied(c)});
test('accepted captured gesture then canceled with same history stale',async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g)]);await wait(g);c.capture();assert.deepEqual(c.metallicSyncs,[true,true]);c.cancel();assert.equal(c.get().history,'anchor');g.resolve();await p;denied(c)});
test('unaccepted pointer down not stale',async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g)]);await wait(g);c.accept(false);c.capture();assert.deepEqual(c.metallicSyncs,[true]);c.cancel();g.resolve();await p;imported(c,'single')});
test('UI-only Hide during same pending read healthy',async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g)]);await wait(g);c.hide();assert.equal(c.get().visible,false);g.resolve();await p;imported(c,'single')});
test('unsuccessful authored operation not stale',async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g)]);await wait(g);c.allowed(false);c.edit('redo');g.resolve();await p;imported(c,'single')});
test('existing capture at request start stale even if canceled before read',async()=>{const c=fixture(),g=mkGate();c.setDrag(true);const p=c.run([single(g)]);await wait(g);c.cancel();g.resolve();await p;denied(c)});
test('history drift defensive final guard',async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g)]);await wait(g);c.setHistory('changed');g.resolve();await p;denied(c)});
test('after predecode await, accepted edit stale',async()=>{const c=fixture(),g=mkGate();c.predecode(g);const p=c.run([single()]);await wait(g);c.edit('redo');g.resolve();await p;denied(c)});
for(const [name,bytes]of [['map.HDR',ascii('hdr')],['map.EXR',ascii('exr')],['map.glb',ascii('#?RADIANCE')],['map.glb',ascii('#?RGBE')],['map.glb',Buffer.from([0x76,0x2f,0x31,0x01])]])test('in-place IBL despite authored edit '+name+' '+bytes.toString('hex'),async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g,name,bytes)]);await wait(g);c.edit('redo');g.resolve();await p;imported(c,'ibl');assert.equal(c.get().history,'redone');assert.deepEqual(c.events,[])});
test('owner changed while environment held fails closed',async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g,'map.hdr',ascii('hdr'))]);await wait(g);c.ctx.studio={...c.native};g.resolve();await p;denied(c)});
test('different mode after companion read fails closed',async()=>{const c=fixture(),g=mkGate(),p=c.run(pair(g));await wait(g);c.ctx.mode=9;g.resolve();await p;denied(c)});
test('wrong companion retains original error',async()=>{const c=fixture();await c.run([f('asset.gltf',ascii('{}')),f('wrong.bin',ascii('bin'))]);assert.deepEqual(c.errors,['Could not load asset: Choose the named .bin companion "R75Geometry.bin", not "wrong.bin".']);assert.equal(c.writes.length,0);settled(c)});
test('busy guard rejects second chooser without replacing owner',async()=>{const c=fixture(),g=mkGate(),p=c.run([single(g)]);await wait(g);await c.run([single(null,'second.glb')]);g.resolve();await p;imported(c,'single');assert.equal(c.writes[0].name,'asset.glb')});
(async()=>{const out=[];for(const [name,fn]of tests){await fn();out.push({name,pass:true})}console.log(JSON.stringify({scope:'exact candidate JavaScript handler extracted from source; controlled stubs, not real browser or native evidence',sourceSha256,currentObserver:{schema:'r113-captured-yaw-sync-v1',sha256:require('node:crypto').createHash('sha256').update(fs.readFileSync(__filename)).digest('hex'),loadHooks:2,pointerHooks:1},retainedSourceRegions:pureUnchanged.length,total:out.length,passes:out},null,2))})().catch(e=>{console.error(e);process.exitCode=1});
