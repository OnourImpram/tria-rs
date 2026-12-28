// models.loadGlbAsync(): the browser decodes the PNG images. The browser here is a fake one that
// looks its pixels up, `scripts/model-images-browser.mjs` does the same with a real one.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { inflateSync } from "node:zlib";
import { initTriaSync, TriaEngine } from "../src/gpu.ts";
import { KINDS, png, pngModel } from "./png-model.mjs";

before(() => initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url))));

/** Straight RGBA of a PNG image with 8 bits, RGB or RGBA, without filters. */
function pixelsOf(data) {
  const file = Buffer.from(data), [width, height, color] = [file.readUInt32BE(16), file.readUInt32BE(20), file[25]];
  let at = 8;
  while (file.toString("latin1", at + 4, at + 8) !== "IDAT") at += 12 + file.readUInt32BE(at);
  const raw = inflateSync(file.subarray(at + 8, at + 8 + file.readUInt32BE(at)));
  const size = color === 6 ? 4 : 3, rgba = new Uint8Array(4 * width * height).fill(255);
  for (let i = 0; i < width * height; i += 1) {
    for (let k = 0; k < size; k += 1) rgba[4 * i + k] = raw[size * i + k + Math.floor(i / width) + 1];
  }
  return { width, height, rgba, alpha: color === 6 };
}

/** Gives the page an `ImageDecoder`, and counts what is not closed. */
function browser(t, { format = "BGRA", opaque = format, lossy = false, refuse = () => false, wait = () => {}, odd = 0 } = {}) {
  const seen = { decoded: 0, open: 0, together: 0 };
  let running = 0;
  class ImageDecoder {
    constructor(init) {
      assert.deepEqual([init.type, init.premultiplyAlpha, init.colorSpaceConversion], ["image/png", "none", "none"]);
      this.data = init.data;
      seen.open += 1;
    }
    async decode() {
      seen.together = Math.max(seen.together, running += 1);
      await new Promise(done => setTimeout(done, 1));
      running -= 1;
      const { width, height, rgba, alpha } = pixelsOf(this.data);
      if (width > 100) {
        seen.decoded += 1;
        await wait(seen.decoded);
        if (refuse(seen.decoded)) throw new Error("not this one");
      }
      seen.open += 1;
      const image = {
        format: alpha ? format : opaque, displayWidth: width + (width > 100 ? odd : 0), displayHeight: height,
        copyTo: async (to, { layout: [{ offset, stride }], format: wanted = image.format }) => {
          assert.deepEqual([offset, stride], [0, 4 * image.displayWidth]);
          for (let i = 0; i < rgba.length; i += 1) {
            const from = wanted.startsWith("B") && i % 4 !== 3 ? i + 2 - 2 * (i % 4) : i;
            to[i] = wanted.endsWith("X") && i % 4 === 3 ? 7 : lossy ? rgba[from] & 0xfe : rgba[from];
          }
        },
        close: () => { seen.open -= 1; },
      };
      return { image, complete: true };
    }
    close() { seen.open -= 1; }
  }
  globalThis.ImageDecoder = ImageDecoder;
  t.after(() => { delete globalThis.ImageDecoder; });
  return seen;
}

function make(t) {
  const engine = new TriaEngine(32, 32);
  t.after(() => engine.dispose());
  return engine;
}

const model = pngModel([KINDS.rgb, KINDS.rgba, KINDS.small, KINDS["sixteen bits"], KINDS.rgba, KINDS.rgb, KINDS.rgba]);

function plain(t, options) {
  const engine = make(t);
  engine.models.loadGlb(model, options);
  return engine.exportGlb();
}

test("a model whose images the browser decoded is the same model", async (t) => {
  const options = { name: "seven", position: [1, 2, 3], euler: [0, 0.4, 0], scale: 2 };
  const expected = plain(t, options);
  for (const format of ["BGRA", "RGBA"]) {
    const seen = browser(t, { format }), engine = make(t);
    const loaded = await engine.models.loadGlbAsync(model, options);
    assert.equal(engine.scene.get(loaded.root).name, "seven");
    assert.deepEqual(engine.exportGlb(), expected, format);
    assert.deepEqual([seen.decoded, seen.open], [5, 0]);
    assert.ok(seen.together > 1 && seen.together <= 4, `${seen.together} at once`);
  }
});

