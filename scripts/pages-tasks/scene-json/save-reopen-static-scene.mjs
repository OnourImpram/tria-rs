// Save and reopen a structural scene JSON document, then check what is intentionally omitted.
// Run with the installed @tria-rs/web Node CPU module. No assets, GPU or output files.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {initTriaSync,TriaEngine} from "@tria-rs/web";
const wasm=readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm")));
initTriaSync(wasm);
const W=112,H=88,E=4,F=.85;
const R=[255,0,0,255],G=[0,255,0,255],B=[0,0,255,255],WHITE=[255,255,255,255],BLACK=[0,0,0,255];
const P=[-.25,-.25,0,.25,-.25,0,.25,.25,0,-.25,.25,0];
const INDICES=[0,1,2,0,2,3],UVS=[0,0,1,0,1,1,0,1];
const sha=b=>createHash("sha256").update(b).digest("hex");
const owners=[];
function make(){
 const e=new TriaEngine(W,H);owners.push(e);
 e.camera.lookAt({eye:[0,0,E],target:[0,0,0],up:[0,1,0],fovY:F});
 e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function mesh(e,name,material,position,parent=null,withUV=false){
 const geom=e.geometries.create({positions:P,indices:INDICES,topology:"triangles",...(withUV?{uvs:UVS}:{})});
 const id=e.scene.addMesh(name,geom,material,{position,...(parent===null?{}:{parent})});
 return {id,geom,material};
}
function flat(e,color){return e.materials.create({baseColor:color.map(x=>x/255),unlit:true});}
function screen(x,y){return [Math.floor(W/2+x*H/(2*E*Math.tan(F/2))),Math.floor(H/2-y*H/(2*E*Math.tan(F/2)))];}
function frame(e,probes){
 const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,W*H*4);
 const rows=probes.map(([world,expected,name,id])=>{
  const at=screen(...world),o=4*(at[1]*W+at[0]),hit=e.pickPixel(...at);
  assert.deepEqual([...rgba.subarray(o,o+4)],expected,name??"background");
  assert.equal(hit?.nodeId??null,id);
  if(id!==null){assert.equal(e.scene.getName(id),name);assert.equal(hit.primitive.kind,"triangle");}
  return {at,rgba:expected,node:name};
 });
 assert.deepEqual([...rgba.subarray(0,4)],BLACK);assert.equal(e.pickPixel(0,0),null);
 rows.push({at:[0,0],rgba:BLACK,node:null});return {rgba,rows};
}
function equalFrame(a,b){assert.deepEqual(a.rgba,b.rgba);assert.deepEqual(a.rows,b.rows);}
const NAME="paint rack",LEFT="red tile",RIGHT="green tile",SENTINEL="old blue tile";
const local=[[-.75,.25,0],[.75,-.25,0]],initialParent=[-.25,0,0],finalParent=[.25,.25,0];
const oldWorld=[[-1,.25,0],[.5,-.25,0]],newWorld=[[-.5,.5,0],[1,0,0]];
function probes(world,ids){return [[world[0].slice(0,2),R,LEFT,ids[0]],[world[1].slice(0,2),G,RIGHT,ids[1]],[[0,0],BLACK,null,null]];}
function baked(world){
 const e=make();
 const left=mesh(e,LEFT,flat(e,R),world[0]),right=mesh(e,RIGHT,flat(e,G),world[1]);
 return frame(e,probes(world,[left.id,right.id]));
}
function geometryState(e,id){
 const m=e.geometries.readMesh(id);
 return {positions:Array.from(m.positions),indices:Array.from(m.indices??[]),topology:m.topology};
}
function sceneState(e){const ids=e.scene.ids();return {document:e.exportSceneJson(),ids,nodes:ids.map(id=>e.scene.get(id))};}
function failure(fn,pattern){let message;assert.throws(fn,err=>{message=err.message;return pattern.test(message)});return message;}
function scenePose(e,parent,children,expectedParent,expectedWorld){
 const s=e.scene;assert.deepEqual(s.children(),[parent]);assert.deepEqual(s.children(parent),children);
 assert.equal(s.getName(parent),NAME);assert.equal(s.getParent(parent),null);
 assert.deepEqual(s.getTransform(parent).position,expectedParent);
 children.forEach((id,i)=>{
  assert.equal(s.getName(id),[LEFT,RIGHT][i]);assert.equal(s.getParent(id),parent);
  assert.deepEqual(s.getTransform(id).position,local[i]);
  assert.deepEqual(s.worldPosition(id),expectedWorld[i]);assert.equal(s.getGeometries(id).length,1);assert.equal(s.getMaterials(id).length,1);
  assert.deepEqual(geometryState(e,s.getGeometries(id)[0]),{positions:P,indices:INDICES,topology:"triangles"});
 });
 return {parent:NAME,children:[LEFT,RIGHT],parentPosition:expectedParent,localPositions:local,worldPositions:expectedWorld};
}
try{
 const source=make(),s=source.scene;
 const parent=s.addGroup(NAME,{position:initialParent});
 const l=mesh(source,LEFT,flat(source,R),local[0],parent),r=mesh(source,RIGHT,flat(source,G),local[1],parent);
 const ids=[l.id,r.id],initialPose=scenePose(source,parent,ids,initialParent,oldWorld);
 const initial=frame(source,probes(oldWorld,ids)),initialRef=baked(oldWorld);equalFrame(initial,initialRef);
 const initialDocument=source.exportSceneJson();
 assert.equal(s.updateTransformsBatch(new Uint32Array([parent]),new Float32Array([...finalParent,0,0,0,1,1,1,1])),1);
 const movedPose=scenePose(source,parent,ids,finalParent,newWorld);
 const frameCount=source.telemetry().frame_count;
 // Export before the next draw: serialization must use current authored pose.
 const document=source.exportSceneJson();assert.notEqual(document,initialDocument);
 assert.equal(source.exportSceneJson(),document);assert.equal(source.telemetry().frame_count,frameCount);
 const parsed=JSON.parse(document);assert.equal(parsed.nodes.length,3);
 const beforeAfter=sceneState(source);
 const moved=frame(source,probes(newWorld,ids)),movedRef=baked(newWorld);equalFrame(moved,movedRef);
 assert.notDeepEqual(moved.rgba,initial.rgba);assert.deepEqual(sceneState(source),beforeAfter);
 // Destination begins with a separate, visible blue sentinel and live resources.
 const target=make(),ts=target.scene;
 const old=mesh(target,SENTINEL,flat(target,B),[0,0,0]);
 const prior=sceneState(target),priorGeom=geometryState(target,old.geom),priorMaterial=target.materials.get(old.material);
 const sentinelProbes=[[[0,0],B,SENTINEL,old.id]];
 const priorFrame=frame(target,sentinelProbes);
 const invalid=failure(()=>target.importSceneJson("{ invalid JSON"),/json|key|parse|expected/i);
 assert.deepEqual(sceneState(target),prior);assert.deepEqual(geometryState(target,old.geom),priorGeom);
 assert.deepEqual(target.materials.get(old.material),priorMaterial);
 const deniedFrame=frame(target,sentinelProbes);equalFrame(deniedFrame,priorFrame);
 assert.equal(target.importSceneJson(document),3);
 assert.equal(ts.find(SENTINEL),undefined);
 const staleNode=failure(()=>ts.getName(old.id),/nodeId/);
 const staleGeometry=failure(()=>target.geometries.readMesh(old.geom),/geometryId/);
 const staleMaterial=failure(()=>target.materials.get(old.material),/materialId/);
 const restoredParent=ts.find(NAME),restoredIds=[ts.find(LEFT),ts.find(RIGHT)];
 assert.equal(typeof restoredParent,"number");restoredIds.forEach(id=>assert.equal(typeof id,"number"));
 assert.equal(ts.ids().length,3);
 const restoredPose=scenePose(target,restoredParent,restoredIds,finalParent,newWorld);
 const restored=frame(target,probes(newWorld,restoredIds));equalFrame(restored,movedRef);equalFrame(restored,moved);
 assert.notDeepEqual(restored.rgba,priorFrame.rgba);
 // Separate limitation control: stored texture binding is NOT preserved by scene JSON.
 // Author a solid red decoded 1x1 RGBA texture on white unlit material, keep mesh/UV.
 const textureEngine=make(),tex=textureEngine.textures.create({width:1,height:1,data:Uint8Array.of(...R)},{colorSpace:"srgb",filter:"nearest"});
 const texMat=textureEngine.materials.create({baseColor:[1,1,1,1],texture:tex,unlit:true});
 const colored=mesh(textureEngine,"textured tile",texMat,[0,0,0],null,true);
 const beforeTexture=frame(textureEngine,[[[0,0],R,"textured tile",colored.id]]);
 const redRef=make(),redMesh=mesh(redRef,"textured tile",flat(redRef,R),[0,0,0],null,true);
 equalFrame(beforeTexture,frame(redRef,[[[0,0],R,"textured tile",redMesh.id]]));
 const texDocument=textureEngine.exportSceneJson();
 assert.equal(textureEngine.importSceneJson(texDocument),1);
 const fresh=textureEngine.scene.find("textured tile");assert.equal(typeof fresh,"number");assert.notEqual(fresh,colored.id);
 assert.equal(textureEngine.materials.get(textureEngine.scene.getMaterials(fresh)[0]).texture,null);
 const staleTexture=failure(()=>textureEngine.textures.size(tex),/textureId/);
 const afterTexture=frame(textureEngine,[[[0,0],WHITE,"textured tile",fresh]]);
 const whiteRef=make(),whiteMesh=mesh(whiteRef,"textured tile",flat(whiteRef,WHITE),[0,0,0],null,true);
 const whiteFrame=frame(whiteRef,[[[0,0],WHITE,"textured tile",whiteMesh.id]]);
 equalFrame(afterTexture,whiteFrame);assert.notDeepEqual(afterTexture.rgba,beforeTexture.rgba);
 console.log(JSON.stringify({scope:"Authored Node CPU static scene JSON save and reopen",
  wasmSha256:sha(wasm),viewport:[W,H],
  controls:{deterministicRepeatedExport:true,exportBeforeDrawNoFrameAdvance:true,sourceUnchangedByDrawing:true,malformedImportRetainsPreviousSceneResourcesAndPixels:true,validImportRetiresPreviousHandles:true,resolvedNamesNotReusedIds:true,textureBindingOmitted:true,noLosslessOrSessionClaim:true},
  pose:{initial:initialPose,moved:movedPose,restored:restoredPose},
  document:{nodeCount:parsed.nodes.length,importCount:3,bytes:Buffer.byteLength(document),sha256:sha(document),initialSha256:sha(initialDocument),deterministic:true},
  captures:{initial:sha(initial.rgba),initialReference:sha(initialRef.rgba),moved:sha(moved.rgba),movedReference:sha(movedRef.rgba),restored:sha(restored.rgba),sentinel:sha(priorFrame.rgba),sentinelDenied:sha(deniedFrame.rgba),textureBefore:sha(beforeTexture.rgba),textureAfter:sha(afterTexture.rgba),textureWhiteReference:sha(whiteFrame.rgba)},
  probes:{initial:initial.rows,moved:moved.rows,restored:restored.rows,sentinel:priorFrame.rows,sentinelDenied:deniedFrame.rows,textureBefore:beforeTexture.rows,textureAfter:afterTexture.rows},
  denials:{malformed:invalid,staleNode,staleGeometry,staleMaterial,staleTexture}
 },null,2));
}finally{for(const e of owners.reverse())e.dispose();}
