// Opt-in test-only R34 witness. Uses actual browser mouse input and installed
// Web SDK CPU engines. No GPU renderer, synthetic pointer events or browser APIs patched.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile, readdir, writeFile, mkdir } = require("node:fs/promises");
const { resolve, sep, extname } = require("node:path");
const { createHash } = require("node:crypto");

const REFERENCE = {
  commit: "24bcced9a118e8e28f3cd8eefd10a0324347a1a2",
  tree: "c4ba52bca66eb2f57af3b8b81946d25cc8683bb2",
  controlsBlob: "0f6169e43a378f4930d2d4b83b1a8b753a88917e",
  distControlsSha256: "de4355f5a564800a32411db0c71988fbc015aed3f7d173dad2397994525cf150",
  freshRun: 51647747491,
  freshJob: 159645814208,
  artifactId: 17792872916,
  archiveSha256: "e636013a08206adc908f42e8d46971948d88214a2d3dfaf32c6d4a3ea0493e99",
  npmSha256: "fd756c096b89a607ae0a689325fb3ad2f7065285c8616d94dcd60bd25fd1f52b",
  unchangedPackageFiles: {
    "package.json": "ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840",
    "dist/engine.js": "7d58b9798217934494758f5256777d3e35fcf3c799718f231f4a83ceac9289e9",
    "dist/index.js": "cd94d5ce8d3df85d4ca290e903635651459d07a5a7f2cb41a64e4a75fa9fc04c",
    "dist/gpu.js": "fda1983dc956e7414a80be13c0336918514c9c6add4f5b646ab797174e7a8dcb",
    "wasm/BUILD_BINDING.json": "2adf1bd4358a617d0fbc9b1489eb1b7e9b276a96b82f32765c1470e1deab16ab",
    "wasm/SOURCES.sha256": "81e5efde9bb011dafaa1c85f1c92095ba35db70e0dc698283edaec3d6ac39668",
    "wasm/tria_wasm.js": "40ffdfd499f22586b2088a3028cee028ffccdcbdc07a38c0d02e217b3d2d4ad9",
    "wasm/tria_wasm_gpu.js": "c938dc7f33949289566c3df1d8243172cd66d61714181de359d963a40f69a968",
  },
  bindingInputs: "dd03a5b72f237ad8c376a58390e271397328e5e03300a2e2916a34c0cbe413ad",
  cpuWasm: "43d1be13dd688b937d9d43fbc760100e744972b5bd1a2bd188bbfce2fc59b01c",
  assetWasm: "c825ab6a4617e99fede9172f04ef06f9be6e634094f2bb8101b647296d98bac2",
};
const hash = b => createHash("sha256").update(b).digest("hex");
const point = { A: [100, 90], B: [330, 90] };
const cases = ["rejected-replacement-normal-up", "explicit-dispose",
  "different-element-replacement", "same-element-replacement", "engine-dispose"];
const entries = ["cpu", "asset-module"];
const HTML = '<!doctype html><html><head><meta charset="utf-8"><title>Orbit capture witness</title>'
  + '<style>body{margin:0}div{position:absolute;top:20px;width:160px;height:160px;'
  + 'user-select:none;background:#b7c8d1}#A{left:20px;touch-action:pan-y}'
  + '#B{left:250px;touch-action:pan-x;background:#e4bb98}</style></head><body>'
  + '<div id="A" style="touch-action:pan-y"></div><div id="B" style="touch-action:pan-x"></div></body></html>';

function bounded(promise, ms, label) {
  let timer;
  return Promise.race([promise, new Promise((_, reject) => {
    timer = setTimeout(() => reject(Error(label + " timed out")), ms);
  })]).finally(() => clearTimeout(timer));
}
function errorInfo(error) {
  return {name: String(error?.name), message: String(error?.message ?? error).slice(0, 4096)};
}

