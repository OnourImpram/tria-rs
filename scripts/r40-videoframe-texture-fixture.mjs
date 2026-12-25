// R40 test-only genuine direct WebCodecs VideoFrame texture inputs.
// Same public SDK APIs in actual window and dedicated module worker. No codec,
// media/network source, external assets, or GPU rendering.
const W=64,H=48;
const OPTIONS={filter:"nearest",wrapU:"clamp",wrapV:"clamp",colorSpace:"linear"};
const ERR="the image has no pixels yet, wait until it is loaded";
const assert=(v,m)=>{if(!v)throw Error(m)};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const errorInfo=e=>({name:String(e?.name),message:String(e?.message??e)});
function canvas(w,h,dom=false) {
  const c=dom?document.createElement("canvas"):new OffscreenCanvas(w,h);
  c.width=w;c.height=h;
  return c;
}
function put(c,bytes) {
  const ctx=c.getContext("2d",{willReadFrequently:true});
  assert(ctx&&ctx.canvas===c,"actual canvas 2D unavailable");
  ctx.putImageData(new ImageData(new Uint8ClampedArray(bytes),c.width,c.height),0,0);
  return c;
}
function read(drawable,w,h) {
  const c=canvas(w,h),ctx=c.getContext("2d",{willReadFrequently:true});
  assert(ctx&&ctx.canvas===c,"native direct 2D unavailable");
  ctx.drawImage(drawable,0,0);
  return {width:w,height:h,data:Array.from(ctx.getImageData(0,0,w,h).data)};
}
function colors(p) {
  return new Set(Array.from({length:p.width*p.height},(_,i)=>p.data.slice(i*4,i*4+4).join(","))).size;
}
function validatePixels(p) {
  assert(p.data.length===p.width*p.height*4&&colors(p)>=2,"independent source nonuniform");
  assert(p.data.every((x,i)=>i%4!==3||x===255),"opaque independent source");
}
const pixels=p=>({width:p.width,height:p.height,data:new Uint8Array(p.data)});
const meta=f=>({real:f instanceof VideoFrame,display:[f.displayWidth,f.displayHeight],coded:[f.codedWidth,f.codedHeight],
  visible:f.visibleRect?{x:f.visibleRect.x,y:f.visibleRect.y,width:f.visibleRect.width,height:f.visibleRect.height}:null,
  timestamp:f.timestamp,widthType:typeof f.width,heightType:typeof f.height});
