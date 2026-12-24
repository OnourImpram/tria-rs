// Asset-enabled module, with CPU scene queries and render evidence. The fixture
// is a minimal generated glTF using only finite authored key values; its cubic
// morph interpolation at t=8 cannot be represented as a valid f32 pose.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync, TriaEngine } from "../src/gpu.ts";

initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const ribbon = readFileSync(new URL("../../../crates/tria-assets/fixtures/ribbon.glb", import.meta.url));
const make = t => {
  const engine = new TriaEngine(64, 64);
  t.after(() => engine.dispose());
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  return engine;
};
const close = (actual, expected, eps = 1e-5) =>
  assert.ok(Math.abs(actual - expected) < eps, `${actual} != ${expected}`);
const f32Bytes = values => {
  const bytes = new Uint8Array(values.length * 4);
  const view = new DataView(bytes.buffer);
  values.forEach((value, i) => view.setFloat32(i * 4, value, true));
  return bytes;
};
function overflowingMorph() {
  const bytes = f32Bytes([
    -.5,-.5,0, .5,-.5,0, 0,.5,0,
    0,0,1, 0,0,1, 0,0,1,
    0,16, 0,0,0, 0,1,0, 0,0,3e38, -3e38,0,0,
  ]);
  return [{
    asset: { version: "2.0" },
    buffers: [{ uri: "anim.bin", byteLength: bytes.length }],
    bufferViews: [
      { buffer: 0, byteOffset: 0, byteLength: 36 },
      { buffer: 0, byteOffset: 36, byteLength: 36 },
      { buffer: 0, byteOffset: 72, byteLength: 8 },
      { buffer: 0, byteOffset: 80, byteLength: 24 },
      { buffer: 0, byteOffset: 104, byteLength: 24 },
    ],
    accessors: [
      { bufferView: 0, type: "VEC3", componentType: 5126, count: 3, min: [-.5,-.5,0], max: [.5,.5,0] },
      { bufferView: 1, type: "VEC3", componentType: 5126, count: 3, min: [0,0,1], max: [0,0,1] },
      { bufferView: 2, type: "SCALAR", componentType: 5126, count: 2, min: [0], max: [16] },
      { bufferView: 3, type: "VEC3", componentType: 5126, count: 2 },
      { bufferView: 4, type: "SCALAR", componentType: 5126, count: 6 },
    ],
    meshes: [{ weights: [0], primitives: [{ attributes: { POSITION: 0 }, targets: [{ POSITION: 1 }] }] }],
    nodes: [{ name: "Morpher", mesh: 0 }], scenes: [{ nodes: [0] }], scene: 0,
    animations: [{ name: "Overflow morph",
      samplers: [{ input: 2, output: 3, interpolation: "LINEAR" },
        { input: 2, output: 4, interpolation: "CUBICSPLINE" }],
      channels: [{ sampler: 0, target: { node: 0, path: "translation" } },
        { sampler: 1, target: { node: 0, path: "weights" } }],
    }],
  }, bytes];
}
function zeroDuration() {
  const bytes = f32Bytes([0, 0, 1, 0]);
  return [{
    asset: { version: "2.0" }, buffers: [{ uri: "still.bin", byteLength: bytes.length }],
    bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: 4 },
      { buffer: 0, byteOffset: 4, byteLength: 12 }],
    accessors: [{ bufferView: 0, type: "SCALAR", componentType: 5126, count: 1, min: [0], max: [0] },
      { bufferView: 1, type: "VEC3", componentType: 5126, count: 1 }],
    nodes: [{ name: "Still" }], scenes: [{ nodes: [0] }], scene: 0,
    animations: [{ samplers: [{ input: 0, output: 1 }],
      channels: [{ sampler: 0, target: { node: 0, path: "translation" } }] }],
  }, bytes];
}

test("model playback maps the precise clock before f32 sampling, and zero-duration clips stay still", async t => {
  const e = make(t);
  const model = e.models.loadGlb(ribbon);
  const lift = model.find("Lift");
  const clock = (time, height) => {
    close(model.time, time, 1e-9);
    close(e.scene.getTransform(lift).position[1], height);
  };

  model.play(0, { loop: "repeat", speed: 0, time: 2 ** 24 + 0.25 });
  clock(.25, .25);
  assert.equal(e.update(0), false);
  clock(.25, .25);
  model.time = 1e100;
  clock(0, 0);
  model.time = -.25;
  clock(.75, .75);

  // The mapped phase rounds to the last f32 key, not to the next loop.
  model.time = 1 - 2 ** -30;
  clock(1 - 2 ** -30, 1);
  model.play(0, { loop: "pingpong", speed: 0, time: 2 ** 24 + 1.25 });
  clock(1.25, .75);
  model.time = -.25;
  clock(1.75, .25);
  model.play(0, { loop: "once", speed: 0, time: Number.MAX_VALUE });
  clock(1, 1);
  model.stop();

  model.play(0, { loop: "once", speed: 0, time: .75, fade: 1e-40 });
  clock(.75, 0);
  assert.equal(e.update(0), true);
  clock(.75, 0);
  assert.equal(e.update(1e-6), false);
  clock(.75, .75);
  model.stop();

  const [doc, bytes] = zeroDuration();
  const still = await e.models.loadGltf(doc, () => bytes);
  const node = still.find("Still");
  assert.equal(still.clips[0].duration, 0);
  const extreme = Math.fround(3.4e38);
  still.play(0, { loop: "repeat", speed: extreme, time: 1e100 });
  assert.equal(still.time, 0);
  assert.equal(e.update(extreme), false);
  assert.equal(still.time, 0);
  assert.equal(e.scene.getTransform(node).position[1], 1);
});

