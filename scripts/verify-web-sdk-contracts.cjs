#!/usr/bin/env node
// Compile the SDK before running. Test with separate software GPU browser profiles.
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile } = require("node:fs/promises");
const { resolve, extname, sep } = require("node:path");

const root = resolve(__dirname, "../packages/tria-web");
async function serve(request, response) {
  const pathname = new URL(request.url, "http://localhost").pathname;
  if (pathname === "/") return response.writeHead(200, { "content-type": "text/html" })
    .end("<!doctype html><canvas width=96 height=96></canvas>");
  const resource = resolve(root, "." + pathname);
  if (!["dist", "wasm"].some(dir => resource.startsWith(resolve(root, dir) + sep))) {
    return response.writeHead(404).end();
  }
  try {
    const content = await readFile(resource);
    const mime = { ".js": "text/javascript", ".wasm": "application/wasm" }[extname(resource)];
    response.writeHead(200, { "content-type": mime || "application/octet-stream" }).end(content);
  } catch { response.writeHead(404).end(); }
}

// Runs in a fresh page whose bindings have not yet been initialized.
async function initialize({ module, sync }) {
  const flavor = module === "gpu" ? "tria_wasm_gpu" : "tria_wasm";
  const bindings = await import("/wasm/" + flavor + ".js");
  const sdk = await import("/dist/" + module + ".js");
  const bytes = await (await fetch("/wasm/" + flavor + "_bg.wasm")).arrayBuffer();
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  const originalFetch = globalThis.fetch;
  let calls = 0;
  globalThis.fetch = () => { calls++; return gate; };
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  try {
    const first = sdk.initTria("/delayed.wasm");
    if (sync) {
      let error;
      try { sdk.initTriaSync(bytes); } catch (e) { error = e; }
      check(/initialization is in progress/.test(error?.message), "sync overwrote pending async");
    } else {
      const second = sdk.initTria("/other.wasm");
      check(first === second && calls === 1, "overlapping async requests were not coalesced");
    }
    release(new Response(bytes, { headers: { "Content-Type": "application/wasm" } }));
    await first;
    const memory = bindings.wasm_memory();
    const e = new sdk.TriaEngine(61, 67);
    try {
      e.scene.addPrimitive("sphere", "sphere", e.materials.create({ baseColor: [1, 0, 0, 1] }));
      await sdk.initTria(bytes);
      sdk.initTriaSync(bytes);
      check(bindings.wasm_memory() === memory, "memory changed after initialization");
      check(e.width === 61 && e.height === 67 && e.scene.ids().length === 1, "live engine replaced");
      return { module, sync, fetches: calls, dimensions: [e.width, e.height], nodes: e.scene.ids().length };
    } finally { if (bindings.wasm_memory() === memory) e.dispose(); }
  } finally {
    globalThis.fetch = originalFetch;
    release?.(new Response(bytes, { headers: { "Content-Type": "application/wasm" } }));
  }
}

