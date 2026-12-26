// Genuine r188 loader metadata on original MTL input with in-memory texture
// injection, no network request, image decoder or cross-engine pixel claim.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
assert.equal(process.argv.length, 4, "usage: reference.mjs VERIFIED_PACKAGE_ROOT VERIFIED_ARCHIVE");
const root=resolve(process.argv[2]);
const archive=readFileSync(resolve(process.argv[3]));
const sha=b=>createHash("sha256").update(b).digest("hex");
assert.equal(archive.length,4490394);
assert.equal(sha(archive),"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9");
const pins={
 "examples/jsm/loaders/MTLLoader.js":"19ea5563d215d4b2bb4ac2f8d84a6f2cb208d0ef560c7c4946e09ac6c29a919e",
 "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
 "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
 "package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
 "LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc",
};
for(const [p,digest] of Object.entries(pins)) assert.equal(sha(readFileSync(resolve(root,p))),digest,p);
assert.equal(readFileSync(resolve(root,"examples/jsm/loaders/MTLLoader.js")).length,11636);
assert.equal(JSON.parse(readFileSync(resolve(root,"package.json"),"utf8")).version,"0.188.0");
const { MTLLoader }=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/MTLLoader.js")).href);
const { Texture, SRGBColorSpace, RepeatWrapping, REVISION }=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);
assert.equal(REVISION,"188");
const cases=[
 ["plain","",[1,1],[0,0]],
 ["combined","-s 2 .5 1 -o .25 .625 0",[2,.5],[.25,.625]],
 ["reversed","-o .25 .625 0 -s 2 .5 1",[2,.5],[.25,.625]],
 ["offset","-o 0 .75 0",[1,1],[0,.75]],
 ["scale","-s 2 .5 7",[2,.5],[0,0]],
 ["reflection","-o 1 .5 0 -s -1 -1 1",[-1,-1],[1,.5]],
 ["zero_scale","-s 0 0 1 -o .25 .75 0",[0,0],[.25,.75]],
];
function make(text,name){
 const creator=new MTLLoader().parse(text,"memory/");
 const calls=[];
 creator.loadTexture=(url)=>{calls.push(url);const texture=new Texture();texture.name=url;return texture;};
 const material=creator.create(name);
 return {material,calls};
}
function map(texture,scale,offset,url){
 assert.ok(texture instanceof Texture);
 assert.equal(texture.name,url);
 assert.deepEqual(texture.repeat.toArray(),scale);
 assert.deepEqual(texture.offset.toArray(),offset);
 assert.equal(texture.colorSpace,SRGBColorSpace);
 assert.equal(texture.wrapS,RepeatWrapping);assert.equal(texture.wrapT,RepeatWrapping);
 return {url,repeat:texture.repeat.toArray(),offset:texture.offset.toArray(),srgb:true,repeatWrap:true};
}
let result={classification:"official_r188_scoped_mtl_emissive_reference",archiveSha256:sha(archive),loaderSha256:pins["examples/jsm/loaders/MTLLoader.js"],revision:REVISION,scope:"Loader metadata only, injected original in-memory texture objects, authored bottom-left transform, endpoint factors, no external requests or rendering.",cases:[]};
for(const [name,options,scale,offset] of cases){
 const body=`newmtl Glow\nKd 0 0 0\nKe 1 1 1\nmap_Kd -s 2 1 1 -o 0 .25 0 diffuse.png\nmap_Ke ${options} glow.png\n`;
 const {material:m,calls}=make(body,"Glow");
 assert.deepEqual(calls,["memory/diffuse.png","memory/glow.png"]);
 assert.deepEqual(m.emissive.toArray(),[1,1,1]);assert.deepEqual(m.color.toArray(),[0,0,0]);
 assert.notEqual(m.map,m.emissiveMap);
 const diffuse=map(m.map,[2,1],[0,.25],calls[0]);
 const emissive=map(m.emissiveMap,scale,offset,calls[1]);
 // Pure independent conjugation to native top-left UV convention (not a
 // call into any Tria code, and no pixel/lighting equivalence claim).
 const topLeftOffset=[offset[0],1-(scale[1]+offset[1])];
 result.cases.push({name,mtlSha256:sha(Buffer.from(body)),calls,diffuse,emissive,emissiveFactor:m.emissive.toArray(),topLeftOffset});
 m.map.dispose();m.emissiveMap.dispose();m.dispose();
}
for(const [name,factor] of [["absent",""],["zero","Ke 0 0 0\n"]]){
 const body=`newmtl Glow\nKd 0 0 0\n${factor}map_Ke glow.png\n`;
 const {material:m,calls}=make(body,"Glow");
 assert.deepEqual(calls,["memory/glow.png"]);assert.equal(m.map,null);
 assert.deepEqual(m.emissive.toArray(),[0,0,0]);
 const emissive=map(m.emissiveMap,[1,1],[0,0],calls[0]);
 result.cases.push({name,mtlSha256:sha(Buffer.from(body)),calls,emissive,emissiveFactor:m.emissive.toArray()});
 m.emissiveMap.dispose();m.dispose();
}
assert.equal(result.cases.length,9);
console.log(JSON.stringify(result,null,2));