test("frames without alpha are opaque, whatever is in the fourth byte", async (t) => {
  const opaque = pngModel([KINDS.rgb, KINDS.rgb]), expected = make(t);
  expected.models.loadGlb(opaque);
  for (const formats of [["BGRA", "BGRX"], ["RGBA", "RGBX"]]) {
    const seen = browser(t, { format: formats[0], opaque: formats[1] }), engine = make(t);
    await engine.models.loadGlbAsync(opaque);
    assert.deepEqual(engine.exportGlb(), expected.exportGlb());
    assert.equal(seen.decoded, 2);
  }
});

test("what the browser changes, refuses or gets wrong the engine decodes itself", async (t) => {
  const expected = plain(t);
  for (const [name, kind, decoded] of [
    ["colors go through premultiplied ones", { lossy: true }, 0],
    ["two images are refused", { refuse: n => n < 3 }, 5],
    ["a frame of another size", { odd: 1 }, 5],
    ["a frame of another kind", { format: "I420" }, 0],
  ]) {
    const seen = browser(t, kind), engine = make(t);
    await engine.models.loadGlbAsync(model);
    assert.deepEqual(engine.exportGlb(), expected, name);
    assert.deepEqual([seen.decoded, seen.open], [decoded, 0], name);
  }
});

test("JPEG images go to the browser when asked for, and only then", async (t) => {
  // A head without a picture: the engine cannot read it, so the pixels below are the browser's.
  const head = Buffer.from("ffd8ffc00011080100020003011100021101031101ffda000c03010002110311003f00ffd9", "hex"), [width, height] = [512, 256];
  const jpeg = pngModel([head, KINDS.rgb]), rgba = Uint8Array.from({ length: 4 * width * height }, (_, i) => i % 4 === 3 ? 255 : i % 251);
  const seen = browser(t, { lossy: true }), Png = globalThis.ImageDecoder;
  let refuse = false, given = 0;
  globalThis.ImageDecoder = class {
    constructor(init) {
      if (init.type === "image/png") return new Png(init);
      assert.deepEqual([init.type, init.premultiplyAlpha, init.colorSpaceConversion], ["image/jpeg", "none", "none"]);
    }
    async decode() {
      const copyTo = async (to, { format, layout }) => {
        assert.deepEqual([format, layout], ["RGBA", [{ offset: 0, stride: 4 * width }]]);
        if (refuse) throw new DOMException("no colors", "NotSupportedError");
        given += 1;
        to.set(rgba);
      };
      return { complete: true, image: { format: "I444", displayWidth: width, displayHeight: height, copyTo, close() {} } };
    }
    close() {}
  };
  const engine = make(t), expected = make(t);
  await engine.models.loadGlbAsync(jpeg, { jpeg: "browser" });
  assert.deepEqual([given, seen.decoded], [1, 0], "this browser is not exact with PNG");
  const file = pngModel([png({ width, height, color: 6, rows: Buffer.from(rgba) }), KINDS.rgb]);
  expected.models.loadGlb(file);
  assert.deepEqual(engine.exportGlb(), expected.exportGlb());
  await assert.rejects(engine.models.loadGlbAsync(jpeg), /decoding failed/);
  await assert.rejects(engine.models.loadGlbAsync(jpeg, { jpeg: "engine" }), /decoding failed/);
  refuse = true;
  await assert.rejects(engine.models.loadGlbAsync(jpeg, { jpeg: "browser" }), /decoding failed/);
  assert.throws(() => engine.models.loadGlb(jpeg, { jpeg: "browser" }), /loadGlbAsync/);
  await assert.rejects(engine.models.loadGlbAsync(jpeg, { jpeg: true }), /`jpeg` is of type boolean, expected "engine" or "browser"/);
  assert.equal(given, 1);
});

test("bytes and options belong to the caller again after the call", async (t) => {
  browser(t);
  const engine = make(t), bytes = model.slice(), options = { position: [1, 2, 3] };
  const loading = engine.models.loadGlbAsync(bytes, options);
  bytes.fill(0);
  options.position[0] = 9;
  const { root } = await loading;
  assert.deepEqual([...engine.scene.get(root).transform.position], [1, 2, 3]);
});

test("a wrong file, option or a disposed engine is an error and leaves nothing behind", async (t) => {
  browser(t);
  const engine = make(t), nodes = () => engine.scene.ids().length;
  const error = (work) => { try { work(); } catch (e) { return e.message; } assert.fail("no error"); };
  const junk = new Uint8Array([1, 2, 3, 4, 5]), cut = model.slice(0, 900);
  for (const bytes of [junk, cut]) {
    await assert.rejects(engine.models.loadGlbAsync(bytes), { message: error(() => engine.models.loadGlb(bytes)) });
  }
  await assert.rejects(engine.models.loadGlbAsync(model, { place: 1 }), { message: error(() => engine.models.loadGlb(model, { place: 1 })) });
  assert.equal(nodes(), 0);
  const gone = new TriaEngine(32, 32), loading = gone.models.loadGlbAsync(model);
  gone.dispose();
  await assert.rejects(loading);
});

