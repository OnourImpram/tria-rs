// R40 test-only installed package identity. Final R39 prior actual producer.
// The outer workflow must verify the original fresh archive before installation.
// No runtime build, source import, or assumption of candidate provenance.
const assert = require("node:assert/strict");
const {readFileSync, readdirSync, lstatSync, realpathSync} = require("node:fs");
const {resolve, relative, sep} = require("node:path");
const {createHash} = require("node:crypto");
const REFERENCE = Object.freeze({
  "commit": "1f5a977e8ba2483683a30eb0477fcaf36140da16",
  "tree": "66008101d278b87d60c81bd4cd431864d75f2cb4",
  "source": "04ffe8631f285cbea4fd8d1aba6966dad6e6412f",
  "sourceTree": "4acee80649a232c4eacc0783bcbe9b39323d15ea",
  "helper": "d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723",
  "run": 51703811442,
  "job": 159831301524,
  "artifact": 17816762699,
  "archiveBytes": 4969057,
  "archiveSha256": "59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d",
  "archiveFiles": 227,
  "npmBytes": 2426951,
  "npmSha256": "9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7",
  "reportSha256": "b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655",
  "npmMembers": 65,
  "unpackedBytes": 7522214,
  "bindingSha256": "33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092",
  "bindingInputSha256": "acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "cpuWasm": "53558547f5fa7703bd9942abb3492cd430c6f990449b13bf9817e9187556185c",
  "gpuWasm": "b8ddec1339a747f54088311d371a25c4be2164aa0336ed753f850efa398fa5ee",
  "imagesBlob": "8bdfbd8c2221a47d8bac744d15f50b6eab0e02e1",
  "typesBlob": "bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c"
});
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const gitBlob = b => createHash("sha1").update(Buffer.from("blob "+b.length+"\0")).update(b).digest("hex");
function verifyPackage(packagePath, reportPath) {
  const root=resolve(packagePath);
  assert.equal(realpathSync(root),root,"real non-symlink installed package directory");
  const reportRaw=readFileSync(reportPath);assert.equal(digest(reportRaw),REFERENCE.reportSha256);
  const report=JSON.parse(reportRaw);
  assert.equal(report.name,"@tria-rs/web");assert.equal(report.version,"1.0.0");
  assert.equal(report.archiveBytes,REFERENCE.npmBytes);assert.equal(report.archiveSha256,REFERENCE.npmSha256);
  assert.equal(report.unpackedBytes,REFERENCE.unpackedBytes);assert.equal(report.toolchain.typescript,"Version 6.0.2");
  const expected=new Map(report.files.map(f=>[f.path,{bytes:f.bytes,sha256:f.sha256}]));
  assert.equal(report.files.length,REFERENCE.npmMembers);assert.equal(expected.size,REFERENCE.npmMembers);
  const found=new Map();
  function walk(dir) {
    for(const entry of readdirSync(dir,{withFileTypes:true})) {
      const path=resolve(dir,entry.name);
      assert.ok(path.startsWith(root+sep)&&!entry.isSymbolicLink()&&!lstatSync(path).isSymbolicLink(),"regular installed files only");
      if(entry.isDirectory())walk(path);
      else {
        assert.ok(entry.isFile()&&realpathSync(path)===path);
        const name=relative(root,path).split(sep).join("/"), b=readFileSync(path);
        assert.ok(!found.has(name));const row={bytes:b.length,sha256:digest(b)};
        assert.deepEqual(row,expected.get(name),name);found.set(name,row);
      }
    }
  }
  walk(root);assert.equal(found.size,expected.size);
  assert.deepEqual([...found.keys()].sort(),[...expected.keys()].sort());
  const b=readFileSync(resolve(root,"wasm/BUILD_BINDING.json"));assert.equal(digest(b),REFERENCE.bindingSha256);
  const binding=JSON.parse(b);assert.equal(binding.mode,"fresh_build");assert.equal(binding.inputs.sha256,REFERENCE.bindingInputSha256);
  assert.equal(Object.keys(binding.inputs.files).length,REFERENCE.bindingInputs);assert.equal(Object.keys(binding.outputs).length,REFERENCE.bindingOutputs);
  const sorted=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
  assert.equal(digest(Buffer.from(JSON.stringify(sorted))),REFERENCE.bindingInputSha256);
  for(const [path,sha] of Object.entries(binding.outputs))assert.equal(found.get(path.replace(/^packages\/tria-web\//,""))?.sha256,sha);
  assert.equal(found.get("wasm/tria_wasm_bg.wasm").sha256,REFERENCE.cpuWasm);
  assert.equal(found.get("wasm/tria_wasm_gpu_bg.wasm").sha256,REFERENCE.gpuWasm);
  assert.equal(gitBlob(readFileSync(resolve(root,"src/images.ts"))),REFERENCE.imagesBlob);
  assert.equal(gitBlob(readFileSync(resolve(root,"src/types.ts"))),REFERENCE.typesBlob);
  return {reference:REFERENCE,members:found.size,exactAllBytes:true,files:Object.fromEntries([...found].sort(([a],[b])=>a<b?-1:a>b?1:0))};
}
module.exports={REFERENCE,digest,verifyPackage};
