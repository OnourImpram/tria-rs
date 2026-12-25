import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { initTriaSync, TriaEngine } from "@tria-rs/web";

initTriaSync(readFileSync(new URL(import.meta.resolve(
  "@tria-rs/web/wasm/tria_wasm_bg.wasm"
))));
const engine = new TriaEngine(96, 72);
try {
  const shape = engine.geometries.create({
    positions: [0, 0, 0, 1, 0, 0, 0, 1, 0]
  });
  const paint = engine.materials.create({ unlit: true });
  const a = engine.scene.addMesh("A", shape, paint);
  const b = engine.scene.addMesh("B", shape, paint);
  engine.scene.remove(a);
  assert.throws(() => engine.geometries.remove(shape), /still used by 1 node/);
  assert.deepEqual(engine.scene.getGeometries(b), [shape]);
  engine.scene.remove(b);
  engine.geometries.remove(shape);
  engine.materials.remove(paint);
  assert.throws(() => engine.geometries.info(shape), /geometryId/);
  assert.throws(() => engine.materials.get(paint), /materialId/);
  console.log(JSON.stringify({ referenceProtected: true, released: true }));
} finally {
  engine.dispose();
}