// Executed in the actual Window only. All pointer events come from page.mouse;
// observers are passive. Public SDK APIs only, no capture API interception.
async function setup(entry) {
  const sdk = await import(entry === "cpu" ? "/dist/index.js" : "/dist/gpu.js");
  await sdk.initTria();
  const elements = { A: document.getElementById("A"), B: document.getElementById("B") };
  const trace = [];
  const hit = (x, y) => document.elementFromPoint(x, y)?.id || null;
  const observe = event => {
    trace.push({
      type: event.type, id: event.pointerId, pointerType: event.pointerType,
      trusted: event.isTrusted, buttons: event.buttons, x: event.clientX, y: event.clientY,
      target: event.target?.id || null, hit: hit(event.clientX, event.clientY),
      captures: { A: elements.A.hasPointerCapture(event.pointerId), B: elements.B.hasPointerCapture(event.pointerId) },
    });
  };
  for (const type of ["pointerdown", "pointermove", "pointerup", "pointercancel",
    "gotpointercapture", "lostpointercapture"]) {
    document.addEventListener(type, observe, { capture: true, passive: true });
  }
  let engine, old, current, disposed = false;
  const create = target => {
    engine = new sdk.TriaEngine(64, 64);
    disposed = false;
    engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
    old = current = engine.camera.orbit(elements[target], { smoothing: 0 });
  };
  const capture = id => ({ A: elements.A.hasPointerCapture(id), B: elements.B.hasPointerCapture(id) });
  const style = () => ({ A: elements.A.style.touchAction, B: elements.B.style.touchAction });
  const camera = () => disposed ? null : engine.camera.get();
  const snapshot = id => ({ captures: capture(id), styles: style(), camera: camera(), events: trace.length });
  const step = () => {
    if (disposed) throw Error("test attempted camera update after disposal");
    const before = engine.camera.get(), changed = engine.update(1 / 60), after = engine.camera.get();
    const drained = engine.update(1 / 60), settled = engine.camera.get();
    return { before, changed, after, drained, settled };
  };
  create("A");
  window.orbitProbe = {
    trace, snapshot, step,
    rejectReplacement() {
      try {
        engine.camera.orbit(elements.B, { smoothing: 0, minDistance: 5, maxDistance: 1 });
        return { rejected: false };
      } catch (e) {
        return { rejected: true, error: { name: String(e?.name), message: String(e?.message ?? e) } };
      }
    },
    detach(kind) {
      if (kind === "explicit-dispose") {
        current.dispose();
        current.dispose();
        current = null;
      } else if (kind === "different-element-replacement" || kind === "same-element-replacement") {
        current = engine.camera.orbit(elements[kind === "same-element-replacement" ? "A" : "B"], { smoothing: 0 });
        old.dispose(); // stale wrapper cannot stop the new control
        old.dispose();
      } else if (kind === "engine-dispose") {
        engine.dispose();
        disposed = true;
        // Do not invoke any old wrapper/native API after engine disposal.
        current = null;
      } else throw Error("unknown detach case");
    },
    fresh(target) {
      if (disposed) create(target); // new independent engine, never access old native engine
      else if (current === null) current = engine.camera.orbit(elements[target], { smoothing: 0 });
      else if (current.element !== elements[target]) current = engine.camera.orbit(elements[target], { smoothing: 0 });
    },
    finish() {
      if (!disposed) {
        engine.dispose();
        disposed = true;
      }
      return style();
    },
  };
  return {
    moduleVersion: sdk.version(), secureContext: window.isSecureContext,
    hidden: document.hidden, body: { A: hit(100, 90), B: hit(330, 90) },
    styles: style(), camera: camera(),
  };
}

