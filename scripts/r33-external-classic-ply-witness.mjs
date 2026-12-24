// Test-only independent SuperSplat Classic writer backend + installed Tria CPU witness.
// No Tria PLY serialization, training model, external asset, browser, or GPU device.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
// Both libraries are already installed from verified local tarballs. Any
// fetch attempt inside this serializer/CPU test is an error, not an implicit
// model/CDN request. This is a Fetch API guard, not a full process sandbox.
globalThis.fetch = async () => { throw Error("unexpected network Fetch in external PLY witness"); };
const {
  Column, DataTable, Transform, dataTableToChunkSource,
  createChunkDataPool, MemoryFileSystem, writeSource,
} = await import("@playcanvas/splat-transform");
const { initTriaSync, TriaEngine } = await import("@tria-rs/web/gpu");

const output = resolve(process.argv[2]);
mkdirSync(output, { recursive: true });
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const readJson = path => JSON.parse(readFileSync(path, "utf8"));
const close = (a, b, eps = 1e-5) =>
  assert.ok(Math.abs(a - b) <= eps * Math.max(1, Math.abs(b)), `${a} != ${b}`);
const sdkRoot = dirname(dirname(fileURLToPath(import.meta.resolve("@tria-rs/web/gpu"))));
const exporterRoot = dirname(dirname(fileURLToPath(import.meta.resolve("@playcanvas/splat-transform"))));
const engineRoot = resolve(exporterRoot, "../../playcanvas");
assert.equal(readJson(join(sdkRoot, "package.json")).version, "1.0.0");
assert.equal(readJson(join(exporterRoot, "package.json")).version, "3.13.1");
assert.equal(readJson(join(engineRoot, "package.json")).version, "2.24.3");
const actualWasm = readFileSync(join(sdkRoot, "wasm/tria_wasm_gpu_bg.wasm"));
const actualBinding = readFileSync(join(sdkRoot, "wasm/BUILD_BINDING.json"));
assert.equal(actualWasm.length, 4677249);
assert.equal(sha(actualWasm), "7a371e7c370357aa0b42b904812e70d86c232e68f04c288f098636283966dcaa");
assert.equal(sha(actualBinding), "676dace3db593929f51a324fe3cdf7e5b735f0f6e311f279670624cb3dbf0355");

// Project-owned synthetic numeric row: combine the prior R30 axial SH3
// and prior +45-degree anisotropy controls, with neutral DC to avoid saturation.
// New green x lobe is channel-major index 15+2. The official writer constructs
// the complete file/header/body; there is no input PLY or local PLY serializer.
const props = { x: 0, y: 0, z: 0, f_dc_0: 0, f_dc_1: 0, f_dc_2: 0 };
for (let i = 0; i < 45; i++) props["f_rest_" + i] = 0;
props.f_rest_1 = 0.3;
props.f_rest_11 = 0.1;
props.f_rest_17 = 0.12;
Object.assign(props, {
  opacity: Math.log(9), scale_0: Math.log(0.45), scale_1: Math.log(0.055),
  scale_2: Math.log(0.08), rot_0: Math.cos(Math.PI / 8), rot_1: 0,
  rot_2: 0, rot_3: Math.sin(Math.PI / 8),
});
const columns = Object.entries(props).map(([name, value]) =>
  new Column(name, Float32Array.of(value)));
const table = new DataTable(columns, Transform.PLY);
const source = dataTableToChunkSource(table, 1);
assert.equal(source.meta.numGaussians, 1);
assert.equal(source.meta.shBands, 3);
assert.ok(source.meta.transform.equals(Transform.PLY), "explicit raw PLY-space row");
const pool = createChunkDataPool({ chunkSize: source.meta.chunkSize });
const fs = new MemoryFileSystem();
let ply;
try {
  await writeSource({
    filename: "external-classic.ply", outputFormat: "ply", source, pool,
    options: { plyInriaLayout: true },
  }, fs);
  assert.deepEqual([...fs.results.keys()], ["external-classic.ply"]);
  ply = Buffer.from(fs.results.get("external-classic.ply"));
} finally {
  await source.close();
  pool.destroy();
}
assert.ok(ply.length < 8192);
writeFileSync(join(output, "external-classic.ply"), ply);

