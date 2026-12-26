// Genuine official r188 OBJ and MTL parse of exact own wire, no image/DOM/network.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {pathToFileURL} from "node:url";
import crypto from "node:crypto";
const [ref,oraclePath,out]=process.argv.slice(2);
const h=b=>crypto.createHash("sha256").update(b).digest("hex"),read=p=>fs.readFileSync(p);
const pins={
 "examples/jsm/loaders/OBJLoader.js":"355484026ac163fdeceececaa943b0473a2e169444015cd2209cc7d27b5b894d",
 "examples/jsm/loaders/MTLLoader.js":"19ea5563d215d4b2bb4ac2f8d84a6f2cb208d0ef560c7c4946e09ac6c29a919e",
 "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
 "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
 "package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
 "LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc"
};
for(const [n,d] of Object.entries(pins))assert.equal(h(read(path.join(ref,n))),d);
const url=n=>pathToFileURL(path.resolve(ref,n)).href;
const {REVISION}=await import(url("build/three.module.js"));assert.equal(REVISION,"188");
const {OBJLoader}=await import(url("examples/jsm/loaders/OBJLoader.js"));
const {MTLLoader}=await import(url("examples/jsm/loaders/MTLLoader.js"));
const raw=read(oraclePath),o=JSON.parse(raw);
assert.equal(o.classification,"pure_original_R74_OBJ_MTL_wire_and_analytic_reference");
function bytes(x){const b=Buffer.from(x.hex,"hex");assert.equal(b.toString("hex"),x.hex);assert.equal(b.length,x.bytes);assert.equal(h(b),x.sha256);return b;}
for(const x of [o.obj,o.mtl,o.second,...Object.values(o.sidecars)])bytes(x);
const loader=new OBJLoader(),group=loader.parse(bytes(o.obj).toString("utf8"));
assert.deepEqual(group.materialLibraries,o.officialLibraries);
assert.equal(group.children.length,3);
const rows=[];
for(let i=0;i<3;i++){
 const c=group.children[i],e=o.geometry[i],g=c.geometry;
 assert.equal(c.name,e.name);assert.equal(c.type,e.kind);assert.equal(c.material.name,e.material);assert.equal(g.index,null);
 assert.deepEqual([...g.getAttribute("position").array],e.positions);
 const row={name:c.name,kind:c.type,material:c.material.name,positions:[...g.getAttribute("position").array],indices:null};
 if(i===0){row.normal=[...g.getAttribute("normal").array];row.rawUv=[...g.getAttribute("uv").array];row.rgb=[...g.getAttribute("color").array];assert.deepEqual(row.normal,e.normal);assert.deepEqual(row.rawUv,e.rawUv);assert.deepEqual(row.rgb,e.rgb);}
 rows.push(row);g.dispose();c.material.dispose();
}
const mtl=new MTLLoader(),p=mtl.parse(bytes(o.mtl).toString("utf8"),"");
const second=mtl.parse(bytes(o.second).toString("utf8"),"");
const m={...p.materialsInfo,...second.materialsInfo};assert.deepEqual(m,o.officialMtl);
const tex=p.getTextureParams(m.Painted.map_kd,{});assert.deepEqual(tex.scale.toArray(),[2,.5]);assert.deepEqual(tex.offset.toArray(),[.125,.25]);assert.equal(tex.url,"./tile image.tga");
const emissive=p.getTextureParams(m.Painted.map_ke,{});assert.deepEqual(emissive.offset.toArray(),[.25,.125]);assert.equal(emissive.url,"emissive Ç.tga");
// Parse metadata only; never ask MTLLoader to create/preload mapped material.
assert.equal(Object.keys(p.materials).length,0);assert.equal(Object.keys(second.materials).length,0);
fs.writeFileSync(out,JSON.stringify({classification:"actual_official_r188_OBJ_MTL_wire_reference",revision:REVISION,oracleSha256:h(raw),objSha256:o.obj.sha256,geometry:rows,materialLibraries:group.materialLibraries,mtl:m,params:{baseColor:{scale:tex.scale.toArray(),offset:tex.offset.toArray(),url:tex.url},emissive:{scale:emissive.scale.toArray(),offset:emissive.offset.toArray(),url:emissive.url}},externalFetch:false,scope:"ordered valid geometry and authored MTL metadata only; no material creation, image decode, renderer parity or malformed-input comparison"},null,2)+"\n");
