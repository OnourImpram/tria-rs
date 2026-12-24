// Test-only readiness instrumentation. Never alter a production animation loop:
// fences are requested only for a successful frame being inspected for evidence.
const assert = require('node:assert/strict');

async function installStudioGpuFence(page) {
  await page.addInitScript(()=>{
    const devices = new WeakMap();
    // getConfiguration() is not present on all WebGPU implementations. Observe
    // the actual successfully configured context/device for that fallback. This
    // delegates unchanged to the native API, never creates a competing device.
    const proto = globalThis.GPUCanvasContext?.prototype;
    const configure = proto && Object.getOwnPropertyDescriptor(proto,'configure');
    if(configure && typeof configure.value==='function'){
      const original=configure.value;
      try{
        Object.defineProperty(proto,'configure',{...configure,value:function(configuration){
          const result=original.call(this,configuration);
          devices.set(this,configuration.device);
          return result;
        }});
      }catch{/* getConfiguration() may still be available; fail explicitly if neither is. */}
    }
    globalThis.__triaCaptureFence=async(canvas,backend)=>{
      if(backend.includes('WebGPU')){
        const context=canvas.getContext('webgpu');
        const device=context?.getConfiguration?.()?.device??devices.get(context);
        if(!device?.queue?.onSubmittedWorkDone)throw Error('No configured WebGPU device queue for evidence fence');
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

module.exports={installStudioGpuFence,awaitStudioGpuFence,studioFrameState,assertStudioFrame};
