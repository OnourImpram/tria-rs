// Inspect the stored decoded texture, edit a caller-owned copy, then explicitly update.
// Run with the verified installed @tria-rs/web package. No assets, GPU or output files.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {initTriaSync,TriaEngine} from "@tria-rs/web";
const wasm=readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm")));
initTriaSync(wasm);
const W=112,H=88,E=4,F=.85;
const R=[255,0,0,255],G=[0,255,0,255],B=[0,0,255,255],Y=[255,255,0,255];
const C=[0,255,255,255],M=[255,0,255,255],WHITE=[255,255,255,255],BLACK=[0,0,0,255];
// Top row is red/green, lower row is blue/white in the authored decoded storage.
const ORIGINAL=Uint8Array.from([...R,...G,...B,...WHITE]);
const EDITED=Uint8Array.from([...Y,...C,...M,...B]);
const PEER=Uint8Array.from(M);
const SETTINGS={colorSpace:"srgb",wrapU:"mirror",wrapV:"clamp",filter:"nearest"};
const META={width:2,height:2,...SETTINGS,linearLevelZero:false};
const P=[-.22,-.22,0,.22,-.22,0,.22,.22,0,-.22,.22,0];
const IDX=[0,1,2,0,2,3];
const slots=[
 {name:"left upper",x:-.82,y:.45,uv:[.25,.25],material:0},
 {name:"middle upper",x:-.17,y:.45,uv:[.75,.25],material:1},
 {name:"left lower",x:-.82,y:-.45,uv:[.25,.75],material:0},
 {name:"middle lower",x:-.17,y:-.45,uv:[.75,.75],material:1},
 {name:"unrelated peer",x:.68,y:0,uv:[.5,.5],material:2}
];
const initial=[R,G,B,WHITE,M],changed=[Y,C,M,B,M],retired=[BLACK,BLACK,BLACK,BLACK,M];
const sha=b=>createHash("sha256").update(b).digest("hex");
const engines=[];
function engine(){
 const e=new TriaEngine(W,H);engines.push(e);
 e.camera.lookAt({eye:[0,0,E],target:[0,0,0],up:[0,1,0],fovY:F});
 e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function attach(e,slot,mat){
 const mesh=e.geometries.create({positions:P,indices:IDX,topology:"triangles",uvs:Array(4).fill(slot.uv).flat()});
 return e.scene.addMesh(slot.name,mesh,mat,{position:[slot.x,slot.y,0]});
}
function actual(){
 const e=engine(),g=e.textures,input=ORIGINAL.slice();
 const tex=g.create({width:2,height:2,data:input},SETTINGS);
 const peer=g.create({width:1,height:1,data:PEER.slice()},{...SETTINGS,wrapU:"clamp"});
 assert.notEqual(tex,peer);
 const materials=[tex,tex,peer].map(texture=>e.materials.create({texture,unlit:true}));
 const nodes=slots.map(slot=>attach(e,slot,materials[slot.material]));
 return {e,g,input,tex,peer,materials,nodes};
}
// The reference has no texture at all: each independently authored face color
// is a constant linear 0/1 RGB unlit material. This is not a second sample of
// the same texture path.
function baked(colors,alive=[true,true,true,true,true]){
 const e=engine();
 const nodes=slots.map((slot,i)=>alive[i]?attach(e,slot,e.materials.create({
   baseColor:colors[i].map(x=>x/255),unlit:true
 })):null);
 return frame(e,nodes,colors);
}
function point(x,y){
 return [Math.floor(W/2+x*H/(2*E*Math.tan(F/2))),Math.floor(H/2-y*H/(2*E*Math.tan(F/2)))];
}
function frame(e,nodes,colors){
 const raw=Buffer.from(e.renderCpu());assert.equal(raw.length,W*H*4);
 const probes=slots.map((slot,i)=>{
  const at=point(slot.x,slot.y),o=4*(at[1]*W+at[0]),hit=e.pickPixel(...at);
  const rgba=[...raw.subarray(o,o+4)];
  assert.deepEqual(rgba,colors[i],slot.name);
  assert.equal(hit?.nodeId??null,nodes[i],slot.name);
  if(nodes[i]!==null){
   assert.equal(hit.primitive.kind,"triangle");
   assert(hit.uv.every((v,k)=>Math.abs(v-slot.uv[k])<1e-5));
  }
  return {at,rgba,node:nodes[i]===null?null:e.scene.getName(nodes[i]),uv:nodes[i]===null?null:slot.uv};
 });
 assert.deepEqual([...raw.subarray(0,4)],BLACK);assert.equal(e.pickPixel(0,0),null);
 probes.push({at:[0,0],rgba:BLACK,node:null,uv:null});
 return {raw,probes};
}
function exactFrame(a,b){assert.deepEqual(a.raw,b.raw);assert.deepEqual(a.probes,b.probes);}
function snap(f,id,expected,meta,cap){
 const a=f.g.readPixels(id,cap);assert(a.data instanceof Uint8Array);
 assert.deepEqual(Object.keys(a).sort(),["colorSpace","data","filter","height","linearLevelZero","width","wrapU","wrapV"]);
 const {data,...flags}=a;assert.deepEqual(flags,meta);assert.deepEqual(data,expected);return a;
}
function state(f){
 return {scene:f.e.exportSceneJson(),ids:f.e.scene.ids(),
   nodes:f.e.scene.ids().map(id=>f.e.scene.get(id)),
   materials:f.materials.map(id=>f.e.materials.get(id)),
   size:f.g.size(f.tex),metadata:snap(f,f.tex,ORIGINAL,META,16)};
}
function failure(fn,pattern){
 let result="";assert.throws(fn,e=>{result=e.message;return pattern.test(result)});
 return result;
}
try{
 const f=actual(),{e,g,tex,peer,materials}=f;
 assert.equal(typeof g.readPixels,"function");
 assert.deepEqual(materials.map(m=>e.materials.get(m).texture),[tex,tex,peer]);
 const before=frame(e,f.nodes,initial),referenceBefore=baked(initial);exactFrame(before,referenceBefore);
 f.input.fill(19);
 exactFrame(frame(e,f.nodes,initial),before);
 const held=snap(f,tex,ORIGINAL,META,16),working=snap(f,tex,ORIGINAL,META,16);
 assert.notEqual(held.data.buffer,working.data.buffer);
 const peerMeta={width:1,height:1,...SETTINGS,wrapU:"clamp",linearLevelZero:false};
 const peerHeld=snap(f,peer,PEER,peerMeta,4);
 assert.notEqual(working.data.buffer,peerHeld.data.buffer);
 const prior=state(f),budgetDenied=failure(()=>g.readPixels(tex,15),/texture snapshot exceeds maxBytes \(15\)/);
 const earlyDenied=failure(()=>g.remove(tex),/texture \d+ is still used by 2 materials, so remove or change those first/);
 assert.deepEqual(state(f),prior);exactFrame(frame(e,f.nodes,initial),before);
 working.data.set(EDITED);
 assert.deepEqual(held.data,ORIGINAL);snap(f,tex,ORIGINAL,META,16);
 assert.deepEqual(state(f),prior);
 const editedCopyOnly=frame(e,f.nodes,initial);exactFrame(editedCopyOnly,before);
 g.update(tex,working);const updated=snap(f,tex,EDITED,META,16);
 assert.deepEqual(held.data,ORIGINAL);working.data.fill(0);assert.deepEqual(updated.data,EDITED);
 snap(f,tex,EDITED,META,16);snap(f,peer,PEER,peerMeta,4);
 assert.deepEqual(e.scene.ids(),prior.ids);
 assert.deepEqual(e.scene.ids().map(id=>e.scene.get(id)),prior.nodes);
 assert.deepEqual(materials.map(m=>e.materials.get(m)),prior.materials);
 assert.deepEqual(materials.map(m=>e.materials.get(m).texture),[tex,tex,peer]);
 const after=frame(e,f.nodes,changed),referenceAfter=baked(changed);exactFrame(after,referenceAfter);assert.notDeepEqual(after.raw,before.raw);
 // Exact denial after one material is released, then successful removal after last user.
 for(const i of [0,2])e.scene.remove(f.nodes[i]);
 e.materials.remove(materials[0]);
 const lastDenied=failure(()=>g.remove(tex),/texture \d+ is still used by 1 material, so remove or change those first/);
 snap(f,tex,EDITED,META,16);snap(f,peer,PEER,peerMeta,4);
 for(const i of [1,3])e.scene.remove(f.nodes[i]);
 e.materials.remove(materials[1]);g.remove(tex);
 const stale=failure(()=>g.readPixels(tex),/this engine has no such object/);
 assert.deepEqual(held.data,ORIGINAL);assert.deepEqual(updated.data,EDITED);
 snap(f,peer,PEER,peerMeta,4);
 const survivor=frame(e,[null,null,null,null,f.nodes[4]],retired);
 const referenceSurvivor=baked(retired,[false,false,false,false,true]);exactFrame(survivor,referenceSurvivor);
 e.scene.remove(f.nodes[4]);e.materials.remove(materials[2]);g.remove(peer);
 e.dispose();engines.splice(engines.indexOf(e),1);
 assert.deepEqual(held.data,ORIGINAL);assert.deepEqual(updated.data,EDITED);assert.deepEqual(peerHeld.data,PEER);
 console.log(JSON.stringify({
  scope:"Authored Node CPU stored decoded texture inspection and explicit edit",
  wasmSha256:sha(wasm),viewport:[W,H],texture:{metadata:META,budgetAccepted:16,budgetDenied:15,initial:Array.from(ORIGINAL),edited:Array.from(EDITED),peer:Array.from(PEER)},
  controls:{inputOwnership:true,twoIndependentSnapshots:true,additionalPeerSnapshot:true,callerEditUnchanged:true,stableSceneNodesAndMaterials:true,sharedTextureIdRetained:true,unrelatedPeerUnchanged:true,metadataRetained:true,retainedAfterUpdateAndRelease:true,retainedAfterDispose:true,noGpuReadbackClaim:true},
  captures:{before:sha(before.raw),beforeReference:sha(referenceBefore.raw),copyOnly:sha(editedCopyOnly.raw),after:sha(after.raw),afterReference:sha(referenceAfter.raw),survivor:sha(survivor.raw),survivorReference:sha(referenceSurvivor.raw)},
  probes:{before:before.probes,copyOnly:editedCopyOnly.probes,after:after.probes,survivor:survivor.probes},
  denials:{budget:budgetDenied,twoMaterials:earlyDenied,oneMaterial:lastDenied,stale}
 },null,2));
}finally{for(const e of engines)e.dispose();}
