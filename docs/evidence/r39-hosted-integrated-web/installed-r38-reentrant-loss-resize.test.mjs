// R38 reentrant resize admission after typed loss: real SDK owners and WASM
// engine, controlled fake native renderer factory only. The browser fixture
// independently verifies genuine device loss and actual native RGBA.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { GpuRenderer, initTriaSync, TriaEngine, TriaGpuError } from "@tria-rs/web/gpu";
import { GpuRenderer as RawRenderer } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

before(() => initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm")))));

const initial = [65, 65], valid = [70, 60], outer = [97, 65], inner = [81, 49], invalid = [8193, 1];
const coded = (code, message) => Object.assign(new Error(message), { code });
const typed = (code, message) => error => error instanceof TriaGpuError &&
  error.code === code && (message === undefined || error.message === message);
const desired = renderer => [renderer.width, renderer.height];
class Canvas extends EventTarget {
  width = 65;
  height = 65;
  getContext() { assert.fail("SDK should not use WebGL2 for this forced WebGPU test"); }
}

for (const autoRestore of [false, true]) {
  test("WebGPU typed loss resize keeps newer onLost resize during " + (autoRestore ? "automatic" : "manual") + " recovery", async t => {
    const canvas = new Canvas(), calls = [], creates = [], handles = [], callbacks = [];
    let renderer, resolveReplacement;
    let deliver = new Promise(resolve => { resolveReplacement = resolve; });
    function handle(name, width, height) {
      let extent = [width, height], freed = false;
      const raw = {
        get extent() { return extent; },
        get freed() { return freed; },
        label: () => "WebGPU · 1× (test-only)",
        resize(w,h) {
          assert.equal(freed,false,"never enter a freed native handle");
          const size = [w,h];
          calls.push({name, size, state: renderer.state});
          if (w === invalid[0] && h === invalid[1]) throw coded("invalid_size","test native size limit");
          if (name === "original" && w === outer[0] && h === outer[1]) throw coded("device_lost","test typed device loss");
          extent = size;
        },
        render() {
          assert.equal(freed,false);
          return Float64Array.of(1,2,3,4,5,6);
        },
        free() { assert.equal(freed,false,"exactly once native free");freed=true; },
      };
      handles.push(raw);
      return raw;
    }
    t.mock.method(RawRenderer,"create",(target,backend,w,h,samples,shadowSize) => {
      assert.equal(target,canvas);
      assert.equal(backend,"webgpu");
      assert.equal(samples,1);
      assert.equal(shadowSize,0);
      const name = creates.length === 0 ? "original" : "replacement";
      creates.push({name,size:[w,h]});
      const raw = handle(name,w,h);
      return name === "original" ? Promise.resolve(raw) : deliver.then(() => raw);
    });
    const engine = new TriaEngine(...initial);
    try {
      renderer = await GpuRenderer.create(canvas, { backend:"webgpu", samples:1, autoRestore,
        onLost(error) {
          const row = {kind:"lost",code:error.code,state:renderer.state,entry:desired(renderer),inner:null,sameOwner:false};
          callbacks.push(row);
          row.sameOwner = renderer.resize(...inner) === renderer;
          row.inner = desired(renderer);
        },
        onRestored() { callbacks.push({kind:"restored",state:renderer.state,desired:desired(renderer)}); }
      });
      assert.equal(renderer.state,"ready");
      assert.throws(() => renderer.resize(-1,65),typed("invalid_size"));
      assert.equal(calls.length,0,"invalid JS size rejected before native entry");
      assert.throws(() => renderer.resize(...invalid),typed("invalid_size","test native size limit"));
      assert.equal(renderer.state,"ready");
      assert.equal(renderer.error,null);
      assert.deepEqual(desired(renderer),initial);
      assert.deepEqual(handles[0].extent,initial);
      assert.equal(renderer.resize(...valid),renderer);
      assert.deepEqual(desired(renderer),valid);
      assert.equal(renderer.resize(...initial),renderer);
      assert.deepEqual(desired(renderer),initial);

      assert.equal(renderer.resize(...outer),renderer);
      assert.equal(handles[0].freed,true);
      assert.equal(renderer.state,autoRestore ? "restoring" : "lost");
      assert.ok(renderer.error instanceof TriaGpuError);
      assert.equal(renderer.error.code,"device_lost");
      // Both the callback's successful resize and the returned outer call must
      // retain the newer request. No new raw renderer has been published yet.
      assert.deepEqual(callbacks,[{kind:"lost",code:"device_lost",state:autoRestore?"restoring":"lost",
        entry:outer,inner,sameOwner:true}]);
      assert.deepEqual(desired(renderer),inner);
      assert.deepEqual(calls,[
        {name:"original",size:invalid,state:"ready"},
        {name:"original",size:valid,state:"ready"},
        {name:"original",size:initial,state:"ready"},
        {name:"original",size:outer,state:"ready"},
      ]);
      assert.deepEqual(creates,[{name:"original",size:initial},...(autoRestore?[{name:"replacement",size:[0,0]}]:[])]);
      if(autoRestore)assert.equal(renderer.render(engine),null,"staged recovery must not render");
      else assert.throws(() => renderer.render(engine),typed("device_lost"));
      const pending = renderer.restore();
      assert.equal(renderer.state,"restoring");
      assert.equal(creates.length,2,"manual or automatic single-flight restore");
      assert.deepEqual(creates[1],{name:"replacement",size:[0,0]});
      assert.deepEqual(handles[1].extent,[0,0]);
      assert.equal(handles[1].freed,false);
      resolveReplacement();
      await pending;
      assert.equal(renderer.state,"ready");
      assert.equal(renderer.error,null);
      assert.deepEqual(desired(renderer),inner);
      assert.deepEqual(handles[1].extent,inner);
      assert.deepEqual(calls.at(-1),{name:"replacement",size:inner,state:"restoring"});
      assert.equal(calls.length,5,"only latest request configures staged native replacement");
      assert.deepEqual(callbacks.at(-1),{kind:"restored",state:"ready",desired:inner});
      assert.equal(callbacks.length,2);
      assert.deepEqual(renderer.render(engine),{instances:1,triangles:2,drawCalls:3,shadowDrawCalls:4,residentMeshes:5,residentTextures:6});
    } finally {
      // Let a pending mock request drain even if a test assertion fails.
      resolveReplacement();
      const pending = renderer?.state === "restoring" ? renderer.restore() : null;
      renderer?.free();
      if(pending)await pending.catch(() => undefined);
      engine.dispose();
    }
    assert.ok(handles.length===2 && handles.every(raw=>raw.freed));
  });
}
