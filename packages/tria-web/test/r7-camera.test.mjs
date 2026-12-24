import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";
import { Element, send } from "./shared.mjs";

cpu.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
gpu.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const topDown = {
  eye: [0, 4, 0], target: [0, 0, 0], up: [0, 0, -1],
};
const normal = {
  eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0],
};
const rolled = {
  eye: [0, 0, 4], target: [0, 0, 0], up: [1, 0, 0],
};
const cameraScene = camera => JSON.stringify({ nodes: [], camera });
const close = (actual, expected, epsilon = 1e-4) => {
  assert.equal(actual.length, expected.length);
  actual.forEach((x, i) => assert.ok(Math.abs(x - expected[i]) < epsilon,
    `${actual} != ${expected}`));
};
const make = (t, mod) => {
  const e = new mod.TriaEngine(64, 64);
  e.camera.lookAt(normal);
  t.after(() => e.dispose());
  return e;
};

for (const [entry, module] of [["CPU", cpu], ["GPU-capable", gpu]]) {
  test(`${entry}: explicit camera up enables a top-down plan and screen rays without replacing live handles`, (t) => {
    const e = make(t, module);
    const floor = e.physics.addGround(0);
    const mat = e.materials.create({ unlit: true, baseColor: [0, 1, 0] });
    const node = e.scene.addPrimitive("map object", "box", mat);
    e.camera.lookAt({ ...topDown, fovY: 0.9, near: 0.1, far: 50 });
    assert.deepEqual(e.camera.getUp(), [0, 0, -1]);
    assert.deepEqual(Object.keys(e.camera.get()), ["eye", "target", "fovY", "near", "far"]);
    const center = e.camera.ray(0, 0);
    close(center.origin, [0, 3.9, 0]);
    close(center.direction, [0, -1, 0]);
    assert.deepEqual(e.camera.rayAt(32, 32), center);
    const groundHit = e.physics.raycast(center.origin, center.direction, 10);
    assert.equal(groundHit.bodyId, floor);
    close(groundHit.point, [0, 0, 0]);
    close([groundHit.distance], [3.9]);

    // Different CSS and physical sizes, with an off-center point on the plan.
    const world = [0.75, 0, -0.75];
    const physical = e.camera.toScreen(world);
    const cssElement = { clientWidth: 96, clientHeight: 32 };
    const css = e.camera.toScreen(world, cssElement);
    assert.ok(physical.x > 32 && physical.y < 32);
    const ray = e.camera.rayAt(css.x, css.y, cssElement);
    close(ray.direction, e.camera.rayAt(physical.x, physical.y).direction);
    close([Math.hypot(...ray.direction)], [1]);
    close(e.physics.raycast(ray.origin, ray.direction, 10).point, world);

    // Legacy continuous visual picking agrees with the ray and live node.
    const hit = e.pick(0, 0);
    assert.equal(hit.nodeId, node);
    close(hit.position, center.origin.map((x, i) => x + center.direction[i] * hit.distance));
    assert.equal(e.pickPixel(32, 32).nodeId, node);
    const pixels = e.renderCpu();
    assert.deepEqual([...pixels.slice((32 * 64 + 32) * 4, (32 * 64 + 32) * 4 + 3)], [0, 255, 0]);

    // Moving the eye without repeating the up option preserves orientation.
    e.camera.lookAt({ eye: [0, 6, 0], target: [0, 0, 0] });
    assert.deepEqual(e.camera.getUp(), topDown.up);
    e.resize(96, 64);
    assert.deepEqual(e.camera.getUp(), topDown.up);
    assert.equal(e.camera.fit(node), true);
    assert.deepEqual(e.camera.getUp(), topDown.up);
    assert.equal(e.scene.getName(node), "map object");
    assert.equal(e.physics.raycast([0, 4, 0], [0, -1, 0], 10).bodyId, floor);
    assert.deepEqual(JSON.parse(e.exportSceneJson()).camera.up, topDown.up);

    // Outside is intentional for dragging; malformed coordinates don't coerce to zero.
    const outside = e.camera.rayAt(-10, 20);
    assert.ok(outside);
    close([Math.hypot(...outside.direction)], [1]);
    assert.ok(e.camera.ray(1.5, -1.5));
    assert.equal(e.camera.rayAt(0, 0, { clientWidth: 0, clientHeight: 64 }), null);
    assert.equal(e.camera.rayAt(0, 0, { clientWidth: NaN, clientHeight: 64 }), null);
    for (const invalid of [NaN, Infinity, "0", null]) {
      assert.throws(() => e.camera.rayAt(invalid, 0), /finite numbers/);
      assert.throws(() => e.camera.ray(0, invalid), /finite numbers/);
    }
  });

  test(`${entry}: camera up and projection validation are transactional and rolled orientation is readable`, (t) => {
    const e = make(t, module);
    e.camera.lookAt(rolled);
    assert.deepEqual(e.camera.getUp(), rolled.up);
    const side = e.camera.toScreen([0, 1, 0]);
    assert.ok(side.x < 32);
    close([side.y], [32]);
    const before = e.exportSceneJson();
    for (const up of [[0, 0, 0], [0, 0, 1], [NaN, 0, 0], [0, 1], ["x", 0, 1], null]) {
      assert.throws(() => e.camera.lookAt({ ...rolled, up }), Error);
      assert.equal(e.exportSceneJson(), before);
    }
    for (const options of [{ near: 0 }, { far: 0.01 }, { fovY: NaN }, { fovY: "1" }]) {
      assert.throws(() => e.camera.lookAt({ ...rolled, ...options }), Error);
      assert.equal(e.exportSceneJson(), before);
    }
    // Keep an authored roll across lookAt calls and a scene-document roundtrip.
    e.camera.lookAt({ eye: [0, 0, 6], target: [0, 0, 0] });
    assert.deepEqual(e.camera.getUp(), rolled.up);
    const exported = e.exportSceneJson();
    e.camera.lookAt(normal);
    e.importSceneJson(exported);
    assert.deepEqual(e.camera.getUp(), rolled.up);
    assert.ok(e.camera.toScreen([0, 1, 0]).x < 32);
    assert.equal(e.update(0), false);
    assert.deepEqual(e.camera.getUp(), rolled.up);
  });

  test(`${entry}: incompatible orbit transitions are atomic and successful imports release stale DOM controls`, (t) => {
    const e = make(t, module);
    const element = new Element();
    e.camera.orbit(element, { smoothing: 0, minDistance: 0.1, maxDistance: 100 });
    assert.equal(element.style.touchAction, "none");
    const wheel = { deltaY: 100, clientX: 110, clientY: 70 };
    const previous = e.camera.get();
    assert.throws(() => e.camera.lookAt(rolled), /orbit controls require a \+Y-up camera/);
    assert.deepEqual(e.camera.get(), previous);
    assert.deepEqual(e.camera.getUp(), normal.up);
    assert.equal(element.style.touchAction, "none");
    assert.equal(send(element, "wheel", wheel).defaultPrevented, true);
    e.update(0.016);
    assert.ok(e.camera.get().eye[2] > previous.eye[2], "old orbit survives rejected change");

    // A failed import keeps the old controls. A compatible one also keeps them.
    assert.throws(() => e.importSceneJson("{"), Error);
    assert.equal(element.style.touchAction, "none");
    e.importSceneJson(cameraScene(normal));
    assert.equal(element.style.touchAction, "none");
    assert.equal(send(element, "wheel", wheel).defaultPrevented, true);
    e.update(0.016);
    assert.ok(e.camera.get().eye[2] > 4);

    // A rolled imported camera must not be silently changed by the next update.
    e.importSceneJson(cameraScene(rolled));
    assert.equal(element.style.touchAction, "pan-y");
    assert.equal(send(element, "wheel", wheel).defaultPrevented, false);
    assert.equal(send(element, "contextmenu").defaultPrevented, false);
    const rollBefore = e.camera.toScreen([0, 1, 0]);
    assert.equal(e.update(0), false);
    assert.deepEqual(e.camera.getUp(), rolled.up);
    assert.deepEqual(e.camera.toScreen([0, 1, 0]), rollBefore);
    assert.throws(() => e.camera.orbit(element), /\+Y-up camera/);
    assert.equal(element.style.touchAction, "pan-y");
    assert.equal(send(element, "wheel", wheel).defaultPrevented, false);

    // Top-down import releases an existing orbit too. No invisible handlers
    // keep the page from scrolling, and controls can be started later.
    e.camera.lookAt(normal);
    e.camera.orbit(element, { smoothing: 0 });
    e.importSceneJson(cameraScene(topDown));
    assert.deepEqual(e.camera.getUp(), topDown.up);
    assert.equal(element.style.touchAction, "pan-y");
    assert.equal(send(element, "wheel", wheel).defaultPrevented, false);
    assert.throws(() => e.camera.orbit(element), /\+Y-up camera/);
    assert.equal(element.style.touchAction, "pan-y");
    e.camera.lookAt(normal);
    e.camera.orbit(element, { smoothing: 0 });
    assert.equal(element.style.touchAction, "none");
    e.camera.endOrbit();
    assert.equal(element.style.touchAction, "pan-y");
    assert.equal(send(element, "wheel", wheel).defaultPrevented, false);
  });
}
