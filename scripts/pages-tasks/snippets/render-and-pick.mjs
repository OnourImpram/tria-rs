import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { initTriaSync, TriaEngine } from "@tria-rs/web";

initTriaSync(readFileSync(new URL(import.meta.resolve(
  "@tria-rs/web/wasm/tria_wasm_bg.wasm"
))));
const engine = new TriaEngine(96, 72);
try {
  engine.camera.lookAt({ eye: [0, 0, 2], target: [0, 0, 0] });
  const before = Buffer.from(engine.renderCpu());
  const red = engine.materials.create({
    unlit: true, baseColor: [1, 0, 0, 1]
  });
  const ball = engine.scene.addPrimitive("Ball", "sphere", red);
  const after = Buffer.from(engine.renderCpu());
  const hit = engine.pickPixel(48, 36);
  assert.equal(hit?.nodeId, ball);
  assert.notDeepEqual(before, after);
  const i = (36 * 96 + 48) * 4;
  assert.deepEqual([...after.subarray(i, i + 4)], [255, 0, 0, 255]);
  console.log(JSON.stringify({
    hit: engine.scene.getName(hit.nodeId),
    rgba: [...after.subarray(i, i + 4)],
    width: engine.width, height: engine.height
  }));
} finally {
  engine.dispose();
}
