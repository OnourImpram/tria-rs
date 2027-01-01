// R109 test-only release gate: the real SDK owner and WASM engine must never
// publish a replacement opened before a subsequent WebGL2 context loss.
// Only RawRenderer.create is controlled. Context events and native handles here
// are synthetic state-machine witnesses, not browser, GPU or pixel evidence.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { GpuRenderer, initTriaSync, TriaEngine, TriaGpuError } from "../src/gpu.ts";
import { GpuRenderer as RawRenderer } from "../wasm/tria_wasm_gpu.js";

before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url))));

const initial = [65, 65], resized = [97, 51];
const knownStats = {instances:1, triangles:2, drawCalls:3, shadowDrawCalls:4, residentMeshes:5, residentTextures:6};
const typed = code => error => error instanceof TriaGpuError && error.code === code;
const coded = (code, message) => Object.assign(new Error(message), {code});
const desired = renderer => [renderer.width, renderer.height];
const errorInfo = error => ({name: error?.name ?? null, code: error?.code ?? null});
const settled = promise => promise.then(() => ({ok:true, error:null}), error => ({ok:false, error}));
const snapshotEngine = e => ({size:[e.width,e.height], telemetry:e.telemetry(), scene:e.exportSceneJson()});

class Canvas extends EventTarget {
  width = initial[0];
  height = initial[1];
  lost = false;
  generation = 0;
  events = [];
  context = {isContextLost: () => this.lost};
  getContext(kind) { assert.equal(kind, "webgl2"); return this.context; }
  lose() {
    assert.equal(this.lost, false, "fixture must not duplicate the same loss");
    this.lost = true;
    this.generation += 1;
    const event = new Event("webglcontextlost", {cancelable:true});
    this.dispatchEvent(event);
    this.events.push({kind:"loss", generation:this.generation, canceled:event.defaultPrevented});
    assert.equal(event.defaultPrevented, true, "the live SDK owner must allow restoration");
  }
  giveBack() {
    assert.equal(this.lost, true, "fixture must not invent a return without loss");
    this.lost = false;
    this.dispatchEvent(new Event("webglcontextrestored"));
    this.events.push({kind:"return", generation:this.generation});
  }
}

function setup(t) {
  const canvas = new Canvas(), calls = [], callbacks = [], handles = [];
  let renderer, release;
  // The native factory actually opens the second handle immediately while the
  // context is available, but withholds its successful result from the SDK.
  // The stand-in does not reject its create result after the later context loss:
  // this precisely isolates the SDK publication barrier. A stale raw's render
  // is never treated as healthy and its resize records any unwanted entry.
  t.mock.method(RawRenderer, "create", async (target,backend,w,h,samples,shadow) => {
    assert.equal(target,canvas);
    assert.equal(backend,"webgl2");
    assert.equal(samples,1);
    assert.equal(shadow,0);
    assert.equal(canvas.lost,false,"no raw open is possible while context is away");
    const id = handles.length + 1, generation = canvas.generation;
    let extent = [w,h], freeCount = 0;
    const raw = {
      id, generation,
      get extent() { return extent; },
      get freeCount() { return freeCount; },
      label() { return "WebGL2 · 1× (test handle " + id + ")"; },
      resize(w,h) {
        assert.equal(freeCount,0,"do not resize retired handle");
        calls.push({op:"resize", id, generation, size:[w,h], current:canvas.generation});
        extent=[w,h];
      },
      render() {
        assert.equal(freeCount,0,"do not render retired handle");
        calls.push({op:"render",id,generation,current:canvas.generation});
        if(canvas.lost || generation!==canvas.generation) throw coded("device_lost","test stale native handle");
        return extent.includes(0) ? new Float64Array() : Float64Array.of(1,2,3,4,5,6);
      },
      free() {
        freeCount += 1;
        assert.equal(freeCount,1,"temporary raw must be freed exactly once: " + id);
        calls.push({op:"free",id,generation});
      },
    };
    handles.push(raw);
    calls.push({op:"create",id,generation,size:extent.slice()});
    if(id===2) await new Promise(resolve => {release=resolve;});
    return raw;
  });
  const engine = new TriaEngine(...initial);
  const options = {backend:"webgl2",samples:1,autoRestore:false,
    onLost:error=>callbacks.push({kind:"lost",code:error.code,state:renderer.state,desired:desired(renderer)}),
    onRestored:()=>callbacks.push({kind:"restored",state:renderer.state,desired:desired(renderer),nativeLost:canvas.lost})};
  const observe = (caseName, phase, fields = {}) => console.log("R109_GL2_RESTORE_GENERATION " + JSON.stringify({
    case:caseName,phase,state:renderer.state,error:errorInfo(renderer.error),desired:desired(renderer),
    nativeLost:canvas.lost,generation:canvas.generation,events:canvas.events.slice(),callbacks:callbacks.slice(),
    handles:handles.map(h=>({id:h.id,generation:h.generation,extent:h.extent,freeCount:h.freeCount})),
    calls:calls.slice(), ...fields,
  }));
  return {canvas,engine,handles,calls,callbacks,options,observe,
    async open(){renderer=await GpuRenderer.create(canvas,options);return renderer;},
    deliver(){assert.equal(typeof release,"function","replacement opened before publication barrier");release();},
    drain(){release?.();},
    cleanup(){release?.();renderer?.free();engine.dispose();},
  };
}

