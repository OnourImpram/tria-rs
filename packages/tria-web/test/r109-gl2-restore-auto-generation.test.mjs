// Additive R109 policy acceptance for DEFAULT automatic recovery. Real tracked SDK
// and WASM engine; controlled factory and synthetic EventTarget, not browser/GPU proof.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { GpuRenderer, initTriaSync, TriaEngine, TriaGpuError } from "../src/gpu.ts";
import { GpuRenderer as RawRenderer } from "../wasm/tria_wasm_gpu.js";

before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url))));
const initial = [65,65], resized = [97,51];
const stats = {instances:1,triangles:2,drawCalls:3,shadowDrawCalls:4,residentMeshes:5,residentTextures:6};
const typed = code => error => error instanceof TriaGpuError && error.code===code;
const settled = p => p.then(()=>({ok:true,code:null}),e=>({ok:false,code:e.code,error:e}));
const compact = ({ok,code}) => ({ok,code});
const snapshot = e => ({size:[e.width,e.height],telemetry:e.telemetry(),scene:e.exportSceneJson()});
// Bounded task turns, never sleeps, no unbounded retry/wait.
const flush = async (turns=8) => { for(let i=0;i<turns;i++) await new Promise(r=>setImmediate(r)); };
const errorWith = code => Object.assign(new Error("controlled factory "+code),{code});

class Canvas extends EventTarget {
  width=initial[0];height=initial[1];lost=false;generation=0;events=[];
  getContext(kind){assert.equal(kind,"webgl2");return {isContextLost:()=>this.lost};}
  lose(){
    assert.equal(this.lost,false);this.lost=true;this.generation++;
    const event=new Event("webglcontextlost",{cancelable:true});
    this.dispatchEvent(event);assert(event.defaultPrevented);
    this.events.push(["loss",this.generation]);
  }
  restore(){
    assert(this.lost);this.lost=false;this.dispatchEvent(new Event("webglcontextrestored"));
    this.events.push(["return",this.generation]);
  }
}

function setup(t,{holdSecond=true,failSecond=false}={}) {
  const canvas=new Canvas(),trace=[],handles=[],callbacks=[];
  let release,renderer;
  t.mock.method(RawRenderer,"create",async(target,backend,w,h,samples,shadow)=>{
    assert.equal(target,canvas);assert.equal(backend,"webgl2");assert.equal(samples,1);assert.equal(shadow,0);
    assert.equal(canvas.lost,false,"never open before context return");
    const call=trace.filter(c=>c.op==="open").length+1,gen=canvas.generation;
    trace.push({op:"open",call,gen,size:[w,h]});
    assert(call<=12,"bounded factory guard, retry spin detected");
    if(call===2&&failSecond) throw errorWith("device_unavailable");
    const raw={call,gen,extent:[w,h],frees:0,
      label(){return "WebGL2 test raw "+call;},
      resize(x,y){assert.equal(this.frees,0);trace.push({op:"resize",call,gen,current:canvas.generation,size:[x,y]});this.extent=[x,y];},
      render(){assert.equal(this.frees,0);trace.push({op:"render",call,gen,current:canvas.generation});
        if(canvas.lost||gen!==canvas.generation) throw errorWith("device_lost");
        return Float64Array.of(1,2,3,4,5,6);},
      free(){this.frees++;assert.equal(this.frees,1);trace.push({op:"free",call,gen});}
    };
    handles.push(raw);
    if(call===2&&holdSecond) await new Promise(r=>{release=r;});
    return raw;
  });
  const engine=new TriaEngine(...initial);
  return {canvas,trace,handles,callbacks,engine,
    async open(){renderer=await GpuRenderer.create(canvas,{backend:"webgl2",samples:1,
      // autoRestore omitted deliberately: documented default automatic behavior.
      onLost:e=>callbacks.push({kind:"lost",code:e.code,state:renderer.state}),
      onRestored:()=>callbacks.push({kind:"restored",state:renderer.state,current:canvas.generation,lost:canvas.lost,size:[renderer.width,renderer.height]})});return renderer;},
    deliver(){assert.equal(typeof release,"function");release();},
    count(){return trace.filter(c=>c.op==="open").length;},
    observe(name,phase,outcome){console.log("R109_GL2_AUTO_GENERATION "+JSON.stringify({case:name,phase,outcome:outcome&&compact(outcome),state:renderer.state,error:renderer.error?.code??null,desired:[renderer.width,renderer.height],nativeLost:canvas.lost,generation:canvas.generation,events:canvas.events,callbacks,trace,handles:handles.map(h=>({call:h.call,gen:h.gen,frees:h.frees,extent:h.extent}))}));},
    cleanup(){release?.();renderer?.free();engine.dispose();}
  };
}

async function begin(f) {
  const r=await f.open();assert.deepEqual(r.render(f.engine),stats);
  const before=snapshot(f.engine);
  f.canvas.lose();assert.equal(r.state,"lost");assert.equal(f.count(),1);
  assert.equal(r.render(f.engine),null,"auto waits for browser return");
  f.canvas.restore();assert.equal(r.state,"restoring");assert.equal(f.count(),2);
  const pending=r.restore();assert.equal(r.restore(),pending,"automatic and explicit callers share active promise");
  assert.equal(r.render(f.engine),null);assert.deepEqual(snapshot(f.engine),before);
  return {r,pending: settled(pending),before};
}

