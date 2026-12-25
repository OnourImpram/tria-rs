import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { initTriaSync, TriaEngine } from "@tria-rs/web";

initTriaSync(readFileSync(new URL(import.meta.resolve(
  "@tria-rs/web/wasm/tria_wasm_bg.wasm"
))));
const engine = new TriaEngine(96, 72);
try {
  const g = engine.geometries;
  const cube = g.primitive("box");
  const original = g.info(cube);
  const outline = g.edges(cube, 0.02);
  const info = g.info(outline);
  assert.equal(info.vertices, 24);
  assert.equal(info.indices, 24);
  assert.deepEqual(g.info(cube), original);
  console.log(JSON.stringify({
    vertices: info.vertices, indices: info.indices,
    bounds: info.bounds
  }));
} finally {
  engine.dispose();
}
