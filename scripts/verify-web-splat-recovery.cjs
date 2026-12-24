#!/usr/bin/env node
// R31 test-only: real device/context loss, projection lifetime, and transferred PLY bytes.
// No external assets, fallback, or synthetic loss event.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile, writeFile } = require("node:fs/promises");
const { mkdirSync } = require("node:fs");
const { resolve, extname, sep } = require("node:path");
const { createHash } = require("node:crypto");
const { sdkFeatureLaunchOptions } = require("./browser-launch.cjs");
const { installStudioGpuFence } = require("./studio-gpu-fence.cjs");

const root = resolve(process.env.TRIA_PACKAGE_DIR || resolve(__dirname, "../packages/tria-web"));
const evidence = process.env.TRIA_SPLAT_RECOVERY_EVIDENCE_DIR;
const backend = process.env.TRIA_SDK_FEATURE_BACKEND;
assert.ok(backend === "webgpu" || backend === "webgl2", "Select exactly one forced TRIA_SDK_FEATURE_BACKEND");
assert.ok(evidence, "Set TRIA_SPLAT_RECOVERY_EVIDENCE_DIR to retain raw pass/failure evidence");
mkdirSync(evidence, { recursive: true });
const hash = b => createHash("sha256").update(b).digest("hex");
const bounded = async (promise, ms, label) => {
  let timer;
  try { return await Promise.race([promise, new Promise((_, reject) => {
    timer = setTimeout(() => reject(Error(label + " timed out")), ms);
  })]); } finally { clearTimeout(timer); }
};

