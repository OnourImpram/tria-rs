// Reproduce selected original RGB555 wires through exact Three.js r188.
// Compare the represented five-bit channels, not raw eight-bit or alpha parity.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
const root=resolve(process.argv[2]??""),read=n=>readFileSync(resolve(root,n)),sha=b=>createHash("sha256").update(b).digest("hex");
const loader="examples/jsm/loaders/TGALoader.js";
assert.equal(JSON.parse(read("package.json")).version,"0.188.0");
assert.equal(sha(read(loader)),"034c95f0a27380ec2ce14aa0a5eb2a937444fd90ccc95f6be58c4cf3c283a2b4");
assert.equal(sha(read("build/three.core.js")),"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7");
assert.equal(sha(read("build/three.module.js")),"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d");
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js")));
const {TGALoader}=await import(pathToFileURL(resolve(root,loader)));
assert.equal(THREE.REVISION,"188");
const raw=readFileSync(new URL("../crates/tria/tests/r106-tga-rgb555.tsv",import.meta.url));
assert.equal(sha(raw),"53abe913bb805cc28ff319dd20e0218b3844055135781846baca2c831d18c037");
const [head,...ls]=raw.toString("utf8").trimEnd().split("\n"),keys=head.split("\t");
const cases=ls.map(l=>Object.fromEntries(l.split("\t").map((v,i)=>[keys[i],v]))).filter(c=>c.group==="target-legal");
assert.equal(cases.length,15);
for(const c of cases){
 const bytes=Uint8Array.from(Buffer.from(c.wire,"hex")),expected=Buffer.from(c.three,"hex"),own=Buffer.from(c.rgba,"hex");
 const actual=new TGALoader().parse(bytes.buffer);
 const pixels=Buffer.from(actual.data);assert.equal(actual.width,+c.w);assert.equal(actual.height,+c.h);
 assert.equal(Buffer.from(bytes).toString("hex"),c.wire);assert.deepEqual(pixels,expected);
 let rgbDifference=0,alphaDifference=0;
 for(let i=0;i<own.length;i++){
  if(i%4===3){assert.equal(own[i],255);alphaDifference+=Number(own[i]!==pixels[i]);}
  else{assert.equal(own[i]>>3,pixels[i]>>3);rgbDifference+=Number(own[i]!==pixels[i]);}
 }
 if(c.case==="unused-high-bit")assert.equal(alphaDifference,+c.w*+c.h);
 else assert.equal(alphaDifference,0);
 console.log("R106_TGA_OFFICIAL "+JSON.stringify({case:c.case,revision:188,wire:c.wire,width:+c.w,height:+c.h,rawRgba:pixels.toString("hex"),rgb5Exact:true,rgbByteDifferences:rgbDifference,alphaByteDifferences:alphaDifference,rawParity:rgbDifference===0&&alphaDifference===0}));
}
