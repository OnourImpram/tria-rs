// A deterministic cross-feature lifecycle soak. These are public API calls
// on the actual CPU and asset-capable WASM engines, not mocked scene state.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";
import { wasm_memory as cpuMemory } from "../wasm/tria_wasm.js";
import { wasm_memory as gpuMemory } from "../wasm/tria_wasm_gpu.js";

const file = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
const ribbon = readFileSync(new URL("../../../crates/tria-assets/fixtures/ribbon.glb", import.meta.url));
before(() => { cpu.initTriaSync(file("")); gpu.initTriaSync(file("_gpu")); });

const width = 40, height = 32, wrap = 2 ** 32;
const quad = {
  positions: [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0],
  indices: [0, 1, 2, 0, 2, 3], uvs: [0, 0, 1, 0, 1, 1, 0, 1],
};
const triangle = {
  positions: [-1, -0.5, 0, 1, -0.5, 0, 0, 0.5, 0], indices: [0, 1, 2],
  normals: [0, 0, 1, 0, 0, 1, 0, 0, 1], uvs: [0, 0, 1, 0, 0.5, 1],
  uvs1: [0, 0, 1, 0, 0.5, 1], colors: Array(12).fill(1),
  tangents: [1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1],
};
const red = new Uint8Array(64 * 64 * 4);
for (let i = 0; i < red.length; i += 4) { red[i] = 255; red[i + 3] = 255; }
const green = new Uint8ClampedArray([0, 0, 0, 0, 0, 255, 0, 255]).subarray(4);
const splat = Float32Array.of(0, 0, 0.5, 0.3, 0.3, 0.3, 0, 0, 0, 1, 0, 1, 0, 1);
const hash = (pixels) => createHash("sha256").update(pixels).digest("hex");

function session(sdk) {
  const e = new sdk.TriaEngine(width, height);
  e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  return { e, blank: e.exportSceneJson(), empty: e.renderCpu() };
}

function telemetry(e) {
  const t = e.telemetry();
  return [t.width, t.height, t.nodes, t.draws, t.triangles, t.active_particles, t.splats];
}

function retired(e, ids) {
  assert.throws(() => e.scene.getName(ids.node), /nodeId/);
  assert.throws(() => e.geometries.info(ids.geometry), /geometryId/);
  assert.throws(() => e.materials.get(ids.material), /materialId/);
  assert.throws(() => e.textures.size(ids.texture), /textureId/);
}

function addQuad(e) {
  const texture = e.textures.create({ width: 64, height: 64, data: red }, { filter: "nearest" });
  const material = e.materials.create({ unlit: true, texture });
  const geometry = e.geometries.create(quad);
  const node = e.scene.addMesh("quad", geometry, material);
  return { texture, material, geometry, node };
}

/** Returns the two stable representative images, after testing bad and good edits. */
function editQuad(e, ids, round) {
  const { node, geometry, material, texture } = ids;
  const first = e.renderCpu(), oldScene = e.exportSceneJson();
  assert.deepEqual(telemetry(e), [width, height, 1, 1, 2, 0, 0]);

  const dead = e.geometries.create(quad);
  e.geometries.remove(dead);
  assert.throws(() => e.scene.setMesh(node, dead, material), /geometryId/);
  assert.throws(() => e.geometries.update(geometry, { indices: [0, 1, 99] }), /indices/);
  assert.throws(() => e.textures.update(texture, { width: wrap + 1, height: 1, data: green }), /image|texture/);
  const bad = [wrap + width, width + 0.75, String(width)][round % 3];
  assert.throws(() => e.resize(bad, height), /viewport/);
  assert.throws(() => e.materials.remove(material), /still used/);
  assert.throws(() => e.textures.remove(texture), /still used/);
  assert.throws(() => e.importSceneJson("{invalid"));
  assert.equal(e.exportSceneJson(), oldScene);
  assert.deepEqual(e.scene.getGeometries(node), [geometry]);
  assert.deepEqual(e.scene.getMaterials(node), [material]);
  assert.deepEqual(e.textures.size(texture), [64, 64]);
  assert.deepEqual(e.renderCpu(), first);
  assert.deepEqual(telemetry(e), [width, height, 1, 1, 2, 0, 0]);

  e.textures.update(texture, { width: 1, height: 1, data: green });
  e.resize(width + 8, height + 4);
  assert.equal(e.renderCpu().length, (width + 8) * (height + 4) * 4);
  e.resize(width, height);
  e.scene.setPosition(node, 0.25, 0.1, 0);
  e.scene.setPosition(node, 0, 0, 0);
  const second = e.renderCpu();
  assert.deepEqual(telemetry(e), [width, height, 1, 1, 2, 0, 0]);
  assert.notDeepEqual(second, first);
  return [hash(first), hash(second)];
}

