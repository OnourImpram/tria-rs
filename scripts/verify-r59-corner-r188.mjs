// Independent R59 reference; run only against the genuine pinned official
// Three.js r188 package and actual native fixture log. No product dependency.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";

const [archive, modulePath, nativeLog] = process.argv.slice(2);
assert(archive&&modulePath&&nativeLog,"usage: comparator <official tgz> <extracted three.module.js> <actual native log>");
const sha=b=>createHash("sha256").update(b).digest("hex");
const expectedPackage="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9";
assert.equal(sha(fs.readFileSync(archive)),expectedPackage);
const modules={};
for(const file of ["three.module.js","three.core.js"]){
  const extracted=path.join(path.dirname(modulePath),file);
  const official=execFileSync("tar",["-xOf",archive,"package/build/"+file],{maxBuffer:16*1024*1024});
  assert.deepEqual(fs.readFileSync(extracted),official);
  modules[file]={bytes:official.length,sha256:sha(official)};
}
assert.equal(path.basename(modulePath),"three.module.js");
const THREE=await import(pathToFileURL(path.resolve(modulePath)).href);
assert.equal(THREE.REVISION,"188");
const order=[2,0,1,2,1,3];
const source=new THREE.BufferGeometry();
const attrs={
  position:[3,new Float32Array([0,0,0, .5,0,0, 0,.5,0, .5,.5,0, 9,-8,7])],
  normal:[3,new Float32Array(Array.from({length:5},()=>[-0,0,1]).flat())],
  uv:[2,new Float32Array(Array.from({length:5},(_,i)=>[i*.25,i===0?-0:i*.125]).flat())],
  tangent:[4,new Float32Array(Array.from({length:5},(_,i)=>[1,-0,0,i%2===0?1:-1]).flat())],
  uv1:[2,new Float32Array(Array.from({length:5},(_,i)=>[2+i/8,-0]).flat())],
  sourceUv0:[2,new Float32Array(Array.from({length:5},(_,i)=>[-.5+i/4,2]).flat())],
  color:[4,new Float32Array(Array.from({length:5},(_,i)=>[i/4,-0,.5,i===3?0:1]).flat())],
  skinIndex:[4,new Uint16Array([0,0,0,0, 1,2,0,0, 2,1,0,0, 3,4,0,0, 99,0,0,0])],
  skinWeight:[4,new Float32Array([1,0,0,0, .5,.5,0,0, .25,.75,0,0, 0,0,0,0, 1,0,0,0])]
};
const morph={
  morphPosition:[3,new Float32Array([0,-0,0, .125,0,0, 0,.25,0, -.125,0,.125, 10,-8,5])],
  morphNormal:[3,new Float32Array(Array.from({length:5},(_,i)=>[i/16,-0,0]).flat())],
  morphTangent:[3,new Float32Array(Array.from({length:5},(_,i)=>[-0,0,i/32]).flat())]
};
const words=a=>a instanceof Float32Array?Array.from(new Uint32Array(a.buffer,a.byteOffset,a.length)):Array.from(a);
const snapshot=Object.fromEntries(Object.entries({...attrs,...morph}).map(([name,[n,a]])=>[name,words(a)]));
const expected=Object.fromEntries(Object.entries({...attrs,...morph}).map(([name,[n,a]])=>{
 const w=words(a);return [name,order.flatMap(i=>w.slice(i*n,(i+1)*n))];
}));
for(const [name,[n,a]] of Object.entries(attrs)) source.setAttribute(name,new THREE.BufferAttribute(a,n));
source.setIndex(order);
source.morphTargetsRelative=true;
for(const [key,[n,a]] of Object.entries(morph)){
 const name=key.slice(5).toLowerCase();
 source.morphAttributes[name]=[new THREE.BufferAttribute(a,n)];
}
const expanded=source.toNonIndexed();
assert.equal(expanded.index,null);assert.equal(expanded.getAttribute("position").count,6);assert.equal(expanded.morphTargetsRelative,true);
const actual={};
for(const name of Object.keys(attrs))actual[name]=words(expanded.getAttribute(name).array);
for(const key of Object.keys(morph))actual[key]=words(expanded.morphAttributes[key.slice(5).toLowerCase()][0].array);
assert.deepEqual(actual,expected);
const raw=fs.readFileSync(nativeLog,"utf8");const matches=[...raw.matchAll(/R59_RICH_BITS (\{[^\r\n]+\})/g)];
assert.equal(matches.length,1);
const native=JSON.parse(matches[0][1]);
assert.deepEqual(native,expected);assert.deepEqual(actual,native);
const colors=expanded.getAttribute("color");
for(let i=0;i<6;i++)colors.setXYZW(i,i<3?1:0,i<3?0:1,0,1);
for(const [name,[n,a]] of Object.entries({...attrs,...morph})) assert.deepEqual(words(a),snapshot[name]);
assert.deepEqual(Array.from(source.index.array),order);
const result={revision:THREE.REVISION,official_archive_sha256:expectedPackage,modules,native_log_sha256:sha(Buffer.from(raw)),occurrences:6,streams:Object.fromEntries(Object.entries(actual).map(([k,v])=>[k,{words:v.length,exact:true}])),native_raw_words_exact:true,three_actual_words_exact:true,independent_expected_exact:true,source_unchanged_after_color_edit:true,three_index:null,tria_index_contract:"sequential 0..6; native fixture separately checks it",scope:"First full relative morph target and all rich basic/optional streams. Tria separately tests named and empty morph streams, primitive topology, bounds and budget. No material groups/actual index-less ABI parity."};
console.log(JSON.stringify(result,null,2));