test("load() lets the browser decode too, and an abort stops it", async (t) => {
  const { fetch } = globalThis;
  globalThis.fetch = async () => new Response(model);
  t.after(() => { globalThis.fetch = fetch; });
  const expected = plain(t, { name: "a.glb" });
  const seen = browser(t), engine = make(t);
  await engine.models.load("https://example.test/a.glb");
  assert.deepEqual(engine.exportGlb(), expected);
  assert.equal(seen.decoded, 5);
  const stop = new AbortController(), other = make(t);
  const late = browser(t, { wait: n => { if (n === 2) stop.abort(new Error("enough")); } });
  await assert.rejects(other.models.load("https://example.test/a.glb", {}, { signal: stop.signal }), { name: "AbortError" });
  await new Promise(done => setTimeout(done, 20));
  assert.equal(other.scene.ids().length, 0);
  assert.ok(late.decoded < 7 && late.open === 0);
});

test("an abort does not wait for the browser, and nothing is decoded after it", async (t) => {
  const { fetch } = globalThis;
  globalThis.fetch = async () => new Response(model);
  t.after(() => { globalThis.fetch = fetch; });
  let release;
  const later = new Promise(done => { release = done; }), stop = new AbortController(), engine = make(t);
  const seen = browser(t, { wait: (n) => { if (n === 4) setTimeout(() => stop.abort(), 1); return later; } });
  await assert.rejects(engine.models.load("https://example.test/a.glb", {}, { signal: stop.signal }), { name: "AbortError" });
  assert.equal(seen.decoded, 4);
  release();
  await new Promise(done => setTimeout(done, 20));
  // The frames that came too late are closed, and the engine still works.
  assert.deepEqual([seen.decoded, seen.open, engine.scene.ids().length], [4, 0, 0]);
  await engine.models.load("https://example.test/a.glb");
  assert.deepEqual(engine.exportGlb(), plain(t, { name: "a.glb" }));
});

test("options that dispose the engine while they are read do no harm", async (t) => {
  browser(t);
  const sly = (engine, key, value) => Object.defineProperty({}, key, { enumerable: true, get() { engine.dispose(); return value; } });
  for (const [key, value] of [["copies", "list"], ["name", "a"], ["position", [1, 2, 3]], ["materialVariant", undefined]]) {
    for (const load of ["loadGlb", "loadGlbAsync"]) {
      const engine = make(t);
      await assert.rejects(async () => engine.models[load](model, sly(engine, key, value)), /disposed|freed/, `${load} ${key}`);
    }
    const engine = make(t), nested = { position: sly(engine, "0", 1) };
    Object.assign(nested.position, { length: 3, 1: 2, 2: 3 });
    await assert.rejects(async () => engine.models.loadGlbAsync(model, nested));
  }
});

test("a name or a switch of another kind leaves nothing behind and runs no code", async (t) => {
  browser(t);
  const engine = make(t), sly = { valueOf() { engine.dispose(); return 1; }, toString() { engine.dispose(); return "x"; } };
  for (const wrong of [{ name: 7 }, { name: sly }, { lights: 1n }, { lights: "no" }, { lights: sly }]) {
    await assert.rejects(engine.models.loadGlbAsync(model, wrong), TypeError);
    for (const copies of ["nodes", "list"]) {
      await assert.rejects(async () => engine.models.loadGlb(model, { ...wrong, copies }), TypeError);
    }
  }
  assert.equal(engine.scene.ids().length, 0);
  await engine.models.loadGlbAsync(model);
  assert.deepEqual(engine.exportGlb(), plain(t));
});

test("without a decoder nothing changes, and each option is read once", async (t) => {
  assert.equal(globalThis.ImageDecoder, undefined);
  const engine = make(t), reads = {}, options = {};
  for (const [key, value] of Object.entries({ name: "model", lights: true, copies: "nodes", materialVariant: undefined, jpeg: "engine" })) {
    Object.defineProperty(options, key, { enumerable: true, get() { reads[key] = (reads[key] ?? 0) + 1; return value; } });
  }
  await engine.models.loadGlbAsync(model, options);
  assert.deepEqual(reads, { name: 1, lights: 1, copies: 1, materialVariant: 1, jpeg: 1 });
  assert.deepEqual(engine.exportGlb(), plain(t));
});
