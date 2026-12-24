// A fixture-free, GPU-free first render through the installed CPU SDK.
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { initTriaSync, TriaEngine, version } from "@tria-rs/web";

const output = process.argv[2] ?? "tria-first-output";
const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");
initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
const engine = new TriaEngine(192, 144);
try {
  engine.camera.lookAt({ eye: [0, 0, 1.8], target: [0, 0, 0] });
  engine.lights.setSun([0.5, 0.8, 0.4], [3, 2.8, 2.5]);
  engine.lights.enableStudioIbl(0.6);
  const empty = Buffer.from(engine.renderCpu());
  const copper = engine.materials.create({
    baseColor: [0.85, 0.35, 0.12, 1], metallic: 0.75, roughness: 0.3,
  });
  const sphere = engine.scene.addPrimitive("Copper sphere", "sphere", copper);
  const rgba = Buffer.from(engine.renderCpu());
  const png = engine.exportPng();
  let changedPixels = 0;
  const min = [engine.width, engine.height], max = [-1, -1];
  for (let i = 0; i < rgba.length; i += 4) {
    if (rgba.subarray(i, i + 4).equals(empty.subarray(i, i + 4))) continue;
    changedPixels++;
    const x = (i / 4) % engine.width, y = Math.floor(i / 4 / engine.width);
    min[0] = Math.min(min[0], x); min[1] = Math.min(min[1], y);
    max[0] = Math.max(max[0], x); max[1] = Math.max(max[1], y);
  }
  const pixel = [engine.width / 2, engine.height / 2];
  const hit = engine.pickPixel(...pixel);
  const offset = (pixel[1] * engine.width + pixel[0]) * 4;
  if (!changedPixels || hit?.nodeId !== sphere ||
      rgba.subarray(offset, offset + 4).equals(empty.subarray(offset, offset + 4))) {
    throw new Error("Expected a visible copper sphere at the center");
  }
  const report = {
    backend: "cpu", version: version(), viewport: [engine.width, engine.height],
    image: "first.png", changedPixels, pixelBounds: { min, max }, pixel,
    pixelRgba: [...rgba.subarray(offset, offset + 4)],
    hit: { node: engine.scene.getName(hit.nodeId), primitive: hit.primitive },
    rgbaSha256: sha256(rgba), pngSha256: sha256(png),
  };
  const json = JSON.stringify(report, null, 2) + "\n";
  mkdirSync(output, { recursive: true });
  writeFileSync(join(output, report.image), png);
  writeFileSync(join(output, "witness.json"), json);
  console.log(json.trim());
} finally {
  engine.dispose();
}