async function lifecycle({ backend, offscreen }) {
  const target = offscreen ? new OffscreenCanvas(96, 96) : document.querySelector("canvas");
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  const expect = async (fn, code) => {
    let actual;
    try { await fn(); } catch (e) { actual = e.code; }
    check(actual === code, `expected ${code}; got ${actual ?? "success"}`);
  };
  const wait = async (predicate, description) => {
    const deadline = Date.now() + 30000;
    while (!predicate()) {
      check(Date.now() < deadline, "timeout: " + description);
      await new Promise(r => setTimeout(r, 20));
    }
  };
  const raf = () => new Promise(r => requestAnimationFrame(r));
  const gl = () => target.getContext("webgl2");
  const device = () => target.getContext("webgpu").getConfiguration().device;
  const events = [];
  const sdk = await import("/dist/gpu.js");
  await sdk.initTria();
  const engine = new sdk.TriaEngine(96, 96);
  engine.scene.addPrimitive("sphere", "sphere", engine.materials.create({ baseColor: [1, 0, 0, 1] }));
  const opts = {
    backend, onLost: e => events.push(e.code), onRestored: () => events.push("restored"),
  };
  let a, b, draws = 0;
  const draw = async renderer => {
    const stats = renderer.render(engine);
    check(renderer.backend === backend && stats?.triangles === 528, "sphere did not draw on expected API");
    if (backend === "webgpu") await device().queue.onSubmittedWorkDone();
    else {
      gl().finish();
      check(gl().getError() === gl().NO_ERROR, "WebGL error");
    }
    draws++;
    await raf();
  };
  try {
    await expect(() => sdk.GpuRenderer.create(target, { ...opts, shadowMapSize: 2 ** 32 }), "invalid_options");
    await expect(() => sdk.GpuRenderer.create(target, { ...opts, samples: 2 ** 32 + 1 }), "invalid_options");
    const opening = sdk.GpuRenderer.create(target, opts);
    await expect(() => sdk.GpuRenderer.create(target, opts), "canvas_in_use");
    a = await opening;
    await draw(a);
    await expect(() => sdk.GpuRenderer.create(target, opts), "canvas_in_use");
    const before = [target.width, target.height, a.width, a.height];
    for (const size of [2 ** 32, 2 ** 32 + 64, 0xffffffff]) {
      await expect(() => a.resize(size, 96), "invalid_size");
      await expect(() => a.resize(96, size), "invalid_size");
    }
    check([target.width, target.height, a.width, a.height].join() === before.join(), "invalid resize mutated state");
    await draw(a);
    a.resize(0, 0);
    check(a.render(engine) === null, "zero size must suspend");
    a.resize(96, 80);
    check(target.width === 96 && target.height === 80, "resume size not applied");
    await draw(a);
    a.free();
    b = await sdk.GpuRenderer.create(target, opts);
    a.free();
    await expect(() => a.restore(), "freed");
    await expect(() => sdk.GpuRenderer.create(target, opts), "canvas_in_use");
    await draw(b);

    if (backend === "webgl2") {
      // A real context-loss extension, not a synthetic event.
      const native = gl(), ext = native.getExtension("WEBGL_lose_context");
      check(ext, "WEBGL_lose_context unavailable");
      ext.loseContext();
      await wait(() => b.state === "lost" && native.isContextLost(), "context loss");
      check(b.render(engine) === null, "lost context must skip");
      await new Promise(r => setTimeout(r, 125));
      ext.restoreContext();
      await wait(() => b.state === "ready" && !native.isContextLost(), "context restore");
      check(events.join(",") === "device_lost,restored", "incorrect recovery callbacks " + events.join(","));
      await draw(b);
    }
    return { backend, offscreen, fencedDraws: draws, events };
  } finally { a?.free(); b?.free(); engine.dispose(); }
}

async function main() {
  const server = createServer((req, res) => serve(req, res).catch(() => res.destroy()));
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  const url = "http://127.0.0.1:" + server.address().port;
  const linux = process.platform === "linux";
  const profiles = {
    webgpu: linux ? ["--use-angle=vulkan", "--enable-features=Vulkan", "--use-vulkan=swiftshader", "--disable-vulkan-surface"] : [],
    webgl2: ["--ignore-gpu-blocklist", "--use-gl=angle", "--use-angle=swiftshader"],
  };
  try {
    for (const [backend, flags] of Object.entries(profiles)) {
      const browser = await chromium.launch({
        executablePath: process.env.CHROME_BIN || undefined,
        args: ["--enable-unsafe-webgpu", "--enable-unsafe-swiftshader", ...flags],
      });
      try {
        console.log(JSON.stringify({ browser: browser.version(), backend, flags }));
        const cases = backend === "webgpu"
          ? ["index", "gpu"].flatMap(module => [false, true].map(sync => [initialize, { module, sync }]))
          : [];
        cases.push([lifecycle, { backend, offscreen: false }], [lifecycle, { backend, offscreen: true }]);
        for (const [probe, data] of cases) {
          const context = await browser.newContext();
          let timer;
          try {
            const page = await context.newPage();
            const errors = [];
            page.on("pageerror", e => errors.push(e.message));
            await page.goto(url);
            const result = await Promise.race([
              page.evaluate(probe, data),
              new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("case timeout")), 120000); }),
            ]);
            if (errors.length) throw new Error(errors.join("; "));
            console.log(JSON.stringify({ probe: probe.name, pass: true, ...result }));
          } catch (error) {
            console.error(JSON.stringify({ probe: probe.name, pass: false, ...data, error: error.message }));
            process.exitCode = 1;
          } finally {
            clearTimeout(timer);
            await context.close();
          }
        }
      } finally { await browser.close(); }
    }
  } finally { await new Promise(resolve => server.close(resolve)); }
}
main().catch(err => { console.error(err); process.exitCode = 1; });