function addEffects(e) {
  assert.equal(e.particles.addPreset("fountain", [0, 0, 0], 180n), 0);
  const active = e.particles.stepBatch(0.1);
  assert.ok(active > 0);
  assert.equal(e.splats.loadPacked(splat), 1);
  assert.equal(e.splats.project(), 1);
  const t = e.telemetry();
  assert.deepEqual([t.active_particles, t.splats], [active, 1]);
  return active;
}

function resetEffects(e) {
  const t = e.telemetry();
  assert.deepEqual([t.active_particles, t.splats], [0, 0], "import retired runtime effects");
  assert.equal(e.particles.stepBatch(0.25), 0);
  assert.equal(e.splats.project(), 0);
}

function resetQuad(e, blank, empty, ids, explicit) {
  if (explicit) {
    e.scene.remove(ids.node);
    e.geometries.remove(ids.geometry);
    e.materials.remove(ids.material);
    e.textures.remove(ids.texture);
    retired(e, ids);
  }
  assert.equal(e.importSceneJson(blank), 0);
  retired(e, ids);
  assert.deepEqual(e.renderCpu(), empty);
  assert.deepEqual(telemetry(e), [width, height, 0, 0, 0, 0, 0]);
}

// Multiple lifetimes, plus repeated canonical imports within each lifetime.
for (const [kind, sdk, memory] of [["CPU", cpu, cpuMemory], ["GPU module", gpu, gpuMemory]]) {
  test(`${kind}: deterministic mixed resource, import and disposal soak`, (t) => {
    let expected;
    const highWater = [];
    for (let lifetime = 0; lifetime < 3; lifetime += 1) {
      const { e, blank, empty } = session(sdk);
      const oldScene = e.scene;
      try {
        let previous;
        for (let round = 0; round < 5; round += 1) {
          const ids = addQuad(e);
          if (previous) retired(e, previous);
          const pair = editQuad(e, ids, lifetime + round);
          if (expected) assert.deepEqual(pair, expected, "identical pixels across lifetimes and imports");
          else expected = pair;
          resetQuad(e, blank, empty, ids, round % 2 === 0);
          previous = ids;
        }
      } finally { e.dispose(); e.dispose(); }
      assert.throws(() => oldScene.ids());
      highWater.push(memory().buffer.byteLength);
    }
    t.diagnostic(`15 reset cycles; red/green SHA256 ${expected.join(" / ")}; WASM bytes after each disposal ${highWater.join(",")}`);
  });
}

function exerciseModels(e, round) {
  const a = e.models.loadGlb(ribbon), b = e.models.loadGlb(ribbon, { position: [3, 0, 0] });
  const an = a.find("Ribbon"), bn = b.find("Ribbon"), lift = a.find("Lift");
  const [ag] = e.scene.getGeometries(an), [bg] = e.scene.getGeometries(bn);
  const am = a.material("Vermilion silk"), bm = b.material("Vermilion silk");
  a.play(0, { loop: "once", time: 1, speed: 0 });
  const before = e.scene.worldBounds(an), first = e.renderCpu();
  assert.deepEqual(before.max, [1, 1.5, 1]);
  e.geometries.update(ag, { colors: new Float32Array(24).fill(1) });
  assert.deepEqual(e.scene.worldBounds(an), before);
  assert.deepEqual(e.renderCpu(), first);
  assert.throws(() => e.geometries.update(ag, triangle), /skin or morph/);
  assert.throws(() => e.resize(round % 2 === 0 ? wrap + width : width + 0.5, height), /viewport/);
  const dead = e.materials.create();
  e.materials.remove(dead);
  assert.throws(() => e.scene.setMesh(an, bg, dead), /materialId/);
  assert.deepEqual(e.scene.worldBounds(an), before);
  assert.deepEqual(e.renderCpu(), first);

  e.scene.setMesh(an, bg, bm);
  const replacement = e.scene.worldBounds(an);
  assert.deepEqual(replacement.max, [1, 0.5, 0]);
  a.time = 0.25;
  assert.equal(e.scene.getTransform(lift).position[1], 0.25);
  b.play(0, { loop: "once", time: 1, speed: 0 });
  assert.deepEqual(e.scene.worldBounds(an), replacement);
  assert.deepEqual(e.scene.worldBounds(bn).max, [4, 1.5, 1]);
  e.materials.remove(am);
  assert.equal(a.material("Vermilion silk"), undefined);
  assert.equal(b.material("Vermilion silk"), bm);
  // Retiring the owner must not free resources still displayed by A.
  b.remove();
  assert.equal(e.geometries.info(bg).vertices, 6);
  assert.doesNotThrow(() => e.materials.get(bm));
  assert.deepEqual(e.scene.worldBounds(an), replacement);
  const second = e.renderCpu();
  return { a, an, ag, bg, bm, images: [hash(first), hash(second)] };
}

