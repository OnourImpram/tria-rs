import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { TriaEngine, initTriaSync } from "../src/index.ts";

before(() => {
  initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
});

const small = (x) => [x, 0, 0, 0, 0, 0, 1, 0.25, 0.25, 0.25];
const places = [...small(-1), ...small(1)];
const colors = [1, 0, 0, 0, 1, 0];

function scene() {
  const engine = new TriaEngine(64, 64);
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  const geometry = engine.geometries.create({
    positions: [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0],
    indices: [0, 1, 2, 0, 2, 3],
  });
  return { engine, geometry, material: engine.materials.create({ unlit: true }) };
}

/** NDC x of a world x at depth 0, from where the engine itself draws and picks. */
function columnOf(engine, instance) {
  for (let i = 0; i < 64; i++) {
    const x = (i + 0.5) / 32 - 1;
    if (engine.pick(x, 0)?.instance === instance) return x;
  }
  assert.fail(`copy ${instance} is not in the picture`);
}

for (const Numbers of [Array, Float32Array]) {
  test(`copies from ${Numbers.name} are drawn, colored, picked and moved`, () => {
    const { engine, geometry, material } = scene();
    try {
      const transforms = Numbers.from(places);
      const node = engine.scene.addInstances("two", geometry, material, {
        transforms, colors: Numbers.from(colors),
      });
      assert.equal(engine.scene.instanceCount(node), 2);
      const [left, right] = [columnOf(engine, 0), columnOf(engine, 1)];
      assert.ok(left < -0.2 && right > 0.2, `${left} ${right}`);
      assert.equal(engine.pick(0, 0), null);
      const image = engine.renderCpu().slice();
      const at = (x) => [...image.slice((32 * 64 + Math.floor((x + 1) * 32)) * 4).slice(0, 3)];
      assert.ok(at(left + 0.05)[0] > 200 && at(left + 0.05)[1] < 30, `${at(left + 0.05)}`);
      assert.ok(at(right + 0.05)[1] > 200 && at(right + 0.05)[0] < 30, `${at(right + 0.05)}`);

      transforms[10] = 0;
      engine.scene.setInstances(node, { transforms });
      assert.equal(engine.pick(0, 0).instance, 1);
      engine.scene.setInstances(node, null);
      assert.equal(engine.scene.instanceCount(node), null);
      assert.equal("instance" in engine.pick(0, 0), false);
    } finally {
      engine.dispose();
    }
  });
}

test("matrices place like transforms", () => {
  const { engine, geometry, material } = scene();
  try {
    const matrix = (x) => [0.25, 0, 0, 0, 0, 0.25, 0, 0, 0, 0, 0.25, 0, x, 0, 0, 1];
    const node = engine.scene.addInstances("two", geometry, material, { transforms: places });
    const before = engine.renderCpu().slice();
    engine.scene.setInstances(node, { matrices: [...matrix(-1), ...matrix(1)] });
    assert.deepEqual(engine.renderCpu().slice(), before);
  } finally {
    engine.dispose();
  }
});

test("wrong copies throw, add nothing and change nothing", () => {
  const { engine, geometry, material } = scene();
  try {
    const add = (copies) => () => engine.scene.addInstances("bad", geometry, material, copies);
    assert.throws(add({}), /transforms/);
    assert.throws(add({ transforms: places, matrices: [] }), /not both/);
    assert.throws(add({ transforms: places.slice(1) }), /10 numbers/);
    assert.throws(add({ transforms: "0" }), TypeError);
    assert.throws(add({ transforms: places.map(String) }), TypeError);
    assert.throws(add({ transforms: places, colors: [1, 1, 1] }), /1 colors for 2/);
    assert.throws(add({ transforms: places, colors: [1, 1, 1, 1, 1, 2] }), /0 to 1/);
    assert.throws(add({ transforms: places, tints: colors }), /tints/);
    assert.throws(add({ transforms: places.with(12, NaN) }), /instance 1/);
    const empty = engine.renderCpu().slice();
    const node = engine.scene.addInstances("two", geometry, material, { transforms: places, colors });
    const image = engine.renderCpu().slice();
    assert.notDeepEqual(image, empty);
    for (const copies of [{ transforms: places.with(0, Infinity) }, { colors: [1] }, { colors: [1, 1, 1] }]) {
      assert.throws(() => engine.scene.setInstances(node, copies));
      assert.deepEqual(engine.renderCpu().slice(), image);
    }
    engine.scene.setInstances(node, { transforms: [] });
    assert.equal(engine.scene.instanceCount(node), 0);
    assert.deepEqual(engine.renderCpu().slice(), empty);
  } finally {
    engine.dispose();
  }
});

test("an empty list of colors is an error, and copies need places", () => {
  const { engine, geometry, material } = scene();
  try {
    const node = engine.scene.addInstances("two", geometry, material, { transforms: places, colors });
    const seen = engine.renderCpu().slice();
    assert.throws(() => engine.scene.setInstances(node, { colors: [] }), /0 colors for 2 instances/);
    assert.deepEqual(engine.renderCpu(), seen);
    engine.scene.setInstances(node, { colors: null });
    assert.notDeepEqual(engine.renderCpu(), seen);
    assert.throws(() => engine.scene.addInstances("none", geometry, material, { colors }), /need `transforms`/);
  } finally {
    engine.dispose();
  }
});