// Independent bounded wire read. Validate the actual official writer bytes,
// their 62-field Classic layout, one complete row, and all authored semantics.
const marker = Buffer.from("end_header\n");
const end = ply.indexOf(marker);
assert.ok(end > 0 && end < 8192);
const body = end + marker.length;
const header = ply.subarray(0, body).toString("ascii");
const lines = header.trimEnd().split("\n");
assert.equal(lines[0], "ply");
assert.equal(lines[1], "format binary_little_endian 1.0");
assert.deepEqual(lines.filter(l => l.startsWith("element ")), ["element vertex 1"]);
const names = ["x", "y", "z", "nx", "ny", "nz", "f_dc_0", "f_dc_1", "f_dc_2",
  ...Array.from({ length: 45 }, (_, i) => "f_rest_" + i),
  "opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3"];
assert.deepEqual(lines.filter(l => l.startsWith("property ")), names.map(n => "property float " + n));
assert.equal(names.length, 62);
assert.equal(ply.length - body, 248);
const row = Object.fromEntries(names.map((n, i) => [n, ply.readFloatLE(body + i * 4)]));
assert.ok(Object.values(row).every(Number.isFinite));
assert.deepEqual([row.nx, row.ny, row.nz], [0, 0, 0]);
for (const [n, expected] of Object.entries(props)) {
  if (!n.startsWith("rot_")) close(row[n], expected);
}
const scales = [0, 1, 2].map(i => Math.exp(row["scale_" + i]));
scales.forEach((v, i) => close(v, [0.45, 0.055, 0.08][i]));
const opacity = 1 / (1 + Math.exp(-row.opacity));
close(opacity, 0.9);
let q = [0, 1, 2, 3].map(i => row["rot_" + i]);
const norm = Math.hypot(...q);
close(norm, 1);
q = q.map(v => v / norm);
const expectedQ = [Math.cos(Math.PI / 8), 0, 0, Math.sin(Math.PI / 8)];
assert.ok(Math.abs(q.reduce((n, v, i) => n + v * expectedQ[i], 0)) > 1 - 1e-6);
const [w, x, y, z] = q;
const rotation = [
  [1 - 2 * (y*y + z*z), 2 * (x*y - w*z), 2 * (x*z + w*y)],
  [2 * (x*y + w*z), 1 - 2 * (x*x + z*z), 2 * (y*z - w*x)],
  [2 * (x*z - w*y), 2 * (y*z + w*x), 1 - 2 * (x*x + y*y)],
];
const covariance = rotation.map(a => rotation.map(b =>
  a.reduce((sum, v, k) => sum + v * b[k] * scales[k]**2, 0)));
const expectedCovariance = [
  [0.1027625, 0.0997375, 0],
  [0.0997375, 0.1027625, 0],
  [0, 0, 0.0064],
];
covariance.forEach((a, i) => a.forEach((v, j) => close(v, expectedCovariance[i][j])));
const serialized = {
  scope: "Actual pinned SuperSplat shared uncompressed Classic writer backend (not editor UI)",
  supersplat: { version: "3.10.2", source: "ad944eb8aca6eb0eff8c8e9f0e1848b269761b13" },
  exporter: { version: "3.13.1", source: "6a750f9a468ec3560a86a37d137d4132f6167938" },
  bytes: ply.length, sha256: sha(ply), header, row, scales, opacity, normalizedQuaternion: q,
  covariance, count: 1, shDegree: 3,
};
writeFileSync(join(output, "serializer-receipt.json"), JSON.stringify(serialized, null, 2) + "\n");
console.log("R33_EXTERNAL_SERIALIZER " + JSON.stringify(serialized));