async function begin(f) {
  const renderer=await f.open();
  assert.equal(renderer.backend,"webgl2");
  assert.equal(renderer.fallbackReason,null);
  assert.equal(renderer.state,"ready");
  assert.deepEqual(renderer.render(f.engine),knownStats);
  const before=snapshotEngine(f.engine);
  f.canvas.lose();
  assert.equal(renderer.state,"lost");
  assert.equal(renderer.error.code,"device_lost");
  assert.equal(f.handles[0].freeCount,1);
  f.canvas.giveBack();
  assert.equal(renderer.state,"lost","manual restore policy must remain manual");
  const pending=renderer.restore();
  const done=settled(pending);
  assert.equal(renderer.restore(),pending,"single-flight restore promise");
  assert.equal(renderer.state,"restoring");
  assert.equal(f.handles.length,2,"second native raw created while context was live");
  assert.equal(f.handles[1].generation,1);
  assert.equal(f.handles[1].freeCount,0);
  assert.equal(renderer.render(f.engine),null,"pending replacement must not draw");
  assert.deepEqual(snapshotEngine(f.engine),before);
  return {renderer,pending,done,before};
}

// Three targeted red candidates each expose only the SDK publication contract.
// The two healthy cases below use the very same fixture and no second loss.
for (const scenario of [
  {name:"second-loss-held",returns:false,queue:false},
  {name:"second-loss-returned",returns:true,queue:false},
  {name:"second-loss-returned-queued-resize",returns:true,queue:true},
]) {
  test("R109 targeted: " + scenario.name, async t=>{
    const f=setup(t);
    let done;
    try {
      const r=await begin(f);done=r.done;
      const {renderer,before}=r;
      f.canvas.lose();
      if(scenario.queue) {
        assert.equal(renderer.resize(...resized),renderer);
        assert.deepEqual(desired(renderer),resized);
        assert.equal(f.calls.some(c=>c.op==="resize"&&c.id===2),false,"pending native raw cannot be resized yet");
      }
      if(scenario.returns) f.canvas.giveBack();
      assert.equal(renderer.state,"restoring","second event must not publish a ready owner");
      assert.equal(renderer.render(f.engine),null,"still pending, no raw draw");
      assert.equal(f.callbacks.filter(c=>c.kind==="restored").length,0);
      const expected=scenario.queue?resized:initial;
      f.deliver();
      const outcome=await done;
      const sameEngine=JSON.stringify(snapshotEngine(f.engine))===JSON.stringify(before);
      f.observe(scenario.name,"stale-settled",{outcome:{ok:outcome.ok,error:errorInfo(outcome.error)},sameEngine});
      // Test contract, not a simulated browser assertion: reject stale
      // publication even when isContextLost() is already false again.
      assert.equal(outcome.ok,false,"stale replacement must reject rather than resolve");
      assert.ok(typed("device_lost")(outcome.error),"stale-generation rejection is typed device_lost");
      assert.equal(renderer.state,"lost");
      assert.equal(renderer.error,outcome.error,"stored rejection is the returned typed error");
      assert.deepEqual(desired(renderer),expected,"latest requested extent survives rejection");
      assert.equal(f.handles[1].freeCount,1,"stale temporary native raw retired exactly once");
      assert.equal(f.calls.some(c=>c.op==="resize"&&c.id===2),false,"must reject stale raw before late resize");
      assert.equal(f.callbacks.filter(c=>c.kind==="restored").length,0,"no false restored notification");
      assert.throws(()=>renderer.render(f.engine),typed("device_lost"));
      assert.deepEqual(snapshotEngine(f.engine),before);
      if(!scenario.returns) {
        await assert.rejects(renderer.restore(),typed("device_lost"));
        assert.equal(f.handles.length,2,"cannot create while context remains lost");
        f.canvas.giveBack();
      }
      await renderer.restore();
      assert.equal(f.handles.length,3);
      assert.equal(f.handles[2].generation,2);
      assert.equal(f.handles[2].freeCount,0);
      assert.deepEqual(f.handles[2].extent,expected);
      assert.equal(renderer.state,"ready");
      assert.equal(renderer.error,null);
      assert.deepEqual(desired(renderer),expected);
      assert.deepEqual(f.callbacks.filter(c=>c.kind==="restored"),[{kind:"restored",state:"ready",desired:expected,nativeLost:false}]);
      assert.deepEqual(renderer.render(f.engine),knownStats);
      f.observe(scenario.name,"fresh-recovery",{sameEngine:JSON.stringify(snapshotEngine(f.engine))===JSON.stringify(before)});
    } finally {
      f.drain();if(done)await done;f.cleanup();
    }
    assert.ok(f.handles.every(h=>h.freeCount===1));
  });
}

