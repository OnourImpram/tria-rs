// R37 test-first: exact JS->u32 shadow configuration boundary. CPU only in
// both public module entries; no GPU adapter, network, or user asset.
// Draft: no execution or source/remote commit until authorized.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync as initBase, TriaEngine as BaseEngine } from "@tria-rs/web";
import { initTriaSync as initAssets, TriaEngine as AssetEngine } from "@tria-rs/web/gpu";
import { TriaEngine as BaseRaw } from "@tria-rs/web/wasm";
import { TriaEngine as AssetRaw } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

before(() => {
  initBase(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  initAssets(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
});

const W = 32, H = 24;
const initial = {
  cascades: 3, resolution: 48, maxDistance: 20, lambda: 0.5,
  depthBias: 0.0009765625, normalBias: 0.03125,
};
const other = {
  cascades: 2, resolution: 64, maxDistance: 32, lambda: 0.25,
  depthBias: 0.001953125, normalBias: 0.0625,
};
const state = (engine) => JSON.parse(engine.exportSceneJson());
const withoutCsm = (json) => {
  const { csm, ...scene } = JSON.parse(json);
  return scene;
};
const hash = (value) => createHash("sha256").update(value).digest("hex");
function expectCsm(engine, cascades, resolution, maxDistance) {
  const csm = state(engine).csm;
  assert.deepEqual([csm.cascade_count, csm.resolution, csm.max_distance],
    [cascades, resolution, maxDistance]);
  return csm;
}

function make(Engine) {
  const engine = new Engine(W, H);
  try {
    engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0], fovY: Math.PI / 3 });
    engine.setClearColor([0, 0, 0, 1]);
    engine.postProcess.set({ toneMap: "linear" });
    const mesh = engine.geometries.create({ positions: [-1, -1, 0, 1, -1, 0, 0, 1, 0] });
    const red = engine.materials.create({ baseColor: [1, 0, 0, 1], shadingModel: "unlit" });
    const node = engine.scene.addMesh("red control", mesh, red);
    assert.equal(engine.lights.setSunShadow(initial), engine.lights);
    expectCsm(engine, 3, 48, 20);
    const pixels = new Uint8Array(engine.renderCpu());
    assert.equal(pixels.byteLength, W * H * 4);
    const i = 4 * (12 * W + 16);
    assert.deepEqual([...pixels.subarray(i, i + 4)], [255, 0, 0, 255]);
    assert.deepEqual([...pixels.subarray(0, 4)], [0, 0, 0, 255]);
    assert.equal(engine.pickPixel(16, 12)?.nodeId, node);
    assert.equal(engine.telemetry().frame_count, 1);
    return { engine, node, pixels };
  } catch (error) {
    engine.dispose();
    throw error;
  }
}

// A forwarding observation on the live raw object's method (no stale pointer,
// no fake native result). This records whether validation entered generated
// glue before its unsigned conversion. Always restore the original descriptor.
function observe(Raw, invoke) {
  const proto = Raw.prototype;
  const descriptor = Object.getOwnPropertyDescriptor(proto, "set_csm");
  assert.equal(typeof descriptor?.value, "function");
  const calls = [];
  Object.defineProperty(proto, "set_csm", {
    ...descriptor,
    value(...args) {
      calls.push(args);
      return descriptor.value.apply(this, args);
    },
  });
  try {
    try {
      return { returned: invoke(), error: null, calls };
    } catch (error) {
      return { returned: undefined, error, calls };
    }
  } finally {
    Object.defineProperty(proto, "set_csm", descriptor);
  }
}

// All hypothetical old converted values are small, and no renderer is
// initialized. If a future implementation accepts an unexpected large
// setting, fail before drawing it. The raw spy still invokes native on the
// live owner, so a returned success is an actual read-back of native state.
const cases = [
  {
    name: "fractional cascades above four", field: "cascade_count",
    run: (lights) => lights.setSunShadow({ ...other, cascades: 4.75 }),
    alias: (lights) => lights.setSunShadow({ ...other, cascades: 4 }),
    from: [4.75, 64], to: [4, 64, 32],
  },
  {
    name: "fractional texel resolution", field: "resolution",
    run: (lights) => lights.setSunShadow({ ...other, resolution: 32.75 }),
    alias: (lights) => lights.setSunShadow({ ...other, resolution: 32 }),
    from: [2, 32.75], to: [2, 32, 32],
  },
  {
    name: "wrapped cascade count via short form", field: "cascade_count",
    run: (lights) => lights.enableCsm(2 ** 32 + 2, 64, 32),
    alias: (lights) => lights.enableCsm(2, 64, 32),
    from: [2 ** 32 + 2, 64], to: [2, 64, 32],
  },
  {
    name: "wrapped texel resolution", field: "resolution",
    run: (lights) => lights.setSunShadow({ ...other, resolution: 2 ** 32 + 64 }),
    alias: (lights) => lights.setSunShadow(other),
    from: [2, 2 ** 32 + 64], to: [2, 64, 32],
  },
];

