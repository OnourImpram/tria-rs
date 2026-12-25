// Self-contained test-only page hook; serializable by Playwright. No extra device,
// adapter or queue commands. Render-pipeline use is observed ONLY in untimed
// pre/post captures, and the creation observers are removed before steady trials.
export function installSameSceneObservers(scope=globalThis){
  const identity=new WeakMap(),configs=new WeakMap(),lost=new WeakMap(),errors=new WeakMap(),pipelineSamples=new WeakMap();
  const adapterKeys=['vendor','architecture','device','description','isFallbackAdapter'];
  let nextDevice=0,nextConfig=0,active=null,pipelineRestores=[];
  const setupRestores=[];
  function wrap(proto,name,make){
    const descriptor=proto&&Object.getOwnPropertyDescriptor(proto,name);
    if(!descriptor||typeof descriptor.value!=='function')return null;
    const wrapped=make(descriptor.value);
    try{Object.defineProperty(proto,name,{...descriptor,value:wrapped});}
    catch{return null;}
    return ()=>{
      // Do not overwrite a replacement installed by another caller.
      if(Object.getOwnPropertyDescriptor(proto,name)?.value!==wrapped)return false;
      try{Object.defineProperty(proto,name,descriptor);return true;}catch{return false;}
    };
  }
  function keep(list,restore){if(restore)list.push(restore);}
  keep(setupRestores,wrap(scope.GPUAdapter?.prototype,'requestDevice',original=>function(...args){
    let adapter=null;
    try{const info=this.info;adapter=Object.fromEntries(adapterKeys.map(k=>[k,info?.[k]??null]));}catch{/* Unknown identity fails acceptance. */}
    const native=Reflect.apply(original,this,args);
    // Register before returning the native promise; do not change its identity
    // or swallow its failure.
    native.then(device=>{
      try{
        if(identity.has(device))return;
        identity.set(device,{deviceId:++nextDevice,adapter});
        const list=[];errors.set(device,list);
        device.lost.then(v=>lost.set(device,{reason:v.reason,message:v.message}),e=>lost.set(device,{message:String(e)}));
        device.addEventListener('uncapturederror',e=>{if(list.length<16)list.push(e.error?.message??'uncaptured GPU error');});
      }catch{/* Missing evidence later fails the gate. */}
    },()=>{});
    return native;
  }));
  keep(setupRestores,wrap(scope.GPUCanvasContext?.prototype,'configure',original=>function(...args){
    const result=Reflect.apply(original,this,args),configuration=args[0];
    configs.set(this,{device:configuration.device,format:configuration.format,configurationId:++nextConfig});
    return result;
  }));
  keep(setupRestores,wrap(scope.GPUCanvasContext?.prototype,'unconfigure',original=>function(...args){
    const result=Reflect.apply(original,this,args);configs.delete(this);return result;
  }));
  function enablePipelines(){
    if(pipelineRestores.length)return;
    const proto=scope.GPUDevice?.prototype;
    keep(pipelineRestores,wrap(proto,'createRenderPipeline',original=>function(...args){
      const pipeline=Reflect.apply(original,this,args),descriptor=args[0];
      pipelineSamples.set(pipeline,{count:descriptor?.multisample?.count??1,deviceId:identity.get(this)?.deviceId??null});
      return pipeline;
    }));
    keep(pipelineRestores,wrap(proto,'createRenderPipelineAsync',original=>function(...args){
      const count=args[0]?.multisample?.count??1,deviceId=identity.get(this)?.deviceId??null,native=Reflect.apply(original,this,args);
      native.then(pipeline=>{try{pipelineSamples.set(pipeline,{count,deviceId});}catch{}},()=>{});
      return native;
    }));
  }
  function disablePipelines(){
    let restored=true;
    for(const restore of pipelineRestores.reverse())if(!restore())restored=false;
    pipelineRestores=[];
    return restored;
  }
  enablePipelines();
  scope.sameSceneBeginSamples=id=>{
    if(active)throw Error('overlapping pipeline observations');
    enablePipelines();
    const context=scope.document.getElementById(id)?.getContext('webgpu');
    const targetId=identity.get(configuration(context)?.device)?.deviceId??null;
    const state={counts:new Set(),calls:0,unknown:targetId===null?1:0,restore:null,bundleRestore:null};
    active=state;
    state.restore=wrap(scope.GPURenderPassEncoder?.prototype,'setPipeline',original=>function(...args){
      const result=Reflect.apply(original,this,args),pipeline=args[0];
      state.calls++;
      const info=pipelineSamples.get(pipeline),count=info?.count;
      if(targetId!==null&&info?.deviceId===targetId&&Number.isSafeInteger(count)&&count>0)state.counts.add(count);else state.unknown++;
      return result;
    });
    if(!state.restore)state.unknown++;
    // A render bundle can use a pipeline without calling pass.setPipeline.
    // Until bundle provenance is recorded, any execution is unverified rather
    // than silently accepting the sample count of a later fullscreen pass.
    const passProto=scope.GPURenderPassEncoder?.prototype;
    if(typeof passProto?.executeBundles==='function'){
      state.bundleRestore=wrap(passProto,'executeBundles',original=>function(...args){
        const result=Reflect.apply(original,this,args);state.unknown++;return result;
      });
      if(!state.bundleRestore)state.unknown++;
    }
  };
  scope.sameSceneEndSamples=()=>{
    if(!active)throw Error('missing pipeline observation');
    const state=active;active=null;
    if(state.restore&&!state.restore())state.unknown++;
    if(state.bundleRestore&&!state.bundleRestore())state.unknown++;
    return {counts:Array.from(state.counts).sort((a,b)=>a-b),calls:state.calls,unknown:state.unknown};
  };
  scope.sameSceneDisablePipelineObservers=disablePipelines;
  scope.sameSceneRestoreObservers=()=>{
    try{if(active)scope.sameSceneEndSamples();}
    finally{
      disablePipelines();
      for(const restore of setupRestores.reverse())restore();
      setupRestores.length=0;
    }
  };
  function configuration(context){
    // A present getter returning null means unconfigured, not permission to
    // reuse the old observer entry. Only an absent getter uses the observer.
    return typeof context?.getConfiguration==='function'?context.getConfiguration():configs.get(context);
  }
  scope.sameSceneFence=async id=>{
    const canvas=scope.document.getElementById(id),context=canvas?.getContext('webgpu'),configured=configuration(context),device=configured?.device;
    if(!device?.queue?.onSubmittedWorkDone)throw Error('no actual configured WebGPU queue');
    const before=configs.get(context);
    let timer,completedAt;
    const fenceStartedAt=scope.performance.now();
    try{
      await Promise.race([device.queue.onSubmittedWorkDone(),new Promise((_,reject)=>{timer=scope.setTimeout(()=>reject(Error('native WebGPU queue fence timed out')),60000);})]);
      completedAt=scope.performance.now();
    }finally{scope.clearTimeout(timer);}
    if(lost.has(device)||errors.get(device)?.length)throw Error('WebGPU error: '+JSON.stringify({lost:lost.get(device),errors:errors.get(device)}));
    const after=configs.get(context),actual=configuration(context),info=identity.get(device),box=canvas.getBoundingClientRect();
    const same=before&&before===after&&after.device===device&&actual?.device===device&&actual?.format===after.format;
    return {fenceStartedAt,completedAt,device:{
      adapter:info?.adapter??null,deviceId:info?.deviceId??null,configurationId:same?after.configurationId:null,
      deviceLabel:device.label||null,format:same?actual.format:null,features:Array.from(device.features).sort(),
      canvasPhysical:[canvas.width,canvas.height],canvasCss:[box.width,box.height],devicePixelRatio:scope.devicePixelRatio,
      visible:!scope.document.hidden&&!canvas.hidden&&box.width>0&&box.height>0}};
  };
}
