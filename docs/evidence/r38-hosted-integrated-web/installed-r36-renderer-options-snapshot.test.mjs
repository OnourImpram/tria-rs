// R36 fixed creation choices: real SDK owners, fake native factory and events.
// Does not claim physical GPU or actual browser loss; the separate fixture does.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {before,test} from "node:test";
import {GpuRenderer,initTriaSync,TriaEngine} from "@tria-rs/web/gpu";
import {GpuRenderer as RawRenderer} from "@tria-rs/web/wasm/tria_wasm_gpu.js";

before(()=>initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm")))));
const choices=["backend","samples","shadowMapSize","autoRestore","onLost","onRestored"];
const stats={instances:1,triangles:2,drawCalls:3,shadowDrawCalls:4,residentMeshes:5,residentTextures:6};
class Canvas extends EventTarget {
  width=65;
  height=65;
  lost=false;
  context={isContextLost:()=>this.lost};
  getContext(kind){assert.equal(kind,"webgl2");return this.context;}
}
function inherited(values){
  const counts=Object.fromEntries(choices.map(k=>[k,0])),proto={};
  for(const key of choices)Object.defineProperty(proto,key,{
    get(){counts[key]++;return values[key];},set(v){values[key]=v;},enumerable:true,
  });
  const options=Object.create(proto);
  return {options,counts,assertReads(n){assert.deepEqual(counts,Object.fromEntries(choices.map(k=>[k,n])));}};
}
function defer(){
  let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});
  return {promise,resolve,reject};
}
function factory(t,admit){
  const calls=[],handles=[];
  t.mock.method(RawRenderer,"create",(target,backend,width,height,samples,shadowMapSize)=>{
    assert.ok(target instanceof Canvas);assert.deepEqual([width,height],[65,65]);
    const call={target,backend,samples,shadowMapSize};calls.push(call);
    let freed=false;
    const raw={label:()=>backend==="webgl2"?"WebGL2 · 1× MSAA (test-only)":"WebGPU (test-only)",
      free(){assert.equal(freed,false,"exactly once free");freed=true;},
      get freed(){return freed;},resize(){assert.fail("same extent must not need resize");},
      render(){assert.equal(freed,false);return Float64Array.of(1,2,3,4,5,6);}};
    const result=admit(call,calls.length,raw);
    // Promise rejection before returning a raw renderer exposes no live handle.
    return Promise.resolve(result).then(handle=>{handles.push(handle);return handle;});
  });
  return {calls,handles};
}
function lost(canvas,renderer){
  canvas.lost=true;const event=new Event("webglcontextlost",{cancelable:true});
  canvas.dispatchEvent(event);
  assert.equal(event.defaultPrevented,true);assert.equal(renderer.state,"lost");assert.equal(renderer.error?.code,"device_lost");
}
function returned(canvas){
  canvas.lost=false;canvas.dispatchEvent(new Event("webglcontextrestored"));
}