function validateStep(step, shouldMove, label, allowRestingReconstruction = false) {
  assert.equal(step.changed, shouldMove, label + " native update outcome");
  assert.equal(step.drained, false, label + " pending motion did not drain");
  assert.deepEqual(step.settled, step.after, label + " pose changed after drain");
  const distance = (a, b) => Math.hypot(...a.map((v, i) => v - b[i]));
  for (const pose of [step.before, step.after, step.settled]) {
    assert.ok([...pose.eye, ...pose.target, pose.fovY, pose.near, pose.far].every(Number.isFinite));
  }
  if (shouldMove) {
    assert.ok(distance(step.before.eye, step.after.eye) > 0.01, label + " camera did not actually move");
  } else if (allowRestingReconstruction) {
    // A successful new native orbit rebuilds spherical coordinates from the
    // previous f32 camera; its first resting update can round the eye slightly.
    // This tolerance is NOT used for pointer capture/retarget or motion flags.
    assert.ok(distance(step.before.eye, step.after.eye) <= 2e-5, label + " unowned drag changed eye");
    assert.deepEqual(step.before.target, step.after.target);
    for (const key of ["fovY", "near", "far"]) assert.equal(step.before[key], step.after[key]);
  } else assert.deepEqual(step.after, step.before, label + " unowned movement changed camera");
}
function oneEvent(rows, type, predicate, label) {
  const found = rows.filter(x => x.type === type && predicate(x));
  assert.equal(found.length, 1, label + " expected one " + type);
  return found[0];
}
function validMouseRows(rows, id) {
  assert.ok(rows.length > 0);
  assert.ok(rows.every(e => e.trusted === true && e.pointerType === "mouse" && e.id === id
    && Number.isFinite(e.x) && Number.isFinite(e.y)), "unexpected synthetic or foreign pointer event");
}
function captureState(snapshot, a, b, label) {
  assert.deepEqual(snapshot.captures, { A: a, B: b }, label);
}
function noLost(rows) {
  assert.equal(rows.filter(e => e.type === "lostpointercapture").length, 0);
}
function lostOn(rows, id, target) {
  return oneEvent(rows, "lostpointercapture", e => e.id === id && e.target === target, "actual lost capture");
}

// Pure classification of the guarded held-pointer target. It cannot turn a
// wrong hit, synthetic events, missing movement or mixed result into a red.
function heldOutcome(immediate, afterMove, events, id) {
  validMouseRows(events, id);
  const move = oneEvent(events, "pointermove", e => e.hit === "B" && e.buttons === 1, "held cross-element move");
  assert.equal(move.x, point.B[0]);
  assert.equal(move.y, point.B[1]);
  const lost = events.filter(e => e.type === "lostpointercapture");
  const common = !immediate.captures.B && !afterMove.captures.B
    && !move.captures.B && events.every(e => e.type !== "pointerup" && e.type !== "pointerdown" && e.type !== "pointercancel")
    && events.every(e => e.type === "pointermove" || e.type === "lostpointercapture");
  if (!common) return "unexpected";
  if (immediate.captures.A && afterMove.captures.A && move.captures.A &&
      move.target === "A" && lost.length === 0) return "retained-old-capture";
  if (!immediate.captures.A && !afterMove.captures.A && !move.captures.A &&
      move.target === "B" && lost.length === 1 && lost[0].target === "A" &&
      events.indexOf(lost[0]) < events.indexOf(move)) return "released-before-up";
  return "unexpected";
}

