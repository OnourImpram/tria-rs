// Genuine pinned Three.js r188 TGALoader positive controls. Independent authored
// L+A bytes and full RGBA response comparison; no malformed or rendering equivalence.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
const root=resolve(process.argv[2]??"");
const read=n=>readFileSync(resolve(root,n));
const sha=b=>createHash("sha256").update(b).digest("hex");
const loader="examples/jsm/loaders/TGALoader.js";
assert.equal(JSON.parse(read("package.json")).version,"0.188.0");
assert.equal(sha(read(loader)),"034c95f0a27380ec2ce14aa0a5eb2a937444fd90ccc95f6be58c4cf3c283a2b4");
assert.equal(sha(read("build/three.core.js")),"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7");
assert.equal(sha(read("build/three.module.js")),"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d");
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js")));
const {TGALoader}=await import(pathToFileURL(resolve(root,loader)));
assert.equal(THREE.REVISION,"188");

// Independently construct file sequence and run packets from logical rows;
// header fields are literal LE wire numbers, not a native fixture export.
const rows=[[[17,0],[17,0],[64,127],[255,255]],[[0,255],[128,64],[128,64],[200,1]]];
function header(kind,w,h,descriptor,id){
 const b=Buffer.alloc(18);b[0]=id.length;b[2]=kind;
 b.writeUInt16LE(w,12);b.writeUInt16LE(h,14);b[16]=16;b[17]=descriptor;
 return Buffer.concat([b,id]);
}
function packets(row){
 const out=[];let i=0;
 while(i<row.length){
  let n=1;
  while(i+n<row.length&&n<128&&row[i].every((v,k)=>v===row[i+n][k]))n++;
  if(n>1){out.push(0x80|(n-1),...row[i]);i+=n;continue;}
  const start=i++;
  while(i<row.length&&i-start<128){
   if(i+1<row.length&&row[i].every((v,k)=>v===row[i+1][k]))break;
   i++;
  }
  out.push(i-start-1,...row.slice(start,i).flat());
 }
 return Buffer.from(out);
}
const footer=Buffer.concat([Buffer.alloc(8),Buffer.from("TRUEVISION-XFILE.\0","ascii")]);
const id=Buffer.from("R86","ascii");
const ordinary=Buffer.from("11111100111111004040407fffffffff000000ff8080804080808040c8c8c801","hex");
const cases=[];
for(const [tag,descriptor,revY,revX] of [["ul",0x28,false,false],["ur",0x38,false,true],["bl",0x08,true,false],["br",0x18,true,true]]){
 const ordered=(revY?[...rows].reverse():rows).map(row=>revX?[...row].reverse():row);
 for(const [kind,encoded] of [[3,Buffer.from(ordered.flat(2))],[11,Buffer.concat(ordered.map(packets))]]){
  cases.push({name:(kind===3?"raw-":"rle-")+tag,w:4,h:2,wire:Buffer.concat([header(kind,4,2,descriptor,id),encoded]),rgba:ordinary});
 }
}
for(const [name,origin] of [["raw-v2","raw-ul"],["rle-v2","rle-ur"]]){
 const c=cases.find(x=>x.name===origin);cases.push({...c,name,wire:Buffer.concat([c.wire,footer])});
}
cases.push({name:"literal-cross-row",w:4,h:2,wire:Buffer.concat([header(11,4,2,0x28,id),Buffer.from([7,...rows.flat(2)])]),rgba:ordinary});
for(const w of [128,129]){
 const body=Buffer.from(w===128?[255,77,0]:[255,77,0,0,77,0]);
 cases.push({name:"repeat"+w,w,h:1,wire:Buffer.concat([header(11,w,1,0x28,Buffer.alloc(0)),body]),rgba:Buffer.from(Array.from({length:w},()=>[77,77,77,0]).flat())});
}
assert.equal(cases.length,13);
const results=[];
for(const {name,w,h,wire,rgba} of cases){
 const source=Uint8Array.from(wire);const parsed=new TGALoader().parse(source.buffer);
 assert.equal(parsed.width,w);assert.equal(parsed.height,h);
 const actual=Buffer.from(parsed.data);assert.deepEqual(actual,rgba);
 assert.deepEqual(Buffer.from(source),wire);
 results.push({name,width:w,height:h,wire:wire.toString("hex"),wireSha256:sha(wire),rgba:actual.toString("hex"),rgbaSha256:sha(actual)});
}
console.log("R86_TGA_OFFICIAL "+JSON.stringify({revision:188,scope:"positive selected gray16 explicit alpha bytes; complete top-left RGBA only",results}));