for(const returns of [true,false]) {
  const name=returns?"return-before-settle":"held-until-later-return";
  test("R109 auto targeted: "+name,async t=>{
    const f=setup(t);let pending;
    try{
      const {r,pending:p,before}=await begin(f);pending=p;
      f.canvas.lose();r.resize(...resized);
      if(returns) f.canvas.restore();
      assert.equal(f.count(),2,"no parallel native open before older promise drain");
      assert.equal(r.render(f.engine),null);assert.deepEqual(snapshot(f.engine),before);
      f.deliver();const stale=await pending;await flush();
      f.observe(name,"after-stale-drain",stale);
      assert.deepEqual(compact(stale),{ok:false,code:"device_lost"},"original stale promise rejects despite automatic successor");
      assert(f.handles[1].frees===1,"stale native raw freed before successor");
      assert.equal(f.trace.filter(c=>c.op==="resize"&&c.call===2).length,0,"stale raw cannot consume latest extent");
      if(!returns){
        assert.equal(f.count(),2);assert.equal(r.state,"lost");assert.equal(r.error.code,"device_lost");
        assert.equal(r.render(f.engine),null);assert.equal(f.callbacks.filter(c=>c.kind==="restored").length,0);
        f.canvas.restore();await flush();
      }
      assert.equal(f.count(),3,"exactly one new automatic generation opens after return/drain");
      const freeIndex=f.trace.findIndex(c=>c.op==="free"&&c.call===2);
      const openIndex=f.trace.findIndex(c=>c.op==="open"&&c.call===3);
      assert(freeIndex>=0&&openIndex>freeIndex);
      assert.equal(f.handles[2].gen,2);assert.deepEqual(f.handles[2].extent,resized);
      assert.equal(r.state,"ready");assert.equal(r.error,null);
      assert.deepEqual(f.callbacks.filter(c=>c.kind==="restored"),[{kind:"restored",state:"ready",current:2,lost:false,size:resized}]);
      assert.deepEqual(r.render(f.engine),stats);assert.deepEqual(snapshot(f.engine),before);
      await flush();assert.equal(f.count(),3,"automatic drain cannot spin or duplicate successful open");
      f.observe(name,"fresh-auto-ready",{ok:true,code:null});
    }finally{f.cleanup();if(pending)await pending;await flush();}
    assert(f.handles.every(h=>h.frees===1));
  });
}

test("R109 auto control: freeing queued successor never resurrects owner",async t=>{
  const f=setup(t);let pending,replacement;
  try{
    const {r,pending:p}=await begin(f);pending=p;
    f.canvas.lose();f.canvas.restore();r.free();
    await assert.rejects(GpuRenderer.create(f.canvas,{backend:"webgl2",samples:1}),typed("canvas_in_use"));
    f.deliver();const done=await pending;await flush();
    f.observe("free-queued","drained",done);
    assert.deepEqual(compact(done),{ok:false,code:"freed"});assert.equal(r.state,"freed");assert.equal(f.count(),2);
    assert(f.handles.every(h=>h.frees===1));assert.equal(f.callbacks.filter(c=>c.kind==="restored").length,0);
    replacement=await GpuRenderer.create(f.canvas,{backend:"webgl2",samples:1});
    await flush();assert.equal(f.count(),3);r.free();
    await assert.rejects(GpuRenderer.create(f.canvas,{backend:"webgl2",samples:1}),typed("canvas_in_use"));
    assert.deepEqual(replacement.render(f.engine),stats);
  }finally{replacement?.free();f.cleanup();if(pending)await pending;await flush();}
  assert(f.handles.every(h=>h.frees===1));
});

test("R109 auto control: unrelated open failure is not a generation retry loop",async t=>{
  const f=setup(t,{holdSecond:false,failSecond:true});
  try{
    const r=await f.open();f.canvas.lose();f.canvas.restore();const pending=settled(r.restore());
    const done=await pending;await flush(16);f.observe("open-failure-no-spin","drained",done);
    assert.deepEqual(compact(done),{ok:false,code:"device_unavailable"});assert.equal(f.count(),2);assert.equal(r.state,"lost");
    assert.throws(()=>r.render(f.engine),typed("device_unavailable"));assert.equal(f.callbacks.filter(c=>c.kind==="restored").length,0);
    // Explicit user retry remains available even after an unrelated failure.
    await r.restore();await flush();assert.equal(f.count(),3);assert.equal(r.state,"ready");
    assert.deepEqual(r.render(f.engine),stats);
  }finally{f.cleanup();await flush();}
  assert(f.handles.every(h=>h.frees===1));
});

test("R109 auto control: existing consecutive ready-loss budget stays bounded",async t=>{
  const f=setup(t,{holdSecond:false});
  try{
    const r=await f.open();
    for(let i=1;i<=3;i++){
      f.canvas.lose();f.canvas.restore();await flush();
      assert.equal(f.count(),i+1);assert.equal(r.state,"ready");
    }
    // No successful frames between these losses: MAX_LOSSES=3 is exhausted.
    f.canvas.lose();f.canvas.restore();await flush(16);
    f.observe("budget","fourth-return",{ok:false,code:r.error?.code});
    assert.equal(f.count(),4);assert.equal(r.state,"lost");assert.throws(()=>r.render(f.engine),typed("device_lost"));
    assert.equal(f.callbacks.filter(c=>c.kind==="restored").length,3);
    await r.restore();assert.equal(f.count(),5);assert.equal(r.state,"ready");assert.deepEqual(r.render(f.engine),stats);
  }finally{f.cleanup();await flush();}
  assert(f.handles.every(h=>h.frees===1));
});
