// R35 test-only actual dedicated-worker CPU OffscreenCanvas runtime.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile, writeFile, mkdir, readdir } = require("node:fs/promises");
const { resolve, sep, extname } = require("node:path");
const { verifyPackage, digest } = require("./r35-cpu-offscreen-package.cjs");

const ENTRIES = ["cpu", "asset-module"];
const PHASES = [
  ["first-red", "red", [1, 1], [64, 48]],
  ["repeat-red", "red", [64, 48], [64, 48]],
  ["same-size-blue", "blue", [64, 48], [64, 48]],
  ["resized-blue", "blue", [64, 48], [72, 40]],
];
function bounded(promise, ms, name) {
  let timeout;
  return Promise.race([promise, new Promise((_, reject) => {
    timeout = setTimeout(() => reject(Error(name + " timed out")), ms);
  })]).finally(() => clearTimeout(timeout));
}
function errorInfo(error) {
  return { name: String(error?.name), message: String(error?.message ?? error).slice(0, 4096) };
}
function byteArray(array) {
  assert.ok(Array.isArray(array) && array.every(v => Number.isInteger(v) && v >= 0 && v <= 255),
    "invalid received RGBA bytes");
  return Buffer.from(array);
}
function pixels(bytes, [w, h]) {
  assert.equal(bytes.length, w * h * 4, "wrong RGBA extent");
  const center = 4 * (Math.floor(h / 2) * w + Math.floor(w / 2));
  let nonblank = 0;
  for (let i = 0; i < bytes.length; i += 4) {
    assert.equal(bytes[i + 3], 255, "opaque fixture alpha");
    if (bytes[i] || bytes[i + 1] || bytes[i + 2]) nonblank++;
  }
  return { bytes: bytes.length, sha256: digest(bytes), center: [...bytes.subarray(center, center + 4)],
    corner: [...bytes.subarray(0, 4)], nonblank };
}

async function saveCase(evidence, entry, value, requests) {
  const { phases, ...rest } = value;
  const row = { ...rest, requests, phases: [] };
  for (const phase of phases || []) {
    assert.ok(PHASES.some(p => p[0] === phase.name), "unknown phase name in actual reply");
    const { reference, pixels: actual, ...meta } = phase;
    const witness = { ...meta };
    row.phases.push(witness);
    try {
      const ref = byteArray(reference), got = byteArray(actual);
      const stem = entry + "-" + phase.name;
      await writeFile(resolve(evidence, stem + "-reference.rgba"), ref);
      await writeFile(resolve(evidence, stem + "-canvas.rgba"), got);
      witness.rawReference = { bytes: ref.length, sha256: digest(ref) };
      witness.rawCanvas = { bytes: got.length, sha256: digest(got) };
      witness.reference = pixels(ref, phase.size);
      witness.canvas = pixels(got, phase.afterCanvas);
      witness.equalBytes = ref.equals(got);
    } catch (error) {
      // Keep any actual raw bytes and phase metadata even on invalid extent,
      // opacity, missing data or other unexpected witness; never call it green.
      witness.validationError = errorInfo(error);
    }
  }
  return row;
}

