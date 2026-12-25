// Additive R44 inspection; actual CPU rendering through both SDK entries.
// Existing native document/geometry controls are independent of the new getter.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "../src/index.ts";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";
before(() => {
  initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
});
const WIDTH=48, HEIGHT=48;
const sha=bytes=>createHash("sha256").update(bytes).digest("hex");
function make(Engine,t) {
  const e=new Engine(WIDTH,HEIGHT);
  t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  e.lights.clearSun().setAmbient([0,0,0]);
  return e;
}
function freeLights(e) {
  const ids=[
    e.lights.addDirectional({direction:[0,0,2]}),
    e.lights.addPoint({position:[1,2,3],color:[.25,.5,1],intensity:3,range:8}),
    e.lights.addSpot({position:[-1,2,3],direction:[0,0,-2],color:[1,.5,.25],intensity:2,range:9,innerAngle:.25,outerAngle:.5}),
    e.lights.addRect({position:[2,3,4],rotation:[0,0,0,2],color:[.5,.25,1],intensity:2,width:3,height:4}),
  ];
  e.lights.updateDirectional(ids[0],{intensity:2});
  e.lights.updateRect(ids[3],{width:5});
  return ids;
}
const expected=[
  {kind:"directional",direction:[0,0,1],color:[1,1,1],intensity:2},
  {kind:"point",position:[1,2,3],color:[.25,.5,1],intensity:3,range:8},
  {kind:"spot",position:[-1,2,3],direction:[0,0,-1],color:[1,.5,.25],intensity:2,range:9,innerAngle:.25,outerAngle:.5},
  {kind:"rect",position:[2,3,4],rotation:[0,0,0,1],color:[.5,.25,1],intensity:2,width:5,height:4},
];
function documentValues(e) {
  const d=JSON.parse(e.exportSceneJson());
  const [dl,p,s,r]=[d.directionals[0],d.points[0],d.spots[0],d.rects[0]];
  return [
    {kind:"directional",direction:dl.direction,color:dl.color,intensity:dl.intensity},
    {kind:"point",position:p.position,color:p.color,intensity:p.intensity,range:p.range},
    {kind:"spot",position:s.position,direction:s.direction,color:s.color,intensity:s.intensity,range:s.range,innerAngle:s.inner_angle,outerAngle:s.outer_angle},
    {kind:"rect",position:r.position,rotation:r.rotation,color:r.color,intensity:r.intensity,width:r.width,height:r.height},
  ];
}
// JSON has no signed-zero representation. Native tuple getters retain -0,
// so compare document values after normalizing only that serialization detail.
function documentComparable(values) {
  return values.map(light => Object.fromEntries(Object.entries(light).map(([key,value]) => [
    key, Array.isArray(value) ? value.map(n => Object.is(n,-0) ? 0 : n) : value,
  ])));
}
function requireGetter(e) {
  assert.equal(typeof e.lights.get,"function","R44 typed current light getter is required");
}
function state(e) { return {scene:e.exportSceneJson(),telemetry:e.telemetry(),ids:e.lights.ids()}; }
function queryWithoutMutation(e,ids) {
  const before=state(e), result=ids.map(id=>e.lights.get(id));
  assert.deepEqual(state(e),before,"light inspection must not draw or modify the scene");
  return result;
}
function near(a,b) {
  assert.equal(a.length,b.length);
  for(let i=0;i<a.length;i++)assert.ok(Math.abs(a[i]-b[i])<1e-5,`${a} != ${b}`);
}
function attachedLights(e) {
  const parent=e.scene.addGroup("carrier",{position:[2,0,3]});
  const node=e.scene.addGroup("lamp",{parent,position:[-2,0,0]});
  const ids=[
    e.lights.addDirectional({direction:[1,0,0],node,intensity:0}),
    e.lights.addPoint({position:[9,8,7],color:[1,1,1],intensity:10,range:4,node}),
    e.lights.addSpot({position:[8,7,6],direction:[0,1,0],color:[1,.5,.25],intensity:0,range:9,innerAngle:.25,outerAngle:.5,node}),
    e.lights.addRect({position:[7,6,5],rotation:[0,0,0,1],width:2,height:3,intensity:0,node}),
  ];
  e.scene.addPrimitive("sphere","sphere",e.materials.create({baseColor:[1,1,1,1],roughness:1,metallic:0}));
  return {parent,node,ids};
}
function checkPose(values,position,directional,spot,rotation) {
  near(values[0].direction,directional);
  for(const light of values.slice(1))near(light.position,position);
  near(values[2].direction,spot);
  const q=values[3].rotation;
  assert.ok(Math.abs(Math.abs(q.reduce((v,x,i)=>v+x*rotation[i],0))-1)<1e-5);
}
const CENTER=(HEIGHT/2*WIDTH+WIDTH/2)*4;
for(const [label,Engine,Raw] of [["CPU",BaseEngine,BaseRaw],["GPU-capable CPU",AssetEngine,AssetRaw]]) {
  test(`${label}: prior actual regular-light native document and draw controls`,t=>{
    const e=make(Engine,t),ids=freeLights(e);
    assert.deepEqual(documentValues(e),expected);
    assert.deepEqual(e.lights.ids(),ids);
    assert.equal(e.telemetry().frame_count,0);
    const a=make(Engine,t),{parent}=attachedLights(a);
    checkPose(documentValues(a),[0,0,3],[0,0,1],[0,0,-1],[0,0,0,1]);
    const bright=Buffer.from(a.renderCpu());
    assert.ok(bright[CENTER]>100);
    a.scene.setPosition(parent,12,0,3).setRotation(parent,0,1,0,0);
    checkPose(documentValues(a),[14,0,3],[0,0,-1],[0,0,1],[0,1,0,0]);
    const dark=Buffer.from(a.renderCpu());
    assert.deepEqual([...dark.subarray(CENTER,CENTER+4)],[0,0,0,255]);
    assert.notDeepEqual(bright,dark);
    console.log(`R44_LIGHT_CONTROL ${label} ${bright[CENTER]} ${sha(bright)} ${sha(dark)}`);
  });
  test(`${label}: get returns normalized typed values for all four kinds and independent snapshots`,t=>{
    const e=make(Engine,t),ids=freeLights(e);
    assert.deepEqual(documentValues(e),expected);
    const before=state(e);
    requireGetter(e);
    const first=queryWithoutMutation(e,ids),second=queryWithoutMutation(e,ids);
    assert.deepEqual(first,expected);assert.deepEqual(second,expected);
    assert.notStrictEqual(first[1],second[1]);assert.notStrictEqual(first[1].position,second[1].position);
    assert.notStrictEqual(first[1].color,second[1].color);
    try { first[1].position[0]=999;first[1].color[0]=0; } catch(error) { assert(error instanceof TypeError); }
    assert.deepEqual(queryWithoutMutation(e,ids),expected);
    assert.deepEqual(state(e),before);
    e.lights.updatePoint(ids[1],{position:[-2,4,6],intensity:5});
    assert.deepEqual(e.lights.get(ids[1]),{...expected[1],position:[-2,4,6],intensity:5});
    assert.deepEqual(second,expected,"previous snapshots remain owned after updates");
  });
  test(`${label}: get resolves only the requested current pose before draw and preserves native collapsed-basis fallback`,t=>{
    const e=make(Engine,t),{parent,ids}=attachedLights(e);
    const initial=documentValues(e);
    checkPose(initial,[0,0,3],[0,0,1],[0,0,-1],[0,0,0,1]);
    requireGetter(e);
    assert.deepEqual(documentComparable(queryWithoutMutation(e,ids)),initial);
    const bright=Buffer.from(e.renderCpu());
    assert.ok(bright[CENTER]>100);
    e.scene.setPosition(parent,12,0,3).setRotation(parent,0,1,0,0);
    const current=queryWithoutMutation(e,ids);
    checkPose(current,[14,0,3],[0,0,-1],[0,0,1],[0,1,0,0]);
    assert.deepEqual(documentComparable(current),documentValues(e));
    const dark=Buffer.from(e.renderCpu());
    assert.deepEqual([...dark.subarray(CENTER,CENTER+4)],[0,0,0,255]);
    assert.notDeepEqual(bright,dark);
    assert.deepEqual(queryWithoutMutation(e,ids),current);
    e.scene.setScale(parent,0);
    assert.deepEqual(queryWithoutMutation(e,ids),current,"collapsed axes retain last resolved native pose");
    e.scene.setScale(parent,1);
    const free=e.lights.addPoint({position:[4,5,6],color:[1,1,1],intensity:0,range:4});
    const good=e.lights.get(free),before=state(e);
    const big=e.scene.addGroup("large",{scale:1e30});
    const invalid=e.scene.addGroup("overflow",{parent:big,position:[1e30,0,0]});
    const bad=e.lights.addPoint({position:[0,0,0],color:[1,1,1],intensity:0,range:4,node:invalid});
    assert.throws(()=>e.exportSceneJson(),/invalid.*transform/);
    const frame=e.telemetry().frame_count;
    assert.deepEqual(e.lights.get(free),good,"unrelated broken attachment must not prevent reading a valid light");
    assert.throws(()=>e.lights.get(bad),/invalid.*transform/);
    assert.equal(e.telemetry().frame_count,frame);
    e.scene.remove(big);
    assert.deepEqual(state(e),before);
  });
  test(`${label}: get rejects invalid, retired and disposed owners before unsafe raw access`,t=>{
    const e=make(Engine,t),ids=freeLights(e),alternate=make(Engine,t);
    const live=freeLights(alternate)[1];
    assert.deepEqual(e.lights.ids(),ids);
    requireGetter(e);
    const before=state(e);
    for(const id of [-1,.5,NaN,0x100000000])assert.throws(()=>e.lights.get(id),/expected an id returned by this engine/);
    assert.throws(()=>e.lights.get(999),/light/);
    assert.deepEqual(state(e),before);
    e.lights.remove(ids[0]);assert.throws(()=>e.lights.get(ids[0]),/light/);
    const owner=e.lights;e.dispose();
    // Instrument only after disposing. Neither function below may reach the
    // freed native pointer, even if the proposed owner guard is missing.
    const oldKind=Raw.prototype.light_kind,oldValues=Raw.prototype.light_resolved_values;
    let rawCalls=0;
    const unsafe=()=>{rawCalls++;throw new Error("guard fixture blocked raw call");};
    try {
      Raw.prototype.light_kind=unsafe;Raw.prototype.light_resolved_values=unsafe;
      assert.throws(()=>owner.get(ids[1]),/disposed/);
      assert.equal(rawCalls,0,"stale owner must stop before either raw call");
    } finally {
      Raw.prototype.light_kind=oldKind;Raw.prototype.light_resolved_values=oldValues;
    }
    assert.deepEqual(alternate.lights.get(live),expected[1]);
  });
}
