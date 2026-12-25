#!/usr/bin/env node
// Paired browser evidence: build both SDK dist directories with the same tsc.
// Usage: node scripts/verify-web-texture-realms.cjs BASE_PACKAGE FIXED_PACKAGE [--preflight]
// The only differing emitted JavaScript may be dist/images.js; WASM and glue
// must be byte-identical. --preflight checks inputs without using a browser.
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { createServer } = require("node:http");
const { readFile, readdir } = require("node:fs/promises");
const { resolve, extname, sep } = require("node:path");

const preflight = process.argv.includes("--preflight");
const args = process.argv.slice(2).filter(x => x !== "--preflight");
assert(args.length === 2, "supply baseline and fixed package directories");
const roots = { baseline: resolve(args[0]), fixed: resolve(args[1]) };
const hash = async file => createHash("sha256").update(await readFile(file)).digest("hex");

async function checkInputs() {
  const wasm = {};
  for (const flavor of ["tria_wasm", "tria_wasm_gpu"]) {
    for (const file of [`${flavor}.js`, `${flavor}_bg.wasm`]) {
      const before = await hash(resolve(roots.baseline, "wasm", file));
      assert.equal(await hash(resolve(roots.fixed, "wasm", file)), before, `different WASM/glue: ${file}`);
      wasm[file] = before;
    }
  }
  const distNames = async root => (await readdir(resolve(root, "dist"))).filter(n => n.endsWith(".js")).sort();
  const names = await distNames(roots.baseline);
  assert.deepEqual(await distNames(roots.fixed), names, "different dist file inventory");
  assert(names.includes("images.js"), "SDK dist/images.js is missing");
  const changed = [];
  const images = {};
  for (const name of names) {
    const before = await hash(resolve(roots.baseline, "dist", name));
    const after = await hash(resolve(roots.fixed, "dist", name));
    if (before !== after) changed.push(name);
    if (name === "images.js") Object.assign(images, { baseline: before, fixed: after });
  }
  assert.deepEqual(changed, ["images.js"], "the paired wrappers must differ only in images.js");
  return { wasm, images, unchangedDistJs: names.length - 1 };
}

async function serve(req, res) {
  const pathname = new URL(req.url, "http://localhost").pathname;
  if (pathname === "/" || pathname === "/iframe") {
    return res.writeHead(200, { "Content-Type": "text/html" }).end("<!doctype html><html><body></body></html>");
  }
  const match = /^\/(baseline|fixed)\/(dist|wasm)\/(.+)$/.exec(pathname);
  if (!match) return res.writeHead(404).end();
  const directory = resolve(roots[match[1]], match[2]);
  const file = resolve(directory, match[3]);
  if (!file.startsWith(directory + sep)) return res.writeHead(404).end();
  try {
    const content = await readFile(file);
    const mime = { ".js": "text/javascript", ".wasm": "application/wasm" }[extname(file)];
    res.writeHead(200, { "Content-Type": mime || "application/octet-stream" }).end(content);
  } catch { res.writeHead(404).end(); }
}

