// Make one shared geometry unique before editing it. Run in an installed Node CPU consumer.
// Original procedural textured panels, Node CPU only, no assets or output files.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {initTriaSync,TriaEngine} from "@tria-rs/web";

const sha=b=>createHash("sha256").update(b).digest("hex");
const wasm=readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm")));
initTriaSync(wasm);
const W=104,H=80,E=4,F=.9;
const BLACK=[0,0,0,255],GREEN=[0,255,0,255],BLUE=[0,0,255,255];
const positions=Float32Array.from([-.25,-.25,0,.25,-.25,0,.25,.25,0,-.25,.25,0]);
const expanded=Float32Array.from([-.5,-.25,0,.5,-.25,0,.5,.25,0,-.5,.25,0]);
const indices=Uint32Array.from([0,1,2,0,2,3]);
const normals=Float32Array.from([0,0,1,0,0,1,0,0,1,0,0,1]);
const uvs=Float32Array.from([.75,.5,.75,.5,.75,.5,.75,.5]);
const colors=Float32Array.from([0,1,1,1,0,1,1,1,0,1,1,1,0,1,1,1]);
const pixels=Uint8Array.from([0,0,255,255,255,255,0,255]);
const leftX=-1,rightX=.875,leftOuter=-1.375,rightOuter=1.25;
const engines=[];
function owner(){
 const e=new TriaEngine(W,H);engines.push(e);
 e.camera.lookAt({eye:[0,0,E],target:[0,0,0],up:[0,1,0],fovY:F});e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
 const texture=e.textures.create({width:2,height:1,data:pixels},{filter:"nearest",wrapU:"clamp",wrapV:"clamp"});
 const material=e.materials.create({texture,unlit:true});
 return {e,s:e.scene,g:e.geometries,material,texture};
}
function authored(f,p){return f.g.create({positions:p,indices,topology:"triangles",normals,uvs,colors});}
function add(f,name,id,x){return f.s.addMesh(name,id,f.material,{position:[x,0,0]});}
function snapshot(f,id){
 const m=f.g.readMesh(id);
 assert.deepEqual(Object.keys(m).sort(),["indices","positions","topology"]);
 assert(m.positions instanceof Float32Array&&m.indices instanceof Uint32Array);
 return {positions:[...m.positions],indices:[...m.indices],topology:m.topology};
}
function state(f,ids){
 return {scene:f.e.exportSceneJson(),ids:f.s.ids(),nodes:f.s.ids().map(id=>f.s.get(id)),
 telemetry:f.e.telemetry(),geometry:ids.map(id=>[id,f.g.info(id),snapshot(f,id)])};
}
function xy(x){return [Math.floor(W/2+x*H/(2*E*Math.tan(F/2))),H/2];}
function frame(f,left,right,lwide,rwide,rc=GREEN,uvRight=.75){
 const b=Buffer.from(f.e.renderCpu());assert.equal(b.length,W*H*4);
 const probes=[[leftX,left,left===null?BLACK:GREEN,left===null?null:.75],
  [rightX,right,right===null?BLACK:rc,right===null?null:uvRight],
  [leftOuter,lwide?left:null,lwide?GREEN:BLACK,lwide ? .75 : null],
  [rightOuter,rwide?right:null,rwide?rc:BLACK,rwide?uvRight:null],[0,null,BLACK,null]];
 const rows=probes.map(([x,id,c,u])=>{
  const at=xy(x),o=4*(at[1]*W+at[0]),hit=f.e.pickPixel(...at);
  assert.deepEqual([...b.subarray(o,o+4)],c);
  assert.equal(hit?.nodeId??null,id);
  let uv=null;
  if(id!==null){assert.equal(hit?.primitive.kind,"triangle");if(u!==null){assert(Math.abs(hit.uv[0]-u)<1e-6&&Math.abs(hit.uv[1]-.5)<1e-6,JSON.stringify(hit.uv));uv=[u,.5];}}
  return {at,rgba:c,node:id===null?null:f.s.getName(id),uv};
 });
 return {rgba:b,probes:rows};
}
function reference(l,r){
 const f=owner(),a=l?authored(f,l):null,b=r?authored(f,r):null;
 const left=a===null?null:add(f,"left original",a,leftX),right=b===null?null:add(f,"right editable",b,rightX);
 return frame(f,left,right,l===expanded,r===expanded);
}
function exactFrame(a,b){assert.deepEqual(a.rgba,b.rgba);assert.deepEqual(a.probes,b.probes);}
function expected(p){return {positions:[...p],indices:[...indices],topology:"triangles"};}
function triangleArea(mesh){
 let area=0;
 for(let k=0;k<mesh.indices.length;k+=3){
  const [a,b,c]=mesh.indices.slice(k,k+3).map(i=>mesh.positions.slice(3*i,3*i+3));
  const u=b.map((x,j)=>x-a[j]),v=c.map((x,j)=>x-a[j]);
  area+=Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])/2;
 }
 return area;
}

