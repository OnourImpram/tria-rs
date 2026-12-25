// R33 test-first OPT-IN standalone texture URL transport contract.
// UNEXECUTED. The existing two-argument API has no cancellation/bound contract;
// expected red for the new third argument is a feature gap, not a vulnerability.
// Real finite Fetch/Response streams and live WASM engines, synthetic bitmaps;
// no external network, actual image decoder, browser or GPU device.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "@tria-rs/web";
import * as gpu from "@tria-rs/web/gpu";
import { TriaEngine as RawCpu } from "@tria-rs/web/wasm/tria_wasm.js";
import { TriaEngine as RawGpu } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

before(() => {
  cpu.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))));
  gpu.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
});

const url = "https://texture-transport.invalid/pixel.png";
const turn = () => new Promise(resolve => setImmediate(resolve));
const settle = work => work.then(id => ({ ok: true, id }), error => ({ ok: false, error }));
const budget = /source.*byte|byte.*limit|budget|size.*limit/i;

function restoreGlobal(t, name, value) {
  const previous = Object.getOwnPropertyDescriptor(globalThis, name);
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
  t.after(() => previous ? Object.defineProperty(globalThis, name, previous) : delete globalThis[name]);
}
function setup(t, sdk, Raw) {
  const engine = new sdk.TriaEngine(16, 16);
  t.after(() => engine.dispose());
  engine.setClearColor([0, 0, 0, 1]);
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  const prior = engine.textures.create({ width: 1, height: 1, data: Uint8Array.of(255, 0, 0, 255) });
  const material = engine.materials.create({ unlit: true, baseColor: [1, 1, 1, 1], texture: prior });
  engine.scene.addPrimitive("prior textured sphere", "sphere", material);
  const snapshot = () => ({
    rgba: Buffer.from(engine.renderCpu()), scene: engine.exportSceneJson(),
    nodes: engine.telemetry().nodes, priorSize: engine.textures.size(prior),
  });
  const before = snapshot(), center = (8 * 16 + 8) * 4;
  assert.deepEqual([...before.rgba.subarray(center, center + 4)], [255, 0, 0, 255]);
  const events = [];
  let uploads = 0, decodes = 0;
  const original = Raw.prototype.create_texture_with_filter;
  assert.equal(typeof original, "function");
  // Both owners remain live throughout. Delegate only real live texture
  // uploads, count calls before native allocation, and remove any unexpected
  // successful result during the expected-red baseline. No stale pointer.
  t.mock.method(Raw.prototype, "create_texture_with_filter", function(...args) {
    uploads++;
    events.push("upload");
    return Reflect.apply(original, this, args);
  });
  let fetcher = () => { throw Error("unexpected texture fixture fetch"); };
  let decoder = () => { throw Error("unexpected texture fixture decode"); };
  restoreGlobal(t, "fetch", (...args) => fetcher(...args));
  restoreGlobal(t, "createImageBitmap", (...args) => {
    decodes++;
    events.push("decode");
    return decoder(...args);
  });
  return {
    engine, prior, material, center, events, before,
    setFetch(f) { fetcher = f; },
    setDecoder(f) { decoder = f; },
    get uploads() { return uploads; },
    get decodes() { return decodes; },
    unchanged() { assert.deepEqual(snapshot(), before, "prior live textured scene must remain unchanged"); },
    cleanup(result) { if (result.ok) engine.textures.remove(result.id); },
  };
}

