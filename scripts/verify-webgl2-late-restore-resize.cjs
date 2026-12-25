#!/usr/bin/env node
// R35 test-only candidate: actual WebGL2 loss/restoration and a late oversized
// desired resize. No synthetic events, fallback, model download, or huge allocation.
const assert = require("node:assert/strict");
const { createServer } = require("node:http");
const { readFile, writeFile, readdir, mkdir } = require("node:fs/promises");
const { resolve, extname, sep } = require("node:path");
const { createHash } = require("node:crypto");
const { sdkFeatureLaunchOptions } = require("./browser-launch.cjs");
const { installStudioGpuFence } = require("./studio-gpu-fence.cjs");
const hash = b => createHash("sha256").update(b).digest("hex");
const errorInfo = e => ({name:String(e?.name ?? typeof e),code:e?.code ?? null,
  message:String(e?.message ?? e).slice(0,2048)});
const bounded = async (promise, ms, label) => {
  let timer;
  try{return await Promise.race([promise,new Promise((_,reject)=>{
    timer=setTimeout(()=>reject(Error(label+" timed out")),ms);
  })]);}finally{clearTimeout(timer);}
};
const dimensions=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===2&&b.length===2&&a.every((x,i)=>x===b[i]);
const typedSizeError=e=>e?.name==="TriaGpuError"&&e.code==="invalid_size"&&typeof e.message==="string"&&e.message.length>0;
const order=["late-invalid","late-valid","unchanged"];

// Status joining does not manufacture observations. Only the actual case runner
// can set controlsPass after the independent full-image and native state gates.
function classify(rows) {
  if(rows.length!==3||rows.some((r,i)=>r.case!==order[i]||r.controlsPass!==true))
    return {status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,exit:1};
  if(rows.some(r=>r.barrierObserved!==true))
    return {status:"BARRIER_NOT_OBSERVED",pass:false,exit:2};
  if(rows[1].status!=="VALID_LATE_RESTORED"||rows[2].status!=="UNCHANGED_RESTORED")
    return {status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,exit:1};
  if(rows[0].status==="LATE_INVALID_FALSE_READY")
    return {status:"OBSERVED_LATE_INVALID_FALSE_READY",pass:false,exit:1};
  if(rows[0].status==="LATE_INVALID_REJECTED_ATOMICALLY")
    return {status:"OBSERVED_LATE_INVALID_REJECTED_ATOMICALLY",pass:true,exit:0};
  return {status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,exit:1};
}
function syntheticClassifierControls(){
  const make=()=>order.map((c,i)=>({case:c,controlsPass:true,barrierObserved:true,
    status:["LATE_INVALID_FALSE_READY","VALID_LATE_RESTORED","UNCHANGED_RESTORED"][i]}));
  let r=make();assert.equal(classify(r).status,"OBSERVED_LATE_INVALID_FALSE_READY");
  r[0].status="LATE_INVALID_REJECTED_ATOMICALLY";assert.equal(classify(r).pass,true);
  for(const mutate of [x=>x.pop(),x=>x[0].controlsPass=false,x=>x[1].status="unexpected",x=>x[0].status="unexpected",x=>x.reverse()]){
    r=make();mutate(r);assert.equal(classify(r).status,"INCOMPLETE_OR_GATE_FAILURE");
  }
  r=make();r[0].barrierObserved=false;assert.equal(classify(r).exit,2);
  console.log("Pure classifier 2 outcome controls, 5 inconclusive controls, 1 absent-barrier control; no browser execution.");
}