for (const [entry, Engine, Raw] of [
  ["base", BaseEngine, BaseRaw],
  ["asset-module", AssetEngine, AssetRaw],
]) {
  test(`R37 ${entry}: valid sun shadow controls and native integral range errors`, () => {
    const { engine, pixels, node } = make(Engine);
    try {
      const lights = engine.lights;
      for (const [settings, field] of [
        [{ ...other, cascades: 0 }, "cascade_count"],
        [{ ...other, cascades: 9 }, "cascade_count"],
        [{ ...other, resolution: 15 }, "resolution"],
        [{ ...other, resolution: 65537 }, "resolution"],
      ]) {
        const beforeJson = engine.exportSceneJson();
        const beforeTelemetry = engine.telemetry();
        const result = observe(Raw, () => lights.setSunShadow(settings));
        assert.equal(result.calls.length, 1, "integral u32 domain errors still reach native");
        assert.ok(result.error instanceof Error && result.error.message.includes("csm." + field),
          `native ${field} diagnostic: ${result.error}`);
        assert.equal(engine.exportSceneJson(), beforeJson);
        assert.deepEqual(engine.telemetry(), beforeTelemetry);
      }
      assert.equal(lights.setSunShadow({ ...other, cascades: 1, resolution: 16 }), lights);
      expectCsm(engine, 1, 16, 32);
      assert.equal(lights.setSunShadow({ ...other, cascades: 4 }), lights);
      expectCsm(engine, 4, 64, 32);
      assert.equal(lights.enableCsm(2, 64, 32), lights);
      expectCsm(engine, 2, 64, 32);
      // Default 1024 is checked only as data; never render with a large map in this test.
      assert.equal(lights.setSunShadow(true), lights);
      expectCsm(engine, 4, 1024, 120);
      assert.equal(lights.enableCsm(), lights);
      expectCsm(engine, 4, 1024, 120);
      assert.equal(lights.setSunShadow(false), lights);
      assert.equal(state(engine).csm, null);
      lights.setSunShadow(initial);
      assert.deepEqual(engine.renderCpu(), pixels);
      assert.equal(engine.pickPixel(16, 12)?.nodeId, node);
      assert.equal(engine.telemetry().frame_count, 2);
    } finally { engine.dispose(); }
  });

  for (const row of cases) {
    test(`R37 ${entry}: ${row.name} rejects before u32 conversion`, () => {
      const { engine, node, pixels } = make(Engine);
      let aliasEngine;
      try {
        aliasEngine = make(Engine).engine;
        const beforeJson = engine.exportSceneJson();
        const beforeTelemetry = engine.telemetry();
        const beforePick = engine.pickPixel(16, 12);
        assert.equal(aliasEngine.exportSceneJson(), beforeJson, "independent same-scene owner");
        assert.equal(row.alias(aliasEngine.lights), aliasEngine.lights);
        const aliasJson = aliasEngine.exportSceneJson();
        const aliasCsm = expectCsm(aliasEngine, ...row.to);
        assert.notEqual(aliasJson, beforeJson, "native valid alias control changes CSM state");
        assert.deepEqual(withoutCsm(aliasJson), withoutCsm(beforeJson), "only actual CSM settings changed");

        const result = observe(Raw, () => row.run(engine.lights));
        const afterJson = engine.exportSceneJson();
        const afterCsm = JSON.parse(afterJson).csm;
        assert.deepEqual(engine.telemetry(), beforeTelemetry, "query/configuration does not draw");
        assert.deepEqual(withoutCsm(afterJson), withoutCsm(beforeJson), "no unrelated scene changes");
        assert.deepEqual(engine.pickPixel(16, 12), beforePick, "original scene hit unchanged");
        assert.equal(engine.pickPixel(16, 12)?.nodeId, node);
        // Safe bound before the explicit CPU render, irrespective of outcome.
        assert.ok(afterCsm && afterCsm.cascade_count >= 1 && afterCsm.cascade_count <= 4 &&
          afterCsm.resolution >= 16 && afterCsm.resolution <= 64, "bounded actual CSM configuration");
        const afterPixels = engine.renderCpu();
        assert.deepEqual(afterPixels, pixels, "unchanged full unlit reference RGBA");
        assert.equal(engine.telemetry().frame_count, beforeTelemetry.frame_count + 1);
        const witness = {
          entry, name: row.name, field: row.field, provided: row.from, expectedAlias: row.to,
          frameBefore: beforeTelemetry.frame_count, frameAfter: engine.telemetry().frame_count,
          sceneBefore: hash(beforeJson), sceneAfter: hash(afterJson), sceneAlias: hash(aliasJson),
          rgbaBefore: hash(pixels), rgbaAfter: hash(afterPixels),
          originalPick: beforePick.nodeId, actualPick: node,
          beforeCsm: JSON.parse(beforeJson).csm, afterCsm, aliasCsm,
          rejected: result.error !== null, errorName: result.error?.name ?? null,
          errorMessage: result.error?.message ?? null,
          returnedLights: result.returned === engine.lights,
          rawCalls: result.calls.length, rawFirstPair: result.calls[0]?.slice(0, 2) ?? null,
          sceneUnchanged: afterJson === beforeJson, exactAliasState: afterJson === aliasJson,
        };
        console.log("R37_CSM_INTEGER_WITNESS " + JSON.stringify(witness));
        // A valid old baseline red is precisely returnedLights=true, rejected=false,
        // rawCalls=1/rawFirstPair=provided, exactAliasState=true, unchanged RGBA.
        // Unrelated native/fixture failure is not an accepted target red.
        assert.equal(witness.rejected, true, "R37_CSM_REJECTION_REQUIRED: " + row.name);
        assert.ok(result.error instanceof Error && /integer|whole number/i.test(result.error.message) &&
          (result.error.message.includes("csm." + row.field) ||
          result.error.message.includes(row.field === "cascade_count" ? "cascades" : "resolution")),
          "named integer-validation diagnostic");
        assert.equal(witness.rawCalls, 0, "validation precedes generated unsigned conversion");
        assert.equal(witness.sceneUnchanged, true, "failed configuration is atomic");
        assert.equal(witness.returnedLights, false);
        assert.equal(witness.exactAliasState, false);
      } finally {
        aliasEngine?.dispose();
        engine.dispose();
      }
    });
  }
}