async function setup({ backend }) {
  const { initTria, TriaEngine, GpuRenderer } = await import("/dist/gpu.js");
  const canvas = document.querySelector("canvas");
  const expectedLabel = backend === "webgpu" ? "WebGPU" : "WebGL2";
  const require = (x, message) => { if (!x) throw Error(message); };
  const pause = ms => new Promise(r => setTimeout(r, ms));
  const raf = () => new Promise(r => requestAnimationFrame(r));
  const wait = async (predicate, label) => {
    const deadline = performance.now() + 30000;
    while (!predicate()) {
      require(performance.now() < deadline, label + " timed out");
      await pause(16);
    }
  };
  const deadline = async (promise, label) => {
    let timer;
    try { return await Promise.race([promise, new Promise((_, reject) => {
      timer = setTimeout(() => reject(Error(label + " timed out")), 30000);
    })]); } finally { clearTimeout(timer); }
  };
  const make = (w = 65, h = 65) => {
    const e = new TriaEngine(w, h);
    e.setClearColor([0, 0, 0, 1]);
    e.postProcess.set({ toneMap: "linear" });
    return e;
  };
  const eye = (e, z) => e.camera.lookAt({ eye: [0, 0, z], target: [0, 0, 0],
    up: [0, 1, 0], fovY: 1, near: .1, far: 10 });
  // The same self-authored isotropic SH fixture used by the actual R30
  // browser witness. Degree 1 uses the z lobe, degree 3 the axial index 11.
  function ply(degree) {
    const n = (degree + 1) ** 2 - 1;
    const fields = ["x","y","z","nx","ny","nz","f_dc_0","f_dc_1","f_dc_2",
      ...Array.from({length:3*n},(_,i)=>"f_rest_"+i),
      "opacity","scale_0","scale_1","scale_2","rot_0","rot_1","rot_2","rot_3"];
    const rest = Array(3*n).fill(0);
    if (degree === 1 || degree === 3) rest[1] = .3;
    if (degree === 3) rest[11] = .1;
    const values = [0,0,0,0,0,0,0,0,0,...rest,Math.log(9),Math.log(.25),Math.log(.25),Math.log(.25),1,0,0,0];
    require(values.length === fields.length, "fixture shape");
    const header = new TextEncoder().encode(["ply","format binary_little_endian 1.0","element vertex 1",
      ...fields.map(n=>"property float "+n),"end_header",""].join("\n"));
    const bytes = new Uint8Array(header.length + values.length*4);
    bytes.set(header);
    const view = new DataView(bytes.buffer);
    values.forEach((v,i)=>view.setFloat32(header.length+i*4,v,true));
    return bytes;
  }
  const diagnostic = () => globalThis.__triaStudioGpuDiagnostics();
  // Only needed if the browser has no configuration getter; delegate to the
  // existing passive fence/diagnostic wrapper, preserve the native descriptor.
  // The context is not acquired before GpuRenderer.create.
  const observed = new WeakMap();
  let configureDescriptor, configureWrapper;
  if (backend === "webgpu" && typeof GPUCanvasContext.prototype.getConfiguration !== "function") {
    const proto = GPUCanvasContext.prototype;
    configureDescriptor = Object.getOwnPropertyDescriptor(proto,"configure");
    require(typeof configureDescriptor?.value === "function", "cannot observe configured device");
    const native = configureDescriptor.value;
    configureWrapper = function(config) {
      const result = Reflect.apply(native,this,arguments);
      observed.set(this,config.device);
      return result;
    };
    Object.defineProperty(proto,"configure",{...configureDescriptor,value:configureWrapper});
  }
  function configuredDevice() {
    const context = canvas.getContext("webgpu");
    const device = context?.getConfiguration?.()?.device ?? observed.get(context);
    require(device && typeof device.queue?.onSubmittedWorkDone === "function", "no actual configured WebGPU device");
    return device;
  }
  const contextEvents = [];
  const onContextLost = () => contextEvents.push("native-lost");
  const onContextRestored = () => contextEvents.push("native-restored");
  const callbacks = [], operations = [];
  let e, fresh, gpu, oldDevice, oldId, gl, ext, detachedView, transport;
  let intentionalLoss = false;
  const err = error => ({ code: error?.code ?? null, message: String(error?.message ?? error) });
  function frameCount(engine=e) { return engine.telemetry().frame_count; }
  function snapshot() {
    return { backend: gpu?.backend, label: gpu?.label, state: gpu?.state,
      error: gpu?.error ? err(gpu.error) : null, requestedSize: gpu ? [gpu.width,gpu.height] : null,
      canvasSize: [canvas.width,canvas.height], engineSize: e ? [e.width,e.height] : null,
      telemetry: e?.telemetry(), degree: e?.splats.shDegree(), callbacks: [...callbacks],
      contextEvents: [...contextEvents], transport, diagnostic: diagnostic() };
  }
  async function operation(name, fn) {
    const entry = {name,before:snapshot()};
    operations.push(entry);
    try { const result = await fn(); entry.after=snapshot(); return result; }
    catch (error) { entry.error=err(error); entry.after=snapshot(); throw error; }
  }
  // A known destroyed device is the one intentional loss; do not globally
  // disable loss/error checks as the non-loss R30 witness must stay strict.
  function checkLive() {
    require(gpu.backend===backend && gpu.label.includes(expectedLabel) && gpu.state==="ready",
      "backend changed or not ready: "+gpu.backend+"/"+gpu.label+"/"+gpu.state);
    require(gpu.fallbackReason===null && !document.hidden, "fallback or hidden document");
    const d=diagnostic();
    require(!d.firstError && d.dropped===0,"unexpected native error or dropped diagnostic "+JSON.stringify(d));
    const losses=d.events.filter(x=>x.kind==="device-lost");
    if (backend==="webgpu" && intentionalLoss) {
      require(losses.length===1 && losses[0].reason==="destroyed" && losses[0].device===oldId,
        "unexpected device loss "+JSON.stringify(losses));
      require(configuredDevice()!==oldDevice && d.deviceCount===2,"new live configured device not proved");
    } else {
      require(losses.length===0 && !d.firstLoss,"premature/unexpected device loss");
    }
    if(backend==="webgl2") require(gl && !gl.isContextLost() && gl.getError()===gl.NO_ERROR,"WebGL2 not live/clean");
  }
  async function draw(engine=e, owner="original") {
    checkLive();
    const before=frameCount(engine);
    const stats=gpu.render(engine);
    require(stats && frameCount(engine)===before+1,"actual GPU frame not advanced");
    require(engine.width===gpu.width && engine.height===gpu.height,"engine not synchronized with canvas viewport");
    require(canvas.width===engine.width && canvas.height===engine.height,"actual physical extent mismatch");
    const fence=await deadline(globalThis.__triaCaptureFence(canvas,expectedLabel),"native fence");
    require(fence.kind===backend,"wrong native fence "+JSON.stringify(fence));
    await deadline((async()=>{await raf();await raf()})(),"compositor RAF");
    checkLive();
    const cpu=engine.renderCpu();
    require(cpu.length===engine.width*engine.height*4 && frameCount(engine)===before+2,"actual CPU frame not advanced");
    return {owner,stats,fence:fence.kind,backend:gpu.backend,label:gpu.label,
      width:engine.width,height:engine.height,before,after:frameCount(engine),
      resident:engine.telemetry().splats,degree:engine.splats.shDegree(),cpu:Array.from(cpu)};
  }
  async function realTransferLoad() {
    const bytes=ply(3), buffer=new ArrayBuffer(bytes.length+12);
    new Uint8Array(buffer).fill(0xa5);
    const send=new Uint8Array(buffer,5,bytes.length);
    send.set(bytes);
    bytes.fill(0);
    const channel=new MessageChannel();
    try {
      const incoming=new Promise(resolve=>{channel.port2.onmessage=event=>resolve(event.data)});
      channel.port1.postMessage(send,[buffer]);
      require(buffer.byteLength===0 && send.byteLength===0,"sender transfer did not detach");
      const received=await deadline(incoming,"incoming PLY transfer");
      require(received instanceof Uint8Array && received.byteOffset===5 && received.byteLength===bytes.length,
        "received view lost offset/length");
      require(e.splats.loadPly(received,1)===1 && e.splats.shDegree()===3,"transferred PLY failed to load");
      const receivedBuffer=received.buffer;
      const returned=new Promise(resolve=>{channel.port1.onmessage=event=>resolve(event.data)});
      channel.port2.postMessage(received,[receivedBuffer]);
      require(receivedBuffer.byteLength===0 && received.byteLength===0,"post-load transfer did not detach");
      const returnedView=await deadline(returned,"return transfer");
      require(returnedView instanceof Uint8Array && returnedView.byteOffset===5 && returnedView.byteLength===bytes.length,
        "return view lost offset/length");
      // Invalidate the returned storage too; no application-held usable bytes
      // can be relied on to reconstruct the already parsed native cloud.
      new Uint8Array(returnedView.buffer).fill(0);
      detachedView=received;
      transport={sourceBytes:bytes.length,offset:5,paddedBytes:bytes.length+12,
        senderDetached:true,receiverDetached:true,returnedStorageCleared:true};
    } finally { channel.port1.close();channel.port2.close(); }
  }
  function rejectedLoad(bytes) {
    const before=e.telemetry().splats, degree=e.splats.shDegree();
    let rejection;
    try { e.splats.loadPly(bytes,1); } catch(error) { rejection=err(error); }
    require(rejection && e.telemetry().splats===before && e.splats.shDegree()===degree,"invalid load changed resident cloud");
    return rejection;
  }
  function lostRender() {
    const before=frameCount(), dimensions=[e.width,e.height];
    let rejection;
    try { gpu.render(e); } catch(error) { rejection=err(error); }
    require(rejection?.code==="device_lost","manual lost render did not throw device_lost: "+JSON.stringify(rejection));
    require(frameCount()===before && [e.width,e.height].join()===dimensions.join(),"lost render changed engine");
    return rejection;
  }
  let blankScene;
  async function initialize() {
    await initTria();
    e=make();eye(e,3);blankScene=e.exportSceneJson();
    if (backend==="webgl2") {
      canvas.addEventListener("webglcontextlost",onContextLost);
      canvas.addEventListener("webglcontextrestored",onContextRestored);
    }
    gpu=await GpuRenderer.create(canvas,{backend,samples:1,autoRestore:false,
      onLost:error=>callbacks.push("lost:"+error.code),onRestored:()=>callbacks.push("restored")});
    require(gpu.backend===backend && gpu.fallbackReason===null,"wrong forced backend");
    if(backend==="webgpu") {
      oldDevice=configuredDevice();
      oldId=diagnostic().events.filter(x=>x.kind==="configured").at(-1)?.device;
      require(Number.isInteger(oldId),"initial configured device identity absent");
      await realTransferLoad();
    } else {
      gl=canvas.getContext("webgl2");
      ext=gl?.getExtension("WEBGL_lose_context");
      require(ext,"real WEBGL_lose_context unavailable");
      require(e.splats.loadPly(ply(3),1)===1 && e.splats.shDegree()===3,"initial PLY load failed");
    }
    require(e.splats.project()===1,"initial projection");
    return draw();
  }

  globalThis.recovery={
    initialize:()=>operation("initial",initialize),
    snapshot:()=>({state:snapshot(),operations}),
    checkLive,
    async webgpuLoseResize() { return operation("webgpu-native-loss-first-resize",async()=>{
      require(backend==="webgpu","wrong operation backend");
      const before=frameCount(), oldSize=[e.width,e.height], beforeTrace=diagnostic().eventCount;
      intentionalLoss=true;oldDevice.destroy();
      const loss=await deadline(oldDevice.lost,"actual WebGPU device.lost");
      require(loss.reason==="destroyed","wrong native loss reason "+loss.reason);
      await wait(()=>diagnostic().firstLoss?.device===oldId,"actual diagnostics observed destroyed device");
      await raf();await raf();
      // Deliberately do NOT call render before resize. This is the candidate
      // validation/recovery path. Preserve the actual result even if red.
      const beforeResize=diagnostic(), sdkStateBeforeResize=gpu.state;
      let resizeError=null;
      try { gpu.resize(97,65); } catch(error) { resizeError=err(error); }
      const result={lossReason:loss.reason,beforeTrace,sdkStateBeforeResize,
        configureCallsBeforeResize:beforeResize.callCounts?.["canvas-configure-call"]??0,
        resizeError,resizeState:gpu.state,resizeErrorState:gpu.error?err(gpu.error):null,
        desired:[gpu.width,gpu.height],configureCallsAfterResize:diagnostic().callCounts?.["canvas-configure-call"]??0};
      operations.at(-1).nativeResult=result;
      require(!resizeError,"first-op resize threw "+JSON.stringify(result));
      require(gpu.state==="lost" && gpu.error?.code==="device_lost" && [gpu.width,gpu.height].join()==="97,65"
        && callbacks.join(",")==="lost:device_lost","first-op resize did not retain typed loss/latest size "+JSON.stringify(result));
      require(frameCount()===before && [e.width,e.height].join()===oldSize.join(),"first-op resize mutated live engine");
      result.lostRender=lostRender();
      result.detachedRejection=rejectedLoad(detachedView);
      result.malformedRejection=rejectedLoad(ply(3).subarray(0,-1));
      // Camera-only movement must not implicitly change the already projected
      // 65x65 batch. Compare actual CPU bytes externally to initial CPU frame.
      eye(e,-3);
      const cpuBefore=frameCount(), cpu=e.renderCpu();
      require(frameCount()===cpuBefore+1 && e.splats.shDegree()===3 && e.telemetry().splats===1,"retained cloud lost");
      return { ...result, cpu:Array.from(cpu), width:e.width,height:e.height };
    })},
    async webgpuRestoreSuspended() { return operation("webgpu-restore-suspended",async()=>{
      const before=frameCount(), oldSize=[e.width,e.height];
      gpu.resize(0,0);
      await deadline(gpu.restore(),"manual suspended restore");
      require(gpu.state==="ready" && gpu.backend===backend && callbacks.join(",")==="lost:device_lost,restored",
        "bad suspended restore state");
      require(gpu.width===0 && gpu.height===0 && gpu.render(e)===null,"zero-size restore not paused");
      require(frameCount()===before && [e.width,e.height].join()===oldSize.join(),"paused render mutated engine");
      return {callbacks:[...callbacks],desired:[gpu.width,gpu.height],engineSize:[e.width,e.height]};
    })},
    async webgpuSameSize() { return operation("webgpu-same-size-restored",async()=>{
      // Same engine viewport, camera already moved without project. The old
      // projected SH image must persist even though the GPU device is new.
      gpu.resize(65,65);
      require(configuredDevice()!==oldDevice,"destroyed device reused");
      return draw();
    })},
    async webgpuChangedSize() { return operation("webgpu-resize-reprojects",async()=>{
      gpu.resize(97,65);
      require(e.width===65 && e.height===65,"renderer resize prematurely changed engine");
      return draw();
    })},
    async webgpuFreshReference() { return operation("webgpu-fresh-reference",async()=>{
      const originalFrames=frameCount();
      // Independent reference may author new fixture bytes; the original
      // restored engine has never reloaded them since transport.
      fresh=make(97,65);eye(fresh,-3);
      require(fresh.splats.loadPly(ply(3),1)===1 && fresh.splats.project()===1,"fresh reference projection");
      const result=await draw(fresh,"fresh-reference");
      require(frameCount()===originalFrames,"reference changed original engine");
      return result;
    })},
    async webgpuReturn() { return operation("webgpu-return-original",async()=>{
      eye(e,3);gpu.resize(65,65);
      return draw();
    })},
    async webgl2LoseReplace() { return operation("webgl2-native-loss-replace",async()=>{
      require(backend==="webgl2","wrong operation backend");
      const before=frameCount();
      ext.loseContext();
      await wait(()=>gpu.state==="lost" && gl.isContextLost() && contextEvents.includes("native-lost"),"actual GL context loss");
      require(callbacks.join(",")==="lost:device_lost","wrong GL loss callback");
      // Acknowledge only the actual deliberately lost context's specified
      // error status while it is still lost; never drain errors after restore.
      const nativeLostError=gl.getError();
      require(nativeLostError===gl.CONTEXT_LOST_WEBGL || nativeLostError===gl.NO_ERROR,
        "unexpected error on intentionally lost GL context "+nativeLostError);
      lostRender();
      let premature;
      try { await gpu.restore(); } catch(error) { premature=err(error); }
      require(premature?.code==="device_lost","restore before actual context returned");
      require(e.splats.loadPly(ply(1),1)===1 && e.splats.shDegree()===1 && e.telemetry().splats===1,
        "valid load while lost did not replace cloud");
      const malformed=rejectedLoad(ply(3).subarray(0,-1));
      require(frameCount()===before,"loss/replacement unexpectedly drew");
      gpu.resize(97,65);
      const cpuBefore=frameCount(),cpu=e.renderCpu();
      require(frameCount()===cpuBefore+1,"CPU blank replacement frame not advanced");
      return {nativeLostError,premature,malformed,cpu:Array.from(cpu),width:e.width,height:e.height};
    })},
    async webgl2RestoreBlank() { return operation("webgl2-restore-resize-blank",async()=>{
      await pause(125);
      ext.restoreContext();
      await wait(()=>!gl.isContextLost() && contextEvents.includes("native-restored"),"actual GL context restored event");
      require(gpu.state==="lost","manual GL renderer restored without instruction");
      await deadline(gpu.restore(),"manual GL renderer restore");
      require(callbacks.join(",")==="lost:device_lost,restored" &&
        contextEvents.join(",")==="native-lost,native-restored","wrong GL callback or native event order");
      return draw();
    })},
    async webgl2Project() { return operation("webgl2-explicit-project",async()=>{
      eye(e,3);require(e.splats.project()===1,"explicit replacement projection failed");
      return draw();
    })},
    async webgl2ImportRetire() { return operation("webgl2-import-retire",async()=>{
      e.importSceneJson(blankScene);
      require(e.splats.shDegree()===0 && e.telemetry().splats===0 && e.splats.project()===0,
        "scene import revived retired splat cloud");
      return draw();
    })},
    cleanup(){
      fresh?.dispose();gpu?.free();e?.dispose();
      canvas.removeEventListener("webglcontextlost",onContextLost);
      canvas.removeEventListener("webglcontextrestored",onContextRestored);
      if(configureDescriptor) {
        const proto=GPUCanvasContext.prototype;
        require(Object.getOwnPropertyDescriptor(proto,"configure").value===configureWrapper,"unexpected observer replacement");
        Object.defineProperty(proto,"configure",configureDescriptor);
      }
    }
  };
}

