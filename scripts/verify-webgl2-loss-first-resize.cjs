#!/usr/bin/env node
// R32 test-only: real GL2 context loss before native event delivery, then resize.
// No synthetic loss, fallback, external asset, or production mutation.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile, writeFile } = require("node:fs/promises");
const { mkdirSync } = require("node:fs");
const { resolve, extname, sep } = require("node:path");
const { createHash } = require("node:crypto");
const { sdkFeatureLaunchOptions } = require("./browser-launch.cjs");
const { installStudioGpuFence } = require("./studio-gpu-fence.cjs");

const backend = process.env.TRIA_SDK_FEATURE_BACKEND;
const evidence = process.env.TRIA_GL2_FIRST_RESIZE_EVIDENCE_DIR;
const root = resolve(process.env.TRIA_PACKAGE_DIR || resolve(__dirname, "../packages/tria-web"));
assert.equal(backend, "webgl2", "force real WebGL2 only");
assert.ok(evidence, "Set TRIA_GL2_FIRST_RESIZE_EVIDENCE_DIR for all pass/failure evidence");
mkdirSync(evidence, { recursive: true });
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const bounded = async (promise, ms, label) => {
  let timer;
  try {
    return await Promise.race([promise, new Promise((_, reject) => {
      timer = setTimeout(() => reject(Error(label + " timed out")), ms);
    })]);
  } finally { clearTimeout(timer); }
};

