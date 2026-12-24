// The geometric pixel query and texture sampler are available in both WASM
// modules. These checks use CPU pixels even for the GPU-capable module;
// the browser backend has its own real WebGPU/WebGL2 readback gate.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

cpu.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
gpu.initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const make = (t, module) => {
  const e = new module.TriaEngine(64, 64);
  t.after(() => e.dispose());
  e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  e.setClearColor([0, 0, 0, 1]);
  return e;
};
const rgba = (pixels, x, y, width = 64) =>
  [...pixels.subarray((y * width + x) * 4, (y * width + x) * 4 + 4)];
const close = (x, y, eps = 1e-3) => assert.ok(Math.abs(x - y) <= eps, `${x} != ${y}`);
const triangle = {
  positions: [-1, -1, 0, 1, -1, 0, 0, 1, 0],
  uvs: [0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
};
const twoTexels = {
  width: 2, height: 1, data: new Uint8Array([255, 0, 0, 255, 0, 0, 255, 255]),
};
const pixelArtOptions = { filter: "nearest", wrapU: "clamp", wrapV: "mirror" };

for (const [entry, module] of [["CPU", cpu], ["GPU-capable", gpu]]) {
  test(`${entry}: pixel query samples the coverage of wide and dashed lines without a rendered frame`, (t) => {
    const e = make(t, module);
    const line = e.geometries.create({ topology: "lines", positions: [-9, 0, 0, 9, 0, 0] });
    const material = e.materials.create({
      baseColor: [1, 0, 0], unlit: true, line: { width: 8, units: "pixels" },
    });
    const id = e.scene.addMesh("line", line, material);
    const hit = e.pickPixel(32, 32);
    assert.equal(hit.nodeId, id);
    assert.equal(hit.primitive.kind, "flatTriangle");
    assert.ok(Number.isInteger(hit.primitive.index));
    assert.ok(hit.depth >= 0 && hit.depth < 1);
    assert.deepEqual(e.pickPixel(32.5, 32.9), hit);
    const projected = e.camera.toScreen(hit.position);
    close(projected.x, 32.5);
    close(projected.y, 32.5);
    close(projected.depth, hit.depth);
    assert.equal(e.pickAt(32.5, 32.5), null, "legacy continuous triangle ray unchanged");
    assert.equal(e.pickPixel(32, 15), null);
    assert.equal(e.telemetry().frame_count, 0);
    assert.throws(() => e.exportPng(), /nothing to export/);
    assert.deepEqual(rgba(e.renderCpu(), 32, 32), [255, 0, 0, 255]);

    e.materials.update(material, { line: { width: 8, dash: 0.5, gap: 0.5, dashOffset: 0.25 } });
    const frame = e.renderCpu();
    const frameCount = e.telemetry().frame_count;
    let coverage = 0;
    let gaps = 0;
    for (let x = 1; x < 63; ++x) {
      const red = rgba(frame, x, 32)[0] === 255;
      const at = e.pickPixel(x, 32);
      if (red) {
        assert.equal(at.nodeId, id, `red pixel ${x}`);
        assert.equal(at.primitive.kind, "flatTriangle");
        coverage++;
      } else {
        assert.equal(at, null, `gap at ${x}`);
        gaps++;
      }
    }
    assert.ok(coverage > 10 && gaps > 10);
    assert.equal(e.telemetry().frame_count, frameCount);
  });

  test(`${entry}: pixel picks obey sprite depth, visibility, clipping and CSS-to-physical mapping`, (t) => {
    const e = make(t, module);
    const green = e.materials.create({
      baseColor: [0, 1, 0], unlit: true, point: { size: [12, 12], units: "pixels" },
    });
    const sprite = e.scene.addPrimitive("sprite", "point", green);
    const original = e.pickPixel(34, 34);
    assert.equal(original.nodeId, sprite);
    assert.equal(original.primitive.kind, "flatTriangle");
    assert.equal(e.pickAt(34.5, 34.5), null);
    assert.deepEqual(rgba(e.renderCpu(), 34, 34), [0, 255, 0, 255]);
    // Expansion can cross the viewport from a center just outside it.
    e.scene.setPosition(sprite, 2, 0, 0);
    assert.ok(e.camera.toScreen([2, 0, 0]).x > 64);
    assert.deepEqual(rgba(e.renderCpu(), 63, 32), [0, 255, 0, 255]);
    assert.equal(e.pickPixel(63, 32).nodeId, sprite);
    e.scene.setPosition(sprite, 0, 0, 0);

    const geometry = e.geometries.create(triangle);
    const red = e.materials.create({ baseColor: [1, 0, 0], unlit: true });
    const front = e.scene.addMesh("foreground", geometry, red, { position: [0, 0, 1] });
    const nearer = e.pickPixel(34, 34);
    assert.equal(nearer.nodeId, front);
    assert.deepEqual(nearer.primitive, { kind: "triangle", index: 0 });
    assert.ok(nearer.depth < original.depth);
    assert.equal(e.pickAt(34.5, 34.5).nodeId, front);
    // The new contract is geometric, even when shading makes the front transparent.
    e.materials.update(red, { baseColor: [1, 0, 0, 0], blend: true });
    assert.equal(e.pickPixel(34, 34).nodeId, front);
    e.scene.setVisible(front, false);
    assert.equal(e.pickPixel(34, 34).nodeId, sprite);

    // A rotated off-centre sprite still resolves to its source node.
    e.materials.update(green, { point: { size: [14, 8], units: "pixels",
      rotation: 0.4, anchor: [0.2, 0.8] } });
    const pixels = e.renderCpu();
    const greenIndices = [];
    for (let y = 20; y < 45; y++) {
      for (let x = 20; x < 45; x++) {
        if (rgba(pixels, x, y)[1] === 255) greenIndices.push([x, y]);
      }
    }
    assert.ok(greenIndices.length > 20);
    const at = greenIndices[Math.floor(greenIndices.length / 2)];
    assert.equal(e.pickPixel(...at).nodeId, sprite);

    e.materials.update(green, { point: { size: [12, 12], units: "pixels" } });
    e.resize(128, 96);
    const physical = e.pickPixel(64, 48);
    const css = { clientWidth: 64, clientHeight: 48 };
    assert.equal(physical.nodeId, sprite);
    assert.deepEqual(e.pickPixel(32.25, 24.25, css), physical);
    assert.equal(e.pickPixel(64, 24, css), null, "right CSS boundary");
    assert.equal(e.pickPixel(32, 48, css), null, "bottom CSS boundary");
    assert.equal(e.pickPixel(-0.01, 24, css), null);
    assert.equal(e.pickPixel(2 ** 40, 48), null, "no wasm integer wrapping");
    assert.equal(e.pickPixel(1, 1, { clientWidth: 0, clientHeight: 48 }), null);
    assert.equal(e.pickPixel(1, 1, { clientWidth: NaN, clientHeight: 48 }), null);
    for (const x of [NaN, Infinity, "64", null]) {
      assert.throws(() => e.pickPixel(x, 48), /finite numbers/);
    }
    e.materials.update(green, { point: null });
    assert.equal(e.pickPixel(64, 48), null, "unstyled native point is excluded");
    e.materials.update(green, { point: { size: [12, 12], units: "pixels" } });
    e.scene.remove(sprite);
    assert.equal(e.pickPixel(64, 48), null);
    assert.throws(() => e.scene.getName(sprite), /nodeId/);
    e.importSceneJson('{"nodes":[]}');
    assert.equal(e.pickPixel(64, 48), null);
  });

  test(`${entry}: nearest and linear textures do not alias and filter survives byte/size updates`, (t) => {
    const e = make(t, module);
    const linear = e.textures.create(twoTexels, { wrapU: "clamp" });
    const nearest = e.textures.create(twoTexels, pixelArtOptions);
    const geometry = e.geometries.create(triangle);
    const both = [
      e.materials.create({ unlit: true, texture: linear }),
      e.materials.create({ unlit: true, texture: nearest }),
    ];
    for (const [i, material] of both.entries()) {
      e.scene.addMesh(`sample ${i}`, geometry, material,
        { position: [i ? 0.85 : -0.85, 0, 0], scale: 0.6 });
    }
    const sample = (i, pixels = e.renderCpu()) => {
      const point = e.camera.toScreen([i ? 0.85 : -0.85, 0, 0]);
      return rgba(pixels, Math.floor(point.x), Math.floor(point.y));
    };
    let pixels = e.renderCpu();
    assert.deepEqual(sample(0, pixels), [188, 0, 188, 255]);
    assert.deepEqual(sample(1, pixels), [0, 0, 255, 255]);
    const explicitLinear = e.textures.create(twoTexels, { filter: "linear", wrapU: "clamp" });
    e.materials.update(both[0], { texture: explicitLinear });
    assert.deepEqual(sample(0), [188, 0, 188, 255]);
    e.materials.update(both[0], { texture: linear });

    for (const [u, wanted] of [[0.4, [255, 0, 0, 255]], [0.6, [0, 0, 255, 255]]]) {
      e.geometries.update(geometry, { uvs: [u, 0.5, u, 0.5, u, 0.5] });
      pixels = e.renderCpu();
      assert.deepEqual(sample(1, pixels), wanted);
      assert.ok(sample(0, pixels)[0] > 100 && sample(0, pixels)[2] > 100);
    }
    e.materials.update(both[0], { texture: nearest });
    // This UV is inside the middle of three texels, away from its center.
    // Linear would blend red and green instead of sampling pure green.
    e.geometries.update(geometry, { uvs: [0.4, 0.5, 0.4, 0.5, 0.4, 0.5] });
    e.textures.update(nearest, { width: 3, height: 1,
      data: new Uint8Array([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255]) });
    assert.deepEqual(e.textures.size(nearest), [3, 1]);
    pixels = e.renderCpu();
    assert.deepEqual(sample(0, pixels), [0, 255, 0, 255]);
    assert.deepEqual(sample(1, pixels), [0, 255, 0, 255]);
    e.materials.update(both[0], { texture: linear });
    e.geometries.update(geometry, { uvs: [0.5, 0.5, 0.5, 0.5, 0.5, 0.5] });
    assert.deepEqual(sample(0), [188, 0, 188, 255], "unrelated linear resource unchanged");
    for (const filter of ["cubic", 1, null]) {
      assert.throws(() => e.textures.create(twoTexels, { filter }), /filter.*linear or nearest/);
    }
    assert.deepEqual(sample(1), [0, 255, 0, 255]);
    assert.throws(() => e.textures.remove(nearest), /still used/);
    const numericMap = e.textures.create(twoTexels, { colorSpace: "linear", filter: "nearest" });
    const mapped = e.materials.create({ normalTexture: numericMap });
    e.textures.update(numericMap, twoTexels);
    assert.equal(e.materials.get(mapped).normalTexture, numericMap);
  });

  test(`${entry}: nearest option reaches image and asynchronous loading, rejects invalid filter before fetch`, async (t) => {
    const e = make(t, module);
    const saved = { fetch: globalThis.fetch, createImageBitmap: globalThis.createImageBitmap,
      OffscreenCanvas: globalThis.OffscreenCanvas };
    t.after(() => Object.assign(globalThis, saved));
    let fetches = 0;
    let closed = 0;
    globalThis.fetch = async () => {
      fetches++;
      return new Response(new Uint8Array([1, 2, 3]));
    };
    globalThis.createImageBitmap = async () => ({
      width: 2, height: 1, close: () => closed++,
    });
    globalThis.OffscreenCanvas = class {
      getContext() {
        return { canvas: this, drawImage() {}, getImageData() {
          return { data: new Uint8ClampedArray(twoTexels.data) };
        } };
      }
    };
    await assert.rejects(e.textures.load("https://example.invalid/art.png", { filter: "unknown" }), /filter/);
    assert.equal(fetches, 0);
    const loaded = await e.textures.load("https://example.invalid/art.png", pixelArtOptions);
    assert.equal(fetches, 1);
    assert.equal(closed, 1);
    const geometry = e.geometries.create(triangle);
    const mat = e.materials.create({ unlit: true, texture: loaded });
    e.scene.addMesh("loaded", geometry, mat);
    assert.deepEqual(rgba(e.renderCpu(), 32, 32), [0, 0, 255, 255]);
    const canvas = e.textures.create({ width: 2, height: 1 }, pixelArtOptions);
    e.materials.update(mat, { texture: canvas });
    assert.deepEqual(rgba(e.renderCpu(), 32, 32), [0, 0, 255, 255]);
  });
}

test("GPU-capable: pixel query follows the current skinned and morphed ribbon pose", (t) => {
  const engine = make(t, gpu);
  const bytes = readFileSync(new URL("../../../crates/tria-assets/fixtures/ribbon.glb", import.meta.url));
  const model = engine.models.loadGlb(bytes);
  const ribbon = model.find("Ribbon");
  engine.materials.update(model.material("Vermilion silk"),
    { unlit: true, baseColor: [0, 0, 1], texture: null });
  const initial = engine.renderCpu();
  model.play(0, { loop: "once", time: 1, speed: 0 });
  const posed = engine.renderCpu();
  const blue = (pixels, x, y) => rgba(pixels, x, y).join() === "0,0,255,255";
  let at;
  for (let y = 1; y < 63 && !at; y++) {
    for (let x = 1; x < 63 && !at; x++) {
      if (!blue(initial, x, y) &&
          [-1, 0, 1].every(dy => [-1, 0, 1].every(dx => blue(posed, x + dx, y + dy)))) {
        at = [x, y];
      }
    }
  }
  assert.ok(at, "new interior pixel is visible only in the deformed pose");
  const hit = engine.pickPixel(...at);
  assert.equal(hit.nodeId, ribbon);
  assert.equal(hit.primitive.kind, "triangle");
  const frameCount = engine.telemetry().frame_count;
  model.stop();
  assert.equal(engine.pickPixel(...at), null, "updates before another render");
  assert.equal(engine.telemetry().frame_count, frameCount);
});
