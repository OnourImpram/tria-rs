#!/usr/bin/env node
// R38 test-only: actual WebGPU reentrant loss-resize newer desired viewport.
// No synthetic events, mock raw handles, fallback, external assets, or large allocation.
const assert = require("node:assert/strict");
const {createServer}=require("node:http");
const {readFile,writeFile,mkdir,readdir,realpath}=require("node:fs/promises");
const {resolve,extname,sep,relative}=require("node:path");
const {createHash}=require("node:crypto");
const {sdkFeatureLaunchOptions}=require("./browser-launch.cjs");
const {installStudioGpuFence}=require("./studio-gpu-fence.cjs");
// Exact final R37 installed baseline; no report-derived expected pins.
const REFERENCE=Object.freeze({
  "commit": "ad9391c249681ae1e474d73f525ccce0743fa429",
  "tree": "4f368c6d51dc3984a185db03366bf5dfb9e7c2e6",
  "buildSource": "3866ea578f4c166d902fecfe8b968daa84f5b159",
  "buildHelper": "7ae746a367127d71fccc25dc877a98ed3ccf87aa",
  "freshRun": 51684138710,
  "freshJob": 159766459222,
  "artifactId": 17809170179,
  "archiveSha256": "61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5",
  "npmSha256": "f9d87a9b4f9ad3603427730bc4a7f260a1a1690e01fb970a8ac0363fd67dceae",
  "npmBytes": 2424756,
  "npmReportSha256": "71d6725b1d4bfbc44fd4edbab71a9113bbf33a7275c1f5e492714de8fffadc5d",
  "npmMembers": 65,
  "unpackedBytes": 7514323,
  "bindingSha256": "ed71c6dd20b1fb5a2e983e9853bdb2e2e08978de0d37d445b762e0449fab58b4",
  "bindingInputSha256": "b6e4fcd16123fee4e7b167b13b4fd8394f09a17f8c87544efb7fe50272f191e3",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "98b73a0963508303149fe9e9b8e90206e5a4624fed9830eea05dad56a31092d7",
  "gpuBlob": "5d13aaccd8306b60e07ba05398bff786a3af91fb",
  "gpuSourceSha256": "bd3085b089a026536029d79a33e62f653fe462edbf94d9ecf275c6070dd0f2be",
  "gpuSourceBytes": 17214,
  "typesBlob": "c4b37b75b269eaaa9974dbce2ddeb2bccfcea948",
  "typesSourceSha256": "0d7f68ba8269c3dbe103c504b908f70016ee7a2e20de1eb6386f2d63a31a9a1e",
  "typesSourceBytes": 29279,
  "gpuJsSha256": "57511ed5fd3b2f8a2c6c723009272e64d8828540c3898c3beba0064b52cd4824",
  "cpuWasmSha256": "a9c20d7aff576db1136fd2c4c7e50a8d820d2989a72a702121887d522f992b6b",
  "gpuWasmSha256": "ca595b7f53195c27a80097debdaeeb29e4d7c56e3bb5f51030516119f216a568"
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
  assert.ok(process.env.TRIA_R38_PACKAGE_REPORT,"exact verified npm package report path required");
  const r=REFERENCE,actual=await packageInventory(root),bytes=await readFile(process.env.TRIA_R38_PACKAGE_REPORT);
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

const INITIAL=[65,65], OUTER=[97,65], INNER=[81,49];
const CASES=["nested-on-lost","no-nested","post-return"];
const STAGES=["initial","ordinary-outer","ordinary-return","restored","reference-inner","reference-outer"];
function classify(row){
  if(row.controlsPass!==true || row.actualLossBarrier!==true || !["nested-on-lost","no-nested","post-return"].includes(row.case))return "inconclusive";
  const outer=equal(row.outerReturn,OUTER),inner=equal(row.outerReturn,INNER);
  if(row.case==="nested-on-lost"){
    if(!equal(row.innerReturn,INNER)||!equal(row.sequence,["outer-start","lost-enter","inner-return","outer-return","restored"])||
      !equal(row.finalDesired,row.outerReturn)||!equal(row.restoredExtent,row.finalDesired))return "inconclusive";
    if(outer && equal(row.callbackEntry,INITIAL))return "confirmed_guarded_red";
    if(inner && equal(row.callbackEntry,OUTER))return "no_gap_observed";
  }else{
    const want=row.case==="no-nested"?OUTER:INNER;
    const seq=["outer-start","lost-enter","outer-return",...(row.case==="post-return"?["post-return-resize"]:[]),"restored"];
    if(outer && row.innerReturn===null && equal(row.sequence,seq)&&equal(row.finalDesired,want)&&equal(row.restoredExtent,want)&&
      (equal(row.callbackEntry,INITIAL)||equal(row.callbackEntry,OUTER)))return "healthy_control";
  }
  return "inconclusive";
}
function selfTest(){
  const b={case:"nested-on-lost",controlsPass:true,actualLossBarrier:true,innerReturn:INNER,outerReturn:OUTER,callbackEntry:INITIAL,
    finalDesired:OUTER,restoredExtent:OUTER,sequence:["outer-start","lost-enter","inner-return","outer-return","restored"]};
  const g={...b,outerReturn:INNER,finalDesired:INNER,restoredExtent:INNER,callbackEntry:OUTER};
  const n={...b,case:"no-nested",innerReturn:null,sequence:["outer-start","lost-enter","outer-return","restored"]};
  const p={...n,case:"post-return",finalDesired:INNER,restoredExtent:INNER,sequence:["outer-start","lost-enter","outer-return","post-return-resize","restored"]};
  assert.equal(classify(b),"confirmed_guarded_red");assert.equal(classify(g),"no_gap_observed");
  assert.equal(classify(n),"healthy_control");assert.equal(classify(p),"healthy_control");
  for(const x of [{...b,actualLossBarrier:false},{...b,controlsPass:false},{...b,innerReturn:OUTER},{...g,callbackEntry:INITIAL},
      {...b,sequence:b.sequence.slice(1)},{...g,restoredExtent:OUTER},{...p,finalDesired:OUTER},{...n,outerReturn:INNER}])
    assert.equal(classify(x),"inconclusive");
  console.log("Pure target classifier: guarded red and green, two independent controls, eight inconclusive negatives. No browser/runtime.");
}
async function setup({caseName}){
  const {initTria,TriaEngine,GpuRenderer}=await import("/dist/gpu.js");
  const check=(x,m)=>{if(!x)throw Error(m)}, same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
  const initial=[65,65],outer=[97,65],inner=[81,49],sequence=[],callbackRows=[];
  const pause=ms=>new Promise(r=>setTimeout(r,ms)),raf=()=>new Promise(r=>requestAnimationFrame(r));
  const deadline=async(p,label)=>{let t;try{return await Promise.race([p,new Promise((_,reject)=>{t=setTimeout(()=>reject(Error(label+" timed out")),30000)})]);}finally{clearTimeout(t)}};
  const wait=async(pred,label)=>{const end=performance.now()+30000;while(!pred()){check(performance.now()<end,label+" timed out");await pause(16)}};
  const diagnostic=()=>globalThis.__triaStudioGpuDiagnostics();
  const err=e=>e?{name:String(e.name??typeof e),code:e.code??null,message:String(e.message??e).slice(0,2048)}:null;
  const observed=new WeakMap();let savedDescriptor,observer;
  if(typeof GPUCanvasContext.prototype.getConfiguration!=="function"){
    const proto=GPUCanvasContext.prototype;savedDescriptor=Object.getOwnPropertyDescriptor(proto,"configure");
    check(typeof savedDescriptor?.value==="function","actual configure unavailable");
    const native=savedDescriptor.value;
    observer=function(config){const result=Reflect.apply(native,this,arguments);observed.set(this,config.device);return result};
    Object.defineProperty(proto,"configure",{...savedDescriptor,value:observer});
  }
  const owners={};let oldDevice,oldId,restoredDevice,referenceDevice,phase="admission",intentional=false,target,lossResult,invalidResult;
  function native(o){
    const c=o.canvas.getContext("webgpu");const d=c?.getConfiguration?.()?.device??observed.get(c);
    check(c instanceof GPUCanvasContext&&d instanceof GPUDevice&&typeof d.queue?.onSubmittedWorkDone==="function","actual configured native WebGPU device");
    return {context:c,device:d};
  }
  function make(id,size){
    const canvas=document.getElementById(id);
    canvas.width=size[0];canvas.height=size[1];
    const engine=new TriaEngine(...size);engine.setClearColor([0,0,0,1]);engine.postProcess.set({toneMap:"linear"});
    engine.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:1,near:.1,far:10});
    engine.scene.addPrimitive("independent red opaque sphere","sphere",engine.materials.create({baseColor:[1,0,0,1],unlit:true}));
    check(engine.telemetry().nodes===1,"exact fixture scene");
    return {canvas,engine,gpu:null};
  }
  const frameCount=o=>o.engine.telemetry().frame_count;
  const desired=o=>[o.gpu.width,o.gpu.height];
  function snapshot(o){
    return {state:o.gpu.state,error:err(o.gpu.error),backend:o.gpu.backend,label:o.gpu.label,fallback:err(o.gpu.fallbackReason),sameCanvas:o.gpu.canvas===o.canvas,
      desired:desired(o),canvas:[o.canvas.width,o.canvas.height],engine:[o.engine.width,o.engine.height],frame:frameCount(o),nodes:o.engine.telemetry().nodes,
      scene:o.engine.exportSceneJson(),documentHidden:document.hidden};
  }
  function checkDiagnostic(wantDevices){
    const d=diagnostic();
    check(d.deviceCount===wantDevices&&!d.firstError&&d.dropped===0,"unexpected native diagnostics "+JSON.stringify(d));
    const losses=d.events.filter(x=>x.kind==="device-lost");
    if(intentional)check(losses.length===1&&losses[0].reason==="destroyed"&&losses[0].device===oldId,"wrong intentional native loss");
    else check(losses.length===0&&!d.firstLoss,"unexpected initial native loss");
    return d;
  }
  function checkLive(key){
    const o=owners[key],s=snapshot(o),n=native(o);
    check(s.state==="ready"&&s.error===null&&s.backend==="webgpu"&&s.fallback===null&&s.label.includes("WebGPU")&&s.sameCanvas&&!s.documentHidden,"strict ready backend");
    check(s.nodes===1&&same(s.desired,s.canvas)&&same(s.engine,s.canvas),"actual extent/engine/scene mismatch");
    check(n.device===(key==="ref"?referenceDevice:intentional?restoredDevice:oldDevice),"native device changed");
    checkDiagnostic(referenceDevice?3:intentional?2:1);
    return s;
  }
  function onLost(error){
    sequence.push("lost-enter");const before=snapshot(owners.gpu),r={phase,kind:"lost",error:err(error),before,innerReturn:null,innerSameOwner:null,after:null};
    callbackRows.push(r);
    if(caseName==="nested-on-lost"){
      r.innerSameOwner=owners.gpu.gpu.resize(...inner)===owners.gpu.gpu;
      r.innerReturn=desired(owners.gpu);sequence.push("inner-return");
    }
    r.after=snapshot(owners.gpu);
  }
  function onRestored(){sequence.push("restored");callbackRows.push({phase,kind:"restored",before:snapshot(owners.gpu)})}
  async function initialize(){
    await initTria();const o=owners.gpu=make("gpu",initial);
    o.gpu=await deadline(GpuRenderer.create(o.canvas,{backend:"webgpu",samples:1,shadowMapSize:0,autoRestore:false,onLost,onRestored}),"forced original WebGPU device");
    oldDevice=native(o).device;oldId=diagnostic().events.filter(x=>x.kind==="configured").at(-1)?.device;
    check(Number.isInteger(oldId)&&oldId>0&&callbackRows.length===0&&sequence.length===0,"original configured device identity");
    return draw("gpu");
  }
  async function draw(key){
    const o=owners[key],before=frameCount(o),stats=o.gpu.render(o.engine);
    check(stats&&stats.instances>0&&stats.drawCalls>0&&stats.triangles>0&&frameCount(o)===before+1,"actual mesh GPU frame");
    const s=checkLive(key);
    const fence=await deadline(globalThis.__triaCaptureFence(o.canvas,"WebGPU"),"real GPU queue fence");
    check(fence.kind==="webgpu","wrong actual fence");
    await deadline((async()=>{await raf();await raf()})(),"two compositor frames");
    checkLive(key);
    const cpu=o.engine.renderCpu();check(cpu.length===s.canvas[0]*s.canvas[1]*4&&frameCount(o)===before+2,"actual CPU reference frame");
    return {owner:key,width:s.canvas[0],height:s.canvas[1],before,after:frameCount(o),backend:s.backend,label:s.label,fence:fence.kind,
      desired:s.desired,canvas:s.canvas,engine:s.engine,nodes:s.nodes,stats,scene:o.engine.exportSceneJson(),cpu:Array.from(cpu)};
  }
  function invalid(){
    const o=owners.gpu,before=checkLive("gpu");let rejection=null;
    try{o.gpu.resize(-1,65)}catch(e){rejection=err(e)}
    const after=checkLive("gpu");check(rejection?.code==="invalid_size"&&same(before,after),"negative invalid resize not atomic");
    invalidResult={before,after,rejection};return invalidResult;
  }
  async function ordinaryOuter(){check(owners.gpu.gpu.resize(...outer)===owners.gpu.gpu,"valid outer owner");return draw("gpu")}
  async function ordinaryReturn(){check(owners.gpu.gpu.resize(...initial)===owners.gpu.gpu,"valid return owner");return draw("gpu")}
  async function lose(){
    const o=owners.gpu,prior=checkLive("gpu"),beforeLoss=diagnostic();
    intentional=true;phase="intentional-destroy";oldDevice.destroy();const loss=await deadline(oldDevice.lost,"actual native destroyed device");
    check(loss.reason==="destroyed","actual intentional loss reason");await wait(()=>diagnostic().firstLoss?.device===oldId,"passive actual loss receipt");
    await raf();await raf();
    const beforeResize=snapshot(o),beforeTrace=checkDiagnostic(1);
    check(beforeResize.state==="ready"&&beforeResize.error===null&&same(beforeResize,prior),"first resize actual barrier unobserved");
    check(callbackRows.length===0&&sequence.length===0,"unexpected early SDK loss callback");
    phase="outer-resize";sequence.push("outer-start");let outerSameOwner=false,resizeError=null;
    try{outerSameOwner=o.gpu.resize(...outer)===o.gpu}catch(e){resizeError=err(e)}
    sequence.push("outer-return");const afterOuter=snapshot(o);
    check(!resizeError&&outerSameOwner&&afterOuter.state==="lost"&&afterOuter.error?.code==="device_lost","actual typed loss first-operation resize");
    check(callbackRows.length===1&&callbackRows[0].kind==="lost"&&callbackRows[0].phase===phase&&callbackRows[0].error?.code==="device_lost","exact same-call SDK loss callback");
    const cb=callbackRows[0];
    for(const q of [cb.before,cb.after,afterOuter])check(q.state==="lost"&&q.error?.code==="device_lost"&&q.frame===prior.frame&&q.scene===prior.scene&&same(q.engine,prior.engine)&&q.nodes===prior.nodes,"loss resize mutated retained engine");
    if(caseName==="nested-on-lost")check(cb.innerSameOwner===true&&same(cb.innerReturn,inner)&&same(cb.after.desired,inner),"actual nested resize success");
    else check(cb.innerReturn===null&&cb.innerSameOwner===null&&same(cb.before,cb.after),"no nested callback control");
    let lostRender=null;const lostBefore=snapshot(o);try{o.gpu.render(o.engine)}catch(e){lostRender=err(e)}
    check(lostRender?.code==="device_lost"&&same(lostBefore,snapshot(o)),"manual lost render must not change retained engine");
    if(caseName==="post-return"){
      phase="post-return-resize";check(o.gpu.resize(...inner)===o.gpu&&same(desired(o),inner),"standalone later lost resize");
      sequence.push("post-return-resize");
    }
    const final=snapshot(o);check(final.state==="lost"&&final.error?.code==="device_lost"&&final.frame===prior.frame&&final.scene===prior.scene&&same(final.engine,initial),"pre-restore retained scene/frame");
    lossResult={reason:loss.reason,oldId,beforeLoss,beforeTrace,prior,beforeResize,afterOuter,outerSameOwner,resizeError,callback:cb,
      outerReturn:afterOuter.desired,innerReturn:cb.innerReturn,callbackEntry:cb.before.desired,lostRender,final,sequenceBeforeRestore:sequence.slice(),actualLossBarrier:true,
      afterTrace:checkDiagnostic(1)};
    return lossResult;
  }
  async function restore(){
    const o=owners.gpu;phase="manual-restore";await deadline(o.gpu.restore(),"actual manual replacement device");
    const got=native(o);restoredDevice=got.device;
    check(restoredDevice!==oldDevice&&callbackRows.length===2&&callbackRows[1].kind==="restored"&&callbackRows[1].phase===phase,"new device and exactly one restored callback");
    const s=snapshot(o);check(s.state==="ready"&&s.error===null&&same(s.desired,lossResult.final.desired)&&same(s.canvas,s.desired)&&same(s.engine,initial)&&s.frame===lossResult.prior.frame&&s.scene===lossResult.prior.scene,
      "restore before frame changed retained engine or desired viewport");
    checkDiagnostic(2);target={case:caseName,controlsPass:true,actualLossBarrier:true,innerReturn:lossResult.innerReturn,outerReturn:lossResult.outerReturn,
      callbackEntry:lossResult.callbackEntry,finalDesired:lossResult.final.desired,restoredExtent:s.canvas,sequence:sequence.slice()};
    return draw("gpu");
  }
  async function referenceInner(){
    const original=checkLive("gpu"),o=owners.ref=make("ref",inner);
    o.gpu=await deadline(GpuRenderer.create(o.canvas,{backend:"webgpu",samples:1,shadowMapSize:0,autoRestore:false}),"independent fresh reference");
    referenceDevice=native(o).device;
    check(referenceDevice!==oldDevice&&referenceDevice!==restoredDevice&&o.canvas!==owners.gpu.canvas&&o.engine!==owners.gpu.engine,"separate real GPU reference device/canvas/engine");
    check(same(original,checkLive("gpu")),"fresh reference changed recovered owner");
    const result=await draw("ref");check(same(original,checkLive("gpu")),"independent inner draw changed recovered owner");return result;
  }
  async function referenceOuter(){
    const original=checkLive("gpu"),o=owners.ref;check(o.gpu.resize(...outer)===o.gpu,"independent reference outer resize");
    const result=await draw("ref");check(same(original,checkLive("gpu")),"independent outer draw changed recovered owner");return result;
  }
  globalThis.r38={
    initialize,invalid,ordinaryOuter,ordinaryReturn,lose,restore,referenceInner,referenceOuter,checkLive,
    report:()=>({target,invalidResult,lossResult,callbackRows,sequence,finalGpu:owners.gpu?.gpu?snapshot(owners.gpu):null,
      finalRef:owners.ref?.gpu?snapshot(owners.ref):null,diagnostic:diagnostic()}),
    cleanup(){for(const key of ["ref","gpu"]){const o=owners[key];o?.gpu?.free();o?.engine?.dispose()}
      if(savedDescriptor){const proto=GPUCanvasContext.prototype;check(Object.getOwnPropertyDescriptor(proto,"configure").value===observer,"observer descriptor replacement");Object.defineProperty(proto,"configure",savedDescriptor)}}
  };
}
async function capture(page,directory,name,frame){
  const cpu=Buffer.from(frame.cpu),scene=Buffer.from(frame.scene),path=resolve(directory,name+".png");
  await writeFile(resolve(directory,name+"-cpu.rgba"),cpu);await writeFile(resolve(directory,name+".scene.json"),scene);
  const png=await page.locator("#"+frame.owner).screenshot({path});
  const decoded=await bounded(page.evaluate(async b64=>{
    const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");ctx.drawImage(image,0,0);image.close();
    return {width:ctx.canvas.width,height:ctx.canvas.height,rgba:Array.from(ctx.getImageData(0,0,ctx.canvas.width,ctx.canvas.height).data)};
  },png.toString("base64")),30000,"PNG decode");
  const raw=Buffer.from(decoded.rgba);await writeFile(resolve(directory,name+"-gpu.rgba"),raw);
  assert.deepEqual([decoded.width,decoded.height],[frame.width,frame.height]);assert.equal(cpu.length,raw.length);assert.equal(raw.length,frame.width*frame.height*4);
  await bounded(page.evaluate(key=>r38.checkLive(key),frame.owner),3000,"post-capture native/state check");
  function describe(b){
    let nonBlank=0;for(let i=0;i<b.length;i+=4){assert.equal(b[i+3],255);if(b[i]||b[i+1]||b[i+2])nonBlank++}
    const p=4*(Math.floor(frame.height/2)*frame.width+Math.floor(frame.width/2));
    const center=[...b.subarray(p,p+4)];assert.deepEqual(center,[255,0,0,255]);assert.ok(nonBlank>0&&nonBlank<frame.width*frame.height);
    return {bytes:b.length,sha256:D(b),center,nonBlank};
  }
  const {cpu:unused,scene:unusedScene,...rest}=frame;
  const row={name,...rest,cpu:describe(cpu),gpu:{...describe(raw),pngSha256:D(png)},sceneSha256:D(scene),sceneBytes:scene.length};
  assert.equal(row.after,row.before+2);assert.equal(row.backend,"webgpu");assert.equal(row.fence,"webgpu");
  console.log("R38_LOSS_RESIZE_FRAME "+JSON.stringify(row));return row;
}
function sameFrame(a,b){
  assert.deepEqual([a.width,a.height],[b.width,b.height]);assert.equal(a.cpu.sha256,b.cpu.sha256);assert.equal(a.gpu.sha256,b.gpu.sha256);assert.equal(a.sceneSha256,b.sceneSha256);
}
async function main(){
  const root=resolve(process.env.TRIA_PACKAGE_DIR??"");assert.ok(process.env.TRIA_PACKAGE_DIR,"exact installed package required");
  const evidence=resolve(process.env.TRIA_R38_LOSS_RESIZE_EVIDENCE_DIR??"");assert.ok(process.env.TRIA_R38_LOSS_RESIZE_EVIDENCE_DIR,"new evidence directory required");
  await mkdir(evidence,{recursive:false});assert.equal((await readdir(evidence)).length,0);
  const launch=sdkFeatureLaunchOptions("webgpu",process.platform,process.env);
  const report={schema:1,scope:"Actual forced software-headed WebGPU device loss, manual restore, reentrant public SDK resize. No physical hardware or performance claim.",status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,cases:[],requests:[]};
  let browser,server;
  try{
    report.package=await verifyPackage(root);
    assert.equal(launch.profile,"software-vulkan-headful");assert.equal(launch.mode,"headful-x11");assert.equal(launch.options.headless,false);
    assert.ok(launch.options.args.includes("--ozone-platform=x11")&&!launch.options.args.includes("--disable-vulkan-surface"));
    report.launch={profile:launch.profile,mode:launch.mode,headless:launch.options.headless,flags:launch.options.args};
    server=createServer(async(req,res)=>{
      const path=new URL(req.url,"http://127.0.0.1").pathname;report.requests.push({method:req.method,path});
      if(path==="/")return res.writeHead(200,{"Content-Type":"text/html"}).end('<!doctype html><style>body{margin:0;display:flex;gap:8px;align-items:flex-start}canvas{display:block}</style><canvas id="gpu" width="65" height="65"></canvas><canvas id="ref" width="81" height="49"></canvas>');
      if(path==="/favicon.ico")return res.writeHead(204).end();
      const file=resolve(root,"."+path);
      if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
      try{res.writeHead(200,{"Content-Type":({".wasm":"application/wasm",".js":"text/javascript"})[extname(file)]||"application/octet-stream"}).end(await readFile(file))}
      catch{res.destroy()}
    });await new Promise((r,j)=>{server.once("error",j);server.listen(0,"127.0.0.1",r)});
    const {chromium}=require("playwright");browser=await chromium.launch(launch.options);report.browser=browser.version();report.node=process.version;
    for(const caseName of CASES){
      const directory=resolve(evidence,caseName);await mkdir(directory);
      const page=await browser.newPage({viewport:{width:256,height:128},deviceScaleFactor:1});
      const errors=[];page.on("pageerror",e=>errors.push(e.message));
      const row={case:caseName,frames:[],errors,reached:"setup",pass:false,requestStart:report.requests.length};
      report.cases.push(row);
      try{
        await installStudioGpuFence(page);await page.goto("http://127.0.0.1:"+server.address().port);
        await bounded(page.evaluate(setup,{caseName}),60000,"setup");
        const op=async(method)=>{row.reached=method;return bounded(page.evaluate(m=>r38[m](),method),65000,method)};
        const frame=async(method,name)=>{const f=await capture(page,directory,name,await op(method));row.frames.push(f);return f};
        const initial=await frame("initialize","initial");
        row.invalid=await op("invalid");
        const out=await frame("ordinaryOuter","ordinary-outer");const returned=await frame("ordinaryReturn","ordinary-return");
        sameFrame(initial,returned);assert.deepEqual([out.width,out.height],OUTER);
        row.loss=await op("lose");const restored=await frame("restore","restored");
        const ri=await frame("referenceInner","reference-inner"),ro=await frame("referenceOuter","reference-outer");
        assert.deepEqual([ri.width,ri.height],INNER);assert.deepEqual([ro.width,ro.height],OUTER);
        assert.notEqual(ri.gpu.sha256,ro.gpu.sha256);assert.notEqual(ri.cpu.sha256,ro.cpu.sha256);
        row.state=await bounded(page.evaluate(()=>r38.report()),5000,"precleanup diagnostic");
        row.target=row.state.target;assert.equal(row.target.controlsPass,true);
        sameFrame(restored,equal(row.target.restoredExtent,INNER)?ri:ro);
        assert.deepEqual(errors,[]);assert.deepEqual(row.frames.map(f=>f.name),STAGES);
        row.classification=classify(row.target);assert.notEqual(row.classification,"inconclusive");
        row.reached="cleanup";await bounded(page.evaluate(()=>r38.cleanup()),5000,"cleanup");
        row.reached="finished";row.pass=true;
      }catch(e){row.error=err(e);row.state=await bounded(page.evaluate(()=>globalThis.r38?.report()),5000,"failure snapshot").catch(()=>null);throw e}
      finally{await page.close();row.requestEnd=report.requests.length;await writeFile(resolve(directory,"case-report.json"),JSON.stringify(row,null,2)+"\n");console.log("R38_LOSS_RESIZE_CASE "+JSON.stringify({case:row.case,classification:row.classification??null,pass:row.pass,reached:row.reached}))}
    }
    assert.deepEqual(report.cases.slice(1).map(x=>x.classification),["healthy_control","healthy_control"]);assert.ok(report.cases.every(x=>x.pass));
    report.packageAfter=await verifyPackage(root);assert.deepEqual(report.packageAfter,report.package);
    report.status=report.cases[0].classification==="confirmed_guarded_red"?"OBSERVED_REENTRANT_RESIZE_OVERWRITTEN":"REENTRANT_NEWER_RESIZE_RETAINED";
    report.pass=report.status==="REENTRANT_NEWER_RESIZE_RETAINED";process.exitCode=report.pass?0:1;
  }catch(e){report.error=err(e);process.exitCode=2}
  finally{await browser?.close();if(server)await new Promise(r=>server.close(r));await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n");console.log(JSON.stringify({status:report.status,pass:report.pass,cases:report.cases.length}));}
}
if(process.argv[2]==="--self-test")selfTest();else main().catch(e=>{console.error(e);process.exitCode=2});
