import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { initTriaSync, TriaEngine } from "@tria-rs/web/gpu";

// Node CPU renderer, even though asset loading needs the /gpu entry point.
const sourcePath = process.argv[2];
assert(sourcePath, "Pass the Tria repository's ribbon.glb fixture");
initTriaSync(readFileSync(new URL(import.meta.resolve(
  "@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"
))));
const engine = new TriaEngine(96, 72);
try {
  const model = engine.models.loadGlb(readFileSync(sourcePath));
  model.play("Lift and billow", { loop: "once", speed: 0, time: 1 });
  engine.camera.fit(model.root);
  const lift = model.find("Lift");
  assert.notEqual(lift, undefined);
  model.time = 0;
  const first = Buffer.from(engine.renderCpu());
  const y0 = engine.scene.worldPosition(lift)[1];
  model.time = 1;
  const last = Buffer.from(engine.renderCpu());
  const y1 = engine.scene.worldPosition(lift)[1];
  assert.deepEqual([y0, y1], [0, 1]);
  assert.notDeepEqual(first, last);
  console.log(JSON.stringify({ clip: "Lift and billow", heights: [y0, y1] }));
} finally {
  engine.dispose();
}
