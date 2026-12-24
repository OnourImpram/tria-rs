import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const bytes = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(bytes("")); gpu.initTriaSync(bytes("_gpu")); });
const common = { position: [0,0,0], color: [1,1,1], intensity: 5, range: 10 };
const near = (actual, expected) => {
  assert.equal(actual.length, expected.length);
  for (let i = 0; i < actual.length; i++) assert.ok(Math.abs(actual[i] - expected[i]) < 1e-5, `${actual} != ${expected}`);
};
function lights(e, node) {
  const d = e.lights.addDirectional({ direction: [0,1,0], node });
  const p = e.lights.addPoint({ ...common, node });
  const s = e.lights.addSpot({ ...common, direction: [0,1,0], innerAngle: .2, outerAngle: .4, node });
  const r = e.lights.addRect({ position: [0,0,0], width: 1, height: 2, node });
  return [d,p,s,r];
}
function document(e) { return JSON.parse(e.exportSceneJson()); }
function overflow(e, node) {
  const parent = e.scene.addGroup("large", { scale: 1e30 });
  const child = e.scene.addGroup("overflow", { position: [1e30,0,0], parent });
  e.scene.setParent(node, child);
  return parent;
}

for (const [module, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${module}: all four lights detach at the same current pose with or without an intervening draw`, () => {
    const snapshots = [];
    for (const previousDraw of ["never", "before move", "after move"]) {
      const e = new sdk.TriaEngine(16,16);
      try {
        const node = e.scene.addGroup("lamp", { position: [0,0,3] });
        const ids = lights(e,node);
        if (previousDraw === "before move") e.renderCpu();
        e.scene.setPosition(node,4,5,6).setEuler(node,0,Math.PI/2,0);
        if (previousDraw === "after move") e.renderCpu();
        const frames = e.telemetry().frame_count;
        e.lights.updateDirectional(ids[0], { node: null });
        e.lights.updatePoint(ids[1], { node: null });
        e.lights.updateSpot(ids[2], { node: null });
        e.lights.updateRect(ids[3], { node: null });
        assert.equal(e.telemetry().frame_count, frames, "detachment may not draw");
        e.scene.remove(node);
        assert.deepEqual(e.lights.ids(), ids);
        const doc = document(e);
        const snapshot = [doc.directionals[0],doc.points[0],doc.spots[0],doc.rects[0]];
        near(snapshot[0].direction,[1,0,0]);
        for (const lamp of snapshot.slice(1)) near(lamp.position,[4,5,6]);
        near(snapshot[2].direction,[-1,0,0]);
        near(snapshot[3].rotation,[0,Math.SQRT1_2,0,Math.SQRT1_2]);
        snapshots.push(snapshot);
      } finally { e.dispose(); }
    }
    assert.deepEqual(snapshots[0],snapshots[2]);
    assert.deepEqual(snapshots[1],snapshots[2]);
  });

  test(`${module}: moving then detaching before draw keeps the current full picture`, () => {
    const frames = [];
    for (const drawBeforeDetach of [false,true]) {
      const e = new sdk.TriaEngine(48,48);
      try {
        e.camera.lookAt({ eye:[0,0,4], target:[0,0,0] });
        e.lights.clearSun().setAmbient([0,0,0]);
        e.scene.addPrimitive("sphere","sphere",e.materials.create({ baseColor:[1,1,1,1], roughness:1, metallic:0 }));
        const node = e.scene.addGroup("lamp",{ position:[0,0,3] });
        const light = e.lights.addPoint({ ...common, node, intensity:10, range:4 });
        const center = (24*48+24)*4;
        assert.ok(e.renderCpu()[center] > 100);
        e.scene.setPosition(node,10,0,3);
        if (drawBeforeDetach) e.renderCpu();
        e.lights.updatePoint(light,{ node:null });
        e.scene.remove(node);
        const frame = e.renderCpu();
        assert.deepEqual([...frame.subarray(center,center+4)],[0,0,0,255]);
        assert.deepEqual(document(e).points[0].position,[10,0,3]);
        assert.deepEqual(e.lights.ids(),[light]);
        frames.push(frame);
      } finally { e.dispose(); }
    }
    assert.ok(frames[0].every((v,i)=>v===frames[1][i]), "draw ordering changed pixels");
  });

  test(`${module}: explicit detach fields override resolved pose while omitted ones follow it`, () => {
    const e = new sdk.TriaEngine(16,16);
    try {
      const node = e.scene.addGroup("lamp");
      const [d,p,s,r] = lights(e,node);
      e.scene.setPosition(node,4,5,6).setEuler(node,0,Math.PI/2,0);
      e.lights.updateDirectional(d,{ node:null, direction:[0,1,0] });
      e.lights.updatePoint(p,{ node:null, position:[7,8,9] });
      e.lights.updateSpot(s,{ node:null, position:[9,8,7] });
      e.lights.updateRect(r,{ node:null, rotation:[0,0,0,1] });
      e.scene.remove(node);
      const doc = document(e);
      near(doc.directionals[0].direction,[0,1,0]);
      near(doc.points[0].position,[7,8,9]);
      near(doc.spots[0].position,[9,8,7]);
      near(doc.spots[0].direction,[-1,0,0]);
      near(doc.rects[0].position,[4,5,6]);
      near(doc.rects[0].rotation,[0,0,0,1]);
      e.lights.updatePoint(p,{ node:null, intensity:2 });
      near(document(e).points[0].position,[7,8,9]);
    } finally { e.dispose(); }
  });

  test(`${module}: rejected detachment preserves the prior settings, shadow and attachment`, () => {
    const e = new sdk.TriaEngine(16,16);
    try {
      const node = e.scene.addGroup("lamp",{ position:[1,2,3] });
      const light = e.lights.addPoint({ ...common, node, castShadow:true });
      e.renderCpu();
      const initial = document(e).points[0];
      e.scene.setPosition(node,4,5,6);
      const frames = e.telemetry().frame_count;
      assert.throws(()=>e.lights.updatePoint(light,{ node:null, range:0 }), /range/);
      assert.throws(()=>e.lights.updatePoint(light,{ node:null, color:[0,1,0], castShadow:{ near:0 } }), /near/);
      assert.equal(e.telemetry().frame_count,frames);
      e.renderCpu();
      const after = document(e).points[0];
      near(after.position,[4,5,6]);
      assert.deepEqual({ ...after, position:initial.position },initial);
      e.scene.remove(node);
      assert.deepEqual(e.lights.ids(),[], "failed detach did not clear attachment");
    } finally { e.dispose(); }
  });

  test(`${module}: detachment with omitted pose rejects invalid world without retiring the attachment`, () => {
    const e = new sdk.TriaEngine(16,16);
    try {
      const node = e.scene.addGroup("lamp",{ position:[1,2,3] });
      const light = e.lights.addPoint({ ...common, node });
      const parent = overflow(e,node);
      assert.throws(()=>e.lights.updatePoint(light,{ node:null }), /invalid.*transform/);
      assert.deepEqual(e.lights.ids(),[light]);
      e.scene.setParent(node,null);
      e.scene.remove(parent);
      e.scene.setPosition(node,4,5,6);
      e.renderCpu();
      near(document(e).points[0].position,[4,5,6]);
      e.scene.remove(node);
      assert.deepEqual(e.lights.ids(),[]);
    } finally { e.dispose(); }
  });

  test(`${module}: fully explicit detach may recover from an invalid former node pose`, () => {
    const e = new sdk.TriaEngine(16,16);
    try {
      const node = e.scene.addGroup("lamp");
      const [d,p,s,r] = lights(e,node);
      const parent = overflow(e,node);
      e.lights.updateDirectional(d,{ node:null, direction:[0,1,0] });
      e.lights.updatePoint(p,{ node:null, position:[7,8,9] });
      e.lights.updateSpot(s,{ node:null, position:[9,8,7], direction:[0,0,-1] });
      e.lights.updateRect(r,{ node:null, position:[5,4,3], rotation:[0,0,0,1] });
      e.scene.remove(parent);
      assert.deepEqual(e.lights.ids(),[d,p,s,r]);
      const doc = document(e);
      near(doc.directionals[0].direction,[0,1,0]);
      near(doc.points[0].position,[7,8,9]);
      near(doc.spots[0].position,[9,8,7]);
      near(doc.spots[0].direction,[0,0,-1]);
      near(doc.rects[0].position,[5,4,3]);
      near(doc.rects[0].rotation,[0,0,0,1]);
    } finally { e.dispose(); }
  });
}
