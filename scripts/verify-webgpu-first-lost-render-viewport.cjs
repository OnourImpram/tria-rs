#!/usr/bin/env node
// R39 test-only: actual first render after known native loss and independent engine viewport.
// No synthetic events, mock raw handles, fallback, external assets, or large allocation.
const assert = require("node:assert/strict");
const {createServer}=require("node:http");
const {readFile,writeFile,mkdir,readdir,realpath}=require("node:fs/promises");
const {resolve,extname,sep,relative}=require("node:path");
const {createHash}=require("node:crypto");
const {sdkFeatureLaunchOptions}=require("./browser-launch.cjs");
const {installStudioGpuFence}=require("./studio-gpu-fence.cjs");
// Exact final R38 installed baseline; no report-derived expected pins.
const REFERENCE=Object.freeze({
  "commit": "69b8a755554b7fd90c144fede2c0e7d691866d0d",
  "tree": "3890c8cd37ad6c0988068bda9f99a21178ca29c3",
  "buildSource": "d55de736fbfe953dd08545937e8ac6243c4eaf86",
  "buildHelper": "79d73e9170681838342026eaca3f111929c739b1",
  "freshRun": 51693804300,
  "freshJob": 159798443814,
  "artifactId": 17813265103,
  "archiveSha256": "9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717",
  "npmSha256": "e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e",
  "npmBytes": 2426319,
  "npmReportSha256": "7ad3ff60fc2a33ea046de2eff1446a620a0ee55936b07541eb49a1cc7988b852",
  "npmMembers": 65,
  "unpackedBytes": 7519416,
  "bindingSha256": "085b32975d3772aed7dd4a85f03a1f1c788c226fc32ee7af1ffe9f58fa2257e0",
  "bindingInputSha256": "47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "611bfff8310085a4395ffc43dd6a26fcac78edd76622e6e67fe2924e1c754304",
  "gpuBlob": "40ffb8dccc9ede33c123fb400dec0a1e4957dfe4",
  "gpuSourceSha256": "8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c",
  "gpuSourceBytes": 17426,
  "typesBlob": "c4b37b75b269eaaa9974dbce2ddeb2bccfcea948",
  "typesSourceSha256": "0d7f68ba8269c3dbe103c504b908f70016ee7a2e20de1eb6386f2d63a31a9a1e",
  "typesSourceBytes": 29279,
  "gpuJsSha256": "e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76",
  "cpuWasmSha256": "577befb04d307b1da0beec97ea13bab7d82e21f66925e2615eed71316f48b389",
  "gpuWasmSha256": "576380640aebba194e2e91d8526268d26ec850b5d947a7d40fccf9e93e421905",
  "sourceInputs": {
    "crates/tria-wasm/src/gpu.rs": "c159306ca0fc3b0ee26245855390fa0c95c98265c03848cd038e0de7367fc491",
    "crates/tria-wasm/src/lib.rs": "80daaba175cf8c5b51ab63031e428115aa4cef35bb8de85ac6b261bd50a3cb12",
    "crates/tria-wgpu/src/presenter.rs": "ff6de6c15d4f614d6a7d3c7bc9b9b07562a65a2c00cfb04524a77967a9f708bd",
    "crates/tria-wgpu/src/gpu.rs": "84dc28614e00d4c27322526533519a062665d9998253e19e27a84fff3011f032"
  }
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
  assert.ok(process.env.TRIA_R39_PACKAGE_REPORT,"exact verified npm package report path required");
  const r=REFERENCE,actual=await packageInventory(root),bytes=await readFile(process.env.TRIA_R39_PACKAGE_REPORT);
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
  for(const [path,hash] of Object.entries(r.sourceInputs))assert.equal(binding.inputs.files[path],hash);
  const pkg=JSON.parse(await readFile(resolve(root,"package.json")));
  assert.equal(pkg.name,"@tria-rs/web");assert.equal(pkg.version,"1.0.0");assert.equal(pkg.exports["./gpu"].import,"./dist/gpu.js");
  return {reference:r,members:r.npmMembers,exactAllBytes:true};
}

const OUTER=[97,65], INNER=[81,49];
const PHASES=["original","healthy-reference","target-before","target-after","already-before","already-after","restored-reference"];
const caseNames=backend=>backend==="webgpu"?["cross-size","same-size"]:["cross-size"];
const view=s=>({size:s.size,ray:s.ray,scene:s.scene,nodes:s.nodes});
function classify(row){
  if(row.controlsPass!==true||row.actualLossBarrier!==true||row.error?.name!=="TriaGpuError"||row.error.code!=="device_lost"||!row.error.message||
     !["webgpu","webgl2"].includes(row.backend)||!caseNames(row.backend).includes(row.case))return "inconclusive";
  const before=row.before,after=row.after,reference=row.reference;
  const targetSize=row.case==="same-size"?OUTER:INNER;
  if(!equal(before.size,targetSize)||!equal(reference.size,OUTER)||after.frame!==before.frame||before.nodes!==1||after.nodes!==1||
    !row.beforeCpu||!row.afterCpu||!row.referenceCpu)return "inconclusive";
  if(row.case==="cross-size"&&equal(before.ray,reference.ray))return "inconclusive";
  const unchanged=equal(view(before),view(after))&&row.beforeCpu===row.afterCpu;
  if(unchanged)return row.backend==="webgpu"&&row.case==="cross-size"?"no_gap_observed":"healthy_control";
  const mutated=equal(view(after),view(reference))&&row.afterCpu===row.referenceCpu&&!equal(before.ray,after.ray);
  return row.backend==="webgpu"&&row.case==="cross-size"&&mutated?"confirmed_guarded_red":"inconclusive";
}
function selfTest(){
  const before={size:INNER,ray:[1,0],scene:"sceneA",nodes:1,frame:1},reference={size:OUTER,ray:[2,0],scene:"sceneB",nodes:1,frame:2},after={...reference,frame:1};
  const red={backend:"webgpu",case:"cross-size",controlsPass:true,actualLossBarrier:true,error:{name:"TriaGpuError",code:"device_lost",message:"deliberate native loss"},before,after,reference,beforeCpu:"before",afterCpu:"reference",referenceCpu:"reference"};
  const green={...red,after:before,afterCpu:"before"};
  const same={...green,case:"same-size",before:after,after:after,beforeCpu:"reference",afterCpu:"reference"};
  assert.deepEqual([red,green,same,{...green,backend:"webgl2"}].map(classify),["confirmed_guarded_red","no_gap_observed","healthy_control","healthy_control"]);
  for(const q of [{...red,actualLossBarrier:false},{...red,controlsPass:false},{...red,error:{name:"Error",code:"device_lost"}},{...red,error:{name:"TriaGpuError",code:"gpu_error"}},{...red,after:{...after,frame:2}},{...red,afterCpu:"wrong"},{...red,after:{...after,ray:[3,0]}},{...red,backend:"webgl2"},{...green,reference:{...reference,ray:before.ray}},{...red,after:{...after,scene:"wrong"}}])assert.equal(classify(q),"inconclusive");
  console.log(JSON.stringify({pureClassifier:true,positive:4,negative:10,scope:"No product/browser runtime."}));
}
async function setup({backend,caseName}){
  const {initTria,TriaEngine,GpuRenderer}=await import("/dist/gpu.js");
  const check=(x,m)=>{if(!x)throw Error(m)},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const extent=[97,65],inner=[81,49],testSize=caseName==="same-size"?extent:inner;
  const raf=()=>new Promise(r=>requestAnimationFrame(r)),pause=ms=>new Promise(r=>setTimeout(r,ms));
  const deadline=async(p,label)=>{let t;try{return await Promise.race([p,new Promise((_,j)=>{t=setTimeout(()=>j(Error(label+" timeout")),30000)})])}finally{clearTimeout(t)}};
  const wait=async(fn,label)=>{const end=performance.now()+30000;while(!fn()){check(performance.now()<end,label+" timeout");await pause(16)}};
  const diag=()=>globalThis.__triaStudioGpuDiagnostics();
  const error=e=>e?{name:String(e.name??typeof e),code:e.code??null,message:String(e.message??e).slice(0,2048)}:null;
  const canvas=document.querySelector("#gpu"),label=backend==="webgpu"?"WebGPU":"WebGL2";
  const callbackRows=[],nativeEvents=[],owners={};let gpu,oldDevice,oldId,restoredDevice,gl,ext,phase="admission",intentional=false,restored=false;
  const observed=new WeakMap();let savedDescriptor,observer;
  if(backend==="webgpu"&&typeof GPUCanvasContext.prototype.getConfiguration!=="function"){
    const proto=GPUCanvasContext.prototype;savedDescriptor=Object.getOwnPropertyDescriptor(proto,"configure");
    check(typeof savedDescriptor?.value==="function","actual configure unavailable");const native=savedDescriptor.value;
    observer=function(config){const result=Reflect.apply(native,this,arguments);observed.set(this,config.device);return result};
    Object.defineProperty(proto,"configure",{...savedDescriptor,value:observer});
  }
  function native(){
    if(backend==="webgpu"){
      const context=canvas.getContext("webgpu"),device=context?.getConfiguration?.()?.device??observed.get(context);
      check(context instanceof GPUCanvasContext&&device instanceof GPUDevice&&typeof device.queue?.onSubmittedWorkDone==="function","actual configured WebGPU native device");return {context,device};
    }
    const context=canvas.getContext("webgl2");check(context instanceof WebGL2RenderingContext&&context===gl,"actual retained native GL2 context");
    return {context};
  }
  function make(name,size,red){
    const e=new TriaEngine(...size);e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
    e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:1,near:.1,far:10});
    e.scene.addPrimitive(red?"red unrelated owner":"green independent target","sphere",e.materials.create({baseColor:red?[1,0,0,1]:[0,1,0,1],unlit:true}));
    owners[name]=e;check(e.telemetry().nodes===1,"independent exact one-node engine");return e;
  }
  function state(e){return {size:[e.width,e.height],ray:e.camera.ray(.625,-.25),scene:e.exportSceneJson(),nodes:e.telemetry().nodes,frame:e.telemetry().frame_count}}
  function gpuState(){return {state:gpu.state,error:error(gpu.error),fallback:error(gpu.fallbackReason),backend:gpu.backend,label:gpu.label,desired:[gpu.width,gpu.height],canvas:[canvas.width,canvas.height],sameCanvas:gpu.canvas===canvas,documentHidden:document.hidden}}
  function nativeEvent(e){nativeEvents.push({type:e.type,isTrusted:e.isTrusted,cancelable:e.cancelable,defaultPrevented:e.defaultPrevented,nativeLost:gl.isContextLost(),sdkState:gpu.state,callbacks:callbackRows.length})}
  function diagnostics(){
    const d=diag();check(!d.firstError&&d.dropped===0,"unexpected native diagnostic");
    check(!d.events.some(e=>["observer-unavailable","loss-observation-rejected","uncaptured-error"].includes(e.kind)),"unexpected diagnostic kind");
    const lost=d.events.filter(e=>e.kind==="device-lost");
    if(backend==="webgpu"){
      check(d.deviceCount===(restored?2:1),"actual distinct configured devices");
      check(intentional?lost.length===1&&lost[0].reason==="destroyed"&&lost[0].device===oldId:lost.length===0&&!d.firstLoss,"actual WebGPU loss state");
    }else check(d.deviceCount===0&&lost.length===0&&!d.firstLoss,"unexpected WebGPU diagnosis in GL2");
    return d;
  }
  function checkReady(){
    const s=gpuState();check(s.state==="ready"&&s.error===null&&s.fallback===null&&s.backend===backend&&s.label.includes(label)&&s.sameCanvas&&!s.documentHidden&&same(s.desired,extent)&&same(s.canvas,extent),"strict actual ready backend and extent");
    if(backend==="webgpu")check(native().device===(restored?restoredDevice:oldDevice),"actual configured device identity");
    else check(!native().context.isContextLost()&&gl.getError()===gl.NO_ERROR,"native GL2 context live and clean");
    diagnostics();return s;
  }
  function cpu(name){
    const e=owners[name],before=state(e),raw=Array.from(e.renderCpu()),after=state(e);
    check(after.frame===before.frame+1&&same({...before,frame:after.frame},after)&&raw.length===after.size[0]*after.size[1]*4,"explicit actual CPU frame state and dimensions");
    return {engine:name,before,after,cpu:raw};
  }
  async function draw(name){
    const e=owners[name],before=state(e);checkReady();const stats=gpu.render(e),afterGpu=state(e);checkReady();
    check(stats&&stats.instances>0&&stats.drawCalls>0&&stats.triangles>0&&afterGpu.frame===before.frame+1&&same(afterGpu.size,extent),"actual mesh GPU frame");
    const fence=await deadline(globalThis.__triaCaptureFence(canvas,label),"real native queue fence");
    check(fence.kind===backend,"wrong actual native fence");await deadline((async()=>{await raf();await raf()})(),"two compositor frames");checkReady();
    const captured=cpu(name);check(same(afterGpu,captured.before),"CPU capture unexpectedly changed GPU state");
    return {engine:name,before,afterGpu,after:captured.after,cpu:captured.cpu,stats,fence:fence.kind,backend,label:gpu.label,physical:[canvas.width,canvas.height]};
  }
  async function initialize(){
    await initTria();canvas.width=extent[0];canvas.height=extent[1];
    make("A",extent,true);make("B",testSize,false);make("healthy",testSize,false);make("rescue",inner,false);
    check(new Set(Object.values(owners)).size===4,"separate real WASM engines");
    gpu=await deadline(GpuRenderer.create(canvas,{backend,samples:1,shadowMapSize:0,autoRestore:false,
      onLost:e=>callbackRows.push({kind:"lost",phase,error:error(e),gpu:gpuState()}),
      onRestored:()=>callbackRows.push({kind:"restored",phase,gpu:gpuState()})}),"actual forced original native renderer");
    if(backend==="webgpu"){
      oldDevice=native().device;oldId=diag().events.filter(e=>e.kind==="configured").at(-1)?.device;check(Number.isInteger(oldId)&&oldId>0,"native configured identity");
    }else{
      gl=canvas.getContext("webgl2");check(gl instanceof WebGL2RenderingContext,"native GL2 control");ext=gl.getExtension("WEBGL_lose_context");check(ext&&typeof ext.loseContext==="function","real native GL2 loss extension");
      canvas.addEventListener("webglcontextlost",nativeEvent);canvas.addEventListener("webglcontextrestored",nativeEvent);
    }
    check(callbackRows.length===0&&nativeEvents.length===0,"no early native callbacks/events");return draw("A");
  }
  async function healthy(){
    const a=state(owners.A),b=state(owners.B),rescue=state(owners.rescue);
    const result=await draw("healthy");check(same(a,state(owners.A))&&same(b,state(owners.B))&&same(rescue,state(owners.rescue)),"ordinary cross-engine draw mutated other live owner");
    return result;
  }
  async function loseAndFirstRender(){
    checkReady();const prior=gpuState(),before=state(owners.B),a=state(owners.A),healthy=state(owners.healthy),rescue=state(owners.rescue),beforeTrace=diagnostics();
    check(callbackRows.length===0&&nativeEvents.length===0,"pre-loss callbacks/events");
    intentional=true;phase="intentional-loss";let reason,barrier;
    if(backend==="webgpu"){
      oldDevice.destroy();const loss=await deadline(oldDevice.lost,"actual native lost promise");reason=loss.reason;check(reason==="destroyed","actual native destroyed reason");
      await wait(()=>diag().firstLoss?.device===oldId,"passive actual loss receipt");await raf();await raf();
      barrier={observed:gpu.state==="ready"&&gpu.error===null&&callbackRows.length===0&&same(prior,gpuState()),gpu:gpuState(),nativeLoss:true,nativeEventCount:nativeEvents.length,callbackCount:callbackRows.length};
    }else{
      // Genuine same-task loss-before-event barrier. No await or GL error drain between native lose and target render.
      ext.loseContext();reason="WEBGL_lose_context";
      const actual=gl.isContextLost();barrier={observed:actual&&gpu.state==="ready"&&gpu.error===null&&nativeEvents.length===0&&callbackRows.length===0&&same(prior,gpuState()),gpu:gpuState(),nativeLoss:actual,nativeEventCount:nativeEvents.length,callbackCount:callbackRows.length};
    }
    const beforeTargetTrace=diagnostics();
    if(!barrier.observed)return {barrier,attempted:false,reason,before,prior,beforeTrace,beforeTargetTrace};
    const immediate=state(owners.B);check(same(immediate,before),"engine changed before first loss render");phase="first-render";let rejected=null,returned=false;
    try{gpu.render(owners.B);returned=true}catch(e){rejected=error(e)}
    const after=state(owners.B),afterGpu=gpuState(),afterTrace=diagnostics();
    check(!returned&&rejected?.name==="TriaGpuError"&&rejected.code==="device_lost"&&afterGpu.state==="lost"&&afterGpu.error?.code==="device_lost","exact typed manual first loss render");
    check(callbackRows.length===1&&callbackRows[0].kind==="lost"&&callbackRows[0].phase==="first-render"&&callbackRows[0].error?.code==="device_lost","actual same-call SDK loss callback");
    check(same(a,state(owners.A))&&same(healthy,state(owners.healthy))&&same(rescue,state(owners.rescue)),"lost target render affected independent live owner");
    return {barrier,attempted:true,reason,oldId:oldId??null,prior,beforeTrace,beforeTargetTrace,immediate,before,after,afterGpu,afterTrace,rejection:rejected,returned,
      callback:callbackRows[0],independentOwners:{A:a,healthy,rescue},nativeEventsAtReturn:nativeEvents.slice()};
  }
  function alreadyLost(){
    const e=owners.rescue,before=state(e),prior=gpuState();let rejection=null,returned=false;
    phase="sdk-already-lost";try{gpu.render(e);returned=true}catch(x){rejection=error(x)}
    const after=state(e),afterGpu=gpuState();
    check(!returned&&rejection?.name==="TriaGpuError"&&rejection.code==="device_lost"&&same(before,after)&&same(prior,afterGpu)&&callbackRows.length===1,"SDK already-lost raw-null independent engine control");
    return {before,after,prior,afterGpu,rejection,returned};
  }
  async function restore(){
    const before=Object.fromEntries(Object.entries(owners).map(([k,e])=>[k,state(e)]));
    if(backend==="webgl2"){
      await wait(()=>nativeEvents.some(e=>e.type==="webglcontextlost"),"actual trusted GL2 loss event");
      check(nativeEvents.length===1&&nativeEvents[0].isTrusted&&nativeEvents[0].cancelable&&nativeEvents[0].defaultPrevented&&nativeEvents[0].nativeLost&&nativeEvents[0].sdkState==="lost","actual native GL2 lost event and prevention");
      await pause(125); // Same bounded after-event restoration delay as the verified GL2 first-resize witness.
      ext.restoreContext();await wait(()=>nativeEvents.some(e=>e.type==="webglcontextrestored"),"actual trusted GL2 restored event");
      check(nativeEvents.length===2&&nativeEvents[1].isTrusted&&!nativeEvents[1].nativeLost&&nativeEvents[1].sdkState==="lost"&&!gl.isContextLost(),"actual returned native GL2 context before explicit restore");
    }
    phase="manual-restore";await deadline(gpu.restore(),"actual same owner explicit restoration");
    restored=true;
    if(backend==="webgpu"){restoredDevice=native().device;check(restoredDevice!==oldDevice,"actual new WebGPU device")}
    else check(native().context===gl,"actual same restored GL2 context");
    const ready=checkReady(),after=Object.fromEntries(Object.entries(owners).map(([k,e])=>[k,state(e)]));
    check(same(before,after)&&callbackRows.length===2&&callbackRows[1].kind==="restored"&&callbackRows[1].phase==="manual-restore","restore must not mutate live engines before actual draw");
    return {before,after,ready,callbacks:callbackRows.slice(),nativeEvents:nativeEvents.slice(),nativeSameGL2:backend==="webgl2"?true:null,distinctRestoredWebGPU:backend==="webgpu"?true:null,diagnostic:diagnostics()};
  }
  async function restoredDraw(){
    const rest=Object.fromEntries(Object.entries(owners).filter(([k])=>k!=="rescue").map(([k,e])=>[k,state(e)]));
    const result=await draw("rescue");check(same(rest,Object.fromEntries(Object.entries(owners).filter(([k])=>k!=="rescue").map(([k,e])=>[k,state(e)]))),"restored successful draw mutated another live engine");return result;
  }
  globalThis.r39={initialize,healthy,targetBefore:()=>cpu("B"),loseAndFirstRender,targetAfter:()=>cpu("B"),alreadyBefore:()=>cpu("rescue"),alreadyLost,alreadyAfter:()=>cpu("rescue"),restore,restoredDraw,checkReady,report:()=>({
      gpu:gpu?gpuState():null,engines:Object.fromEntries(Object.entries(owners).map(([k,e])=>[k,state(e)])),callbacks:callbackRows.slice(),nativeEvents:nativeEvents.slice(),diagnostic:diag()}),
    cleanup(){if(backend==="webgl2"&&gl){canvas.removeEventListener("webglcontextlost",nativeEvent);canvas.removeEventListener("webglcontextrestored",nativeEvent)}
      gpu?.free();for(const e of Object.values(owners))e.dispose();if(savedDescriptor){const proto=GPUCanvasContext.prototype;check(Object.getOwnPropertyDescriptor(proto,"configure").value===observer,"observer ownership");Object.defineProperty(proto,"configure",savedDescriptor)}}};
}
function describe(b,size,red){
  const [w,h]=size;assert.equal(b.length,w*h*4);let nonBlank=0;for(let i=0;i<b.length;i+=4){assert.equal(b[i+3],255);if(b[i]||b[i+1]||b[i+2])nonBlank++}
  const i=4*(Math.floor(h/2)*w+Math.floor(w/2)),center=[...b.subarray(i,i+4)];assert.deepEqual(center,red?[255,0,0,255]:[0,255,0,255]);assert.ok(nonBlank>0&&nonBlank<w*h);
  return {bytes:b.length,sha256:D(b),nonBlank,center};
}
async function capture(page,directory,name,frame){
  const size=frame.after.size,isGpu=Boolean(frame.stats),cpu=Buffer.from(frame.cpu),scene=Buffer.from(frame.after.scene);
  await writeFile(resolve(directory,name+"-cpu.rgba"),cpu);await writeFile(resolve(directory,name+".scene.json"),scene);
  const {cpu:unused,...rest}=frame;const row={name,...rest,cpu:describe(cpu,size,name==="original"),sceneSha256:D(scene),sceneBytes:scene.length};
  if(isGpu){
    const png=await page.locator("#gpu").screenshot({path:resolve(directory,name+".png")});
    const decoded=await bounded(page.evaluate(async b64=>{
      const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
      const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");ctx.drawImage(image,0,0);image.close();
      return {size:[ctx.canvas.width,ctx.canvas.height],rgba:Array.from(ctx.getImageData(0,0,ctx.canvas.width,ctx.canvas.height).data)};
    },png.toString("base64")),30000,"actual PNG decode");
    const raw=Buffer.from(decoded.rgba);await writeFile(resolve(directory,name+"-gpu.rgba"),raw);
    assert.deepEqual(decoded.size,size);assert.deepEqual(frame.physical,size);await bounded(page.evaluate(()=>r39.checkReady()),3000,"post-capture same native owner");
    row.gpu={...describe(raw,size,name==="original"),pngSha256:D(png)};
  }
  console.log("R39_LOST_RENDER_FRAME "+JSON.stringify(row));return row;
}
async function main(){
  const root=resolve(process.env.TRIA_PACKAGE_DIR??"");assert.ok(process.env.TRIA_PACKAGE_DIR,"exact installed package required");
  const backend=process.env.TRIA_R39_RENDER_BACKEND;assert.ok(["webgpu","webgl2"].includes(backend));assert.equal(process.env.TRIA_SDK_FEATURE_BACKEND,backend);
  const evidence=resolve(process.env.TRIA_R39_LOST_RENDER_EVIDENCE_DIR??"");assert.ok(process.env.TRIA_R39_LOST_RENDER_EVIDENCE_DIR,"exact new evidence directory required");await mkdir(evidence,{recursive:false});
  const launch=sdkFeatureLaunchOptions(backend,process.platform,process.env);
  const report={schema:1,scope:"Actual software WebGPU or WebGL2 first operation after genuine native loss; independent live WASM engines, no mock/fallback/hardware claim.",backend,status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,cases:[],requests:[]};
  let browser,server;
  try{
    report.package=await verifyPackage(root);
    if(backend==="webgpu"){assert.equal(launch.profile,"software-vulkan-headful");assert.equal(launch.mode,"headful-x11");assert.equal(launch.options.headless,false);assert.ok(launch.options.args.includes("--ozone-platform=x11")&&!launch.options.args.includes("--disable-vulkan-surface"))}
    else{assert.equal(launch.profile,"default");assert.equal(launch.mode,"headless");assert.equal(launch.options.headless,true);assert.ok(launch.options.args.includes("--use-angle=swiftshader"))}
    report.launch={profile:launch.profile,mode:launch.mode,headless:launch.options.headless,flags:launch.options.args};
    server=createServer(async(req,res)=>{
      const path=new URL(req.url,"http://127.0.0.1").pathname;report.requests.push({method:req.method,path});
      if(path==="/")return res.writeHead(200,{"Content-Type":"text/html"}).end('<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas id="gpu" width="97" height="65"></canvas>');
      if(path==="/favicon.ico")return res.writeHead(204).end();const file=resolve(root,"."+path);
      if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
      try{res.writeHead(200,{"Content-Type":({".wasm":"application/wasm",".js":"text/javascript"})[extname(file)]||"application/octet-stream"}).end(await readFile(file))}catch{res.destroy()}
    });await new Promise((r,j)=>{server.once("error",j);server.listen(0,"127.0.0.1",r)});
    const {chromium}=require("playwright");browser=await chromium.launch(launch.options);report.browser=browser.version();report.node=process.version;
    for(const caseName of caseNames(backend)){
      const directory=resolve(evidence,caseName);await mkdir(directory);const page=await browser.newPage({viewport:{width:256,height:128},deviceScaleFactor:1});
      const errors=[];page.on("pageerror",e=>errors.push(e.message));const row={case:caseName,frames:[],errors,reached:"setup",pass:false,requestStart:report.requests.length};report.cases.push(row);
      try{
        await installStudioGpuFence(page);await page.goto("http://127.0.0.1:"+server.address().port);await bounded(page.evaluate(setup,{backend,caseName}),60000,"setup");
        const op=async method=>{row.reached=method;return bounded(page.evaluate(m=>r39[m](),method),65000,method)};
        const frame=async(method,name)=>{const f=await capture(page,directory,name,await op(method));row.frames.push(f);return f};
        const a=await frame("initialize","original"),h=await frame("healthy","healthy-reference"),b=await frame("targetBefore","target-before");
        row.loss=await op("loseAndFirstRender");if(!row.loss.barrier.observed)throw Error("BARRIER_NOT_OBSERVED");
        const t=await frame("targetAfter","target-after"),cb=await frame("alreadyBefore","already-before");
        row.already=await op("alreadyLost");const ca=await frame("alreadyAfter","already-after");
        row.restore=await op("restore");const r=await frame("restoredDraw","restored-reference");
        row.final=await bounded(page.evaluate(()=>r39.report()),5000,"actual precleanup");
        assert.deepEqual(b.after,row.loss.before);assert.deepEqual(row.loss.before,row.loss.immediate);assert.deepEqual(row.loss.after,t.before);
        assert.deepEqual(cb.after,row.already.before);assert.deepEqual(row.already.after,ca.before);assert.equal(cb.cpu.sha256,ca.cpu.sha256);
        assert.deepEqual(ca.after,row.restore.before.rescue);assert.deepEqual(r.before,row.restore.after.rescue);
        assert.equal(h.gpu.sha256,r.gpu.sha256);assert.equal(h.cpu.sha256,r.cpu.sha256);assert.equal(h.sceneSha256,r.sceneSha256);
        assert.notEqual(a.gpu.sha256,h.gpu.sha256);assert.notEqual(a.cpu.sha256,h.cpu.sha256);
        assert.deepEqual(errors,[]);assert.deepEqual(row.frames.map(f=>f.name),PHASES);
        row.target={backend,case:caseName,controlsPass:true,actualLossBarrier:row.loss.barrier.observed,error:row.loss.rejection,before:row.loss.before,after:row.loss.after,reference:h.after,beforeCpu:b.cpu.sha256,afterCpu:t.cpu.sha256,referenceCpu:h.cpu.sha256};
        row.classification=classify(row.target);assert.notEqual(row.classification,"inconclusive");
        row.reached="cleanup";await bounded(page.evaluate(()=>r39.cleanup()),5000,"cleanup");row.reached="finished";row.pass=true;
      }catch(e){row.error=err(e);row.final=await bounded(page.evaluate(()=>globalThis.r39?.report()),5000,"failure snapshot").catch(()=>null);throw e}
      finally{await page.close();row.requestEnd=report.requests.length;await writeFile(resolve(directory,"case-report.json"),JSON.stringify(row,null,2)+"\n");console.log("R39_LOST_RENDER_CASE "+JSON.stringify({case:row.case,classification:row.classification??null,pass:row.pass,reached:row.reached}))}
    }
    assert.ok(report.cases.every(x=>x.pass));assert.ok(report.cases.slice(backend==="webgpu"?1:0).every(x=>x.classification==="healthy_control"));
    report.packageAfter=await verifyPackage(root);assert.deepEqual(report.packageAfter,report.package);
    report.status=backend==="webgl2"?"GL2_ACTUAL_LOST_RENDER_PRESERVED":report.cases[0].classification==="confirmed_guarded_red"?"OBSERVED_LOST_RENDER_MUTATED_VIEWPORT":"LOST_RENDER_PRESERVED_VIEWPORT";
    report.pass=report.status!=="OBSERVED_LOST_RENDER_MUTATED_VIEWPORT";process.exitCode=report.pass?0:1;
  }catch(e){report.error=err(e);process.exitCode=2}
  finally{await browser?.close();if(server)await new Promise(r=>server.close(r));await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n");console.log(JSON.stringify({status:report.status,pass:report.pass,cases:report.cases.length}));}
}
if(process.argv[2]==="--self-test")selfTest();else main().catch(e=>{console.error(e);process.exitCode=2});
