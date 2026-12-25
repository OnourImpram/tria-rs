// R36 dimension-only structural callers, owner-realm style access and legacy
// coordinate methods. Genuine DOM coverage is the separate browser witness.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "@tria-rs/web";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "@tria-rs/web/gpu";

before(() => {
  initBase(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  initAssets(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
});

for (const [entry, Engine] of [["base", BaseEngine], ["assets", AssetEngine]]) {
  test(`R36 ${entry} content-box queries preserve structural and legacy coordinate paths`, () => {
    const engine = new Engine(128, 96);
    try {
      engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fovY: Math.PI / 3 });
      const mesh = engine.geometries.create({ positions: [-.32,-.32,0, .32,-.32,0, 0,.32,0], indices: [0,1,2] });
      const mat = engine.materials.create({ baseColor: [1,0,0,1], unlit: true, doubleSided: true });
      const id = engine.scene.addMesh("center", mesh, mat);
      const center = engine.camera.ray(0,0);
      const hit = engine.pickPixel(64,48);
      assert.equal(hit.nodeId,id);

      // Existing dimension-only callers need no document or CSS context.
      const plain = { clientWidth:64, clientHeight:48 };
      assert.deepEqual(engine.camera.rayAt(32,24,plain),center);
      assert.deepEqual(engine.pickPixel(32,24,plain),hit);
      assert.equal(engine.camera.rayAt(0,0,{clientWidth:0,clientHeight:48}),null);
      assert.equal(engine.pickPixel(0,0,{clientWidth:NaN,clientHeight:48}),null);

      // Simulated owner realm: no global style lookup, no layout cache.
      // These are structural mocks; the actual browser witness proves layout.
      const calls = [];
      const view = {
        getComputedStyle(element) {
          assert.equal(this,view);
          calls.push(element);
          return { paddingLeft:"16px", paddingRight:"16px", paddingTop:"24px", paddingBottom:"24px" };
        },
      };
      const padded = { nodeType:1, ownerDocument:{defaultView:view}, clientWidth:96, clientHeight:96 };
      const zero = { ...padded, clientWidth:32 };
      assert.deepEqual(engine.camera.rayAt(32,24,padded),center);
      assert.deepEqual(engine.pickPixel(32,24,padded),hit);
      assert.equal(engine.pickPixel(64,24,padded),null);
      assert.deepEqual(engine.camera.rayAt(-8,60,padded),engine.camera.rayAt(-16,120));
      assert.equal(engine.camera.rayAt(0,24,zero),null);
      assert.equal(engine.pickPixel(0,24,zero),null);
      assert.deepEqual(calls,[padded,padded,padded,padded,zero,zero]);

      // The legacy projection/raycast pair still uses the client box,
      // including CSS padding. It must not invoke the new style helper.
      const projected = engine.camera.toScreen([0,0,0],padded);
      assert.equal(projected.x,48);
      assert.equal(projected.y,48);
      assert.equal(engine.pickAt(projected.x,projected.y,padded)?.nodeId,id);
      assert.equal(calls.length,6);
      assert.deepEqual(engine.pickPixel(64,48),hit);
    } finally {
      engine.dispose();
    }
  });
}