function renderScene(sdk,source) {
  const e=new sdk.TriaEngine(W,H);
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.1,far:10});
  const geometry=e.geometries.create({positions:[-1,-1,0,1,-1,0,1,1,0,-1,1,0],
    indices:[0,1,2,0,2,3],uvs:[0,1,1,1,1,0,0,0]});
  const tid=e.textures.create(source,OPTIONS);
  const material=e.materials.create({baseColor:[1,1,1,1],unlit:true,doubleSided:true,texture:tid});
  const node=e.scene.addMesh("video quad",geometry,material);
  function active(id) {e.materials.update(material,{texture:id});}
  return {e,tid,material,node,active};
}
function observe(o,id) {
  const e=o.e, rgba=Array.from(e.renderCpu());
  assert(rgba.length===W*H*4,"actual RGBA size");
  const pixel=(x,y)=>rgba.slice(4*(y*W+x),4*(y*W+x)+4);
  const probes=[[20,12],[44,12],[20,36],[44,36]];
  const p=probes.map(([x,y])=>pixel(x,y));
  const picks=probes.map(([x,y])=>e.pickPixel(x,y)?.nodeId??null);
  assert(picks.every(x=>x===o.node),"actual texture quad picks");
  assert(same(pixel(0,0),[0,0,0,255])&&rgba.every((x,i)=>i%4!==3||x===255),"opaque clear/actual alpha");
  const nonblank=Array.from({length:W*H},(_,i)=>rgba.slice(i*4,i*4+3)).filter(c=>c.some(x=>x!==0)).length;
  assert(nonblank>100,"actual non-vacuous raster coverage");
  assert(e.materials.get(o.material).texture===id&&same(e.scene.getMaterials(o.node),[o.material]),"retained material/texture ownership");
  return {id,material:o.material,node:o.node,size:e.textures.size(id),bounds:e.scene.worldBounds(o.node),nodes:e.scene.ids(),
    name:e.scene.getName(o.node),picks,probes:p,nonblank,frame:e.telemetry().frame_count,rgba,scene:e.exportSceneJson()};
}
function sameImage(a,b) {
  return same(a.size,b.size)&&same(a.rgba,b.rgba)&&same(a.probes,b.probes)&&
    a.nonblank===b.nonblank&&same(a.picks,b.picks)&&same(a.bounds,b.bounds)&&a.name===b.name;
}
function unchanged(a,b) {return same({...b,frame:a.frame},a)&&b.frame===a.frame+1;}
function spy(rawClass) {
  const proto=rawClass.prototype, names=["create_texture_with_filter","update_texture"];
  const originals=names.map(n=>Object.getOwnPropertyDescriptor(proto,n));
  assert(originals.every(d=>typeof d?.value==="function"),"exact live raw methods");
  const calls={create:0,update:0};
  for(let i=0;i<names.length;i++) {
    const d=originals[i],key=i===0?"create":"update";
    Object.defineProperty(proto,names[i],{...d,value:function(...args){
      calls[key]++;return Reflect.apply(d.value,this,args);
    }});
  }
  return {calls,deltas(before){return {create:calls.create-before.create,update:calls.update-before.update};},
    restore(){for(let i=0;i<names.length;i++)Object.defineProperty(proto,names[i],originals[i]);}};
}
function attempt(m,fn) {
  const before={...m.calls};
  let value=null,error=null;
  try{value=fn();}catch(e){error=errorInfo(e);}
  return {ok:error===null,value:error?null:value,error,raw:m.deltas(before)};
}
function bounded(p,ms,label) {
  let t;
  return Promise.race([p,new Promise((_,r)=>t=setTimeout(()=>r(Error(label+" timed out")),ms))]).finally(()=>clearTimeout(t));
}
async function realVideo(sdk,all,out) {
  const source=canvas(4,2,true),pattern=[255,0,0,255,255,0,0,255,0,255,0,255,0,255,0,255,
    0,0,255,255,0,0,255,255,255,255,0,255,255,255,0,255];
  put(source,pattern);
  assert(typeof source.captureStream==="function","genuine canvas captureStream unavailable");
  const stream=source.captureStream(20),tracks=stream.getVideoTracks();
  assert(tracks.length===1&&stream.getAudioTracks().length===0,"one actual self-authored video track");
  const video=document.createElement("video");
  video.muted=true;video.playsInline=true;video.width=73;video.height=51;
  video.srcObject=stream;document.body.appendChild(video);
  let timer;
  try {
    timer=setInterval(()=>{put(source,pattern);tracks[0].requestFrame?.();},60);
    await bounded(video.play(),7000,"real video play");
    await new Promise((resolve,reject)=>{const deadline=performance.now()+7000;
      const poll=()=>video.readyState>=2&&video.videoWidth===4&&video.videoHeight===2?resolve():
        performance.now()>=deadline?reject(Error("real current video frame timed out")):setTimeout(poll,20);poll();});
    // Stable authored canvas is still being supplied until cleanup.
    const p=read(video,video.videoWidth,video.videoHeight);validatePixels(p);
    const ref=renderScene(sdk,pixels(p));all.push(ref.e);
    const target=renderScene(sdk,video);all.push(target.e);
    const re=observe(ref,ref.tid),got=observe(target,target.tid);
    assert(sameImage(re,got),"existing HTMLVideoElement actual create matches native PixelSource reference");
    const p2=read(video,video.videoWidth,video.videoHeight);assert(same(p,p2),"stable actual video direct readback");
    target.e.textures.update(target.tid,video);
    const updated=observe(target,target.tid);assert(sameImage(re,updated),"existing video update remains exact");
    out.video={real:video instanceof HTMLVideoElement,readyState:video.readyState,media:[video.videoWidth,video.videoHeight],
      element:[video.width,video.height],trackCount:tracks.length,audioTracks:stream.getAudioTracks().length,
      reference:p,afterCaller:p2,ref:re,created:got,updated};
  }finally{
    clearInterval(timer);video.pause();video.srcObject=null;for(const t of tracks)t.stop();video.remove();
    out.videoCleanup={trackStates:tracks.map(t=>t.readyState),detached:video.srcObject===null&&!video.isConnected};
  }
}
export async function runVideoFrame(entry,scope) {
  const result={entry,scope,ok:false,phase:"capability",errors:[]};
  const all=[];let a,b,closed,m;
  try {
    assert(["cpu","asset-module"].includes(entry)&&["window","worker"].includes(scope),"exact lane");
    const actualWorker=typeof DedicatedWorkerGlobalScope!=="undefined"&&globalThis instanceof DedicatedWorkerGlobalScope;
    const actualWindow=typeof Window!=="undefined"&&globalThis instanceof Window;
    result.runtime={actualWorker,actualWindow,documentType:typeof document,windowType:typeof window,secure:globalThis.isSecureContext===true,
      videoFrame:typeof VideoFrame,offscreen:typeof OffscreenCanvas,imageData:typeof ImageData};
    assert(actualWorker===(scope==="worker")&&actualWindow===(scope==="window")&&result.runtime.secure,"actual secure requested context");
    assert(typeof VideoFrame==="function"&&typeof OffscreenCanvas==="function"&&typeof ImageData==="function","required genuine WebCodecs/2D capability absent");
    const aCanvas=put(canvas(2,2),[255,0,0,255,0,255,0,255,0,0,255,255,255,255,0,255]);
    a=new VideoFrame(aCanvas,{timestamp:10});
    // Raw buffer constructor, no codec: visible 2x2 crop of 4x2 coded data,
    // explicitly displayed as 6x2. Distinguish displayed dimensions.
    const bBytes=new Uint8Array([
      17,17,17,255,255,0,255,255,0,255,255,255,51,51,51,255,
      17,17,17,255,255,255,255,255,255,128,0,255,51,51,51,255]);
    b=new VideoFrame(bBytes,{timestamp:20,format:"RGBA",codedWidth:4,codedHeight:2,
      visibleRect:{x:1,y:0,width:2,height:2},displayWidth:6,displayHeight:2});
    result.metadata=[meta(a),meta(b)];
    assert(result.metadata.every(f=>f.real&&f.widthType==="undefined"&&f.heightType==="undefined"),"actual direct VideoFrame not old width/height input");
    assert(same(result.metadata[0].display,[2,2])&&same(result.metadata[0].coded,[2,2]),"actual first frame dimensions");
    // Chromium may physically normalize the supplied visible crop (actual R40
    // first diagnostic: coded2x2/visible origin0), or retain the original coded
    // 4x2/visible origin1. Both retain the distinct exact 6x2 displayed extent.
    const crop=result.metadata[1];
    const retained=same(crop.coded,[4,2])&&same(crop.visible,{x:1,y:0,width:2,height:2});
    const normalized=same(crop.coded,[2,2])&&same(crop.visible,{x:0,y:0,width:2,height:2});
    assert(same(crop.display,[6,2])&&(retained||normalized),"actual cropped non-coded display extent");
    const pa=read(a,2,2),pb=read(b,6,2);validatePixels(pa);validatePixels(pb);
    result.sources={a:pa,b:pb};
    result.phase="initialize-sdk";
    const sdk=await import(entry==="cpu"?"/dist/index.js":"/dist/gpu.js");
    const raw=await import(entry==="cpu"?"/wasm/tria_wasm.js":"/wasm/tria_wasm_gpu.js");
    await sdk.initTria();result.moduleVersion=sdk.version();
    result.phase="native-pixel-controls";
    const ref=renderScene(sdk,pixels(pa));all.push(ref.e);
    const refA=observe(ref,ref.tid);
    ref.e.textures.update(ref.tid,pixels(pb));const refB=observe(ref,ref.tid);
    assert(!same(refA.rgba,refB.rgba)&&same(refA.size,[2,2])&&same(refB.size,[6,2]),"independent real visible display-resize controls");
    const canvasA=put(canvas(2,2),pa.data),canvasB=put(canvas(6,2),pb.data);
    const oc=renderScene(sdk,canvasA);all.push(oc.e);
    const offA=observe(oc,oc.tid);oc.e.textures.update(oc.tid,canvasB);const offB=observe(oc,oc.tid);
    assert(sameImage(refA,offA)&&sameImage(refB,offB),"prior actual OffscreenCanvas create/update controls");
    result.controls={refA,refB,offA,offB};
    if(scope==="window"){result.phase="native-video-control";await realVideo(sdk,all,result);}
    const target=renderScene(sdk,pixels(pa));all.push(target.e);
    let active=target.tid;
    const initial=observe(target,active);
    assert(sameImage(refA,initial),"prior target texture real reference");
    m=spy(raw.TriaEngine);
    result.phase="direct-create";
    const create=attempt(m,()=>target.e.textures.create(a,OPTIONS));
    assert(same(meta(a),result.metadata[0])&&same(read(a,2,2),pa),"caller frame A remains drawable");
    const afterAttempt=observe(target,active);
    assert(unchanged(initial,afterAttempt),"separate texture admission does not alter live prior scene");
    let directId;
    if(create.ok){
      assert(create.raw.create===1&&create.raw.update===0&&create.value===target.tid+1,"actual one direct frame creation");
      directId=create.value;
    }else{
      assert(same(create.error,{name:"Error",message:ERR})&&same(create.raw,{create:0,update:0}),"only exact pre-native unsupported VideoFrame sizing");
      const fallback=attempt(m,()=>target.e.textures.create(pixels(pa),OPTIONS));
      assert(fallback.ok&&fallback.value===target.tid+1&&same(fallback.raw,{create:1,update:0}),"failed create preserved next valid texture ID");
      directId=fallback.value;create.fallback=fallback;
    }
    active=directId;target.active(active);
    const directA=observe(target,active);assert(sameImage(refA,directA),"real direct or explicit PixelSource fallback reference A");
    result.create={...create,initial,afterAttempt,directA,callerAfter:read(a,2,2),metadataAfter:meta(a)};
    result.phase="direct-update";
    const update=attempt(m,()=>{target.e.textures.update(active,b);return active;});
    assert(same(meta(b),result.metadata[1])&&same(read(b,6,2),pb),"caller frame B remains drawable");
    const directB=observe(target,active);
    if(update.ok)assert(update.value===active&&same(update.raw,{create:0,update:1})&&sameImage(refB,directB),"direct update preserves ID and renders display extent reference B");
    else assert(same(update.error,{name:"Error",message:ERR})&&same(update.raw,{create:0,update:0})&&unchanged(directA,directB),"only exact pre-native unsupported update, prior live texture unchanged");
    result.update={...update,directB,callerAfter:read(b,6,2),metadataAfter:meta(b)};
    result.phase="closed-frame-controls";
    closed=new VideoFrame(aCanvas,{timestamp:30});closed.close();
    const cm=meta(closed);let nativeError=null;
    try{read(closed,2,2);}catch(e){nativeError=errorInfo(e);}
    assert(same(cm.display,[0,0])&&nativeError?.name==="InvalidStateError","actual closed VideoFrame no longer drawable");
    const closedCreate=attempt(m,()=>target.e.textures.create(closed,OPTIONS));
    assert(!closedCreate.ok&&same(closedCreate.error,{name:"Error",message:ERR})&&same(closedCreate.raw,{create:0,update:0}),"closed create rejected before native");
    const closedBefore=observe(target,active);assert(unchanged(directB,closedBefore),"closed create preserved prior actual scene");
    const closedUpdate=attempt(m,()=>{target.e.textures.update(active,closed);return active;});
    assert(!closedUpdate.ok&&same(closedUpdate.error,{name:"Error",message:ERR})&&same(closedUpdate.raw,{create:0,update:0}),"closed update rejected before native");
    const closedAfter=observe(target,active);assert(unchanged(closedBefore,closedAfter),"closed update preserved prior actual scene");
    const next=attempt(m,()=>target.e.textures.create(pixels(pa),OPTIONS));
    assert(next.ok&&next.value===active+1&&same(next.raw,{create:1,update:0}),"closed-frame failures preserved next texture ID");
    result.closed={metadata:cm,nativeError,closedCreate,closedUpdate,closedBefore,closedAfter,next};
    assert(create.ok===update.ok,"mixed direct frame behavior is inconclusive");
    result.classification=create.ok?"no_gap_observed":"confirmed_guarded_red";
    result.ok=true;result.phase="finished";
  }catch(e){result.errors.push(errorInfo(e));}
  finally{
    try{m?.restore();for(const e of all.reverse())e.dispose();}catch(e){result.errors.push(errorInfo(e));}
    const callerClosed=[];
    for(const f of [a,b])if(f){try{f.close();callerClosed.push([f.displayWidth,f.displayHeight]);}catch(e){result.errors.push(errorInfo(e));}}
    result.cleanup={callerClosed,closedControlAlreadyClosed:!!closed};
    if(result.errors.length)result.ok=false;
  }
  return result;
}
if(typeof DedicatedWorkerGlobalScope!=="undefined"&&globalThis instanceof DedicatedWorkerGlobalScope){
  const url=new URL(self.location.href),entry=url.searchParams.get("entry");
  runVideoFrame(entry,"worker").then(result=>self.postMessage(result));
}
