#!/usr/bin/env node
// Existing prebuilt CPU WASM, with no npm, TS or WASM build.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { initSync, TriaEngine } from "../packages/tria-web/wasm/tria_wasm.js";

const size = 65, center = 32, offset = 5;
const coords = [[center, center], [center + offset, center - offset], [center + offset, center + offset]];
initSync({ module: readFileSync(new URL("../packages/tria-web/wasm/tria_wasm_bg.wasm", import.meta.url)) });
const cases = [["isotropic", 0, [0.24, 0.24, 0.08]], ["plus", Math.PI / 4, [0.45, 0.055, 0.08]], ["minus", -Math.PI / 4, [0.45, 0.055, 0.08]]];
const e = new TriaEngine(size, size);
let samples;
try {
  e.set_camera(0, 0, 3, 0, 0, 0, 1, 0.1, 10);
  e.set_clear_color(0, 0, 0, 1);
  e.set_post_process("toneMap", Float64Array.of(5));
  samples = cases.map(([name, angle, scale]) => {
    const packed = Float32Array.of(0, 0, 0, ...scale, 0, 0, Math.sin(angle / 2), Math.cos(angle / 2), 1, 0, 0, 0.9);
    assert.equal(e.load_splats_packed(packed), 1);
    assert.equal(e.project_splats_batch(), 1);
    const rgba = e.render_cpu();
    assert.equal(rgba.length, size * size * 4);
    if (process.env.TRIA_EWA_EVIDENCE_DIR) {
      writeFileSync(join(process.env.TRIA_EWA_EVIDENCE_DIR, "cpu-wasm-" + name + ".rgba"), rgba);
    }
    const pixels = coords.map(([x, y]) => Array.from(rgba.slice((y * size + x) * 4, (y * size + x) * 4 + 4)));
    console.log(JSON.stringify({ backend: "existing CPU WASM", name, coords, pixels }));
    return pixels;
  });
} finally {
  e.free();
}
for (const pixels of samples) {
  assert.ok(pixels[0][0] > 150, "missing central splat");
  assert.ok(pixels.every(p => p[1] <= 2 && p[2] <= 2 && p[3] === 255), "wrong color/background");
}
const [iso, plus, minus] = samples;
assert.ok(iso[1][0] > 80 && Math.abs(iso[1][0] - iso[2][0]) <= 2, "isotropic projected b=0 control");
assert.ok(plus[1][0] > 100 && plus[2][0] <= 5 && minus[2][0] > 100 && minus[1][0] <= 5,
  "PROJECTED_CONIC_Y_UP " + JSON.stringify({plus, minus}));
