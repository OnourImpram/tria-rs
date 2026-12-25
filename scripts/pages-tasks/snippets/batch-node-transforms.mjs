import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { initTriaSync, TriaEngine } from "@tria-rs/web";

initTriaSync(readFileSync(new URL(import.meta.resolve(
  "@tria-rs/web/wasm/tria_wasm_bg.wasm"
))));
const engine = new TriaEngine(96, 72);
try {
  const left = engine.scene.addGroup("Left");
  const right = engine.scene.addGroup("Right");
  // Ten floats per record: position, quaternion, scale.
  const ids = new Uint32Array([left, right]);
  const records = new Float32Array([
    -2, 1, 0, 0, 0, 0, 1, 1, 1, 1,
     3, 2, 0, 0, 0, 0, 1, 1, 1, 1,
  ]);
  assert.equal(engine.scene.updateTransformsBatch(ids, records), 2);
  const positions = [left, right].map(n => engine.scene.worldPosition(n));
  assert.deepEqual(positions, [[-2, 1, 0], [3, 2, 0]]);
  console.log(JSON.stringify({ updated: 2, positions }));
} finally {
  engine.dispose();
}
