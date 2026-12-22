// Run with `node --test packages/tria-web/test/*.test.mjs` on Node 22.18 or newer, which reads TypeScript.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync, rgb, TriaEngine, version } from "../src/index.ts";
import { wasm_memory } from "../wasm/tria_wasm.js";
import { sceneTests } from "./shared.mjs";

before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url))));

sceneTests("CPU", () => ({ TriaEngine, rgb, memory: wasm_memory }));

function ball(width = 64, height = 48) {
  const engine = new TriaEngine(width, height);
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  const material = engine.materials.create({ baseColor: [0.9, 0.3, 0.1, 1] });
  const node = engine.scene.addPrimitive("ball", "sphere", material, [0, 0, 0], [2, 2, 2]);
  return { engine, material, node };
}

test("draws, picks, exports and imports on the CPU", () => {
  assert.equal(version(), "1.0.0");
  const { engine, node } = ball();
  const rgba = engine.renderCpu();
  assert.equal(rgba.length, 64 * 48 * 4);
  const center = (24 * 64 + 32) * 4;
  assert.notDeepEqual([...rgba.slice(center, center + 3)], [...rgba.slice(0, 3)]);
  assert.equal(engine.pick(0, 0)?.nodeId, node);
  assert.equal(engine.pick(0.99, 0.99), null);
  assert.deepEqual([...engine.exportPng().slice(1, 4)], [...Buffer.from("PNG")]);
  assert.equal(engine.telemetry().frame_count, 1);

  // An import keeps the aspect ratio of the engine it goes into.
  const square = new TriaEngine(48, 48);
  assert.equal(square.importSceneJson(engine.exportSceneJson()), 1);
  assert.equal(JSON.parse(square.exportSceneJson()).camera.aspect, 1);
  square.dispose();
  engine.dispose();
});

test("a wrong value fails at the call, as an Error that names it", () => {
  const { engine, material, node } = ball();
  const cases = [
    ["zero sun", () => engine.lights.setSun([0, 0, 0], [1, 1, 1]), /`sun direction` is \[0, 0, 0\]/],
    ["negative sun", () => engine.lights.setSun([0, 1, 0], [-1, 1, 1]), /`sun color` is -1/],
    ["NaN clear color", () => engine.setClearColor([NaN, 0, 0, 1]), /`clear color` is NaN/],
    ["NaN time", () => engine.setTime(NaN), /`time` is NaN/],
    ["point light range", () => engine.lights.addPoint({ position: [0, 1, 0], color: [1, 1, 1], intensity: 1, range: 0 }), /`range` is 0/],
    ["zero spot", () => engine.lights.addSpot({ position: [0, 1, 0], direction: [0, 0, 0], color: [1, 1, 1], intensity: 1, range: 5, innerAngle: 0.2, outerAngle: 0.4 }), /`spot direction`/],
    ["swapped spot angles", () => engine.lights.addSpot({ position: [0, 1, 0], direction: [0, -1, 0], color: [1, 1, 1], intensity: 1, range: 5, innerAngle: 0.5, outerAngle: 0.4 }), /inner <= outer/],
    ["fog", () => engine.lights.setFogExp2([1, 1, 1], -1), /`fog density` is -1/],
    ["IBL", () => engine.lights.enableStudioIbl(NaN), /`IBL intensity` is NaN/],
    ["cascades", () => engine.lights.enableCsm(9), /csm\.cascade_count/],
    ["roughness", () => engine.materials.create({ roughness: 2 }), /roughness/],
    ["primitive", () => engine.scene.addPrimitive("x", "blob", material), /unknown primitive `blob`/],
    ["missing material", () => engine.scene.addPrimitive("x", "box", undefined), /`materialId` is undefined/],
    ["unknown material", () => engine.scene.addPrimitive("x", "box", 99), /`materialId` is 99, but this engine has no such object/],
    ["zero rotation", () => engine.scene.setTransform(node, [0, 0, 0], [0, 0, 0, 0]), /`rotation` is/],
    ["NaN position", () => engine.scene.setTransform(node, [0, NaN, 0]), /`position` is NaN/],
    ["unknown node", () => engine.scene.updateInstancesBatch(new Uint32Array([7]), new Float32Array(16)), /`nodeId` is 7, but/],
    ["sphere mass", () => engine.physics.addSphere(node, 1, NaN), /`mass` is NaN/],
    ["physics dt", () => engine.physics.step(-1), /`dt` is -1/],
    ["particle dt", () => engine.particles.stepBatch(NaN), /`dt` is NaN/],
    ["splat length", () => engine.splats.loadPacked(new Float32Array(15)), /multiple of 14/],
    ["shader params", () => engine.shaderGraph.compilePreset("toon", new Float32Array(17)), /at most 16/],
    ["viewport", () => engine.resize(0, 10), /invalid 0x10 viewport/],
    ["PNG before a render", () => engine.exportPng(), /nothing to export/],
  ];
  for (const [name, call, message] of cases) {
    assert.throws(call, (error) => error instanceof Error && message.test(error.message), name);
  }
  // Nothing above left the scene in a state that cannot be drawn.
  assert.equal(engine.renderCpu().length, 64 * 48 * 4);
  assert.equal(engine.pick(0, 0)?.nodeId, node);
  engine.dispose();
});

test("a failed batch moves nothing", () => {
  const { engine, node } = ball();
  const away = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 50, 0, 0, 1];
  const singular = new Array(16).fill(0);
  assert.throws(() => engine.scene.updateInstancesBatch(new Uint32Array([node, node]), new Float32Array([...away, ...singular])), /singular/);
  assert.equal(engine.pick(0, 0)?.nodeId, node);
  assert.equal(engine.scene.updateInstancesBatch(new Uint32Array([node]), new Float32Array(away)), 1);
  assert.equal(engine.pick(0, 0), null);
  engine.dispose();
});
