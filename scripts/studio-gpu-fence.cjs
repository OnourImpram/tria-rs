// Test-only readiness instrumentation. Never alter a production animation loop:
// fences are requested only for a successful frame being inspected for evidence.
const assert = require('node:assert/strict');

async function installStudioGpuFence(page) {
  await page.addInitScript(()=>{
    const devices = new WeakMap();
    // Passive, bounded diagnostics on devices already used by the evidence
    // fence. No new GPU commands, context acquisition, error scope or configure.
    const ids = new WeakMap();
    const events = [];
    const contextIds = new WeakMap(), firstCalls = {}, callCounts = {};
    const hooks = {deviceDestroy:'not-attempted',canvasConfigure:'not-attempted',
      canvasUnconfigure:'not-attempted',studioFree:'not-installed-yet',gpuCanvasFree:'not-installed-yet'};
    let deviceCount = 0, contextCount = 0, eventCount = 0, firstError=null, firstLoss=null;
    const text = (value,limit=1024) => typeof value==='string'
      ? value.replace(/[\u0000-\u001f\u007f]/g,' ').slice(0,limit) : null;
    const state = () => {
      const el = id => document.getElementById(id);
      const label = id => text(el(id)?.textContent,320);
      const canvas = id => {
        const c=el(id);
        return c ? {scene:text(c.dataset.renderedScene,32),
          serial:Number(c.dataset.renderSerial||0),hidden:c.hidden,
          width:c.width,height:c.height} : null;
      };
      return {scene:label('no'),name:label('name'),backend:label('backend'),
        engine:text(el('engine')?.value,32),preset:text(el('shader-preset')?.value,32),
        shaderStage:label('shader-stage'),notice:text(el('notice')?.textContent),
        noticeHidden:el('notice')?.hidden??null,documentHidden:document.hidden,
        gpu:canvas('gpu'),cpu:canvas('cpu')};
    };
    const record = (kind,detail={}) => {
      try {
        const entry={index:++eventCount,ms:performance.now(),kind,...detail,state:state()};
        if(kind==='uncaptured-error'&&!firstError)firstError=entry;
        if(kind==='device-lost'&&!firstLoss)firstLoss=entry;
        if(kind.endsWith('-call')){
          callCounts[kind]=(callCounts[kind]??0)+1;
          if(!firstCalls[kind])firstCalls[kind]=entry;
        }
        events.push(entry);
        if(events.length>64)events.shift();
      } catch {/* Diagnostics must never change the rendering result. */}
    };
    const observeDevice = device => {
      try {
        if(!device || ids.has(device))return ids.get(device);
        const id=++deviceCount;
        ids.set(device,id);
        try{
          device.addEventListener('uncapturederror',event=>{
            record('uncaptured-error',{device:id,errorType:text(event.error?.constructor?.name,64),
              message:text(event.error?.message)});
            // Deliberately do not preventDefault or consume an error scope.
          });
        }catch{record('observer-unavailable',{device:id,observer:'uncapturederror'});}
        try{
          device.lost.then(info=>{
            record('device-lost',{device:id,reason:text(info.reason,64),message:text(info.message)});
          },error=>record('loss-observation-rejected',{device:id,message:text(error?.message)}));
        }catch{record('observer-unavailable',{device:id,observer:'lost'});}
        return id;
      } catch {return undefined;}
    };
    // Preserve notice text transitions even when hidden/replaced before a failure.
    const observeNotice = () => {
      try {
        const notice=document.getElementById('notice');
        if(!notice)return;
        let previous=notice.textContent;
        new MutationObserver(()=>{
          if(notice.textContent!==previous){
            previous=notice.textContent;
            record('notice');
          }
        }).observe(notice,{childList:true,characterData:true,subtree:true});
      } catch {/* Optional diagnostic only. */}
    };
    document.addEventListener('DOMContentLoaded',observeNotice,{once:true});
    globalThis.__triaStudioGpuDiagnostics=()=>({schema:1,
      deviceCount,contextCount,eventCount,dropped:Math.max(0,eventCount-events.length),
      hooks:{...hooks},firstCalls:{...firstCalls},callCounts:{...callCounts},
      firstError,firstLoss,events:events.slice(),state:state()});
    const contextId = context => {
      if(!contextIds.has(context))contextIds.set(context,++contextCount);
      return contextIds.get(context);
    };
    const existingDeviceId = context => ids.get(devices.get(context))??null;
    const callStack = () => {
      try{return text(new Error().stack,1024);}catch{return null;}
    };
    // Test-only JS entry-point instrumentation. Preserve receiver, argument
    // list, descriptor, native return and exception. The pre-call event means
    // attempted invocation, not success or driver-side destruction. No GPU
    // state query or additional native call and no strong device/wrapper pin.
    const traceMethod = (proto,method,key,before,after) => {
      if(hooks[key]==='installed')return;
      try{
        const descriptor=proto&&Object.getOwnPropertyDescriptor(proto,method);
        if(typeof descriptor?.value!=='function'){hooks[key]='unavailable';return;}
        const original=descriptor.value;
        Object.defineProperty(proto,method,{...descriptor,value:function(...args){
          try{before?.(this,args);}catch{/* Diagnostic only. */}
          const result=Reflect.apply(original,this,args);
          try{after?.(this,args,result);}catch{/* Preserve native return. */}
          return result;
        }});
        hooks[key]='installed';
      }catch{hooks[key]='failed';}
    };
    traceMethod(globalThis.GPUDevice?.prototype,'destroy','deviceDestroy',
      device=>record('device-destroy-call',{device:ids.get(device)??null,stack:callStack()}),
      device=>record('device-destroy-returned',{device:ids.get(device)??null}));
    // Keep the original configured-device fallback and observation semantics;
    // do not read configuration properties until native configure succeeds.
    const proto=globalThis.GPUCanvasContext?.prototype;
    traceMethod(proto,'configure','canvasConfigure',
      context=>record('canvas-configure-call',{context:contextId(context),
        previousDevice:existingDeviceId(context),stack:callStack()}),
      (context,args)=>{
        const configuration=args[0],device=configuration.device;
        devices.set(context,device);
        const id=observeDevice(device);
        record('configured',{context:contextId(context),device:id??null,
          format:text(configuration.format,64)});
      });
    traceMethod(proto,'unconfigure','canvasUnconfigure',
      context=>record('canvas-unconfigure-call',{context:contextId(context),
        device:existingDeviceId(context),stack:callStack()}),
      context=>record('canvas-unconfigure-returned',{context:contextId(context),
        device:existingDeviceId(context)}));
    // The wasm-bindgen exports are available only after Studio boot. Install
    // these JS free-method traces before the first scene action, without
    // wrapping native exports, changing finalization or retaining instances.
    globalThis.__triaInstallStudioFreeTracing=glue=>{
      traceMethod(glue?.Studio?.prototype,'free','studioFree',
        ()=>record('studio-free-call',{stack:callStack()}),
        ()=>record('studio-free-returned'));
      traceMethod(glue?.GpuCanvas?.prototype,'free','gpuCanvasFree',
        ()=>record('gpu-canvas-free-call',{stack:callStack()}),
        ()=>record('gpu-canvas-free-returned'));
      return {...hooks};
    };
    globalThis.__triaCaptureFence=async(canvas,backend)=>{
      if(backend.includes('WebGPU')){
        const context=canvas.getContext('webgpu');
        const device=context?.getConfiguration?.()?.device??devices.get(context);
        if(!device?.queue?.onSubmittedWorkDone)throw Error('No configured WebGPU device queue for evidence fence');
        observeDevice(device);
        // wgpu 24's browser Queue::on_submitted_work_done is unimplemented.
        // This is the native browser GPUQueue Promise for this canvas's device.
        await device.queue.onSubmittedWorkDone();
        return {kind:'webgpu'};
      }
      if(backend.includes('WebGL2')){
        const gl=canvas.getContext('webgl2');
        if(!gl||gl.isContextLost())throw Error('No live WebGL2 context for evidence fence');
        gl.finish();
        if(gl.isContextLost())throw Error('WebGL2 context lost during evidence fence');
        return {kind:'webgl2'};
      }
      return {kind:'cpu'};
    };
  });
}

