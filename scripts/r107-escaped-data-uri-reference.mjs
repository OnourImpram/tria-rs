// Literal R107 independent official r188 reference. Node buffer load + image
// encoded body only: no browser image decode or renderer parity is claimed.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const sha=b=>createHash("sha256").update(b).digest("hex");
const root=resolve(process.argv[2]);assert.ok(root);
const PIN={
 "package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
 "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
 "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
 "examples/jsm/loaders/GLTFLoader.js":"717f702725ebd3b22b5af22f89695b6389b4e0d9c8b5c30ac2a1031f1ed4a671",
 "examples/jsm/utils/BufferGeometryUtils.js":"fd5a27dce7880979e264b79395d35f123a86835a9ef5b90dc5b4db697abc40c6",
 "examples/jsm/utils/SkeletonUtils.js":"b1632a703206c3d830de9fcbe515696770d04b71a15ee6b50afa6d2c3298c86f",
 "src/loaders/FileLoader.js":"58cf6baa5177eb34461581561cde5f12d5d542601984a0d134dafe365321ccbc"
};
for(const [name,h] of Object.entries(PIN))assert.equal(sha(readFileSync(resolve(root,name))),h,name);
assert.equal(JSON.parse(readFileSync(resolve(root,"package.json"))).version,"0.188.0");
// Official FileLoader only uses ProgressEvent for stream progress; Node does
// not provide this DOM event. No fetch, byte conversion or loader is patched.
if(typeof globalThis.ProgressEvent==="undefined"){
 globalThis.ProgressEvent=class extends Event{
  constructor(type,init={}){super(type);this.lengthComputable=!!init.lengthComputable;this.loaded=init.loaded??0;this.total=init.total??0;}
 };
}
const {FileLoader,REVISION}=await import(pathToFileURL(resolve(root,"build/three.module.js")));
const {GLTFLoader}=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/GLTFLoader.js")));
assert.equal(REVISION,"188");
const raw=readFileSync(new URL("../crates/tria/tests/r107-escaped-data-uri.tsv",import.meta.url));
assert.equal(sha(raw),"f08695458233986bacffdac4d2ebb2f0e073f181c304209258b89cea72e99d29");
const [head,...lines]=raw.toString("utf8").trimEnd().split("\n"),cols=head.split("\t");
const rows=lines.map(line=>Object.fromEntries(line.split("\t").map((v,i)=>[cols[i],v])))
 .filter(c=>c.web==="1"&&c.deps==="-"&&c.new_error==="OK");
assert.equal(rows.length,18);
const POS=[0,0,0,1,0,0,0,1,0];
const bufferSHA="93d1ab7039b12b2bda2b4b8f39baa924a7632eae618edd1a576830b042b95314";
const imageSHA="a34c00f333504ed3dae2ce2bf8b7621361fa66ff980c8c146196bff06ef6b2ba";
const file=new FileLoader().setResponseType("arraybuffer");
for(const c of rows){
 assert.ok(c.buffer_uri.startsWith("data:"));
 const bytes=Buffer.from(await file.loadAsync(c.buffer_uri));
 assert.equal(bytes.length,40);assert.equal(sha(bytes),bufferSHA);
 let image=null;
 if(c.image==="1"){
  assert.ok(c.image_uri.startsWith("data:"));
  const p=Buffer.from(await file.loadAsync(c.image_uri));
  assert.equal(p.length,74);assert.equal(sha(p),imageSHA);
  image={bytes:p.length,sha256:sha(p)};
 }
 // Actual official GLTFLoader buffer path: remove the image/material
 // reference only to avoid requiring a browser's DOM image decoder in Node.
 // The original exact buffer URI, declared length, view and position accessor
 // remain unchanged. The official FileLoader above proves exact image body.
 const doc=JSON.parse(c.doc);delete doc.images;delete doc.textures;
 delete doc.materials[0].pbrMetallicRoughness.baseColorTexture;
 const gltf=await new GLTFLoader().parseAsync(JSON.stringify(doc),"");
 const m=gltf.scene.getObjectByName("R107");assert.ok(m?.isMesh);
 const position=m.geometry.getAttribute("position");assert.equal(position.count,3);assert.equal(position.itemSize,3);
 assert.deepEqual([...position.array],POS);
 assert.ok(m.geometry.index===null||JSON.stringify([...m.geometry.index.array])==="[0,1,2]");
 console.log("R107_DATA_URI_OFFICIAL "+JSON.stringify({case:c.case,revision:188,wire:Buffer.from(c.doc).toString("hex"),
   buffer:{bytes:bytes.length,sha256:sha(bytes)},imageBody:image,positions:[...position.array],
   officialBufferGeometry:true,officialFileLoaderBody:true}));
 m.geometry.dispose();m.material.dispose();
}