test("rejected playback options, times, speeds and fades leave the previous state intact", t => {
  const e = make(t);
  const model = e.models.loadGlb(ribbon);
  const lift = model.find("Lift");
  model.play(0, { loop: "once", speed: 0, time: .25 });
  const snapshot = () => ({ playing: model.playing, time: model.time, speed: model.speed,
    transform: e.scene.getTransform(lift) });
  const before = snapshot();
  const invalid = [
    () => model.play(0, { speed: "1" }),
    () => model.play(0, { time: "0.5" }),
    () => model.play(0, { fade: "1" }),
    () => model.play(0, { loop: 1 }),
    () => model.play(0, { loop: "bad" }),
    () => model.play(0, { time: Infinity }),
    () => { model.time = NaN; },
    () => { model.time = "0.5"; },
    () => { model.speed = 1e100; },
    () => { model.speed = "1"; },
    () => model.stop("1"),
    () => model.stop(-1),
  ];
  for (const call of invalid) {
    assert.throws(call, Error);
    assert.deepEqual(snapshot(), before);
  }
  assert.equal(e.update(0), false);
  assert.deepEqual(snapshot(), before);
});

test("a rejected sampled morph leaves the preceding model pose and clock, and a bad tick changes no other model", async t => {
  const e = make(t);
  const [doc, bytes] = overflowingMorph();
  const bad = await e.models.loadGltf(doc, () => bytes);
  const node = bad.find("Morpher");
  const snapshot = model => ({ playing: model.playing, time: model.time, speed: model.speed });
  bad.play(0, { loop: "once", speed: 0, time: 0 });
  const old = e.scene.getTransform(node);
  const oldClock = snapshot(bad);
  const oldPixels = e.renderCpu();

  assert.throws(() => { bad.time = 8; }, /morph interpolation overflow/);
  assert.deepEqual(snapshot(bad), oldClock);
  assert.deepEqual(e.scene.getTransform(node), old);
  assert.deepEqual(e.renderCpu(), oldPixels);
  assert.equal(e.update(.016), false, "a rejected seek must not poison a paused animation");
  assert.throws(() => bad.play(0, { loop: "once", speed: 0, time: 8 }), /morph interpolation overflow/);
  assert.deepEqual(snapshot(bad), oldClock);
  assert.deepEqual(e.scene.getTransform(node), old);

  // The invisible start of a fade does not evaluate a zero-weight clip.
  // Its first invalid nonzero-weight sample rejects the tick transactionally.
  bad.stop();
  bad.play(0, { loop: "once", speed: 0, time: 8, fade: 1 });
  assert.deepEqual(e.scene.getTransform(node), old);
  const fading = snapshot(bad);
  assert.equal(e.update(0), true);
  assert.throws(() => e.update(.1), /morph interpolation overflow/);
  assert.deepEqual(snapshot(bad), fading);
  assert.deepEqual(e.scene.getTransform(node), old);
  assert.deepEqual(e.renderCpu(), oldPixels);
  assert.equal(e.update(0), true, "the failed fade retained its previous zero influence");
  bad.stop();

  const good = e.models.loadGlb(ribbon);
  const lift = good.find("Lift");
  good.play(0, { loop: "once", speed: 1, time: 0 });
  bad.play(0, { loop: "once", speed: 1, time: 0 });
  const priorGood = snapshot(good);
  const priorBad = snapshot(bad);
  const priorLift = e.scene.getTransform(lift);
  const beforeTick = e.renderCpu();
  assert.throws(() => e.update(8), /morph interpolation overflow/);
  assert.deepEqual(snapshot(good), priorGood);
  assert.deepEqual(snapshot(bad), priorBad);
  assert.deepEqual(e.scene.getTransform(lift), priorLift);
  assert.deepEqual(e.scene.getTransform(node), old);
  assert.deepEqual(e.renderCpu(), beforeTick);
  bad.stop();
  assert.equal(e.update(.25), true, "other model resumes from the last valid clock");
  close(good.time, .25);
  close(e.scene.getTransform(lift).position[1], .25);
});
