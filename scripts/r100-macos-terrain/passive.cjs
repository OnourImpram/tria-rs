// Diagnostic-only instrumentation: native call/descriptor semantics unchanged.
// No new GPU calls, resource/device references, forced GC, sleeps, or retries.
const assert=require('node:assert/strict');
const {writeFileSync}=require('node:fs');
async function install(page){
  await page.addInitScript(()=>{
    const events=[], counts=Object.create(null), hooks=Object.create(null);
    const maxEvents=384; let index=0, bufferRequestedBytes=0, textureRequests=Object.create(null);
    const queues=new WeakMap();let queueCount=0;
    const label=id=>document.getElementById(id)?.textContent?.slice(0,160)??null;
    const state=()=>{
      const c=document.getElementById('gpu');
      return {scene:label('no'),backend:label('backend'),lod:document.getElementById('lod-mode')?.value??null,
        serial:Number(c?.dataset.renderSerial||0),renderedScene:c?.dataset.renderedScene??null,
        width:c?.width??null,height:c?.height??null,
        triangles:label('tri'),draws:label('draw'),instances:label('instances'),
        residentMeshes:label('res-meshes'),residentTextures:label('res-tex'),lodVisible:label('lod-vis')};
    };
    const totals=()=>({counts:{...counts},bufferRequestedBytes,textureRequests:{...textureRequests}});
    const record=(kind,detail={})=>{
      try{events.push({index:++index,kind,ms:performance.now(),...detail,state:state(),resources:totals()});
        if(events.length>maxEvents)events.shift();}catch{}
    };
    const wrap=(proto,name,key,before,after)=>{
      try{
        const d=proto&&Object.getOwnPropertyDescriptor(proto,name);
        if(typeof d?.value!=='function'){hooks[key]='unavailable';return;}
        const orig=d.value;Object.defineProperty(proto,name,{...d,value:function(...args){
          try{before?.(this,args)}catch{}
          const result=Reflect.apply(orig,this,args);
          try{after?.(this,args,result)}catch{}
          return result;
        }});hooks[key]='installed';
      }catch{hooks[key]='failed'}
    };
    const inc=k=>{counts[k]=(counts[k]??0)+1};
    const queueId=q=>{if(!queues.has(q))queues.set(q,++queueCount);return queues.get(q)};
    wrap(globalThis.GPUQueue?.prototype,'submit','submit',
      (q,args)=>{inc('submitAttempt');record('submit-attempt',{queue:queueId(q),commandBuffers:Array.isArray(args[0])?args[0].length:null})},
      q=>{inc('submitReturned');record('submit-returned',{queue:queueId(q)})});
    wrap(globalThis.GPUDevice?.prototype,'createBuffer','createBuffer',null,(_,args)=>{
      inc('bufferCreated');const n=args[0]?.size;if(Number.isSafeInteger(n)&&n>=0)bufferRequestedBytes+=n;
    });
    wrap(globalThis.GPUDevice?.prototype,'createTexture','createTexture',null,(_,args)=>{
      inc('textureCreated');const d=args[0],s=d?.size;
      const w=s?.width??s?.[0],h=s?.height??s?.[1]??1,depth=s?.depthOrArrayLayers??s?.[2]??1;
      const key=[String(d?.label??'').slice(0,72),d?.format??'?',w??'?',h??'?',depth??'?',d?.sampleCount??1,d?.mipLevelCount??1].join(':');
      if(Object.hasOwn(textureRequests,key)||Object.keys(textureRequests).length<64)textureRequests[key]=(textureRequests[key]??0)+1;
      else inc('textureDescriptorOverflow');
    });
    for(const [klass,name,key] of [
      [globalThis.GPUBuffer,'destroy','bufferDestroy'],[globalThis.GPUTexture,'destroy','textureDestroy'],
      [globalThis.GPUDevice,'createBindGroup','bindGroupCreated'],
      [globalThis.GPUDevice,'createRenderPipeline','renderPipelineCreated'],
      [globalThis.GPUDevice,'createComputePipeline','computePipelineCreated']
    ])wrap(klass?.prototype,name,key,null,()=>inc(key));
    // Capture actual selected mode at change, and successful published serial
    // after the synchronous Rust draw returned (never call into borrowed Wasm).
    document.addEventListener('change',e=>{if(e.target?.id==='lod-mode')record('lod-change')},true);
    document.addEventListener('DOMContentLoaded',()=>{
      try{new MutationObserver(rows=>{
        for(const row of rows)if(row.attributeName==='data-render-serial'&&row.target.id==='gpu')record('gpu-frame-published');
      }).observe(document.documentElement,{subtree:true,attributes:true,attributeFilter:['data-render-serial']})}catch{}
    },{once:true});
    globalThis.__r100TerrainTrace=()=>({schema:1,events:events.slice(),eventCount:index,
      dropped:Math.max(0,index-events.length),hooks:{...hooks},queueCount,resources:totals(),state:state(),
      scope:'requested/described resource creation counts and explicit destroys; not live allocations or VRAM'});
  });
}
async function capture(page){
  let timer;try{return await Promise.race([page.evaluate(()=>({
    trace:globalThis.__r100TerrainTrace?.()??null,
    lifecycle:globalThis.__triaStudioGpuDiagnostics?.()??null})),
    new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('diagnostic capture timed out')),5000)})]);
  }finally{clearTimeout(timer)}
}
function assertNoLoss(x){
  assert(x.trace&&x.lifecycle,'diagnostic hooks unavailable');
  assert.equal(x.trace.hooks.submit,'installed');
  assert(x.trace.queueCount>=1&&x.trace.resources.counts.submitReturned>0,'no actual native submissions');
  assert.equal(x.trace.dropped,0,'bounded trace overflow');
  assert.equal(x.lifecycle.firstLoss,null,'native device loss observed');
  assert.equal(x.lifecycle.firstError,null,'native uncaptured error observed');
  assert.equal(x.lifecycle.deviceCount,1);
  assert.equal(x.lifecycle.callCounts['device-destroy-call']??0,0);
  assert.equal(x.lifecycle.callCounts['gpu-canvas-free-call']??0,0);
  assert.equal(x.lifecycle.callCounts['canvas-unconfigure-call']??0,0);
}
async function save(page,path){
  try{const x=await capture(page);writeFileSync(path,JSON.stringify(x,null,2)+'\n');return x}
  catch(e){writeFileSync(path,JSON.stringify({unavailable:String(e)},null,2)+'\n');return null}
}
module.exports={install,capture,assertNoLoss,save};
