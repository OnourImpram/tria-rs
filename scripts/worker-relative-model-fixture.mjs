// Test-only real module worker fixture, also imported in a normal Window
// for document.baseURI positive control. Never creates a GPU renderer.
import { initTria, TriaEngine, version } from "/dist/gpu.js";

const expect = (condition, message) => { if (!condition) throw Error(message); };
function errorInfo(error) {
  return { name: String(error?.name ?? typeof error), code: error?.code ?? null,
    message: String(error?.message ?? error).slice(0,2048) };
}
export async function scopeInfo() {
  await initTria();
  return { href: globalThis.location.href, windowType: typeof window,
    documentType: typeof document, workerScope: typeof WorkerGlobalScope !== "undefined" &&
      globalThis instanceof WorkerGlobalScope, moduleVersion: version(),
    baseURI: typeof document === "undefined" ? null : document.baseURI,
    hasOffscreenCanvas: typeof OffscreenCanvas === "function",
    hasNavigatorGpu: typeof navigator.gpu !== "undefined", secureContext: globalThis.isSecureContext };
}
export async function nativeCase(spec) {
  const request = new Request(spec.url);
  const response = await fetch(spec.url);
  const bytes = new Uint8Array(await response.arrayBuffer());
  return { ok: response.ok, status: response.status, redirected: response.redirected,
    requestUrl: request.url, responseUrl: response.url, bytes: Array.from(bytes) };
}
function make() {
  const e = new TriaEngine(64,64);
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  // A visible independent prior resource, not part of the model. It is away
  // from center so successful model import turns center blue.
  const paint=e.materials.create({baseColor:[1,0,0,1],unlit:true});
  e.scene.addPrimitive("prior","sphere",paint,[-1.2,0,0],0.5);
  return e;
}
function snapshot(e) {
  const prior=e.scene.find("prior");
  expect(prior!==undefined,"prior sentinel node disappeared");
  const rgba=e.renderCpu(),t=e.telemetry();
  expect(rgba.length===64*64*4,"CPU picture extent");
  return { json:e.exportSceneJson(), rgba:Array.from(rgba), nodes:t.nodes,
    frameCount:t.frame_count, prior: e.scene.getName(prior) };
}
export async function modelCase(spec) {
  const e=make(), progress=[];
  const abort=spec.abort?new AbortController():null;
  if(abort)abort.abort();
  const before=snapshot(e);
  let result;
  try {
    let model;
    try {
      // URL objects and strings exercise both public input forms. Relative
      // strings are deliberately passed verbatim, not pre-resolved here.
      const input=spec.form==="url-object"?new URL(spec.url):spec.url;
      model=await e.models.load(input,{},{
        maxSourceBytes:4096,maxDependencyBytes:4096,maxResourceBytes:4096,
        maxResources:2,concurrency:2,...(abort?{signal:abort.signal}:{}),
        onProgress(p){progress.push({...p});}
      });
    } catch(error) {
      result={ok:false,rejection:errorInfo(error)};
    }
    if(model) {
      const bounds=e.scene.worldBounds(model.root), child=model.find("triangle");
      result={ok:true,model:{name:e.scene.getName(model.root),
        width:bounds.max[0]-bounds.min[0],childName:child===undefined?null:e.scene.getName(child)}};
    }
    expect(result,"missing model load outcome");
    return {...result,progress,before,after:snapshot(e)};
  } finally { e.dispose(); }
}
// A genuine dedicated module Worker has its own global and API base URL.
// This module is served from a nested HTTP path, never a blob or eval URL.
if(typeof WorkerGlobalScope!=="undefined" && globalThis instanceof WorkerGlobalScope){
  const handlers={scope:scopeInfo,native:nativeCase,model:modelCase};
  self.addEventListener("message",async event=>{
    const {serial,kind,spec}=event.data??{};
    try {
      expect(Number.isInteger(serial)&&typeof handlers[kind]==="function","unknown probe command");
      const value=await handlers[kind](spec);
      self.postMessage({serial,ok:true,value});
    } catch(error) { self.postMessage({serial,ok:false,error:errorInfo(error)}); }
  });
}
