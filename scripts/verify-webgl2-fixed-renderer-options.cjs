#!/usr/bin/env node
// R36 test-only: fixed GPU creation options and independent real GL2 owners.
// No synthetic events, mock raw handles, fallback, external assets, or large allocation.
const assert = require("node:assert/strict");
const {createServer}=require("node:http");
const {readFile,writeFile,mkdir,readdir,realpath}=require("node:fs/promises");
const {resolve,extname,sep,relative}=require("node:path");
const {createHash}=require("node:crypto");
const {sdkFeatureLaunchOptions}=require("./browser-launch.cjs");
const {installStudioGpuFence}=require("./studio-gpu-fence.cjs");
// Exact final R35 installed baseline; no report-derived expected pins.
const REFERENCE=Object.freeze({
  "commit": "8ddb7fa709a0bbf0122143e6a5ab8f1b3995a54b",
  "tree": "63c88f31b2bdd3512353b1bf6251c839c90cd92e",
  "buildSource": "a33a6c9db66edbfacb0b170a12b2d2a06b3ab32a",
  "buildHelper": "c877f030cf6fc40096b254fb9a373d5063aab4df",
  "freshRun": 51667174298,
  "freshJob": 159710371133,
  "artifactId": 17801893627,
  "archiveSha256": "a0e8db3228bf7ef3ea221a9efa83b741f6a99234112d98d12534adfc336853db",
  "npmSha256": "3ea3fd123000b83b670d0c7d937e215ef593d95be9a2deb8e1a13b8d0543747a",
  "npmBytes": 2417726,
  "npmReportSha256": "0cb0a1b7c7fbcbcd7a35540fd773816e757f293b33a4d1b84f10e30d582f994d",
  "npmMembers": 65,
  "unpackedBytes": 7497032,
  "bindingSha256": "051b18981cf12f16c5e234c033fd164acf66c3c7b19ce274137f579be6886af9",
  "bindingInputSha256": "7e0fa5a5094841c0eef5a87693b0516e927624ebdd26e1509030347c682c1790",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "59f683859923ef905149d159af5100b3395236faa5e2d839b3b17cfd061320d4",
  "gpuBlob": "01704a05f5c90c9f2e89a658c5baf35045c6bac5",
  "gpuSourceSha256": "bcc35bbf0acfd219c9e51e78dface3b4c091f9996cededcd4f1fa92487b60e65",
  "gpuSourceBytes": 16666,
  "typesBlob": "c4b37b75b269eaaa9974dbce2ddeb2bccfcea948",
  "typesSourceSha256": "0d7f68ba8269c3dbe103c504b908f70016ee7a2e20de1eb6386f2d63a31a9a1e",
  "typesSourceBytes": 29279,
  "gpuJsSha256": "d42fdf4acbb43691da58e2d4110d616348f3e4206871235b4b210b86f262b367",
  "cpuWasmSha256": "a11117a3444b7c80dfe7bc07ef964a55b3309e5e84b5978937c6ca4c9f0d9e1d",
  "gpuWasmSha256": "3c813794df6b21619676f2bd0d0e5df7ef38fc7dadb4af0bfdf6f2ed96cb7648"
});
const D=b=>createHash("sha256").update(b).digest("hex");
const err=e=>({name:String(e?.name??typeof e),code:e?.code??null,message:String(e?.message??e).slice(0,2048)});
const equal=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
const bounded=async(p,ms,label)=>{let t;try{return await Promise.race([p,new Promise((_,reject)=>{t=setTimeout(()=>reject(Error(label+" timed out")),ms);})]);}finally{clearTimeout(t);}};
async function packageInventory(root){
  const found={};
  async function visit(dir){
    for(const item of await readdir(dir,{withFileTypes:true})){
      const p=resolve(dir,item.name);assert.ok(!item.isSymbolicLink(),"package symlink");
      if(item.isDirectory())await visit(p);
      else{assert.ok(item.isFile(),"nonregular package member");const n=relative(root,p).split(sep).join("/"),b=await readFile(p);found[n]={bytes:b.length,sha256:D(b)};}
    }
  }
  await visit(root);return found;
}
async function verifyPackage(root){
  assert.ok(process.env.TRIA_GL2_FIXED_OPTIONS_PACKAGE_REPORT,"exact verified npm package report path required");
  const r=REFERENCE,actual=await packageInventory(root),bytes=await readFile(process.env.TRIA_GL2_FIXED_OPTIONS_PACKAGE_REPORT);
  assert.equal(D(bytes),r.npmReportSha256);const report=JSON.parse(bytes);
  assert.equal(report.name,"@tria-rs/web");assert.equal(report.version,"1.0.0");
  assert.equal(report.archiveSha256,r.npmSha256);assert.equal(report.archiveBytes,r.npmBytes);assert.equal(report.unpackedBytes,r.unpackedBytes);
  const expected={};
  for(const {path,bytes,sha256} of report.files){assert.ok(!Object.hasOwn(expected,path)&&!path.startsWith("/")&&!path.split("/").includes(".."));expected[path]={bytes,sha256};}
  assert.equal(report.files.length,r.npmMembers);assert.equal(Object.keys(actual).length,r.npmMembers);assert.deepEqual(actual,expected);
  const gitBlob=b=>createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex");
  for(const [name,blob,sha,size] of [["src/gpu.ts",r.gpuBlob,r.gpuSourceSha256,r.gpuSourceBytes],["src/types.ts",r.typesBlob,r.typesSourceSha256,r.typesSourceBytes]]){
    const b=await readFile(resolve(root,name));assert.equal(gitBlob(b),blob);assert.deepEqual(actual[name],{bytes:size,sha256:sha});
  }
  for(const [name,hash] of [["dist/gpu.js",r.gpuJsSha256],["wasm/BUILD_BINDING.json",r.bindingSha256],["wasm/SOURCES.sha256",r.stampSha256],["wasm/tria_wasm_bg.wasm",r.cpuWasmSha256],["wasm/tria_wasm_gpu_bg.wasm",r.gpuWasmSha256]])
    assert.equal(actual[name].sha256,hash);
  const binding=JSON.parse(await readFile(resolve(root,"wasm/BUILD_BINDING.json")));
  assert.equal(binding.schema,"tria-build-input-binding-v1");assert.equal(binding.kind,"web");assert.equal(binding.mode,"fresh_build");
  assert.equal(binding.inputs.sha256,r.bindingInputSha256);assert.equal(Object.keys(binding.inputs.files).length,r.bindingInputs);assert.equal(Object.keys(binding.outputs).length,r.bindingOutputs);
  const canonical=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
  assert.equal(D(Buffer.from(JSON.stringify(canonical))),r.bindingInputSha256);
  for(const [path,hash] of Object.entries(binding.outputs)){assert.ok(path.startsWith("packages/tria-web/"));assert.equal(actual[path.slice("packages/tria-web/".length)].sha256,hash);}
  const pkg=JSON.parse(await readFile(resolve(root,"package.json")));
  assert.equal(pkg.name,"@tria-rs/web");assert.equal(pkg.version,"1.0.0");assert.equal(pkg.exports["./gpu"].import,"./dist/gpu.js");
  return {reference:r,members:r.npmMembers,exactAllBytes:true};
}
const FRAME_PLAN=[
  ["a-initial","A",0],["b-initial","B",0],["a-after-options-reuse","A",2],
  ["b-during-a-loss","B",2],["a-after-a-restoration","A",4],["b-after-a-restoration","B",4],
  ["a-during-b-loss","A",6],["b-after-b-auto","B",6],["a-after-b-auto","A",8],
];
const GREEN_CALLBACKS=["A:lost:a-loss","A:restored:a-manual","B:lost:b-loss","B:restored:b-return"];
const RED_CALLBACKS=["B:lost:a-loss","B:restored:a-return","B:lost:b-loss","B:restored:b-return"];
function classify(row){
  if(row.controlsPass!==true||row.actualEventBarrier!==true)return {status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,exit:1};
  if(row.bRestoreMode!=="auto"||row.manualBCalls!==0)return {status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,exit:1};
  if(row.aRestoreMode==="manual"&&row.aReturnState==="lost"&&row.manualACalls===1&&equal(row.callbackSequence,GREEN_CALLBACKS))
    return {status:"OBSERVED_CREATION_OPTIONS_FIXED",pass:true,exit:0};
  if(row.aRestoreMode==="auto"&&["restoring","ready"].includes(row.aReturnState)&&row.manualACalls===0&&equal(row.callbackSequence,RED_CALLBACKS))
    return {status:"OBSERVED_CREATION_OPTIONS_ALIAS",pass:false,exit:1};
  return {status:"MIXED_OR_OTHER_OUTCOME",pass:false,exit:1};
}
function syntheticClassifierControls(){
  const base={controlsPass:true,actualEventBarrier:true,aRestoreMode:"manual",aReturnState:"lost",manualACalls:1,bRestoreMode:"auto",manualBCalls:0,callbackSequence:GREEN_CALLBACKS};
  assert.equal(classify(base).status,"OBSERVED_CREATION_OPTIONS_FIXED");
  const red={...base,aRestoreMode:"auto",aReturnState:"restoring",manualACalls:0,callbackSequence:RED_CALLBACKS};
  assert.equal(classify(red).status,"OBSERVED_CREATION_OPTIONS_ALIAS");
  assert.equal(classify({...red,aReturnState:"ready"}).status,"OBSERVED_CREATION_OPTIONS_ALIAS");
  for(const wrong of [
    {...base,controlsPass:false},{...base,actualEventBarrier:false},{...base,manualBCalls:1},
    {...red,callbackSequence:GREEN_CALLBACKS},{...red,manualACalls:1},{...base,aReturnState:"restoring"},
    {...base,callbackSequence:GREEN_CALLBACKS.slice(0,3)},{...base,bRestoreMode:"manual"}])
    assert.equal(classify(wrong).pass,false),assert.notEqual(classify(wrong).status,"OBSERVED_CREATION_OPTIONS_ALIAS");
  console.log("Pure classifier: 1 fixed, 2 exact alias timing variants, 8 rejected controls; no browser/runtime.");
}
async function setup(){
  const {initTria,TriaEngine,GpuRenderer}=await import("/dist/gpu.js");
  const check=(v,msg)=>{if(!v)throw Error(msg);};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const raf=()=>new Promise(r=>requestAnimationFrame(r));
  const deadline=async(p,label)=>{let t;try{return await Promise.race([p,new Promise((_,reject)=>{t=setTimeout(()=>reject(Error(label+" timed out")),30000);})]);}finally{clearTimeout(t);}};
  const wait=async(pred,label)=>{const end=performance.now()+30000;while(!pred()){check(performance.now()<end,label+" timed out");await sleep(16);}};
  const owners={},callbacks=[],operations=[],optionReceipts=[],manualCalls={A:0,B:0};
  let phase="before-create",options,identityChoice=null;
  const frames=o=>o.engine.telemetry().frame_count;
  const error=e=>e?{name:String(e.name??typeof e),code:e.code??null,message:String(e.message??e).slice(0,2048)}:null;
  function state(id){
    const o=owners[id];if(!o)return null;
    const {gpu,canvas,gl,engine}=o;
    return {id,backend:gpu?.backend??null,label:gpu?.label??null,sdkState:gpu?.state??null,
      error:error(gpu?.error),fallbackReason:error(gpu?.fallbackReason),ownerCanvas:gpu?.canvas===canvas,
      sameNative:gl?canvas.getContext("webgl2")===gl:false,nativeLost:gl?.isContextLost()??null,
      canvas:[canvas.width,canvas.height],buffer:gl?[gl.drawingBufferWidth,gl.drawingBufferHeight]:null,
      desired:gpu?[gpu.width,gpu.height]:null,engine:[engine.width,engine.height],frameCount:frames(o),
      nodes:engine.telemetry().nodes,scene:engine.exportSceneJson(),nativeEventCount:o.events.length,
      documentHidden:document.hidden};
  }
  const both=()=>({A:state("A"),B:state("B")});
  const callbackStates=()=>Object.fromEntries(Object.entries(owners).map(([id,o])=>[id,{sdkState:o.gpu?.state??null,nativeLost:o.gl?.isContextLost()??null,frameCount:frames(o),nativeEventCount:o.events.length}]));
  const mark=(receiver,kind,e)=>callbacks.push({receiver,kind,phase,error:error(e),states:callbackStates(),ms:performance.now()});
  const aLost=e=>mark("A","lost",e),aRestored=()=>mark("A","restored",null);
  const bLost=e=>mark("B","lost",e),bRestored=()=>mark("B","restored",null);
  const choice=(label,ref)=>({label,sameObject:ref===options,backend:ref.backend,samples:ref.samples,shadowMapSize:ref.shadowMapSize,
    autoRestore:ref.autoRestore,lossReceiver:ref.onLost===aLost?"A":ref.onLost===bLost?"B":"other",
    restoreReceiver:ref.onRestored===aRestored?"A":ref.onRestored===bRestored?"B":"other",
    keys:Object.keys(ref).sort(),frozen:Object.isFrozen(ref),ms:performance.now()});
  function make(id){
    const canvas=document.getElementById("gpu-"+id.toLowerCase());
    const engine=new TriaEngine(65,65);
    engine.setClearColor([0,0,0,1]);engine.postProcess.set({toneMap:"linear"});
    engine.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:1,near:.1,far:10});
    const color=id==="A"?[1,0,0,1]:[0,0,1,1];
    const material=engine.materials.create({baseColor:color,unlit:true});
    engine.scene.addPrimitive(id+" independent opaque sphere","sphere",material);
    check(engine.telemetry().nodes===1,"exact single geometry "+id);
    return {id,canvas,engine,events:[],gpu:null,gl:null,ext:null,observer:null,adapter:null};
  }
  function live(id){
    const o=owners[id],s=state(id);
    check(s.backend==="webgl2"&&s.label.includes("WebGL2")&&s.fallbackReason===null&&s.sdkState==="ready"&&s.error===null,"forced ready WebGL2 "+id);
    check(s.ownerCanvas&&s.sameNative&&!s.nativeLost&&!s.documentHidden,"actual visible native context "+id);
    for(const k of ["canvas","buffer","desired","engine"])check(same(s[k],[65,65]),"exact physical extent "+id+" "+k);
    check(s.nodes===1&&o.gl.getError()===o.gl.NO_ERROR,"healthy single geometry and GL error state "+id);
    const d=globalThis.__triaStudioGpuDiagnostics();
    check(!d.firstError&&!d.firstLoss&&d.dropped===0,"unexpected GPU diagnostics");
    if(owners.A?.gl&&owners.B?.gl)check(owners.A.gl!==owners.B.gl&&owners.A.canvas!==owners.B.canvas&&owners.A.engine!==owners.B.engine,"independent live contexts and engines");
    return s;
  }
  async function admit(id){
    const o=owners[id]=make(id);
    o.gpu=await deadline(GpuRenderer.create(o.canvas,options),"forced native GL2 create "+id);
    o.gl=o.canvas.getContext("webgl2");
    check(o.gl instanceof WebGL2RenderingContext,"actual native WebGL2 "+id);
    o.ext=o.gl.getExtension("WEBGL_lose_context");check(o.ext,"actual WEBGL_lose_context required "+id);
    // Passive listener registered AFTER SDK. It does not cancel, alter or synthesize the event.
    o.observer=e=>o.events.push({owner:id,type:e.type,isTrusted:e.isTrusted,cancelable:e.cancelable,
      defaultPrevented:e.defaultPrevented,nativeLost:o.gl.isContextLost(),sdkState:o.gpu.state,
      error:error(o.gpu.error),callbackCount:callbacks.length,phase,ms:performance.now()});
    o.canvas.addEventListener("webglcontextlost",o.observer);
    o.canvas.addEventListener("webglcontextrestored",o.observer);
    const debug=o.gl.getExtension("WEBGL_debug_renderer_info");
    o.adapter={version:o.gl.getParameter(o.gl.VERSION),renderer:o.gl.getParameter(o.gl.RENDERER),
      vendor:o.gl.getParameter(o.gl.VENDOR),unmaskedRenderer:debug?o.gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):null};
    check(o.events.length===0,"initial native loss "+id);live(id);
    return {state:state(id),adapter:o.adapter};
  }
  async function initializeA(){
    await initTria();
    check(!owners.A&&!owners.B,"single initialization");
    phase="a-create";
    options={backend:"webgl2",samples:1,shadowMapSize:0,autoRestore:false,onLost:aLost,onRestored:aRestored};
    identityChoice=options;
    optionReceipts.push(choice("before-a-create",identityChoice));
    const a=await admit("A");
    optionReceipts.push(choice("admitted-a",identityChoice));
    check(!callbacks.length&&!owners.A.events.length,"no loss/restored callbacks at creation");
    return {a,options:optionReceipts.slice()};
  }
  async function reuseForB(){
    check(options===identityChoice&&options.autoRestore===false&&options.onLost===aLost&&options.onRestored===aRestored,"original legal options unchanged before reuse");
    const before=live("A");
    phase="b-create";
    // Ordinary caller-side object reuse ONLY AFTER A.create completed; no ask
    // to dynamically reconfigure A and no unsupported field.
    options.autoRestore=true;options.onLost=bLost;options.onRestored=bRestored;
    optionReceipts.push(choice("mutated-for-b",identityChoice));
    const b=await admit("B");
    optionReceipts.push(choice("admitted-b",identityChoice));
    const after=live("A");
    check(same(before,after),"A state/scene/frame changed during B create");
    check(!callbacks.length&&!owners.A.events.length&&!owners.B.events.length,"no unexpected callback/events on independent B creation");
    return {b,beforeA:before,afterA:after,independent:{canvas:owners.A.canvas!==owners.B.canvas,gl:owners.A.gl!==owners.B.gl,engine:owners.A.engine!==owners.B.engine},options:optionReceipts.slice()};
  }
  async function draw(id){
    const s=live(id),o=owners[id],other=id==="A"?"B":"A",otherBefore=state(other),before=frames(o);
    const stats=o.gpu.render(o.engine);
    check(stats&&stats.instances>0&&stats.triangles>0&&stats.drawCalls>0&&frames(o)===before+1,"actual geometry GPU frame "+id);
    const fence=await deadline(globalThis.__triaCaptureFence(o.canvas,"WebGL2"),"actual native GL fence "+id);
    check(fence.kind==="webgl2","wrong native fence");
    await deadline((async()=>{await raf();await raf();})(),"compositor RAF "+id);
    live(id);
    const cpu=o.engine.renderCpu();
    check(cpu.length===65*65*4&&frames(o)===before+2,"actual independent CPU reference "+id);
    check(same(otherBefore,state(other)),"draw changed other renderer/scene "+other);
    return {id,width:65,height:65,before,after:frames(o),backend:o.gpu.backend,label:o.gpu.label,
      fence:fence.kind,stats,scene:o.engine.exportSceneJson(),cpu:Array.from(cpu),otherBefore,otherAfter:state(other)};
  }
  async function lose(id){
    const o=owners[id],other=id==="A"?"B":"A";
    const before=both();live(id);live(other);
    check(o.events.length===0,"one real native loss per owner");
    const count=callbacks.length;phase=id.toLowerCase()+"-loss";
    o.ext.loseContext();
    await wait(()=>o.gl.isContextLost()&&o.events.length>=1,"trusted native loss "+id);
    const event=o.events[0],after=both();
    check(o.events.length===1&&event.type==="webglcontextlost"&&event.isTrusted&&event.defaultPrevented&&event.nativeLost&&event.sdkState==="lost"&&event.error?.code==="device_lost","actual owner lost boundary "+id);
    check(after[id].sdkState==="lost"&&after[id].error?.code==="device_lost"&&after[id].nativeLost&&after[id].nativeEventCount===1,"actual state lost "+id);
    check(callbacks.length===count+1&&callbacks[count].kind==="lost"&&callbacks[count].error?.code==="device_lost"&&event.callbackCount===count+1,"one actual loss callback");
    check(same(before[other],after[other]),"other real native context affected by loss "+other);
    check(same(before[id].engine,after[id].engine)&&before[id].frameCount===after[id].frameCount&&before[id].scene===after[id].scene,"loss changed CPU engine "+id);
    live(other);
    const row={operation:"loss",owner:id,before,after,event,callback:callbacks[count]};
    operations.push(row);return row;
  }
  async function restoreNative(id){
    const o=owners[id],other=id==="A"?"B":"A";
    const before=both(),cb=callbacks.length;
    check(before[id].nativeLost&&before[id].sdkState==="lost"&&o.events.length===1,"native loss before return "+id);live(other);
    // Browser's actual restored event, genuine context, manual extension operation.
    await sleep(150);phase=id.toLowerCase()+"-return";o.ext.restoreContext();
    await wait(()=>!o.gl.isContextLost()&&o.events.length>=2,"trusted native restored event "+id);
    const event=o.events[1];
    check(o.events.length===2&&event.type==="webglcontextrestored"&&event.isTrusted&&!event.nativeLost,"actual native returned observer "+id);
    check(o.canvas.getContext("webgl2")===o.gl,"native context identity changed on recovery "+id);
    const atEvent=event.sdkState;
    check(["lost","restoring","ready"].includes(atEvent),"unexpected actual restoration observation "+atEvent);
    const seen=both();
    check(same(before[other],seen[other]),"other owner changed during native return");
    check(seen[id].frameCount===before[id].frameCount&&seen[id].scene===before[id].scene,"native return changed CPU engine");
    const row={operation:"native-return",owner:id,before,seen,event,returnState:atEvent,callbackCountBefore:cb,callbackCountObserved:callbacks.length};
    operations.push(row);return row;
  }
  async function completeA(){
    const o=owners.A,before=both(),event=o.events[1],cb=callbacks.length;
    check(o.events.length===2&&!o.gl.isContextLost(),"actual A return before restoration");
    let mode;
    if(event.sdkState==="lost"){
      // Fixed manual policy must remain lost even after real compositor turns.
      await deadline((async()=>{await raf();await raf();await sleep(125);})(),"manual stability barrier");
      check(o.gpu.state==="lost"&&o.gpu.error?.code==="device_lost"&&callbacks.length===cb,"manual A unexpectedly restored");
      phase="a-manual";manualCalls.A++;
      await deadline(o.gpu.restore(),"explicit actual A manual restore");mode="manual";
    }else {
      check(["restoring","ready"].includes(event.sdkState),"unexpected A restored state");
      // Baseline alias path: do NOT call restore() to create a false auto witness.
      await wait(()=>o.gpu.state==="ready","actual unexpected A automatic restoration");mode="auto";
    }
    const a=live("A"),b=live("B");
    check(same(before.B,b),"A restoration changed B");
    check(a.frameCount===before.A.frameCount&&a.scene===before.A.scene,"A restoration changed CPU state");
    check(callbacks.length===2&&callbacks[1].kind==="restored"&&callbacks[1].error===null,"one actual A-cycle restore callback");
    const row={operation:"complete-restoration",owner:"A",mode,manualCalls:manualCalls.A,before,after:{A:a,B:b},callbacks:callbacks.slice()};
    operations.push(row);return row;
  }
  async function completeB(){
    const o=owners.B,before=both(),event=o.events[1];
    check(o.events.length===2&&!o.gl.isContextLost()&&["restoring","ready"].includes(event.sdkState),"B must auto-start after trusted native return");
    await wait(()=>o.gpu.state==="ready","B actual auto restoration");
    const a=live("A"),b=live("B");
    check(same(before.A,a),"B restoration changed A");
    check(b.frameCount===before.B.frameCount&&b.scene===before.B.scene,"B restoration changed CPU state");
    check(callbacks.length===4&&callbacks[3].kind==="restored"&&callbacks[3].error===null,"one actual B-cycle restore callback");
    const row={operation:"complete-restoration",owner:"B",mode:"auto",manualCalls:manualCalls.B,before,after:{A:a,B:b},callbacks:callbacks.slice()};
    operations.push(row);return row;
  }
  function finish(){
    live("A");live("B");const final=both();
    check(owners.A.events.length===2&&owners.B.events.length===2&&callbacks.length===4,"exact complete lifecycle event/callback inventory");
    check(options===identityChoice&&options.autoRestore&&options.onLost===bLost&&options.onRestored===bRestored&&!Object.isFrozen(options),"caller options never frozen/replaced");
    return {final,events:{A:owners.A.events.slice(),B:owners.B.events.slice()},callbacks:callbacks.slice(),operations:operations.slice(),
      options:optionReceipts.slice(),manualCalls:{...manualCalls},diagnostics:globalThis.__triaStudioGpuDiagnostics(),independent:{gl:owners.A.gl!==owners.B.gl,canvas:owners.A.canvas!==owners.B.canvas,engine:owners.A.engine!==owners.B.engine}};
  }
  globalThis.fixedOptions={initializeA,reuseForB,draw,lose,restoreNative,completeA,completeB,finish,live,
    partial:()=>({states:both(),options:optionReceipts.slice(),callbacks:callbacks.slice(),operations:operations.slice(),events:Object.fromEntries(Object.entries(owners).map(([k,o])=>[k,o.events.slice()])),manualCalls:{...manualCalls},diagnostics:globalThis.__triaStudioGpuDiagnostics()}),
    cleanup(){for(const o of Object.values(owners)){if(o.observer){o.canvas.removeEventListener("webglcontextlost",o.observer);o.canvas.removeEventListener("webglcontextrestored",o.observer);}o.gpu?.free();o.engine?.dispose();}}
  };
}
function describe(bytes){
  assert.equal(bytes.length,65*65*4);let covered=0;
  for(let i=0;i<bytes.length;i+=4){assert.equal(bytes[i+3],255);if(bytes[i]||bytes[i+1]||bytes[i+2])covered++;}
  const center=4*(Math.floor(65/2)*65+Math.floor(65/2));
  return {sha256:D(bytes),covered,center:[...bytes.subarray(center,center+4)]};
}
async function capture(page,dir,name,id,expectedBefore){
  const result=await bounded(page.evaluate(id=>fixedOptions.draw(id),id),60000,"actual fenced frame "+name);
  const cpu=Buffer.from(result.cpu),scene=Buffer.from(result.scene);
  await writeFile(resolve(dir,name+"-cpu.rgba"),cpu);await writeFile(resolve(dir,name+".scene.json"),scene);
  const png=await page.locator("#gpu-"+id.toLowerCase()).screenshot({path:resolve(dir,name+".png")});
  const decoded=await bounded(page.evaluate(async b64=>{
    const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");
    ctx.drawImage(image,0,0);image.close();
    return {width:ctx.canvas.width,height:ctx.canvas.height,rgba:Array.from(ctx.getImageData(0,0,ctx.canvas.width,ctx.canvas.height).data)};
  },png.toString("base64")),15000,"actual PNG decode "+name);
  assert.deepEqual([decoded.width,decoded.height],[65,65]);const gpu=Buffer.from(decoded.rgba);
  await writeFile(resolve(dir,name+"-gpu.rgba"),gpu);
  await bounded(page.evaluate(id=>fixedOptions.live(id),id),10000,"post capture live "+id);
  const {cpu:unused,scene:unusedScene,...meta}=result;
  const row={name,...meta,sceneSha256:D(scene),cpu:describe(cpu),gpu:{...describe(gpu),pngSha256:D(png)}};
  assert.equal(row.id,id);assert.equal(row.before,expectedBefore);assert.equal(row.after,expectedBefore+2);
  assert.equal(row.backend,"webgl2");assert.equal(row.fence,"webgl2");
  assert.ok(row.stats.instances>0&&row.stats.triangles>0&&row.stats.drawCalls>0);
  assert.deepEqual(row.otherBefore,row.otherAfter,"actual draw did not change other owner");
  const color=id==="A"?[255,0,0,255]:[0,0,255,255];
  for(const k of ["cpu","gpu"]){
    assert.ok(row[k].covered>0&&row[k].covered<65*65);
    assert.ok(row[k].center.every((v,i)=>Math.abs(v-color[i])<=5),name+" distinct native center "+k+" "+row[k].center);
  }
  console.log("GL2_FIXED_OPTIONS_FRAME "+JSON.stringify(row));return row;
}
const compare=(a,b)=>{assert.equal(a.cpu.sha256,b.cpu.sha256);assert.equal(a.gpu.sha256,b.gpu.sha256);assert.equal(a.sceneSha256,b.sceneSha256);};
async function main(){
  assert.equal(process.env.TRIA_SDK_FEATURE_BACKEND,"webgl2","force GL2 only");
  assert.ok(process.env.TRIA_PACKAGE_DIR,"audited installed package required");
  assert.ok(process.env.TRIA_GL2_FIXED_OPTIONS_EVIDENCE_DIR,"explicit evidence directory required");
  const root=await realpath(process.env.TRIA_PACKAGE_DIR),dir=resolve(process.env.TRIA_GL2_FIXED_OPTIONS_EVIDENCE_DIR);
  await mkdir(dir,{recursive:true});assert.deepEqual(await readdir(dir),[]);
  const {chromium}=require("playwright");
  const launch=sdkFeatureLaunchOptions("webgl2",process.platform,process.env);
  assert.equal(launch.profile,"default");assert.equal(launch.mode,"headless");assert.equal(launch.options.headless,true);
  assert.ok(launch.options.args.includes("--use-angle=swiftshader"));
  let browser,server,page;
  const report={schema:1,status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,profile:launch.profile,mode:launch.mode,flags:launch.options.args,
    framePlan:FRAME_PLAN,frames:[],pageErrors:[],consoleDiagnostics:[],requests:[],checkpoints:{},controlsPass:false};
  try{
    report.package=await verifyPackage(root);
    const html='<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#111;display:flex;gap:20px}canvas{width:65px;height:65px;display:block}</style><canvas id="gpu-a" width="65" height="65"></canvas><canvas id="gpu-b" width="65" height="65"></canvas>';
    server=createServer(async(req,res)=>{
      const path=new URL(req.url,"http://localhost").pathname;
      report.requests.push({method:req.method,path});
      if(req.method!=="GET")return res.writeHead(405).end();
      const send=(status,type,body)=>res.writeHead(status,{"Content-Type":type,"Cache-Control":"no-store"}).end(body);
      if(path==="/")return send(200,"text/html",html);
      if(!path.startsWith("/dist/")&&!path.startsWith("/wasm/"))return send(404,"text/plain","fixture only");
      const f=resolve(root,"."+path);
      if(![resolve(root,"dist")+sep,resolve(root,"wasm")+sep].some(prefix=>f.startsWith(prefix)))return send(404,"text/plain","outside audited package");
      try{return send(200,extname(f)===".wasm"?"application/wasm":"text/javascript",await readFile(f));}
      catch{return send(404,"text/plain","missing audited package file");}
    });
    await new Promise((ok,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",ok);});
    browser=await chromium.launch(launch.options);report.browser=browser.version();
    page=await browser.newPage({viewport:{width:200,height:100},deviceScaleFactor:1});
    page.on("pageerror",e=>report.pageErrors.push(err(e)));
    page.on("console",m=>{if(["warning","error"].includes(m.type())&&report.consoleDiagnostics.length<64)report.consoleDiagnostics.push({type:m.type(),text:m.text().slice(0,2048)});});
    await installStudioGpuFence(page);
    await page.goto("http://127.0.0.1:"+server.address().port,{waitUntil:"load"});
    await bounded(page.evaluate(setup),45000,"fixture setup");
    let cursor=0;
    const frame=async()=>{const row=await capture(page,dir,...FRAME_PLAN[cursor++]);report.frames.push(row);return row;};
    const step=async(name,method,id)=>{const row=await bounded(page.evaluate(({method,id})=>globalThis.fixedOptions[method](id),{method,id}),60000,name);report.checkpoints[name]=row;return row;};
    await step("first-create","initializeA");const a0=await frame();
    const second=await step("reuse-for-b","reuseForB");
    assert.deepEqual(second.independent,{canvas:true,gl:true,engine:true});
    const b0=await frame();compare(a0,await frame());
    assert.notEqual(a0.cpu.sha256,b0.cpu.sha256);assert.notEqual(a0.gpu.sha256,b0.gpu.sha256);
    const al=await step("a-native-loss","lose","A");compare(b0,await frame());
    const ar=await step("a-native-return","restoreNative","A");
    const ac=await step("a-complete","completeA");
    compare(a0,await frame());compare(b0,await frame());
    const bl=await step("b-native-loss","lose","B");compare(a0,await frame());
    const br=await step("b-native-return","restoreNative","B");
    const bc=await step("b-complete","completeB");
    compare(b0,await frame());compare(a0,await frame());
    const fin=await step("final","finish");report.final=fin;
    assert.deepEqual(fin.independent,{gl:true,canvas:true,engine:true});
    assert.deepEqual(report.pageErrors,[]);
    assert.ok(report.requests.every(r=>r.method==="GET"&&(r.path==="/"||r.path==="/favicon.ico"||r.path.startsWith("/dist/")||r.path.startsWith("/wasm/"))),"only actual package/fixture server routes");
    assert.ok(report.requests.some(r=>r.path==="/dist/gpu.js")&&report.requests.some(r=>r.path==="/wasm/tria_wasm_gpu_bg.wasm")&&!report.requests.some(r=>r.path==="/wasm/tria_wasm_bg.wasm"),"exact GPU-asset WASM module route");
    assert.equal(cursor,9);assert.equal(report.frames.length,9);
    assert.deepEqual([fin.final.A.frameCount,fin.final.B.frameCount],[10,8]);
    assert.equal(fin.final.A.scene,report.checkpoints["first-create"].a.state.scene);
    assert.equal(fin.final.B.scene,second.b.state.scene);
    const keys=["autoRestore","backend","onLost","onRestored","samples","shadowMapSize"];
    assert.deepEqual(fin.options.map(({label,sameObject,backend,samples,shadowMapSize,autoRestore,lossReceiver,restoreReceiver,keys:own,frozen})=>({label,sameObject,backend,samples,shadowMapSize,autoRestore,lossReceiver,restoreReceiver,own,frozen})),
      ["before-a-create","admitted-a","mutated-for-b","admitted-b"].map((label,i)=>({label,sameObject:true,backend:"webgl2",samples:1,shadowMapSize:0,autoRestore:i>=2,lossReceiver:i>=2?"B":"A",restoreReceiver:i>=2?"B":"A",own:keys,frozen:false})));
    const sequence=fin.callbacks.map(c=>c.receiver+":"+c.kind+":"+c.phase);
    // Independently distinguish a real loss on A from a callback attributed to
    // B. No unrelated B native event can satisfy a redirected A callback.
    assert.equal(al.callback.states.A.sdkState,"lost");assert.equal(al.callback.states.A.nativeLost,true);
    assert.equal(al.callback.states.B.sdkState,"ready");assert.equal(al.callback.states.B.nativeEventCount,0);
    assert.equal(bl.callback.states.B.sdkState,"lost");assert.equal(bl.callback.states.B.nativeLost,true);
    assert.equal(bl.callback.states.A.sdkState,"ready");assert.equal(bl.callback.states.A.nativeEventCount,2);
    for(const id of ["A","B"]){
      const ev=fin.events[id];assert.equal(ev.length,2);
      assert.equal(ev[0].type,"webglcontextlost");assert.equal(ev[0].isTrusted,true);assert.equal(ev[0].defaultPrevented,true);
      assert.equal(ev[1].type,"webglcontextrestored");assert.equal(ev[1].isTrusted,true);assert.equal(ev[1].nativeLost,false);
      assert.ok(ev[1].ms>=ev[0].ms);
    }
    assert.equal(ar.event.sdkState,ar.returnState);assert.equal(br.event.sdkState,br.returnState);
    assert.ok(["restoring","ready"].includes(br.returnState));
    assert.equal(bc.mode,"auto");assert.equal(bc.manualCalls,0);
    const target={controlsPass:true,actualEventBarrier:true,aRestoreMode:ac.mode,aReturnState:ar.returnState,
      manualACalls:fin.manualCalls.A,bRestoreMode:bc.mode,manualBCalls:fin.manualCalls.B,callbackSequence:sequence};
    assert.deepEqual(await verifyPackage(root),report.package,"exact final package unchanged after actual processes");
    report.packageAfterVerified=true;
    report.target=target;report.controlsPass=true;Object.assign(report,classify(target));
  }catch(e){report.error=err(e);report.status="INCOMPLETE_OR_GATE_FAILURE";report.pass=false;report.exit=1;
    if(page)try{report.partial=await bounded(page.evaluate(()=>globalThis.fixedOptions?.partial()),10000,"partial actual state");}catch(error){report.partialError=err(error);}
  }finally{
    if(page)try{await bounded(page.evaluate(()=>globalThis.fixedOptions?.cleanup()),10000,"fixture cleanup");}catch(e){report.cleanupError=err(e);report.pass=false;report.status="INCOMPLETE_OR_GATE_FAILURE";report.exit=1;}
    try{await browser?.close();}catch(e){report.browserCloseError=err(e);report.pass=false;report.status="INCOMPLETE_OR_GATE_FAILURE";report.exit=1;}
    if(server)await new Promise(ok=>server.close(ok));
    if(report.pageErrors.length){report.pass=false;report.status="INCOMPLETE_OR_GATE_FAILURE";report.exit=1;}
    await writeFile(resolve(dir,"report.json"),JSON.stringify(report,null,2)+"\n");
    console.log(JSON.stringify({status:report.status,pass:report.pass,frames:report.frames.length,error:report.error,target:report.target}));
    process.exitCode=report.exit??1;
  }
}
if(process.argv.includes("--self-test"))syntheticClassifierControls();
else main().catch(e=>{console.error(e);process.exitCode=1;});
