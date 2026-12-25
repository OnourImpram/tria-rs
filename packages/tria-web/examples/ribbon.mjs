// Node 22.18+; run after building the package, or from an installed tarball.
// Fixture: Tria.rs Contributors, MIT OR Apache-2.0 (build_ribbon.py in the repo).
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { initTriaSync, TriaEngine, version } from "@tria-rs/web/gpu";

const [sourcePath, output = "ribbon-output"] = process.argv.slice(2);
if (!sourcePath) {
  console.error("Usage: node ribbon.mjs /path/to/ribbon.glb [output-directory]");
  process.exit(2);
}
const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");
const source = readFileSync(sourcePath);
initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));

// The GPU-capable module is needed for model import. No GPU is initialized.
const engine = new TriaEngine(192, 144);
try {
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  const empty = Buffer.from(engine.renderCpu());
  const model = engine.models.loadGlb(source);
  // The terminal pose contains the whole fixture envelope; keep that camera fixed.
  model.play("Lift and billow", { loop: "once", speed: 0, time: 1 });
  engine.camera.fit(model.root);
  const lift = model.find("Lift");
  const ribbon = model.find("Ribbon");
  if (lift === undefined || ribbon === undefined) throw Error("Expected the Tria ribbon fixture");
  const report = {
    backend: "cpu", version: version(), viewport: [engine.width, engine.height],
    asset: { bytes: source.length, sha256: sha256(source), warnings: model.warnings },
    clip: model.playing, poses: [],
  };
  mkdirSync(output, { recursive: true });
  for (const [time, pixel] of [[0, [78, 95]], [.5, [78, 78]], [1, [108, 72]]]) {
    model.time = time;
    const rgba = Buffer.from(engine.renderCpu());
    const png = engine.exportPng();
    const filename = `ribbon-${time.toFixed(1)}s.png`;
    let changedPixels = 0;
    const min = [engine.width, engine.height], max = [-1, -1];
    for (let i = 0; i < rgba.length; i += 4) {
      if (rgba.subarray(i, i + 4).equals(empty.subarray(i, i + 4))) continue;
      changedPixels++;
      const x = (i / 4) % engine.width, y = Math.floor(i / 4 / engine.width);
      min[0] = Math.min(min[0], x); min[1] = Math.min(min[1], y);
      max[0] = Math.max(max[0], x); max[1] = Math.max(max[1], y);
    }
    // Geometric pixel-center selection, not alpha/compositing selection.
    const hit = engine.pickPixel(...pixel);
    if (!changedPixels || hit?.nodeId !== ribbon) throw Error(`Missing ribbon pose at ${time}s`);
    const offset = (pixel[1] * engine.width + pixel[0]) * 4;
    report.poses.push({
      time: model.time, liftY: engine.scene.worldPosition(lift)[1],
      bounds: engine.scene.worldBounds(model.root), changedPixels, pixelBounds: { min, max },
      pixel, pixelRgba: [...rgba.subarray(offset, offset + 4)],
      hit: { node: engine.scene.getName(hit.nodeId), primitive: hit.primitive },
      image: filename, rgbaSha256: sha256(rgba), pngSha256: sha256(png),
    });
    writeFileSync(join(output, filename), png);
  }
  const json = JSON.stringify(report, null, 2) + "\n";
  writeFileSync(join(output, "witness.json"), json);
  console.log(json.trim());
} finally {
  engine.dispose();
}