async function setup(which) {
  const {initTria,TriaEngine,GpuRenderer}=await import("/dist/gpu.js");
  const canvas=document.getElementById("gpu");
  const check=(value,label)=>{if(!value)throw Error(label);};
  const same=(a,b)=>a?.length===b?.length&&a.every((x,i)=>x===b[i]);
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const raf=()=>new Promise(r=>requestAnimationFrame(r));
  const wait=async(predicate,label)=>{
    const until=performance.now()+30000;
    while(!predicate()){check(performance.now()<until,label+" timed out");await sleep(16);}
  };
  const deadline=async(promise,label)=>{
    let timer;try{return await Promise.race([promise,new Promise((_,reject)=>{
      timer=setTimeout(()=>reject(Error(label+" timed out")),30000);
    })]);}finally{clearTimeout(timer);}
  };
  const err=e=>({name:String(e?.name ?? typeof e),code:e?.code ?? null,
    message:String(e?.message ?? e).slice(0,2048)});
  let engine,reference,gpu,gl,ext,max,invalid,settled,initialPromise;
  const nativeEvents=[],callbacks=[],operations=[];
  const frames=e=>e.telemetry().frame_count;
  const make=(w,h)=>{
    const e=new TriaEngine(w,h);
    e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
    e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:1,near:.1,far:10});
    const mat=e.materials.create({baseColor:[0,0,1,1],unlit:true});
    e.scene.addPrimitive("independent blue sphere","sphere",mat);
    return e;
  };
  function snapshot() {
    return {backend:gpu?.backend??null,label:gpu?.label??null,sdkState:gpu?.state??null,
      error:gpu?.error?err(gpu.error):null,desired:gpu?[gpu.width,gpu.height]:null,
      canvas:[canvas.width,canvas.height],buffer:gl?[gl.drawingBufferWidth,gl.drawingBufferHeight]:null,
      nativeLost:gl?.isContextLost()??null,engine:engine?[engine.width,engine.height]:null,
      frameCount:engine?frames(engine):null,nodes:engine?engine.telemetry().nodes:null,
      scene:engine?engine.exportSceneJson():null,nativeEventCount:nativeEvents.length,
      callbackCount:callbacks.length,documentHidden:document.hidden};
  }
  function event(event){
    // Registered after SDK listeners; only they cancel native loss.
    nativeEvents.push({type:event.type,isTrusted:event.isTrusted,cancelable:event.cancelable,
      defaultPrevented:event.defaultPrevented,nativeLost:gl?.isContextLost()??null,
      sdkState:gpu?.state??null,callbackCount:callbacks.length,ms:performance.now()});
  }
  function checkLive(allowDesiredMismatch=false){
    check(gpu.backend==="webgl2"&&gpu.label.includes("WebGL2")&&gpu.fallbackReason===null&&gpu.state==="ready"&&gpu.error===null,"actual ready GL2 only");
    check(!document.hidden&&!gl.isContextLost()&&canvas.getContext("webgl2")===gl,"visible same live native context");
    check(gl.getError()===gl.NO_ERROR,"unexpected live GL error");
    const actual=[canvas.width,canvas.height];
    check(same(actual,[gl.drawingBufferWidth,gl.drawingBufferHeight]),"native buffer extent mismatch");
    check(same(actual,[65,65])||same(actual,[97,65]),"refuse any unexpectedly huge render target");
    if(!allowDesiredMismatch)check(same(actual,[gpu.width,gpu.height]),"ready desired/actual extent mismatch");
    const diag=globalThis.__triaStudioGpuDiagnostics();
    check(!diag.firstError&&!diag.firstLoss&&diag.dropped===0,"unexpected native diagnostic");
  }
  async function draw(e=engine,owner="original",allowDesiredMismatch=false){
    checkLive(allowDesiredMismatch);
    const actual=[canvas.width,canvas.height],before=frames(e),stats=gpu.render(e);
    check(stats&&stats.instances>0&&stats.triangles>0&&stats.drawCalls>0&&frames(e)===before+1,"actual geometry GPU frame");
    check(same([e.width,e.height],actual),"engine must use actual native viewport");
    const fence=await deadline(globalThis.__triaCaptureFence(canvas,"WebGL2"),"actual native GL fence");
    check(fence.kind==="webgl2","wrong native fence");
    await deadline((async()=>{await raf();await raf()})(),"actual compositor RAF");
    checkLive(allowDesiredMismatch);
    const cpu=e.renderCpu();
    check(cpu.length===actual[0]*actual[1]*4&&frames(e)===before+2,"actual CPU comparison frame");
    return {owner,before,after:frames(e),width:actual[0],height:actual[1],backend:gpu.backend,
      label:gpu.label,fence:fence.kind,stats,desired:[gpu.width,gpu.height],scene:e.exportSceneJson(),
      cpu:Array.from(cpu),allowDesiredMismatch};
  }
  async function initialize(){
    await initTria();
    engine=make(65,65);check(engine.telemetry().nodes===1,"exact single geometry fixture");
    gpu=await deadline(GpuRenderer.create(canvas,{backend:"webgl2",samples:1,autoRestore:false,
      onLost:e=>callbacks.push({kind:"lost",error:err(e),ms:performance.now()}),
      onRestored:()=>callbacks.push({kind:"restored",ms:performance.now()})}),"forced GL2 create");
    gl=canvas.getContext("webgl2");check(gl instanceof WebGL2RenderingContext,"actual native WebGL2 context");
    ext=gl.getExtension("WEBGL_lose_context");check(ext,"actual WEBGL_lose_context extension unavailable");
    max=gl.getParameter(gl.MAX_TEXTURE_SIZE);
    check(Number.isSafeInteger(max)&&max>=97&&max<0xffffffff,"actual bounded native max texture size");
    invalid=[max+1,1]; // just beyond actual GL limit, no giant area or memory stress.
    canvas.addEventListener("webglcontextlost",event);
    canvas.addEventListener("webglcontextrestored",event);
    check(!nativeEvents.length&&!callbacks.length,"unexpected initial loss");
    const debug=gl.getExtension("WEBGL_debug_renderer_info");
    const adapter={version:gl.getParameter(gl.VERSION),renderer:gl.getParameter(gl.RENDERER),
      vendor:gl.getParameter(gl.VENDOR),unmaskedRenderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):null};
    return {actualMax:max,invalid,adapter,initial:snapshot()};
  }
  function readyGuard(){
    checkLive();
    const before=snapshot();let rejection=null,returned=false;
    try{returned=gpu.resize(...invalid)===gpu;}catch(e){rejection=err(e);}
    const after=snapshot();const row={name:"ready-invalid",invalid,before,after,rejection,returned};
    operations.push(row);return row;
  }
  async function loseAndReturn(){
    checkLive();const before=snapshot();
    check(!nativeEvents.length&&!callbacks.length,"one real loss only per case");
    ext.loseContext();
    await wait(()=>gl.isContextLost()&&nativeEvents.length>=1,"genuine native loss event");
    check(nativeEvents.length===1&&nativeEvents[0].type==="webglcontextlost"&&nativeEvents[0].isTrusted&&
      nativeEvents[0].defaultPrevented&&gpu.state==="lost"&&callbacks.length===1&&callbacks[0].kind==="lost"&&
      callbacks[0].error.code==="device_lost","actual SDK and native loss guard");
    const lost=snapshot();await sleep(125);ext.restoreContext();
    await wait(()=>!gl.isContextLost()&&nativeEvents.length>=2,"genuine native restored event");
    check(nativeEvents.length===2&&nativeEvents[1].type==="webglcontextrestored"&&nativeEvents[1].isTrusted&&
      gpu.state==="lost"&&callbacks.length===1,"actual native restore/manual SDK boundary");
    check(gl.getParameter(gl.MAX_TEXTURE_SIZE)===max,"native device limit changed, abort instead of trying larger sizes");
    check(canvas.getContext("webgl2")===gl,"native restored context identity changed");
    const nativeReturned=snapshot(),row={name:"native-loss-return",before,lost,nativeReturned,events:nativeEvents.slice(),callbacks:callbacks.slice()};
    operations.push(row);return row;
  }
  // These operations occur in ONE synchronous page task: actual native context
  // returned, manual restore call, real restoring barrier, optional late resize.
  // No await, timer, injected event, raw-spy, or prototype interception here.
  function queueDuringRestore(){
    const before=snapshot();
    check(before.sdkState==="lost"&&!before.nativeLost&&before.nativeEventCount===2&&before.callbackCount===1,"manual restoring precondition");
    initialPromise=gpu.restore();
    // Attach handler now so a real typed rejection never becomes unhandled.
    settled=initialPromise.then(()=>({returned:true,rejection:null}),e=>({returned:false,rejection:err(e)}));
    const barrier=snapshot();
    const observed=barrier.sdkState==="restoring"&&!barrier.nativeLost&&barrier.nativeEventCount===2&&barrier.callbackCount===1;
    const requested=which==="late-invalid"?invalid:which==="late-valid"?[97,65]:null;
    let attempted=false,returnedSame=false,rejection=null;
    if(observed&&requested){attempted=true;try{returnedSame=gpu.resize(...requested)===gpu;}catch(e){rejection=err(e);}}
    const afterQueue=snapshot(),row={name:"restore-late-queue",before,barrier,observed,requested,attempted,returnedSame,rejection,afterQueue};
    operations.push(row);return row;
  }
  async function awaitRestore(){
    const outcome=await deadline(settled,"real pending restoration");
    const row={name:"restore-settled",outcome,after:snapshot(),callbacks:callbacks.slice(),events:nativeEvents.slice()};
    operations.push(row);return row;
  }
  async function recoverInvalid(){
    const before=snapshot();
    check(before.sdkState==="ready"||before.sdkState==="lost","only diagnosed ready or lost state may recover");
    const returnedSame=gpu.resize(97,65)===gpu,queued=snapshot();
    await deadline(gpu.restore(),"manual valid recovery");
    const after=snapshot(),row={name:"valid-recovery",before,returnedSame,queued,after,callbacks:callbacks.slice()};
    operations.push(row);return row;
  }
  async function freshReference(){
    const before=frames(engine);reference=make(canvas.width,canvas.height);
    const result=await draw(reference,"fresh-reference");
    check(frames(engine)===before,"reference changed original frame count");
    return result;
  }
  globalThis.gl2LateResize={initialize,readyGuard,loseAndReturn,queueDuringRestore,awaitRestore,recoverInvalid,
    draw:()=>draw(),drawWrongDesired:()=>draw(engine,"false-ready-old-native",true),freshReference,
    checkAfterCapture:allow=>checkLive(allow),snapshot:()=>({state:snapshot(),events:nativeEvents.slice(),callbacks:callbacks.slice(),operations:operations.slice(),diagnostics:globalThis.__triaStudioGpuDiagnostics()}),
    cleanup(){reference?.dispose();gpu?.free();engine?.dispose();canvas.removeEventListener("webglcontextlost",event);canvas.removeEventListener("webglcontextrestored",event);}
  };
}
function describe(bytes,w,h){
  assert.equal(bytes.length,w*h*4);let covered=0;
  for(let i=0;i<bytes.length;i+=4)if(bytes[i]||bytes[i+1]||bytes[i+2]||bytes[i+3]!==255)covered++;
  const center=4*(Math.floor(h/2)*w+Math.floor(w/2));
  return {sha256:hash(bytes),covered,center:[...bytes.subarray(center,center+4)]};
}
async function capture(page,dir,name,result){
  const cpu=Buffer.from(result.cpu),scene=Buffer.from(result.scene);
  await writeFile(resolve(dir,name+"-cpu.rgba"),cpu);await writeFile(resolve(dir,name+".scene.json"),scene);
  const png=await page.locator("#gpu").screenshot({path:resolve(dir,name+".png")});
  const decoded=await bounded(page.evaluate(async b64=>{
    const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");
    ctx.drawImage(image,0,0);image.close();
    return {width:ctx.canvas.width,height:ctx.canvas.height,rgba:Array.from(ctx.getImageData(0,0,ctx.canvas.width,ctx.canvas.height).data)};
  },png.toString("base64")),30000,"actual PNG decode");
  const gpu=Buffer.from(decoded.rgba);await writeFile(resolve(dir,name+"-gpu.rgba"),gpu);
  assert.deepEqual([decoded.width,decoded.height],[result.width,result.height]);
  await bounded(page.evaluate(allow=>gl2LateResize.checkAfterCapture(allow),result.allowDesiredMismatch),5000,"post-capture real context");
  const {cpu:unused,scene:unusedScene,...meta}=result;
  const row={name,...meta,sceneSha256:hash(scene),cpu:describe(cpu,result.width,result.height),
    gpu:{...describe(gpu,result.width,result.height),pngSha256:hash(png)}};
  assert.equal(row.backend,"webgl2");assert.equal(row.fence,"webgl2");assert.equal(row.after,row.before+2);
  for(const k of ["cpu","gpu"]){
    assert.ok(row[k].covered>0&&row[k].covered<row.width*row.height,name+" visible nonblank geometry "+k);
    assert.ok(row[k].center.every((v,i)=>Math.abs(v-[0,0,255,255][i])<=5),name+" analytic blue center "+k+" "+row[k].center);
  }
  console.log("GL2_LATE_RESTORE_FRAME "+JSON.stringify(row));return row;
}
function equalImage(a,b){
  assert.deepEqual([a.width,a.height],[b.width,b.height]);
  for(const k of ["cpu","gpu"])assert.equal(a[k].sha256,b[k].sha256,a.name+" versus "+b.name+" "+k);
}
function unchangedEngine(a,b){
  assert.deepEqual([a.engine,a.frameCount,a.nodes,a.scene],[b.engine,b.frameCount,b.nodes,b.scene]);
}
function guardReady(row,invalid){
  assert.deepEqual(row.invalid,invalid);assert.equal(row.returned,false);assert.ok(typedSizeError(row.rejection));
  assert.deepEqual(row.before,row.after,"ready invalid size must be rejected atomically");
  assert.equal(row.before.sdkState,"ready");assert.equal(row.before.nativeLost,false);assert.equal(row.before.error,null);
  assert.deepEqual(row.before.desired,[65,65]);assert.deepEqual(row.before.canvas,[65,65]);
}
function readyExtent(s,w,h){
  assert.equal(s.backend,"webgl2");assert.equal(s.sdkState,"ready");assert.equal(s.error,null);
  assert.equal(s.nativeLost,false);assert.equal(s.documentHidden,false);
  for(const k of ["desired","canvas","buffer"])assert.deepEqual(s[k],[w,h],k);
}

