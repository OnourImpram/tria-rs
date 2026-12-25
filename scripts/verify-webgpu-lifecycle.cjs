#!/usr/bin/env node
// Build packages/tria-web/dist with tsc before running. Only serves the local SDK.
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile } = require("node:fs/promises");
const { resolve, extname, sep } = require("node:path");

const root = resolve(__dirname, "../packages/tria-web");
const selected = process.argv.slice(2);
const cases = ["raw", "manual", "auto", "budget", "churn", "handover"];
if (selected.some(name => !cases.includes(name))) {
  throw new Error("Known cases: " + cases.join(", "));
}
const run = ["raw", ...new Set((selected.length ? selected : cases).filter(c => c !== "raw"))];
const profiles = {
  "linux-vulkan": ["--use-angle=vulkan", "--enable-features=Vulkan", "--use-vulkan=swiftshader", "--disable-vulkan-surface"],
  "angle-swiftshader": ["--ignore-gpu-blocklist", "--use-gl=angle", "--use-angle=swiftshader"],
  default: [],
};
const profile = process.env.TRIA_GPU_PROFILE || (process.platform === "linux" ? "linux-vulkan" : "default");
if (!Object.hasOwn(profiles, profile)) throw new Error("Unknown TRIA_GPU_PROFILE: " + profile);

async function serve(req, res) {
  const pathname = new URL(req.url, "http://localhost").pathname;
  if (pathname === "/") return res.writeHead(200, { "content-type": "text/html" })
    .end("<!doctype html><canvas width=96 height=96></canvas>");
  const resource = resolve(root, "." + pathname);
  if (!["dist", "wasm"].some(dir => resource.startsWith(resolve(root, dir) + sep))) {
    return res.writeHead(404).end();
  }
  try {
    const content = await readFile(resource);
    const mime = { ".js": "text/javascript", ".wasm": "application/wasm" }[extname(resource)];
    res.writeHead(200, { "content-type": mime || "application/octet-stream" }).end(content);
  } catch { res.writeHead(404).end(); }
}

