// Independent actual Three.js r188 reference for the bounded ordinary fixture.
// Only direct official public API calls, no copied implementation.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";

const [archive, modulePath, nativeLog] = process.argv.slice(2);
assert(archive && modulePath && nativeLog);
const sha=b=>createHash("sha256").update(b).digest("hex");
const pin="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9";
assert.equal(fs.readFileSync(archive).length,4490394);
assert.equal(sha(fs.readFileSync(archive)),pin);
const modules={};
for(const file of ["three.module.js","three.core.js"]){
 const actual=execFileSync("tar",["-xOf",archive,"package/build/"+file],{maxBuffer:16*1024*1024});
 assert.deepEqual(fs.readFileSync(path.join(path.dirname(modulePath),file)),actual);
 modules[file]={bytes:actual.length,sha256:sha(actual)};
}
const THREE=await import(pathToFileURL(path.resolve(modulePath)).href);
assert.equal(THREE.REVISION,"188");
const geometry=new THREE.BufferGeometry();
const pos=new Float32Array([-.5,0,.125, .5,0,.125, -.5,.125,.125, -.5,-.125,.625, .75,.75,.5]);
const order=[0,1,2,0,3,1];
const uv=new Float32Array(Array.from({length:5},(_,i)=>[i/8,-0]).flat());
const color=new Float32Array(Array.from({length:5},(_,i)=>[i/8,-0,.5,i===3?.5:1]).flat());
const uv1=new Float32Array(Array.from({length:5},(_,i)=>[2+i/8,-0]).flat());
const hidden=new Float32Array(Array.from({length:5},(_,i)=>[-.5+i/8,.25]).flat());
const words=a=>Array.from(new Uint32Array(a.buffer,a.byteOffset,a.length));
geometry.setAttribute("position",new THREE.BufferAttribute(pos,3));
geometry.setAttribute("normal",new THREE.BufferAttribute(new Float32Array(Array.from({length:5},()=>[-0,1,0]).flat()),3));
geometry.setAttribute("uv",new THREE.BufferAttribute(uv,2));
geometry.setAttribute("uv1",new THREE.BufferAttribute(uv1,2));
geometry.setAttribute("sourceUv0",new THREE.BufferAttribute(hidden,2));
geometry.setAttribute("color",new THREE.BufferAttribute(color,4));
geometry.setIndex(order);
const pre=Object.fromEntries(["position","uv","uv1","sourceUv0","color"].map(k=>[k,words(geometry.getAttribute(k).array)]));
const shared=[0,2/Math.sqrt(5),1/Math.sqrt(5)].map(Math.fround);
const second=[0,4/Math.sqrt(17),1/Math.sqrt(17)].map(Math.fround);
const expected=[shared,shared,[0,0,1],second].flat();
const flatExpected=[[0,0,1],[0,0,1],[0,0,1],second,second,second].flat();
const raw=fs.readFileSync(nativeLog,"utf8");
const extract=key=>{
 const found=[...raw.matchAll(new RegExp(key+" (\\[[^\\r\\n]+\\])","g"))];
 assert.equal(found.length,1,key);
 return JSON.parse(found[0][1]).flat();
};
const native=extract("R60_NORMAL_WORDS");
const nativeFlat=extract("R60_NORMAL_FLAT_WORDS");
const floats=bits=>Array.from(new Float32Array(new Uint32Array(bits).buffer));
const nativeExpectedWords=words(new Float32Array(expected));
const nativeFlatExpectedWords=words(new Float32Array(flatExpected));
assert.deepEqual(native,nativeExpectedWords);
assert.deepEqual(nativeFlat,nativeFlatExpectedWords);
geometry.computeVertexNormals();
const actual=Array.from(geometry.getAttribute("normal").array).slice(0,12);
const actualBits=words(geometry.getAttribute("normal").array).slice(0,12);
const flat=geometry.toNonIndexed();
assert.equal(flat.index,null);
flat.computeVertexNormals();
const flatActual=Array.from(flat.getAttribute("normal").array);
const flatBits=words(flat.getAttribute("normal").array);
const error=(a,b)=>Math.max(...a.map((v,i)=>Math.abs(v-b[i])));
const exact=(a,b)=>a.filter((v,i)=>v===b[i]).length;
const e=error(actual,floats(native)),ef=error(flatActual,floats(nativeFlat));
assert.equal(actual.length,12);
assert.equal(flatActual.length,18);
assert(e<=2e-7 && ef<=2e-7);
for(const [name,expected] of Object.entries(pre)) assert.deepEqual(words(geometry.getAttribute(name).array),expected);
assert.deepEqual(Array.from(geometry.index.array),order);
console.log(JSON.stringify({
 revision:THREE.REVISION, official_archive_sha256:pin, modules,
 native_log_sha256:sha(Buffer.from(raw)),
 indexed_used_vertices:4,indexed_components:12,flat_components:18,
 native_analytic_bits_exact:true,non_normal_reference_attributes_unchanged:true,
 indexed_max_abs_difference:e,flat_max_abs_difference:ef,
 indexed_exact_bits:exact(actualBits,native),flat_exact_bits:exact(flatBits,nativeFlat),
 reference_unused_normal_not_compared:Array.from(geometry.getAttribute("normal").array).slice(12),
 scope:"Ordinary represented used base normals only. Tria preserves authored normals on zero accumulated area, rejects dependent streams, keeps indexed ABI. No general behavior or performance parity."
},null,2));
