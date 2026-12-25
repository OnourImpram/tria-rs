// R38 test-first: guard the existing two-argument texture URL loader when
// its engine is disposed before fetch or while asynchronous work is pending.
// Both actual WASM module entries, CPU-only, finite fake fetch/bitmap;
// no network, GPU, browser decode or stale native pointer invocation.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "@tria-rs/web";
import * as gpu from "@tria-rs/web/gpu";
import { TriaEngine as RawCpu } from "@tria-rs/web/wasm";
import { TriaEngine as RawGpu } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

before(() => {
  cpu.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  gpu.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
});

const url = "https://legacy-texture-owner.invalid/one-pixel.png";
const bytes = Uint8Array.of(2, 5, 7, 11, 13);
const options = { colorSpace: "linear", filter: "nearest" };
const hash = b => createHash("sha256").update(b).digest("hex");
const center = (8 * 16 + 8) * 4;
const deferred = () => {
  let resolve;
  const promise = new Promise(r => { resolve = r; });
  return { promise, resolve };
};
const settle = p => p.then(value => ({ ok: true, value }), error => ({ ok: false, error }));
const whenEntered = (gate, pending) =>
  Promise.race([gate.promise, pending.then(() => { throw Error("unexpected settlement before controlled boundary"); })]);

function replaceGlobal(name, value) {
  const d = Object.getOwnPropertyDescriptor(globalThis, name);
  Object.defineProperty(globalThis, name, { configurable: true, writable: true, value });
  return () => d ? Object.defineProperty(globalThis, name, d) : delete globalThis[name];
}
function replaceUpload(Raw, method) {
  const proto = Raw.prototype, d = Object.getOwnPropertyDescriptor(proto, "create_texture_with_filter");
  assert.equal(typeof d?.value, "function");
  Object.defineProperty(proto, "create_texture_with_filter", { ...d, value: method(d.value) });
  return () => Object.defineProperty(proto, "create_texture_with_filter", d);
}
function scene(sdk) {
  const engine = new sdk.TriaEngine(16, 16);
  try {
    engine.setClearColor([0, 0, 0, 1]);
    engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
    engine.postProcess.set({ toneMap: "linear" });
    const texture = engine.textures.create({ width: 1, height: 1, data: Uint8Array.of(255, 0, 0, 255) });
    const material = engine.materials.create({ unlit: true, baseColor: [1, 1, 1, 1], texture });
    const node = engine.scene.addPrimitive("retained unlit red", "sphere", material);
    const snapshot = () => {
      const rgba = new Uint8Array(engine.renderCpu());
      return { rgba, json: engine.exportSceneJson(), frame: engine.telemetry().frame_count,
        nodes: engine.scene.ids(), textureSize: engine.textures.size(texture), pick: engine.pickPixel(8, 8)?.nodeId };
    };
    const initial = snapshot();
    assert.deepEqual([...initial.rgba.subarray(center, center + 4)], [255, 0, 0, 255]);
    assert.deepEqual([...initial.rgba.subarray(0, 4)], [0, 0, 0, 255]);
    assert.equal(initial.rgba.length, 16 * 16 * 4);
    assert.equal(initial.pick, node);
    assert.equal(initial.frame, 1);
    return { engine, texture, material, node, snapshot, initial };
  } catch (error) { engine.dispose(); throw error; }
}
function unchanged(h) {
  const after = h.snapshot(), before = h.initial;
  assert.deepEqual(after.rgba, before.rgba, "entire surviving real owner's RGBA unchanged");
  assert.equal(after.json, before.json, "surviving real owner's canonical scene unchanged");
  assert.deepEqual(after.nodes, before.nodes);
  assert.deepEqual(after.textureSize, [1, 1]);
  assert.equal(after.pick, before.pick);
  assert.equal(after.frame, before.frame + 1);
  return after;
}