for (const queued of [false,true]) {
  const name=queued?"healthy-queued-resize":"healthy-unchanged";
  test("R109 control: " + name,async t=>{
    const f=setup(t);let done;
    try {
      const r=await begin(f);done=r.done;
      if(queued)assert.equal(r.renderer.resize(...resized),r.renderer);
      f.deliver();
      const outcome=await done;
      f.observe(name,"single-loss-settled",{outcome:{ok:outcome.ok,error:errorInfo(outcome.error)}});
      assert.equal(outcome.ok,true);
      assert.equal(r.renderer.state,"ready");
      assert.equal(r.renderer.error,null);
      const expected=queued?resized:initial;
      assert.deepEqual(desired(r.renderer),expected);
      assert.deepEqual(f.handles[1].extent,expected);
      assert.deepEqual(f.calls.filter(c=>c.op==="resize"&&c.id===2),queued?[{op:"resize",id:2,generation:1,size:expected,current:1}]:[]);
      assert.deepEqual(f.callbacks.filter(c=>c.kind==="restored"),[{kind:"restored",state:"ready",desired:expected,nativeLost:false}]);
      assert.deepEqual(r.renderer.render(f.engine),knownStats);
      assert.deepEqual(snapshotEngine(f.engine),r.before);
    }finally{f.drain();if(done)await done;f.cleanup();}
    assert.ok(f.handles.every(h=>h.freeCount===1));
  });
}

test("R109 control: canceled pending restoration cannot release a new owner",async t=>{
  const f=setup(t);let done,replacement;
  try {
    const r=await begin(f);done=r.done;
    f.canvas.lose();f.canvas.giveBack();
    r.renderer.free();
    await assert.rejects(GpuRenderer.create(f.canvas,f.options),typed("canvas_in_use"));
    f.deliver();
    const outcome=await done;
    f.observe("healthy-cancel","cancel-settled",{outcome:{ok:outcome.ok,error:errorInfo(outcome.error)}});
    assert.equal(outcome.ok,false);assert.ok(typed("freed")(outcome.error));
    assert.equal(r.renderer.state,"freed");
    assert.equal(f.handles[1].freeCount,1);
    assert.equal(f.callbacks.filter(c=>c.kind==="restored").length,0);
    replacement=await GpuRenderer.create(f.canvas,{backend:"webgl2",samples:1,autoRestore:false});
    r.renderer.free();
    await assert.rejects(r.renderer.restore(),typed("freed"));
    await assert.rejects(GpuRenderer.create(f.canvas,f.options),typed("canvas_in_use"));
    assert.deepEqual(replacement.render(f.engine),knownStats);
  }finally{f.drain();if(done)await done;replacement?.free();f.cleanup();}
  assert.ok(f.handles.every(h=>h.freeCount===1));
});