test("GPU creation choices snapshot inherited reads before pending open and independent owner reuse",{timeout:10000},async t=>{
  const ca=new Canvas(),cb=new Canvas(),gate=defer(),bReady=defer(),callbacks=[];
  const vals={backend:"webgl2",samples:1,shadowMapSize:32,autoRestore:false,
    onLost:e=>callbacks.push("A:lost:"+e.code),onRestored:()=>callbacks.push("A:restored")};
  const {options,assertReads}=inherited(vals);
  const f=factory(t,(_call,n,raw)=>n===1?gate.promise.then(()=>raw):raw);
  let a,b;const engine=new TriaEngine(65,65);
  try{
    const pending=GpuRenderer.create(ca,options);
    assert.deepEqual(f.calls,[{target:ca,backend:"webgl2",samples:1,shadowMapSize:32}]);
    assertReads(1);
    // Reuse while the first actual SDK open is pending. Inherited getters and
    // setters are deliberate; explicit property reads must not become spread.
    options.samples=4;options.shadowMapSize=64;options.autoRestore=true;
    options.onLost=e=>callbacks.push("B:lost:"+e.code);
    options.onRestored=()=>{callbacks.push("B:restored");bReady.resolve();};
    gate.resolve();a=await pending;
    b=await GpuRenderer.create(cb,options);
    assertReads(2);assert.equal(Object.isFrozen(options),false);
    assert.deepEqual(f.calls,[{target:ca,backend:"webgl2",samples:1,shadowMapSize:32},
      {target:cb,backend:"webgl2",samples:4,shadowMapSize:64}]);
    assert.deepEqual(a.render(engine),stats);assert.deepEqual(b.render(engine),stats);
    lost(ca,a);assert.equal(b.state,"ready");assert.deepEqual(callbacks,["A:lost:device_lost"]);
    returned(ca);assert.equal(a.state,"lost","original explicit manual policy");
    assert.equal(f.calls.length,2);
    await a.restore();
    assert.equal(a.state,"ready");assert.equal(b.state,"ready");assert.deepEqual(a.render(engine),stats);
    assert.deepEqual(f.calls[2],{target:ca,backend:"webgl2",samples:1,shadowMapSize:32});
    assert.deepEqual(callbacks,["A:lost:device_lost","A:restored"]);
    lost(cb,b);assert.equal(a.state,"ready");
    returned(cb);assert.equal(b.state,"restoring","B must automatically start");
    await bReady.promise;assert.equal(b.state,"ready");assert.deepEqual(b.render(engine),stats);assert.equal(a.state,"ready");
    assert.deepEqual(f.calls[3],{target:cb,backend:"webgl2",samples:4,shadowMapSize:64});
    assert.deepEqual(callbacks,["A:lost:device_lost","A:restored","B:lost:device_lost","B:restored"]);
    assertReads(2);options.shadowMapSize=128;assert.equal(vals.shadowMapSize,128,"caller remains mutable");
  }finally{a?.free();b?.free();engine.dispose();}
  assert.ok(f.handles.length===4&&f.handles.every(h=>h.freed));
});

test("GPU default choices and callbacks snapshot before asynchronous automatic backend fallback",{timeout:10000},async t=>{
  const c=new Canvas(),webgpu=defer(),ready=defer(),callbacks=[];
  const vals={backend:undefined,samples:undefined,shadowMapSize:undefined,autoRestore:undefined,
    onLost:e=>callbacks.push("original:lost:"+e.code),
    onRestored:()=>{callbacks.push("original:restored");ready.resolve();}};
  const {options,assertReads}=inherited(vals);
  const f=factory(t,(_call,n,raw)=>n===1?webgpu.promise:raw);
  let renderer;const engine=new TriaEngine(65,65);
  try{
    const pending=GpuRenderer.create(c,options);
    assert.deepEqual(f.calls,[{target:c,backend:"webgpu",samples:4,shadowMapSize:0}]);
    assertReads(1);
    options.backend="webgl2";options.samples=1;options.shadowMapSize=128;options.autoRestore=false;
    options.onLost=()=>callbacks.push("replacement:lost");options.onRestored=()=>callbacks.push("replacement:restored");
    webgpu.reject(Object.assign(new Error("test adapter unavailable"),{code:"no_adapter"}));
    renderer=await pending;
    assert.equal(renderer.backend,"webgl2");assert.equal(renderer.fallbackReason?.code,"no_adapter");
    assert.deepEqual(f.calls[1],{target:c,backend:"webgl2",samples:4,shadowMapSize:0},"fallback still uses creation defaults");
    assertReads(1);assert.equal(Object.isFrozen(options),false);
    lost(c,renderer);assert.deepEqual(callbacks,["original:lost:device_lost"]);
    returned(c);assert.equal(renderer.state,"restoring","original undefined autoRestore keeps default true");
    await ready.promise;assert.equal(renderer.state,"ready");assert.deepEqual(renderer.render(engine),stats);
    assert.deepEqual(f.calls[2],{target:c,backend:"webgl2",samples:4,shadowMapSize:0});
    assert.deepEqual(callbacks,["original:lost:device_lost","original:restored"]);assertReads(1);
  }finally{renderer?.free();engine.dispose();}
  assert.ok(f.handles.length===2&&f.handles.every(h=>h.freed));
});