function transport() {
  const state = { fetches: [], bodyReads: 0, decodes: 0, dataReads: 0, closes: 0, events: [] };
  const fetchStarted = deferred(), decodeStarted = deferred(), fetchGate = deferred(), decodeGate = deferred();
  // A synthetic bitmap is intentionally a PixelSource plus close(), as in
  // the R33 legacy control. Reading its data getter is separately observable.
  const image = {
    width: 1, height: 1,
    get data() { state.dataReads++; state.events.push("pixels-read"); return Uint8ClampedArray.of(0, 0, 255, 255); },
    close() { state.closes++; state.events.push("bitmap-close"); assert.equal(state.closes, 1, "bitmap closed once"); },
  };
  function response(status = 200) {
    return new Response(new ReadableStream({
      pull(controller) {
        state.bodyReads++;
        state.events.push("body-read");
        controller.enqueue(bytes);
        controller.close();
      },
    }, { highWaterMark: 0 }), {
      status, statusText: status === 404 ? "Not Found" : "OK",
      headers: { "content-length": String(bytes.length) },
    });
  }
  let phase = "immediate", status = 200, decodeError;
  const restoreFetch = replaceGlobal("fetch", (...args) => {
    assert.equal(String(args[0]), url, "in-memory fixture only, no network");
    state.fetches.push({ argc: args.length, initUndefined: args[1] === undefined });
    state.events.push("fetch");
    fetchStarted.resolve();
    return phase === "during-fetch" ? fetchGate.promise : Promise.resolve(response(status));
  });
  const restoreBitmap = replaceGlobal("createImageBitmap", async (blob, opts) => {
    state.decodes++;
    state.events.push("decode-enter");
    assert.ok(blob instanceof Blob);
    assert.equal(blob.size, bytes.length);
    assert.deepEqual(new Uint8Array(await blob.arrayBuffer()), bytes);
    assert.deepEqual(opts, { premultiplyAlpha: "none", colorSpaceConversion: "none" });
    decodeStarted.resolve();
    if (decodeError) throw decodeError;
    return phase === "during-decode" ? decodeGate.promise : image;
  });
  return {
    state, fetchStarted, decodeStarted, image,
    setPhase(value) { phase = value; },
    setStatus(value) { status = value; },
    setDecodeError(value) { decodeError = value; },
    releaseFetch() { fetchGate.resolve(response()); },
    releaseBitmap() { state.events.push("bitmap-deliver"); decodeGate.resolve(image); },
    restore() { restoreBitmap(); restoreFetch(); },
  };
}

const phases = ["already-disposed", "during-fetch", "during-decode"];
const expected = {
  "already-disposed": { fetches: 0, bodyReads: 0, decodes: 0, dataReads: 0, rawAttempts: 0, closes: 0 },
  "during-fetch": { fetches: 1, bodyReads: 1, decodes: 0, dataReads: 0, rawAttempts: 0, closes: 0 },
  "during-decode": { fetches: 1, bodyReads: 1, decodes: 1, dataReads: 0, rawAttempts: 0, closes: 1 },
};
const sentinelText = "R38 stale legacy upload blocked before native glue";

