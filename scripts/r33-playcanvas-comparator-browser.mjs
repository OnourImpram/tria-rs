// Actual independent PlayCanvas loader and WebGPU raster witness.
// No serializer or Tria runtime here: the single external PLY is exact earlier output.
import * as pc from "/playcanvas/index.js";
const require = (ok, message) => { if (!ok) throw new Error(message); };
const errors = [];
let destroying = false;
let device, app, asset, camera;
const canvas = document.querySelector("canvas");
const size = 65;
const expectedRenderer = pc.GSPLAT_RENDERER_RASTER_CPU_SORT;
const point = new pc.Vec3(0,0,0), up = new pc.Vec3(0,1,0);
const eye = p => { camera.setPosition(...p); camera.lookAt(point,up); };
const bounded = async (promise, label, ms = 25000) => {
  let timer;
  try {
    return await Promise.race([promise,new Promise((_,reject)=>{ timer=setTimeout(()=>reject(Error(label+" timed out")),ms); })]);
  } finally { clearTimeout(timer); }
};
const tick = () => new Promise(resolve=>requestAnimationFrame(resolve));
function live(){
  require(!document.hidden && canvas.width===size && canvas.height===size, "hidden or wrong backing size");
  require(device?.isWebGPU && !device.contextLost && device.wgpu, "actual WebGPU lost or unavailable");
  require(app.scene.gsplat.renderer===expectedRenderer && app.scene.gsplat.currentRenderer===expectedRenderer,
    "wrong actual Gaussian raster renderer");
  require(errors.length===0, "GPU error: "+errors.join("; "));
}
async function initialize() {
  require(String(pc.version).startsWith("2.24.3"),"wrong loaded engine version "+pc.version);
  require(window.devicePixelRatio===1,"unexpected device pixel ratio");
  const expected=await (await fetch("/expected.json")).json();
  // Construct the WebGPU class directly: createGraphicsDevice can append a WebGL
  // fallback; this test never requests or creates one.
  device=new pc.WebgpuGraphicsDevice(canvas,{antialias:false,alpha:false});
  await bounded(device.initWebGpu(),"direct WebGPU initialization");
  require(device.isWebGPU && device.wgpu && device.gpuAdapter,"no actual WebGPU device");
  const info=device.gpuAdapter.info;
  const adapter={ vendor:info?.vendor, architecture:info?.architecture, device:info?.device, description:info?.description,
    isFallbackAdapter:info?.isFallbackAdapter ?? device.gpuAdapter.isFallbackAdapter ?? null };
  require(adapter.isFallbackAdapter===true || /swiftshader|llvmpipe|lavapipe|software/i.test(JSON.stringify(adapter)),
    "did not observe software adapter identity: "+JSON.stringify(adapter));
  device.wgpu.addEventListener("uncapturederror", event=>errors.push("uncaptured: "+event.error?.message));
  device.wgpu.lost.then(loss=>{ if(!destroying) errors.push("device lost: "+loss.reason+" "+loss.message); });
  device.on("devicelost",()=>{ if(!destroying) errors.push("engine device lost"); });
  device.maxPixelRatio=1;
  const opts=new pc.AppOptions();
  opts.graphicsDevice=device;
  opts.componentSystems=[pc.RenderComponentSystem,pc.CameraComponentSystem,pc.GSplatComponentSystem];
  opts.resourceHandlers=[pc.TextureHandler,pc.GSplatHandler];
  app=new pc.AppBase(canvas);
  app.init(opts);
  app.setCanvasFillMode(pc.FILLMODE_NONE,size,size);
  app.setCanvasResolution(pc.RESOLUTION_FIXED,size,size);
  app.scene.gsplat.renderer=expectedRenderer;
  require(app.scene.gsplat.currentRenderer===expectedRenderer,"selected raster CPU-sort mode was not installed");
  // Explicit standard asset-loader path; identity entity transform, no engine basis
  // conversion or editor transform. The file's original raw coordinates are intentional.
  asset=new pc.Asset("external-classic","gsplat",{url:location.origin+"/external-classic.ply"},{reorder:false});
  app.assets.add(asset);
  await bounded(new Promise((resolve,reject)=>{
    asset.once("load",resolve);
    asset.once("error", e=>reject(Error("PlayCanvas PLY asset load: "+String(e))));
    app.assets.load(asset);
  }),"independent PLY load");
  const resource=asset.resource;
  require(resource instanceof pc.GSplatResource,"not actual uncompressed GSplatResource");
  require(resource.numSplats===1 && resource.shBands===3 && resource.gsplatData?.numSplats===1 &&
    resource.gsplatData.shBands===3 && !resource.gsplatData.isCompressed,"wrong parsed count/SH resource");
  const row={};
  for(const [name,value] of Object.entries(expected.row)){
    const prop=resource.gsplatData.getProp(name);
    require(prop?.length===1 && Number.isFinite(prop[0]) && prop[0]===value,"changed/missing parsed property "+name);
    row[name]=prop[0];
  }
  require(Object.keys(row).length===62,"unexpected property count");
  const splat=new pc.Entity("one authored Gaussian");
  splat.addComponent("gsplat",{asset,castShadows:false});
  app.root.addChild(splat); // default unified renderer, identity TRS
  require(splat.gsplat.unified && splat.gsplat.resource===resource,"not unified actual imported resource");
  camera=new pc.Entity("fixed perspective witness");
  camera.addComponent("camera",{ clearColor:new pc.Color(0,0,0,1), projection:pc.PROJECTION_PERSPECTIVE,
    toneMapping:pc.TONEMAP_LINEAR,gammaCorrection:pc.GAMMA_SRGB,
    fov:180/Math.PI,horizontalFov:false,nearClip:0.1,farClip:10 });
  app.root.addChild(camera);
  eye([0,0,3]);
  require(camera.camera.fov===180/Math.PI && !camera.camera.horizontalFov &&
    camera.camera.nearClip===0.1 && camera.camera.farClip===10 &&
    camera.camera.toneMapping===pc.TONEMAP_LINEAR && camera.camera.gammaCorrection===pc.GAMMA_SRGB,
    "camera settings not retained");
  app.autoRender=false;
  app.start(); // ticks background sorting; each requested view enables rendering
  live();
  return {engineVersion:pc.version,engineRevision:pc.revision, deviceType:device.deviceType,
    actualIsWebGPU:device.isWebGPU, adapter, renderer:"WebGPU-raster-CPU-sort",
    requestedRenderer:expectedRenderer, resolvedRenderer:app.scene.gsplat.currentRenderer,
    numSplats:resource.numSplats,shBands:resource.shBands,parsedRow:row,plySha256:expected.plySha256,
    viewport:[canvas.width,canvas.height],camera:{verticalFovRadians:1,near:0.1,far:10,
      clear:[0,0,0,1],toneMapping:camera.camera.toneMapping,gammaCorrection:camera.camera.gammaCorrection},
    alphaClipForward:app.scene.gsplat.alphaClipForward, dataFormat:app.scene.gsplat.dataFormat,
    cloudTransform:"identity; no implicit coordinate correction"};
}
async function capture(p) {
  live();
  // Every changed pose must independently observe ready=true/loadingCount=0
  // for this camera in the same frame as a new submission.
  const before=device.submitVersion;
  eye(p);
  let ready=false,readySeen=0, frameEnd, frameStart, frameReady;
  const waiter=new Promise(resolve=>{
    frameStart=()=>{ ready=false; };
    frameReady=(cam,layer,done,loading)=>{
      if(cam===camera.camera && done===true && loading===0){
        ready=true; readySeen++;
      }
    };
    frameEnd=()=>{
      if(!ready || device.submitVersion<=before) return;
      app.autoRender=false;
      app.renderNextFrame=false;
      resolve(device.submitVersion);
    };
    app.on("frameupdate",frameStart);
    app.systems.gsplat.on("frame:ready",frameReady);
    app.on("frameend",frameEnd);
  });
  app.autoRender=true;
  app.renderNextFrame=true;
  let after;
  try { after=await bounded(waiter,"latest ready WebGPU frame "+p); }
  finally {
    app.off("frameupdate",frameStart);
    app.systems.gsplat.off("frame:ready",frameReady);
    app.off("frameend",frameEnd);
    app.autoRender=false;
  }
  require(Number.isInteger(after) && after>before && readySeen>0,"no new actual frame submit");
  await bounded(device.wgpu.queue.onSubmittedWorkDone(),"actual queue completion");
  // Frame stability prior to the independent compositor screenshot.
  await bounded(tick(),"first compositor animation frame");
  await bounded(tick(),"second compositor animation frame");
  live();
  const pos=camera.getPosition();
  require(pos.x===p[0]&&pos.y===p[1]&&pos.z===p[2],"camera changed");
  return {eye:[pos.x,pos.y,pos.z],beforeSubmit:before,afterSubmit:after,readyEvents:readySeen,
    queueCompleted:true,viewport:[canvas.width,canvas.height],resolvedRenderer:app.scene.gsplat.currentRenderer};
}
globalThis.__r33PlayCanvas={
  initialize,capture,
  check:()=>{ live(); return {errors:[...errors],submitVersion:device.submitVersion}; },
  dispose:()=>{ destroying=true; if(app) app.destroy();else device?.destroy(); return [...errors]; }
};