async function runCase(browser,origin,evidence,which,report){
  const dir=resolve(evidence,which);await mkdir(dir,{recursive:false});
  const row={case:which,frames:[],pageErrors:[],consoleDiagnostics:[],status:"INCOMPLETE",controlsPass:false,barrierObserved:false};
  report.cases.push(row);let page;
  try{
    page=await browser.newPage({viewport:{width:128,height:96},deviceScaleFactor:1});
    page.on("pageerror",e=>row.pageErrors.push(errorInfo(e)));
    page.on("console",m=>{if(["warning","error"].includes(m.type())&&row.consoleDiagnostics.length<64)
      row.consoleDiagnostics.push({type:m.type(),text:m.text().slice(0,2048)});});
    await installStudioGpuFence(page);await page.goto(origin);
    await bounded(page.evaluate(setup,which),60000,"setup "+which);
    const op=async(method)=>{
      row.reached=method;return bounded(page.evaluate(m=>gl2LateResize[m](),method),65000,which+" "+method);
    };
    const frame=async(method,name,w,h)=>{
      const f=await capture(page,dir,name,await op(method));row.frames.push(f);
      assert.deepEqual([f.width,f.height],[w,h]);return f;
    };
    row.initial=await op("initialize");
    const max=row.initial.actualMax,invalid=[max+1,1];assert.ok(Number.isSafeInteger(max)&&max>=97&&max<0xffffffff);
    assert.deepEqual(row.initial.invalid,invalid);assert.match(row.initial.adapter.version,/WebGL 2/);readyExtent(row.initial.initial,65,65);
    const initial=await frame("draw","initial",65,65);
    row.readyGuard=await op("readyGuard");guardReady(row.readyGuard,invalid);
    const ready=await frame("draw","ready-invalid-control",65,65);equalImage(initial,ready);
    row.native=await op("loseAndReturn");
    assert.equal(row.native.events.length,2);assert.deepEqual(row.native.events.map(e=>[e.type,e.isTrusted]),[["webglcontextlost",true],["webglcontextrestored",true]]);
    assert.equal(row.native.events[0].defaultPrevented,true);assert.equal(row.native.lost.nativeLost,true);
    assert.equal(row.native.nativeReturned.nativeLost,false);assert.equal(row.native.nativeReturned.sdkState,"lost");
    unchangedEngine(row.native.before,row.native.lost);unchangedEngine(row.native.before,row.native.nativeReturned);
    row.queue=await op("queueDuringRestore");row.barrierObserved=row.queue.observed===true;
    row.settled=await op("awaitRestore");
    if(!row.barrierObserved){
      // No late queue was attempted. Only a separately successful ordinary
      // restoration and exact fresh-image control may classify this as an
      // unobserved target rather than a generic failed test.
      assert.equal(row.queue.attempted,false);
      assert.equal(row.settled.outcome.returned,true);
      readyExtent(row.settled.after,65,65);
      assert.deepEqual(row.settled.callbacks.map(c=>c.kind),["lost","restored"]);
      const ordinary=await frame("draw","unobserved-target-ordinary-restored",65,65);
      const ref=await frame("freshReference","fresh-reference",65,65);equalImage(ordinary,ref);equalImage(ordinary,initial);
      assert.deepEqual(row.pageErrors,[]);row.diagnostics=await op("snapshot");
      row.status="BARRIER_NOT_OBSERVED";row.controlsPass=true;return;
    }
    const barrier=row.queue.barrier;
    assert.equal(barrier.sdkState,"restoring");assert.equal(barrier.nativeLost,false);
    assert.equal(barrier.nativeEventCount,2);assert.equal(barrier.callbackCount,1);
    unchangedEngine(row.native.nativeReturned,barrier);unchangedEngine(barrier,row.queue.afterQueue);
    unchangedEngine(barrier,row.settled.after);
    assert.equal(row.queue.afterQueue.sdkState,"restoring");
    assert.equal(row.queue.afterQueue.nativeLost,false);
    assert.deepEqual(row.queue.afterQueue.canvas,[65,65]);
    assert.deepEqual(row.queue.afterQueue.buffer,[65,65]);
    assert.equal(row.queue.afterQueue.callbackCount,1);
    if(which==="late-invalid"){
      assert.deepEqual(row.queue.requested,invalid);assert.equal(row.queue.attempted,true);assert.equal(row.queue.returnedSame,true);
      assert.equal(row.queue.rejection,null);assert.equal(row.queue.afterQueue.sdkState,"restoring");assert.deepEqual(row.queue.afterQueue.desired,invalid);
      const after=row.settled.after;
      assert.equal(row.settled.outcome.returned,false);assert.ok(typedSizeError(row.settled.outcome.rejection));
      assert.deepEqual(row.settled.outcome.rejection,row.readyGuard.rejection,"same actual preallocation rejection");
      assert.deepEqual(after.desired,invalid);assert.deepEqual(after.canvas,[65,65]);assert.deepEqual(after.buffer,[65,65]);
      assert.equal(after.nativeLost,false);assert.equal(after.nativeEventCount,2);assert.equal(after.callbackCount,1);
      if(after.sdkState==="ready"&&after.error===null){
        // Call a frame ONLY after safe actual 65x65 canvas/buffer and the exact
        // confirmed typed rejection. This is the old native viewport witness,
        // never an allocation attempt with the invalid desired dimensions.
        const old=await frame("drawWrongDesired","false-ready-old-native-frame",65,65);
        assert.deepEqual(old.desired,invalid);equalImage(old,initial);row.status="LATE_INVALID_FALSE_READY";
      }else if(after.sdkState==="lost"&&typedSizeError(after.error)){
        assert.deepEqual(after.error,row.settled.outcome.rejection);row.status="LATE_INVALID_REJECTED_ATOMICALLY";
      }else throw Error("other late invalid outcome; not specifically observed red or no-harm");
      row.recovery=await op("recoverInvalid");assert.equal(row.recovery.returnedSame,true);
      readyExtent(row.recovery.after,97,65);unchangedEngine(row.recovery.before,row.recovery.after);
      const wantedCallbacks=row.status==="LATE_INVALID_FALSE_READY"?["lost"]:["lost","restored"];
      assert.deepEqual(row.recovery.callbacks.map(c=>c.kind),wantedCallbacks);
      const good=await frame("draw","valid-recovery",97,65);
      const ref=await frame("freshReference","fresh-reference",97,65);equalImage(good,ref);
    }else{
      const w=which==="late-valid"?97:65;
      assert.equal(row.queue.attempted,which==="late-valid");
      assert.deepEqual(row.queue.requested,which==="late-valid"?[97,65]:null);
      if(which==="late-valid"){assert.equal(row.queue.returnedSame,true);assert.equal(row.queue.rejection,null);assert.deepEqual(row.queue.afterQueue.desired,[97,65]);}
      else assert.deepEqual(row.queue.afterQueue.desired,[65,65]);
      assert.equal(row.settled.outcome.returned,true);assert.equal(row.settled.outcome.rejection,null);
      readyExtent(row.settled.after,w,65);assert.deepEqual(row.settled.callbacks.map(c=>c.kind),["lost","restored"]);
      const good=await frame("draw","restored",w,65);
      const ref=await frame("freshReference","fresh-reference",w,65);equalImage(good,ref);
      if(which==="unchanged")equalImage(good,initial);
      row.status=which==="late-valid"?"VALID_LATE_RESTORED":"UNCHANGED_RESTORED";
    }
    assert.deepEqual(row.pageErrors,[]);row.diagnostics=await op("snapshot");
    assert.equal(row.diagnostics.events.length,2);assert.equal(row.diagnostics.diagnostics.dropped,0);
    assert.equal(row.diagnostics.diagnostics.firstError,null);assert.equal(row.diagnostics.diagnostics.firstLoss,null);
    row.controlsPass=true;
  }catch(e){row.error=errorInfo(e);row.status="INCOMPLETE_OR_GATE_FAILURE";
    if(page)row.diagnostics=await bounded(page.evaluate(()=>globalThis.gl2LateResize?.snapshot()),5000,"failure snapshot").catch(()=>null);
  }finally{
    if(page)try{await bounded(page.evaluate(()=>globalThis.gl2LateResize?.cleanup()),5000,"cleanup");}catch(e){row.cleanupError=errorInfo(e);row.controlsPass=false;}
    await writeFile(resolve(dir,"case-report.json"),JSON.stringify(row,null,2)+"\n");
    console.log("GL2_LATE_RESTORE_CASE "+JSON.stringify({case:which,status:row.status,controlsPass:row.controlsPass,barrierObserved:row.barrierObserved,reached:row.reached,error:row.error}));
    await page?.close();
  }
}
async function main(){
  assert.equal(process.env.TRIA_SDK_FEATURE_BACKEND,"webgl2","force native WebGL2 only");
  assert.ok(process.env.TRIA_PACKAGE_DIR,"audited installed package required");
  assert.ok(process.env.TRIA_GL2_LATE_RESTORE_EVIDENCE_DIR,"choose new evidence directory");
  const root=resolve(process.env.TRIA_PACKAGE_DIR),evidence=resolve(process.env.TRIA_GL2_LATE_RESTORE_EVIDENCE_DIR);
  await mkdir(evidence,{recursive:true});assert.deepEqual(await readdir(evidence),[],"new empty evidence directory required");
  const {chromium}=require("playwright"),launch=sdkFeatureLaunchOptions("webgl2",process.platform,process.env);
  assert.equal(launch.profile,"default");assert.equal(launch.mode,"headless");assert.equal(launch.options.headless,true);
  assert.ok(launch.options.args.includes("--use-angle=swiftshader"));
  const report={schema:1,status:"INCOMPLETE",pass:false,cases:[],profile:launch.profile,mode:launch.mode,flags:launch.options.args,
    qualification:"Actual software WebGL2 native loss/restoration scheduling and viewport; no fallback, hardware, synthetic events, or large allocation."};
  const server=createServer(async(req,res)=>{
    const u=new URL(req.url,"http://localhost");
    if(req.method!=="GET")return res.writeHead(405).end();
    if(u.pathname==="/")return res.writeHead(200,{"Content-Type":"text/html","Cache-Control":"no-store"})
      .end('<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas id="gpu" width="65" height="65"></canvas>');
    const file=resolve(root,"."+u.pathname);
    if(!["dist","wasm"].some(d=>file.startsWith(resolve(root,d)+sep)))return res.writeHead(404).end();
    try{res.writeHead(200,{"Content-Type":({".wasm":"application/wasm",".js":"text/javascript"})[extname(file)]||"application/octet-stream","Cache-Control":"no-store"}).end(await readFile(file));}
    catch{res.destroy();}
  });
  await new Promise((r,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",r);});
  let browser;
  try{
    browser=await chromium.launch(launch.options);report.browser=browser.version();
    for(const which of order)await runCase(browser,"http://127.0.0.1:"+server.address().port,evidence,which,report);
    Object.assign(report,classify(report.cases));
  }catch(e){report.status="INCOMPLETE_OR_GATE_FAILURE";report.pass=false;report.exit=1;report.error=errorInfo(e);}
  finally{
    try{await browser?.close();}catch(e){report.status="INCOMPLETE_OR_GATE_FAILURE";report.pass=false;report.exit=1;report.browserCloseError=errorInfo(e);}
    await new Promise(r=>server.close(r));
    await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n");
    console.log(JSON.stringify({status:report.status,pass:report.pass,cases:report.cases.length,error:report.error}));
    process.exitCode=report.exit??1;
  }
}
if(process.argv.includes("--self-test"))syntheticClassifierControls();
else main().catch(e=>{console.error(e);process.exitCode=1;});