for (const [entry, sdk, Raw] of [["base", cpu, RawCpu], ["asset-module", gpu, RawGpu]]) {
  test(`R38 ${entry}: live legacy texture transport and exact blue pixel`, async () => {
    const h = scene(sdk), f = transport();
    let uploads = 0;
    const restoreUpload = replaceUpload(Raw, original => function(...args) {
      uploads++;
      return Reflect.apply(original, this, args); // only this independently live owner
    });
    try {
      const id = await h.engine.textures.load(url, options);
      assert.deepEqual(h.engine.textures.size(id), [1, 1]);
      assert.equal(uploads, 1);
      assert.deepEqual(f.state.fetches, [{ argc: 1, initUndefined: true }]);
      assert.equal(f.state.bodyReads, 1);
      assert.equal(f.state.decodes, 1);
      assert.equal(f.state.dataReads, 1);
      assert.equal(f.state.closes, 1);
      h.engine.materials.update(h.material, { texture: id });
      assert.deepEqual([...h.engine.renderCpu().subarray(center, center + 4)], [0, 0, 255, 255]);
      h.engine.materials.update(h.material, { texture: h.texture });
      h.engine.textures.remove(id);
      f.setStatus(404);
      await assert.rejects(h.engine.textures.load(url), /one-pixel\.png answered 404 Not Found/);
      assert.equal(f.state.decodes, 1);
      assert.equal(uploads, 1);
      f.setStatus(200);
      const decodeError = Error("fixture live decode rejection");
      f.setDecodeError(decodeError);
      const r = await settle(h.engine.textures.load(url));
      assert.equal(r.error, decodeError, "legacy live decoder's exact error remains visible");
      assert.equal(f.state.fetches.length, 3);
      assert.ok(f.state.fetches.every(v => v.argc === 1 && v.initUndefined));
      assert.equal(f.state.decodes, 2);
      assert.equal(f.state.closes, 1);
      assert.equal(uploads, 1);
      const after = h.snapshot();
      assert.deepEqual(after.rgba, h.initial.rgba);
      assert.equal(after.json, h.initial.json);
      assert.equal(after.pick, h.initial.pick);
    } finally { restoreUpload(); f.restore(); h.engine.dispose(); }
  });

  for (const phase of phases) {
    test(`R38 ${entry}: legacy texture ${phase} rejects before stale upload`, async t => {
      const target = scene(sdk);
      t.after(() => target.engine.dispose());
      const healthy = scene(sdk);
      t.after(() => healthy.engine.dispose());
      const f = transport();
      f.setPhase(phase);
      let rawAttempts = 0, nativeForwarded = 0;
      const sentinel = Error(sentinelText);
      // No raw method body is EVER invoked during this target's pending
      // lifetime. Even on old red, the spy blocks before any stale native
      // pointer or WASM array-copy operation; only count the attempted call.
      const restoreUpload = replaceUpload(Raw, () => function(...args) {
        rawAttempts++;
        f.state.events.push("raw-upload-blocked");
        assert.equal(args.length, 7);
        throw sentinel;
      });
      let result;
      let alive = true;
      const dispose = () => {
        if (!alive) return;
        f.state.events.push("owner-dispose");
        target.engine.dispose();
        alive = false;
      };
      try {
        if (phase === "already-disposed") dispose();
        const pending = settle(target.engine.textures.load(url, options));
        if (phase === "during-fetch") {
          await whenEntered(f.fetchStarted, pending);
          assert.equal(f.state.decodes, 0, "actually paused before decoder");
          dispose();
          f.releaseFetch();
        } else if (phase === "during-decode") {
          await whenEntered(f.decodeStarted, pending);
          assert.equal(f.state.decodes, 1, "actually paused inside decoder");
          assert.equal(f.state.dataReads, 0);
          assert.equal(f.state.closes, 0);
          dispose();
          f.releaseBitmap();
        }
        result = await pending;
      } finally {
        restoreUpload();
        f.restore();
        dispose();
      }

      try {
        assert.equal(result.ok, false, "safe intercepted stale-upload sentinel or typed owner rejection");
        const after = unchanged(healthy);
        // The independent live engine can still perform a real native upload
        // after the safe spy was restored. No stale pointer is invoked.
        const extra = healthy.engine.textures.create({ width: 1, height: 1, data: Uint8Array.of(0, 255, 0, 255) });
        assert.deepEqual(healthy.engine.textures.size(extra), [1, 1]);
        healthy.engine.textures.remove(extra);
        assert.equal(healthy.engine.exportSceneJson(), healthy.initial.json);
        const counts = { fetches: f.state.fetches.length, bodyReads: f.state.bodyReads,
          decodes: f.state.decodes, dataReads: f.state.dataReads, rawAttempts, closes: f.state.closes };
        const witness = {
          entry, phase, resultOk: result.ok, errorName: result.error?.name ?? null,
          errorMessage: result.error?.message ?? null, interceptedSentinel: result.error === sentinel,
          counts, fetchArgs: f.state.fetches, events: f.state.events, nativeForwarded,
          targetInitialPixel: [...target.initial.rgba.subarray(center, center + 4)],
          healthyBefore: hash(healthy.initial.rgba), healthyAfter: hash(after.rgba),
          healthySceneBefore: hash(healthy.initial.json), healthySceneAfter: hash(after.json),
          healthyFrames: [healthy.initial.frame, after.frame], healthyPickBefore: healthy.initial.pick,
          healthyPickAfter: after.pick, liveUploadControl: true,
        };
        console.log("R38_LEGACY_TEXTURE_OWNER_WITNESS " + JSON.stringify(witness));
        assert.equal(rawAttempts, 0, "R38_LEGACY_OWNER_GUARD_REQUIRED: " + phase);
        assert.equal(result.error?.message, "TriaEngine has been disposed");
        assert.equal(result.error === sentinel, false);
        assert.deepEqual(counts, expected[phase], "reject before later work but close any acquired bitmap");
        assert.ok(f.state.fetches.every(v => v.argc === 1 && v.initUndefined), "preserve legacy no-init fetch");
        assert.equal(nativeForwarded, 0);
      } finally { healthy.engine.dispose(); }
    });
  }
}
