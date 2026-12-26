// Genuine official Three.js r188 STLLoader reference, independently authored
// wire fixture and analytic oracle. No Tria code, no third-party model asset.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
assert.equal(process.argv.length, 4, "usage: reference.mjs VERIFIED_PACKAGE_ROOT VERIFIED_ARCHIVE");
const root = resolve(process.argv[2]);
const archive = readFileSync(resolve(process.argv[3]));
const sha = b => createHash("sha256").update(b).digest("hex");
assert.equal(archive.length, 4490394);
assert.equal(sha(archive), "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9");
const loader = resolve(root, "examples/jsm/loaders/STLLoader.js");
const loaderBytes = readFileSync(loader);
assert.equal(loaderBytes.length, 10788);
assert.equal(sha(loaderBytes), "a07441b8cd812faf8049741fe5e95373b19547e4038694753dfec26fe230a7eb");
assert.equal(sha(readFileSync(resolve(root,"build/three.module.js"))), "39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d");
assert.equal(sha(readFileSync(resolve(root,"build/three.core.js"))), "d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7");
const packageBytes = readFileSync(resolve(root,"package.json"));
assert.equal(sha(packageBytes), "6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196");
assert.equal(JSON.parse(packageBytes.toString("utf8")).version, "0.188.0");
assert.equal(sha(readFileSync(resolve(root,"LICENSE"))), "8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc");
const { STLLoader } = await import(pathToFileURL(loader).href);
const P=[[-.75,-.5,.25],[0,-.5,.25],[0,.5,.25],[-.75,.5,.25],[.75,-.5,.25],[.75,.5,.25]];
const T=[[0,1,2],[0,2,3],[1,4,2],[4,5,2]];
const pos=T.flatMap(t=>t.flatMap(i=>P[i]));
const norm=T.flatMap(()=>[0,0,1,0,0,1,0,0,1]);
const word=(r,g,b)=>r|(g<<5)|(b<<10);
function fixture(opaque=false){
  const bytes=Buffer.alloc(284);
  bytes.write("solid",0,"ascii");
  bytes.write("COLOR=",70,"ascii");
  bytes.set(opaque?[0,255,0,255]:[64,128,224,192],76);
  bytes.writeUInt32LE(4,80);
  const attrs=opaque?[word(31,0,0),0x9234,word(31,0,0),word(0,0,31)]:[word(31,0,4),0x9234,word(31,0,4),word(3,25,31)];
  for(let i=0;i<T.length;i++){
    const vals=[0,0,1,...T[i].flatMap(k=>P[k])];
    vals.forEach((v,k)=>bytes.writeFloatLE(v,84+i*50+k*4));
    bytes.writeUInt16LE(attrs[i],84+i*50+48);
  }
  return bytes;
}
const main=fixture();
const opaque=fixture(true);
const noMarker=Buffer.from(main); noMarker.fill(0,70,80);
const partial=Buffer.from(noMarker); partial.write("COLOR=",74,"ascii");
const double=Buffer.from(main); double.write("COLOR=",15,"ascii"); double.set([255,255,255,255],21);
const linear=v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4;
const rgb=(v,den)=>v.map(x=>linear(x/den));
const expected = [[31,0,4],[64,128,224],[31,0,4],[3,25,31]].map((v,i)=>rgb(v,i===1?255:31));
const endpoint = [[1,0,0],[0,1,0],[1,0,0],[0,0,1]];
const cases=[
  ["main",main,"c40bcc63862400995aa6245774af1797a07dcce4feb936530fa307ab9583c964",expected,192/255],
  ["opaque",opaque,"732c5f9d966fd24bdc525ab786ab1d48969e5aa14b2e673369df8248fe2fd07a",endpoint,1],
  ["no-marker",noMarker,"7ca4d41c69629bf91c7603f926b4076980a515edb3a41afbfc08ff7d30a45a68",null,null],
  ["partial-marker",partial,"a5a652d37980aaf37660457e5731abee2628eaefa3f3096540e8eae9a8667678",null,null],
  ["duplicate-marker",double,"6ec2a169b01b8f337e01bb9e2ff426d43c785b9fda35189680e2de4d1f9b5282",expected,192/255],
];
const out={classification:"official_r188_scoped_magics_stl_reference",archiveSha256:sha(archive),loaderSha256:sha(loaderBytes),cases:[]};
for(const [name,bytes,digest,want,alpha] of cases){
  assert.equal(bytes.length,284);
  assert.equal(sha(bytes),digest);
  const ab=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
  const g=new STLLoader().parse(ab);
  assert.equal(g.index,null);
  const p=g.getAttribute("position"), n=g.getAttribute("normal"), c=g.getAttribute("color");
  assert.equal(p.count,12); assert.equal(n.count,12);
  assert.deepEqual(Array.from(p.array),pos); assert.deepEqual(Array.from(n.array),norm);
  let colors=null;
  if(want===null){
    assert.equal(c,undefined); assert.notEqual(g.hasColors,true);
  }else{
    assert.equal(g.hasColors,true); assert.equal(c.count,12); assert.equal(c.itemSize,3);
    assert.equal(g.alpha,alpha);
    colors=Array.from(c.array);
    const oracle=want.flatMap(v=>[...v,...v,...v]);
    for(let i=0;i<oracle.length;i++)assert(Math.abs(colors[i]-oracle[i])<2e-6);
  }
  out.cases.push({name,bytes:bytes.length,sha256:digest,positions:Array.from(p.array),normals:Array.from(n.array),colors,globalAlpha:want===null?null:g.alpha});
  g.dispose();
}
assert.deepEqual(out.cases[4].colors,out.cases[0].colors);
assert.equal(out.cases[4].globalAlpha,out.cases[0].globalAlpha);
assert.deepEqual(out.cases[3].positions,out.cases[2].positions);
assert.equal(out.cases[3].colors,null);
console.log(JSON.stringify(out,null,2));
