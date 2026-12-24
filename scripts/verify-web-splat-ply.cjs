#!/usr/bin/env node
// Actual composited browser evidence for self-authored strict 3DGS PLY only.
// Build the final SDK first; TRIA_PACKAGE_DIR can serve an isolated built SDK read-only.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile, writeFile } = require("node:fs/promises");
const { mkdirSync } = require("node:fs");
const { resolve, extname, sep } = require("node:path");
const { createHash } = require("node:crypto");
const { sdkFeatureBackends, sdkFeatureLaunchOptions } = require("./browser-launch.cjs");
const { installStudioGpuFence } = require("./studio-gpu-fence.cjs");

const SIZE = 65;
const root = resolve(process.env.TRIA_PACKAGE_DIR || resolve(__dirname, "../packages/tria-web"));
const evidence = process.env.TRIA_SPLAT_PLY_EVIDENCE_DIR;
const coords = [[32, 32], [37, 27], [37, 37]];
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const near = (actual, expected, tolerance = 5) => actual.every((v, i) => Math.abs(v - expected[i]) <= tolerance);

async function setup({ backend, size }) {
  const sdk = await import("/dist/gpu.js");
  await sdk.initTria();
  const e = new sdk.TriaEngine(size, size);
  const canvas = document.querySelector("canvas");
  const gpu = await sdk.GpuRenderer.create(canvas, { backend, samples: 1, autoRestore: false });
  if (gpu.backend !== backend) throw Error("wrong backend " + gpu.backend);
  e.setClearColor([0, 0, 0, 1]);
  e.postProcess.set({ toneMap: "linear" });
  const eye = pos => e.camera.lookAt({ eye: pos, target: [0, 0, 0], up: [0, 1, 0], fovY: 1, near: 0.1, far: 10 });
  const front = () => eye([0, 0, 3]);
  const back = () => eye([0, 0, -3]);
  front();
  const require = (ok, message) => { if (!ok) throw Error(message); };
  const names = degree => ["x", "y", "z", "nx", "ny", "nz", "f_dc_0", "f_dc_1", "f_dc_2",
    ...Array.from({ length: 3 * ((degree + 1) ** 2 - 1) }, (_, i) => "f_rest_" + i),
    "opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3"];
  function ply(degree, { count = 1, opacity = 0.9, anisotropic = false, angle = 0 } = {}) {
    const fields = names(degree);
    const n = (degree + 1) ** 2 - 1;
    const rest = Array(3 * n).fill(0);
    if (degree === 1 || degree === 3) rest[1] = 0.3;
    if (degree === 2) rest[3] = 0.3;
    if (degree === 3) rest[11] = 0.1; // z lobe, unlike rest[9] (xyz)
    const c0 = 0.28209479177387814;
    const dc = anisotropic ? [0.5 / c0, -0.5 / c0, -0.5 / c0] : [0, 0, 0];
    const scale = anisotropic ? [0.45, 0.055, 0.08] : [0.25, 0.25, 0.25];
    const values = [0, 0, 0, 0, 0, 0, ...dc, ...rest, Math.log(opacity / (1 - opacity)),
      ...scale.map(Math.log), Math.cos(angle / 2), 0, 0, Math.sin(angle / 2)];
    require(values.length === fields.length, "fixture shape");
    const header = new TextEncoder().encode(["ply", "format binary_little_endian 1.0", "element vertex " + count,
      ...fields.map(n => "property float " + n), "end_header", ""].join("\n"));
    const bytes = new Uint8Array(header.length + count * values.length * 4);
    bytes.set(header);
    const view = new DataView(bytes.buffer);
    for (let i = 0; i < count; i++) values.forEach((v, j) => view.setFloat32(header.length + (i * values.length + j) * 4, v, true));
    return bytes;
  }
  function load(degree, options) {
    const count = options?.count ?? 1;
    require(e.splats.loadPly(ply(degree, options), count) === count, "wrong PLY load count");
    if (count) require(e.splats.shDegree() === degree, "wrong SH degree");
  }
  function project(count = 1) { require(e.splats.project() === count, "wrong projected count"); }
  let wall;
  const diagonal = Math.sqrt(3);
  const positive = [diagonal, diagonal, diagonal], reflected = [-diagonal, diagonal, diagonal], antipodal = positive.map(v => -v);
  function apply(stage) {
    switch (stage) {
      case "blank": break;
      case "ply0-front": load(0); front(); project(); break;
      case "ply0-back": back(); project(); break;
      case "packed0-back":
        require(e.splats.loadPacked(Float32Array.of(0,0,0,.25,.25,.25,0,0,0,1,.5,.5,.5,.9)) === 1, "packed control load");
        require(e.splats.shDegree() === 0, "packed resets SH degree");
        project(); break;
      case "loaded1-blank": load(1); break; // successful new load clears projected batch
      case "ply1-front": front(); project(); break;
      case "camera-minus-no-project": back(); break; // explicit project is part of API contract
      case "ply1-back": project(); break;
      case "invalid-ply-preserve": {
        const bytes = ply(3);
        const invalid = bytes.subarray(0, bytes.length - 3);
        let rejected = false;
        try { e.splats.loadPly(invalid, 1); } catch { rejected = true; }
        require(rejected && e.splats.shDegree() === 1, "invalid PLY mutated cloud");
        break;
      }
      case "invalid-ply-reproject": project(); break;
      case "ply2-positive": load(2); eye(positive); project(); break;
      case "ply2-reflected": eye(reflected); project(); break;
      case "ply2-antipodal": eye(antipodal); project(); break;
      case "ply3-front": load(3); front(); project(); break;
      case "ply3-back": back(); project(); break;
      case "ply3-front-reproject": front(); project(); break;
      case "front-occluder": {
        const geometry = e.geometries.create({ positions: [-1,-1,0, 1,-1,0, 0,1,0] });
        const material = e.materials.create({ unlit: true, doubleSided: true, baseColor: [0,1,0] });
        wall = e.scene.addMesh("opaque splat depth control", geometry, material, { position: [0,0,1.5] });
        break;
      }
      case "behind-occluder": e.scene.setPosition(wall,0,0,-1.5); break;
      case "empty": e.scene.remove(wall); load(0, { count: 0 }); project(0); break;
      case "low-opacity": load(0, { opacity: .01 }); project(0); break;
      case "anisotropic-plus": load(0, { anisotropic: true, angle: Math.PI/4 }); front(); project(); break;
      case "anisotropic-minus": load(0, { anisotropic: true, angle: -Math.PI/4 }); project(); break;
      default: throw Error("Unknown stage " + stage);
    }
    return { degree: e.splats.shDegree(), telemetry: e.telemetry() };
  }
  const expectedLabel = backend === "webgpu" ? "WebGPU" : "WebGL2";
  function checkLive() {
    require(gpu.backend === backend && gpu.label.includes(expectedLabel) && gpu.state === "ready",
      "backend changed or lost: " + gpu.backend + "/" + gpu.label + "/" + gpu.state);
    require(!document.hidden && canvas.width === size && canvas.height === size, "canvas hidden or dimensions changed");
    const diagnostic = globalThis.__triaStudioGpuDiagnostics();
    require(!diagnostic.firstLoss && !diagnostic.firstError, "device lost/error: " + JSON.stringify(diagnostic));
  }
  async function bounded(promise, message) {
    let timer;
    try {
      return await Promise.race([promise, new Promise((_, reject) => {timer=setTimeout(()=>reject(Error(message)),30000);})]);
    } finally { clearTimeout(timer); }
  }
  async function draw() {
    checkLive();
    const before = e.telemetry().frame_count;
    const cpu = e.renderCpu();
    require(cpu.length === size*size*4 && e.telemetry().frame_count === before + 1, "CPU frame not advanced");
    const stats = gpu.render(e);
    require(stats && e.telemetry().frame_count === before + 2, "GPU frame skipped");
    const fence = await bounded(globalThis.__triaCaptureFence(canvas, expectedLabel),"native GPU queue fence timeout");
    require(fence.kind===backend, "wrong native fence: " + JSON.stringify(fence));
    await bounded(new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))),"browser compositor timeout");
    if (backend === "webgl2") {
      const gl = canvas.getContext("webgl2");
      require(gl && gl.getError() === gl.NO_ERROR, "WebGL2 error after fence");
    }
    checkLive();
    return { cpu: Array.from(cpu), stats, before, after: e.telemetry().frame_count, backend: gpu.backend, label: gpu.label };
  }
  globalThis.fixture = { apply, draw, checkLive, free() { gpu.free(); e.dispose(); } };
}