async function capture(page, name, result) {
  const cpu=Buffer.from(result.cpu);
  // Preserve CPU and raw PNG before later size/content assertions can fail.
  await writeFile(resolve(evidence,backend+"-"+name+"-cpu.rgba"),cpu);
  const file=resolve(evidence,backend+"-"+name+".png");
  const png=await page.locator("canvas").screenshot({path:file});
  const decoded=await bounded(page.evaluate(async b64=>{
    const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");
    ctx.drawImage(image,0,0);image.close();
    const {width,height}=ctx.canvas;
    return {width,height,rgba:Array.from(ctx.getImageData(0,0,width,height).data)};
  },png.toString("base64")),30000,"PNG decoding");
  const rgba=Buffer.from(decoded.rgba);
  await writeFile(resolve(evidence,backend+"-"+name+"-gpu.rgba"),rgba);
  assert.equal(decoded.width,result.width);
  assert.equal(decoded.height,result.height);
  assert.equal(cpu.length,rgba.length);
  await bounded(page.evaluate(()=>recovery.checkLive()),3000,"post-capture backend check");
  const describe=b=>{
    let nonBlank=0;
    for(let i=0;i<b.length;i+=4)if(b[i]||b[i+1]||b[i+2]||b[i+3]!==255)nonBlank++;
    const x=Math.floor(result.width/2),y=Math.floor(result.height/2),p=4*(y*result.width+x);
    return {sha256:hash(b),nonBlank,center:[...b.subarray(p,p+4)]};
  };
  const {cpu:unused,...metadata}=result;
  const row={name,...metadata,cpu:describe(cpu),gpu:{...describe(rgba),pngSha256:hash(png)}};
  assert.equal(row.after,row.before+2);
  assert.equal(row.backend,backend);
  assert.equal(row.fence,backend);
  console.log("PLY_RECOVERY_FRAME "+JSON.stringify(row));
  return row;
}
const near=(a,b,t=5)=>a.every((v,i)=>Math.abs(v-b[i])<=t);
function center(row,red) {
  for(const k of ["cpu","gpu"]) {
    assert.ok(near(row[k].center,[red,179,179,255]),row.name+" "+k+" analytic red "+row[k].center);
    assert.ok(row[k].nonBlank>0,row.name+" "+k+" unexpectedly blank");
  }
}
function black(row,resident,degree) {
  assert.equal(row.resident,resident);
  assert.equal(row.degree,degree);
  assert.equal(row.cpu.nonBlank,0,row.name+" CPU not fully blank");
  assert.equal(row.gpu.nonBlank,0,row.name+" GPU not fully blank");
}
function same(a,b) {
  assert.equal(a.width,b.width);assert.equal(a.height,b.height);
  for(const k of ["cpu","gpu"])assert.equal(a[k].sha256,b[k].sha256,a.name+" vs "+b.name+" "+k+" image mismatch");
}
function summary(result) {
  if(!result.cpu)return result;
  const {cpu,...other}=result;
  const bytes=Buffer.from(cpu);
  assert.equal(bytes.length,other.width*other.height*4);
  let nonBlank=0;
  for(let i=0;i<bytes.length;i+=4)if(bytes[i]||bytes[i+1]||bytes[i+2]||bytes[i+3]!==255)nonBlank++;
  return {...other,cpu:{sha256:hash(bytes),nonBlank}};
}
async function main() {
  const launch=sdkFeatureLaunchOptions(backend,process.platform,process.env);
  const report={backend,profile:launch.profile,mode:launch.mode,headless:launch.options.headless,
    flags:launch.options.args,frames:[],operations:[]};
  const server=createServer(async(req,res)=>{
    const pathname=new URL(req.url,"http://localhost").pathname;
    if(pathname==="/")return res.writeHead(200,{"Content-Type":"text/html"})
      .end('<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas id="gpu" width="65" height="65"></canvas>');
    const file=resolve(root,"."+pathname);
    if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
    try { res.writeHead(200,{"Content-Type":({".wasm":"application/wasm",".js":"text/javascript"})[extname(file)]||"application/octet-stream"}).end(await readFile(file)); }
    catch { res.destroy(); }
  });
  await new Promise((r,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",r)});
  let browser,page;
  try {
    browser=await chromium.launch(launch.options);
    report.browser=browser.version();
    page=await browser.newPage({viewport:{width:128,height:96},deviceScaleFactor:1});
    const errors=[];page.on("pageerror",e=>errors.push(e.message));
    await installStudioGpuFence(page);
    await page.goto("http://127.0.0.1:"+server.address().port);
    await bounded(page.evaluate(setup,{backend}),60000,"setup");
    const op=async(method)=>{
      report.reached=method;
      return bounded(page.evaluate(method=>recovery[method](),method),65000,method);
    };
    const frame=async(method,name)=>{
      const row=await capture(page,name,await op(method));report.frames.push(row);return row;
    };
    const initial=await frame("initialize","initial");
    assert.equal(initial.resident,1);assert.equal(initial.degree,3);center(initial,137);
    if(backend==="webgpu") {
      const lost=await op("webgpuLoseResize");
      await writeFile(resolve(evidence,"webgpu-lost-retained-cpu.rgba"),Buffer.from(lost.cpu));
      report.operations.push({name:"loss-first-resize",...summary(lost)});
      assert.equal(report.operations.at(-1).cpu.sha256,initial.cpu.sha256,"camera-only/loss altered projected CPU pixels");
      report.operations.push({name:"restore-suspended",...await op("webgpuRestoreSuspended")});
      const recovered=await frame("webgpuSameSize","same-size-restored");
      center(recovered,137);same(recovered,initial);
      const resized=await frame("webgpuChangedSize","resized-reprojected");
      assert.equal(resized.width,97);assert.equal(resized.height,65);center(resized,211);
      assert.notEqual(resized.gpu.sha256,recovered.gpu.sha256,"new extent/SH reuses stale image");
      const reference=await frame("webgpuFreshReference","fresh-reference");
      center(reference,211);same(resized,reference);
      const returned=await frame("webgpuReturn","returned-original");
      center(returned,137);same(returned,initial);
    } else {
      const lost=await op("webgl2LoseReplace");
      await writeFile(resolve(evidence,"webgl2-lost-replacement-cpu.rgba"),Buffer.from(lost.cpu));
      report.operations.push({name:"loss-replacement",...summary(lost)});
      assert.equal(report.operations.at(-1).cpu.nonBlank,0,"successful PLY replacement left projected CPU pixels while lost");
      const blank=await frame("webgl2RestoreBlank","restored-blank");
      assert.equal(blank.width,97);assert.equal(blank.height,65);black(blank,1,1);
      const projected=await frame("webgl2Project","replacement-projected");
      center(projected,153);assert.equal(projected.degree,1);assert.equal(projected.resident,1);
      assert.notEqual(projected.gpu.sha256,blank.gpu.sha256,"new projection absent");
      const retired=await frame("webgl2ImportRetire","import-retired");
      black(retired,0,0);same(retired,blank);
    }
    assert.deepEqual(errors,[]);
    report.diagnostics=await bounded(page.evaluate(()=>recovery.snapshot()),3000,"final diagnostic snapshot");
    await bounded(page.evaluate(()=>recovery.cleanup()),5000,"fixture cleanup");
    report.pass=true;
  } catch(error) {
    report.pass=false;report.error=String(error?.message??error);process.exitCode=1;
    if(page)report.diagnostics=await bounded(page.evaluate(()=>globalThis.recovery?.snapshot()),3000,"failure diagnostic").catch(()=>null);
  } finally {
    await writeFile(resolve(evidence,backend+"-recovery-report.json"),JSON.stringify(report,null,2)+"\n");
    console.log(JSON.stringify(report));
    await browser?.close();await new Promise(r=>server.close(r));
  }
}
main().catch(e=>{console.error(e);process.exitCode=1});
