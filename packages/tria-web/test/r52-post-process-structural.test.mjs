// R52: public PostProcessOptions structural settings must be equivalent to
// literal settings, with the existing all-or-none native validation. Genuine
// CPU/WASM both entries; stale-owner attempts are safely intercepted.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const marker = row => console.log("R52_POST_PROCESS " + JSON.stringify(row));
const baselineOptions = { toneMap: "linear", exposure: 1, vignette: 0, bloomEnabled: false };
const desired = { toneMap: "neutral", exposure: 2, vignette: .35 };
const sentinel = "R52_TEST_INTERCEPT_STALE_POST_PROCESS";
const disposedMessage = "TriaEngine has been disposed";

function fixture(t, Engine) {
  const e = new Engine(65, 65);
  t.after(() => e.dispose());
  e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0], fovY: .9 });
  e.setClearColor([0, 0, 0, 1]);
  e.postProcess.set(baselineOptions);
  const material = e.materials.create({ unlit: true, baseColor: [.18, .32, .47, 1] });
  const geometry = e.geometries.create({ positions: [-.7,-.6,0, .7,-.6,0, 0,.7,0] });
  const node = e.scene.addMesh("effect witness", geometry, material);
  const snapshot = () => {
    const rgba = Buffer.from(e.renderCpu());
    const center = [...rgba.subarray((32*65+32)*4, (32*65+33)*4)];
    assert.equal(center[3], 255);
    assert.ok(center.slice(0, 3).every(n => n > 0));
    assert.equal(e.pickPixel(32, 32)?.nodeId, node);
    assert.equal(e.pickPixel(0, 0), null);
    assert.deepEqual(e.scene.getMaterials(node), [material]);
    return { rgba, rgbaSha256: sha(rgba), center, post: e.postProcess.get(), scene: e.exportSceneJson(), nodes: e.scene.ids() };
  };
  const before = snapshot();
  return { e, before, snapshot, unchanged() { assert.deepEqual(snapshot(), before); } };
}
const summarize = value => ({
  rgba: value.rgbaSha256, center: value.center, scene: sha(value.scene),
  toneMap: value.post.toneMap, exposure: value.post.exposure,
  vignette: value.post.vignette, bloomEnabled: value.post.bloomEnabled,
});
function literalReference(t, Engine) {
  const f = fixture(t, Engine);
  assert.equal(f.e.postProcess.set(desired), f.e.postProcess);
  const after = f.snapshot();
  assert.equal(after.post.toneMap, desired.toneMap);
  assert.equal(after.post.exposure, desired.exposure);
  assert.ok(Math.abs(after.post.vignette - desired.vignette) < 1e-6);
  assert.equal(after.post.bloomEnabled, false);
  assert.notEqual(after.rgbaSha256, f.before.rgbaSha256);
  assert.notDeepEqual(after.center, f.before.center);
  return { ...f, after };
}
function errorOf(work) {
  try { work(); return { rejected: false }; }
  catch (error) { return { rejected: true, name: error?.name, message: String(error?.message ?? error) }; }
}
for (const [entry, Engine, Raw] of [["CPU", Base, BaseRaw], ["GPU-capable CPU", Asset, AssetRaw]]) {
  test(entry + ": R52 literal, omission and unknown-own controls", t => {
    const f = literalReference(t, Engine);
    let omittedReads = 0, unknownReads = 0;
    assert.equal(f.e.postProcess.set({ get exposure() { omittedReads++; return undefined; } }), f.e.postProcess);
    assert.equal(omittedReads, 1);
    assert.deepEqual(f.snapshot(), f.after);
    const unknown = { get exposure() { unknownReads++; return 3; }, exposureTypo: 2 };
    const error = errorOf(() => f.e.postProcess.set(unknown));
    assert.equal(error.rejected, true);
    assert.match(error.message, /unknown post process option .*exposureTypo/);
    assert.equal(unknownReads, 0, "unknown own name must reject before evaluating values");
    assert.deepEqual(f.snapshot(), f.after);
    marker({ entry, kind: "literal", before: summarize(f.before), after: summarize(f.after),
      omittedReads, unknownReads, unknownRejected: true });
  });

  test(entry + ": R52 inherited typed effect accessors equal literal native output", t => {
    const f = fixture(t, Engine), ref = literalReference(t, Engine), reads = [];
    assert.deepEqual(f.before, ref.before);
    class Effects {
      constructor() { this.vignette = desired.vignette; }
      get toneMap() { reads.push("toneMap"); return desired.toneMap; }
      get exposure() { reads.push("exposure"); return desired.exposure; }
      get bloomEnabled() { reads.push("bloomEnabled"); return undefined; }
    }
    assert.deepEqual(Object.keys(new Effects()), ["vignette"]);
    assert.equal(f.e.postProcess.set(new Effects()), f.e.postProcess);
    const actual = f.snapshot();
    marker({ entry, kind: "class", before: summarize(f.before), expected: summarize(ref.after),
      actual: summarize(actual), reads, sameNative: actual.rgba.equals(ref.after.rgba) && actual.scene === ref.after.scene });
    assert.deepEqual([...reads].sort(), ["bloomEnabled", "exposure", "toneMap"],
      "declared structural effect getters must be read exactly once");
    assert.deepEqual(actual, ref.after, "structural effects must equal the independent literal native result");
  });

  test(entry + ": R52 nonenumerable own effect accessors equal literal native output", t => {
    const f = fixture(t, Engine), ref = literalReference(t, Engine), reads = [];
    assert.deepEqual(f.before, ref.before);
    const options = {};
    for (const name of ["toneMap", "exposure", "vignette"]) {
      Object.defineProperty(options, name, { get() { reads.push(name); return desired[name]; } });
    }
    assert.deepEqual(Object.keys(options), []);
    assert.equal(f.e.postProcess.set(options), f.e.postProcess);
    const actual = f.snapshot();
    marker({ entry, kind: "hidden", before: summarize(f.before), expected: summarize(ref.after),
      actual: summarize(actual), reads, sameNative: actual.rgba.equals(ref.after.rgba) && actual.scene === ref.after.scene });
    assert.deepEqual([...reads].sort(), ["exposure", "toneMap", "vignette"],
      "nonenumerable declared effect getters must be read exactly once");
    assert.deepEqual(actual, ref.after, "nonenumerable effects must equal the independent literal native result");
  });

  test(entry + ": R52 malformed structural numeric effect rejects without partial native change", t => {
    const f = fixture(t, Engine), ref = fixture(t, Engine);
    assert.deepEqual(f.before, ref.before);
    const literal = errorOf(() => ref.e.postProcess.set({ toneMap: "neutral", exposure: NaN }));
    assert.equal(literal.rejected, true);
    assert.match(literal.message, /exposure/i);
    ref.unchanged();
    let reads = 0;
    class Invalid {
      constructor() { this.toneMap = "neutral"; }
      get exposure() { reads++; return NaN; }
    }
    const result = errorOf(() => f.e.postProcess.set(new Invalid()));
    const actual = f.snapshot();
    marker({ entry, kind: "invalid", prior: summarize(f.before), actual: summarize(actual),
      literal, result, reads, sameNative: actual.rgba.equals(f.before.rgba) && actual.scene === f.before.scene });
    assert.equal(result.rejected, true, "invalid typed structural exposure must reject instead of applying another field");
    assert.match(result.message, /exposure/i);
    assert.equal(reads, 1);
    f.unchanged();
  });

  test(entry + ": R52 post-process owner remains live through user option reads", t => {
    const dead = fixture(t, Engine), healthy = fixture(t, Engine), ref = literalReference(t, Engine);
    assert.deepEqual(healthy.before, ref.before);
    const original = Raw.prototype.set_post_process;
    assert.equal(typeof original, "function");
    let rawOwner, capture = true, ownerDisposed = false, staleAttempts = 0, healthyCalls = 0;
    t.mock.method(Raw.prototype, "set_post_process", function (...args) {
      if (capture) rawOwner = this;
      if (this === rawOwner && ownerDisposed) {
        staleAttempts++;
        throw Error(sentinel); // never invoke a freed native pointer
      }
      if (this !== rawOwner) healthyCalls++;
      return Reflect.apply(original, this, args);
    });
    dead.e.postProcess.set({ exposure: 1 });
    capture = false;
    assert.ok(rawOwner instanceof Raw);
    let reentrantReads = 0, earlyReads = 0;
    const reentrant = errorOf(() => dead.e.postProcess.set({ get exposure() {
      reentrantReads++; dead.e.dispose(); ownerDisposed = true; return 2;
    } }));
    const reentrantAttempts = staleAttempts;
    assert.equal(ownerDisposed, true);
    const early = errorOf(() => dead.e.postProcess.set({ get exposure() { earlyReads++; return 2; } }));
    const earlyAttempts = staleAttempts - reentrantAttempts;
    assert.equal(healthy.e.postProcess.set(desired), healthy.e.postProcess);
    const actual = healthy.snapshot();
    assert.deepEqual(actual, ref.after);
    assert.equal(healthyCalls, 1);
    marker({ entry, kind: "owner", reentrant, reentrantReads, reentrantAttempts, early, earlyReads, earlyAttempts,
      healthy: summarize(actual), expected: summarize(ref.after), healthyCalls });
    assert.deepEqual([reentrant.rejected, reentrant.message, reentrantReads, reentrantAttempts],
      [true, disposedMessage, 1, 0], "reentrant option disposal must reject before native post-process entry");
    assert.deepEqual([early.rejected, early.message, earlyReads, earlyAttempts],
      [true, disposedMessage, 0, 0], "disposed owner must reject before option reads or native entry");
  });
}
