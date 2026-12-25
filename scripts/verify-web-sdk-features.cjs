#!/usr/bin/env node
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile } = require("node:fs/promises");
const { mkdirSync } = require("node:fs");
const {sdkFeatureBackends,sdkFeatureLaunchOptions}=require("./browser-launch.cjs");
const { resolve, extname, sep } = require("node:path");
// Build dist first. The optional override serves another locally built SDK read-only.
const root = resolve(process.env.TRIA_PACKAGE_DIR || resolve(__dirname, "../packages/tria-web"));
const controlOnly = process.argv.includes("--linear-control");

async function setup({ backend, controlOnly }) {
  const sdk = await import("/dist/gpu.js");
  await sdk.initTria();
  const e = new sdk.TriaEngine(64, 64);
  e.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
  e.setClearColor([0, 0, 0, 1]);
  const canvas = document.querySelector("canvas");
  const renderer = await sdk.GpuRenderer.create(canvas, { backend, samples: 1, autoRestore: false });
  if (renderer.backend !== backend) throw Error("unexpected GPU backend " + renderer.backend);
  const pixels = { width: 2, height: 1, data: new Uint8Array([255, 0, 0, 255, 0, 0, 255, 255]) };
  const geometry = e.geometries.create({ positions: [-1,-1,0,1,-1,0,0,1,0], uvs: [0.4,0.5,0.4,0.5,0.4,0.5] });
  const linear = e.textures.create(pixels, { wrapU: "clamp" });
  const material = e.materials.create({ unlit: true, texture: linear });
  const left = e.scene.addMesh("linear", geometry, material, { position: [-0.85,0,0], scale: 0.6 });
  let nearest, right;
  if (!controlOnly) {
    nearest = e.textures.create(pixels, { filter: "nearest", wrapU: "clamp" });
    right = e.scene.addMesh("nearest", geometry, e.materials.create({ unlit: true, texture: nearest }),
      { position: [0.85,0,0], scale: 0.6 });
  }
  const samplePosition = x => {
    const p = e.camera.toScreen([x, 0, 0]);
    return [Math.floor(p.x), Math.floor(p.y)];
  };
  const samples = [samplePosition(-0.85), samplePosition(0.85)];
  const draw = async () => {
    const stats = renderer.render(e);
    if (!stats) throw Error("render skipped");
    if (backend === "webgpu") await canvas.getContext("webgpu").getConfiguration().device.queue.onSubmittedWorkDone();
    else {
      const gl = canvas.getContext("webgl2");
      gl.finish();
      if (gl.getError() !== gl.NO_ERROR) throw Error("WebGL draw error");
    }
    await new Promise(r => requestAnimationFrame(r));
    return stats;
  };
  let line, sprite;
  globalThis.fixture = {
    draw, samples,
    apply(stage) {
      if (stage === "blue") e.geometries.update(geometry, { uvs: [0.6,0.5,0.6,0.5,0.6,0.5] });
      if (stage === "green") {
        e.geometries.update(geometry, { uvs: [0.4,0.5,0.4,0.5,0.4,0.5] });
        e.textures.update(nearest, { width: 3, height: 1, data: new Uint8Array([255,0,0,255,0,255,0,255,0,0,255,255]) });
        if (e.textures.size(nearest).join() !== "3,1") throw Error("update failed");
      }
      if (stage === "midpoint") e.geometries.update(geometry, { uvs: [0.5,0.5,0.5,0.5,0.5,0.5] });
      if (stage === "line") {
        e.scene.remove(left); e.scene.remove(right);
        const mesh = e.geometries.create({ topology: "lines", positions: [-9,0,0,9,0,0] });
        const mat = e.materials.create({ baseColor: [1,0,0], unlit: true, line: { width: 8, units: "pixels" } });
        line = e.scene.addMesh("line", mesh, mat);
        return this.checkPick(line);
      }
      if (stage === "sprite") {
        e.scene.remove(line);
        const mat = e.materials.create({ baseColor: [0,1,0], unlit: true, point: { size: [12,12], units: "pixels" } });
        sprite = e.scene.addPrimitive("sprite", "point", mat);
        return this.checkPick(sprite);
      }
    },
    checkPick(id) {
      const before = e.telemetry().frame_count;
      const hit = e.pickPixel(32,32);
      if (hit?.nodeId !== id || hit.primitive.kind !== "flatTriangle" || hit.depth < 0 || hit.depth >= 1) throw Error("wrong geometric source");
      if (e.pickPixel(32,15) !== null) throw Error("outside flat coverage hit");
      if (e.telemetry().frame_count !== before) throw Error("pickPixel secretly rendered");
      return { nodeId: hit.nodeId, kind: hit.primitive.kind, depth: hit.depth, frameCount: before };
    },
    free() { renderer.free(); e.dispose(); },
  };
  return samples;
}

