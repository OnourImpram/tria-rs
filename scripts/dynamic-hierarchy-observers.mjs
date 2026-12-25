// Separate dynamic-lane test-only page hook, derived from the accepted R44 observer; serializable by Playwright. The original static observer is unchanged. No extra device,
// adapter or queue commands. Render-pipeline use is observed ONLY in untimed
// pre/post captures, and the creation observers are removed before steady trials.
export function installDynamicHierarchyObservers(scope=globalThis){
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
  // Store native descriptor identity for opt-in A/B captures only. An
  // omitted entry point stays unknown; do not infer it from a debug label.
  const descriptorInfo=(descriptor,deviceId)=>({
    count:descriptor?.multisample?.count??1,topology:descriptor?.primitive?.topology??'triangle-list',deviceId,
    vertexEntry:descriptor?.vertex?.entryPoint??null,fragmentEntry:descriptor?.fragment?.entryPoint??null,
    pipelineLabel:descriptor?.label||null,
  });
  function enablePipelines(){
    if(pipelineRestores.length)return;
    const proto=scope.GPUDevice?.prototype;
    keep(pipelineRestores,wrap(proto,'createRenderPipeline',original=>function(...args){
      const pipeline=Reflect.apply(original,this,args),descriptor=args[0];
      pipelineSamples.set(pipeline,descriptorInfo(descriptor,identity.get(this)?.deviceId??null));
      return pipeline;
    }));
    keep(pipelineRestores,wrap(proto,'createRenderPipelineAsync',original=>function(...args){
      const info=descriptorInfo(args[0],identity.get(this)?.deviceId??null),native=Reflect.apply(original,this,args);
      native.then(pipeline=>{try{pipelineSamples.set(pipeline,info);}catch{}},()=>{});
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
  scope.sameSceneBeginSamples=(id,observeDraws=false,observeEntries=false,maxDraws=8)=>{
    if(!Number.isSafeInteger(maxDraws)||maxDraws<1||maxDraws>65)throw Error("bounded dynamic draw cap must be 1..65");
    if(observeEntries&&!observeDraws)throw Error('entry observation requires native draws');
    if(active)throw Error('overlapping pipeline observations');
    enablePipelines();
    const context=scope.document.getElementById(id)?.getContext('webgpu');
    const targetId=identity.get(configuration(context)?.device)?.deviceId??null;
    const state={counts:new Set(),calls:0,unknown:targetId===null?1:0,restore:null,bundleRestore:null};
    if(observeDraws){state.draws=[];state.drawRestores=[];state.bound=new WeakMap();}
    active=state;
    state.restore=wrap(scope.GPURenderPassEncoder?.prototype,'setPipeline',original=>function(...args){
      const result=Reflect.apply(original,this,args),pipeline=args[0];
      state.calls++;
      const info=pipelineSamples.get(pipeline),count=info?.count;
      if(observeDraws)state.bound.set(this,info??null);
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
    // Opt-in official r188 or Tria A/B, capture interval only. Native direct draw arguments
    // independently establish scene geometry vs the output transform triangle.
    // Unknown/indirect/bundled or other-device draws must never be accepted.
    if(observeDraws){
      for(const method of ['drawIndexed','draw']){
        const restore=wrap(passProto,method,original=>function(...args){
          const result=Reflect.apply(original,this,args),info=state.bound.get(this),indexed=method==='drawIndexed';
          // The pinned backend supplies every argument explicitly. Reject
          // WebIDL coercions/defaults rather than infer a different native draw.
          if(!info||info.deviceId!==targetId||state.draws.length>=maxDraws||args.length!==(indexed?5:4)||args.some(v=>!Number.isSafeInteger(v))){state.unknown++;return result;}
          const row={method,count:args[0],instances:args[1],first:args[2],
            ...(indexed?{baseVertex:args[3]}:{}),firstInstance:args[indexed?4:3],
            topology:info.topology,samples:info.count,deviceId:info.deviceId,
            ...(observeEntries?{vertexEntry:info.vertexEntry,fragmentEntry:info.fragmentEntry,pipelineLabel:info.pipelineLabel}:{})};
          state.draws.push(row);return result;
        });
        if(!restore)state.unknown++;else state.drawRestores.push(restore);
      }
      for(const method of ['drawIndirect','drawIndexedIndirect'])if(typeof passProto?.[method]==='function'){
        const restore=wrap(passProto,method,original=>function(...args){const result=Reflect.apply(original,this,args);state.unknown++;return result;});
        if(!restore)state.unknown++;else state.drawRestores.push(restore);
      }
    }
  };
  scope.sameSceneEndSamples=()=>{
    if(!active)throw Error('missing pipeline observation');
    const state=active;active=null;
    if(state.restore&&!state.restore())state.unknown++;
    if(state.bundleRestore&&!state.bundleRestore())state.unknown++;
    if(state.drawRestores)for(const restore of state.drawRestores.reverse())if(!restore())state.unknown++;
    return {counts:Array.from(state.counts).sort((a,b)=>a-b),calls:state.calls,unknown:state.unknown,...(state.draws?{draws:state.draws}:{})};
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
