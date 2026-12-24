// Exact authored glTF sampler distinction on CPU. The asset-capable entry
// also exposes GPU renderers, but this test does not initialize or draw on one.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "@tria-rs/web";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "@tria-rs/web/gpu";

const FIXTURE = '{"asset":{"version":"2.0"},"extensionsUsed":["KHR_materials_unlit"],"buffers":[{"byteLength":96,"uri":"data:application/octet-stream;base64,AAAAvwAAAL8AAAAAAAAAPwAAAL8AAAAAAAAAAAAAAD8AAAAAAAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/zczMPgAAgD7NzMw+AACAPs3MzD4AAIA+"}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36},{"buffer":0,"byteOffset":36,"byteLength":36},{"buffer":0,"byteOffset":72,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":3,"type":"VEC2"}],"images":[{"uri":"data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAEUlEQVR4nGP4z8AAQv8ZYAwAQ84H+VjtZqAAAAAASUVORK5CYII="}],"samplers":[{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33071},{"magFilter":9729,"minFilter":9987,"wrapS":33071,"wrapT":33071}],"textures":[{"source":0,"sampler":0},{"source":0,"sampler":1}],"materials":[{"name":"Exact nearest","pbrMetallicRoughness":{"baseColorTexture":{"index":0}},"extensions":{"KHR_materials_unlit":{}}},{"name":"Default linear","pbrMetallicRoughness":{"baseColorTexture":{"index":1}},"extensions":{"KHR_materials_unlit":{}}}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"material":1}]}],"nodes":[{"name":"Nearest","mesh":0,"translation":[-1,0,0]},{"name":"Linear","mesh":1,"translation":[1,0,0]}],"scenes":[{"nodes":[0,1]}],"scene":0}';

before(() => {
  initBase(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  initAssets(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
});

// JSON-only GLB container with the same self-contained data URI resources.
function standaloneGlb() {
  const json = Buffer.from(FIXTURE);
  const padded = Math.ceil(json.length / 4) * 4;
  const bytes = Buffer.alloc(20 + padded, 0x20);
  bytes.write("glTF", 0, "ascii");
  bytes.writeUInt32LE(2, 4);
  bytes.writeUInt32LE(bytes.length, 8);
  bytes.writeUInt32LE(padded, 12);
  bytes.write("JSON", 16, "ascii");
  json.copy(bytes, 20);
  return bytes;
}

test("R35 base CPU entry does not acquire an asset importer", () => {
  const engine = new BaseEngine(4, 4);
  try {
    assert.equal(engine.models, undefined);
    assert.equal(engine.renderCpu().length, 4 * 4 * 4);
  } finally {
    engine.dispose();
  }
});

for (const route of ["JSON", "GLB"]) {
  test(`R35 asset entry CPU pixels preserve exact nearest via ${route}`, async () => {
    const engine = new AssetEngine(64, 64);
    try {
      engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fovY: 0.9 });
      engine.setClearColor([0, 0, 0, 1]);
      engine.postProcess.set({ toneMap: "linear" });
      const model = route === "JSON"
        ? await engine.models.loadGltf(FIXTURE, uri => { throw Error("unexpected sidecar " + uri); })
        : engine.models.loadGlb(standaloneGlb());
      assert.equal(model.warnings.filter(w => w.includes("non-default sampler filter")).length, 0);
      const rgba = engine.renderCpu();
      assert.equal(rgba.length, 64 * 64 * 4);
      const pixel = (x, y) => [...rgba.subarray(4 * (y * 64 + x), 4 * (y * 64 + x + 1))];
      assert.equal(engine.pickAt(16.5, 33.5)?.nodeId, model.find("Nearest"));
      assert.notEqual(model.find("Nearest"), undefined);
      assert.equal(engine.pickAt(47.5, 33.5)?.nodeId, model.find("Linear"));
      assert.notEqual(model.find("Linear"), undefined);
      assert.deepEqual(pixel(0, 0), [0, 0, 0, 255]);
      assert.deepEqual(pixel(16, 33), [255, 0, 0, 255], "closest red texel");
      const [r, g, b, a] = pixel(47, 33);
      // CPU linear interpolation of level-zero red/blue is .7/.3; display
      // conversion should stay within two 8-bit codes of standard sRGB.
      assert.ok(Math.abs(r - 218) <= 2 && g === 0 && Math.abs(b - 149) <= 2 && a === 255,
        `linear peer should still blend, got ${[r, g, b, a]}`);
    } finally {
      engine.dispose();
    }
  });
}