async function setup() {
  const { initTria, TriaEngine, GpuRenderer } = await import("/dist/gpu.js");
  const canvas = document.getElementById("gpu");
  const expect = (condition, message) => { if (!condition) throw Error(message); };
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const raf = () => new Promise(resolve => requestAnimationFrame(resolve));
  const wait = async (predicate, label) => {
    const deadline = performance.now() + 30000;
    while (!predicate()) {
      expect(performance.now() < deadline, label + " timed out");
      await sleep(16);
    }
  };
  const deadline = async (promise, label) => {
    let timer;
    try {
      return await Promise.race([promise, new Promise((_, reject) => {
        timer = setTimeout(() => reject(Error(label + " timed out")), 30000);
      })]);
    } finally { clearTimeout(timer); }
  };
  const errorInfo = error => ({ code:error?.code ?? null,
    type:String(error?.name ?? typeof error), message:String(error?.message ?? error).slice(0,2048) });
  const eye = (engine, z) => engine.camera.lookAt({eye:[0,0,z],target:[0,0,0],up:[0,1,0],fovY:1,near:.1,far:10});
  // Existing self-authored R30/R31 degree-three isotropic fixture, not a model download.
  function ply() {
    const fields=["x","y","z","nx","ny","nz","f_dc_0","f_dc_1","f_dc_2",
      ...Array.from({length:45},(_,i)=>"f_rest_"+i),
      "opacity","scale_0","scale_1","scale_2","rot_0","rot_1","rot_2","rot_3"];
    const rest=Array(45).fill(0);rest[1]=.3;rest[11]=.1;
    const values=[0,0,0,0,0,0,0,0,0,...rest,Math.log(9),Math.log(.25),Math.log(.25),Math.log(.25),1,0,0,0];
    expect(fields.length===62 && values.length===62,"PLY fixture shape");
    const header=new TextEncoder().encode(["ply","format binary_little_endian 1.0","element vertex 1",
      ...fields.map(n=>"property float "+n),"end_header",""].join("\n"));
    const bytes=new Uint8Array(header.length+62*4);bytes.set(header);
    const view=new DataView(bytes.buffer);
    values.forEach((v,i)=>view.setFloat32(header.length+i*4,v,true));
    expect(bytes.length===1774,"PLY fixture size");
    return bytes;
  }
  function make(w,h,z) {
    const engine=new TriaEngine(w,h);
    engine.setClearColor([0,0,0,1]);engine.postProcess.set({toneMap:"linear"});eye(engine,z);
    expect(engine.splats.loadPly(ply(),1)===1 && engine.splats.shDegree()===3,"PLY load");
    expect(engine.splats.project()===1,"initial explicit project");
    return engine;
  }
  let engine, reference, gpu, gl, ext;
  const nativeEvents=[], callbacks=[], operations=[], faults=[];
  let currentTrace;
  const diag=()=>globalThis.__triaStudioGpuDiagnostics();
  const frameCount=(e=engine)=>e.telemetry().frame_count;
  function state() {
    return {sdkState:gpu?.state ?? null,error:gpu?.error?errorInfo(gpu.error):null,
      backend:gpu?.backend ?? null,label:gpu?.label ?? null,
      desired:gpu?[gpu.width,gpu.height]:null,canvas:[canvas.width,canvas.height],
      engine:engine?[engine.width,engine.height]:null,
      frameCount:engine?frameCount():null,resident:engine?engine.telemetry().splats:null,
      degree:engine?engine.splats.shDegree():null,
      nativeLost:gl?gl.isContextLost():null,nativeEventCount:nativeEvents.length,
      callbackCount:callbacks.length,callbacks:callbacks.slice(),documentHidden:document.hidden};
  }
  // Passive limited entry-point observation on this canvas/context only. It
  // delegates exactly once and preserves return/throw/receiver. Never acquires
  // a different context or mutates a prototype, never calls a GL method solely
  // to test it while lost. Zero observed calls is NOT proof of no native work.
  function traceScope() {
    const records=[],counts={},hooks={},undo=[];
    let phase="setup",dropped=0,closed=false;
    const record=(event,detail={})=>{
      const key=phase+":"+event;
      counts[key]=(counts[key]??0)+1;
      if(records.length<96)records.push({phase,event,...detail});else dropped++;
    };
    const descriptor=(object,key)=>{
      for(let p=object;p;p=Object.getPrototypeOf(p)){
        const d=Object.getOwnPropertyDescriptor(p,key);
        if(d)return d;
      }
      return undefined;
    };
    const sameDescriptor=(a,b)=>a===b||!!a&&!!b&&
      ["configurable","enumerable","writable","value","get","set"].every(key=>Object.is(a[key],b[key]));
    function install(object,name,tag,makeDescriptor){
      const previous=Object.getOwnPropertyDescriptor(object,name);
      try{
        const original=descriptor(object,name);
        if(!original){hooks[tag]="unavailable";return;}
        const replacement=makeDescriptor(original);
        if(!replacement){hooks[tag]="unavailable";return;}
        Object.defineProperty(object,name,replacement);
        const installed=Object.getOwnPropertyDescriptor(object,name);
        hooks[tag]="installed";
        undo.push(()=>{
          if(!sameDescriptor(Object.getOwnPropertyDescriptor(object,name),installed))
            throw Error("trace descriptor changed during native call: "+tag);
          if(previous)Object.defineProperty(object,name,previous);
          else if(!Reflect.deleteProperty(object,name))throw Error("trace descriptor removal failed: "+tag);
          if(!sameDescriptor(Object.getOwnPropertyDescriptor(object,name),previous))
            throw Error("trace descriptor restore mismatch: "+tag);
        });
      }catch(error){hooks[tag]="unavailable:"+errorInfo(error).message;}
    }
    for(const name of ["width","height"])install(canvas,name,"canvas."+name,original=>{
      if(typeof original.get!=="function"||typeof original.set!=="function")return undefined;
      return {configurable:true,enumerable:original.enumerable,
        get(){return Reflect.apply(original.get,this,[]);},
        set(value){const event="canvas."+name;record(event+":call",{value:Number.isFinite(value)?value:null});
          try{const result=Reflect.apply(original.set,this,[value]);record(event+":returned");return result;}
          catch(error){record(event+":threw",{error:errorInfo(error)});throw error;}}};
    });
    for(const name of ["viewport","bindFramebuffer","createFramebuffer","deleteFramebuffer","getError",
      "getParameter","bindTexture","texImage2D","renderbufferStorage","drawBuffers","clear","flush","finish",
      "createRenderbuffer","deleteRenderbuffer","framebufferTexture2D","framebufferRenderbuffer"])
      install(gl,name,"gl."+name,original=>{
        if(typeof original.value!=="function")return undefined;
        return {configurable:true,enumerable:original.enumerable,writable:true,value:function(...args){
          const event="gl."+name;record(event+":call");
          try{const result=Reflect.apply(original.value,this,args);
            record(event+":returned",name==="getError"?{value:result}:{});return result;}
          catch(error){record(event+":threw",{error:errorInfo(error)});throw error;}
        }};
      });
    return {
      setPhase(value){phase=value;},
      close(){
        if(closed)throw Error("trace closed twice");
        closed=true;const restorationErrors=[];
        for(const fn of undo.reverse())try{fn();}catch(error){restorationErrors.push(errorInfo(error));}
        return {hooks:{...hooks},counts:{...counts},records:records.slice(),dropped,restorationErrors,
          qualification:"Selected instance JS entry points only; no driver-level call claim."};
      }
    };
  }
  function nativeEvent(event) {
    nativeEvents.push({type:event.type,isTrusted:event.isTrusted,cancelable:event.cancelable,
      defaultPrevented:event.defaultPrevented,nativeLost:gl?.isContextLost()??null,
      sdkState:gpu?.state??null,callbackCount:callbacks.length,ms:performance.now()});
    // SDK listener registered before this observer, and owns preventDefault.
    // This recorder must not prevent or synthesize a browser event.
  }
  function checkReady() {
    expect(gpu.backend==="webgl2" && gpu.label.includes("WebGL2") && gpu.fallbackReason===null && gpu.state==="ready","actual ready WebGL2 required");
    expect(!document.hidden && !gl.isContextLost(),"hidden or lost native context");
    expect(gl.getError()===gl.NO_ERROR,"unexpected live GL error");
    const d=diag();
    expect(!d.firstError && !d.firstLoss && d.dropped===0,"unexpected native diagnostic");
  }
  async function draw(e=engine,owner="original") {
    checkReady();
    const before=frameCount(e),stats=gpu.render(e);
    expect(stats && frameCount(e)===before+1,"actual GPU frame did not advance");
    expect(e.width===gpu.width && e.height===gpu.height && canvas.width===e.width && canvas.height===e.height,"physical viewport mismatch");
    const fence=await deadline(globalThis.__triaCaptureFence(canvas,"WebGL2"),"native GL fence");
    expect(fence.kind==="webgl2","wrong fence");
    await deadline((async()=>{await raf();await raf()})(),"compositor RAF");
    checkReady();
    const cpu=e.renderCpu();
    expect(cpu.length===e.width*e.height*4 && frameCount(e)===before+2,"actual CPU frame did not advance");
    return {owner,before,after:frameCount(e),width:e.width,height:e.height,backend:gpu.backend,label:gpu.label,
      fence:fence.kind,stats,resident:e.telemetry().splats,degree:e.splats.shDegree(),cpu:Array.from(cpu)};
  }
  function tracedResize(label,w,h) {
    const before=state(),trace=traceScope();let rejection=null,returnedSame=false;
    trace.setPhase(label);
    try{returnedSame=gpu.resize(w,h)===gpu;}
    catch(error){rejection=errorInfo(error);}
    finally{currentTrace=trace.close();}
    const after=state(),row={name:label,before,after,rejection,returnedSame,trace:currentTrace};
    operations.push(row);
    expect(currentTrace.restorationErrors.length===0,"native observation cleanup failed");
    return row;
  }
  function sameDims(a,b){return a?.length===b.length&&a.every((x,i)=>x===b[i]);}
  // This entire function is synchronous in a single page.evaluate task.
  // No timer, await, rendering, explicit event dispatch, or GL error drain
  // is inserted between loseContext(), the actual barrier, and resize().
  function lossFirstResize() {
    checkReady();
    const entry={name:"loss-first-resize",before:state(),barrier:null,attempted:false};
    operations.push(entry);
    expect(entry.before.sdkState==="ready" && entry.before.nativeLost===false &&
      entry.before.nativeEventCount===0 && entry.before.callbackCount===0,"initial loss precondition");
    const trace=traceScope();
    try{
      trace.setPhase("native-lose");
      ext.loseContext(); // Genuine native WEBGL_lose_context extension.
      const barrier=state();
      entry.barrier={...barrier,observed:barrier.nativeLost===true && barrier.sdkState==="ready" &&
        barrier.nativeEventCount===0 && barrier.callbackCount===0};
      if(entry.barrier.observed){
        trace.setPhase("first-resize");
        entry.attempted=true;
        try{entry.returnedSame=gpu.resize(97,65)===gpu;entry.rejection=null;}
        catch(error){entry.rejection=errorInfo(error);}
        entry.after=state();
      }else{
        entry.classification="BARRIER_NOT_OBSERVED";
        entry.after=state();
      }
    }finally{entry.trace=trace.close();}
    expect(entry.trace.restorationErrors.length===0,"loss observation cleanup failed");
    if(entry.attempted){
      // Immediate ready/lost is recorded, not a universal failure by itself.
      // The user-facing contract is a valid no-throw retained request, no
      // silent fallback or engine/frame mutation, followed by actual recovery.
      if(entry.rejection)faults.push({phase:"first-resize",reason:"changed valid resize threw",detail:entry.rejection});
      if(!entry.returnedSame&&!entry.rejection)faults.push({phase:"first-resize",reason:"resize did not return renderer"});
      if(!sameDims(entry.after.desired,[97,65]))faults.push({phase:"first-resize",reason:"latest desired size not retained",detail:entry.after});
      if(!sameDims(entry.after.engine,entry.before.engine)||entry.after.frameCount!==entry.before.frameCount)
        faults.push({phase:"first-resize",reason:"engine mutated before draw",detail:entry.after});
      if(entry.after.backend!=="webgl2")faults.push({phase:"first-resize",reason:"backend changed"});
    }
    return entry;
  }
  globalThis.gl2FirstResize={
    async initialize(){
      await initTria();
      engine=make(65,65,3);
      gpu=await GpuRenderer.create(canvas,{backend:"webgl2",samples:1,autoRestore:false,
        onLost:error=>callbacks.push("lost:"+error.code),onRestored:()=>callbacks.push("restored")});
      gl=canvas.getContext("webgl2");
      ext=gl?.getExtension("WEBGL_lose_context");
      expect(gl && ext,"actual WEBGL_lose_context unavailable");
      canvas.addEventListener("webglcontextlost",nativeEvent);
      canvas.addEventListener("webglcontextrestored",nativeEvent);
      return draw();
    },
    async ordinaryResize(){
      const noop=tracedResize("ordinary-noop",65,65);
      expect(!noop.rejection && noop.returnedSame && sameDims(noop.after.canvas,[65,65]) &&
        noop.after.frameCount===noop.before.frameCount,"ordinary no-op control failed");
      eye(engine,-3);
      const resized=tracedResize("ordinary-resize",97,65);
      expect(!resized.rejection && resized.returnedSame && sameDims(resized.after.desired,[97,65]) &&
        sameDims(resized.after.canvas,[97,65]) && sameDims(resized.after.engine,[65,65]) &&
        resized.after.frameCount===resized.before.frameCount,"ordinary changed valid resize control failed");
      return draw();
    },
    async prelossReturn(){
      gpu.resize(65,65);eye(engine,3);return draw();
    },
    lossFirstResize, // Host must invoke with separate single-task page.evaluate.
    async awaitLost(){
      const loss=operations.find(x=>x.name==="loss-first-resize");
      await wait(()=>nativeEvents.some(x=>x.type==="webglcontextlost") && gl.isContextLost() && gpu.state==="lost","actual native lost event and SDK lost");
      const event=nativeEvents[0];
      expect(event.type==="webglcontextlost" && event.isTrusted && event.cancelable && event.defaultPrevented &&
        nativeEvents.length===1 && callbacks.join(",")==="lost:device_lost","actual canceled native loss event/callback");
      const actualError=gl.getError(); // Intentional lost context only; never clear post-restore errors.
      expect(actualError===gl.CONTEXT_LOST_WEBGL||actualError===gl.NO_ERROR,"unexpected GL error on intentional loss: "+actualError);
      const before=state();let lostRender=null,prematureRestore=null;
      try{gpu.render(engine);}catch(error){lostRender=errorInfo(error);}
      try{await gpu.restore();}catch(error){prematureRestore=errorInfo(error);}
      expect(lostRender?.code==="device_lost" && prematureRestore?.code==="device_lost","lost render/premature restore not typed");
      expect(frameCount()===before.frameCount && sameDims([engine.width,engine.height],before.engine),"lost call mutated engine");
      // If barrier was unavailable, or harmful first operation lost the size,
      // explicit after-event resize is a separate recovery control, never a
      // way to erase the first-op verdict.
      let afterEventResize=false;
      if(!loss.attempted||!sameDims([gpu.width,gpu.height],[97,65])){
        afterEventResize=true;
        const ret=gpu.resize(97,65);
        expect(ret===gpu && sameDims([gpu.width,gpu.height],[97,65]),"after-event desired size control failed");
      }
      // Camera-only movement, without explicit project or viewport draw.
      eye(engine,-3);
      const lostFrameBefore=frameCount(),cpu=engine.renderCpu();
      expect(frameCount()===lostFrameBefore+1 && engine.width===65 && engine.height===65 &&
        engine.telemetry().splats===1 && engine.splats.shDegree()===3,"lost CPU retained projection");
      const result={name:"await-lost",actualError,lostRender,prematureRestore,afterEventResize,
        before,after:state(),cpu:Array.from(cpu),width:engine.width,height:engine.height};
      const {cpu:unused,...summary}=result;operations.push(summary);
      return result;
    },
    async restoreAndDraw(){
      await sleep(125); // Prior verified native restoration delay; only after actual canceled event.
      ext.restoreContext();
      await wait(()=>!gl.isContextLost() && nativeEvents.some(x=>x.type==="webglcontextrestored"),"actual native restored event");
      expect(nativeEvents.length===2 && nativeEvents[1].type==="webglcontextrestored" &&
        nativeEvents[1].isTrusted && gpu.state==="lost","actual native restore/manual SDK boundary");
      await deadline(gpu.restore(),"manual SDK restore");
      expect(callbacks.join(",")==="lost:device_lost,restored" && gpu.backend==="webgl2" &&
        gpu.state==="ready" && sameDims([gpu.width,gpu.height],[97,65]),"manual restore did not retain requested backend/extent");
      return draw();
    },
    async freshReference(){
      const before=frameCount();
      reference=make(97,65,-3);
      const result=await draw(reference,"fresh-reference");
      expect(frameCount()===before,"independent reference changed original engine");
      return result;
    },
    async returned(){
      gpu.resize(65,65);eye(engine,3);return draw();
    },
    checkReady,
    snapshot:()=>({state:state(),nativeEvents:nativeEvents.slice(),callbacks:callbacks.slice(),
      operations:operations.slice(),faults:faults.slice(),diagnostic:diag()}),
    cleanup(){
      reference?.dispose();gpu?.free();engine?.dispose();
      canvas.removeEventListener("webglcontextlost",nativeEvent);
      canvas.removeEventListener("webglcontextrestored",nativeEvent);
    }
  };
}

