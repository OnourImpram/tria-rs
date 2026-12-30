// Genuine pinned r188 positive counterpart. Material arrays/groups and independent
// Mesh resource/layer references, not a Tria per-part transaction or cap API.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
const root=resolve(process.argv[2]),pins=[["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"],["src/core/BufferGeometry.js",34902,"79c0b84ed8b320aedad9b3a2e64e114d774989a605c7845fe830d7d09432132d"],["src/core/Layers.js",2258,"a90037cd68fd934c8e5ec756e78bf9ce3a3b0eedab156e26aaf7b7be8e540a41"],["src/core/Object3D.js",44065,"14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7"],["src/materials/Material.js",44330,"f9693fb139a7bb39b4416818c5c3e3304fb7b8ff47c23434871c2ec1026caf2d"],["src/objects/Line.js",9040,"b9dcb1f7d269e4a954dcfbf89a86aef49e6e607eaa1f231760ba8e9adfd3b268"],["src/objects/Mesh.js",14315,"420c1074414ad2473d19bbcdca064fb47124ca552364019ebd7efe64b3419e4d"],["src/objects/Points.js",6398,"7d9dd5dd46aa654cd1a660bbb5a93f0d6169bdf6c65573bb1fac8fca29765360"]];
for(const [n,size,h]of pins){const raw=readFileSync(resolve(root,n));assert.equal(raw.length,size);assert.equal(createHash("sha256").update(raw).digest("hex"),h);}
const T=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);
assert.equal(T.REVISION,"188");
const g=[new T.BufferGeometry(),new T.BufferGeometry()],m=[new T.MeshBasicMaterial(),new T.MeshBasicMaterial(),new T.MeshBasicMaterial()];
g[0].setAttribute("position",new T.Float32BufferAttribute([-1,0,0,0,0,0,-.5,1,0,0,0,0,1,0,0,.5,1,0],3));
g[0].addGroup(0,3,0);g[0].addGroup(3,3,1);
g[1].copy(g[0]);
const rootNode=new T.Group(),panel=new T.Mesh(g[0],[m[0],m[1]]),peer=new T.Mesh(g[0],[m[0],m[1]]);
rootNode.add(panel,peer);panel.layers.set(0);peer.layers.set(31);
const rows=[];const snap=name=>{
 const groupRows=panel.geometry.groups.map(x=>[x.start,x.count,x.materialIndex]);
 const a=[g.indexOf(panel.geometry),panel.material.map(v=>m.indexOf(v)),panel.layers.mask>>>0];
 const b=[g.indexOf(peer.geometry),peer.material.map(v=>m.indexOf(v)),peer.layers.mask>>>0];
 rows.push({name,groups:groupRows,panel:a,peer:b});
};
snap("initial");
panel.geometry=g[1];panel.material=[m[2],m[0]];panel.layers.disableAll();snap("independent assignments");
rootNode.visible=false;panel.material=[m[1],m[2]];panel.layers.set(31);snap("hidden rebind");
assert.deepEqual(rows,[
 {name:"initial",groups:[[0,3,0],[3,3,1]],panel:[0,[0,1],1],peer:[0,[0,1],2147483648]},
 {name:"independent assignments",groups:[[0,3,0],[3,3,1]],panel:[1,[2,0],0],peer:[0,[0,1],2147483648]},
 {name:"hidden rebind",groups:[[0,3,0],[3,3,1]],panel:[1,[1,2],2147483648],peer:[0,[0,1],2147483648]}]);
assert.notEqual(panel.geometry,peer.geometry);assert.notEqual(panel.material,peer.material);
console.log(JSON.stringify({scope:"r188 BufferGeometry groups and separate Mesh material/geometry/layer assignments",revision:T.REVISION,rows,noRenderer:true,independentReferenceIdentity:true,noAtomicMultipartBudgetParityClaim:true}));
