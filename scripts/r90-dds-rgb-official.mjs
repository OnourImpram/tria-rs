// Authentic Three.js r188 positive parser comparison, not Tria runtime.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),f=n=>readFileSync(resolve(root,n));
const sha=b=>createHash("sha256").update(b).digest("hex");
const loader="examples/jsm/loaders/DDSLoader.js";
for(const [name,bytes,hash] of [
 [loader,9084,"c0ebc0ccd6ab51852958f2fcd5b04d99c550b016c750b87c94e96e50460f9301"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"],
]){
 const b=f(name);assert.equal(b.length,bytes);assert.equal(sha(b),hash);
}
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js")));
const {DDSLoader}=await import(pathToFileURL(resolve(root,loader)));
assert.equal(THREE.REVISION,"188");assert.equal(THREE.RGBAFormat,1023);
const pixels=[[255,0,0,0],[0,255,0,1],[0,0,255,127],[17,33,65,128],[255,128,3,254],[2,5,9,255]];
const results=[];
for(const [name,n,wsha,rsha,want]of [
 ["bgr24",3,"0d0536bb264004b66f267cad57f4be5a81f23340f2d434c9b95639c5e006d79b","9646df3faa79e2219311b615dc01717105333777060332dac5b83bb9a5894d38","ff0000ff00ff00ff0000ffff112141ffff8003ff020509ff"],
 ["bgra32",4,"6a38f02259bd334bb8d81e0fea5bcb6f842236f27501f3bc3ddaf994517dd571","78cb7ca2353248092161a1d7461a9b6270b4cfae634e7b7abff6c68a992d43e4","ff00000000ff00010000ff7f11214180ff8003fe020509ff"],
]){
 const source=Buffer.alloc(128+6*n);source.write("DDS ");
 for(const [offset,value]of [[4,124],[8,0x100f],[12,2],[16,3],[20,3*n],[76,32],[80,n===3?0x40:0x41],[84,0],[88,8*n],[92,0xff0000],[96,0xff00],[100,0xff],[104,n===3?0:0xff000000],[108,0x1000]])source.writeUInt32LE(value,offset);
 for(let i=0;i<pixels.length;i++){
  const [r,g,b,a]=pixels[i],p=128+n*i;source[p]=b;source[p+1]=g;source[p+2]=r;if(n===4)source[p+3]=a;
 }
 assert.equal(sha(source),wsha);assert.equal(sha(Buffer.from(want,"hex")),rsha);
 const raw=source.buffer.slice(source.byteOffset,source.byteOffset+source.byteLength);
 const image=new DDSLoader().parse(raw,false);
 assert.equal(image.width,3);assert.equal(image.height,2);
 assert.equal(image.format,THREE.RGBAFormat);assert.equal(image.mipmapCount,1);assert.equal(image.isCubemap,false);
 assert.equal(image.mipmaps.length,1);
 const m=image.mipmaps[0];assert.equal(m.width,3);assert.equal(m.height,2);
 const rgba=Buffer.from(m.data);
 assert.equal(rgba.length,24);assert.equal(rgba.toString("hex"),want);assert.equal(sha(rgba),rsha);
 assert.equal(sha(Buffer.from(raw)),wsha);
 results.push({case:name,width:3,height:2,wire:source.toString("hex"),rgba:rgba.toString("hex"),format:image.format,mipmapCount:image.mipmapCount,isCubemap:image.isCubemap});
}
console.log("R90_DDS_RGB_OFFICIAL "+JSON.stringify({revision:188,scope:"positive ordinary tightly packed legacy uncompressed DDS only; exact decoded BGR24/BGRA32 straight RGBA bytes; no negative-policy or renderer parity",results}));
