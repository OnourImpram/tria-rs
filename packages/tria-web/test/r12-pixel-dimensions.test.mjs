import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const file = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(file("")); gpu.initTriaSync(file("_gpu")); });
const wrapped = 2 ** 32 + 1;
const quad = {
  positions: [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0],
  indices: [0, 1, 2, 0, 2, 3], uvs: [0, 0, 1, 0, 1, 1, 0, 1],
};
const rgba = (width, height, data) => ({ width, height, data: Uint8Array.from(data) });

for (const [kind, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  test(`${kind}: viewport construction does not truncate or wrap JavaScript dimensions`, () => {
    const invalid = [2 ** 32 + 64, -(2 ** 32 - 64), 64.5, "64", NaN, Infinity, 0, -1];
    for (const value of invalid) {
      for (const [w, h] of [[value, 48], [64, value]]) {
        assert.throws(() => {
          const unexpected = new sdk.TriaEngine(w, h);
          unexpected.dispose();
        }, /viewport/, `invalid viewport ${w}x${h}`);
      }
    }
    // Respect the existing native limit without allocating a framebuffer.
    const max = new sdk.TriaEngine(4096, 4096);
    assert.deepEqual([max.width, max.height], [4096, 4096]);
    max.dispose();
    assert.throws(() => new sdk.TriaEngine(4097, 4096), /viewport/);
  });

  test(`${kind}: malformed resize leaves viewport, camera and rendered pixels intact`, () => {
    const e = new sdk.TriaEngine(64, 48);
    try {
      e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
      const material = e.materials.create({ unlit: true, baseColor: [1, 0, 0, 1] });
      e.scene.addMesh("quad", e.geometries.create(quad), material);
      const before = e.renderCpu(), document = e.exportSceneJson();
      for (const [w, h] of [
        [63.75, 47.25], [2 ** 32 + 32, 24], [32, 2 ** 32 + 24],
        ["16", "16"], [-(2 ** 32 - 32), 24], [Infinity, 24], [24, NaN],
        [0, 10], [4097, 4096],
      ]) {
        assert.throws(() => e.resize(w, h), /viewport/);
        assert.deepEqual([e.width, e.height], [64, 48]);
        assert.equal(e.exportSceneJson(), document);
        assert.deepEqual(e.renderCpu(), before);
      }
      e.resize(60, 45);
      assert.deepEqual([e.width, e.height], [60, 45]);
      assert.equal(e.renderCpu().length, 60 * 45 * 4);
    } finally { e.dispose(); }
  });

  test(`${kind}: invalid image dimensions cannot create or replace a live texture by wrapping`, () => {
    const e = new sdk.TriaEngine(64, 48);
    try {
      // Failed creates consume no resource ID.
      assert.throws(() => e.textures.create(rgba(wrapped, 1, [0, 255, 0, 255])), /image|texture/);
      assert.throws(() => e.textures.create(rgba(1, wrapped, [0, 255, 0, 255])), /image|texture/);
      const texture = e.textures.create(rgba(2, 1, [255, 0, 0, 255, 255, 0, 0, 255]), { filter: "nearest" });
      assert.equal(texture, 0);
      e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
      const material = e.materials.create({ unlit: true, texture });
      e.scene.addMesh("quad", e.geometries.create(quad), material);
      const before = e.renderCpu();
      const invalid = [
        [wrapped, 1], [1, wrapped], [1.5, 1], [1, NaN], ["1", 1],
        [Infinity, 1], [0, 1], [-1, 1], [4097, 16384], [4294967295, 4294967295],
      ];
      for (const [w, h] of invalid) {
        assert.throws(() => e.textures.update(texture, rgba(w, h, [0, 255, 0, 255])), /image|texture/);
        assert.deepEqual(e.textures.size(texture), [2, 1]);
        assert.deepEqual(e.renderCpu(), before);
      }
      // Preserve the old byte-layout error and the valid subarray/resize path.
      assert.throws(() => e.textures.update(texture, rgba(2, 1, [0, 255, 0, 255])), /`data` has 4 bytes, expected 8/);
      const padded = new Uint8ClampedArray([0, 0, 0, 0, 0, 255, 0, 255]);
      e.textures.update(texture, { width: 1, height: 1, data: padded.subarray(4) });
      assert.deepEqual(e.textures.size(texture), [1, 1]);
      assert.notDeepEqual(e.renderCpu(), before);
    } finally { e.dispose(); }
  });
}

test("oversized browser drawable is rejected before scratch canvas allocation", () => {
  const e = new cpu.TriaEngine(32, 32);
  const prior = globalThis.OffscreenCanvas;
  let created = 0;
  try {
    globalThis.OffscreenCanvas = class {
      constructor() { created += 1; throw new Error("unexpected scratch allocation"); }
    };
    const oversized = [
      { naturalWidth: 16384, naturalHeight: 4097 },
      { naturalWidth: wrapped, naturalHeight: 1 },
      { videoWidth: 1.5, videoHeight: 2 },
    ];
    for (const image of oversized) {
      assert.throws(() => e.textures.create(image), /image|texture/);
    }
    assert.equal(created, 0);
  } finally {
    if (prior === undefined) delete globalThis.OffscreenCanvas;
    else globalThis.OffscreenCanvas = prior;
    e.dispose();
  }
});
