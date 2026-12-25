import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const bytes = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
const quad = {
  positions: [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0],
  indices: [0, 1, 2, 0, 2, 3], uvs: [0, 0, 1, 0, 1, 1, 0, 1],
};
let canvas, failedCall, error;
let failReset = false;
const previous = Object.getOwnPropertyDescriptor(globalThis, "OffscreenCanvas");

before(() => {
  cpu.initTriaSync(bytes(""));
  gpu.initTriaSync(bytes("_gpu"));
  // Simulate browser draw/read exceptions without allocating a giant bitmap.
  // Texture operations and pixel assertions below use the actual WASM engines.
  Object.defineProperty(globalThis, "OffscreenCanvas", {
    configurable: true,
    writable: true,
    value: class {
      constructor(width, height) { this.width = width; this.height = height; canvas = this; }
      get width() { return this.w; }
      set width(value) { this.w = value; }
      get height() { return this.h; }
      set height(value) {
        if (failReset && value === 1 && this.h > 1) throw new Error("scratch reset failed");
        this.h = value;
      }
      getContext() {
        return {
          canvas: this,
          drawImage() { if (failedCall === "draw") throw error; },
          getImageData(x, y, width, height) {
            if (failedCall === "read") throw error;
            const data = new Uint8ClampedArray(width * height * 4);
            for (let i = 0; i < data.length; i += 4) { data[i + 1] = 255; data[i + 3] = 255; }
            return { data };
          },
        };
      }
    },
  });
});
after(() => {
  if (previous) Object.defineProperty(globalThis, "OffscreenCanvas", previous);
  else delete globalThis.OffscreenCanvas;
});

for (const [module, sdk] of [["CPU", cpu], ["GPU module", gpu]]) {
  for (const [fault, name, width, height] of [
    ["read", "SecurityError", 4096, 4096],
    ["draw", "InvalidStateError", 2048, 1024],
  ]) {
    test(`${module}: texture ${fault} failure releases the scratch image and preserves live pixels`, () => {
      const e = new sdk.TriaEngine(32, 32);
      try {
        e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
        const texture = e.textures.create({ width: 1, height: 1, data: Uint8Array.of(255, 0, 0, 255) });
        const material = e.materials.create({ unlit: true, texture });
        e.scene.addMesh("image", e.geometries.create(quad), material);
        const pixels = e.renderCpu();
        const invalid = { naturalWidth: width, naturalHeight: height };
        failedCall = fault;
        error = new DOMException("cannot read this browser image", name);

        assert.throws(() => e.textures.update(texture, invalid), (thrown) => thrown === error);
        assert.deepEqual(e.textures.size(texture), [1, 1]);
        assert.deepEqual(e.renderCpu(), pixels);
        assert.deepEqual([canvas.width, canvas.height], [1, 1], "exception must release scratch dimensions");

        assert.throws(() => e.textures.create(invalid), (thrown) => thrown === error);
        assert.deepEqual([canvas.width, canvas.height], [1, 1]);
        failedCall = null;
        // Both reuse of the scratch context and actual texture update still work.
        const newTexture = e.textures.create({ naturalWidth: 2, naturalHeight: 1 });
        assert.equal(newTexture, texture + 1, "failed image read allocated no texture ID");
        assert.deepEqual(e.textures.size(newTexture), [2, 1]);
        e.textures.remove(newTexture);
        e.textures.update(texture, { naturalWidth: 2, naturalHeight: 1 });
        assert.deepEqual(e.textures.size(texture), [2, 1]);
        assert.deepEqual([canvas.width, canvas.height], [1, 1]);
        assert.notDeepEqual(e.renderCpu(), pixels);
      } finally { failedCall = null; e.dispose(); }
    });
  }
}

test("a scratch reset exception does not mask the image error and the cache is recreated", () => {
  const e = new cpu.TriaEngine(16, 16);
  try {
    const texture = e.textures.create({ width: 1, height: 1, data: Uint8Array.of(255, 0, 0, 255) });
    failedCall = "read";
    failReset = true;
    error = new DOMException("original image error", "SecurityError");
    assert.throws(
      () => e.textures.update(texture, { naturalWidth: 8, naturalHeight: 8 }),
      (thrown) => thrown === error,
    );
    assert.deepEqual(e.textures.size(texture), [1, 1]);
    const discarded = canvas;
    failedCall = null;
    failReset = false;
    e.textures.update(texture, { naturalWidth: 2, naturalHeight: 1 });
    assert.notEqual(canvas, discarded, "a scratch context that cannot reset is not reused");
    assert.deepEqual([canvas.width, canvas.height], [1, 1]);
    assert.deepEqual(e.textures.size(texture), [2, 1]);

    // With no earlier image error, a reset failure is still reported and
    // no new pixels are committed. Its unusable context is dropped as well.
    failReset = true;
    assert.throws(() => e.textures.update(texture, { naturalWidth: 8, naturalHeight: 8 }), /scratch reset failed/);
    assert.deepEqual(e.textures.size(texture), [2, 1]);
    const failedReset = canvas;
    failReset = false;
    e.textures.update(texture, { naturalWidth: 1, naturalHeight: 1 });
    assert.notEqual(canvas, failedReset);
    assert.deepEqual(e.textures.size(texture), [1, 1]);
  } finally { failedCall = null; failReset = false; e.dispose(); }
});
