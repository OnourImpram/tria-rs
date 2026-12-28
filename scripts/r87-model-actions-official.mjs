// Genuine pinned r188 ordinary AnimationAction/AnimationMixer normalized transition.
// Do not compare Tria's interrupted stop fade, private pingpong phase, or cache ordering.
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
const {AnimationMixer,AnimationClip,VectorKeyframeTrack,Object3D,LoopOnce,LoopRepeat,REVISION}=await import(pathToFileURL(process.argv[2]).href);
assert.equal(REVISION,"188");
const node=new Object3D(),m=new AnimationMixer(node);
const clipA=new AnimationClip("A",2,[new VectorKeyframeTrack(".position",[0,2],[0,0,0,8,0,0])]);
const clipB=new AnimationClip("B",2,[new VectorKeyframeTrack(".position",[0,2],[0,0,0,0,4,0])]);
assert.equal(m.existingAction(clipA),null);assert.equal(m.existingAction(clipB),null);
const a=m.clipAction(clipA).setLoop(LoopRepeat,Infinity).setEffectiveTimeScale(0);
const b=m.clipAction(clipB).setLoop(LoopOnce,1).setEffectiveTimeScale(0);
a.time=.25;b.time=.5;a.play();m.update(0);
const rows=[];
const at=(name,weights,pose)=>{
 const actual={name,weights:[a.getEffectiveWeight(),b.getEffectiveWeight()],pose:node.position.toArray(),times:[a.time,b.time],timeScales:[a.getEffectiveTimeScale(),b.getEffectiveTimeScale()]};
 assert.deepEqual(actual.weights,weights);assert.deepEqual(actual.pose,pose);assert.deepEqual(actual.times,[.25,.5]);assert.deepEqual(actual.timeScales,[0,0]);assert.equal(m.existingAction(clipA),a);assert.equal(m.existingAction(clipB),b);rows.push(actual);
};
a.fadeOut(1);b.fadeIn(1).play();m.update(0);at("cross",[1,0],[1,0,0]);
m.update(.25);at("quarter",[.75,.25],[.75,.25,0]);m.update(.25);at("half",[.5,.5],[.5,.5,0]);m.update(.5);at("end",[0,1],[0,1,0]);
console.log(JSON.stringify({scope:"r188 AnimationAction ordinary normalized dyadic crossfade; public times/effective weights/time scales and pose; no Tria interrupted stop/phase/cache parity",revision:REVISION,rows,existingActionIdentity:true}));