function bitmap(h) {
  let closed = 0;
  const image = { width: 1, height: 1, data: Uint8ClampedArray.of(0, 0, 255, 255),
    close() { closed++; h.events.push("bitmap-close"); assert.equal(closed, 1, "bitmap closed twice"); },
  };
  return { image, get closed() { return closed; } };
}
function network(h, parts, onChunk, status = 200) {
  const calls = [], records = [];
  h.setFetch(async (input, init) => {
    assert.equal(String(input), url, "only the in-memory fixture URL may be requested");
    const rec = { reads: 0, bytes: 0, cancelled: false, finished: false,
      signal: init?.signal, abortedAtFetch: init?.signal?.aborted };
    calls.push({ input: String(input), init });
    records.push(rec);
    const body = new ReadableStream({
      async pull(c) {
        await turn();
        if (rec.finished) return;
        const part = parts[rec.reads++];
        rec.bytes += part.byteLength;
        c.enqueue(Uint8Array.from(part));
        onChunk?.(rec);
        if (rec.reads === parts.length && !rec.finished) {
          rec.finished = true;
          c.close();
        }
      },
      cancel() { rec.cancelled = true; rec.finished = true; },
    }, { highWaterMark: 0 });
    return new Response(body, { status, statusText: status === 404 ? "Not Found" : "OK",
      headers: { "content-length": "1" },
    });
  });
  return { calls, records };
}
function ordinaryDecoder(h, expected) {
  const bitmaps = [];
  h.setDecoder(async (blob, options) => {
    assert.equal(blob.size, expected.length);
    assert.deepEqual([...new Uint8Array(await blob.arrayBuffer())], [...expected]);
    assert.equal(options.premultiplyAlpha, "none");
    assert.equal(options.colorSpaceConversion, "none");
    const b = bitmap(h);
    bitmaps.push(b);
    return b.image;
  });
  return bitmaps;
}
function assertAbort(result) {
  assert.equal(result.ok, false, "caller abort must reject, not return a texture id");
  assert.equal(result.error?.name, "AbortError");
}

const seven = Uint8Array.of(1, 2, 3, 4, 5, 6, 7);
const parts = [Uint8Array.of(1, 2, 3, 4), Uint8Array.of(5, 6, 7, 8), Uint8Array.of(9, 10, 11, 12)];
const twelve = Uint8Array.from(parts.flatMap(p => [...p]));