function requireCase(row, entry, origin) {
  const s = row.scope;
  assert.equal(row.entry, entry);
  assert.equal(s.workerScope, true);
  assert.equal(s.dedicatedScope, true);
  assert.equal(s.documentType, "undefined");
  assert.equal(s.windowType, "undefined");
  assert.equal(s.secureContext, true);
  assert.equal(s.offscreenType, "function");
  assert.equal(s.imageDataType, "function");
  assert.equal(s.href, origin + "/worker/offscreen-cpu-worker.mjs?entry=" + entry);
  assert.deepEqual(row.native2d, { rgba: [17, 34, 51, 255], actualCanvas: true, width: 1, height: 1 });
  assert.equal(row.ok, true, "SDK worker runtime not verified: " + JSON.stringify(row.error || row.cleanupError));
  assert.ok(!row.error && !row.cleanupError);
  assert.equal(row.phase, "finished");
  assert.equal(s.moduleVersion, "1.0.0");
  assert.equal(row.node, "visible triangle");
  assert.deepEqual(row.bounds.min, [-1, -1, 0]);
  assert.deepEqual(row.bounds.max, [1, 1, 0]);
  assert.equal(row.phases.length, PHASES.length);
  let previous;
  for (let i = 0; i < row.phases.length; i++) {
    const r = row.phases[i], [name, color, beforeCanvas, size] = PHASES[i];
    assert.ok(!r.validationError, "invalid phase bytes: " + JSON.stringify(r.validationError));
    assert.equal(r.name, name);
    assert.equal(r.color, color);
    assert.deepEqual(r.beforeCanvas, beforeCanvas);
    assert.deepEqual(r.size, size);
    assert.deepEqual(r.afterCanvas, size);
    assert.equal(r.actualCanvas, true);
    assert.equal(r.sameContext, true, "actual worker 2D context identity retained");
    assert.equal(r.nodes, 1, "exactly the authored triangle node");
    assert.ok(Number.isInteger(r.before) && r.before >= 0);
    assert.equal(r.afterReference, r.before + 1, "CPU oracle exactly one frame");
    assert.equal(r.afterBlit, r.afterReference + 1, "CPU canvas blit exactly one frame");
    if (previous) assert.equal(r.before, previous.afterBlit, "unexpected extra frame before this case");
    assert.equal(r.equalBytes, true, "real OffscreenCanvas readback differs from CPU oracle");
    assert.deepEqual(r.reference, r.canvas);
    assert.deepEqual(r.canvas.center, color === "red" ? [255, 0, 0, 255] : [0, 0, 255, 255]);
    assert.deepEqual(r.canvas.corner, [0, 0, 0, 255]);
    assert.ok(r.canvas.nonblank > 0 && r.canvas.nonblank < size[0] * size[1]);
    previous = r;
  }
  const [red, repeat, blue, resize] = row.phases;
  assert.equal(red.canvas.sha256, repeat.canvas.sha256, "deterministic same-size repeat");
  assert.notEqual(repeat.canvas.sha256, blue.canvas.sha256, "same-size color edit must not leave stale pixels");
  assert.notEqual(blue.canvas.sha256, resize.canvas.sha256);
  // Actual server routing, not inferred import names.
  const urls = row.requests.map(r => r.url);
  assert.ok(row.requests.every(r => r.method === "GET"));
  assert.ok(urls.includes("/worker/offscreen-cpu-worker.mjs?entry=" + entry));
  const suffix = entry === "cpu" ? "" : "_gpu", other = entry === "cpu" ? "_gpu" : "";
  assert.ok(urls.includes("/dist/" + (entry === "cpu" ? "index.js" : "gpu.js")));
  assert.ok(urls.includes("/wasm/tria_wasm" + suffix + "_bg.wasm"));
  assert.ok(!urls.includes("/wasm/tria_wasm" + other + "_bg.wasm"));
}

