// Genuine pinned Three.js r188 GLTFExporter. Comparator scope is a basic
// unlit triangle versus physical triangles, not Tria-only active rejection.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync, writeFileSync, mkdirSync} from "node:fs";
import {join,resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]), out=resolve(process.argv[3]);
const sha=b=>createHash("sha256").update(b).digest("hex");
const pins=[
 ["examples/jsm/exporters/GLTFExporter.js",93934,"bc17453e908391123e9c53ea8a2161bb89c0d34f7bea42ebebc469107b148f9d"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]
];
for(const [n,len,h] of pins){const b=readFileSync(resolve(root,n));assert.equal(b.length,len);assert.equal(sha(b),h);}
const T=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);
const {GLTFExporter}=await import(pathToFileURL(resolve(root,"examples/jsm/exporters/GLTFExporter.js")).href);
assert.equal(T.REVISION,"188");
if(!globalThis.FileReader)globalThis.FileReader=class FileReader{
 result=null;
 onloadend=null;
 readAsArrayBuffer(blob){blob.arrayBuffer().then(b=>{this.result=b;this.onloadend?.({target:this});});}
};
const shape=new T.BufferGeometry();
shape.setAttribute("position",new T.Float32BufferAttribute([-.7,-.7,0,.7,-.7,0,0,.7,0],3));
shape.setAttribute("normal",new T.Float32BufferAttribute([0,0,1,0,0,1,0,0,1],3));
shape.setAttribute("uv",new T.Float32BufferAttribute([0,0,1,0,.5,1],2));shape.setIndex([0,1,2]);
const U="KHR_materials_unlit", X=["KHR_materials_emissive_strength","KHR_materials_clearcoat","KHR_materials_sheen","KHR_materials_iridescence","KHR_materials_specular","KHR_materials_anisotropy","KHR_materials_ior"].sort();
const basic=new T.MeshBasicMaterial({color:new T.Color(.125,.25,.5),opacity:.75,alphaTest:.5,side:T.DoubleSide});
const physical=new T.MeshPhysicalMaterial({
 color:new T.Color(.125,.25,.5),opacity:.75,transparent:true,side:T.DoubleSide,
 emissive:new T.Color(.25,0,0),emissiveIntensity:2,
 clearcoat:.5,clearcoatRoughness:.25,
 sheen:1,sheenColor:new T.Color(.25,.5,.75),sheenRoughness:.5,
 iridescence:.5,iridescenceIOR:1.4,iridescenceThicknessMinimum:100,iridescenceThicknessMaximum:300,
 ior:1.75,specularIntensity:.5,specularColor:new T.Color(.5,.75,1),anisotropy:.5,anisotropyRotation:.25
});
const optical=physical.clone();optical.transmission=.75;optical.transparent=false;optical.opacity=1;
function mesh(name,m,x=0){const n=new T.Mesh(shape,m);n.name=name;n.position.x=x;return n;}
function material(doc,name){const n=doc.nodes.find(n=>n.name===name);return doc.materials[doc.meshes[n.mesh].primitives[0].material];}
function decode(b){assert.equal(b.toString("ascii",0,4),"glTF");assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);const n=b.readUInt32LE(12);assert.equal(b.toString("ascii",16,20),"JSON");return JSON.parse(b.toString("utf8",20,20+n));}
function keys(m){return Object.keys(m.extensions??{}).sort();}
function basicCheck(d,n){const m=material(d,n);assert.deepEqual(keys(m),[U]);assert.deepEqual(m.extensions[U],{});assert.deepEqual(m.pbrMetallicRoughness.baseColorFactor,[.125,.25,.5,.75]);assert.equal(m.alphaMode,"MASK");assert.equal(m.alphaCutoff,.5);assert.equal(m.doubleSided,true);}
function physicalCheck(d,n){const m=material(d,n);assert.deepEqual(keys(m),X);assert.equal(m.extensions.KHR_materials_emissive_strength.emissiveStrength,2);assert.equal(m.extensions.KHR_materials_clearcoat.clearcoatFactor,.5);assert.equal(m.extensions.KHR_materials_ior.ior,1.75);assert.deepEqual(m.pbrMetallicRoughness.baseColorFactor,[.125,.25,.5,.75]);assert.equal(m.alphaMode,"BLEND");assert.equal(m.doubleSided,true);}
mkdirSync(out,{recursive:true});
const cases=[
 ["basic-mask",[mesh("basic",basic)],d=>basicCheck(d,"basic")],
 ["physical-blend",[mesh("physical",physical)],d=>physicalCheck(d,"physical")],
 ["mixed",[mesh("basic",basic,-.25),mesh("physical",physical,.25)],d=>{basicCheck(d,"basic");physicalCheck(d,"physical");assert.deepEqual(d.extensionsUsed.slice().sort(),[...X,U].sort());}],
 ["physical-optical",[mesh("optical",optical)],d=>{const m=material(d,"optical");assert.ok(!keys(m).includes(U));assert.equal(m.extensions.KHR_materials_transmission.transmissionFactor,.75);assert.ok(keys(m).includes("KHR_materials_transmission"));}]
];
for(const [name,nodes,check] of cases){
 const scene=new T.Scene(); scene.add(...nodes);scene.updateMatrixWorld(true);
 const before=nodes.map(n=>[n.uuid,n.material.uuid,n.geometry.uuid,n.position.toArray()]);
 const ab=await new GLTFExporter().parseAsync(scene,{binary:true,trs:true,onlyVisible:true});
 const b=Buffer.from(ab); const d=decode(b);check(d);
 assert.deepEqual(nodes.map(n=>[n.uuid,n.material.uuid,n.geometry.uuid,n.position.toArray()]),before);
 assert.ok(nodes.every(n=>n.parent===scene));
 writeFileSync(join(out,name+".glb"),b);
 console.log("R100_UNLIT_OFFICIAL "+JSON.stringify({revision:188,case:name,bytes:b.length,sha256:sha(b),extensions:d.extensionsUsed.slice().sort(),sourceUnchanged:true,hex:b.toString("hex")}));
}
shape.dispose();basic.dispose();physical.dispose();optical.dispose();
