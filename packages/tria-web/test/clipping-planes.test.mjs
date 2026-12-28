import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { initTriaSync, TriaEngine } from "../src/index.ts";

initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));

test("clipping planes cut the picture and an empty list ends it", () => {
  const engine = new TriaEngine(32, 32);
  engine.scene.addPrimitive("box", "box", engine.materials.create({ baseColor: [1, 0, 0, 1] }));
  engine.camera.lookAt({ eye: [0, 0, 3], target: [0, 0, 0] });
  const whole = engine.renderCpu();
  const same = (a) => assert.deepEqual(engine.renderCpu(), a);

  // Keeps what is right of the middle.
  assert.equal(engine.setClippingPlanes([{ normal: [2, 0, 0], constant: 0 }]), engine);
  const half = engine.renderCpu();
  const red = (picture, x) => picture[(16 * 32 + x) * 4];
  assert.equal(red(half, 20), red(whole, 20));
  assert.notEqual(red(half, 11), red(whole, 11));

  // A refused list leaves the last one.
  const up = { normal: [0, 1, 0], constant: 0 };
  assert.throws(() => engine.setClippingPlanes([{ normal: [0, 0, 0], constant: 1 }]), /zero/);
  assert.throws(() => engine.setClippingPlanes([{ normal: [0, NaN, 0], constant: 1 }]));
  assert.throws(() => engine.setClippingPlanes(Array(7).fill(up)), /at most 6/);
  same(half);

  engine.setClippingPlanes([]);
  same(whole);
});

test("caps fill the cut through a solid, in its color or in another", () => {
  const engine = new TriaEngine(32, 32);
  engine.scene.addPrimitive("box", "box", engine.materials.create({ baseColor: [1, 0, 0, 1], unlit: true }));
  engine.camera.lookAt({ eye: [0, 0, 3], target: [0, 0, 0] });
  const planes = [{ normal: [0, 0, -1], constant: 0 }];
  const middle = () => [...engine.renderCpu().slice((16 * 32 + 16) * 4, (16 * 32 + 16) * 4 + 3)];
  const whole = middle();
  engine.setClippingPlanes(planes);
  const empty = middle();
  assert.notDeepEqual(empty, whole);
  engine.setClippingPlanes(planes, { caps: true });
  assert.deepEqual(middle(), whole);
  engine.setClippingPlanes(planes, { caps: [0, 1, 0], shadows: true });
  const [r, g] = middle();
  assert.ok(g > 200 && r < 50);
  // Left out, both are off again.
  engine.setClippingPlanes(planes);
  assert.deepEqual(middle(), empty);

  assert.throws(() => engine.setClippingPlanes(planes, { caps: [1, 0] }));
  assert.throws(() => engine.setClippingPlanes(planes, { caps: [-1, 0, 0] }), /caps/);
  assert.throws(() => engine.setClippingPlanes(planes, { shadows: 1 }), /shadows/);
  assert.throws(() => engine.setClippingPlanes(planes, { cap: true }));
});

test("a ray hits what is left of a mesh and the fill of a cut", () => {
  const engine = new TriaEngine(32, 32);
  const box = engine.scene.addPrimitive("box", "box", engine.materials.create({}));
  engine.camera.lookAt({ eye: [0, 0, 3], target: [0, 0, 0] });
  const planes = [{ normal: [0, 0, -1], constant: 0 }];
  const at = () => { const hit = engine.pick(0, 0); return hit && [hit.nodeId, Math.round(hit.position[2] * 1000) / 1000]; };
  const whole = at();
  assert.deepEqual(whole, [box, 0.5]);
  engine.setClippingPlanes(planes, { caps: true });
  assert.deepEqual(at(), [whole[0], 0]);
  engine.setClippingPlanes(planes);
  assert.deepEqual(at(), [whole[0], -0.5]);
  engine.setClippingPlanes([{ normal: [0, 0, 1], constant: -2 }]);
  assert.equal(engine.pick(0, 0), null);
});
