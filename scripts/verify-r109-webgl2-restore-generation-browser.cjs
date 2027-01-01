#!/usr/bin/env node
// R109 independent genuine browser corroboration. Factory wrapper defers only
// the actual wasm-bindgen object's successful return; no fake GPU/raw/events.
const assert=require("node:assert/strict");
const {createServer}=require("node:http");
const {readFile,writeFile,readdir,mkdir}=require("node:fs/promises");
const {resolve,extname,sep}=require("node:path");
const {createHash}=require("node:crypto");
const {sdkFeatureLaunchOptions}=require("./browser-launch.cjs");
const {installStudioGpuFence}=require("./studio-gpu-fence.cjs");
const hash=b=>createHash("sha256").update(b).digest("hex");
const pair=b=>({bytes:b.length,sha256:hash(b)});
const err=e=>({name:String(e?.name??typeof e),code:e?.code??null,message:String(e?.message??e).slice(0,2048)});
const bound=async(p,ms,label)=>{let t;try{return await Promise.race([p,new Promise((_,j)=>t=setTimeout(()=>j(Error(label+" timed out")),ms))]);}finally{clearTimeout(t)}};
const cases=["returned-before-publication","held-until-publication","ordinary-single-return"];
function classify(rows){
  if(rows.length!==3||rows.some((r,i)=>r.case!==cases[i]||!r.controlsPass))return {status:"INCOMPLETE",exit:2};
  if(rows.some(r=>!r.barrierObserved))return {status:"BARRIER_NOT_OBSERVED",exit:2};
  if(rows[2].status!=="ORDINARY_READY")return {status:"INCOMPLETE",exit:2};
  if(rows.slice(0,2).every(r=>r.status==="STALE_FALSE_READY"))return {status:"OBSERVED_STALE_PUBLICATION_OLD",exit:1};
  if(rows.slice(0,2).every(r=>r.status==="STALE_REJECTED_FRESH_RECOVERY"))return {status:"OBSERVED_CORRECTED",exit:0};
  return {status:"MIXED_OR_INCOMPLETE",exit:2};
}
function selftest(){
  const rows=()=>cases.map((c,i)=>({case:c,controlsPass:true,barrierObserved:true,status:i===2?"ORDINARY_READY":"STALE_FALSE_READY"}));
  assert.equal(classify(rows()).exit,1);let x=rows();x[0].status=x[1].status="STALE_REJECTED_FRESH_RECOVERY";assert.equal(classify(x).exit,0);
  for(const f of [a=>a.pop(),a=>a[0].controlsPass=false,a=>a[0].barrierObserved=false,a=>a[1].status="STALE_REJECTED_FRESH_RECOVERY",a=>a[2].status="other",a=>a.reverse()]){const r=rows();f(r);assert.equal(classify(r).exit,2)}
  console.log("2 classification outcomes; 6 fail-closed incomplete/mixed controls; not browser execution.");
}
async function setup(which){
  const {initTria,TriaEngine,GpuRenderer,TriaGpuError}=await import("/dist/gpu.js");
  // Exact relative module imported by installed dist/gpu.js. Native factory is
  // class static writable method, not a stand-in.
  const {GpuRenderer:RawRenderer}=await import("/wasm/tria_wasm_gpu.js");
  await initTria();
  const canvas=document.getElementById("gpu"),events=[],callbacks=[],opens=[],glErrorProbes=[];
  const check=(v,m)=>{if(!v)throw Error(m)};
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  async function wait(p,label){const end=performance.now()+30000;while(!p()){check(performance.now()<end,label+" timed out");await sleep(16)}}
  const info=e=>({name:e?.name??null,code:e?.code??null,message:String(e?.message??e).slice(0,2048)});
  const make=()=>{const e=new TriaEngine(65,65);e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:1,near:.1,far:10});const m=e.materials.create({baseColor:[0,0,1,1],unlit:true});e.scene.addPrimitive("independent blue sphere","sphere",m);return e};
  let sdk,gl,engine,reference,release,pending,descriptor,wrapper,barrier=false;
  let nativeGeneration=0;
  function snap(){return {state:sdk?.state??null,error:sdk?.error?info(sdk.error):null,backend:sdk?.backend??null,label:sdk?.label??null,fallback:sdk?.fallbackReason??null,desired:sdk?[sdk.width,sdk.height]:null,canvas:[canvas.width,canvas.height],buffer:gl?[gl.drawingBufferWidth,gl.drawingBufferHeight]:null,nativeLost:gl?.isContextLost()??null,engine:engine?{width:engine.width,height:engine.height,frameCount:engine.telemetry().frame_count,nodes:engine.telemetry().nodes,scene:engine.exportSceneJson()}:null,documentHidden:document.hidden,generation:nativeGeneration,events:events.slice(),callbacks:callbacks.slice(),opens:opens.map(x=>({...x})),glErrorProbes:glErrorProbes.map(x=>({...x,codes:x.codes?.slice()??null})),barrier}};
  function observe(event){
    if(event.type==="webglcontextlost")nativeGeneration++;
    events.push({type:event.type,isTrusted:event.isTrusted,defaultPrevented:event.defaultPrevented,cancelable:event.cancelable,nativeLost:gl.isContextLost(),generation:nativeGeneration,state:sdk.state,ms:performance.now()});
  }
  const create=()=>GpuRenderer.create(canvas,{backend:"webgl2",samples:1,autoRestore:false,onLost:e=>callbacks.push({kind:"lost",code:e.code,ms:performance.now()}),onRestored:()=>callbacks.push({kind:"restored",nativeLost:gl.isContextLost(),generation:nativeGeneration,ms:performance.now()})});
  // Native getError is destructive. Observe explicit phases and never
  // drain a lost context. All live probes must start clean except the
  // separately labelled OLD stale-owner disposal, which is not a product
  // success claim and must be cleanly terminated before a distinct owner.
  function probeGl(stage,oldDisposal=false){
    check(gl instanceof WebGL2RenderingContext,"native error probe context");
    const row={stage,generation:nativeGeneration,nativeLost:gl.isContextLost(),
      desired:[sdk.width,sdk.height],canvas:[canvas.width,canvas.height],
      buffer:[gl.drawingBufferWidth,gl.drawingBufferHeight],oldDisposal,codes:null};
    glErrorProbes.push(row);
    if(row.nativeLost){check(!oldDisposal,"old disposal must be live for diagnosis");return row}
    const known=new Set([gl.INVALID_ENUM,gl.INVALID_VALUE,gl.INVALID_OPERATION,gl.INVALID_FRAMEBUFFER_OPERATION,gl.OUT_OF_MEMORY]);
    row.codes=[];
    for(let i=0;i<8;i++){
      const code=gl.getError();row.codes.push(code);
      if(code===gl.NO_ERROR)break;
      check(known.has(code),"unknown native GL error at "+stage+": "+code);
    }
    check(!gl.isContextLost(),"context lost during native GL probe "+stage);
    check(row.codes.at(-1)===gl.NO_ERROR,"bounded native GL error queue not clean at "+stage);
    // Do not silently mask a residual desired-product error. OLD disposal
    // is a diagnostic for the already demonstrated stale false-ready bug.
    if(!oldDisposal)check(row.codes.length===1,"unexpected native GL error at "+stage+": "+row.codes.join(","));
    else check(row.codes.slice(0,-1).every(code=>code===gl.INVALID_OPERATION),"OLD disposal non-INVALID_OPERATION error needs separate diagnosis: "+row.codes.join(","));
    return row;
  }
  function actualReady(stage="ready"){
    check(sdk.backend==="webgl2"&&sdk.fallbackReason===null&&sdk.state==="ready"&&sdk.error===null&&sdk.label.includes("WebGL2"),"forced actual native GL2 ready");
    check(!document.hidden&&!gl.isContextLost()&&canvas.getContext("webgl2")===gl,"visible native live context");
    check(canvas.width===65&&canvas.height===65&&gl.drawingBufferWidth===65&&gl.drawingBufferHeight===65,"bounded exact drawing buffer");
    check(sdk.width===65&&sdk.height===65,"exact desired extent");
    return probeGl(stage);
  }
  async function initialize(){
    descriptor=Object.getOwnPropertyDescriptor(RawRenderer,"create");
    check(typeof descriptor?.value==="function"&&(descriptor.writable||descriptor.configurable),"actual factory not writable; barrier unavailable");
    const real=descriptor.value;
    wrapper=async function(...args){
      const i=opens.length+1,generation=nativeGeneration;
      check(this===RawRenderer&&args[0]===canvas&&args[1]==="webgl2"&&args[2]===65&&args[3]===65&&args[4]===1&&args[5]===0,"literal actual native create args");
      const trace={index:i,generation,startedMs:performance.now(),returnedActual:false,published:false};
      opens.push(trace);
      const raw=await Reflect.apply(real,this,args);
      check(raw instanceof RawRenderer,"actual wasm-bindgen native result required");
      trace.returnedActual=true;trace.label=raw.label();trace.nativeReturnedMs=performance.now();
      if(i===2){
        check(sdk.state==="restoring"&&!gl.isContextLost(),"actual native result while context returned");
        barrier=true;await new Promise(r=>{release=r});
      }
      trace.published=true;trace.publishedMs=performance.now();
      return raw;
    };
    Object.defineProperty(RawRenderer,"create",{...descriptor,value:wrapper});
    check(RawRenderer.create===wrapper,"native factory wrapper unavailable");
    engine=make();sdk=await create();gl=canvas.getContext("webgl2");
    check(gl instanceof WebGL2RenderingContext,"genuine WebGL2RenderingContext");actualReady();
    check(opens.length===1&&opens[0].returnedActual&&opens[0].published,"real installed SDK shares factory module identity");
    canvas.addEventListener("webglcontextlost",observe);canvas.addEventListener("webglcontextrestored",observe);
    const debug=gl.getExtension("WEBGL_debug_renderer_info");
    return {state:snap(),adapter:{version:gl.getParameter(gl.VERSION),vendor:gl.getParameter(gl.VENDOR),renderer:gl.getParameter(gl.RENDERER),unmaskedRenderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):null}};
  }
  async function cycle(returnNow){
    const n=events.length,ext=gl.getExtension("WEBGL_lose_context");
    check(ext&&typeof ext.loseContext==="function"&&typeof ext.restoreContext==="function","genuine WEBGL_lose_context unavailable");
    check(!gl.isContextLost(),"cannot lose an already lost context");
    ext.loseContext();
    await wait(()=>gl.isContextLost()&&events.length===n+1,"trusted actual context loss");
    check(events[n].type==="webglcontextlost"&&events[n].isTrusted&&events[n].defaultPrevented,"SDK must cancel real trusted loss");
    globalThis.__r109Extension=ext;
    if(returnNow)await nativeReturn();
    return snap();
  }
  async function nativeReturn(){
    check(gl.isContextLost()&&globalThis.__r109Extension,"actual loss required before restoration");
    const n=events.length;await sleep(125);
    globalThis.__r109Extension.restoreContext();await wait(()=>!gl.isContextLost()&&events.length===n+1,"trusted real context return");
    check(events[n].type==="webglcontextrestored"&&events[n].isTrusted&&canvas.getContext("webgl2")===gl,"actual native return identity");return snap();
  }
  async function hold(){
    check(sdk.state==="lost"&&!gl.isContextLost(),"manual initial return boundary");
    const original=sdk.restore();pending=original.then(()=>({ok:true,error:null}),e=>({ok:false,error:info(e),typed:e instanceof TriaGpuError}));
    check(sdk.restore()===original,"same pending promise");
    await wait(()=>barrier&&typeof release==="function","actual native raw factory publication barrier");
    check(opens.length===2&&opens[1].returnedActual&&!opens[1].published&&sdk.state==="restoring","real raw completed but not delivered");
    check(sdk.render(engine)===null,"cannot render pending native replacement");return snap();
  }
  async function settle(){
    check(barrier&&typeof release==="function","actual barrier unavailable");
    probeGl("before-stale-publication");release();
    const outcome=await pending;
    // Capture settlement before the destructive native diagnostic, retaining
    // the exact observed state even if that diagnostic finds a product error.
    globalThis.__r109Settled={outcome,state:snap()};
    probeGl("after-stale-publication");
    return {outcome,state:snap()};
  }
  async function recover(old){
    if(gl.isContextLost())await nativeReturn();
    probeGl("before-recovery");
    if(old){
      // OLD falsely ready generation is never asked to render. Isolate its
      // stale cleanup diagnostic: only this OLD phase may have a nonzero
      // native error queue. Record rather than hide it, then require a clean
      // different owner and exact fresh images. This is not corrected recovery.
      sdk.free();
      probeGl("after-old-stale-owner-free",true);
      sdk=await create();
      actualReady("after-old-fresh-owner-create");
    }else{
      check(sdk.state==="lost","only rejected stale generation can explicitly restore");
      await sdk.restore();
      actualReady("after-desired-same-owner-restore");
    }
    return snap();
  }
  async function draw(fresh=false){
    actualReady();const e=fresh?(reference??=make()):engine;
    const before=e.telemetry().frame_count,stats=sdk.render(e);
    check(stats&&stats.instances>0&&stats.triangles>0&&stats.drawCalls>0&&e.telemetry().frame_count===before+1,"actual fresh draw");
    const fence=await globalThis.__triaCaptureFence(canvas,"WebGL2");check(fence.kind==="webgl2","actual WebGL2 fence");
    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));actualReady();
    const cpu=e.renderCpu();check(cpu.length===65*65*4&&e.telemetry().frame_count===before+2,"actual independent CPU comparison");
    return {before,after:e.telemetry().frame_count,stats,fence:{kind:fence.kind,ms:fence.ms},cpu:Array.from(cpu),scene:e.exportSceneJson(),state:snap()};
  }
  globalThis.r109gl2={initialize,first:()=>cycle(true),second:()=>cycle(which==="returned-before-publication"),hold,settle,recover,draw,inspect:snap,
    settledObservation:()=>globalThis.__r109Settled??null,cleanup(){release?.();canvas.removeEventListener("webglcontextlost",observe);canvas.removeEventListener("webglcontextrestored",observe);reference?.dispose();sdk?.free();engine?.dispose();if(descriptor&&RawRenderer.create===wrapper)Object.defineProperty(RawRenderer,"create",descriptor);}};
}
function describe(b){assert.equal(b.length,65*65*4);let covered=0;for(let i=0;i<b.length;i+=4)if(b[i]||b[i+1]||b[i+2]||b[i+3]!==255)covered++;const c=4*(32*65+32);assert(covered>0&&covered<65*65);assert([...b.subarray(c,c+4)].every((v,i)=>Math.abs(v-[0,0,255,255][i])<=5));return {...pair(b),covered,center:[...b.subarray(c,c+4)]}}
async function capture(page,dir,name,data){
  const png=await page.locator("#gpu").screenshot(),cpu=Buffer.from(data.cpu),scene=Buffer.from(data.scene);
  const decoded=await bound(page.evaluate(async b64=>{const im=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));const ctx=new OffscreenCanvas(im.width,im.height).getContext("2d");ctx.drawImage(im,0,0);im.close();return {size:[ctx.canvas.width,ctx.canvas.height],rgba:Array.from(ctx.getImageData(0,0,ctx.canvas.width,ctx.canvas.height).data)}},png.toString("base64")),30000,"native screenshot decode");
  assert.deepEqual(decoded.size,[65,65]);const gpu=Buffer.from(decoded.rgba);
  for(const [suffix,b]of [[".png",png],["-gpu.rgba",gpu],["-cpu.rgba",cpu],[".scene.json",scene]])await writeFile(resolve(dir,name+suffix),b,{flag:"wx"});
  assert.equal(data.after,data.before+2);assert.equal(data.fence.kind,"webgl2");
  return {name,before:data.before,after:data.after,stats:data.stats,fence:data.fence,state:data.state,cpu:describe(cpu),gpu:describe(gpu),png:pair(png),scene:pair(scene)};
}
function sameFrames(a,b){assert.deepEqual([a.cpu.sha256,a.gpu.sha256,a.scene.sha256],[b.cpu.sha256,b.gpu.sha256,b.scene.sha256])}
function engineSame(a,b){assert.deepEqual(a.engine,b.engine)}
async function runCase(browser,origin,evidence,which){
  const dir=resolve(evidence,which);await mkdir(dir);
  const row={case:which,status:"INCOMPLETE",controlsPass:false,barrierObserved:false,frames:[],errors:[],external:[],http:[]};
  let page;
  try{
    page=await browser.newPage({viewport:{width:128,height:96},deviceScaleFactor:1});
    page.on("pageerror",e=>row.errors.push(err(e)));page.on("request",r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(origin+"/"))row.external.push(r.url())});page.on("response",r=>{if(r.status()>=400)row.http.push(r.url())});
    await page.route("**/*",r=>/^https?:/.test(r.request().url())&&!r.request().url().startsWith(origin+"/")?r.abort():r.continue());
    await installStudioGpuFence(page);await page.goto(origin);await bound(page.evaluate(setup,which),60000,"setup");
    const op=(name,arg)=>bound(page.evaluate(([name,arg])=>r109gl2[name](arg),[name,arg]),65000,name);
    row.initial=await op("initialize");assert.match(row.initial.adapter.version,/WebGL 2/);
    const first=await capture(page,dir,"initial",await op("draw"));row.frames.push(first);
    row.first=await op("first");assert.equal(row.first.state,"lost");assert.equal(row.first.generation,1);
    row.held=await op("hold");row.barrierObserved=true;assert.equal(row.held.opens.length,2);assert(row.held.opens[1].returnedActual&&!row.held.opens[1].published);assert.equal(row.held.state,"restoring");
    engineSame(row.first,row.held);
    if(which!=="ordinary-single-return"){
      row.second=await op("second");assert.equal(row.second.generation,2);assert.equal(row.second.state,"restoring");assert.equal(row.second.opens.length,2);assert(!row.second.opens[1].published);engineSame(row.held,row.second);
    }
    row.settled=await op("settle");const state=row.settled.state;engineSame(row.held,state);
    if(which==="ordinary-single-return"){
      assert.equal(row.settled.outcome.ok,true);assert.equal(state.state,"ready");assert.equal(state.nativeLost,false);assert.deepEqual(state.callbacks.map(c=>c.kind),["lost","restored"]);row.status="ORDINARY_READY";
    }else if(row.settled.outcome.ok&&state.state==="ready"&&state.error===null&&state.opens.length===2&&state.opens[1].generation===1&&state.generation===2){
      assert.equal(state.callbacks.filter(c=>c.kind==="restored").length,1);
      row.status="STALE_FALSE_READY";row.recovery=await op("recover",true);
    }else{
      assert.equal(row.settled.outcome.ok,false);assert(row.settled.outcome.typed);assert.equal(row.settled.outcome.error.code,"device_lost");assert.equal(state.state,"lost");assert.equal(state.error.code,"device_lost");assert.equal(state.callbacks.filter(c=>c.kind==="restored").length,0);
      row.status="STALE_REJECTED_FRESH_RECOVERY";row.recovery=await op("recover",false);
    }
    if(row.recovery){assert.equal(row.recovery.state,"ready");assert.equal(row.recovery.opens.length,3);assert(row.recovery.opens[2].returnedActual&&row.recovery.opens[2].published);assert.equal(row.recovery.opens[2].generation,2);}
    const final=await capture(page,dir,"recovered",await op("draw"));row.frames.push(final);const ref=await capture(page,dir,"fresh-reference",await op("draw",true));row.frames.push(ref);sameFrames(first,final);sameFrames(final,ref);
    row.final=await op("inspect");const oldFree=row.final.glErrorProbes.filter(x=>x.oldDisposal);
    row.oldDisposalOnlyDiagnostic=oldFree.length===1?oldFree[0]:null;
    const expected=which==="ordinary-single-return"?2:4;
    assert.equal(row.final.events.length,expected);for(let i=0;i<expected;i++){const e=row.final.events[i];assert.equal(e.isTrusted,true);assert.equal(e.type,i%2===0?"webglcontextlost":"webglcontextrestored");assert.equal(e.generation,Math.floor(i/2)+1);assert.equal(e.nativeLost,i%2===0);if(i%2===0)assert(e.defaultPrevented)}
    assert.deepEqual(row.errors,[]);assert.deepEqual(row.external,[]);assert.deepEqual(row.http,[]);row.controlsPass=true;
  }catch(e){row.status="INCOMPLETE";row.error=err(e);if(page){row.failureState=await bound(page.evaluate(()=>globalThis.r109gl2?.inspect()),5000,"failure state").catch(()=>null);row.settlementBeforeProbe=await bound(page.evaluate(()=>globalThis.r109gl2?.settledObservation()),5000,"pre-probe settlement").catch(()=>null)}}
  finally{if(page){try{await bound(page.evaluate(()=>globalThis.r109gl2?.cleanup()),5000,"cleanup")}catch(e){row.controlsPass=false;row.cleanupError=err(e)}await page.close()}await writeFile(resolve(dir,"case-report.json"),JSON.stringify(row,null,2)+"\n",{flag:"wx"})}
  return row;
}
async function main(){
  assert.equal(process.env.TRIA_SDK_FEATURE_BACKEND,"webgl2");assert(process.env.TRIA_PACKAGE_DIR&&process.env.TRIA_R109_GL2_BROWSER_EVIDENCE_DIR);
  const root=resolve(process.env.TRIA_PACKAGE_DIR),evidence=resolve(process.env.TRIA_R109_GL2_BROWSER_EVIDENCE_DIR);
  await mkdir(evidence,{recursive:true});assert.deepEqual(await readdir(evidence),[]);
  const {chromium}=require("playwright"),launch=sdkFeatureLaunchOptions("webgl2",process.platform,process.env);
  assert.equal(launch.profile,"default");assert.equal(launch.mode,"headless");assert(launch.options.args.includes("--use-angle=swiftshader"));
  const report={schema:"tria-r109-webgl2-genuine-browser-generation-v2",scope:"Actual installed SDK and real native WebGL2 + WASM raw factory publication deferral; trusted context events; explicit OLD-only stale-disposal native error diagnosis; software browser, no physical claim.",status:"INCOMPLETE",exit:2,cases:[],browser:null,flags:launch.options.args,packageFiles:{}};
  for(const n of ["dist/gpu.js","wasm/tria_wasm_gpu.js","wasm/tria_wasm_gpu_bg.wasm"])report.packageFiles[n]=pair(await readFile(resolve(root,n)));
  const server=createServer(async(req,res)=>{const u=new URL(req.url,"http://localhost");if(req.method!=="GET")return res.writeHead(405).end();if(u.pathname==="/")return res.writeHead(200,{"Content-Type":"text/html","Cache-Control":"no-store"}).end('<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas id="gpu" width="65" height="65"></canvas>');if(u.pathname==="/favicon.ico")return res.writeHead(204).end();const f=resolve(root,"."+u.pathname);if(!["dist","wasm"].some(d=>f.startsWith(resolve(root,d)+sep)))return res.writeHead(404).end();try{res.writeHead(200,{"Content-Type":extname(f)===".wasm"?"application/wasm":"text/javascript","Cache-Control":"no-store"}).end(await readFile(f))}catch{res.destroy()}});
  await new Promise((r,j)=>{server.once("error",j);server.listen(0,"127.0.0.1",r)});
  let browser;try{browser=await chromium.launch(launch.options);report.browser=browser.version();for(const which of cases)report.cases.push(await runCase(browser,"http://127.0.0.1:"+server.address().port,evidence,which));Object.assign(report,classify(report.cases))}catch(e){report.error=err(e)}finally{await browser?.close();await new Promise(r=>server.close(r));await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n",{flag:"wx"});console.log(JSON.stringify({status:report.status,exit:report.exit,cases:report.cases.length,error:report.error}));process.exitCode=report.exit}
}
if(process.argv.includes("--self-test"))selftest();else main().catch(e=>{console.error(e);process.exitCode=2});
