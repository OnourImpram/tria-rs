// R51 transport helper lifecycle and compatibility controls. No actual fetch,
// decoder, browser, or WASM call in this isolated helper-level test.
import assert from "node:assert/strict";
import { getEventListeners } from "node:events";
import { test } from "node:test";
import { AssetTransfer } from "../src/asset-transport.ts";

const turn = () => new Promise(resolve => setImmediate(resolve));
const settle = operation => operation.then(value => ({ ok: true, value }),
  error => ({ ok: false, name: error?.name, error }));
function feature(t, value) {
  const before = Object.getOwnPropertyDescriptor(AbortSignal, "any");
  Object.defineProperty(AbortSignal, "any", { configurable: true, writable: true, value });
  t.after(() => before ? Object.defineProperty(AbortSignal, "any", before) : delete AbortSignal.any);
}
function deferredResolver(transfer) {
  let release, complete = false, calls = 0;
  const bytes = new Promise(resolve => { release = resolve; });
  const operation = settle(transfer.run(() => transfer.resolveDependency("file.bin", uri => {
    assert.equal(uri, "file.bin"); calls++; return bytes;
  }))).then(result => { complete = true; return result; });
  return { operation, release() { release(Uint8Array.of(7)); }, get complete() { return complete; }, get calls() { return calls; } };
}
test("R51 native dependent observer is private and cleaned on completion and failure", async t => {
  const original = AbortSignal.any;
  assert.equal(typeof original, "function", "this native-support test runs on the pinned Node runtime");
  const observed = [];
  feature(t, function (signals) {
    const signal = Reflect.apply(original, this, [signals]);
    observed.push({ source: signals[0], signal });
    return signal;
  });
  for (const mode of ["success", "failure", "abort"]) {
    const ctl = new AbortController(), blocker = event => event.stopImmediatePropagation();
    ctl.signal.addEventListener("abort", blocker);
    const transfer = new AssetTransfer({ signal: ctl.signal });
    const { signal } = observed.at(-1);
    assert.notEqual(signal, ctl.signal);
    assert.equal(observed.at(-1).source, ctl.signal);
    assert.deepEqual(getEventListeners(ctl.signal, "abort"), [blocker]);
    assert.equal(getEventListeners(signal, "abort").length, 1);
    const originalError = new Error("first real failure");
    const result = await settle(transfer.run(() => {
      if (mode === "failure") throw originalError;
      if (mode === "abort") ctl.abort();
      transfer.check();
      return 42;
    }));
    if (mode === "success") assert.deepEqual(result, { ok: true, value: 42 });
    if (mode === "failure") { assert.equal(result.ok, false); assert.equal(result.error, originalError); }
    if (mode === "abort") { assert.equal(result.ok, false); assert.equal(result.name, "AbortError"); }
    assert.deepEqual(getEventListeners(ctl.signal, "abort"), [blocker]);
    assert.equal(getEventListeners(signal, "abort").length, 0);
    // Late caller abort must not replace a recorded error or abort a completed transfer.
    if (mode === "success") { ctl.abort(); assert.equal(transfer.signal.aborted, false); }
    if (mode === "failure") { ctl.abort(); assert.equal(transfer.signal.reason, originalError); }
  }
  assert.equal(observed.length, 3);
});

test("R51 absent AbortSignal.any retains ordinary prompt cancellation and listener cleanup", async t => {
  feature(t, undefined);
  const ctl = new AbortController(), app = () => {};
  ctl.signal.addEventListener("abort", app);
  const transfer = new AssetTransfer({ signal: ctl.signal });
  assert.equal(getEventListeners(ctl.signal, "abort").length, 2);
  const work = deferredResolver(transfer);
  assert.equal(work.calls, 1);
  ctl.abort();
  await turn();
  assert.equal(work.complete, true);
  work.release();
  const result = await work.operation;
  assert.equal(result.ok, false);
  assert.equal(result.name, "AbortError");
  assert.equal(transfer.signal.aborted, true);
  assert.deepEqual(getEventListeners(ctl.signal, "abort"), [app]);
});

test("R51 absent AbortSignal.any still rejects stopped events at the next genuine caller-state checkpoint", async t => {
  feature(t, undefined);
  const ctl = new AbortController(), blocker = event => event.stopImmediatePropagation();
  ctl.signal.addEventListener("abort", blocker);
  let progress = 0;
  const transfer = new AssetTransfer({ signal: ctl.signal, onProgress() { progress++; } });
  assert.equal(getEventListeners(ctl.signal, "abort").length, 2);
  const work = deferredResolver(transfer);
  assert.equal(work.calls, 1);
  ctl.abort();
  await turn();
  // Older native platforms have no dependency algorithm; never claim prompt
  // cancellation when a prior listener stopped the genuine event.
  assert.equal(work.complete, false);
  assert.equal(transfer.signal.aborted, false);
  work.release();
  const result = await work.operation;
  assert.equal(result.ok, false);
  assert.equal(result.name, "AbortError");
  assert.equal(progress, 0);
  assert.equal(transfer.signal.aborted, true);
  assert.deepEqual(getEventListeners(ctl.signal, "abort"), [blocker]);
});

test("R51 pre-aborted caller rejects before work on native and compatibility paths", async t => {
  const original = AbortSignal.any;
  feature(t, original);
  for (const any of [original, undefined]) {
    AbortSignal.any = any;
    const ctl = new AbortController();
    ctl.abort();
    let work = 0;
    const transfer = new AssetTransfer({ signal: ctl.signal });
    const result = await settle(transfer.run(() => { work++; return 3; }));
    assert.equal(result.ok, false);
    assert.equal(result.name, "AbortError");
    assert.equal(work, 0);
    assert.equal(getEventListeners(ctl.signal, "abort").length, 0);
  }
});