const SIZE = 65;
function measure(rgba) {
  assert.equal(rgba.length, SIZE * SIZE * 4);
  let weight = 0, sx = 0, sy = 0, changed = 0;
  for (let yy = 0; yy < SIZE; yy++) for (let xx = 0; xx < SIZE; xx++) {
    const i = (yy * SIZE + xx) * 4, b = rgba[i + 2];
    assert.equal(rgba[i + 3], 255);
    if (rgba[i] || rgba[i + 1] || b) changed++;
    weight += b; sx += xx*b; sy += yy*b;
  }
  assert.ok(changed > 0 && weight > 0, "nonblank SH-free blue footprint required");
  const cx = sx/weight, cy = sy/weight;
  let vx = 0, vy = 0, xy = 0;
  for (let yy = 0; yy < SIZE; yy++) for (let xx = 0; xx < SIZE; xx++) {
    const b = rgba[(yy * SIZE + xx) * 4 + 2], dx = xx-cx, dy = yy-cy;
    vx += b*dx*dx; vy += b*dy*dy; xy += b*dx*dy;
  }
  vx /= weight; vy /= weight; xy /= weight;
  assert.ok(vx > 0 && vy > 0);
  const i = (32 * SIZE + 32) * 4;
  const center = [...rgba.subarray(i, i+4)];
  assert.ok(center[2] > 50, "bright center required");
  return { center, redBlue: center[0]/center[2], greenBlue: center[1]/center[2],
    changed, centroid: [cx, cy], moments: [vx, xy, vy],
    correlation: xy / Math.sqrt(vx*vy), verticalRatio: vy/vx };
}
initTriaSync(actualWasm);
const e = new TriaEngine(SIZE, SIZE);
const views = [
  { name: "front", eye: [0,0,3], analyticRawColor: [0.278784, 0.5, 0.5] },
  { name: "back", eye: [0,0,-3], analyticRawColor: [0.721216, 0.5, 0.5] },
  { name: "side", eye: [3,0,0], analyticRawColor: [0.5, 0.5586323, 0.5] },
];
const results = [];
try {
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({ toneMap: "linear" });
  assert.equal(e.splats.loadPly(ply,1),1);
  assert.equal(e.splats.shDegree(),3);
  for (const view of views) {
    e.camera.lookAt({ eye: view.eye, target: [0,0,0], up: [0,1,0],
      fovY: 1, near: 0.1, far: 10 });
    assert.equal(e.splats.project(),1);
    assert.equal(e.splats.shDegree(),3);
    assert.equal(e.telemetry().splats,1);
    const rgba = Buffer.from(e.renderCpu());
    const png = Buffer.from(e.exportPng());
    assert.equal(png.subarray(0,8).toString("hex"), "89504e470d0a1a0a");
    writeFileSync(join(output, view.name + ".rgba"), rgba);
    writeFileSync(join(output, view.name + ".png"), png);
    const result = { ...view, projected: 1, degree: 3, ...measure(rgba),
      rgbaSha256: sha(rgba), pngSha256: sha(png) };
    results.push(result);
    console.log("R33_EXTERNAL_TRIA_VIEW " + JSON.stringify(result));
  }
  const [front, back, side] = results;
  assert.ok(front.redBlue + 0.08 < side.redBlue && side.redBlue + 0.08 < back.redBlue,
    "camera-to-splat axial SH3 red order front < side < back");
  assert.ok(Math.abs(front.greenBlue - back.greenBlue) < 0.03 &&
    side.greenBlue > Math.max(front.greenBlue, back.greenBlue) + 0.015,
    "channel-major green degree1 side effect");
  assert.ok(front.correlation < -0.5, "front projected major axis up-right");
  assert.ok(back.correlation > 0.5, "back projected major axis down-right");
  assert.ok(side.verticalRatio > 2, "side major axis approximately vertical");
  const report = { scope: "Actual installed R32 Tria asset-enabled module CPU only",
    artifactSha256: serialized.sha256, moduleSha256: sha(actualWasm),
    bindingSha256: sha(actualBinding), width: SIZE, height: SIZE, results,
    allSemanticAssertionsPassed: true, noGpuRendererCreated: true };
  writeFileSync(join(output,"tria-cpu-receipt.json"), JSON.stringify(report,null,2) + "\n");
  console.log("R33_EXTERNAL_TRIA_CPU_OK " + JSON.stringify(report));
} finally { e.dispose(); }
