// glTF and GLB files in the GPU module: loading, nodes, clips and freeing.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { initTriaSync, TriaEngine } from "../src/gpu.ts";
import { wasm_memory } from "../wasm/tria_wasm_gpu.js";
import { fakePage } from "./shared.mjs";

const fixture = (name) => readFileSync(new URL(`../../../crates/tria-assets/fixtures/${name}`, import.meta.url));
const ribbon = fixture("ribbon.glb");
const gallery = fixture("gallery.glb");

/** The JSON and the binary part of a GLB file. */
function split(glb) {
  const length = glb.readUInt32LE(12);
  const json = JSON.parse(glb.subarray(20, 20 + length).toString());
  return [json, glb.subarray(20 + length + 8)];
}

before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url))));

function make() {
  const engine = new TriaEngine(64, 64);
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  return engine;
}

const near = (a, b, limit = 1e-4) => assert.ok(Math.abs(a - b) < limit, `${a} is not ${b}`);

test("a GLB brings nodes, bounds, materials and clips", () => {
  const engine = make();
  const empty = engine.renderCpu();
  // A slice of a pool, as Node returns it, and a plain ArrayBuffer.
  const model = engine.models.loadGlb(ribbon, { name: "flag", position: [0.2, 0, 0], scale: 0.5 });
  assert.equal(engine.scene.getName(model.root), "flag");
  assert.deepEqual(model.clips, [{ name: "Lift and billow", duration: 1 }]);
  assert.deepEqual(model.warnings, []);
  assert.deepEqual(engine.scene.getTransform(model.root).position.map((v) => +v.toFixed(3)), [0.2, 0, 0]);
  const cloth = model.find("Ribbon");
  assert.equal(engine.scene.getName(cloth), "Ribbon");
  assert.equal(model.find("nobody"), undefined);
  const { min, max } = engine.scene.worldBounds(model.root);
  near(max[0] - min[0], 1);
  assert.notDeepEqual(engine.renderCpu(), empty);
  const silk = model.material("Vermilion silk");
  assert.deepEqual(engine.scene.getMaterials(cloth), [silk]);
  engine.materials.update(silk, { unlit: true, baseColor: [0, 0, 1] });
  const at = engine.camera.toScreen([0.2, 0, 0]);
  const pixel = (Math.round(at.y) * 64 + Math.round(at.x)) * 4;
  assert.deepEqual([...engine.renderCpu().subarray(pixel, pixel + 3)], [0, 0, 255]);
  assert.equal(engine.pickAt(at.x, at.y).nodeId, cloth);

  const copy = Uint8Array.from(gallery).buffer;
  const large = engine.models.loadGlb(copy, { parent: model.root, visible: false });
  assert.equal(engine.scene.getParent(large.root), model.root);
  assert.equal(engine.scene.isVisible(large.root), false);
  assert.equal(engine.scene.getMaterials(large.find("Graduated pedestal")).length, 4);
  assert.equal(engine.camera.fit(large.root), true);

  const nodes = engine.scene.ids().length;
  assert.throws(() => engine.models.loadGlb(ribbon, { parent: 9999 }), /`nodeId` is 9999/);
  assert.throws(() => engine.models.loadGlb(ribbon, { nam: "x" }), /unknown model option `nam`, did you mean `name`/);
  assert.throws(() => engine.models.loadGlb(ribbon, { scale: [NaN, 1, 1] }), /`scale` is NaN/);
  assert.throws(() => engine.models.loadGlb(ribbon.subarray(0, 100)), Error);
  assert.throws(() => engine.models.loadGlb("flag.glb"), /expected the bytes of the file/);
  assert.equal(engine.scene.ids().length, nodes, "a failed load leaves nothing behind");
  engine.dispose();
});

