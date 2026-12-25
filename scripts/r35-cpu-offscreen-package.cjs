// Test-only: exact audited R34 npm/runtime identity shared by R35 witnesses.
// The outer helper must verify the whole original archive/member inventory and
// any later TS-only emission. Do not derive expected pins from the test report.
const assert = require("node:assert/strict");
const { readFileSync, realpathSync } = require("node:fs");
const { resolve } = require("node:path");
const { createHash } = require("node:crypto");

const REFERENCE = Object.freeze({
  commit: "ec776386c8eb1feddf6d395c3bf2e114313c3489",
  tree: "727e875c65cb1c00dbc0c08e90f29199ea2930cf",
  buildSource: "9acd33ddf1dc70e30ec867e8e63b1ef7084c8d31",
  freshRun: 51657766098,
  freshJob: 159679240469,
  artifactId: 17798416651,
  zipSha256: "3d4c8cb8f4ac172a8a92ba3b99b57f5c64d833a31a808dd2d75d5b7b1da4441f",
  npmSha256: "18c0a92cb9769fcce483d6dd3d143d493a787ef2e9d5c9c96f6597c38bf8ae15",
  bindingInputs: 208,
  bindingOutputs: 11,
  bindingInputSha256: "893de6b9cb8209093bdd2190688164c87e22f2cebd47f4ad93d652e4e2c13d7a",
  engineBlob: "f829060ba7c6e97f74aacf1c845339ebc311fab2",
  engineJs: "c182d89a0674b70115dde745a25ff745a0795391d5d07aa8b059051ebfc319bb",
  engineDts: "6319876c013b6286100c9efcdf10a858211e2c60366eefb38a2791f535a26691",
});
const IMMUTABLE = Object.freeze({
  "package.json": "ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840",
  "dist/index.d.ts": "4ad11101342b82dfa8b566e3a713ebb730bb22dcbaed96a6fe5ee184c650022a",
  "dist/gpu.d.ts": "58fc57c53ad9648703bd666f386ab4e92f2a848925a72491a655f0316a50559b",
  "dist/index.js": "cd94d5ce8d3df85d4ca290e903635651459d07a5a7f2cb41a64e4a75fa9fc04c",
  "dist/gpu.js": "fda1983dc956e7414a80be13c0336918514c9c6add4f5b646ab797174e7a8dcb",
  "dist/controls.js": "77418399bb0bca65e4a7974326349b69dc65e94199249c371d5af663ddb63000",
  "wasm/tria_wasm.js": "40ffdfd499f22586b2088a3028cee028ffccdcbdc07a38c0d02e217b3d2d4ad9",
  "wasm/tria_wasm_gpu.js": "a6463573f8489a7021f4cd8d53f0bd308d4bb68ed5959d4812132c4d168510a0",
  "wasm/tria_wasm_bg.wasm": "2d62d8ab31233811a8555f84112c0f3555066381a6f4f34c394fb3a3a488c625",
  "wasm/tria_wasm_gpu_bg.wasm": "376374c658ac27248e0d2b3370752ec2d7f969e4ea154812081ce1dd1930d5ff",
  "wasm/BUILD_BINDING.json": "edbcad53f115331d41d42ce6cd57449dfe4311820106648a5097a4e523942760",
  "wasm/SOURCES.sha256": "80a26725148bb211db6dcb4ac1f468342b7edf9bb9a1bdc01f64430ee7f82baf",
});
const digest = bytes => createHash("sha256").update(bytes).digest("hex");

function verifyPackage(path) {
  assert.ok(path, "explicit audited installed/extracted TRIA_PACKAGE_DIR is required");
  const root = realpathSync(path);
  // Baseline pins are fixed. A later independently audited TS-only build may
  // explicitly supply all three corrected engine source/emission identities.
  const keys = ["TRIA_OFFSCREEN_ENGINE_BLOB", "TRIA_OFFSCREEN_ENGINE_JS_SHA256", "TRIA_OFFSCREEN_ENGINE_DTS_SHA256"];
  const supplied = keys.map(k => process.env[k]);
  assert.ok(supplied.every(x => x === undefined) || supplied.every(x => x !== undefined),
    "supply all three corrected source/emission pins together, or none for baseline");
  const [blob, js, dts] = supplied[0] === undefined
    ? [REFERENCE.engineBlob, REFERENCE.engineJs, REFERENCE.engineDts] : supplied;
  assert.match(blob, /^[0-9a-f]{40}$/);
  assert.match(js, /^[0-9a-f]{64}$/);
  assert.match(dts, /^[0-9a-f]{64}$/);
  if (blob === REFERENCE.engineBlob) {
    assert.equal(js, REFERENCE.engineJs);
    assert.equal(dts, REFERENCE.engineDts);
  } else {
    assert.notEqual(dts, REFERENCE.engineDts, "corrected consumer declaration must change");
  }
  const files = {};
  function read(name) {
    const bytes = readFileSync(resolve(root, name));
    files[name] = { bytes: bytes.length, sha256: digest(bytes) };
    return bytes;
  }
  for (const [name, sha] of Object.entries(IMMUTABLE)) {
    read(name);
    assert.equal(files[name].sha256, sha, "immutable package member " + name);
  }
  const source = read("src/engine.ts");
  assert.equal(createHash("sha1").update("blob " + source.length + "\0").update(source).digest("hex"), blob);
  read("dist/engine.js");
  assert.equal(files["dist/engine.js"].sha256, js);
  const declarations = read("dist/engine.d.ts").toString("utf8");
  assert.equal(files["dist/engine.d.ts"].sha256, dts);
  const signatures = declarations.split("\n").filter(line => line.includes("renderToCanvas(")).map(line => line.trim()).filter(line => line.startsWith("renderToCanvas("));
  assert.equal(signatures.length, 1, "expected one public CPU blit declaration");
  if (blob === REFERENCE.engineBlob) assert.equal(signatures[0], "renderToCanvas(canvas: HTMLCanvasElement): void;");
  const binding = JSON.parse(readFileSync(resolve(root, "wasm/BUILD_BINDING.json"), "utf8"));
  assert.equal(binding.schema, "tria-build-input-binding-v1");
  assert.equal(binding.kind, "web");
  assert.equal(binding.mode, "fresh_build");
  assert.equal(binding.inputs.sha256, REFERENCE.bindingInputSha256);
  assert.equal(Object.keys(binding.inputs.files).length, REFERENCE.bindingInputs);
  assert.equal(Object.keys(binding.outputs).length, REFERENCE.bindingOutputs);
  for (const [name, sha] of Object.entries(binding.outputs)) {
    assert.ok(name.startsWith("packages/tria-web/"));
    const relative = name.slice("packages/tria-web/".length);
    const bytes = readFileSync(resolve(root, relative));
    assert.equal(digest(bytes), sha, "bound generated member " + relative);
  }
  const pkg = JSON.parse(readFileSync(resolve(root, "package.json"), "utf8"));
  assert.equal(pkg.name, "@tria-rs/web");
  assert.equal(pkg.version, "1.0.0");
  assert.equal(pkg.exports["."].types, "./dist/index.d.ts");
  assert.equal(pkg.exports["./gpu"].types, "./dist/gpu.d.ts");
  return { root, identity: { reference: REFERENCE, engineBlob: blob, engineJs: js, engineDts: dts,
    publicSignature: signatures[0], files } };
}

module.exports = { REFERENCE, digest, verifyPackage };
