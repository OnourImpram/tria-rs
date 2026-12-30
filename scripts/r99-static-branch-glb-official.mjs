// Genuine r188 GLTFExporter, ordinary static selected object and explicit shell equivalents only.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),sha=b=>createHash("sha256").update(b).digest("hex");
const pins=[
 ["examples/jsm/exporters/GLTFExporter.js",93934,"bc17453e908391123e9c53ea8a2161bb89c0d34f7bea42ebebc469107b148f9d"],
 ["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],
 ["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],
 ["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]
];
for(const [n,len,h]of pins){const b=readFileSync(resolve(root,n));assert.equal(b.length,len);assert.equal(sha(b),h);}
const T=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);
const {GLTFExporter}=await import(pathToFileURL(resolve(root,"examples/jsm/exporters/GLTFExporter.js")).href);
assert.equal(T.REVISION,"188");
if(!globalThis.FileReader)globalThis.FileReader=class FileReader{
 result=null;
 onloadend=null;
 readAsArrayBuffer(blob){blob.arrayBuffer().then(b=>{this.result=b;this.onloadend?.({target:this});});}
};
const positions=[-.25,-.25,0,.25,-.25,0,0,.25,0],normals=[0,0,1,0,0,1,0,0,1],uv=[0,0,1,0,.5,1];
const geom=new T.BufferGeometry();
geom.setAttribute("position",new T.Float32BufferAttribute(positions,3));
geom.setAttribute("normal",new T.Float32BufferAttribute(normals,3));
geom.setAttribute("uv",new T.Float32BufferAttribute(uv,2));geom.setIndex([0,1,2]);
const red=new T.MeshBasicMaterial({color:new T.Color(1,0,0)}),green=new T.MeshBasicMaterial({color:new T.Color(0,1,0)});
function group(name,pos=[0,0,0],scale=[1,1,1]){const n=new T.Group();n.name=name;n.position.fromArray(pos);n.scale.fromArray(scale);return n;}
function mesh(name,material,pos){const n=new T.Mesh(geom,material);n.name=name;n.position.fromArray(pos);return n;}
const ancestor=group("ancestor",[1,0,0],[2,1,1]),selected=group("selected",[-.5,0,0]);
const a=mesh("red-a",red,[-.5,-.5,0]),b=mesh("red-b",red,[.5,-.5,0]),g=mesh("green",green,[0,.5,0]),masked=group("masked");
const scene=new T.Scene();scene.add(ancestor);ancestor.add(selected);selected.add(a,b,g,masked);
const hidden=mesh("hidden",red,[0,0,0]);hidden.visible=false;selected.add(hidden);
const sibling=mesh("sibling",green,[0,1,0]);ancestor.add(sibling);scene.updateMatrixWorld(true);
const world=()=>[a,b,g].map(x=>x.getWorldPosition(new T.Vector3()).toArray());
const before=world();assert.deepEqual(before,[[-1,-.5,0],[1,-.5,0],[0,.5,0]]);
const options={binary:true,trs:true,onlyVisible:true};
const direct=await new GLTFExporter().parseAsync(selected,options);
assert.equal(selected.parent,ancestor);assert.deepEqual(ancestor.children,[selected,sibling]);assert.deepEqual(world(),before);
const shell=group("ancestor",ancestor.position.toArray(),ancestor.scale.toArray());
const copy=selected.clone(true);shell.add(copy);const isolated=new T.Scene();isolated.add(shell);isolated.updateMatrixWorld(true);
assert.deepEqual(copy.children.slice(0,3).map(x=>x.getWorldPosition(new T.Vector3()).toArray()),before);
const full=await new GLTFExporter().parseAsync(isolated,options);
assert.equal(selected.parent,ancestor);assert.deepEqual(ancestor.children,[selected,sibling]);assert.deepEqual(world(),before);assert.strictEqual(a.geometry,geom);assert.strictEqual(a.material,red);
for(const [caseName,ab]of [["direct-local",direct],["explicit-shell",full]]){
 assert.ok(ab instanceof ArrayBuffer);const wire=Buffer.from(ab);assert.ok(wire.length<16000);console.log("R99_BRANCH_OFFICIAL "+JSON.stringify({revision:188,case:caseName,bytes:wire.length,sha256:sha(wire),hex:wire.toString("hex"),sourceWorld:before,sourceUnchanged:true}));
}
geom.dispose();red.dispose();green.dispose();