async function decodedCanvas(page, path) {
  const png = await page.locator("canvas").screenshot(path ? { path } : {});
  const image = await page.evaluate(async png64 => {
    const bytes = Uint8Array.from(atob(png64), c => c.charCodeAt(0));
    const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
    const ctx = new OffscreenCanvas(bitmap.width, bitmap.height).getContext("2d");
    ctx.drawImage(bitmap, 0, 0);
    const width = bitmap.width, height = bitmap.height;
    bitmap.close();
    return { width, height, rgba: Array.from(ctx.getImageData(0,0,width,height).data) };
  }, png.toString("base64"));
  assert.equal(image.width, SIZE);
  assert.equal(image.height, SIZE);
  await page.evaluate(() => fixture.checkLive());
  return { rgba: Buffer.from(image.rgba), pngSha256: sha(png) };
}
function samples(bytes) {
  assert.equal(bytes.length, 4*SIZE*SIZE);
  return coords.map(([x,y]) => [...bytes.subarray(4*(y*SIZE+x), 4*(y*SIZE+x)+4)]);
}
function nonBlankPixels(bytes) {
  assert.equal(bytes.length, 4*SIZE*SIZE);
  let count=0;
  for(let i=0;i<bytes.length;i+=4) {
    if(bytes[i]!==0 || bytes[i+1]!==0 || bytes[i+2]!==0 || bytes[i+3]!==255) count++;
  }
  return count;
}