async function runCase(browser, origin, entry, name, row) {
  const page = await browser.newPage({ viewport: { width: 480, height: 240 }, deviceScaleFactor: 1, isMobile: false, hasTouch: false });
  let held = false;
  const pageErrors = [], requestUrls = [];
  page.on("pageerror", e => pageErrors.push(errorInfo(e)));
  page.on("request", req => requestUrls.push(req.url()));
  const evaluate = (fn, arg) => bounded(page.evaluate(fn, arg), 15000, entry + ":" + name + " evaluate");
  const events = (offset = 0) => evaluate(n => window.orbitProbe.trace.slice(n), offset);
  const snapshot = id => evaluate(id => window.orbitProbe.snapshot(id), id);
  const step = () => evaluate(() => window.orbitProbe.step());
  const move = (x, y) => bounded(page.mouse.move(x, y), 5000, "actual pointer move");
  const down = async () => {
    held = true;
    await bounded(page.mouse.down({ button: "left" }), 5000, "actual pointer down");
  };
  const up = async () => {
    await bounded(page.mouse.up({ button: "left" }), 5000, "actual pointer up");
    held = false;
  };
  const assertStyles = (snap, a, b, label) => assert.deepEqual(snap.styles, { A: a, B: b }, label);
  async function beginDrag(target, label, witness) {
    const [x, y] = point[target];
    await move(x, y);
    const offset = (await events()).length;
    await down();
    const beforeMove = await events(offset);
    const start = oneEvent(beforeMove, "pointerdown", e => e.target === target && e.buttons === 1, label);
    assert.ok(Number.isInteger(start.id) && start.id >= 0);
    const id = start.id;
    const justDown = await snapshot(id);
    await move(x + 16, y + 7);
    const after = await snapshot(id), rows = await events(offset);
    const captured = oneEvent(rows, "gotpointercapture", e => e.target === target, label);
    const moved = oneEvent(rows, "pointermove", e => e.target === target && e.buttons === 1, label);
    validMouseRows(rows, id);
    const observedStart = oneEvent(rows, "pointerdown", e => e.target === target && e.buttons === 1, label);
    assert.deepEqual(observedStart, start);
    assert.ok(rows.indexOf(observedStart) < rows.indexOf(captured) && rows.indexOf(captured) < rows.indexOf(moved));
    assert.equal(start.hit, target);
    assert.equal(moved.hit, target);
    assert.equal(moved.captures[target], true);
    captureState(justDown, target === "A", target === "B", label + " capture requested");
    captureState(after, target === "A", target === "B", label + " capture established");
    noLost(rows);
    const update = await step();
    Object.assign(witness, { id, target, offset, justDown, after, rows, update });
    validateStep(update, true, label);
    return id;
  }
  async function normalUp(id, captureTarget, label, witness, expectLoss = true) {
    const offset = (await events()).length;
    await up();
    // A subsequent genuine movement also processes pending capture changes.
    const [x, y] = point.B;
    await move(x + 3, y + 2);
    const after = await snapshot(id), rows = await events(offset);
    validMouseRows(rows, id);
    const released = oneEvent(rows, "pointerup", e => e.buttons === 0, label);
    assert.equal(released.target, captureTarget);
    if (expectLoss) {
      const lost = lostOn(rows, id, captureTarget);
      assert.equal(rows.filter(e => e.type === "lostpointercapture").length, 1);
      assert.ok(rows.indexOf(released) < rows.indexOf(lost));
    } else noLost(rows);
    captureState(after, false, false, label + " both captures released");
    Object.assign(witness, { offset, rows, after, expectLoss, captureTarget });
  }

  try {
    await page.goto(origin + "/", { waitUntil: "load", timeout: 10000 });
    row.scope = await evaluate(setup, entry);
    assert.equal(row.scope.moduleVersion, "1.0.0");
    assert.equal(row.scope.secureContext, true);
    assert.equal(row.scope.hidden, false);
    assert.deepEqual(row.scope.body, { A: "A", B: "B" });
    assert.deepEqual(row.scope.styles, { A: "none", B: "pan-x" });
    row.initial = {};
    const id = await beginDrag("A", "initial drag", row.initial);
    const prior = row.initial.update.after;

    if (name === "rejected-replacement-normal-up") {
      row.rejection = await evaluate(() => window.orbitProbe.rejectReplacement());
      assert.equal(row.rejection.rejected, true);
      assert.match(row.rejection.error.message, /minDistance <= maxDistance/);
      row.immediate = await snapshot(id);
      captureState(row.immediate, true, false, "rejected start preserved live capture");
      assertStyles(row.immediate, "none", "pan-x", "rejected start preserved styles");
      assert.deepEqual(row.immediate.camera, prior);
      await move(...point.B);
      row.cross = { after: await snapshot(id), events: await events(row.initial.after.events) };
      assert.equal(heldOutcome(row.immediate, row.cross.after, row.cross.events, id), "retained-old-capture");
      row.cross.update = await step();
      validateStep(row.cross.update, true, "rejected replacement old drag");
      row.up = {};
      await normalUp(id, "A", "normal active-control mouseup", row.up);
      row.outcome = "healthy-rejected-replacement";
      row.freshTarget = "B";
    } else {
      await evaluate(kind => window.orbitProbe.detach(kind), name);
      row.immediate = await snapshot(id);
      const same = name === "same-element-replacement";
      const different = name === "different-element-replacement";
      assertStyles(row.immediate, same ? "none" : "pan-y", different ? "none" : "pan-x", "successful detach styles");
      if (name === "engine-dispose") assert.equal(row.immediate.camera, null);
      else assert.deepEqual(row.immediate.camera, prior);

      await move(...point.B);
      // Include any capture event emitted synchronously by detach (no loss is
      // allowed to disappear between the action and its immediate snapshot).
      row.cross = { after: await snapshot(id), events: await events(row.initial.after.events) };
      // Initial camera steps dispatch no pointer events; this slice is exactly
      // post-drag detach + real cross-element move, before mouseup.
      row.outcome = heldOutcome(row.immediate, row.cross.after, row.cross.events, id);
      assert.notEqual(row.outcome, "unexpected", "unclassified held-pointer outcome");
      if (name === "engine-dispose") assert.equal(row.cross.after.camera, null);
      else {
        row.cross.update = await step();
        validateStep(row.cross.update, false, "detached drag must not move camera", same || different);
      }
      row.up = {};
      await normalUp(id, row.outcome === "retained-old-capture" ? "A" : "B",
        "target held pointer cleanup", row.up, row.outcome === "retained-old-capture");
      row.freshTarget = same ? "A" : "B";
    }

    await evaluate(target => window.orbitProbe.fresh(target), row.freshTarget);
    row.beforeFresh = await snapshot(id);
    captureState(row.beforeFresh, false, false, "fresh controller begins without pending capture");
    assertStyles(row.beforeFresh, row.freshTarget === "A" ? "none" : "pan-y",
      row.freshTarget === "B" ? "none" : "pan-x", "fresh controller style");
    row.fresh = {};
    const freshId = await beginDrag(row.freshTarget, "new drag after teardown/normal up", row.fresh);
    row.freshUp = {};
    await normalUp(freshId, row.freshTarget, "fresh drag mouseup", row.freshUp);
    row.finalStyles = await evaluate(() => window.orbitProbe.finish());
    assert.deepEqual(row.finalStyles, { A: "pan-y", B: "pan-x" }, "finish restores both original styles");
    row.completed = true;
  } finally {
    if (held) {
      try { await up(); } catch (e) { row.cleanupError = errorInfo(e); }
    }
    try { row.rawTrace = await events(); } catch (e) { row.traceError = errorInfo(e); }
    try { await evaluate(() => window.orbitProbe?.finish()); } catch (e) { row.disposeError = errorInfo(e); }
    row.pageErrors = pageErrors;
    row.requests = requestUrls;
    await page.close();
  }
  assert.deepEqual(row.pageErrors, []);
  assert.ok(row.requests.every(url => url.startsWith(origin + "/")), "unexpected external request");
  assert.ok(row.requests.includes(origin + "/dist/controls.js"), "missing actual control module request");
  const suffix = entry === "cpu" ? "" : "_gpu", other = entry === "cpu" ? "_gpu" : "";
  assert.ok(row.requests.includes(origin + "/wasm/tria_wasm" + suffix + "_bg.wasm"), "missing actual chosen module request");
  assert.ok(!row.requests.includes(origin + "/wasm/tria_wasm" + other + "_bg.wasm"), "unexpected other WASM module");
  assert.ok(row.rawTrace.every(e => e.trusted && e.pointerType === "mouse"), "non-native pointer observer row");
  assert.ok(!row.cleanupError && !row.traceError && !row.disposeError, "cleanup/trace incomplete");
}

