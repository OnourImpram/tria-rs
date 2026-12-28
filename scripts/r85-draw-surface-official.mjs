// Actual official Three.js r188 comparator. One nearest geometric triangle per mesh,
// no renderer, skinning, scene-culling, material parity or GPU timing claim.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
const core=process.argv[2],coreSha256=createHash("sha256").update(readFileSync(core)).digest("hex");
assert.equal(coreSha256,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7");
const {REVISION,BufferGeometry,Float32BufferAttribute,Mesh,MeshBasicMaterial,DoubleSide,Raycaster,Vector3,Group}=await import(pathToFileURL(core).href);
assert.equal(REVISION,"188");
const material=new MeshBasicMaterial({side:DoubleSide});
const nearPositions=[14,0,2,12,2,2,12,0,2,14,0,1,12,2,1,12,0,1],nearIndices=[5,3,4,2,0,1],nearUV=[1,0,0,1,0,0,1,0,0,1,0,0];
const backPositions=[12,0,0,12,2,0,14,0,0],backIndices=[1,2,0],backUV=[0,0,0,1,1,0];
function geometry(p,i,uv){const g=new BufferGeometry();g.setAttribute("position",new Float32BufferAttribute(p,3));g.setAttribute("uv",new Float32BufferAttribute(uv,2));g.setIndex(i);return g;}
const front=new Mesh(geometry(nearPositions,nearIndices,nearUV),material);
const back=new Mesh(geometry(backPositions,backIndices,backUV),material);
const off=new Mesh(geometry(backPositions,backIndices,backUV),material);off.position.x=8;
const reflected=new Mesh(geometry(backPositions,backIndices,backUV),material),parent=new Group();parent.position.x=40;parent.scale.set(-2,.5,1);parent.add(reflected);
const morphGeometry=geometry(backPositions,backIndices,backUV);morphGeometry.morphAttributes.position=[new Float32BufferAttribute([0,0,0,0,0,0,2,0,0],3)];morphGeometry.morphTargetsRelative=true;
const morph=new Mesh(morphGeometry,material);morph.morphTargetInfluences[0]=.5;morph.position.set(.25,.25,.5);
for(const x of [front,back,off,parent,morph])x.updateMatrixWorld(true);
const packed=h=>({triangle:h.faceIndex,vertices:[h.face.a,h.face.b,h.face.c],weights:h.barycoord.toArray(),distance:h.distance,point:h.point.toArray(),uv:h.uv.toArray()});
const rows=[];
function near(name,mesh,origin,expected,fullCount=1){
  const ray=new Raycaster(new Vector3(...origin),new Vector3(0,0,-1),0,Infinity);
  const all=ray.intersectObject(mesh,false);assert.equal(all.length,fullCount,name);
  const h=packed(all[0]);assert.deepEqual(JSON.parse(JSON.stringify(h)),expected,name);rows.push({name,origin,allCount:all.length,nearest:h});
}
const F=(weights,x,y)=>({triangle:1,vertices:[2,0,1],weights,distance:6,point:[x,y,2],uv:[weights[1],weights[2]]});
near("near-not-far",front,[12.5,.25,8],F([.625,.25,.125],12.5,.25),2);
near("vertex-A",front,[12,0,8],F([1,0,0],12,0),2);
near("edge-AB",front,[13,0,8],F([.5,.5,0],13,0),2);
near("edge-AC",front,[12,1,8],F([.5,0,.5],12,1),2);
const B=(x,y,z,distance)=>({triangle:0,vertices:[1,2,0],weights:[.125,.25,.625],distance,point:[x,y,z],uv:[.25,.125]});
near("back-winding",back,[12.5,.25,8],B(12.5,.25,0,8));
near("closed-ray",back,[12.5,.25,0],B(12.5,.25,0,0));
near("offscreen-source",off,[20.5,.25,8],B(20.5,.25,0,8));
near("reflected-nonuniform-parent",reflected,[15,.125,8],B(15,.125,0,8));
near("morph-and-explicit-translation",morph,[13,.5,8],B(13,.5,.5,7.5));
console.log(JSON.stringify({scope:"Official Three.js r188 Mesh.raycast nearest per mesh, original face indices and barycoord; actual morph plus explicit translation, no skin/renderer parity",revision:REVISION,coreSha256,rows}));
