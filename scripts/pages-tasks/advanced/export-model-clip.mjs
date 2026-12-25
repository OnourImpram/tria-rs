// Local Node CPU lesson for the repository's exact synthesized ribbon fixture.
// Use the installed asset-capable entry; no GPU, network, or other asset files.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { initTriaSync, TriaEngine } from "@tria-rs/web/gpu";

const args = process.argv.slice(2);
assert.equal(args.length, 2, "Usage: node export-model-clip.mjs ./ribbon.glb ./ribbon-animated.glb");
const [sourcePath, outputPath] = args;
const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");
const source = readFileSync(sourcePath);
assert.equal(source.length, 2664);
assert.equal(sha256(source), "c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0",
  "Use the original ribbon.glb from this lesson");
const clip = "Lift and billow";
initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));

function parseGlb(bytes) {
  assert.equal(bytes.toString("ascii", 0, 4), "glTF");
  assert.equal(bytes.readUInt32LE(4), 2);
  assert.equal(bytes.readUInt32LE(8), bytes.length);
  const jsonLength = bytes.readUInt32LE(12);
  assert.equal(jsonLength % 4, 0);
  assert.equal(bytes.toString("ascii", 16, 20), "JSON");
  const doc = JSON.parse(bytes.subarray(20, 20 + jsonLength));
  const offset = 20 + jsonLength;
  assert.equal(bytes.toString("ascii", offset + 4, offset + 8), "BIN\0");
  const binary = bytes.subarray(offset + 8);
  assert.equal(bytes.readUInt32LE(offset), binary.length);
  assert.equal(doc.buffers.length, 1);
  assert.ok(doc.buffers.every(b => b.uri === undefined));
  assert.ok((doc.images || []).every(i => i.uri === undefined));
  return { doc, binary };
}

function values(parsed, index, type, count) {
  const {doc, binary} = parsed;
  const accessor = doc.accessors[index], view = doc.bufferViews[accessor.bufferView];
  assert.equal(accessor.componentType, 5126);
  assert.equal(accessor.type, type);
  assert.equal(accessor.count, count);
  assert.equal(view.buffer, 0);
  const width = type === "VEC3" ? 3 : 1;
  assert.ok(view.byteStride === undefined || view.byteStride === 4 * width);
  const local = accessor.byteOffset || 0, offset = (view.byteOffset || 0) + local;
  assert.ok(local + count * width * 4 <= view.byteLength && offset + count * width * 4 <= binary.length);
  return Array.from({length: count * width}, (_, i) => binary.readFloatLE(offset + i * 4));
}

function inspectClip(parsed) {
  const {doc} = parsed;
  assert.equal(doc.skins.length, 1);
  assert.deepEqual(doc.skins[0].joints.map(i => doc.nodes[i].name), ["Pinned", "Lift"]);
  assert.equal(doc.animations.length, 1);
  const animation = doc.animations[0];
  assert.equal(animation.name, clip);
  assert.equal(animation.channels.length, 2);
  assert.equal(animation.samplers.length, 2);
  const channels = animation.channels.map(channel => {
    const sampler = animation.samplers[channel.sampler], node = doc.nodes[channel.target.node].name;
    assert.equal(sampler.interpolation, "LINEAR");
    const times = values(parsed, sampler.input, "SCALAR", 2);
    assert.deepEqual(times, [0, 1]);
    const path = channel.target.path;
    if (node === "Lift" && path === "translation") {
      assert.deepEqual(values(parsed, sampler.output, "VEC3", 2), [0,0,0,0,1,0]);
    } else {
      assert.equal(node, "Ribbon"); assert.equal(path, "weights");
      assert.deepEqual(values(parsed, sampler.output, "SCALAR", 2), [0,1]);
    }
    return {node, path, interpolation:sampler.interpolation, times};
  });
  assert.deepEqual(channels.map(c => [c.node,c.path]), [["Lift","translation"],["Ribbon","weights"]]);
  return channels;
}

const expectedSizes = [[2,1,0],[2,1.5,.5],[2,2,1]];
function load(engine, bytes) {
  const model = engine.models.loadGlb(bytes);
  model.play(clip, { loop: "once", speed: 0, time: 1 });
  engine.camera.fit(model.root); // fit the same terminal pose before sampling
  return model;
}
function sample(engine, model) {
  const lift = model.find("Lift");
  assert.notEqual(lift, undefined);
  return [0,.5,1].map((time, index) => {
    model.time = time;
    const rgba = Buffer.from(engine.renderCpu());
    const bounds = engine.scene.worldBounds(model.root);
    const height = engine.scene.worldPosition(lift)[1];
    assert.equal(height, time);
    assert.deepEqual(bounds.size, expectedSizes[index]);
    assert.equal(rgba.length, 192 * 144 * 4);
    const unique = new Set(Array.from({length: rgba.length / 4}, (_, i) => rgba.readUInt32LE(i * 4))).size;
    assert.ok(unique >= 4, "Expected nonblank fixture render");
    return {time,height,bounds,rgba};
  });
}

const original = new TriaEngine(192,144);
const reopened = new TriaEngine(192,144);
try {
  const originalChannels = inspectClip(parseGlb(source));
  const model = load(original, source);
  model.time = 0; // export from the initial pose
  const staticBytes = Buffer.from(original.exportGlb({camera:false}));
  assert.equal(parseGlb(staticBytes).doc.animations, undefined);
  const retained = Buffer.from(original.exportGlb({camera:false,animations:true}));
  const channels = inspectClip(parseGlb(retained));
  assert.deepEqual(channels, originalChannels);
  assert.deepEqual(Buffer.from(original.exportGlb({camera:false,animations:true})), retained);
  const before = sample(original, model);
  const after = sample(reopened, load(reopened, retained));
  assert.equal(new Set(before.map(p=>sha256(p.rgba))).size, 3);
  const poses = before.map((p,i) => {
    assert.equal(after[i].time,p.time);
    assert.equal(after[i].height,p.height);
    assert.deepEqual(after[i].bounds,p.bounds);
    assert.deepEqual(after[i].rgba,p.rgba);
    return {time:p.time,height:p.height,bounds:p.bounds,rgbaSha256:sha256(p.rgba),exactReopenedRGBA:true};
  });
  // Exclusive output admission: an existing file, directory or symlink fails.
  // Verification precedes writing; the input and any occupied output stay intact.
  writeFileSync(outputPath, retained, {flag:"wx"});
  console.log(JSON.stringify({
    scope:"Original ribbon fixture, Node CPU retained-clip export and reopen",
    clip, sourceBytes:source.length, sourceSha256:sha256(source),
    outputBytes:retained.length, outputSha256:sha256(retained),
    staticExportHasAnimations:false, channels, skinJoints:2,
    viewport:[192,144], poses, deterministicExport:true,
  }, null, 2));
} finally {
  reopened.dispose();
  original.dispose();
}
