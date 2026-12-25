// R35 test-only genuine dedicated module Worker, CPU 2D OffscreenCanvas.
const entry = new URL(self.location.href).searchParams.get("entry");
const result = {
  entry, ok: false, phase: "scope", phases: [],
  scope: {
    workerScope: typeof WorkerGlobalScope !== "undefined" && globalThis instanceof WorkerGlobalScope,
    dedicatedScope: typeof DedicatedWorkerGlobalScope !== "undefined" && globalThis instanceof DedicatedWorkerGlobalScope,
    documentType: typeof document, windowType: typeof window,
    href: self.location.href, secureContext: self.isSecureContext,
    offscreenType: typeof OffscreenCanvas, imageDataType: typeof ImageData,
  },
};
let engine;
const expect = (condition, message) => { if (!condition) throw Error(message); };
try {
  expect(entry === "cpu" || entry === "asset-module", "unknown CPU entry");
  expect(result.scope.workerScope && result.scope.dedicatedScope, "not a genuine dedicated worker");
  expect(result.scope.documentType === "undefined" && result.scope.windowType === "undefined", "unexpected Window DOM");
  expect(result.scope.secureContext, "worker loopback not secure");
  expect(typeof OffscreenCanvas === "function" && typeof ImageData === "function", "2D worker API unavailable");

  result.phase = "native-2d";
  // Independent actual native OffscreenCanvas capability, not the SDK canvas.
  const native = new OffscreenCanvas(1, 1), ctx = native.getContext("2d");
  expect(ctx !== null, "native worker 2D context unavailable");
  ctx.putImageData(new ImageData(new Uint8ClampedArray([17, 34, 51, 255]), 1, 1), 0, 0);
  const nativeRgba = Array.from(ctx.getImageData(0, 0, 1, 1).data);
  expect(nativeRgba.join(",") === "17,34,51,255", "native worker 2D pixel mismatch");
  result.native2d = { rgba: nativeRgba, actualCanvas: ctx.canvas === native, width: native.width, height: native.height };

  result.phase = "initialize-sdk";
  const sdk = await import(entry === "cpu" ? "/dist/index.js" : "/dist/gpu.js");
  await sdk.initTria();
  result.scope.moduleVersion = sdk.version();
  engine = new sdk.TriaEngine(64, 48);
  engine.setClearColor([0, 0, 0, 1]);
  engine.postProcess.set({ toneMap: "linear" });
  engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  const geometry = engine.geometries.create({
    positions: [-1, -1, 0, 1, -1, 0, 0, 1, 0],
  });
  const paint = engine.materials.create({ baseColor: [1, 0, 0, 1], unlit: true, doubleSided: true });
  const node = engine.scene.addMesh("visible triangle", geometry, paint);
  result.bounds = engine.scene.worldBounds(node);
  result.node = engine.scene.getName(node);
  // Do NOT preacquire the SDK's 2D context. renderToCanvas must admit it.
  const canvas = new OffscreenCanvas(1, 1);
  let context;
  function draw(name, color) {
    result.phase = name;
    const beforeCanvas = [canvas.width, canvas.height], size = [engine.width, engine.height];
    const before = engine.telemetry().frame_count;
    const reference = new Uint8Array(engine.renderCpu());
    const afterReference = engine.telemetry().frame_count;
    engine.renderToCanvas(canvas);
    const afterBlit = engine.telemetry().frame_count;
    const acquired = canvas.getContext("2d");
    expect(acquired !== null && acquired.canvas === canvas, "SDK worker 2D canvas unavailable after blit");
    const sameContext = context === undefined || context === acquired;
    context = acquired;
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
    result.phases.push({
      name, color, beforeCanvas, size, afterCanvas: [canvas.width, canvas.height],
      before, afterReference, afterBlit, sameContext, actualCanvas: context.canvas === canvas,
      nodes: engine.telemetry().nodes, reference: Array.from(reference), pixels: Array.from(pixels),
    });
  }
  draw("first-red", "red");
  draw("repeat-red", "red");
  engine.materials.update(paint, { baseColor: [0, 0, 1, 1] });
  draw("same-size-blue", "blue");
  engine.resize(72, 40);
  draw("resized-blue", "blue");
  result.phase = "finished";
  result.ok = true;
} catch (error) {
  result.error = { name: String(error?.name), message: String(error?.message ?? error).slice(0, 2048) };
} finally {
  try { engine?.dispose(); } catch (error) {
    result.ok = false;
    result.cleanupError = { name: String(error?.name), message: String(error?.message ?? error).slice(0, 2048) };
  }
  self.postMessage(result);
}
