// Genuine official npm three@0.188.0 parser. Only valid original tiny fixtures.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {gunzipSync} from "node:zlib";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
const [packageRoot,fixtureRoot]=process.argv.slice(2);
assert.ok(packageRoot&&fixtureRoot);
const three=await import(pathToFileURL(resolve(packageRoot,"build/three.module.js")));
const {SPZLoader}=await import(pathToFileURL(resolve(packageRoot,"examples/jsm/loaders/SPZLoader.js")));
assert.equal(three.REVISION,"188");
const sha=b=>createHash("sha256").update(b).digest("hex");
const plan=JSON.parse(readFileSync(resolve(fixtureRoot,"wire-oracle.json"),"utf8"));
const rows=[];
for(const want of plan.reference){
 const bytes=readFileSync(resolve(fixtureRoot,`d${want.degree}-aa${Number(want.antialiased)}.spz`));
 assert.equal(sha(gunzipSync(bytes)),want.wireSha256);
 const geom=new SPZLoader().parse(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength));
 assert.equal(geom.userData.antialiased,want.antialiased);
 const positions=[...geom.getAttribute("position").array],covariance=[...geom.getAttribute("covariance").array],rgba=[...geom.getAttribute("color").array];
 assert.deepEqual(positions,want.positions);assert.deepEqual(rgba,want.rgba);
 assert.equal(covariance.length,want.covariance.length);
 for(let i=0;i<covariance.length;i++)assert.ok(Math.abs(covariance[i]-want.covariance[i])<=2e-7*Math.max(1,Math.abs(want.covariance[i])));
 const shPackedBytes={};
 for(let b=1;b<=3;b++){
  const a=geom.getAttribute("sphericalHarmonics"+b);
  if(b>want.degree){assert.equal(a,undefined);continue;}
  assert.ok(a.array instanceof Uint32Array);
  shPackedBytes[String(b)]=[...new Uint8Array(a.array.buffer,a.array.byteOffset,a.array.byteLength)];
 }
 assert.deepEqual(shPackedBytes,want.shPackedBytes);
 rows.push({degree:want.degree,antialiased:want.antialiased,wireSha256:want.wireSha256,positions,covariance,rgba,shPackedBytes});geom.dispose();
}
assert.equal(rows.length,8);
console.log(JSON.stringify({classification:"genuine official r188 valid SPZ v3",scope:plan.scope,revision:three.REVISION,oracleSha256:sha(readFileSync(resolve(fixtureRoot,"wire-oracle.json"))),rows},null,2));
