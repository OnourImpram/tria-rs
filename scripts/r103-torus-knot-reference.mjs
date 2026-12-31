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
  "src/geometries/TorusKnotGeometry.js": "775c6c72fa98302716d5696b5a240859d9036ff91c5a9efce27454bd1a2733c3",
  "build/three.module.js": "39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
  "build/three.core.js": "d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
  "package.json": "6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
};
const temp = mkdtempSync(join(tmpdir(), "tria-r103-r188-knot-"));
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
  console.log("R103_KNOT_R188_META " + JSON.stringify({
    version: metadata.version,
    revision: THREE.REVISION,
    archiveBytes: archiveBytes.length,
    archiveSha256: hash(archiveBytes),
    files,
  }));

  // Compare native and reference phase continuity only; axes, frame phase,
  // and UV conventions are intentionally not declared equivalent.
  const cases = [["p1q8",1,8,512,16,.02],["p1q12",1,12,1024,16,.02],
    ["p1q16",1,16,2048,16,.02],["ordinary-p2q3",2,3,64,8,.2],
    ["ordinary-p3q2",3,2,96,12,.08]];
  const view = new DataView(new ArrayBuffer(4));
  function word(x) { view.setFloat32(0,x,true); return view.getUint32(0,true).toString(16).padStart(8,"0"); }
  for (const [name,p,q,segments,radial,tube] of cases) {
    const geo=new THREE.TorusKnotGeometry(1,Math.fround(tube),segments,radial,p,q);
    const pos=geo.getAttribute("position"),normal=geo.getAttribute("normal"),uv=geo.getAttribute("uv");
    assert.ok(pos.array instanceof Float32Array && normal.array instanceof Float32Array && uv.array instanceof Float32Array);
    const stride=radial+1,count=(segments+1)*stride;
    assert.equal(pos.count,count);assert.equal(normal.count,count);assert.equal(uv.count,count);
    assert.equal(geo.index.count,segments*radial*6);
    console.log(`R103_KNOT_R188_MESH ${name} ${p} ${q} ${segments} ${radial} ${word(tube)}`);
    for(let i=0;i<=segments;i++) {
      const words=[];
      for(let j=0;j<=radial;j++) {const k=i*stride+j;words.push(...normal.array.slice(k*3,k*3+3).map(Number).map(x=>x));}
      console.log(`R103_KNOT_R188_ROW ${name} ${i} ${words.map(word).join(" ")}`);
    }
    geo.dispose();
  }
  console.log("R103_KNOT_R188_DONE cases=5");
} finally { rmSync(temp,{recursive:true,force:true}); }