test("asset GPU module: repeated cross-model mesh replacement and shared-resource retirement", (t) => {
  const { e, blank, empty } = session(gpu);
  const highWater = [];
  let expected;
  try {
    for (let round = 0; round < 10; round += 1) {
      const { a, ag, bg, bm, images } = exerciseModels(e, round);
      if (expected) assert.deepEqual(images, expected);
      else expected = images;
      a.remove();
      assert.throws(() => e.geometries.info(ag), /geometryId/);
      // The former B resources are now unused; the caller can retire them.
      e.geometries.remove(bg);
      e.materials.remove(bm);
      e.importSceneJson(blank);
      assert.deepEqual(e.renderCpu(), empty);
      assert.deepEqual(telemetry(e), [width, height, 0, 0, 0, 0, 0]);
      highWater.push(gpuMemory().buffer.byteLength);
    }
  } finally { e.dispose(); }
  t.diagnostic(`10 two-model lifetimes; original/replacement SHA256 ${expected.join(" / ")}; max WASM bytes ${Math.max(...highWater)}`);
});

test("CPU: mixed resource and effect cycles survive failed imports and scene replacement", (t) => {
  const { e, blank, empty } = session(cpu);
  let expected;
  try {
    for (let round = 0; round < 6; round += 1) {
      const ids = addQuad(e), pair = editQuad(e, ids, round);
      if (expected) assert.deepEqual(pair, expected);
      else expected = pair;
      const active = addEffects(e), composed = e.renderCpu();
      assert.throws(() => e.importSceneJson("{invalid"));
      assert.deepEqual(e.renderCpu(), composed);
      assert.deepEqual([e.telemetry().active_particles, e.telemetry().splats], [active, 1]);
      assert.equal(e.importSceneJson(blank), 0);
      resetEffects(e);
      retired(e, ids);
      assert.deepEqual(e.renderCpu(), empty);
      assert.deepEqual(telemetry(e), [width, height, 0, 0, 0, 0, 0]);
    }
  } finally { e.dispose(); }
  t.diagnostic("6 imports with live geometry, material, texture, particles and splats");
});

test("asset GPU module: all three R10–R12 lifecycle contracts across six live scene replacements", (t) => {
  const { e, blank, empty } = session(gpu);
  let expected;
  try {
    for (let round = 0; round < 6; round += 1) {
      const { a, an, ag, bg, bm, images } = exerciseModels(e, round);
      if (expected) assert.deepEqual(images, expected);
      else expected = images;
      const extra = addQuad(e);
      const active = addEffects(e), composed = e.renderCpu();
      assert.throws(() => e.textures.update(extra.texture, { width: wrap + 1, height: 1, data: green }), /image|texture/);
      assert.throws(() => e.importSceneJson("{invalid"));
      assert.deepEqual(e.renderCpu(), composed);
      assert.deepEqual([e.telemetry().active_particles, e.telemetry().splats], [active, 1]);
      assert.equal(e.importSceneJson(blank), 0);
      resetEffects(e);
      retired(e, extra);
      assert.throws(() => a.find("Ribbon"), /nodeId/);
      assert.throws(() => e.scene.getName(an), /nodeId/);
      assert.throws(() => e.geometries.info(ag), /geometryId/);
      assert.throws(() => e.geometries.info(bg), /geometryId/);
      assert.throws(() => e.materials.get(bm), /materialId/);
      assert.deepEqual(e.renderCpu(), empty);
      assert.deepEqual(telemetry(e), [width, height, 0, 0, 0, 0, 0]);
    }
  } finally { e.dispose(); }
  t.diagnostic("6 live asset scenes replaced with no retained effects, resources or old pixels");
});
