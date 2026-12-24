import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

cpu.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
gpu.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const make = (t, module) => {
  const e = new module.TriaEngine(24, 24);
  t.after(() => e.dispose());
  return e;
};
const matrix = (x, sx = 1, sy = 1, sz = 1) =>
  new Float32Array([sx, 0, 0, 0, 0, sy, 0, 0, 0, 0, sz, 0, x, 0, 0, 1]);
const trs = (x, sx = 1, sy = 1, sz = 1) => [x, 0, 0, 0, 0, 0, 1, sx, sy, sz];
const close = (a, b, eps = 1e-5) => {
  assert.equal(a.length, b.length);
  for (let i = 0; i < a.length; i++) assert.ok(Math.abs(a[i] - b[i]) < eps, `${a} != ${b}`);
};

for (const [entry, module] of [["CPU", cpu], ["GPU-capable", gpu]]) {
  test(`${entry}: matrix batches reject malformed ids and values before wasm conversion`, (t) => {
    const e = make(t, module), scene = e.scene;
    const a = scene.addGroup("a"), b = scene.addGroup("b");
    assert.equal(a, 0, "the previous erroneous aliases targeted this live node");
    const old = [scene.getTransform(a), scene.getTransform(b)];
    const nothingMoved = () => assert.deepEqual([scene.getTransform(a), scene.getTransform(b)], old);
    const malformed = [
      [NaN], [0.9], [2 ** 32], [-1], ["0"], [Infinity], new Array(1),
      new Float32Array([0.75]), new Int32Array([0]), new Uint16Array([a]),
      { length: 1, 0: a }, new DataView(new ArrayBuffer(4)), null,
    ];
    const spoof = new Float32Array([0.75]);
    Object.defineProperty(spoof, Symbol.toStringTag, { value: "Uint32Array" });
    malformed.push(spoof);
    for (const ids of malformed) {
      assert.throws(() => scene.updateInstancesBatch(ids, matrix(8)), /ids/);
      nothingMoved();
    }
    for (const value of ["9", NaN, Infinity, 1e100, null, undefined]) {
      const stream = Array.from(matrix(8));
      stream[12] = value;
      assert.throws(() => scene.updateInstancesBatch(new Uint32Array([a]), stream), /matrices/);
      nothingMoved();
    }
    const holed = Array.from(matrix(8));
    delete holed[12];
    assert.throws(() => scene.updateInstancesBatch([a], holed), /matrices/);
    assert.throws(() => scene.updateInstancesBatch([a], new Float64Array(matrix(8))), /matrices/);
    assert.throws(() => scene.updateInstancesBatch([a, b], matrix(8)), /length/);
    assert.throws(() => scene.updateInstancesBatch(new Uint32Array([a, 9999]),
      new Float32Array([...matrix(8), ...matrix(9)])), /nodeId/);
    nothingMoved();
    // Genuine typed arrays from another realm are still accepted.
    const ids = runInNewContext(`new Uint32Array([${b}])`);
    const floats = runInNewContext(`new Float32Array(${JSON.stringify([...matrix(-3)])})`);
    assert.equal(scene.updateInstancesBatch(ids, floats), 1);
    assert.deepEqual(scene.worldPosition(b), [-3, 0, 0]);
    assert.deepEqual(scene.getTransform(a), old[0]);
    // Own accessors on genuine typed arrays do not control the wasm-copy length.
    const ownIds = new Uint32Array([b]);
    const ownFloats = matrix(-5);
    for (const input of [ownIds, ownFloats]) {
      Object.defineProperty(input, "length", {
        get() { throw new Error("batch must use the true typed array length"); },
      });
    }
    assert.equal(scene.updateInstancesBatch(ownIds, ownFloats), 1);
    assert.deepEqual(scene.worldPosition(b), [-5, 0, 0]);
    // Existing JavaScript numeric arrays remain accepted, now validated.
    assert.equal(scene.updateInstancesBatch([a], [...matrix(2)]), 1);
    assert.deepEqual(scene.worldPosition(a), [2, 0, 0]);
  });

  test(`${entry}: individual transform setters validate numeric tuples and scalars without coercion`, (t) => {
    const e = make(t, module), scene = e.scene;
    const a = scene.addGroup("a"), old = scene.getTransform(a);
    const invalid = [
      () => scene.setTransform(a, ["6", 0, 0]),
      () => scene.setTransform(a, [1, 2]),
      () => scene.setTransform(a, [1, 2, 3, 4]),
      () => scene.setTransform(a, [0, 0, 0], [0, 0, 0, "1"]),
      () => scene.setTransform(a, [0, 0, 0], [0, 0, 0, 1], [1, null, 1]),
      () => scene.setPosition(a, "6", 0, 0),
      () => scene.setRotation(a, 0, 0, 0, "1"),
      () => scene.setEuler(a, "0", 0, 0),
      () => scene.setScale(a, "2"),
    ];
    for (const call of invalid) {
      assert.throws(call, TypeError);
      assert.deepEqual(scene.getTransform(a), old);
    }
    const position = [0, 0, 0];
    let reads = 0;
    Object.defineProperty(position, "0", { get: () => reads++ ? "8" : 0 });
    assert.throws(() => scene.setTransform(a, position), TypeError);
    assert.deepEqual(scene.getTransform(a), old);
    scene.setTransform(a, [6, 0, 0], [0, 0, 0, 1], [1, 0, -1]);
    assert.deepEqual(scene.getTransform(a), { position: [6, 0, 0], rotation: [0, 0, 0, 1], scale: [1, 0, -1] });
    scene.setScale(a, 2);
    assert.deepEqual(scene.getTransform(a).scale, [2, 2, 2]);
    scene.setEuler(a, 0.1, 0.2, 0.3);
    assert.ok(scene.getTransform(a).rotation[3] < 1);
  });

  test(`${entry}: packed TRS updates preserve exact authored components and local hierarchy semantics`, (t) => {
    const e = make(t, module), scene = e.scene;
    const parent = scene.addGroup("parent");
    const geometry = e.geometries.primitive("box");
    const mat = e.materials.create();
    const child = scene.addMesh("child", geometry, mat, { parent });
    const reference = scene.addMesh("reference", geometry, mat, { parent });
    const other = scene.addGroup("other");
    const authored = [3, 0, 0, 0, 0, 0, 2, 1, 0, -2];
    const reflected = trs(7, 1, -2, 1);
    const records = new Float32Array([...trs(2), ...authored, ...reflected]);
    const ids = new Uint32Array([parent, child, other]);
    assert.equal(scene.updateTransformsBatch(ids, records), 3);
    assert.deepEqual(scene.getTransform(child),
      { position: [3, 0, 0], rotation: [0, 0, 0, 2], scale: [1, 0, -2] });
    assert.deepEqual(scene.getTransform(other).scale, [1, -2, 1]);
    scene.setTransform(reference, [3, 0, 0], [0, 0, 0, 2], [1, 0, -2]);
    assert.deepEqual(scene.getTransform(child), scene.getTransform(reference));
    close(scene.worldMatrix(child), scene.worldMatrix(reference));
    assert.deepEqual(scene.worldPosition(child), [5, 0, 0]);
    assert.deepEqual(scene.worldBounds(child), scene.worldBounds(reference));
    assert.equal(scene.worldBounds(child).size[1], 0);
    assert.throws(() => scene.updateInstancesBatch(new Uint32Array([child]), scene.worldMatrix(child)), /singular/);

    // Local edits are independent of parent/child ordering. Arrays and genuine
    // cross-realm typed arrays have the same supported semantics.
    assert.equal(scene.updateTransformsBatch([child, parent], [...trs(4, 1, 0, -2), ...trs(3)]), 2);
    assert.deepEqual(scene.worldPosition(child), [7, 0, 0]);
    const crossIds = runInNewContext(`new Uint32Array([${other}])`);
    const crossValues = runInNewContext(`new Float32Array(${JSON.stringify(trs(8, 1, -2, 1))})`);
    assert.equal(scene.updateTransformsBatch(crossIds, crossValues), 1);
    assert.deepEqual(scene.getTransform(other).scale, [1, -2, 1]);
    assert.deepEqual(scene.worldPosition(other), [8, 0, 0]);
  });

  test(`${entry}: invalid later TRS records reject the whole batch, duplicates use the last record`, (t) => {
    const e = make(t, module), scene = e.scene;
    const a = scene.addGroup("a"), b = scene.addGroup("b");
    const old = [scene.getTransform(a), scene.getTransform(b)];
    const unchanged = () => assert.deepEqual([scene.getTransform(a), scene.getTransform(b)], old);
    const invalidQuat = trs(9);
    invalidQuat[6] = 0;
    assert.throws(() => scene.updateTransformsBatch(new Uint32Array([a, b]),
      new Float32Array([...trs(2), ...invalidQuat])), /transforms\[1\].*rotation/);
    unchanged();
    for (const bad of [NaN, Infinity, -Infinity]) {
      const record = trs(9);
      record[7] = bad;
      assert.throws(() => scene.updateTransformsBatch(new Uint32Array([a, b]),
        new Float32Array([...trs(2), ...record])), /transforms\[1\].*scale/);
      unchanged();
    }
    const stringRecord = trs(9);
    stringRecord[0] = "9";
    assert.throws(() => scene.updateTransformsBatch([a, b], [...trs(2), ...stringRecord]), /transforms/);
    unchanged();
    assert.throws(() => scene.updateTransformsBatch([a, 9999], [...trs(2), ...trs(3)]), /nodeId/);
    unchanged();
    for (const ids of [[NaN], [0.5], [2 ** 32], new Float32Array([0.5])]) {
      assert.throws(() => scene.updateTransformsBatch(ids, trs(8)), /ids/);
      unchanged();
    }
    assert.throws(() => scene.updateTransformsBatch([a, b], trs(8)), /length/);
    unchanged();
    assert.equal(scene.updateTransformsBatch([], []), 0);
    assert.equal(scene.updateInstancesBatch(new Uint32Array(), new Float32Array()), 0);
    assert.equal(scene.updateTransformsBatch([a, a], [...trs(4), ...trs(5)]), 2);
    assert.deepEqual(scene.worldPosition(a), [5, 0, 0]);
    assert.equal(scene.updateInstancesBatch([a, a], [...matrix(6), ...matrix(7)]), 2);
    assert.deepEqual(scene.worldPosition(a), [7, 0, 0]);
    scene.remove(b);
    assert.throws(() => scene.updateTransformsBatch([a, b], [...trs(99), ...trs(3)]), /nodeId/);
    assert.deepEqual(scene.worldPosition(a), [7, 0, 0]);
    e.importSceneJson('{"nodes":[]}');
    assert.throws(() => scene.updateTransformsBatch([a], trs(3)), /nodeId/);
    assert.deepEqual(scene.ids(), []);
  });

  test(`${entry}: 10000-record typed TRS batch updates every node with no truncation`, (t) => {
    const e = make(t, module), scene = e.scene;
    const count = 10_000;
    const ids = new Uint32Array(count);
    const packed = new Float32Array(count * 10);
    for (let i = 0; i < count; i++) {
      ids[i] = scene.addGroup("node");
      packed.set(trs(i, 1, i % 2 ? 0 : 1, -1), i * 10);
    }
    assert.equal(scene.updateTransformsBatch(ids, packed), count);
    assert.equal(scene.ids().length, count);
    for (let i = 0; i < count; i++) {
      const t = scene.getTransform(ids[i]);
      assert.equal(t.position[0], i);
      assert.equal(t.scale[1], i % 2 ? 0 : 1);
      assert.equal(t.scale[2], -1);
    }
  });
}
