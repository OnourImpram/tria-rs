import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const bytes = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(bytes("")); gpu.initTriaSync(bytes("_gpu")); });
const common = { position: [0, 0, 0], color: [1, 1, 1], intensity: 4, range: 20 };
const near = (actual, expected) => {
  assert.equal(actual.length, expected.length);
  for (let i = 0; i < actual.length; i++) assert.ok(Math.abs(actual[i] - expected[i]) < 1e-5, `${actual} != ${expected}`);
};
const lightFields = json => {
  const d = JSON.parse(json);
  return { directionals: d.directionals ?? [], points: d.points ?? [], spots: d.spots ?? [], rects: d.rects ?? [] };
};

for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${kind}: attached lights export their current world pose without requiring a draw`, () => {
    const e = new sdk.TriaEngine(16, 16);
    try {
      const carrier = e.scene.addGroup("carrier", { position: [2, 3, 4] });
      const node = e.scene.addGroup("lamp", { parent: carrier, position: [1, 0, 0] });
      const directional = e.lights.addDirectional({ direction: [1, 0, 0], node });
      const point = e.lights.addPoint({ ...common, node, castShadow: true });
      const spot = e.lights.addSpot({ ...common, direction: [0, 1, 0], innerAngle: 0.2, outerAngle: 0.4, node });
      const rect = e.lights.addRect({ position: [0, 0, 0], rotation: [0, 0, 0, 1], width: 1, height: 2, node });
      const free = e.lights.addPoint({ ...common, position: [7, 8, 9] });
      const first = e.exportSceneJson();
      assert.equal(e.telemetry().frame_count, 0);
      const start = lightFields(first);
      near(start.directionals[0].direction, [0, 0, 1]);
      for (const lamp of [start.points[0], start.spots[0], start.rects[0]]) near(lamp.position, [3, 3, 4]);
      near(start.spots[0].direction, [0, 0, -1]);
      near(start.rects[0].rotation, [0, 0, 0, 1]);
      near(start.points[1].position, [7, 8, 9]);
      assert.equal(e.exportSceneJson(), first, "no hidden drawing or mutation");
      e.renderCpu();
      assert.equal(e.exportSceneJson(), first, "export without drawing agrees with drawn pose");

      const other = e.scene.addGroup("other", { position: [5, 6, 7] });
      e.scene.setParent(node, other);
      e.scene.setPosition(node, 0, 0, 0).setEuler(node, 0, Math.PI / 2, 0);
      const previousFrameCount = e.telemetry().frame_count;
      const beforeDraw = e.exportSceneJson();
      const moved = lightFields(beforeDraw);
      near(moved.directionals[0].direction, [1, 0, 0]);
      for (const lamp of [moved.points[0], moved.spots[0], moved.rects[0]]) near(lamp.position, [5, 6, 7]);
      near(moved.spots[0].direction, [-1, 0, 0]);
      near(moved.rects[0].rotation, [0, Math.SQRT1_2, 0, Math.SQRT1_2]);
      near(moved.points[1].position, [7, 8, 9]);
      assert.deepEqual(moved.points[0].cast_shadow, start.points[0].cast_shadow);
      assert.equal(e.telemetry().frame_count, previousFrameCount);
      e.renderCpu();
      assert.equal(e.exportSceneJson(), beforeDraw);

      // Explicit detachment retains the light's supplied world position and ID.
      e.lights.updatePoint(point, { node: null, position: [9, 8, 7] });
      e.scene.setPosition(other, -3, -2, -1);
      const detached = lightFields(e.exportSceneJson());
      near(detached.points[0].position, [9, 8, 7]);
      near(detached.points[1].position, [7, 8, 9]);
      near(detached.spots[0].position, [-3, -2, -1]);
      e.scene.remove(node);
      assert.deepEqual(e.lights.ids(), [point, free]);
      const remaining = lightFields(e.exportSceneJson());
      assert.deepEqual([remaining.directionals.length, remaining.spots.length, remaining.rects.length], [0, 0, 0]);
      assert.throws(() => e.lights.remove(directional));
      assert.throws(() => e.lights.remove(spot));
      assert.throws(() => e.lights.remove(rect));
    } finally { e.dispose(); }
  });

  test(`${kind}: saving a moved attached light imports the exact current picture, not the preceding draw`, () => {
    const e = new sdk.TriaEngine(48, 48);
    const imported = new sdk.TriaEngine(48, 48);
    try {
      e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
      e.lights.clearSun().setAmbient([0, 0, 0]);
      e.scene.addPrimitive("sphere", "sphere", e.materials.create({ baseColor: [1, 1, 1, 1], roughness: 1, metallic: 0 }));
      const node = e.scene.addGroup("lamp", { position: [0, 0, 3] });
      e.lights.addPoint({ ...common, node, intensity: 10, range: 4 });
      const bright = e.renderCpu();
      const center = (24 * 48 + 24) * 4;
      assert.ok(bright[center] > 100);
      e.scene.setPosition(node, 10, 0, 3);
      const previousFrameCount = e.telemetry().frame_count;
      const saved = e.exportSceneJson();
      assert.equal(e.telemetry().frame_count, previousFrameCount);
      imported.importSceneJson(saved);
      const roundtrip = imported.renderCpu();
      const dark = e.renderCpu();
      assert.deepEqual([...dark.subarray(center, center + 4)], [0, 0, 0, 255]);
      assert.notDeepEqual(dark, bright);
      assert.ok(roundtrip.length === dark.length && roundtrip.every((v, i) => v === dark[i]),
        `save must not use the previous light position: imported ${[...roundtrip.subarray(center, center + 4)]}, current ${[...dark.subarray(center, center + 4)]}`);
      assert.equal(e.exportSceneJson(), saved, "rendering alone cannot change a scene document");
    } finally { e.dispose(); imported.dispose(); }
  });

  test(`${kind}: invalid composed transform rejects export and leaves live lights and frame untouched`, () => {
    const e = new sdk.TriaEngine(32, 32);
    try {
      const node = e.scene.addGroup("lamp", { position: [1, 2, 3] });
      const point = e.lights.addPoint({ ...common, node });
      e.renderCpu();
      const before = e.exportSceneJson();
      const previous = e.telemetry();
      // Each local TRS is finite but the composition overflows f32.
      const parent = e.scene.addGroup("large", { scale: 1e30 });
      const child = e.scene.addGroup("overflow", { position: [1e30, 0, 0], parent });
      e.scene.setParent(node, child);
      assert.throws(() => e.exportSceneJson(), /invalid.*transform/);
      assert.equal(e.telemetry().frame_count, previous.frame_count);
      assert.deepEqual(e.lights.ids(), [point]);
      assert.equal(e.scene.getParent(node), child);
      e.scene.setParent(node, null);
      e.scene.remove(parent);
      assert.equal(e.exportSceneJson(), before);
      assert.deepEqual(e.telemetry(), previous);
    } finally { e.dispose(); }
  });
}