const stages = [
  "blank", "ply0-front", "ply0-back", "packed0-back", "loaded1-blank", "ply1-front",
  "camera-minus-no-project", "ply1-back", "invalid-ply-preserve", "invalid-ply-reproject", "ply2-positive",
  "ply2-reflected", "ply2-antipodal", "ply3-front", "ply3-back", "ply3-front-reproject",
  "front-occluder", "behind-occluder", "empty", "low-opacity", "anisotropic-plus", "anisotropic-minus",
];
const analyticRed = {
  "ply0-front": 179, "ply0-back": 179, "packed0-back": 179,
  "ply1-front": 153, "camera-minus-no-project": 153, "ply1-back": 201, "invalid-ply-preserve": 201, "invalid-ply-reproject": 201,
  "ply2-positive": 195, "ply2-reflected": 160, "ply2-antipodal": 195,
  "ply3-front": 137, "ply3-back": 211, "ply3-front-reproject": 137,
};
function assertStage(stage, kind, item) {
  const pixels = item.pixels;
  if (stage in analyticRed) {
    assert.ok(near(pixels[0], [analyticRed[stage],179,179,255]), kind+" "+stage+" analytic center "+JSON.stringify(pixels[0]));
  } else if (["blank","loaded1-blank","empty","low-opacity"].includes(stage)) {
    assert.equal(item.nonBlankPixels,0,kind+" "+stage+" expected whole opaque-black image");
  } else if (stage === "front-occluder") {
    assert.ok(near(pixels[0],[0,255,0,255]),kind+" opaque depth blocker "+pixels[0]);
  } else if (stage === "behind-occluder") {
    assert.ok(near(pixels[0],[137,196,179,255]),kind+" splat should blend over behind geometry "+pixels[0]);
  } else if (stage.startsWith("anisotropic-")) {
    assert.ok(pixels[0][0] > 150 && pixels.every(p=>p[1]<=3 && p[2]<=3 && p[3]===255),kind+" anisotropic color "+JSON.stringify(pixels));
    const [bright,dark] = stage==="anisotropic-plus" ? [pixels[1],pixels[2]] : [pixels[2],pixels[1]];
    assert.ok(bright[0]>100 && dark[0]<=5,kind+" Y-up EWA orientation "+JSON.stringify(pixels));
  }
}
function assertRelations(report, kind) {
  const at = name => report.stages.find(r=>r.stage===name)[kind];
  const eq = (a,b) => assert.equal(at(a).rgbaSha256,at(b).rgbaSha256,kind+" "+a+" should equal "+b);
  for(const s of ["loaded1-blank","empty","low-opacity"]) eq(s,"blank");
  eq("ply0-front","ply0-back"); eq("ply0-back","packed0-back");
  eq("ply1-front","camera-minus-no-project"); eq("ply1-back","invalid-ply-preserve"); eq("ply1-back","invalid-ply-reproject");
  eq("ply3-front","ply3-front-reproject");
  const greenLift=at("behind-occluder").pixels[0][1]-at("ply3-front-reproject").pixels[0][1];
  assert.ok(greenLift>=8,kind+" behind geometry must measurably lift green: "+greenLift);
  const red = name => at(name).pixels[0][0];
  const swing1 = red("ply1-back")-red("ply1-front"), swing3 = red("ply3-back")-red("ply3-front");
  assert.ok(swing1 > 35 && swing3 > swing1+10,kind+" incorrect SH1/3 response");
  assert.ok(red("ply2-positive")-red("ply2-reflected")>20 &&
    Math.abs(red("ply2-positive")-red("ply2-antipodal"))<=2,kind+" incorrect even SH2 response");
  return { swing1, swing3, reflectedDegree2Delta: red("ply2-positive")-red("ply2-reflected"), behindGeometryGreenLift: greenLift };
}
async function bounded(promise, timeoutMs, message) {
  let timer;
  try { return await Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error(message)),timeoutMs);})]); }
  finally {clearTimeout(timer);}
}
async function main() {
  const launches = sdkFeatureBackends(process.env.TRIA_SDK_FEATURE_BACKEND)
    .map(backend=>({backend,...sdkFeatureLaunchOptions(backend,process.platform,process.env)}));
  if(evidence)mkdirSync(evidence,{recursive:true});
  const server=createServer(async(req,res)=>{
    const pathname=new URL(req.url,"http://localhost").pathname;
    if(pathname==="/")return res.writeHead(200,{"Content-Type":"text/html"})
      .end('<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas id="gpu" width="65" height="65"></canvas>');
    const file=resolve(root,"."+pathname);
    if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
    try{
      const type={".js":"text/javascript",".wasm":"application/wasm"}[extname(file)];
      res.writeHead(200,{"Content-Type":type||"application/octet-stream"}).end(await readFile(file));
    }catch{res.destroy();}
  });
  await new Promise((r,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",r);});
  try{
    for(const {backend,profile,mode,options} of launches){
      const browser=await chromium.launch(options);
      const report={backend,browser:browser.version(),profile,mode,headless:options.headless,flags:options.args,coords,stages:[]};
      let page;
      try{
        page=await browser.newPage({viewport:{width:100,height:100},deviceScaleFactor:1});
        const pageErrors=[];
        page.on("pageerror",error=>pageErrors.push(error.message));
        await installStudioGpuFence(page);
        await page.goto("http://127.0.0.1:"+server.address().port);
        await bounded(page.evaluate(setup,{backend,size:SIZE}),60000,"renderer initialization timeout");
        for(const stage of stages){
          const applied=await bounded(page.evaluate(stage=>fixture.apply(stage),stage),30000,"stage application timeout");
          const drawn=await bounded(page.evaluate(()=>fixture.draw()),65000,"GPU draw timeout");
          const cpu=Buffer.from(drawn.cpu);
          const decoded=await decodedCanvas(page,evidence?resolve(evidence,backend+"-"+stage+".png"):undefined);
          if(evidence){
            await writeFile(resolve(evidence,backend+"-"+stage+"-cpu.rgba"),cpu);
            await writeFile(resolve(evidence,backend+"-"+stage+"-gpu.rgba"),decoded.rgba);
          }
          const item={stage,applied,backend:drawn.backend,label:drawn.label,before:drawn.before,after:drawn.after,stats:drawn.stats,
            cpu:{pixels:samples(cpu),nonBlankPixels:nonBlankPixels(cpu),rgbaSha256:sha(cpu)},
            gpu:{pixels:samples(decoded.rgba),nonBlankPixels:nonBlankPixels(decoded.rgba),rgbaSha256:sha(decoded.rgba),pngSha256:decoded.pngSha256}};
          report.stages.push(item);
          console.log("SPLAT_PLY_FRAME "+JSON.stringify(item));
          assert.equal(item.backend,backend);
          const resident=stage==="blank" || stage==="empty" ? 0 : 1;
          assert.equal(item.applied.telemetry.splats,resident,stage+" resident cloud count");
          assert.equal(item.before,item.applied.telemetry.frame_count,stage+" frame count before actual draws");
          assert.equal(item.after,item.before+2,stage+" CPU and GPU frame count");
          assertStage(stage,"CPU",item.cpu);
          assertStage(stage,backend,item.gpu);
        }
        report.cpuRelations=assertRelations(report,"cpu");
        report.gpuRelations=assertRelations(report,"gpu");
        assert.deepEqual(pageErrors,[]);
        report.diagnostics=await page.evaluate(()=>globalThis.__triaStudioGpuDiagnostics());
        await page.evaluate(()=>fixture.free());
        report.pass=true;
      }catch(error){
        report.pass=false;report.error=error.message;process.exitCode=1;
        if(page)report.diagnostics=await bounded(page.evaluate(()=>globalThis.__triaStudioGpuDiagnostics?.()),2500,"diagnostic timeout").catch(()=>null);
      }finally{
        if(evidence)await writeFile(resolve(evidence,backend+"-report.json"),JSON.stringify(report,null,2)+"\n");
        console.log(JSON.stringify(report));
        await browser.close();
      }
    }
  }finally{await new Promise(r=>server.close(r));}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