async function readPixels(page, coords, outputPath) {
  const png = await page.locator("canvas").screenshot(outputPath ? {path:outputPath} : {});
  return page.evaluate(async ({ png, coords }) => {
    const bytes = Uint8Array.from(atob(png), c => c.charCodeAt(0));
    const image = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
    const ctx = new OffscreenCanvas(image.width, image.height).getContext("2d");
    ctx.drawImage(image, 0, 0);
    image.close();
    return coords.map(([x,y]) => [...ctx.getImageData(x,y,1,1).data]);
  }, { png: png.toString("base64"), coords });
}

const near = (got, exp, tolerance = 5) => got.every((v, i) => Math.abs(v - exp[i]) <= tolerance);
function check(ok, msg) { if (!ok) throw Error(msg); }
async function main() {
  const launches=sdkFeatureBackends(process.env.TRIA_SDK_FEATURE_BACKEND)
    .map(backend=>({backend,...sdkFeatureLaunchOptions(backend,process.platform,process.env)}));
  const evidence=process.env.TRIA_SDK_FEATURE_EVIDENCE_DIR;
  if(evidence)mkdirSync(evidence,{recursive:true});
  const server = createServer(async (req, res) => {
    const pathname = new URL(req.url, "http://localhost").pathname;
    if (pathname === "/") return res.writeHead(200, { "Content-Type": "text/html" })
      .end("<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas width=64 height=64></canvas>");
    const file = resolve(root, "." + pathname);
    if (!["dist", "wasm"].some(dir => file.startsWith(resolve(root, dir) + sep))) return res.writeHead(404).end();
    try {
      const type = { ".js": "text/javascript", ".wasm": "application/wasm" }[extname(file)];
      res.writeHead(200, { "Content-Type": type || "application/octet-stream" }).end(await readFile(file));
    } catch { res.destroy(); }
  });
  await new Promise((r, fail) => { server.once("error", fail); server.listen(0, "127.0.0.1", r); });
  try {
    for(const {backend,profile,mode,options} of launches){
      const browser=await chromium.launch(options);
      const findings={backend,browser:browser.version(),profile,mode,headless:options.headless,
        flags:options.args,stages:[]};
      try {
        const page = await browser.newPage({ viewport: { width: 100, height: 100 }, deviceScaleFactor: 1 });
        const errors = [];
        page.on("pageerror", e => errors.push(e.message));
        await page.goto("http://127.0.0.1:" + server.address().port);
        const samples = await page.evaluate(setup, { backend, controlOnly });
        const stages = controlOnly ? ["red", "blue", "midpoint"] : ["red", "blue", "green", "midpoint", "line", "sprite"];
        for (const stage of stages) {
          const pick = await page.evaluate(stage => fixture.apply(stage), stage);
          const stats = await page.evaluate(() => fixture.draw());
          const coords = stage === "line" || stage === "sprite" ? [[32,32],[32,15]] : controlOnly ? samples.slice(0,1) : samples;
          const rgba = await readPixels(page, coords, evidence ? resolve(evidence,backend+"-"+stage+".png") : undefined);
          findings.stages.push({ stage, stats, coords, rgba, pick });
          if (stage === "line" || stage === "sprite") {
            check(near(rgba[0],stage==="line"?[255,0,0,255]:[0,255,0,255]), "flat primitive color mismatch " + rgba);
            check(near(rgba[1],[0,0,0,255]), "flat primitive wrong extent " + rgba);
          } else {
            // Linear interpolation must visibly mix the two texels; midpoint is 188 sRGB.
            check(rgba[0][0]>100 && rgba[0][2]>100 && rgba[0][1]<8, "linear sample not mixed " + rgba);
            if (stage==="midpoint") check(near(rgba[0],[188,0,188,255]),"linear midpoint mismatch " + rgba);
            if (!controlOnly) {
              const expected = stage==="red"?[255,0,0,255]:stage==="blue"?[0,0,255,255]:[0,255,0,255];
              check(near(rgba[1],expected), "nearest sample mismatch " + rgba);
            }
          }
        }
        check(!errors.length, errors.join("; "));
        await page.evaluate(() => fixture.free());
        console.log(JSON.stringify({ ...findings, pass: true }));
      } catch(error) { console.error(JSON.stringify({ ...findings, pass: false, error: error.message })); process.exitCode=1 }
      finally { await browser.close(); }
    }
  } finally { await new Promise(r => server.close(r)); }
}
main().catch(e=>{console.error(e);process.exitCode=1});
