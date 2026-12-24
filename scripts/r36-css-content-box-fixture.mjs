// Test-only R36 actual DOM witness. No GPU renderer or pointer-event conversion.
const W = 128, H = 96, CSS_W = 64, CSS_H = 48, FOV = Math.PI / 3, EYE_Z = 4;

function pixel(bytes, x, y) {
  return Array.from(bytes.subarray(4 * (y * W + x), 4 * (y * W + x + 1)));
}

// Analytic perspective-plane intersection, independent of SDK ray/pick helpers.
function planeAt(px, py) {
  const halfHeight = EYE_Z * Math.tan(FOV / 2);
  return [(px / W * 2 - 1) * halfHeight * W / H,
    (1 - py / H * 2) * halfHeight, 0];
}

const layouts = {
  plain: { boxSizing: "content-box", width: "64px", height: "48px", padding: "0px" },
  padded: { boxSizing: "content-box", width: "64px", height: "48px", padding: "24px 16px" },
  borderBox: { boxSizing: "border-box", width: "102px", height: "102px", padding: "24px 16px" },
  zeroContent: { boxSizing: "content-box", width: "0px", height: "48px", padding: "24px 16px" },
  zeroPlain: { boxSizing: "content-box", width: "0px", height: "48px", padding: "0px" },
};

function makeCanvas(name, css, rgba) {
  const canvas = document.createElement("canvas");
  canvas.id = name;
  canvas.width = W; canvas.height = H;
  Object.assign(canvas.style, { display: "block", margin: "0px", minWidth: "0px",
    minHeight: "0px", border: "3px solid black", ...css });
  document.body.appendChild(canvas);
  // Show the independently rendered CPU reference in every layout. This does
  // not call an SDK blitter or increment its frame count.
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw new Error("actual HTML canvas 2D context unavailable");
  ctx.putImageData(new ImageData(new Uint8ClampedArray(rgba), W, H), 0, 0);
  return { canvas, ctx, pixels: Array.from(ctx.getImageData(0, 0, W, H).data) };
}

function layoutReport(canvas) {
  const s = canvas.ownerDocument.defaultView.getComputedStyle(canvas);
  const b = canvas.getBoundingClientRect();
  return { actualCanvas: canvas instanceof HTMLCanvasElement, connected: canvas.isConnected,
    physical: [canvas.width, canvas.height], client: [canvas.clientWidth, canvas.clientHeight],
    offset: [canvas.offsetWidth, canvas.offsetHeight], rect: [b.width, b.height],
    boxSizing: s.boxSizing, width: s.width, height: s.height,
    padding: [s.paddingLeft, s.paddingRight, s.paddingTop, s.paddingBottom],
    border: [s.borderLeftWidth, s.borderRightWidth, s.borderTopWidth, s.borderBottomWidth],
    transform: s.transform };
}