for (const [name, sdk, Raw] of [["cpu", cpu, RawCpu], ["asset-enabled CPU", gpu, RawGpu]]) {
  async function checkTexture(h, id) {
    try {
      assert.deepEqual(h.engine.textures.size(id), [1, 1]);
      h.engine.materials.update(h.material, { texture: id });
      assert.deepEqual([...h.engine.renderCpu().subarray(h.center, h.center + 4)], [0, 0, 255, 255]);
    } finally {
      h.engine.materials.update(h.material, { texture: h.prior });
      h.engine.textures.remove(id);
    }
    h.unchanged();
  }

  test(name + ": legacy two-argument texture URL load retains exact pixels, bytes, close and HTTP error", async t => {
    const h = setup(t, sdk, Raw), net = network(h, [seven.subarray(0, 3), seven.subarray(3)]);
    const bitmaps = ordinaryDecoder(h, seven);
    await checkTexture(h, await h.engine.textures.load(url, { colorSpace: "linear", filter: "nearest" }));
    assert.equal(net.calls[0].init, undefined);
    assert.equal(bitmaps[0].closed, 1);
    assert.equal(h.uploads, 1);
    assert.equal(h.decodes, 1);
    assert.equal(net.records[0].bytes, 7);
    const http = network(h, [seven], undefined, 404);
    await assert.rejects(h.engine.textures.load(url), /pixel\.png answered 404 Not Found/);
    assert.equal(http.records[0].reads, 0);
    assert.equal(h.uploads, 1);
    assert.equal(h.decodes, 1);
    h.unchanged();
  });

  test(name + ": opt-in texture exact bytes, HTTP rejection and original decode error are preserved", async t => {
    const h = setup(t, sdk, Raw), net = network(h, [seven.subarray(0, 3), seven.subarray(3)]);
    const bitmaps = ordinaryDecoder(h, seven), ctl = new AbortController();
    const transport = { signal: ctl.signal, maxSourceBytes: seven.length };
    await checkTexture(h, await h.engine.textures.load(url, { colorSpace: "linear", filter: "nearest" }, transport));
    assert.equal(bitmaps[0].closed, 1);
    assert.equal(h.uploads, 1);
    assert.equal(h.decodes, 1);
    assert.equal(net.records[0].bytes, 7);
    const http = network(h, [seven], undefined, 404);
    await assert.rejects(h.engine.textures.load(url, {}, transport), /pixel\.png answered 404 Not Found/);
    assert.equal(http.records[0].reads, 0);
    assert.equal(h.uploads, 1);
    assert.equal(h.decodes, 1);
    const decodeError = Error("fixture image decode rejected");
    network(h, [seven]);
    h.setDecoder(async () => { throw decodeError; });
    const failed = await settle(h.engine.textures.load(url, {}, transport));
    assert.equal(failed.ok, false);
    assert.equal(failed.error, decodeError);
    assert.equal(h.uploads, 1);
    assert.equal(h.decodes, 2);
    h.unchanged();
    assert.ok(net.records[0].signal instanceof AbortSignal && net.records[0].abortedAtFetch === false,
      "opt-in transport must pass a live fetch signal");
    assert.equal(http.records[0].cancelled, true, "opt-in failed HTTP response must cancel its unused body");
  });

  test(name + ": opt-in invalid limits and pre-aborted texture signal reject before fetching", async t => {
    const h = setup(t, sdk, Raw), net = network(h, [seven]);
    ordinaryDecoder(h, seven);
    const ctl = new AbortController();
    ctl.abort();
    const outcomes = [];
    for (const opts of [{ maxSourceBytes: -1 }, { maxSourceBytes: .5 }, { maxSourceBytes: NaN },
      { maxSourceBytes: 64 * 1024 * 1024 + 1 }, { signal: ctl.signal }]) {
      const r = await settle(h.engine.textures.load(url, {}, opts));
      h.cleanup(r);
      outcomes.push(r);
    }
    h.unchanged();
    assert.deepEqual(net.calls, [], "invalid/pre-aborted opt-in texture must not fetch");
    assert.equal(h.decodes, 0);
    assert.equal(h.uploads, 0);
    for (const r of outcomes.slice(0, -1)) {
      assert.equal(r.ok, false);
      assert.ok(r.error instanceof RangeError || r.error instanceof TypeError);
    }
    assertAbort(outcomes.at(-1));
  });

  test(name + ": opt-in texture source limit charges actual stream bytes and stops before decoding", async t => {
    const h = setup(t, sdk, Raw), net = network(h, parts);
    ordinaryDecoder(h, twelve);
    const r = await settle(h.engine.textures.load(url, {}, { maxSourceBytes: 5 }));
    h.cleanup(r);
    await turn();
    h.unchanged();
    assert.equal(r.ok, false);
    assert.match(String(r.error?.message ?? r.error), budget);
    assert.equal(net.calls.length, 1);
    assert.equal(net.records[0].reads, 2);
    assert.equal(net.records[0].bytes, 8, "limit uses actual chunks, not the Content-Length hint");
    assert.equal(net.records[0].cancelled, true);
    assert.equal(h.decodes, 0);
    assert.equal(h.uploads, 0);
  });

  test(name + ": aborting texture source body cancels the reader before decode or upload", async t => {
    const h = setup(t, sdk, Raw), ctl = new AbortController();
    const net = network(h, parts, rec => { if (rec.reads === 1) ctl.abort(); });
    ordinaryDecoder(h, twelve);
    const r = await settle(h.engine.textures.load(url, {}, { signal: ctl.signal }));
    h.cleanup(r);
    await turn();
    h.unchanged();
    assertAbort(r);
    assert.equal(net.calls.length, 1);
    assert.equal(net.records[0].signal?.aborted, true);
    assert.equal(net.records[0].reads, 1);
    assert.equal(net.records[0].cancelled, true);
    assert.equal(h.decodes, 0);
    assert.equal(h.uploads, 0);
  });

  test(name + ": abort while bitmap decoding is pending rejects promptly and closes the late result once", async t => {
    const h = setup(t, sdk, Raw), ctl = new AbortController(), bit = bitmap(h);
    network(h, [seven]);
    let entered, deliver;
    const started = new Promise(resolve => { entered = resolve; });
    const decode = new Promise(resolve => { deliver = resolve; });
    h.setDecoder(() => { entered(); return decode; });
    const pending = settle(h.engine.textures.load(url, {}, { signal: ctl.signal }));
    let settled = false;
    pending.then(() => { settled = true; });
    await Promise.race([started, pending.then(() => { throw Error("expected bitmap decode was not entered"); })]);
    ctl.abort();
    await turn();
    await turn();
    const rejectedBeforeLateBitmap = settled;
    // Always deliver the finite artificial bitmap, including on expected red.
    deliver(bit.image);
    const r = await pending;
    h.cleanup(r);
    await turn();
    await turn();
    h.unchanged();
    assert.equal(rejectedBeforeLateBitmap, true, "do not wait for non-abortable bitmap decoding");
    assertAbort(r);
    assert.equal(h.decodes, 1);
    assert.equal(h.uploads, 0, "late bitmap must not upload");
    assert.equal(bit.closed, 1, "late completed bitmap closes exactly once");
  });

  test(name + ": bitmap fulfillment microtask races cancel before upload and transfer cleanup once", async t => {
    const h = setup(t, sdk, Raw), results = [];
    for (const schedule of ["fulfilled-before-abort", "observer-before-abort"]) {
      const ctl = new AbortController(), bit = bitmap(h);
      const uploadStart = h.uploads, eventStart = h.events.length;
      network(h, [seven]);
      let entered, deliver;
      const started = new Promise(resolve => { entered = resolve; });
      const decode = new Promise(resolve => { deliver = resolve; });
      const abort = () => { h.events.push("caller-abort"); ctl.abort(); };
      h.setDecoder(() => {
        entered();
        if (schedule === "fulfilled-before-abort") {
          // The returned decode promise is fulfilled before the queued abort
          // microtask runs, but its consumer reactions queue AFTER that abort.
          // Thus cancellation wins before any possible raw upload.
          return decode.then(image => {
            h.events.push("bitmap-produced");
            queueMicrotask(abort);
            return image;
          });
        }
        // This observer queues abort after fulfillment and before a later
        // awaited race continuation; a synchronous commit in an earlier
        // reaction may legitimately win, so use event order, not scheduling
        // assumptions, to determine whether cancellation was precommit.
        void decode.then(() => {
          h.events.push("bitmap-produced");
          queueMicrotask(abort);
        });
        return decode;
      });
      const pending = settle(h.engine.textures.load(url, {}, { signal: ctl.signal }));
      await Promise.race([started, pending.then(() => { throw Error("expected bitmap decode was not entered"); })]);
      deliver(bit.image);
      const r = await pending;
      h.cleanup(r);
      await turn();
      await turn();
      const events = h.events.slice(eventStart);
      results.push({ schedule, r, events, uploads: h.uploads - uploadStart, closed: bit.closed });
      h.unchanged();
    }
    for (const result of results) {
      assert.equal(result.closed, 1, "bitmap ownership must close exactly once at either race outcome");
      const produced = result.events.indexOf("bitmap-produced"), abort = result.events.indexOf("caller-abort");
      const upload = result.events.indexOf("upload");
      assert.ok(produced >= 0 && abort > produced);
      if (result.schedule === "fulfilled-before-abort") {
        assert.ok(upload === -1 || abort < upload, "abort scheduled before returned-promise consumer");
        assertAbort(result.r);
        assert.equal(result.uploads, 0, "precommit abort must not upload an already resolved bitmap");
      } else if (upload === -1 || abort < upload) {
        assertAbort(result.r);
        assert.equal(result.uploads, 0, "abort winning the handoff race must not upload");
      } else {
        // A synchronous upload before abort is not a cancelled operation.
        assert.equal(result.r.ok, true);
        assert.equal(result.uploads, 1);
      }
    }
  });
}
