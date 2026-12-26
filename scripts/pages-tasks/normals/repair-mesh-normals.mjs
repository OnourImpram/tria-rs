// Repair authored base normals after a stored mesh position edit.
// Node CPU, no external assets, GPU, browser or output files.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {initTriaSync,TriaEngine} from "@tria-rs/web";

const wasm=readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm")));
initTriaSync(wasm);
const H=b=>createHash("sha256").update(b).digest("hex");
const W=128,Ht=112;
const initial=[-.5,0,0,.5,0,0,-.5,1,0,-.5,-1,0];
const folded=[-.5,0,0,.5,0,0,-.5,1,0,-.5,0,2];
const indices=[0,1,2,0,3,1];
const uv=[.125,.5,.875,.5,.125,.875,.125,.125];
const color=[.875,.75,.625,1,.875,.75,.625,1,.875,.75,.625,1,.875,.75,.625,1];
const authored=Array(4).fill([0,0,1]).flat();
// Cross products of the two independently authored faces are +Z and 2*+Y.
// Shared indices 0,1 receive the sum, not the average of unit face normals.
const y=Math.fround(2/Math.sqrt(5)),z=Math.fround(1/Math.sqrt(5));
const expected=[0,y,z,0,y,z,0,0,1,0,1,0];
// The GLB export contract writes unit normals. It normalizes the already stored
// float32 vector once more, using ordinary f32 multiply, add, sqrt and division.
// Compute that exact representation independently, not from a measured result.
function exportedNormals(stored){
 const out=[];
 for(let i=0;i<stored.length;i+=3){
  const [x,y,z]=stored.slice(i,i+3),f=Math.fround;
  const length=f(Math.sqrt(f(f(f(x*x)+f(y*y))+f(z*z))));
  assert.ok(length>0);out.push(f(x/length),f(y/length),f(z/length));
 }
 return out;
}
const expectedExported=exportedNormals(expected);
const owners=[];
function make(positions,normals){
 const e=new TriaEngine(W,Ht);owners.push(e);
 e.camera.lookAt({eye:[3,3,6],target:[0,.25,.5],up:[0,1,0],fovY:.65});
 e.setClearColor([0,0,0,255]);e.postProcess.set({toneMap:"linear"});
 e.lights.clearSun().clearHemisphere().clearIbl().setAmbient([.05,.05,.05]).setSun([0,1,0],[2,2,2]);
 const g=e.geometries.create({positions,indices,normals,uvs:uv,colors:color});
 const m=e.materials.create({baseColor:[.7,.7,.7],metallic:0,roughness:.8});
 const n=e.scene.addMesh("folding sheet",g,m);
 return {e,g,m,n};
}
function streams(f){
 const raw=Buffer.from(f.e.exportGlb({camera:false}));
 assert.equal(raw.toString("ascii",0,4),"glTF");assert.equal(raw.readUInt32LE(4),2);
 assert.equal(raw.readUInt32LE(8),raw.length);
 const size=raw.readUInt32LE(12);assert.equal(size%4,0);assert.equal(raw.toString("ascii",16,20),"JSON");
 const json=JSON.parse(raw.toString("utf8",20,20+size)),at=20+size;
 assert.equal(raw.readUInt32LE(at)+at+8,raw.length);assert.equal(raw.toString("ascii",at+4,at+8),"BIN\0");
 const bin=raw.subarray(at+8);assert.equal(json.buffers.length,1);assert.ok(json.buffers[0].byteLength<=bin.length);
 const node=json.nodes.filter(n=>n.name==="folding sheet");assert.equal(node.length,1);
 const primitives=json.meshes[node[0].mesh].primitives;assert.equal(primitives.length,1);
 const p=primitives[0];assert.equal(p.mode,4);
 assert.deepEqual(Object.keys(p.attributes).sort(),["COLOR_0","NORMAL","POSITION","TEXCOORD_0"]);
 function access(i,type,componentCount,count,allowedComponents){
  const a=json.accessors[i],v=json.bufferViews[a.bufferView],component=a.componentType;
  assert.equal(a.type,type);assert.equal(a.count,count);assert.equal(a.normalized??false,false);
  assert.ok(allowedComponents.includes(component));assert.equal(v.buffer,0);assert.equal(a.sparse,undefined);
  const bytes=component===5123?2:4,offset=(v.byteOffset??0)+(a.byteOffset??0),stride=v.byteStride??bytes*componentCount;
  assert.ok(stride>=bytes*componentCount && offset>=(v.byteOffset??0) && offset+stride*(count-1)+bytes*componentCount<=bin.length);
  assert.ok(offset+stride*(count-1)+bytes*componentCount<=(v.byteOffset??0)+v.byteLength);
  const out=[];
  for(let n=0;n<count;n++)for(let k=0;k<componentCount;k++){
   const j=offset+n*stride+k*bytes;out.push(component===5126?bin.readFloatLE(j):component===5123?bin.readUInt16LE(j):bin.readUInt32LE(j));
  }
  return out;
 }
 const a=p.attributes;
 return {positions:access(a.POSITION,"VEC3",3,4,[5126]),normals:access(a.NORMAL,"VEC3",3,4,[5126]),
    uv:access(a.TEXCOORD_0,"VEC2",2,4,[5126]),colors:access(a.COLOR_0,"VEC4",4,4,[5126]),
    indices:access(p.indices,"SCALAR",1,6,[5123,5125]),material:p.material};
}
function checkedStreams(f,p,n){
 const rows=streams(f);
 assert.deepEqual(rows.positions,p);assert.deepEqual(rows.indices,indices);
 assert.deepEqual(rows.uv,uv);assert.deepEqual(rows.colors,color);assert.deepEqual(rows.normals,exportedNormals(n));
 assert.deepEqual(f.e.scene.getGeometries(f.n),[f.g]);assert.deepEqual(f.e.scene.getMaterials(f.n),[f.m]);
 return rows;
}
function capture(f,isFolded){
 const rgba=Buffer.from(f.e.renderCpu());assert.equal(rgba.length,W*Ht*4);
 const pixel=(x,y)=>[...rgba.subarray(4*(y*W+x),4*(y*W+x)+4)];
 assert.deepEqual(pixel(0,0),[0,0,0,255]);assert.equal(f.e.pickPixel(0,0),null);
 const centroids=[[-1/6,1/3,0],isFolded?[-1/6,0,2/3]:[-1/6,-1/3,0]];
 const probes=centroids.map((p,index)=>{
  const q=f.e.camera.toScreen(p);assert.ok(q?.visible);
  const at=[Math.floor(q.x),Math.floor(q.y)],pick=f.e.pickPixel(...at),color=pixel(...at);
  assert.equal(pick?.nodeId,f.n);assert.deepEqual(pick?.primitive,{kind:"triangle",index});
  assert.equal(color[3],255);assert.notDeepEqual(color,[0,0,0,255]);
  return {at,index,rgba:color};
 });
 return {rgba,sha256:H(rgba),probes};
}
function exact(a,b){assert.deepEqual(a.rgba,b.rgba);assert.deepEqual(a.probes,b.probes);}
const hash=x=>x.sha256;
try{
 const f=make(initial,authored),g=f.e.geometries;
 const old=checkedStreams(f,initial,authored),before=capture(f,false);
 exact(before,capture(make(initial,authored),false));
 const owned=g.readMesh(f.g),ids=f.e.scene.ids();
 const positions=owned.positions.slice();positions.set(folded);
 // A readMesh snapshot is owned, not a live mesh edit; original bytes remain.
 assert.deepEqual([...g.readMesh(f.g).positions],initial);
 assert.equal(g.update(f.g,{positions}),g);
 const stale=checkedStreams(f,folded,authored),staleImage=capture(f,true);
 const staleReference=capture(make(folded,authored),true);exact(staleImage,staleReference);
 assert.notEqual(hash(before),hash(staleImage));
 assert.deepEqual(stale.normals,old.normals);assert.deepEqual([...owned.positions],initial);
 const correctedReference=make(folded,expected);checkedStreams(correctedReference,folded,expected);
 const desired=capture(correctedReference,true);
 assert.equal(typeof g.recomputeSmoothNormals,"function");
 assert.equal(g.recomputeSmoothNormals(f.g),g);
 const corrected=checkedStreams(f,folded,expected),repaired=capture(f,true);
 exact(repaired,desired);
 assert.notEqual(hash(repaired),hash(staleImage));
 // Direct +Y sun should illuminate the newly tilted face after normal repair.
 assert.ok(repaired.probes[1].rgba[0]>staleImage.probes[1].rgba[0]+10,
    JSON.stringify({stale:staleImage.probes[1],repaired:repaired.probes[1]}));
 assert.deepEqual({...corrected,normals:stale.normals},stale);
 assert.deepEqual(f.e.scene.ids(),ids);assert.deepEqual([...owned.positions],initial);
 assert.deepEqual(g.readMesh(f.g).positions,positions);assert.deepEqual([...g.readMesh(f.g).indices],indices);
 assert.equal(g.recomputeSmoothNormals(f.g),g);
 const repeat=capture(f,true);exact(repeat,repaired);assert.deepEqual(streams(f),corrected);
 const line=g.create({positions:[0,0,0,1,0,0],topology:"lines"});
 const preDeny={scene:f.e.exportSceneJson(),line:g.readMesh(line),mesh:g.readMesh(f.g),streams:streams(f)};
 let message;try{g.recomputeSmoothNormals(line);assert.fail("line repair must be denied")}catch(error){message=error.message;}
 assert.match(message,/triangle|index count|topology|primitive/i);
 const postDeny={scene:f.e.exportSceneJson(),line:g.readMesh(line),mesh:g.readMesh(f.g),streams:streams(f)};
 assert.deepEqual(postDeny,preDeny);const denied=capture(f,true);exact(denied,repaired);
 console.log(JSON.stringify({scope:"Authored Node CPU base normal repair after position edits",wasmSha256:H(wasm),
   viewport:[W,Ht],geometry:{initial,folded,indices,uv,color,authoredNormals:authored,analyticNormals:expected,expectedExportedNormals:expectedExported,crossProducts:[[0,0,1],[0,2,0]]},
   controls:{ownedSnapshotUnchanged:true,authoredNormalsInitiallyRetained:true,unchangedOtherStoredStreams:true,sameNodeGeometryMaterial:true,
    independentStaleReferenceExact:true,independentCorrectedReferenceExact:true,positiveLightingContrast:true,idempotent:true,noPosedWeldTangentClaim:true},
   captures:{initial:hash(before),stale:hash(staleImage),staleReference:hash(staleReference),corrected:hash(repaired),correctedReference:hash(desired),repeat:hash(repeat),denied:hash(denied)},
   probes:{initial:before.probes,stale:staleImage.probes,corrected:repaired.probes},
   denial:{message,unchanged:true}},null,2));
}finally{for(const owner of owners.reverse())owner.dispose();}