test("clips play, pause, seek, fade and stop", (t) => {
  const engine = make();
  const model = engine.models.loadGlb(ribbon);
  const lift = model.find("Lift");
  const height = () => engine.scene.getTransform(lift).position[1];
  const rest = height();
  assert.deepEqual([model.playing, model.time, model.speed], [null, 0, 0]);
  assert.throws(() => (model.time = 1), /no clip plays/);

  const still = engine.renderCpu();
  model.play("Lift and billow", { loop: "once" });
  assert.equal(model.playing, model.clips[0]);
  assert.equal(engine.update(0.5), true);
  const half = height();
  assert.notEqual(half, rest);
  assert.notDeepEqual(engine.renderCpu(), still, "the skin follows its bone");
  near(model.time, 0.5);
  model.speed = 0;
  assert.equal(engine.update(0.5), false, "paused");
  near(height(), half);
  model.speed = 1;
  model.time = 1;
  const full = height();
  near(full - rest, (half - rest) * 2);
  assert.equal(engine.update(5), false, "at the end");
  near(height(), full);

  model.play(0, { loop: "pingpong", time: 0.9 });
  engine.update(0.3);
  near(height(), rest + (full - rest) * 0.8);
  model.play(0, { speed: -1, time: 0.25 });
  engine.update(0.5);
  near(height(), rest + (full - rest) * 0.75);
  model.play(0, { speed: 0, time: 1, loop: "once" }).stop(1);
  engine.update(0.5);
  near(height(), rest + (full - rest) * 0.5);
  model.stop();
  near(height(), rest);
  assert.deepEqual(engine.renderCpu(), still, "the pose of the file");

  assert.throws(() => model.play("Walk"), /clip "Walk" is not in the model, it has "Lift and billow"/);
  assert.throws(() => model.play(1), RangeError);
  assert.throws(() => model.play(0, { loop: "twice" }), /use repeat, once or pingpong/);
  assert.throws(() => model.play(0, { timeScale: 1 }), /unknown play option `timeScale`/);

  // The loop plays without a call for the model.
  const page = fakePage(t);
  model.play();
  engine.animate(() => {});
  page.tick(0);
  page.tick(50);
  near(model.time, 0.05);
  engine.dispose();
});

test("a .gltf gets its files from a resolver", async () => {
  const engine = make();
  const [json, binary] = split(ribbon);
  json.buffers[0].uri = "data/ribbon%201.bin";
  const asked = [];
  const files = (uri) => (asked.push(uri), binary);
  const model = await engine.models.loadGltf(json, files, { name: "flag" });
  assert.deepEqual(asked, ["data/ribbon%201.bin"]);
  assert.equal(model.clips.length, 1);
  await engine.models.loadGltf(JSON.stringify(json), async (uri) => Uint8Array.from(files(uri)).buffer);
  await assert.rejects(engine.models.loadGltf(json), /missing resource "data\/ribbon%201.bin"/);
  await assert.rejects(engine.models.loadGltf(json, () => "text"), /expected the bytes/);
  await assert.rejects(engine.models.loadGltf("{", files), SyntaxError);
  json.buffers[0].uri = `data:application/octet-stream;base64,${binary.toString("base64")}`;
  assert.ok(await engine.models.loadGltf(json));
  engine.dispose();
});

test("load() downloads a file and what is next to it", async (t) => {
  const engine = make();
  const [json, binary] = split(ribbon);
  json.buffers[0].uri = "ribbon.bin";
  const files = {
    "https://example.org/models/flag.gltf": JSON.stringify(json),
    "https://example.org/models/ribbon.bin": binary,
    "https://example.org/flag.glb?v=2": ribbon,
  };
  const saved = globalThis.fetch;
  t.after(() => (globalThis.fetch = saved));
  globalThis.fetch = async (url) => new Response(files[url] ?? null, { status: files[url] ? 200 : 404 });
  const model = await engine.models.load("https://example.org/models/flag.gltf");
  assert.equal(engine.scene.getName(model.root), "flag.gltf");
  const binaryModel = await engine.models.load(new URL("https://example.org/flag.glb?v=2"), { name: "second" });
  assert.equal(engine.scene.getName(binaryModel.root), "second");
  await assert.rejects(engine.models.load("https://example.org/none.glb"), /none\.glb answered 404/);
  engine.dispose();
});

test("loading and removing models takes no memory in the long run", () => {
  const engine = make();
  const kept = engine.scene.addPrimitive("ball", "sphere", engine.materials.create());
  const cycle = (file) => {
    const model = engine.models.loadGlb(file, { parent: kept });
    if (model.clips.length > 0) model.play();
    engine.update(0.1);
    engine.scene.worldBounds();
    if (Math.random() < 0.5) model.remove();
    else engine.scene.remove(model.root);
  };
  for (let i = 0; i < 5; i += 1) cycle(gallery);
  for (let i = 0; i < 100; i += 1) cycle(ribbon);
  const before = wasm_memory().buffer.byteLength;
  // Kept, 40 of the large one would be more than 100 MB.
  for (let i = 0; i < 40; i += 1) cycle(gallery);
  for (let i = 0; i < 2000; i += 1) cycle(ribbon);
  assert.equal(wasm_memory().buffer.byteLength, before);
  assert.deepEqual(engine.scene.ids(), [kept]);
  engine.dispose();
});
