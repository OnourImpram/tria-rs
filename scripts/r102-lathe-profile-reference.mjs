// Exact admitted official r188 geometry reference. The archive is supplied by
// the proof runner, never fetched or substituted here.
import { createHash } from "node:crypto";
import { readFileSync, mkdtempSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";

const archive = resolve(process.argv[2] ?? "");
assert.equal(process.argv.length, 3, "supply exact official npm archive");
assert.ok(statSync(archive).isFile());
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const archiveBytes = readFileSync(archive);
assert.equal(archiveBytes.length, 4_490_394);
assert.equal(hash(archiveBytes), "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9");
const files = {
  "src/geometries/LatheGeometry.js": "1ec5f504eab419bf2f614d4171ffd5bac93be3a6bd75e2f0fa2b52011f73e52e",
  "build/three.module.js": "39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
  "build/three.core.js": "d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
  "package.json": "6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
};
const temp = mkdtempSync(join(tmpdir(), "tria-r102-r188-lathe-"));
try {
  // Only literal SHA-pinned official executable module inputs are extracted.
  execFileSync("tar", ["-xzf", archive, "-C", temp, ...Object.keys(files).map(n => "package/" + n)]);
  const pkg = join(temp, "package");
  for (const [name, expected] of Object.entries(files)) {
    assert.equal(hash(readFileSync(join(pkg, name))), expected);
  }
  const metadata = JSON.parse(readFileSync(join(pkg, "package.json"), "utf8"));
  const THREE = await import(pathToFileURL(join(pkg, "build/three.module.js")).href);
  assert.equal(metadata.name, "three");
  assert.equal(metadata.version, "0.188.0");
  assert.equal(THREE.REVISION, "188");
  console.log("R102_LATHE_R188_META " + JSON.stringify({
    version: metadata.version,
    revision: THREE.REVISION,
    archiveBytes: archiveBytes.length,
    archiveSha256: hash(archiveBytes),
    files,
  }));

  const small = 2 ** -24;
  const lip = 2 ** -22;
  const large = 2 ** 64;
  const cases = [
    ["thin-lip", [[1, 0], [1 + lip, 0]]],
    ["tiny-slope", [[small, 0], [2 * small, small]]],
    ["large-slope", [[large, 0], [2 * large, large]]],
    ["tiny-chord", [[1, 0], [1 + lip, lip], [1 + 2 * lip, 2 * lip]]],
  ];
  const view = new DataView(new ArrayBuffer(4));
  const word = x => {
    view.setFloat32(0, x, true);
    return view.getUint32(0, true);
  };
  for (const [name, source] of cases) {
    const profile = source.map(p => p.map(Math.fround));
    const geo = new THREE.LatheGeometry(profile.map(p => new THREE.Vector2(...p)), 8);
    const positions = geo.getAttribute("position");
    const normals = geo.getAttribute("normal");
    const uvs = geo.getAttribute("uv");
    assert.ok(positions.array instanceof Float32Array);
    assert.ok(normals.array instanceof Float32Array);
    assert.ok(uvs.array instanceof Float32Array);
    assert.equal(positions.count, profile.length * 9);
    assert.equal(normals.count, positions.count);
    assert.equal(uvs.count, positions.count);
    assert.equal(geo.index.count, (profile.length - 1) * 8 * 6);
    console.log("R102_LATHE_R188_PROFILE " + JSON.stringify({
      case: name, rings: profile.length, radial: 8,
      words: profile.flat().map(word),
    }));
    for (let j = 0; j < profile.length; ++j) {
      const words = [];
      for (let i = 0; i <= 8; ++i) {
        // Actual Three buffers are angle-major. Only the observation is
        // transposed to logical ring-major for the independent reader.
        const k = i * profile.length + j;
        words.push(...[
          ...positions.array.slice(k * 3, k * 3 + 3),
          ...normals.array.slice(k * 3, k * 3 + 3),
          ...uvs.array.slice(k * 2, k * 2 + 2),
        ].map(word));
      }
      console.log("R102_LATHE_R188_ROW " + JSON.stringify({ case: name, ring: j, words }));
    }
    console.log("R102_LATHE_R188_INDEX " + JSON.stringify({ case: name, words: [...geo.index.array] }));
    geo.dispose();
  }
  console.log("R102_LATHE_R188_DONE cases=4 rings=9 raw_vertices=81");
} finally {
  rmSync(temp, { recursive: true, force: true });
}
