// Genuine pinned official r188 valid triangle/point streams only; independent original wire.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import {pathToFileURL} from "node:url";
const [ref,oraclePath,out]=process.argv.slice(2),h=b=>crypto.createHash("sha256").update(b).digest("hex");
const pins={
 "examples/jsm/loaders/PLYLoader.js":"f6890c15fd623e7aa5130ddff91694771600499225a87f3c45541be6744fcf9f",
 "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
 "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
 "package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
 "LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc"
};
for(const [n,p] of Object.entries(pins))assert.equal(h(fs.readFileSync(path.join(ref,n))),p);
const url=n=>pathToFileURL(path.resolve(ref,n)).href;
const {REVISION}=await import(url("build/three.module.js"));assert.equal(REVISION,"188");
const {PLYLoader}=await import(url("examples/jsm/loaders/PLYLoader.js"));
const oracleRaw=fs.readFileSync(oraclePath),o=JSON.parse(oracleRaw);assert.equal(o.classification,"pure_R75_original_PLY_wire_and_analytic_controls");
const cases=o.cases.filter(x=>x.mode!=="lines"&&x.encoding!=="seam");assert.equal(cases.length,7);
const rows=[];
for(const c of cases){
 const wire=Buffer.from(c.hex,"hex");assert.equal(wire.length,c.bytes);assert.equal(h(wire),c.sha256);
 const data=wire.buffer.slice(wire.byteOffset,wire.byteOffset+wire.byteLength),g=new PLYLoader().parse(data);
 try{
  const pos=[...g.getAttribute("position").array],norm=[...g.getAttribute("normal").array],uv=[...g.getAttribute("uv").array],color=g.getAttribute("color"),rgb=Array.from({length:3},(_,i)=>[color.getX(i),color.getY(i),color.getZ(i)]);
  assert.deepEqual(pos,o.positions.flat());assert.deepEqual(norm,o.normals.flat());assert.deepEqual(uv,o.rawUV.flat());assert.deepEqual(rgb,o.rgba.map(v=>v.slice(0,3)));
  const indices=g.index?[...g.index.array]:null;assert.deepEqual(indices,c.mode==="triangles"?o.triangleIndices:null);
  rows.push({encoding:c.encoding,mode:c.mode,source:c.sha256,positions:pos,normals:norm,rawUV:uv,rgb,indices});
 }finally{g.dispose();}
}
fs.writeFileSync(out,JSON.stringify({classification:"actual_official_r188_original_PLY_valid_streams",revision:REVISION,oracleSha256:h(oracleRaw),rows,scope:"valid ordered triangle and point positions, authored normals, raw UV and RGB endpoints only; no edge/seam/alpha/malformed/renderer parity"},null,2)+"\n");
