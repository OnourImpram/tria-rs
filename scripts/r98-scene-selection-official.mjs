// Genuine pinned Three.js r188 GLTFLoader ordinary valid static authored scenes only.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2]),sha=b=>createHash("sha256").update(b).digest("hex");
const pins=[["examples/jsm/loaders/GLTFLoader.js",119952,"717f702725ebd3b22b5af22f89695b6389b4e0d9c8b5c30ac2a1031f1ed4a671"],["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"]];
for(const [n,len,h]of pins){const b=readFileSync(resolve(root,n));assert.equal(b.length,len);assert.equal(sha(b),h);}
const T=await import(pathToFileURL(resolve(root,"build/three.module.js")).href),{GLTFLoader}=await import(pathToFileURL(resolve(root,"examples/jsm/loaders/GLTFLoader.js")).href);assert.equal(T.REVISION,"188");
if(!globalThis.ProgressEvent)globalThis.ProgressEvent=class ProgressEvent extends Event{constructor(type,options={}){super(type);this.lengthComputable=options.lengthComputable??false;this.loaded=options.loaded??0;this.total=options.total??0;}};
const Q=JSON.parse(readFileSync(new URL("./r98-scene-selection-expected.json",import.meta.url),"utf8"));assert.equal(Q.schema,"r98-authored-gltf-scene-selection-v1");
const outputs=[];
for(const [tag,pin] of [["json",Q.json.official_json],["glb",Q.glb.official_glb]]){
 const wire=Buffer.from(pin.hex,"hex");assert.equal(wire.length,pin.bytes);assert.equal(sha(wire),pin.sha256);const source=tag==="json"?wire.toString("ascii"):wire.buffer.slice(wire.byteOffset,wire.byteOffset+wire.byteLength);
 const gltf=await new GLTFLoader().parseAsync(source,"");assert.equal(gltf.scenes.length,3);assert.strictEqual(gltf.scene,gltf.scenes[1]);const scenes=[];
 for(let i=0;i<3;i++){const s=gltf.scenes[i];s.updateMatrixWorld(true);assert.equal(s.userData.sourceScene,i);const nodes=[];for(const n of s.children)n.traverse(o=>nodes.push(o));const want=Q.scenes[i];assert.deepEqual(nodes.map(o=>o.userData.sourceNode),want.map(r=>r.source));assert.deepEqual(s.children.map(o=>o.userData.sourceNode),want.filter(r=>r.parent===null).map(r=>r.source));const rows=[];
  for(const [j,o]of nodes.entries()){const r=want[j];assert.deepEqual(o.position.toArray(),r.local);assert.deepEqual(o.matrixWorld.elements.slice(12,15),r.world);assert.equal(o.parent===s?null:o.parent.userData.sourceNode,r.parent);assert.deepEqual(o.children.map(c=>c.userData.sourceNode),r.children);assert.equal(Boolean(o.isMesh),r.mesh!==null);
   if(r.mesh!==null){assert.deepEqual([...o.geometry.getAttribute("position").array],Q.positions.flat());assert.deepEqual([...o.geometry.getAttribute("normal").array],Q.normals.flat());assert.deepEqual([...o.geometry.index.array],Q.indices);assert.ok(o.material.isMeshBasicMaterial);assert.deepEqual(o.material.color.toArray(),Q.rgba[r.mesh].slice(0,3).map(v=>v/255));assert.equal(o.material.opacity,1);}
   rows.push({source:r.source,parent:r.parent,local:r.local,world:r.world,mesh:r.mesh});}
  scenes.push({ordinal:i,sourceScene:s.userData.sourceScene,roots:s.children.map(o=>o.userData.sourceNode),rows});}
 // Three may uniquify duplicate scene/object names. Compare authored ordinal/tree identities, not raw name or malformed policy parity.
 outputs.push({tag,wire:pin.sha256,default:1,scenes});
}
console.log("R98_SCENE_OFFICIAL "+JSON.stringify({revision:188,scope:"valid ordinary authored scene ordinal, static indexed positions/normals and local/world TRS, opaque unlit colors; no raw name uniquification, exporter, renderer, malformed policy, cap, animation or skin parity",outputs}));
