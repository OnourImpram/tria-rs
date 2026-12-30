// Only the clean-room R99 branch fixture imports this preload. Capture its
// complete authored diagnostic strings before the TAP child-stdout reporter
// can split a single JSON row. Keep all other console output unchanged.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {lstatSync, readFileSync, writeFileSync} from "node:fs";
import {basename, isAbsolute, join, resolve} from "node:path";

const dir=process.env.TRIA_R99_BRANCH_EVIDENCE_DIR;
const fixture=process.env.TRIA_R99_BRANCH_EVIDENCE_FIXTURE;
assert.equal(process.env.NODE_TEST_CONTEXT,"child-v8");
assert.ok(dir && isAbsolute(dir) && lstatSync(dir).isDirectory());
assert.ok(fixture && isAbsolute(fixture) && basename(fixture)==="r99-static-branch-glb.test.mjs");
assert.equal(resolve(process.argv[1]),fixture);
const sha=b=>createHash("sha256").update(b).digest("hex");
function store(name,value){
 // No overwrite or retry; a failed/partial write or duplicate worker is an
 // invalid proof. The parent reads only after this process exits.
 writeFileSync(join(dir,name),JSON.stringify(value)+"\n",{encoding:"utf8",flag:"wx",mode:0o600});
}
const worker={schema:"tria-r99-branch-transport-v1",pid:process.pid,context:"child-v8",
 fixtureSha256:sha(readFileSync(fixture)),preloadSha256:sha(readFileSync(new URL(import.meta.url)))};
store("worker.json",worker);
let sequence=0;
const original=console.log;
console.log=function(...args){
 const first=args[0];
 if(typeof first!=="string"||!first.startsWith("R99_BRANCH_WEB"))return Reflect.apply(original,this,args);
 assert.equal(args.length,1);
 const split=first.indexOf(" ");
 assert.ok(split>0);
 const marker=first.slice(0,split),payload=first.slice(split+1);
 assert.ok(marker==="R99_BRANCH_WEB_BYTES"||marker==="R99_BRANCH_WEB");
 const body=Buffer.from(payload,"utf8");
 assert.ok(body.length>0&&body.length<32768&&sequence<33&&!payload.includes("\n")&&!payload.includes("\r"));
 store("record-"+String(sequence).padStart(2,"0")+".json",{
  sequence,pid:process.pid,marker,bytes:body.length,sha256:sha(body),payload,
 });
 sequence++;
};