async function studioFrameState(page,id){
  return page.evaluate(canvasId=>{
    const canvas=document.getElementById(canvasId);
    if(!canvas)return null;
    const style=getComputedStyle(canvas),rect=canvas.getBoundingClientRect();
    return {id:canvasId,backend:document.getElementById('backend')?.textContent,
      scene:canvas.dataset.renderedScene,serial:Number(canvas.dataset.renderSerial||0),
      hidden:canvas.hidden,documentHidden:document.hidden,opacity:style.opacity,
      display:style.display,visibility:style.visibility,rect:[rect.width,rect.height],
      physical:[canvas.width,canvas.height]};
  },id);
}

function assertStudioFrame(state,scene,backend,serial,exact){
  const same=state&&!state.hidden&&state.backend===backend&&state.scene===String(scene)&&
    (exact?state.serial===serial:state.serial>=serial);
  assert(same,'Studio frame changed around GPU fence/capture: '+JSON.stringify({expected:{scene,backend,serial,exact},actual:state}));
}

async function awaitStudioGpuFence(page,id,scene,backend,minimumSerial,timeoutMs=30000){
  const result=await page.evaluate(async({id,scene,backend,minimumSerial,timeoutMs})=>{
    const canvas=document.getElementById(id);
    const label=()=>document.getElementById('backend')?.textContent;
    const serial=Number(canvas?.dataset.renderSerial||0);
    if(!canvas||canvas.hidden||label()!==backend||canvas.dataset.renderedScene!==String(scene)||serial<minimumSerial)
      throw Error('Studio frame changed before GPU fence');
    const requestedAt=performance.now();
    const hook=globalThis.__triaCaptureFence;
    if(typeof hook!=='function'&&(backend.includes('WebGPU')||backend.includes('WebGL2')))
      throw Error('Native GPU evidence fence not installed');
    let timer;
    try{
      const fence=typeof hook==='function'?hook(canvas,backend):Promise.resolve({kind:'cpu'});
      const detail=await Promise.race([fence,new Promise((_,reject)=>{
        timer=setTimeout(()=>reject(Error('Studio GPU evidence fence timed out after '+timeoutMs+' ms')),timeoutMs);
      })]);
      if(canvas!==document.getElementById(id)||canvas.hidden||label()!==backend||
          canvas.dataset.renderedScene!==String(scene)||Number(canvas.dataset.renderSerial)!==serial)
        throw Error('Studio frame changed during GPU fence');
      return {kind:detail?.kind??'unknown',serial,ms:performance.now()-requestedAt};
    }finally{clearTimeout(timer)}
  },{id,scene,backend,minimumSerial,timeoutMs});
  assertStudioFrame(await studioFrameState(page,id),scene,backend,result.serial,true);
  return result;
}

