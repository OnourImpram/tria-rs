import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { runInNewContext } from "node:vm";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const bytes = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(bytes("")); gpu.initTriaSync(bytes("_gpu")); });
const quad = {
  positions: [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0],
  indices: [0, 1, 2, 0, 2, 3], uvs: [0, 0, 1, 0, 1, 1, 0, 1],
};
const source = (data, width = 1) => ({ width, height: 1, data });
const red = [255, 0, 0, 255];
const greenPair = [0, 255, 0, 255, 0, 255, 0, 255];
const center = (16 * 32 + 16) * 4;
const foreignSubarray = (type, values) => runInNewContext(`
  new ${type}([29, 41, 73, 255, ${values.join(",")}, 11, 17, 19, 255])
    .subarray(4, ${4 + values.length})
`);
function imageNode(e, texture) {
  e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  const material = e.materials.create({ unlit: true, texture });
  e.scene.addMesh("image", e.geometries.create(quad), material);
  return material;
}

for (const [module, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  for (const type of ["Uint8Array", "Uint8ClampedArray"]) {
    test(`${module}: ${type} from another realm creates an exact RGBA subarray`, () => {
      const e = new sdk.TriaEngine(32, 32);
      try {
        const foreign = foreignSubarray(type, red);
        assert.equal(ArrayBuffer.isView(foreign), true);
        assert.equal(foreign instanceof globalThis[type], false, "the fixture is genuinely cross-realm");
        assert.equal(foreign.byteOffset, 4);
        assert.equal(foreign.byteLength, 4);
        assert.equal(foreign.buffer.byteLength, 12);
        const reference = e.textures.create(source(Uint8Array.from(red)), { filter: "nearest" });
        const material = imageNode(e, reference);
        const redFrame = e.renderCpu();
        assert.deepEqual([...redFrame.subarray(center, center + 4)], red);

        const actual = e.textures.create(source(foreign), { filter: "nearest" });
        assert.deepEqual(e.textures.size(actual), [1, 1]);
        e.materials.update(material, { texture: actual });
        assert.deepEqual(e.renderCpu(), redFrame);
      } finally { e.dispose(); }
    });
    test(`${module}: ${type} from another realm updates an exact RGBA subarray`, () => {
      const e = new sdk.TriaEngine(32, 32);
      try {
        const actual = e.textures.create(source(Uint8Array.from(red)), { filter: "nearest" });
        const material = imageNode(e, actual);
        const redFrame = e.renderCpu();
        assert.deepEqual([...redFrame.subarray(center, center + 4)], red);
        const green = foreignSubarray(type, greenPair);
        // The internal brand, not a user-set tag, identifies a real unsigned byte view.
        Object.defineProperty(green, Symbol.toStringTag, { value: "Int8Array" });
        assert.equal(green.byteOffset, 4);
        assert.equal(green.byteLength, 8);
        assert.equal(green.buffer.byteLength, 16);
        assert.equal(e.textures.update(actual, source(green, 2)), e.textures);
        assert.deepEqual(e.textures.size(actual), [2, 1]);
        const updated = e.renderCpu();
        assert.deepEqual([...updated.subarray(center, center + 4)], greenPair.slice(0, 4));
        assert.notDeepEqual(updated, redFrame);
        const reference = e.textures.create(source(Uint8ClampedArray.from(greenPair), 2), { filter: "nearest" });
        e.materials.update(material, { texture: reference });
        assert.deepEqual(e.renderCpu(), updated, "cross-realm and local bytes render identically");
      } finally { e.dispose(); }
    });
  }

  test(`${module}: foreign malformed layout and spoofed/non-byte views do not create or change a texture`, () => {
    const e = new sdk.TriaEngine(32, 32);
    try {
      const texture = e.textures.create(source(Uint8Array.from(red)));
      imageNode(e, texture);
      const previous = e.renderCpu();
      const invalidBrands = [
        new Int8Array(4),
        new DataView(new ArrayBuffer(4)),
        runInNewContext("new Int8Array(4)"),
        runInNewContext("new Uint16Array(2)"),
        runInNewContext("new DataView(new ArrayBuffer(4))"),
        // A writable own toStringTag does not change an actual view's brand.
        runInNewContext("Object.defineProperty(new Int8Array(4), Symbol.toStringTag, { value: 'Uint8Array' })"),
        runInNewContext("Object.defineProperty(new DataView(new ArrayBuffer(4)), Symbol.toStringTag, { value: 'Uint8ClampedArray' })"),
        runInNewContext("({ [Symbol.toStringTag]: 'Uint8Array', byteLength: 4, byteOffset: 0, buffer: new ArrayBuffer(4) })"),
        Object.create(Uint8Array.prototype),
      ];
      for (const data of invalidBrands) {
        assert.throws(() => e.textures.create(source(data)), TypeError);
        assert.throws(() => e.textures.update(texture, source(data)), TypeError);
        assert.deepEqual(e.textures.size(texture), [1, 1]);
        assert.deepEqual(e.renderCpu(), previous);
      }
      for (const type of ["Uint8Array", "Uint8ClampedArray"]) {
        const data = foreignSubarray(type, greenPair);
        assert.throws(() => e.textures.create(source(data)), /has 8 bytes, expected 4/);
        assert.throws(() => e.textures.update(texture, source(data)), /has 8 bytes, expected 4/);
        assert.deepEqual(e.textures.size(texture), [1, 1]);
        assert.deepEqual(e.renderCpu(), previous);
      }
      const next = e.textures.create(source(Uint8ClampedArray.from(red)));
      assert.equal(next, texture + 1, "rejected creates consumed no texture ID");
    } finally { e.dispose(); }
  });
}