function classify(rows) {
  if (rows.length !== entries.length * cases.length || rows.some(row => !row.completed || row.error ||
      row.cleanupError || row.traceError || row.disposeError || row.pageErrors?.length)) return "INCOMPLETE_OR_UNEXPECTED";
  assert.deepEqual(rows.map(r => [r.entry, r.name]), entries.flatMap(entry => cases.map(name => [entry, name])));
  const controls = rows.filter(r => r.name === cases[0]);
  assert.ok(controls.every(r => r.outcome === "healthy-rejected-replacement"));
  const targets = rows.filter(r => r.name !== cases[0]);
  if (targets.every(r => r.outcome === "retained-old-capture")) return "OBSERVED_ORBIT_CAPTURE_RETAINED";
  if (targets.every(r => r.outcome === "released-before-up")) return "ORBIT_CAPTURE_RELEASED";
  return "MIXED_OR_UNEXPECTED";
}

async function main() {
  const root = resolve(process.env.TRIA_PACKAGE_DIR || "");
  assert.ok(process.env.TRIA_PACKAGE_DIR, "TRIA_PACKAGE_DIR must be the audited installed package");
  assert.ok(process.env.TRIA_ORBIT_CAPTURE_EVIDENCE_DIR, "choose a new evidence directory");
  const evidence = resolve(process.env.TRIA_ORBIT_CAPTURE_EVIDENCE_DIR);
  await mkdir(evidence, { recursive: true });
  assert.deepEqual(await readdir(evidence), [], "capture evidence directory must be empty");
  const report = {
    schema: 1, status: "INCOMPLETE_OR_UNEXPECTED", pass: false, reference: REFERENCE,
    scope: "Actual Chromium mouse capture and CPU camera movement in the base and asset-enabled SDKs. No GPU renderer, synthetic event, touch device, performance or security claim.",
    rows: [], files: {}, serverRequests: [],
  };
  let browser, server;
  try {
    for (const path of ["package.json", "src/controls.ts", "dist/controls.js", "dist/engine.js",
      "dist/index.js", "dist/gpu.js", "wasm/BUILD_BINDING.json", "wasm/SOURCES.sha256",
      "wasm/tria_wasm.js", "wasm/tria_wasm_gpu.js", "wasm/tria_wasm_bg.wasm", "wasm/tria_wasm_gpu_bg.wasm"]) {
      const bytes = await readFile(resolve(root, path));
      report.files[path] = { bytes: bytes.length, sha256: hash(bytes) };
    }
    for (const [path, expected] of Object.entries(REFERENCE.unchangedPackageFiles)) {
      assert.equal(report.files[path].sha256, expected, "unchanged " + path);
    }
    const controls = await readFile(resolve(root, "src/controls.ts"));
    const expectedControlsBlob = process.env.TRIA_ORBIT_CONTROLS_BLOB || REFERENCE.controlsBlob;
    const expectedDistControlsSha256 = process.env.TRIA_ORBIT_DIST_CONTROLS_SHA256 || REFERENCE.distControlsSha256;
    // The baseline pair is fixed. A corrected source must supply both new
    // exact identities from its independently audited isolated TS emission.
    if (expectedControlsBlob === REFERENCE.controlsBlob) {
      assert.equal(expectedDistControlsSha256, REFERENCE.distControlsSha256);
    } else {
      assert.notEqual(expectedDistControlsSha256, REFERENCE.distControlsSha256);
    }
    assert.match(expectedControlsBlob, /^[0-9a-f]{40}$/);
    assert.match(expectedDistControlsSha256, /^[0-9a-f]{64}$/, "pin the audited emitted controls.js before running");
    const sourceBlob = createHash("sha1").update("blob " + controls.length + "\0").update(controls).digest("hex");
    assert.equal(sourceBlob, expectedControlsBlob);
    assert.equal(report.files["dist/controls.js"].sha256, expectedDistControlsSha256);
    report.controlsIdentity = { sourceBlob, expectedControlsBlob, expectedDistControlsSha256 };
    const binding = JSON.parse(await readFile(resolve(root, "wasm/BUILD_BINDING.json"), "utf8"));
    assert.equal(binding.schema, "tria-build-input-binding-v1");
    assert.equal(binding.kind, "web");
    assert.equal(binding.mode, "fresh_build");
    assert.equal(binding.inputs.sha256, REFERENCE.bindingInputs);
    assert.equal(Object.keys(binding.inputs.files).length, 208);
    assert.equal(Object.keys(binding.outputs).length, 11);
    assert.equal(report.files["wasm/tria_wasm_bg.wasm"].sha256, REFERENCE.cpuWasm);
    assert.equal(report.files["wasm/tria_wasm_gpu_bg.wasm"].sha256, REFERENCE.assetWasm);
    for (const name of ["tria_wasm.js", "tria_wasm_gpu.js", "tria_wasm_bg.wasm", "tria_wasm_gpu_bg.wasm"]) {
      assert.equal(report.files["wasm/" + name].sha256, binding.outputs["packages/tria-web/wasm/" + name]);
    }
    assert.equal(JSON.parse(await readFile(resolve(root, "package.json"), "utf8")).name, "@tria-rs/web");
    // Caller must bind exact original package / corrected TS-only output
    // separately. The two immutable Wasm modules must match this R33 reference.
    server = createServer(async (req, res) => {
      report.serverRequests.push({ method: req.method, url: req.url });
      const send = (status, type, body) => res.writeHead(status, { "Content-Type": type, "Cache-Control": "no-store" }).end(body);
      if (req.method !== "GET") return send(405, "text/plain", "GET only");
      const path = new URL(req.url, "http://localhost").pathname;
      if (path === "/") return send(200, "text/html", HTML);
      const f = resolve(root, "." + path);
      if (!["dist", "wasm"].some(x => f.startsWith(resolve(root, x) + sep))) return send(404, "text/plain", "not a fixture");
      try {
        const type = extname(f) === ".wasm" ? "application/wasm" : "text/javascript";
        return send(200, type, await readFile(f));
      } catch { return send(404, "text/plain", "missing audited package file"); }
    });
    await new Promise((resolve, reject) => {
      server.once("error", reject);
      server.listen(0, "127.0.0.1", resolve);
    });
    const origin = "http://127.0.0.1:" + server.address().port;
    report.origin = origin;
    browser = await chromium.launch({ headless: true });
    report.browser = browser.version();
    report.node = process.version;
    for (const entry of entries) {
      for (const name of cases) {
        const row = { entry, name, completed: false };
        report.rows.push(row);
        try { await runCase(browser, origin, entry, name, row); }
        catch (e) { row.error = errorInfo(e); }
        console.log("ORBIT_CAPTURE_CASE " + JSON.stringify({ entry, name, completed: row.completed, outcome: row.outcome, error: row.error }));
        await writeFile(resolve(evidence, entry + "-" + name + ".json"), JSON.stringify(row, null, 2) + "\n");
      }
    }
    report.status = classify(report.rows);
    report.pass = report.status === "ORBIT_CAPTURE_RELEASED";
  } catch (error) {
    report.error = errorInfo(error);
  } finally {
    try { await browser?.close(); } catch (e) { report.browserCloseError = errorInfo(e); }
    if (server) await new Promise(resolve => server.close(resolve));
    if (report.browserCloseError) { report.pass = false; report.status = "INCOMPLETE_OR_UNEXPECTED"; }
    await writeFile(resolve(evidence, "report.json"), JSON.stringify(report, null, 2) + "\n");
    console.log(report.status);
    console.log(JSON.stringify({ status: report.status, pass: report.pass, browser: report.browser,
      cases: report.rows.length, error: report.error }));
  }
  process.exitCode = report.pass ? 0 : 1;
}
main().catch(e => { console.error(e); process.exitCode = 1; });
