// Group a selection as one world-preserving transaction. Run in an installed Node CPU consumer.
// Authored tiles and direct CPU references only; no asset, canvas, output file or GPU.
// World pose preservation does not preserve visibility inherited from a different parent.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {initTriaSync,TriaEngine} from "@tria-rs/web";

const sha=bytes=>createHash("sha256").update(bytes).digest("hex");
const wasm=readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm")));
initTriaSync(wasm);
const W=96,H=72,E=4,F=.9;
const RED=[255,0,0,255],BLUE=[0,0,255,255],BLACK=[0,0,0,255];
const positions=Float32Array.from([-.25,-.25,0,.25,-.25,0,.25,.25,0,-.25,.25,0]);
const indices=Uint32Array.from([0,1,2,0,2,3]);
const owners=[];
function make(){
 const e=new TriaEngine(W,H);owners.push(e);
 e.camera.lookAt({eye:[0,0,E],target:[0,0,0],up:[0,1,0],fovY:F});
 e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
 const geometry=e.geometries.create({positions,indices,topology:"triangles"});
 const red=e.materials.create({baseColor:RED.map(x=>x/255),unlit:true});
 const blue=e.materials.create({baseColor:BLUE.map(x=>x/255),unlit:true});
 return {e,s:e.scene,geometry,red,blue};
}
function matrixNear(actual,expected){
 assert.equal(actual.length,expected.length);
 actual.forEach((x,i)=>assert.ok(Math.abs(x-expected[i])<=2e-5*Math.max(1,Math.abs(x),Math.abs(expected[i])),JSON.stringify({i,actual,expected})));
}
function state(f){
 const {e,s}=f,ids=s.ids();
 return {scene:e.exportSceneJson(),ids,roots:s.children(),nodes:ids.map(id=>s.get(id)),telemetry:e.telemetry()};
}
function xy(x,y){return [Math.floor(W/2+x*H/(2*E*Math.tan(F/2))),Math.floor(H/2-y*H/(2*E*Math.tan(F/2)))];}
function draw(f,probes){
 const {e,s}=f,rgba=Buffer.from(e.renderCpu()); assert.equal(rgba.length,W*H*4);
 const witnesses=probes.map(([world,node,color])=>{
  const at=xy(...world),offset=4*(at[1]*W+at[0]),hit=e.pickPixel(...at);
  assert.deepEqual([...rgba.subarray(offset,offset+4)],color);
  assert.equal(hit?.nodeId??null,node);
  if(node!==null)assert.equal(hit?.primitive.kind,"triangle");
  return {at,rgba:color,node:node===null?null:s.getName(node)};
 });
 return {rgba,witnesses};
}
const blank=[[0,0],null,BLACK];
function ordinary(){
 const f=make(),{s,geometry,red,blue}=f;
 const left=s.addGroup("left shelf",{position:[-.5,0,0]});
 const right=s.addGroup("right shelf",{position:[.5,0,0]});
 const a=s.addGroup("A",{parent:left,position:[-.5,.25,0]});
 const am=s.addMesh("red tile",geometry,red,{parent:a,position:[0,.125,0]});
 const b=s.addGroup("B",{parent:right,position:[.5,-.25,0]});
 const bm=s.addMesh("blue tile",geometry,blue,{parent:b,position:[-.125,0,0]});
 const destination=s.addGroup("combined shelf",{position:[.5,-.5,0],scale:2});
 const existing=s.addGroup("existing child",{parent:destination});
 const ids=[a,am,b,bm];
 return {...f,left,right,a,am,b,bm,destination,existing,ids,probes:[[[-1,.375],am,RED],[[.875,-.25],bm,BLUE],blank]};
}
function invalid(){
 const f=make(),{s,geometry,red,blue}=f;
 const destination=s.addGroup("nonuniform shelf",{position:[.5,-.5,0],scale:[2,1,1]});
 const existing=s.addGroup("existing child",{parent:destination});
 const a=s.addGroup("aligned tile",{position:[-1,.25,0],scale:[2,1,1]});
 const am=s.addMesh("red tile",geometry,red,{parent:a});
 const b=s.addGroup("rotated tile",{position:[1,-.25,0],euler:[0,0,Math.PI/4]});
 const bm=s.addMesh("blue tile",geometry,blue,{parent:b});
 return {...f,a,am,b,bm,destination,existing,ids:[a,am,b,bm],probes:[[[-1,.25],am,RED],[[1,-.25],bm,BLUE],blank]};
}
function worlds(f){return f.ids.map(id=>f.s.worldMatrix(id));}
function checkWorlds(f,before){f.ids.forEach((id,i)=>matrixNear(f.s.worldMatrix(id),before[i]));}
function inspectShear(f){
 const m=f.s.worldMatrix(f.b),u=[m[0]/2,m[1],m[2]],v=[m[4]/2,m[5],m[6]];
 const dot=u.reduce((sum,x,i)=>sum+x*v[i],0)/(Math.hypot(...u)*Math.hypot(...v));
 assert.ok(Math.abs(dot-.6)<2e-6);return Number(dot.toFixed(6));
}

