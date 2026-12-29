// Actual pinned Three.js r188 PCDLoader parses an independently authored ordinary binary file.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),f=n=>readFileSync(resolve(root,n)),sha=b=>createHash("sha256").update(b).digest("hex");
const loader="examples/jsm/loaders/PCDLoader.js";
assert.equal(sha(f(loader)),"5931640bfcba801effbf6d6c5e73fdb318488d310dff14bf46aea016e867bf79");
assert.equal(sha(f("build/three.core.js")),"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7");
assert.equal(sha(f("build/three.module.js")),"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d");
assert.equal(sha(f("package.json")),"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196");
const THREE=await import(pathToFileURL(resolve(root,"build/three.module.js")));
const {PCDLoader}=await import(pathToFileURL(resolve(root,loader)));
assert.equal(THREE.REVISION,"188");
const p=[-0,0,.25,.75,-.5,.25,-0,0,.25,-.5,.75,.25],n=[-0,2,-1,1,0,-0,0,0,0,.25,.5,.75],rgb=[0x0080ff,0xff7f01,0x1140f0,0x010203];
const results=[];
for(const colored of [false,true]){
 const u=colored?[" rgb"," 4"," U"," 1"]:["","","",""],stride=colored?28:24;
 const header=Buffer.from("# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z"+u[0]+"\nSIZE 4 4 4 4 4 4"+u[1]+"\nTYPE F F F F F F"+u[2]+"\nCOUNT 1 1 1 1 1 1"+u[3]+"\nWIDTH 4\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 4\nDATA binary\n");
 const body=Buffer.alloc(4*stride);
 for(let i=0;i<4;i++){
  for(let j=0;j<3;j++){body.writeFloatLE(p[3*i+j],stride*i+4*j);body.writeFloatLE(n[3*i+j],stride*i+12+4*j);}
  if(colored)body.writeUInt32LE(rgb[i],stride*i+24);
 }
 const wire=Buffer.concat([header,body]);assert.equal(sha(wire),colored?"c3023ddd23f641b3aa8c3eb3f5bc9efd7d5f94976ff4a4576262f87c577a13e8":"50c2da6011ab48bd95ecc66e081045c158053fbb53e253d40c4a7595e81af1d0");
 const object=new PCDLoader().parse(wire.buffer.slice(wire.byteOffset,wire.byteOffset+wire.byteLength));
 const g=object.geometry;assert.ok(object.isPoints);assert.equal(g.getIndex(),null);
 const positions=[...g.getAttribute("position").array],normals=[...g.getAttribute("normal").array];
 assert.deepEqual(positions,p);assert.deepEqual(normals,n);
 const colors=colored?[...g.getAttribute("color").array]:null;
 if(colored)for(let i=0;i<4;i++)for(let j=0;j<3;j++){
  const s=((rgb[i]>>[16,8,0][j])&255)/255,want=s<=.04045?s/12.92:Math.pow((s+.055)/1.055,2.4);
  assert.ok(Math.abs(colors[3*i+j]-want)<1e-6);
 }else assert.equal(g.getAttribute("color"),undefined);
 const pack=values=>{const b=Buffer.alloc(4*values.length);values.forEach((v,i)=>b.writeFloatLE(v,4*i));return b.toString("hex");};
 results.push({case:colored?"colored":"plain",wire:wire.toString("hex"),positions:pack(positions),normals:pack(normals),linearRgb:colors,nonIndexed:true});
 g.dispose();object.material.dispose();
}
console.log("R89_PCD_EXPORT_OFFICIAL "+JSON.stringify({revision:188,scope:"positive binary PCD parser only; ordered F32 positions and authored normals, optional linear RGB; no exporter, alpha or renderer parity",results}));
