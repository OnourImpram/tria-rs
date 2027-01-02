// R114 explicit additive orthographic fit, not a change to legacy fit().
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initGpu, TriaEngine as Gpu } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as GpuRaw } from "../wasm/tria_wasm_gpu.js";

before(() => {
  initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
  initGpu(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
});

const API = "fitOrthographic", RAW = "fit_orthographic_camera";
const W = 96, H = 48, MARGIN = 1.25;
const SELECTED = [[2,-3,5],[6,1,9]];
const WHOLE = [[-7,-3,-3],[6,6,9]];
const UP = [1,0,0];
const projection = asym => ({
  eye:[0,0,4],target:[0,0,0],up:UP,
  left:asym?-1:-2,right:asym?3:2,bottom:asym?-.5:-1,top:asym?1.5:1,
  near:.5,far:20,
});
const mark = row => console.log("R114_ORTHOGRAPHIC_FIT " + JSON.stringify(row));
const corners = ([lo,hi]) => lo.flatMap((_,i) => i===0 ?
  [lo[0],hi[0]].flatMap(x=>[lo[1],hi[1]].flatMap(y=>[lo[2],hi[2]].map(z=>[x,y,z]))) : []);
const packet = o => [...o.eye,...o.target,...o.up,o.left,o.right,o.bottom,o.top,o.near,o.far];
const f32 = Float32Array.from.bind(Float32Array);
const near = (a,b,eps=3e-5) => assert.ok(Number.isFinite(a) && Math.abs(a-b)<=eps,
  "expected " + b + ", got " + a);
const close = (a,b,eps=3e-5) => {assert.equal(a.length,b.length);a.forEach((x,i)=>near(x,b[i],eps));};
const basis = m => [m[0],m[4],m[8],m[1],m[5],m[9],m[2],m[6],m[10]];
const GOLD_BASIS = [0,-1,0,1,0,0,0,0,1];

function fixture(t, Engine, Raw) {
  const e = new Engine(W,H), r = new Raw(W,H);
  t.after(()=>{e.dispose();r.free();});
  const g = e.geometries.primitive("box"), m = e.materials.create({unlit:true});
  const rg = r.primitive_geometry("box"), rm = r.set_material(undefined,"unlit",Float64Array.of(1));
  const add = (name,parent,pos,scale,visible,mesh) => {
    const opts = {parent,position:pos,scale,visible};
    const id = mesh?e.scene.addMesh(name,g,m,opts):e.scene.addGroup(name,opts);
    const rid = r.add_node(name,parent??undefined,mesh?rg:undefined,mesh?rm:undefined,
      f32([...pos,0,0,0,1,...scale]),visible);
    assert.equal(id,rid);return id;
  };
  const selected = add("selected",null,[0,0,0],[1,1,1],true,false);
  add("visible",selected,[3,-2,6],[2,2,2],true,true);
  const hidden = add("hidden",selected,[5,0,8],[2,2,2],false,true);
  add("unselected",null,[-6,5,-2],[2,2,2],true,true);
  const empty = add("empty",null,[100,100,100],[1,1,1],true,false);
  assert.equal(e.scene.isVisible(hidden),false);
  for(const [id,expected] of [[selected,SELECTED],[undefined,WHOLE]]) {
    const a=e.scene.worldBounds(id);assert.deepEqual([a.min,a.max],expected);
    assert.deepEqual([...r.world_bounds(id)],expected.flat());
  }
  assert.equal(e.scene.worldBounds(empty),null);
  assert.deepEqual([...r.world_bounds(empty)],[]);
  return {e,r,selected,empty};
}
function adopt(f,o) {
  f.e.camera.setOrthographicBounds(o);
  f.r.set_orthographic_camera_bounds(f32(o.eye),f32(o.target),f32(o.up),
    o.left,o.right,o.bottom,o.top,o.near,o.far);
}
function state(f) {
  const {e,r}=f;
  return {
    camera:e.camera.getOrthographicBounds(),raw:[...r.orthographic_camera_bounds_values()],
    matrices:[...e.camera.getViewMatrices().viewProjection],
    rawMatrices:[...r.camera_view_matrices(new Uint32Array(0))],
    nodes:e.scene.ids().map(id=>e.scene.get(id)),
    scene:Buffer.from(e.exportGlb({camera:false})),
    rawScene:Buffer.from(r.export_scene_glb(false)),
    telemetry:e.telemetry(),rawTelemetry:JSON.parse(r.telemetry_json()),
  };
}
function capability(f,entry,kind) {
  const types=[typeof f.e.camera[API],typeof f.r[RAW]];
  if(types[0]==="undefined" && types[1]==="undefined") {
    const before=state(f);
    assert.throws(()=>f.e.camera[API](f.selected,MARGIN),TypeError);
    assert.throws(()=>f.r[RAW](f.selected,MARGIN),TypeError);
    assert.deepEqual(state(f),before);
    mark({entry,kind,capability:"absent",wrapper:"undefined",native:"undefined",stateUnchanged:true});
    assert.fail("R114_ORTHOGRAPHIC_FIT_REQUIRED");
  }
  assert.deepEqual(types,["function","function"],"SDK and native capability must agree");
}
// Pure mathematical oracle independent of the new method. The rolled camera
// view's x=-worldY, y=worldX, z=worldZ. Fit preserves authored width:height
// and normalized off-axis optical center, so the limiting axis has 1/margin
// half-coverage and the other axis follows the same uniform zoom.
function oracle(bounds) {
  const [lo,hi]=bounds;
  const cx=(lo[0]+hi[0])/2,cy=(lo[1]+hi[1])/2;
  const width=hi[1]-lo[1],height=hi[0]-lo[0];
  const zoom=Math.max(width/4,height/2)*MARGIN;
  return {zoom,ndc:([x,y])=>[-(y-cy)*2/(4*zoom),(x-cx)*2/(2*zoom)]};
}
function projectionOracle(f,bounds,initial,expectNative=true) {
  const {e,r}=f,actual=e.camera.getOrthographicBounds(),want=oracle(bounds);
  assert.ok(actual.near>0 && actual.far>actual.near && Number.isFinite(actual.far));
  close(actual.up,UP);close(basis(e.camera.getViewMatrices().view),GOLD_BASIS);
  close([actual.left,actual.right,actual.bottom,actual.top],
    [initial.left,initial.right,initial.bottom,initial.top].map(x=>x*want.zoom));
  if(expectNative) close([...r.orthographic_camera_bounds_values()],packet(actual));
  for(const c of corners(bounds)) {
    const s=e.camera.toScreen(c);assert.ok(s?.visible,"all fitted AABB corners visible");
    close([2*s.x/e.width-1,1-2*s.y/e.height],want.ndc(c));
    assert.ok(s.depth>=0 && s.depth<=1 && Number.isFinite(s.depth));
    if(expectNative) close([...r.project_point(...c)],[s.x,s.y,s.depth]);
  }
  const ray=e.camera.ray(0,0);close(ray.direction,[0,0,-1]);
  return actual;
}
function noSceneEdit(before,after) {
  assert.deepEqual(after.nodes,before.nodes);
  assert.deepEqual(after.scene,before.scene);
  assert.deepEqual(after.rawScene,before.rawScene);
  assert.deepEqual(after.telemetry,before.telemetry);
  assert.deepEqual(after.rawTelemetry,before.rawTelemetry);
}

for (const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU module",Gpu,GpuRaw]]) {
  test("R114 "+entry+" healthy historical fit and independent analytic orthographic projection",t=>{
    const f=fixture(t,Engine,Raw),{e,r}=f;
    const initial=projection(true);adopt(f,initial);
    const before=state(f);
    assert.throws(()=>e.camera.fit(f.selected,MARGIN),/orthographic/i);
    assert.throws(()=>r.fit_camera(f.selected,MARGIN),/orthographic/i);
    assert.deepEqual(state(f),before);
    // Manually author the independent solution: selected AABB lies behind
    // initial eye. Uniform zoom 2.5 and normalized asymmetry .5 give bounds
    // [-2.5,7.5]x[-1.25,3.75]. Move view center to [2.5,1.25].
    const manual={...initial,eye:[2.75,1.5,15],target:[2.75,1.5,11],
      left:-2.5,right:7.5,bottom:-1.25,top:3.75,near:1,far:20};
    adopt(f,manual);projectionOracle(f,SELECTED,initial);
    e.resize(144,72);r.resize(144,72);
    assert.deepEqual(e.camera.getOrthographicBounds(),manual);
    projectionOracle(f,SELECTED,initial);
    e.camera.lookAt({eye:[0,0,20],target:[0,0,0],up:[0,1,0]});
    assert.equal(e.camera.getOrthographicBounds(),null);
    assert.equal(e.camera.fit(f.selected,MARGIN),true);
    assert.ok(e.camera.get().near>0);
    assert.equal(e.camera.fit(f.empty,MARGIN),false);
    mark({entry,kind:"healthy",legacyOrthographicRejected:true,independentProjectedCorners:8,
      selectedBounds:SELECTED,wholeBounds:WHOLE,hiddenIncluded:true,resizeRetainsBounds:true,perspectiveFit:true});
  });
  test("R114 "+entry+" explicit fit keeps symmetric and asymmetric authored projection",t=>{
    const f=fixture(t,Engine,Raw),{e,r}=f;
    adopt(f,projection(true));capability(f,entry,"fit");
    for(const asym of [false,true]) {
      const initial=projection(asym);adopt(f,initial);
      const before=state(f);
      assert.equal(e.camera[API](f.selected,MARGIN),true);
      assert.equal(r[RAW](f.selected,MARGIN),true);
      const fitted=projectionOracle(f,SELECTED,initial);
      noSceneEdit(before,state(f));
      if(asym) assert.throws(()=>e.camera.getOrthographic(),/asymmetr/i);
      else {
        const symmetric=e.camera.getOrthographic();
        near(symmetric.xMag,5);near(symmetric.yMag,2.5);
      }
      e.resize(144,72);r.resize(144,72);
      assert.deepEqual(e.camera.getOrthographicBounds(),fitted);
      projectionOracle(f,SELECTED,initial);
      e.resize(W,H);r.resize(W,H);
      adopt(f,initial);
      assert.equal(e.camera[API](undefined,MARGIN),true);
      assert.equal(r[RAW](undefined,MARGIN),true);
      projectionOracle(f,WHOLE,initial);
      noSceneEdit(before,state(f));
    }
    mark({entry,kind:"fit",capability:"present",selectedAndWhole:true,symmetricAndAsymmetric:true,
      projectedCorners:48,orientation:true,hiddenIncluded:true,rawParity:true,noSceneEdit:true});
  });
  test("R114 "+entry+" explicit fit rejects invalid requests atomically and emptiness returns false",t=>{
    const f=fixture(t,Engine,Raw),{e,r}=f;
    adopt(f,projection(true));capability(f,entry,"atomic");
    const before=state(f);
    assert.equal(e.camera[API](f.empty,MARGIN),false);
    assert.equal(r[RAW](f.empty,MARGIN),false);
    assert.deepEqual(state(f),before);
    for(const margin of [0,.5,-1,NaN,Infinity]) {
      assert.throws(()=>e.camera[API](f.selected,margin));
      assert.throws(()=>r[RAW](f.selected,margin));
      assert.deepEqual(state(f),before);
    }
    assert.throws(()=>e.camera[API](0xffffffff,MARGIN));
    assert.throws(()=>r[RAW](0xffffffff,MARGIN));
    assert.deepEqual(state(f),before);
    // Default and explicit 1.1 are the same authored operation.
    assert.equal(e.camera[API](f.selected),true);
    assert.equal(r[RAW](f.selected,1.1),true);
    close([...r.orthographic_camera_bounds_values()],packet(e.camera.getOrthographicBounds()));
    const perspective={eye:[0,0,20],target:[0,0,0],up:[0,1,0],fovY:.9,near:.5,far:40};
    e.camera.lookAt(perspective);
    r.set_camera_with_up(f32(perspective.eye),f32(perspective.target),f32(perspective.up),.9,.5,40);
    const p=e.camera.get(),pr=[...r.camera_values()];
    assert.throws(()=>e.camera[API](f.selected,MARGIN),/orthographic/i);
    assert.throws(()=>r[RAW](f.selected,MARGIN),/orthographic/i);
    assert.deepEqual(e.camera.get(),p);assert.deepEqual([...r.camera_values()],pr);
    assert.equal(e.camera.getOrthographicBounds(),null);
    mark({entry,kind:"atomic",capability:"present",emptyFalse:true,malformedMargins:5,
      staleDenied:true,defaultParity:true,perspectiveDenied:true,stateUnchanged:true});
  });
}