try{
 const f=ordinary(),{e,s,a,am,b,bm,destination,existing,left,right}=f;
 const ref=make();
 const rr=ref.s.addMesh("red tile",ref.geometry,ref.red,{position:[-1,.375,0]});
 const rb=ref.s.addMesh("blue tile",ref.geometry,ref.blue,{position:[.875,-.25,0]});
 const reference=draw(ref,[[[-1,.375],rr,RED],[[.875,-.25],rb,BLUE],blank]);
 const original=draw(f,f.probes);
 assert.deepEqual(original.rgba,reference.rgba);
 assert.deepEqual(original.witnesses,reference.witnesses);
 const beforeWorld=worlds(f),beforeIds=s.ids(),beforeRoots=s.children(),beforeDesc=[s.get(am),s.get(bm)];
 const beforeTelemetry=e.telemetry();
 matrixNear(beforeWorld[0].slice(12,15),[-1,.25,0]);matrixNear(beforeWorld[2].slice(12,15),[1,-.25,0]);
 const callerSelection=Object.freeze([b,a]);
 assert.equal(s.reparentManyPreservingWorld(callerSelection,destination),s);
 assert.deepEqual(callerSelection,[b,a]);
 assert.deepEqual(s.children(destination),[existing,b,a]);assert.deepEqual(s.children(left),[]);assert.deepEqual(s.children(right),[]);
 assert.equal(s.getParent(a),destination);assert.equal(s.getParent(b),destination);
 assert.deepEqual([...s.ids()].sort((a,b)=>a-b),[...beforeIds].sort((a,b)=>a-b));assert.deepEqual(s.children(),beforeRoots);
 assert.deepEqual([s.get(am),s.get(bm)],beforeDesc);
 assert.deepEqual(e.telemetry(),beforeTelemetry);
 matrixNear(s.getTransform(a).position,[-.75,.375,0]);matrixNear(s.getTransform(b).position,[.25,.125,0]);
 matrixNear(s.getTransform(a).scale,[.5,.5,.5]);matrixNear(s.getTransform(b).scale,[.5,.5,.5]);
 checkWorlds(f,beforeWorld);
 const grouped=draw(f,f.probes);assert.deepEqual(grouped.rgba,reference.rgba);
 const afterGroup=e.telemetry();
 // Null destination means move the selected nodes back to the root list.
 assert.equal(s.reparentManyPreservingWorld([a,b],null),s);
 assert.deepEqual(s.children(),[...beforeRoots,a,b]);assert.deepEqual(s.children(destination),[existing]);
 assert.equal(s.getParent(a),null);assert.equal(s.getParent(b),null);
 assert.deepEqual([...s.ids()].sort((a,b)=>a-b),[...beforeIds].sort((a,b)=>a-b));assert.deepEqual([s.get(am),s.get(bm)],beforeDesc);checkWorlds(f,beforeWorld);
 assert.deepEqual(e.telemetry(),afterGroup);
 const promoted=draw(f,f.probes);assert.deepEqual(promoted.rgba,reference.rgba);
 assert.throws(()=>e.geometries.remove(f.geometry),/still used/);assert.throws(()=>e.materials.remove(f.red),/still used/);
 const valid={selectionOrder:["B","A"],destinationChildren:["existing child","B","A"],promotedOrder:["A","B"],idCount:beforeIds.length,stableResources:true,stableDescendantWorld:true,sourceGroupsNowEmpty:true,
  probes:reference.witnesses,rgba:{original:sha(original.rgba),reference:sha(reference.rgba),grouped:sha(grouped.rgba),promoted:sha(promoted.rgba)},exactFullRgba:true};

 const old=invalid(),{e:oe,s:os}=old;
 assert.equal(inspectShear(old),.6);
 const oldBeforePixels=draw(old,old.probes),oldBefore=state(old),oldWorld=worlds(old);
 // Deliberate legacy loop: the first valid scalar move is not rolled back.
 assert.throws(()=>{os.setParent(old.a,old.destination,true);os.setParent(old.b,old.destination,true)},/invalid.*transform|transform.*invalid/i);
 assert.notDeepEqual(state(old),oldBefore);
 assert.equal(os.getParent(old.a),old.destination);assert.equal(os.getParent(old.b),null);
 assert.deepEqual(os.children(old.destination),[old.existing,old.a]);checkWorlds(old,oldWorld);
 const partial=draw(old,old.probes);assert.deepEqual(partial.rgba,oldBeforePixels.rgba);
 const batch=invalid(),{e:be,s:bs}=batch;
 const normalizedShear=inspectShear(batch),beforePixels=draw(batch,batch.probes),batchWorld=worlds(batch);
 assert.deepEqual(beforePixels.rgba,oldBeforePixels.rgba);
 const denials=[];
 for(const [label,selection,why] of [
  ["aligned then rotated",[batch.a,batch.b],/invalid.*transform|transform.*invalid/i],
  ["rotated then aligned",[batch.b,batch.a],/invalid.*transform|transform.*invalid/i],
  ["duplicate aligned",[batch.a,batch.a],/duplicate/i],
  ["ancestor plus child",[batch.a,batch.am],/descendant|overlap/i]]){
  const snap=state(batch);let error;
  assert.throws(()=>bs.reparentManyPreservingWorld(selection,batch.destination),err=>{error=err.message;return why.test(error)});
  assert.deepEqual(state(batch),snap);checkWorlds(batch,batchWorld);
  assert.deepEqual(bs.children(batch.destination),[batch.existing]);
  assert.equal(bs.getParent(batch.a),null);assert.equal(bs.getParent(batch.b),null);
  const after=draw(batch,batch.probes);assert.deepEqual(after.rgba,beforePixels.rgba);
  denials.push({label,error,serializedSceneIdsOrderTelemetryUnchanged:true,worldUnchanged:true,rgbaSha256:sha(after.rgba)});
 }
 console.log(JSON.stringify({scope:"Authored Node CPU atomic grouping with world pose preservation",wasmSha256:sha(wasm),viewport:[W,H],valid,
  invalid:{normalizedShear,initialProbes:beforePixels.witnesses,initialRgbaSha256:sha(beforePixels.rgba),
   scalarControl:{partialHierarchy:true,parentOfAligned:"nonuniform shelf",parentOfRotated:null,worldAndPixelsStable:true,rgbaSha256:sha(partial.rgba)},denials},
  noUndoStackClaim:true,worldPoseNotVisibilityGuarantee:true},null,2));
}finally{for(const e of owners.reverse())e.dispose();}
