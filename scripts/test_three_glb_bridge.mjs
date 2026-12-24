// No packages, compiler, browser or network needed for these failure controls.
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { boundedFile, THREE_PIN, verifyThreeArchive, verifyThreeInstall } from "./three-glb-bridge/three-pin.mjs";

const runner=fileURLToPath(new URL("three-glb-bridge.mjs",import.meta.url));
function workspace(t){
  const root=mkdtempSync(join(tmpdir(),"tria-bridge-negative-"));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  return root;
}

test("untrusted or changed Three.js package bytes never reach the runner's npm/browser step",t=>{
  const root=workspace(t),three=join(root,"three-0.188.0.tgz"),out=join(root,"evidence");
  writeFileSync(three,"not an official npm tarball");
  assert.throws(()=>verifyThreeArchive(three),/Unexpected official Three.js SRI/);
  const result=spawnSync(process.execPath,[runner,"--three",three,"--tria",join(root,"missing.tgz"),"--tria-report",join(root,"missing.json"),"--out",out],{encoding:"utf8"});
  assert.notEqual(result.status,0);
  assert.match(result.stderr,/Unexpected official Three.js SRI/);
  const failure=JSON.parse(readFileSync(join(out,"failure.json"),"utf8"));
  assert.equal(failure.phase,"verify local archives");assert.equal(failure.status,"FAIL");
});

test("input file budgets and installed package version/source pin fail closed",t=>{
  const root=workspace(t),bytes=join(root,"small.bin");writeFileSync(bytes,"12345678");
  assert.throws(()=>boundedFile(bytes,4),/evidence budget/);
  const dir=join(root,"node_modules","three"),path=join(dir,"examples/jsm/exporters");mkdirSync(path,{recursive:true});
  const meta=join(dir,"package.json"),exporter=join(path,"GLTFExporter.js");
  writeFileSync(meta,JSON.stringify({name:"three",version:"0.187.0"}));
  assert.throws(()=>verifyThreeInstall(root),/0\.188\.0/);
  writeFileSync(meta,JSON.stringify({name:"three",version:THREE_PIN.version}));
  // Even a file of the exact expected source length cannot spoof its Git blob ID.
  writeFileSync(exporter,Buffer.alloc(THREE_PIN.exporterBytes));
  assert.throws(()=>verifyThreeInstall(root),/not the reviewed source blob/);
});