export async function runQueries(entry) {
  if (!["cpu", "asset-module"].includes(entry)) throw new Error("invalid entry");
  const mod = await import(entry === "cpu" ? "/dist/index.js" : "/dist/gpu.js");
  await mod.initTria();
  const engine = new mod.TriaEngine(W, H);
  const canvases = {};
  try {
    document.body.style.margin = "0px";
    engine.camera.lookAt({ eye: [0, 0, EYE_Z], target: [0, 0, 0], up: [0, 1, 0],
      fovY: FOV, near: 0.1, far: 10 });
    engine.setClearColor([0, 0, 0, 1]);
    engine.postProcess.set({ toneMap: "linear" });
    const geometry = engine.geometries.create({
      positions: [-0.32, -0.32, 0, 0.32, -0.32, 0, 0, 0.32, 0], indices: [0, 1, 2],
    });
    const colors = [[1, 0, 0, 1], [0, 1, 0, 1], [0, 0, 1, 1]];
    const names = ["red-center", "green-old-right-edge", "blue-old-zero-content"];
    // Three separated, ordinary triangles. The green and blue triangles
    // intentionally make wrong in-bounds/zero-content picks nonvacuous.
    const positions = [[0, 0, 0], planeAt(85.5, 24.5), planeAt(0.5, 24.5)];
    const ids = names.map((name, i) => engine.scene.addMesh(name, geometry,
      engine.materials.create({ unlit: true, doubleSided: true, baseColor: colors[i] }),
      { position: positions[i] }));
    const initialFrame = engine.telemetry().frame_count;
    const rgba = new Uint8Array(engine.renderCpu());
    for (const [name, css] of Object.entries(layouts)) canvases[name] = makeCanvas(name, css, rgba);
    const snapshot = () => ({
      frame: engine.telemetry().frame_count, nodes: engine.telemetry().nodes,
      viewport: [engine.width, engine.height], sceneIds: engine.scene.ids(),
      matrices: ids.map(id => Array.from(engine.scene.worldMatrix(id))),
      camera: engine.camera.get(), up: engine.camera.getUp(),
      sceneJson: engine.exportSceneJson(),
    });
    const before = snapshot();
    // Independent direct NDC rays and native physical-pixel picks. No CSS
    // helper participates in these expected values.
    const direct = {
      centerRay: engine.camera.ray(0, 0),
      oldPaddedRay: engine.camera.ray(CSS_W / 2 / 96 * 2 - 1, 1 - CSS_H / 2 / 96 * 2),
      oldZeroRay: engine.camera.ray(-1, 1 - CSS_H / 2 / 96 * 2),
      outsideRay: engine.camera.ray(-8 / CSS_W * 2 - 1, 1 - 60 / CSS_H * 2),
      centerPhysicalRay: engine.camera.rayAt(64, 48),
      centerPick: engine.pickPixel(64, 48),
      wrongCenterPick: engine.pickPixel(42, 24),
      wrongRightPick: engine.pickPixel(85, 24),
      wrongZeroPick: engine.pickPixel(0, 24),
      rightOutsidePick: engine.pickPixel(128, 48),
      pixels: { center: pixel(rgba, 64, 48), wrongCenter: pixel(rgba, 42, 24),
        wrongRight: pixel(rgba, 85, 24), wrongZero: pixel(rgba, 0, 24), corner: pixel(rgba, 0, 95) },
    };
    const queries = {};
    for (const name of Object.keys(layouts)) {
      const element = canvases[name].canvas;
      queries[name] = {
        centerRay: engine.camera.rayAt(32, 24, element),
        centerPick: engine.pickPixel(32, 24, element),
        rightPick: engine.pickPixel(64, 24, element),
        zeroRay: engine.camera.rayAt(0, 24, element),
        zeroPick: engine.pickPixel(0, 24, element),
        outsideRay: engine.camera.rayAt(-8, 60, element),
        leftOutsidePick: engine.pickPixel(-0.1, 24, element),
        bottomOutsidePick: engine.pickPixel(32, 96, element),
      };
    }
    const afterQueries = snapshot();
    const afterRgba = new Uint8Array(engine.renderCpu());
    const afterRender = snapshot();
    return {
      schema: 1, entry, scope: { windowType: typeof window, documentType: typeof document,
        secureContext: isSecureContext, href: location.href, devicePixelRatio,
        moduleVersion: engine.telemetry().version },
      ids, names, positions, geometry, initialFrame, before, afterQueries, afterRender,
      layouts: Object.fromEntries(Object.entries(canvases).map(([name, { canvas }]) => [name, layoutReport(canvas)])),
      direct, queries,
      rgba: { before: Array.from(rgba), after: Array.from(afterRgba),
        ...Object.fromEntries(Object.entries(canvases).map(([name, { pixels }]) => ["canvas-" + name, pixels])) },
    };
  } finally {
    for (const { canvas } of Object.values(canvases)) canvas.remove();
    engine.dispose();
  }
}