async function main() {
  assert.ok(process.env.TRIA_PACKAGE_DIR, "explicit audited installed package required");
  assert.ok(process.env.TRIA_OFFSCREEN_WORKER_EVIDENCE_DIR, "new evidence directory required");
  const evidence = resolve(process.env.TRIA_OFFSCREEN_WORKER_EVIDENCE_DIR);
  await mkdir(evidence, { recursive: true });
  assert.deepEqual(await readdir(evidence), [], "worker evidence directory must be empty");
  const report = { schema: 1, status: "INCOMPLETE_OR_UNSUPPORTED", pass: false,
    scope: "Actual genuine dedicated Chromium module workers with CPU 2D OffscreenCanvas in both installed entry modules. No GPU renderer, visible DOM transfer, external asset or performance claim.",
    cases: [], requests: [], pageErrors: [] };
  let browser, server, page;
  try {
    const pkg = verifyPackage(process.env.TRIA_PACKAGE_DIR);
    report.package = pkg.identity;
    const fixture = await readFile(resolve(__dirname, "worker-cpu-offscreen-fixture.mjs"));
    report.fixture = { bytes: fixture.length, sha256: digest(fixture) };
    // Read-only same-origin package server, no downloads or network primitives patched.
    server = createServer(async (req, res) => {
      report.requests.push({ method: req.method, url: req.url });
      const send = (status, type, body) => res.writeHead(status, {
        "Content-Type": type, "Cache-Control": "no-store",
      }).end(body);
      if (req.method !== "GET") return send(405, "text/plain", "GET only");
      const url = new URL(req.url, "http://localhost");
      const path = url.pathname;
      if (path === "/main/") return send(200, "text/html", "<!doctype html><title>R35 dedicated worker CPU OffscreenCanvas</title>");
      if (path === "/worker/offscreen-cpu-worker.mjs") return send(200, "text/javascript", fixture);
      const f = resolve(pkg.root, "." + path);
      if (!["dist", "wasm"].some(d => f.startsWith(resolve(pkg.root, d) + sep))) {
        return send(404, "text/plain", "not a fixture file");
      }
      try {
        return send(200, extname(f) === ".wasm" ? "application/wasm" : "text/javascript", await readFile(f));
      } catch { return send(404, "text/plain", "missing audited package file"); }
    });
    await new Promise((resolve, reject) => {
      server.once("error", reject);
      server.listen(0, "127.0.0.1", resolve);
    });
    report.origin = "http://127.0.0.1:" + server.address().port;
    browser = await chromium.launch({ headless: true });
    report.browser = browser.version();
    report.node = process.version;
    page = await browser.newPage();
    page.on("pageerror", e => report.pageErrors.push(errorInfo(e)));
    await page.goto(report.origin + "/main/", { timeout: 15000 });
    for (const entry of ENTRIES) {
      const offset = report.requests.length;
      let row;
      try {
        const value = await bounded(page.evaluate(async entry => {
          const worker = new Worker("/worker/offscreen-cpu-worker.mjs?entry=" + entry, { type: "module" });
          try {
            return await new Promise((resolve, reject) => {
              worker.addEventListener("message", event => resolve(event.data), { once: true });
              worker.addEventListener("error", event => reject(Error(event.message)), { once: true });
              worker.addEventListener("messageerror", () => reject(Error("worker messageerror")), { once: true });
            });
          } finally { worker.terminate(); }
        }, entry), 45000, entry + " actual dedicated worker");
        row = await saveCase(evidence, entry, value, report.requests.slice(offset));
        requireCase(row, entry, report.origin);
        row.verified = true;
      } catch (error) {
        row ??= { entry, requests: report.requests.slice(offset) };
        row.verified = false;
        row.validationError = errorInfo(error);
      }
      report.cases.push(row);
      await writeFile(resolve(evidence, entry + "-case.json"), JSON.stringify(row, null, 2) + "\n");
      console.log("CPU_OFFSCREEN_WORKER_CASE " + JSON.stringify({ entry, verified: row.verified, phase: row.phase, error: row.error || row.validationError }));
    }
    assert.deepEqual(report.pageErrors, [], "unexpected page errors");
    assert.ok(report.requests.every(r => r.method === "GET" && (r.url === "/main/" || r.url === "/favicon.ico"
      || r.url.startsWith("/dist/") || r.url.startsWith("/wasm/") || r.url.startsWith("/worker/offscreen-cpu-worker.mjs?entry="))),
    "unexpected fixture server traffic");
    if (report.cases.length === 2 && report.cases.every(r => r.verified)) {
      report.status = "WORKER_CPU_OFFSCREEN_RUNTIME_SUPPORTED";
      report.pass = true;
    }
  } catch (error) {
    report.error = errorInfo(error);
  } finally {
    try { await browser?.close(); } catch (error) {
      report.cleanupError = errorInfo(error);
      report.pass = false;
      report.status = "INCOMPLETE_OR_UNSUPPORTED";
    }
    if (server) await new Promise(resolve => server.close(resolve));
    await writeFile(resolve(evidence, "report.json"), JSON.stringify(report, null, 2) + "\n");
    console.log(JSON.stringify({ status: report.status, pass: report.pass, browser: report.browser, error: report.error }));
  }
  process.exitCode = report.pass ? 0 : 1;
}
main().catch(error => { console.error(error); process.exitCode = 1; });
