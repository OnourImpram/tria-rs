import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { initTriaSync, TriaEngine } from "@tria-rs/web";

initTriaSync(readFileSync(new URL(import.meta.resolve(
  "@tria-rs/web/wasm/tria_wasm_bg.wasm"
))));
const engine = new TriaEngine(96, 72);
try {
  const root = engine.scene.addGroup("Group", { position: [2, 0, 0] });
  const red = engine.materials.create({ unlit: true, baseColor: [1, 0, 0, 1] });
  const node = engine.scene.addPrimitive("Child", "box", red, {
    parent: root, position: [1, 2, 3], scale: 0.5,
  });
  assert.equal(engine.scene.getParent(node), root);
  assert.deepEqual(engine.scene.worldPosition(node), [3, 2, 3]);
  engine.scene.setPosition(root, 5, 0, 0);
  const world = engine.scene.worldPosition(node);
  assert.deepEqual(world, [6, 2, 3]);
  console.log(JSON.stringify({ child: engine.scene.getName(node), world }));
} finally {
  engine.dispose();
}
