// Genuine pinned Three.js r188 positive counterpart. Object reference identity
// across authored tree traversal; not a Tria registered ID/part/budget API.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
const root=resolve(process.argv[2]),pins=[["build/three.core.js",1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"],["build/three.module.js",675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"],["package.json",3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"],["src/core/BufferGeometry.js",34902,"79c0b84ed8b320aedad9b3a2e64e114d774989a605c7845fe830d7d09432132d"],["src/core/Layers.js",2258,"a90037cd68fd934c8e5ec756e78bf9ce3a3b0eedab156e26aaf7b7be8e540a41"],["src/core/Object3D.js",44065,"14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7"],["src/materials/Material.js",44330,"f9693fb139a7bb39b4416818c5c3e3304fb7b8ff47c23434871c2ec1026caf2d"],["src/objects/Line.js",9040,"b9dcb1f7d269e4a954dcfbf89a86aef49e6e607eaa1f231760ba8e9adfd3b268"],["src/objects/Mesh.js",14315,"420c1074414ad2473d19bbcdca064fb47124ca552364019ebd7efe64b3419e4d"],["src/objects/Points.js",6398,"7d9dd5dd46aa654cd1a660bbb5a93f0d6169bdf6c65573bb1fac8fca29765360"]];
for(const [n,size,h]of pins){const raw=readFileSync(resolve(root,n));assert.equal(raw.length,size);assert.equal(createHash("sha256").update(raw).digest("hex"),h);}
const T=await import(pathToFileURL(resolve(root,"build/three.module.js")).href);
assert.equal(T.REVISION,"188");
const s=new T.Scene(),hidden=new T.Group();hidden.visible=false;hidden.name="hidden group";s.add(hidden);
const g=new T.BufferGeometry(),g2=new T.BufferGeometry(),m=new T.MeshBasicMaterial(),m2=new T.MeshBasicMaterial();
function named(x,name,mask,parent){x.name=name;x.layers.mask=mask;parent.add(x);return x;}
const panel=named(new T.Mesh(g,m),"panel",1,s),copy=named(panel.clone(),"hidden clone",0x80000000,hidden);
const line=named(new T.Line(g,m2),"line",2,s),point=named(new T.Points(g2,m),"point",0,s);
const cloneG=g.clone(),cloneM=m.clone(),ind=named(new T.Mesh(cloneG,cloneM),"independent",7,hidden);
assert(copy.geometry===g&&copy.material===m&&ind.geometry!==g&&ind.material!==m);
function uses(field,target,visible=false){const out=[];s[visible?"traverseVisible":"traverse"](o=>{if(o[field]===target)out.push([o.name,o.layers.mask>>>0]);});return out.sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0);}
const before=[uses("geometry",g),uses("material",m),uses("geometry",g2),uses("material",m2),uses("geometry",cloneG),uses("material",cloneM)];
const visible=[uses("geometry",g,true),uses("material",m,true)];
assert.deepEqual(before,[[["hidden clone",2147483648],["line",2],["panel",1]],[["hidden clone",2147483648],["panel",1],["point",0]],[["point",0]],[["line",2]],[["independent",7]],[["independent",7]]]);
assert.deepEqual(visible,[[["line",2],["panel",1]],[["panel",1],["point",0]]]);
copy.geometry=cloneG;copy.material=cloneM;s.remove(line);
const after=[uses("geometry",g),uses("material",m),uses("geometry",cloneG),uses("material",cloneM),uses("material",m2)];
assert.deepEqual(after,[[["panel",1]],[["panel",1],["point",0]],[["hidden clone",2147483648],["independent",7]],[["hidden clone",2147483648],["independent",7]],[]]);
console.log(JSON.stringify({scope:"r188 authored Object3D traversal and exact geometry/material reference equality",revision:T.REVISION,before,visible,after,hiddenAndZeroMasks:true,cloneIdentity:true,reassignDetach:true,noRenderer:true,noTriaPartIdBudgetOrDisposalParity:true}));
