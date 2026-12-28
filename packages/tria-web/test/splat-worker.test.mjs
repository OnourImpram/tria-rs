import assert from "node:assert/strict";
import { test } from "node:test";
import { SOURCE, SplatWorker } from "../src/splat-worker.ts";

/** Runs the text of the worker here, and hands its messages over when `deliver` is called. */
function page(t, { broken = false } = {}) {
  const inbox = [], workers = [];
  class Worker {
    constructor() {
      if (broken) throw new Error("refused by the policy of the page");
      const scope = new Function("postMessage", `let onmessage; ${SOURCE}; return onmessage;`);
      this.run = scope((data) => inbox.push(() => this.onmessage({ data })));
      this.ended = false;
      this.posts = [];
      workers.push(this);
    }
    postMessage(data) { this.posts.push(data); this.run({ data: structuredClone(data) }); }
    terminate() { this.ended = true; }
  }
  const had = globalThis.Worker;
  globalThis.Worker = Worker;
  t.after(() => { globalThis.Worker = had; });
  return { workers, deliver: () => { for (const message of inbox.splice(0)) message(); } };
}

function centers(count) {
  let state = 11;
  const next = () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 2 ** 32 - 0.5;
  return Float32Array.from({ length: 3 * count }, (_, i) => next() * [40, 3, 11][i % 3] + [100, 0, -7][i % 3]);
}

test("the worker puts the farthest splat first and keeps the centers of a cloud", (t) => {
  const { workers, deliver } = page(t);
  const switches = [], worker = new SplatWorker(() => assert.fail("it works"));
  worker.work({ sort_splats_elsewhere: (on) => switches.push(on) });
  assert.deepEqual(switches, [true]);
  const cloud = centers(5000), copies = [];
  const send = () => { copies.push(1); return cloud.slice(); };
  for (const axis of [[0, 0, 1], [0.6, 0, -0.8], [-1, 0, 0]]) {
    let order;
    worker.sort(3, Float32Array.from(axis), send, (o) => { order = o; });
    assert.equal(order, undefined);
    deliver();
    assert.deepEqual([...order].sort((a, b) => a - b), [...order.keys()]);
    const depth = (i) => axis.reduce((sum, v, k) => sum + v * cloud[3 * i + k], 0);
    for (let i = 1; i < order.length; i += 1) assert.ok(depth(order[i]) <= depth(order[i - 1]) + 2e-5, `${axis}, ${i}`);
  }
  assert.equal(copies.length, 1);
  worker.sort(4, new Float32Array([1, 0, 0]), () => new Float32Array([5, 5, 5, 5, 5, 5]), (o) => assert.deepEqual([...o], [0, 1]));
  deliver();
  worker.end();
  assert.ok(workers[0].ended);
});

test("an order for a renderer that is gone reaches nobody", (t) => {
  const { deliver } = page(t);
  const worker = new SplatWorker(() => {}), renderer = { sort_splats_elsewhere() {} };
  const seen = [];
  worker.work(renderer);
  worker.sort(1, new Float32Array([1, 0, 0]), () => centers(10), () => seen.push("old"));
  worker.work(renderer);
  worker.sort(1, new Float32Array([0, 1, 0]), () => assert.fail("it has them"), () => seen.push("new"));
  deliver();
  assert.deepEqual(seen, ["new"]);
});

test("frames sort their splats where a page may start no worker, or when it breaks", (t) => {
  const { workers } = page(t, { broken: true });
  const switches = [], renderer = { sort_splats_elsewhere: (on) => switches.push(on) };
  const none = new SplatWorker(() => assert.fail("nothing ran yet"));
  none.work(renderer);
  none.sort(1, new Float32Array(3), () => assert.fail("nobody asks"), () => {});
  none.end();
  assert.deepEqual([switches, workers.length], [[false], 0]);

  const working = page(t);
  let failures = 0;
  const worker = new SplatWorker(() => { failures += 1; });
  worker.work(renderer);
  assert.equal(switches.at(-1), true);
  worker.sort(1, new Float32Array([1, 0, 0]), () => centers(10), () => assert.fail("it broke before that"));
  working.workers[0].onerror({ preventDefault() {} });
  working.deliver();
  assert.deepEqual([failures, working.workers[0].ended], [1, true]);
  worker.work(renderer);
  assert.equal(switches.at(-1), false);
});

test("a message that cannot be sent or read ends the worker, once", (t) => {
  const { workers, deliver } = page(t);
  const cases = [
    (one, ask) => { one.postMessage = () => { throw new DOMException("no", "DataCloneError"); }; ask(); },
    (one, ask) => { ask(); one.onmessageerror({}); },
    (one, ask) => { ask(); one.onmessage({ data: null }); },
    (one, ask) => { ask(); one.onmessage({ data: { turn: 1, order: [0, 1] } }); },
    (_, ask) => ask(() => { throw new RangeError("no room for the centers"); }),
  ];
  for (const spoil of cases) {
    let failures = 0;
    const worker = new SplatWorker(() => { failures += 1; });
    worker.work({ sort_splats_elsewhere() {} });
    const ask = (from = () => centers(10)) => worker.sort(1, new Float32Array([1, 0, 0]), from, () => assert.fail("it broke"));
    spoil(workers.at(-1), ask);
    deliver();
    ask();
    assert.deepEqual([failures, workers.at(-1).ended], [1, true]);
  }
});
