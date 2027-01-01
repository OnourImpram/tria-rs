// Genuine pinned Three.js r188 TextureLoader browser delegation for BMP.
// The browser's image decode is the reference, not a Three custom BMP codec
// and not a renderer or broad format-parity claim.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {createServer} from "node:http";
import {readFileSync} from "node:fs";
import {createRequire} from "node:module";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";

const root=resolve(process.argv[2]??"");
const playwrightPath=process.argv[3];
assert.ok(playwrightPath,"usage: node r109-bmp32-bgrx-reference.mjs THREE_PACKAGE_ROOT PLAYWRIGHT_PACKAGE_JSON");
const require=createRequire(pathToFileURL(resolve(playwrightPath)));
assert.equal(require("playwright/package.json").version,"1.62.1");
const {chromium}=require("playwright");
const read=n=>readFileSync(resolve(root,n)),sha=b=>createHash("sha256").update(b).digest("hex");
assert.equal(JSON.parse(read("package.json")).version,"0.188.0");
const pins={
 "src/loaders/ImageLoader.js":"1ff900a403c9dd1cfa32eddb795fe11007e58b23a5c01ae8374c24cfc28c3a88",
 "src/loaders/TextureLoader.js":"dcb288b122419e2d9fc148d493e520c9f86b4e41c4400ff5982cf19dfe7b78a0",
 "examples/jsm/loaders/MTLLoader.js":"19ea5563d215d4b2bb4ac2f8d84a6f2cb208d0ef560c7c4946e09ac6c29a919e",
 "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
 "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
};
for(const [name,hash] of Object.entries(pins))assert.equal(sha(read(name)),hash);
const raw=readFileSync(new URL("../crates/tria/tests/r109-bmp32-bgrx.tsv",import.meta.url));
assert.equal(sha(raw),"e033bceda63f7a7411d476398c90603b1f4214c529a9fd17629e3c9b624652ef");
const [h,...lines]=raw.toString("utf8").trimEnd().split("\n"),cols=h.split("\t");
const cases=lines.map(l=>Object.fromEntries(l.split("\t").map((v,i)=>[cols[i],v])))
 .filter(c=>c.wire.startsWith("424d")&&["legacy","target-legal"].includes(c.group));
assert.equal(cases.length,20);
const served=[];
const modules=new Map(["three.core.js","three.module.js"].map(n=>["/"+n,read("build/"+n)]));
const server=createServer((request,response)=>{
 if(request.method!=="GET"){response.writeHead(405).end();return;}
 if(request.url==="/"){response.writeHead(200,{"Content-Type":"text/html","Cache-Control":"no-store"}).end("<!doctype html><title>R109 local BMP32 reference</title>");return;}
 if(request.url==="/favicon.ico"){response.writeHead(204).end();return;}
 const bytes=modules.get(request.url);
 if(!bytes){response.writeHead(404).end();return;}
 served.push([request.url,sha(bytes)]);response.writeHead(200,{"Content-Type":"text/javascript","Cache-Control":"no-store"}).end(bytes);
});
await new Promise((r,j)=>server.listen(0,"127.0.0.1",r).once("error",j));
let browser;
try{
 // Actual provider runner pins Playwright and its Chromium. The reference
 // decodes CPU image/canvas pixels; no WebGPU flags or GPU inference.
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage();
 const origin="http://127.0.0.1:"+server.address().port;
 const observed=[];
 page.on("response",res=>{
  if(modules.has(new URL(res.url()).pathname))observed.push(res);
 });
 await page.goto(origin);
 const result=await page.evaluate(async rows=>{
  const THREE=await import("/three.module.js");
  const results=[];
  for(const c of rows){
   const input=Uint8Array.from(c.wire.match(/../g),v=>parseInt(v,16));
   const url=URL.createObjectURL(new Blob([input],{type:"image/bmp"}));
   let texture;
   try{
    texture=await new THREE.TextureLoader().loadAsync(url);
    const image=texture.image;
    if(!(image instanceof HTMLImageElement))throw Error("unexpected reference image object");
    const canvas=document.createElement("canvas");canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;
    const ctx=canvas.getContext("2d",{willReadFrequently:true});ctx.drawImage(image,0,0);
    const raw=ctx.getImageData(0,0,canvas.width,canvas.height).data;
    const rgba=Array.from(raw,x=>x.toString(16).padStart(2,"0")).join("");
    const opaque=raw.every((x,i)=>i%4!==3||x===255);
    results.push({case:c.case,revision:Number(THREE.REVISION),wire:c.wire,width:canvas.width,height:canvas.height,rawRgba:rgba,opaque,browserImage:true,rawParity:rgba===c.rgba});
    canvas.width=canvas.height=1;
   }finally{texture?.dispose();URL.revokeObjectURL(url);}
  }
  return results;
 },cases);
 assert.equal(served.length,2);assert.deepEqual(new Map(served),new Map([...modules].map(([k,b])=>[k,sha(b)])));
 assert.equal(observed.length,2);
 for(const r of observed){
  const path=new URL(r.url()).pathname;assert.equal(r.status(),200);assert.equal(sha(await r.body()),sha(modules.get(path)));
 }
 const browserVersion=browser.version();assert.equal(browserVersion,"151.0.7922.34");
 console.log("R109_BMP_OFFICIAL_META "+JSON.stringify({revision:188,playwright:"1.62.1",browserVersion,headless:true,servedModules:Object.fromEntries(served),sourcePins:pins,browserImageDelegation:true}));
 for(let i=0;i<cases.length;i++){
  const c=cases[i];assert.deepEqual(result[i],{case:c.case,revision:188,wire:c.wire,width:+c.w,height:+c.h,rawRgba:c.rgba,opaque:true,browserImage:true,rawParity:true});
  console.log("R109_BMP_OFFICIAL "+JSON.stringify(result[i]));
 }
}finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}