function describe(bytes,w,h){
  assert.equal(bytes.length,w*h*4);
  let nonBlank=0;for(let i=0;i<bytes.length;i+=4)if(bytes[i]||bytes[i+1]||bytes[i+2]||bytes[i+3]!==255)nonBlank++;
  const p=4*(Math.floor(h/2)*w+Math.floor(w/2));
  return {sha256:hash(bytes),nonBlank,center:[...bytes.subarray(p,p+4)]};
}
async function capture(page,name,result){
  const cpu=Buffer.from(result.cpu);
  await writeFile(resolve(evidence,name+"-cpu.rgba"),cpu);
  const png=await page.locator("#gpu").screenshot({path:resolve(evidence,name+".png")});
  const decoded=await bounded(page.evaluate(async b64=>{
    const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");
    ctx.drawImage(image,0,0);image.close();
    return {width:ctx.canvas.width,height:ctx.canvas.height,rgba:Array.from(ctx.getImageData(0,0,ctx.canvas.width,ctx.canvas.height).data)};
  },png.toString("base64")),30000,"actual PNG decode");
  const rgba=Buffer.from(decoded.rgba);await writeFile(resolve(evidence,name+"-gpu.rgba"),rgba);
  assert.equal(decoded.width,result.width);assert.equal(decoded.height,result.height);
  await bounded(page.evaluate(()=>gl2FirstResize.checkReady()),3000,"post-capture native live boundary");
  const {cpu:unused,...metadata}=result;
  const row={name,...metadata,cpu:describe(cpu,result.width,result.height),gpu:{...describe(rgba,result.width,result.height),pngSha256:hash(png)}};
  assert.equal(row.backend,"webgl2");assert.equal(row.fence,"webgl2");assert.equal(row.after,row.before+2);
  assert.equal(row.resident,1);assert.equal(row.degree,3);
  console.log("GL2_FIRST_RESIZE_FRAME "+JSON.stringify(row));return row;
}
function center(row,red){
  for(const kind of ["cpu","gpu"]){
    assert.ok(row[kind].nonBlank>0,row.name+" absent "+kind);
    assert.ok(row[kind].center.every((v,i)=>Math.abs(v-[red,179,179,255][i])<=5),row.name+" analytic "+kind+" "+row[kind].center);
  }
}
function same(a,b){
  assert.equal(a.width,b.width);assert.equal(a.height,b.height);
  for(const k of ["cpu","gpu"])assert.equal(a[k].sha256,b[k].sha256,a.name+" vs "+b.name+" "+k+" mismatch");
}
async function main(){
  const launch=sdkFeatureLaunchOptions("webgl2",process.platform,process.env);
  assert.equal(launch.profile,"default");assert.equal(launch.mode,"headless");assert.equal(launch.options.headless,true);
  assert.ok(launch.options.args.includes("--use-angle=swiftshader"));
  const report={schema:1,backend:"webgl2",profile:launch.profile,mode:launch.mode,headless:launch.options.headless,
    flags:launch.options.args,frames:[],pageErrors:[],consoleDiagnostics:[],status:"INCOMPLETE"};
  const server=createServer(async(req,res)=>{
    const url=new URL(req.url,"http://localhost");
    if(url.pathname==="/")return res.writeHead(200,{"Content-Type":"text/html"})
      .end('<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas id="gpu" width="65" height="65"></canvas>');
    const file=resolve(root,"."+url.pathname);
    if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
    try{res.writeHead(200,{"Content-Type":({".wasm":"application/wasm",".js":"text/javascript"})[extname(file)]||"application/octet-stream"}).end(await readFile(file));}
    catch{res.destroy();}
  });
  await new Promise((r,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",r);});
  let browser,page;
  try{
    browser=await chromium.launch(launch.options);report.browser=browser.version();
    page=await browser.newPage({viewport:{width:128,height:96},deviceScaleFactor:1});
    page.on("pageerror",e=>report.pageErrors.push(String(e.message).slice(0,2048)));
    page.on("console",m=>{
      if(["warning","error"].includes(m.type())&&report.consoleDiagnostics.length<64)
        report.consoleDiagnostics.push({type:m.type(),text:m.text().slice(0,2048)});
    });
    await installStudioGpuFence(page);
    await page.goto("http://127.0.0.1:"+server.address().port);
    await bounded(page.evaluate(setup),60000,"setup");
    const op=async(method)=>{
      report.reached=method;
      return bounded(page.evaluate(m=>gl2FirstResize[m](),method),65000,method);
    };
    const frame=async(method,name,width,height,red,before,after)=>{
      const row=await capture(page,name,await op(method));report.frames.push(row);
      assert.deepEqual([row.width,row.height,row.before,row.after],[width,height,before,after]);center(row,red);return row;
    };
    const init=await frame("initialize","initial",65,65,137,0,2);
    const ordinary=await frame("ordinaryResize","ordinary-resized",97,65,211,2,4);
    assert.notEqual(ordinary.gpu.sha256,init.gpu.sha256,"ordinary changed frame unexpectedly stale");
    const preloss=await frame("prelossReturn","preloss-return",65,65,137,4,6);same(preloss,init);
    // This call returns a synchronous loss/barrier/resize record from one page task.
    report.firstOperation=await op("lossFirstResize");
    await writeFile(resolve(evidence,"first-operation.json"),JSON.stringify(report.firstOperation,null,2)+"\n");
    const lost=await op("awaitLost");
    const raw=Buffer.from(lost.cpu);await writeFile(resolve(evidence,"lost-cpu.rgba"),raw);
    const {cpu:unused,...lostMeta}=lost;
    report.lost={...lostMeta,cpu:describe(raw,lost.width,lost.height)};
    assert.equal(report.lost.cpu.sha256,init.cpu.sha256,"lost camera-only CPU projection changed");
    const restored=await frame("restoreAndDraw","restored",97,65,211,7,9);
    same(restored,ordinary);
    const ref=await frame("freshReference","fresh-reference",97,65,211,0,2);same(restored,ref);
    const returned=await frame("returned","returned",65,65,137,9,11);same(returned,init);
    assert.deepEqual(report.pageErrors,[]);
    report.diagnostics=await bounded(page.evaluate(()=>gl2FirstResize.snapshot()),3000,"final snapshot");
    await bounded(page.evaluate(()=>gl2FirstResize.cleanup()),5000,"cleanup");
    const faults=report.diagnostics.faults;
    if(faults.length){report.status="OBSERVED_FIRST_OPERATION_FAILURE";report.pass=false;process.exitCode=1;}
    else if(!report.firstOperation.barrier.observed){
      report.status="BARRIER_NOT_OBSERVED_CONTROL_PASS";report.pass=false;process.exitCode=2;
    }else{report.status="OBSERVED_NO_HARM";report.pass=true;}
  }catch(error){
    report.pass=false;report.error=String(error?.message??error);
    // A generic setup/interrupted native event or failed verification must not
    // be represented as a proven first-operation bug.
    report.status="INCOMPLETE_OR_GATE_FAILURE";process.exitCode=1;
    if(page)report.diagnostics=await bounded(page.evaluate(()=>globalThis.gl2FirstResize?.snapshot()),3000,"failure snapshot").catch(()=>null);
  }finally{
    await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n");
    console.log(JSON.stringify(report));await browser?.close();await new Promise(r=>server.close(r));
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
