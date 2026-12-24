import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, statSync } from "node:fs";
import { join } from "node:path";

export const THREE_PIN=Object.freeze({
  name:"three", version:"0.188.0", revision:"188",
  registry:"https://registry.npmjs.org/three/0.188.0",
  tarball:"https://registry.npmjs.org/three/-/three-0.188.0.tgz",
  integrity:"sha512-GaivmqgAanchd5Jcw3qV2BY6HwWjkJsYDIuG7MHFNAiVFqrJJjgUtZR+wfCNNIfoWb7pFGcI5nywzfeyvCamYg==",
  shasum:"879daea3c8c4236dc03ad440dc9cb06702d70b43",
  tag:"r188", tagObject:"8fdbde6ae66652f1fe0f5017cb3bf19cf41b1c33",
  commit:"ef8cc6431ec0caea30aa9326dcf5d55d83f77391", tree:"82d33590963df3224ce385ce28723865158a741f",
  exporterBlob:"0e39f51964593a4cc9e7a708b52c4a44cc02fc54", exporterBytes:93934,
});
export const sha=(bytes,algorithm="sha256",encoding="hex")=>createHash(algorithm).update(bytes).digest(encoding);
export function boundedFile(path, max=32*1024*1024) {
  const info=statSync(path);
  assert(info.isFile()&&info.size>0&&info.size<=max, `File exceeds evidence budget: ${path}`);
  const bytes=readFileSync(path);
  assert.equal(bytes.length,info.size,"File size changed while reading");
  return bytes;
}
export function verifyThreeArchive(file) {
  const bytes=boundedFile(file);
  assert.equal("sha512-"+sha(bytes,"sha512","base64"),THREE_PIN.integrity,"Unexpected official Three.js SRI");
  assert.equal(sha(bytes,"sha1"),THREE_PIN.shasum,"Unexpected official Three.js shasum");
  return {bytes:bytes.length,sha256:sha(bytes),...THREE_PIN};
}
export function verifyThreeInstall(consumer) {
  const dir=join(consumer,"node_modules","three");
  const meta=JSON.parse(readFileSync(join(dir,"package.json"),"utf8"));
  assert.equal(meta.name,THREE_PIN.name);assert.equal(meta.version,THREE_PIN.version);
  const source=boundedFile(join(dir,"examples/jsm/exporters/GLTFExporter.js"),1024*1024);
  assert.equal(source.length,THREE_PIN.exporterBytes);
  const blob=createHash("sha1").update(`blob ${source.length}\0`).update(source).digest("hex");
  assert.equal(blob,THREE_PIN.exporterBlob,"Installed exporter is not the reviewed source blob");
  return {name:meta.name,version:meta.version,exporterBlob:blob,exporterBytes:source.length};
}