// Playwright serializes this function into a fresh browser context for each case.
async function probe(name) {
  const canvas = document.querySelector("canvas");
  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
  const nextFrame = () => new Promise(resolve => requestAnimationFrame(resolve));
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  const wait = async (test, label) => {
    const deadline = Date.now() + 30000;
    while (!test()) {
      check(Date.now() < deadline, "Timeout waiting for " + label);
      await delay(16);
    }
  };
  let fenced = 0;
  const fence = async device => { await device.queue.onSubmittedWorkDone(); fenced++; };
  // A successful adapter/device/buffer is not evidence that this compositor can present.
  if (name === "raw") {
    const adapter = await navigator.gpu?.requestAdapter({ powerPreference: "high-performance" });
    check(adapter, "No native WebGPU adapter");
    const device = await adapter.requestDevice();
    const ctx = canvas.getContext("webgpu");
    try {
      ctx.configure({ device, format: navigator.gpu.getPreferredCanvasFormat() });
      for (let i = 0; i < 70; i++) {
        const encoder = device.createCommandEncoder();
        const pass = encoder.beginRenderPass({ colorAttachments: [{
          view: ctx.getCurrentTexture().createView(), clearValue: { r: 1, g: 0, b: 0, a: 1 },
          loadOp: "clear", storeOp: "store",
        }] });
        pass.end();
        device.queue.submit([encoder.finish()]);
        await fence(device);
        await nextFrame();
      }
      return { fenced };
    } finally { device.destroy(); }
  }

  const { initTria, TriaEngine, GpuRenderer } = await import("/dist/gpu.js");
  await initTria();
  const engine = new TriaEngine(96, 96);
  engine.scene.addPrimitive("sphere", "sphere", engine.materials.create({ baseColor: [1, 0, 0, 1] }));
  const events = [];
  const options = {
    backend: "webgpu", samples: name === "manual" ? 4 : 1, autoRestore: name !== "manual",
    onLost: e => events.push("lost:" + e.code), onRestored: () => events.push("restored"),
  };
  const device = () => canvas.getContext("webgpu").getConfiguration().device;
  const draw = async (renderer, expectedDevice) => {
    check(renderer.backend === "webgpu", "Incorrect backend");
    check(device() === expectedDevice, "Canvas bound to a different device");
    const stats = renderer.render(engine);
    check(stats?.triangles === 528 && stats.drawCalls === 1, "Sphere did not draw");
    await fence(expectedDevice);
  };
  const lose = async d => {
    d.destroy();
    await d.lost;
    // Let the Wasm loss listener finish before asking the public API about the loss.
    await nextFrame();
  };
  let a, b, release, originalRequest;
  try {
    if (name === "churn") {
      for (let i = 0; i < 4; i++) {
        a = await GpuRenderer.create(canvas, options);
        const d = device();
        await draw(a, d);
        a.free();
        await d.lost;
        a.free();
        check(a.state === "freed", "Renderer remained live after free");
        let code;
        try { a.render(engine); } catch (e) { code = e.code; }
        check(code === "freed", "Use-after-free not reported");
      }
    } else if (name === "handover") {
      a = await GpuRenderer.create(canvas, options);
      const first = device();
      await draw(a, first);
      await lose(first);
      // Force a valid schedule without simulating a device: hold only the next request.
      const gate = new Promise(resolve => { release = resolve; });
      let entered = false;
      originalRequest = GPUAdapter.prototype.requestDevice;
      GPUAdapter.prototype.requestDevice = async function (...args) {
        GPUAdapter.prototype.requestDevice = originalRequest;
        entered = true;
        await gate;
        return originalRequest.apply(this, args);
      };
      check(a.render(engine) === null, "Expected auto restore to begin");
      const pending = a.restore().then(() => "unexpected success", e => e.code);
      await wait(() => entered, "A's pending device");
      a.free();
      b = await GpuRenderer.create(canvas, options);
      const second = device();
      await draw(b, second);
      release();
      check(await pending === "freed", "Freed owner resolved its restore");
      await draw(b, second);
      await nextFrame();
      await draw(b, second);
    } else {
      a = await GpuRenderer.create(canvas, options);
      await draw(a, device());
      const losses = name === "budget" ? 4 : 1;
      for (let i = 0; i < losses; i++) {
        const old = device();
        await lose(old);
        if (name === "manual" || i === 3) {
          let code;
          try { a.render(engine); } catch (e) { code = e.code; }
          check(code === "device_lost" && a.state === "lost", "Manual loss/limit not reported");
          await a.restore();
        } else {
          check(a.render(engine) === null, "Auto restore did not skip the lost frame");
          await wait(() => a.state === "ready", "automatic recovery");
        }
        check(device() !== old, "Recovery reused the released device");
        await draw(a, device());
      }
      check(events.join(",") === Array(losses).fill("lost:device_lost,restored").join(","),
        "Unexpected callback order: " + events.join(","));
      if (name !== "budget") for (let i = 0; i < 65; i++) { await draw(a, device()); await nextFrame(); }
    }
    return { fenced, events };
  } finally {
    if (originalRequest) GPUAdapter.prototype.requestDevice = originalRequest;
    release?.();
    b?.free();
    a?.free();
    engine.dispose();
  }
}

async function main() {
  const server = createServer((req, res) => serve(req, res).catch(() => res.destroy()));
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  let browser;
  let current = "startup";
  try {
    browser = await chromium.launch({
      executablePath: process.env.CHROME_BIN || undefined,
      args: ["--enable-unsafe-webgpu", "--enable-unsafe-swiftshader", ...profiles[profile]],
    });
    console.log(JSON.stringify({ browser: browser.version(), profile, cases: run }));
    for (const name of run) {
      current = name;
      const context = await browser.newContext();
      let timer;
      try {
        const page = await context.newPage();
        const errors = [];
        page.on("pageerror", err => errors.push(err.message));
        await page.goto("http://127.0.0.1:" + server.address().port);
        const result = await Promise.race([
          page.evaluate(probe, name),
          new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("case timeout")), 120000); }),
        ]);
        if (errors.length) throw new Error(errors.join("; "));
        console.log(JSON.stringify({ case: name, pass: true, ...result }));
      } finally {
        clearTimeout(timer);
        await context.close();
      }
    }
  } catch (error) {
    console.error(JSON.stringify({ case: current, pass: false, error: error.message }));
    if (current === "raw") console.error("Native canvas control failed before loading Tria; inspect the compositor, driver and browser profile.");
    process.exitCode = 1;
  } finally {
    await browser?.close();
    await new Promise(resolve => server.close(resolve));
  }
}
main().catch(err => { console.error(err); process.exitCode = 1; });