// This runs in Chromium, not Node or a stand-in DOM. The same-origin iframe
// has its own actual ImageData and typed-array constructors.
async function probe({ variant, module }) {
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  const equal = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
  const expectedRejection = variant === "baseline";
  const sdk = await import(`/${variant}/dist/${module}.js`);
  await sdk.initTria();
  const iframe = document.createElement("iframe");
  const loaded = new Promise((resolve, reject) => {
    iframe.addEventListener("load", resolve, { once: true });
    iframe.addEventListener("error", reject, { once: true });
  });
  iframe.src = "/iframe";
  document.body.append(iframe);
  await loaded;
  const realm = iframe.contentWindow;
  check(realm && realm.Uint8Array !== Uint8Array && realm.ImageData !== ImageData, "no distinct same-origin realm");
  const e = new sdk.TriaEngine(32, 32);
  try {
    const red = [255, 0, 0, 255], green = [0, 255, 0, 255];
    const greenPair = [...green, ...green];
    const local = (values, width = 1) => ({ width, height: 1, data: Uint8Array.from(values) });
    const source = (kind, values, width) => {
      if (kind === "ImageData") {
        // A genuine browser ImageData, with the iframe's actual clamped bytes.
        const image = new realm.ImageData(new realm.Uint8ClampedArray(values), width, 1);
        check(image instanceof realm.ImageData && !(image instanceof ImageData), "not foreign ImageData");
        check(image.data instanceof realm.Uint8ClampedArray && !(image.data instanceof Uint8ClampedArray), "not foreign ImageData bytes");
        return image;
      }
      const storage = new realm[kind]([29, 41, 73, 255, ...values, 11, 17, 19, 255]);
      const data = storage.subarray(4, 4 + values.length);
      check(ArrayBuffer.isView(data) && data instanceof realm[kind] && !(data instanceof globalThis[kind]), "not a foreign typed view");
      check(data.byteOffset === 4 && data.byteLength === values.length && data.buffer.byteLength === values.length + 8, "wrong subarray layout");
      return { width, height: 1, data };
    };
    const center = (16 * 32 + 16) * 4;
    const sample = frame => [...frame.subarray(center, center + 4)];
    const target = e.textures.create(local(red), { filter: "nearest" });
    const greenReference = e.textures.create(local(greenPair, 2), { filter: "nearest" });
    e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
    const material = e.materials.create({ unlit: true, texture: target });
    const quad = e.geometries.create({
      positions: [-1,-1,0,1,-1,0,1,1,0,-1,1,0],
      indices: [0,1,2,0,2,3], uvs: [0,0,1,0,1,1,0,1],
    });
    e.scene.addMesh("image", quad, material);
    const redFrame = e.renderCpu();
    check(equal(sample(redFrame), red), "local red control wrong");
    e.materials.update(material, { texture: greenReference });
    const greenFrame = e.renderCpu();
    check(equal(sample(greenFrame), green), "local green control wrong");
    e.materials.update(material, { texture: target });

    let nextId = greenReference + 1;
    const cases = [];
    const attempt = fn => { try { return { result: fn() }; } catch (e) { return { error: e }; } };
    const checkTypeError = failure => check(
      failure.error instanceof TypeError && /not a Uint8Array or Uint8ClampedArray/.test(failure.error.message),
      "expected exact foreign-view TypeError, got " + (failure.error?.message || "success"),
    );
    for (const kind of ["ImageData", "Uint8Array", "Uint8ClampedArray"]) {
      const creation = attempt(() => e.textures.create(source(kind, red, 1), { filter: "nearest" }));
      if (expectedRejection) {
        checkTypeError(creation);
        check(equal(e.renderCpu(), redFrame), "rejected create changed live pixels");
        cases.push({ kind, operation: "create", rejected: creation.error.message });
      } else {
        check(!creation.error && creation.result === nextId++, "foreign create rejected or wrong id: " + creation.error?.message);
        check(equal(e.textures.size(creation.result), [1,1]), "foreign create size wrong");
        e.materials.update(material, { texture: creation.result });
        const frame = e.renderCpu();
        check(equal(frame, redFrame), "foreign create differs from local reference");
        cases.push({ kind, operation: "create", rgba: sample(frame) });
        e.materials.update(material, { texture: target });
        e.textures.remove(creation.result);
      }

      const update = attempt(() => e.textures.update(target, source(kind, greenPair, 2)));
      const frame = e.renderCpu();
      if (expectedRejection) {
        checkTypeError(update);
        check(equal(frame, redFrame) && equal(e.textures.size(target), [1,1]), "rejected update changed texture");
        cases.push({ kind, operation: "update", rejected: update.error.message });
      } else {
        check(!update.error && update.result === e.textures, "foreign update rejected: " + update.error?.message);
        check(equal(frame, greenFrame) && equal(e.textures.size(target), [2,1]), "foreign update differs from local reference");
        cases.push({ kind, operation: "update", rgba: sample(frame) });
      }
      e.textures.update(target, local(red));
      check(equal(e.renderCpu(), redFrame), "local reset failed");
    }

    const malformed = source("Uint8Array", greenPair, 2);
    malformed.width = 1;
    const fake = Object.defineProperty(new realm.Int8Array(4), Symbol.toStringTag, { value: "Uint8Array" });
    for (const [label, input, errorPattern] of [
      ["wrong layout", malformed, expectedRejection ? /not a Uint8Array/ : /has 8 bytes, expected 4/],
      ["wrong brand", { width: 1, height: 1, data: fake }, /not a Uint8Array/],
    ]) {
      for (const [operation, invoke] of [
        ["create", () => e.textures.create(input)],
        ["update", () => e.textures.update(target, input)],
      ]) {
        const failure = attempt(invoke);
        check(failure.error instanceof TypeError && errorPattern.test(failure.error.message), label + ": " + (failure.error?.message || "success"));
        check(equal(e.renderCpu(), redFrame) && equal(e.textures.size(target), [1,1]), label + " changed live texture");
        cases.push({ kind: label, operation, rejected: failure.error.message });
      }
    }
    check(e.textures.create(local(red)) === nextId, "rejected creates consumed an ID");
    return { variant, module, renderer: "CPU readback", separateIframeRealm: true, cases };
  } finally { e.dispose(); iframe.remove(); }
}

async function main() {
  const evidence = await checkInputs();
  console.log(JSON.stringify({ preflight: true, ...evidence }));
  if (preflight) return;
  const { chromium } = require("playwright");
  const server = createServer((req, res) => serve(req, res).catch(() => res.destroy()));
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  try {
    const browser = await chromium.launch({ executablePath: process.env.CHROME_BIN || undefined });
    try {
      console.log(JSON.stringify({ browser: browser.version(), test: "same-origin iframe texture bytes" }));
      for (const variant of ["baseline", "fixed"]) for (const module of ["index", "gpu"]) {
        const context = await browser.newContext();
        let timer;
        try {
          const page = await context.newPage();
          const errors = [];
          page.on("pageerror", e => errors.push(e.message));
          await page.goto("http://127.0.0.1:" + server.address().port);
          const result = await Promise.race([
            page.evaluate(probe, { variant, module }),
            new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("case timeout")), 30000); }),
          ]);
          assert.deepEqual(errors, [], "uncaught browser errors");
          console.log(JSON.stringify({ pass: true, ...result }));
        } catch (err) {
          console.error(JSON.stringify({ pass: false, variant, module, error: err.message }));
          process.exitCode = 1;
        } finally { clearTimeout(timer); await context.close(); }
      }
    } finally { await browser.close(); }
  } finally { await new Promise(resolve => server.close(resolve)); }
}
main().catch(err => { console.error(err); process.exitCode = 1; });
