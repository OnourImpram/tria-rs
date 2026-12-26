// Pinned genuine r188 MaterialCreator metadata reference; own tiny MTL, no image/network request.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";

assert.equal(process.argv.length,4);
const root=resolve(process.argv[2]),archive=readFileSync(resolve(process.argv[3]));
const sha=b=>createHash("sha256").update(b).digest("hex");
assert.equal(archive.length,4490394);
assert.equal(sha(archive),"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9");
const known={
  "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
  "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
  "package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
  "LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc",
};
for(const [name,want] of Object.entries(known))assert.equal(sha(readFileSync(resolve(root,name))),want,name);
const source=resolve(root,"examples/jsm/loaders/MTLLoader.js"),bytes=readFileSync(source);
const blob=createHash("sha1").update(Buffer.from("blob "+bytes.length+"\0")).update(bytes).digest("hex");
assert.equal(blob,"0f883136bb2011fea51efbc7ffd55dbcca33cb48");
const T=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);
const {MTLLoader}=await import(pathToFileURL(source).href);
assert.equal(T.REVISION,"188");
const input=`newmtl Relief
Kd .75 .5 .25
Ke .125 .25 .375
map_Kd paint.png
map_Ke lamp.png
norm -s 2 .5 1 -o .25 .625 0 normal.png
bump height.png
`;
const creator=new MTLLoader().parse(input,"fixture/");
const calls=[];
creator.loadTexture=function(url){
  calls.push(url);
  const texture=new T.Texture();
  texture.name=url;
  return texture;
};
const material=creator.create("Relief");
assert.deepEqual(calls,["fixture/paint.png","fixture/lamp.png","fixture/normal.png","fixture/height.png"]);
assert.ok(material.normalMap&&material.bumpMap&&material.normalMap!==material.bumpMap);
assert.equal(material.normalMap.name,"fixture/normal.png");
assert.equal(material.bumpMap.name,"fixture/height.png");
assert.equal(material.normalMap.colorSpace,T.NoColorSpace);
assert.equal(material.bumpMap.colorSpace,T.NoColorSpace);
assert.equal(material.map.colorSpace,T.SRGBColorSpace);
assert.equal(material.emissiveMap.colorSpace,T.SRGBColorSpace);
assert.deepEqual(material.normalMap.repeat.toArray(),[2,.5]);
assert.deepEqual(material.normalMap.offset.toArray(),[.25,.625]);
assert.deepEqual([material.normalMap.wrapS,material.normalMap.wrapT],[T.RepeatWrapping,T.RepeatWrapping]);
console.log(JSON.stringify({
  classification:"official_r188_mtl_explicit_norm_metadata",
  revision:T.REVISION,archiveSha256:sha(archive),mtlLoaderBlob:blob,mtlLoaderSha256:sha(bytes),
  calls,normalMap:material.normalMap.name,bumpMap:material.bumpMap.name,
  distinctNormalAndHeight:true,normalDataColor:true,diffuseSrgb:true,emissiveSrgb:true,
  authoredRepeat:material.normalMap.repeat.toArray(),authoredOffset:material.normalMap.offset.toArray(),
  repeatWrapping:true,scope:"Actual official MTLLoader material metadata on original tiny source and injected local textures. No browser, GPU, pixels, filename normalization or duplicate-policy parity."
},null,2));
