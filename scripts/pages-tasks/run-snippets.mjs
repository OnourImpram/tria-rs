// Independent task recipe checks on an installed local release package; no module substitution.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {createHash} from "node:crypto";
import {spawnSync} from "node:child_process";

const tasks=path.dirname(fileURLToPath(import.meta.url));
const root=path.resolve(tasks,"../..");
const args=process.argv.slice(2);
assert.equal(args.length,2,"Usage: run-snippets.mjs INSTALLED_CONSUMER PACKAGE_REPORT_JSON");
const consumer=fs.realpathSync(args[0]);
const report=JSON.parse(fs.readFileSync(args[1],"utf8"));
assert.equal(report.name,"@tria-rs/web");
// Current R45 release includes five additional dynamic example files.
assert.equal(report.files.length,70,"Expected current R45 packed-package member inventory");
const packageDir=path.join(consumer,"node_modules","@tria-rs","web");
assert.equal(fs.realpathSync(packageDir),packageDir,"Installed package must be a regular local directory");
const sha=b=>createHash("sha256").update(b).digest("hex");
function inventory(){
  const files=new Map();
  function walk(dir){
    for(const leaf of fs.readdirSync(dir).sort()){
      const full=path.join(dir,leaf),st=fs.lstatSync(full);
      assert(!st.isSymbolicLink(),"Unexpected symlink in package");
      if(st.isDirectory())walk(full);
      else {assert(st.isFile());files.set(path.relative(packageDir,full).split(path.sep).join("/"),fs.readFileSync(full));}
    }
  }
  walk(packageDir);
  assert.equal(files.size,report.files.length);
  const names=new Set();
  for(const row of report.files){
    assert(!names.has(row.path),"Duplicate report member");names.add(row.path);
    assert(files.has(row.path),"Missing installed package member "+row.path);
    const bytes=files.get(row.path);assert.equal(bytes.length,row.bytes);assert.equal(sha(bytes),row.sha256);
  }
  assert.deepEqual([...files.keys()].sort(),[...names].sort());
  return sha(JSON.stringify([...files.entries()].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([n,b])=>[n,sha(b)])));
}
const pre=inventory();
const expected={
  "render-and-pick":{hit:"Ball",rgba:[255,0,0,255],width:96,height:72},
  "derive-mesh-edges":{vertices:24,indices:24,bounds:{min:[-.5,-.5,-.5],max:[.5,.5,.5],center:[0,0,0],size:[1,1,1]}},
  "parent-and-place":{child:"Child",world:[6,2,3]},
  "batch-node-transforms":{updated:2,positions:[[-2,1,0],[3,2,0]]},
  "share-and-release":{referenceProtected:true,released:true},
  "sample-a-model-clip":{clip:"Lift and billow",heights:[0,1]},
};
const catalog=JSON.parse(fs.readFileSync(path.join(tasks,"catalog.json"),"utf8"));
assert.deepEqual(catalog.map(c=>c.id).sort(),Object.keys(expected).sort());
const scratch=fs.mkdtempSync(path.join(consumer,".tria-sdk-task-"));
const results=[];
try{
  for(const card of catalog){
    const name=card.id+".mjs",raw=fs.readFileSync(path.join(tasks,"snippets",name));
    const local=path.join(scratch,name);
    fs.writeFileSync(local,raw,{flag:"wx"});
    const fixture=card.fixture&&path.join(root,card.fixture);
    const commandArgs=[local,...(fixture?[fixture]:[])];
    const actual=spawnSync(process.execPath,commandArgs,{cwd:scratch,encoding:"utf8",timeout:30000});
    assert.equal(actual.status,0,actual.error?.message||actual.stderr);
    assert.equal(actual.stderr,"");
    const witness=JSON.parse(actual.stdout);assert.deepEqual(witness,expected[card.id]);
    results.push({id:card.id,bytes:raw.length,sha256:sha(raw),witness,...(fixture?{fixtureSha256:sha(fs.readFileSync(fixture))}:{})});
  }
}finally{fs.rmSync(scratch,{recursive:true,force:true});}
const post=inventory();assert.equal(post,pre);
console.log(JSON.stringify({scope:"six actual Node CPU learning recipes; separate from SDK unit-test totals",
  archiveSha256:report.archiveSha256,packageMembers:report.files.length,inventoryBefore:pre,inventoryAfter:post,node:process.version,results},null,2));