// Snapshot before browser.close(); never mask the original error or
// wait unboundedly for an unresponsive page.
async function studioFailureDiagnostics(page,timeoutMs=2500){
  let timer;
  try{
    return await Promise.race([
      page.evaluate(()=>typeof globalThis.__triaStudioGpuDiagnostics==='function'
        ? globalThis.__triaStudioGpuDiagnostics() : {unavailable:'diagnostic hook not installed'}),
      new Promise(resolve=>{timer=setTimeout(()=>resolve({unavailable:'diagnostic snapshot timed out'}),timeoutMs);})
    ]);
  }catch{return {unavailable:'diagnostic snapshot failed'};}
  finally{clearTimeout(timer);}
}

// Optional bounded hook setup: keep the strict visual/backend test independent
// of whether a particular browser exposes replaceable JS methods.
async function installStudioFreeTracing(page,timeoutMs=2500){
  let timer;
  try{
    return await Promise.race([
      page.evaluate(()=>{
        const glue=typeof wasm_bindgen==='undefined'?globalThis.wasm_bindgen:wasm_bindgen;
        return globalThis.__triaInstallStudioFreeTracing?.(glue)??{unavailable:'free trace hook not installed'};
      }),
      new Promise(resolve=>{timer=setTimeout(()=>resolve({unavailable:'free trace setup timed out'}),timeoutMs);})
    ]);
  }catch{return {unavailable:'free trace setup failed'};}
  finally{clearTimeout(timer);}
}

module.exports={installStudioGpuFence,awaitStudioGpuFence,studioFrameState,assertStudioFrame,studioFailureDiagnostics,installStudioFreeTracing};
