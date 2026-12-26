// Actual pinned official r188 finite multi-camera authoring on original values.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
assert.equal(process.argv.length,4);
const root=resolve(process.argv[2]),archive=readFileSync(resolve(process.argv[3]));
const h=b=>createHash("sha256").update(b).digest("hex");
assert.equal(archive.length,4490394);
assert.equal(h(archive),"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9");
const pins={
 "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
 "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
 "package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
 "LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc",
};
for(const [name,hash] of Object.entries(pins))assert.equal(h(readFileSync(resolve(root,name))),hash,name);
const exporterPath=resolve(root,"examples/jsm/exporters/GLTFExporter.js");
const code=readFileSync(exporterPath);
const blob=createHash("sha1").update(Buffer.from("blob "+code.length+"\0")).update(code).digest("hex");
assert.equal(blob,"0e39f51964593a4cc9e7a708b52c4a44cc02fc54");
const T=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);
assert.equal(T.REVISION,"188");
const {GLTFExporter}=await import(pathToFileURL(exporterPath).href);
const scene=new T.Scene(),rig=new T.Object3D();
rig.name="Rig";rig.position.set(2,1,3);rig.setRotationFromAxisAngle(new T.Vector3(0,1,0),Math.PI/2);
scene.add(rig);
const a=new T.PerspectiveCamera(T.MathUtils.radToDeg(0.8),1.5,0.125,64);
a.name="Shared A";a.position.set(0,0,2);
const b=new T.PerspectiveCamera(T.MathUtils.radToDeg(0.8),1.5,0.125,64);
b.name="Animated view";b.position.set(0,0,3);
const c=new T.OrthographicCamera(-2,2,1.5,-1.5,0,20);
c.name="Finite ortho";c.position.set(1,0,2);
rig.add(c,b,a);
scene.updateMatrixWorld(true);
const near=(actual,expected)=>{assert.equal(actual.length,expected.length);for(let i=0;i<actual.length;i++)assert.ok(Math.abs(actual[i]-expected[i])<1e-12,actual+" != "+expected);};
const doc=await new GLTFExporter().parseAsync(scene,{binary:false,trs:true,onlyVisible:true});
assert.equal(doc.cameras.length,3);assert.ok(!doc.buffers);assert.equal(doc.nodes.length,4);
const by=new Map(doc.nodes.map((n,i)=>[n.name,{node:n,index:i}]));
const r=by.get("Rig").node;
assert.deepEqual(r.children.map(i=>doc.nodes[i].name),["Finite ortho","Animated view","Shared A"]);
near(r.translation,[2,1,3]);near(r.rotation,[0,Math.SQRT1_2,0,Math.SQRT1_2]);
const cases=[];
for(const [obj,xyz,type] of [[a,[4,1,3],"perspective"],[b,[5,1,3],"perspective"],[c,[4,1,2],"orthographic"]]){
 const n=by.get(obj.name).node,def=doc.cameras[n.camera],eye=obj.getWorldPosition(new T.Vector3()).toArray();
 near(eye,xyz);near(n.translation,obj.position.toArray());
 assert.equal(def.type,type);assert.equal(def.name,obj.name);
 if(type==="perspective")near([def.perspective.aspectRatio,def.perspective.yfov,def.perspective.znear,def.perspective.zfar],[1.5,0.8,0.125,64]);
 else near([def.orthographic.xmag,def.orthographic.ymag,def.orthographic.znear,def.orthographic.zfar],[2,1.5,0,20]);
 cases.push({name:obj.name,resource:n.camera,type,eye,local:n.translation,projection:def[type]});
}
assert.equal(new Set(cases.map(c=>c.resource)).size,3);
console.log(JSON.stringify({classification:"official_r188_finite_authored_multi_camera_export",archiveSha256:h(archive),exporterBlob:blob,exporterSha256:h(code),revision:T.REVISION,children:r.children.map(i=>doc.nodes[i].name),cases,scope:"Actual finite Three.js scene cameras and ordered hierarchy; no absent/infinite metadata, alias, animation, renderer or whole-format parity."},null,2));