try{
 const f=owner(),{e,s,g,material,texture}=f;
 const source=authored(f,positions);
 const left=add(f,"left original",source,leftX),right=add(f,"right editable",source,rightX);
 const nodeIds=s.ids(),world=[s.worldMatrix(left),s.worldMatrix(right)];
 assert.deepEqual(s.getGeometries(left),[source]);assert.deepEqual(s.getGeometries(right),[source]);
 const oldSnapshot=snapshot(f,source);assert.deepEqual(oldSnapshot,expected(positions));
 assert.deepEqual(g.info(source).bounds.size,[.5,.5,0]);
 const sourceArea=triangleArea(oldSnapshot);assert.equal(sourceArea,.25);
 const original=frame(f,left,right,false,false);const origRef=reference(positions,positions);exactFrame(original,origRef);
 // Owned partial readback cannot recreate authored texture coordinates or colors.
 const partial=g.create(g.readMesh(source));assert.deepEqual(snapshot(f,partial),oldSnapshot);
 s.setMesh(right,partial,material);
 const lossy=frame(f,left,right,false,false,BLUE,null);assert.notDeepEqual(lossy.rgba,original.rgba);
 s.setMesh(right,source,material);g.remove(partial);
 exactFrame(frame(f,left,right,false,false),original);
 // Updating one shared resource edits both nodes, not just the selected one.
 g.update(source,{positions:expanded});
 const sharedEdit=frame(f,left,right,true,true),sharedRef=reference(expanded,expanded);
 exactFrame(sharedEdit,sharedRef);assert.notDeepEqual(sharedEdit.rgba,original.rgba);
 g.update(source,{positions});exactFrame(frame(f,left,right,false,false),original);
 const beforeIds=s.ids();
 const clone=g.clone(source);assert.ok(Number.isInteger(clone));assert.notEqual(clone,source);
 assert.deepEqual(s.ids(),beforeIds);assert.deepEqual(snapshot(f,clone),oldSnapshot);
 assert.deepEqual(g.info(clone),g.info(source));exactFrame(frame(f,left,right,false,false),original);
 s.setMesh(right,clone,material);
 assert.deepEqual(s.getGeometries(left),[source]);assert.deepEqual(s.getGeometries(right),[clone]);
 assert.deepEqual(s.getMaterials(left),[material]);assert.deepEqual(s.getMaterials(right),[material]);
 assert.deepEqual(s.ids(),nodeIds);assert.deepEqual([s.worldMatrix(left),s.worldMatrix(right)],world);
 const attached=frame(f,left,right,false,false);exactFrame(attached,original);
 const retained=g.readMesh(clone),edited=g.readMesh(clone);
 assert.notEqual(retained.positions.buffer,edited.positions.buffer);
 for(let i=0;i<edited.positions.length;i+=3)edited.positions[i]*=2;
 assert.deepEqual(edited.positions,expanded);assert.deepEqual(retained.positions,positions);
 exactFrame(frame(f,left,right,false,false),original);
 g.update(clone,{positions:edited.positions});
 assert.deepEqual(snapshot(f,source),oldSnapshot);assert.deepEqual(snapshot(f,clone),expected(expanded));
 assert.deepEqual(retained.positions,positions);assert.deepEqual(g.info(source).bounds.size,[.5,.5,0]);assert.deepEqual(g.info(clone).bounds.size,[1,.5,0]);
 const cloneArea=triangleArea(snapshot(f,clone));assert.equal(cloneArea,.5);assert.equal(triangleArea(snapshot(f,source)),sourceArea);
 const unique=frame(f,left,right,false,true),uniqueRef=reference(positions,expanded);
 exactFrame(unique,uniqueRef);assert.notDeepEqual(unique.rgba,original.rgba);assert.notDeepEqual(unique.rgba,sharedEdit.rgba);
 const denials=[];
 for(const [label,call] of [["source geometry",()=>g.remove(source)],["clone geometry",()=>g.remove(clone)],["shared material",()=>e.materials.remove(material)],["texture retained by material",()=>e.textures.remove(texture)]]){
  const before=state(f,[source,clone]);let error;
  assert.throws(call,err=>{error=err.message;return /used|referenc/i.test(error)});
  assert.deepEqual(state(f,[source,clone]),before);
  denials.push({label,error,exactUnchanged:true});
 }
 assert.equal(s.remove(left),1);g.remove(source);assert.throws(()=>g.info(source),/geometryId/i);
 const afterRetire=state(f,[clone]);let staleError;
 assert.throws(()=>g.clone(source),err=>{staleError=err.message;return /geometryId/i.test(staleError)});
 assert.deepEqual(state(f,[clone]),afterRetire);
 const survivor=frame(f,null,right,false,true),survivorRef=reference(null,expanded);
 exactFrame(survivor,survivorRef);assert.deepEqual(snapshot(f,clone),expected(expanded));
 assert.equal(s.remove(right),1);g.remove(clone);assert.throws(()=>g.info(clone),/geometryId/i);
 e.materials.remove(material);e.textures.remove(texture);assert.equal(s.ids().length,0);
 console.log(JSON.stringify({scope:"Authored Node CPU static geometry uniqueness and independent edit",wasmSha256:sha(wasm),viewport:[W,H],geometry:{vertices:4,indices:6,sourceBounds:[.5,.5,0],cloneBounds:[1,.5,0],sourceArea,cloneArea},controls:{sharedInitial:true,partialReadbackLosesStreams:true,sharedUpdateChangesBoth:true,retainedSnapshotUnchanged:true,identityStable:true,distinctGeometryIds:true,sharedMaterialRetained:true,sourceSnapshotUnchanged:true},captures:{original:sha(original.rgba),originalReference:sha(origRef.rgba),partial:sha(lossy.rgba),sharedEdit:sha(sharedEdit.rgba),sharedReference:sha(sharedRef.rgba),cloneAttached:sha(attached.rgba),uniqueEdit:sha(unique.rgba),uniqueReference:sha(uniqueRef.rgba),survivor:sha(survivor.rgba),survivorReference:sha(survivorRef.rgba)},probes:{original:original.probes,partial:lossy.probes,sharedEdit:sharedEdit.probes,uniqueEdit:unique.probes,survivor:survivor.probes},denials,stale:{error:staleError,unchanged:true},sourceRetiredCloneAlive:true,lastOwnerReleased:true,noMaterialOrNodeCloneClaim:true,noPosedOrSkinnedCloneClaim:true},null,2));
}finally{for(const e of engines.reverse())e.dispose();}
