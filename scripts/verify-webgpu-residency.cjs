#!/usr/bin/env node
// Build the SDK first. Count actual browser GPU API calls, not estimated frame throughput.
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile } = require("node:fs/promises");
const { resolve, extname, sep } = require("node:path");
const root = resolve(__dirname, "../packages/tria-web");
const baseline = process.argv.includes("--baseline"); // run against a pre-fix package

async function setup() {
  const { initTria, TriaEngine, GpuRenderer } = await import("/dist/gpu.js");
  await initTria();
  const e = new TriaEngine(128,128);
  e.camera.lookAt({ eye:[0,0,10], target:[0,0,0] });
  e.setClearColor([0,0,0,1]);
  const canvas = document.querySelector("canvas");
  let counts = Object.create(null);
  const createGroup = GPUDevice.prototype.createBindGroup;
  const createTexture = GPUDevice.prototype.createTexture;
  GPUDevice.prototype.createBindGroup = function(desc) {
    const k = "BG:" + desc.label;
    counts[k] = (counts[k] || 0) + 1;
    return createGroup.call(this, desc);
  };
  GPUDevice.prototype.createTexture = function(desc) {
    const k = "Tex:" + desc.label;
    counts[k] = (counts[k] || 0) + 1;
    return createTexture.call(this, desc);
  };
  const image = x => ({ width:2,height:2,data:new Uint8Array(Array(4).fill([x,120,100,255]).flat()) });
  const geometry = e.geometries.create({
    positions:[-1,-1,0,1,-1,0,0,1,0],
    uvs:[0,0,1,0,0.5,1],
  });
  const entries = [];
  const add = (i, color) => {
    const texture = e.textures.create(image(color));
    const material = e.materials.create({ texture, unlit:true });
    const position = [i%8*0.85-2.975,Math.floor(i/8)*0.85-2.975,0];
    const node = e.scene.addMesh("mesh-" + i,geometry,material,{ position, scale:0.35 });
    return { texture, material, position, node };
  };
  for (let i=0;i<64;i++) entries.push(add(i,100+i));
  const renderer = await GpuRenderer.create(canvas,{ backend:"webgpu",samples:1,autoRestore:false });
  const device = canvas.getContext("webgpu").getConfiguration().device;
  const pixel = position => {
    const p = e.camera.toScreen(position);
    return [Math.floor(p.x),Math.floor(p.y)];
  };
  globalThis.workload = {
    apply(action, value) {
      if (action==="update-one") e.textures.update(entries[0].texture,image(value));
      if (action==="resize") renderer.resize(160,128);
      if (action==="remove") {
        const { node, material, texture } = entries[0];
        e.scene.remove(node);
        e.materials.remove(material);
        e.textures.remove(texture);
      }
      if (action==="replace") entries[0]=add(0,value);
    },
    async draw() {
      counts=Object.create(null);
      const start=performance.now();
      const stats=renderer.render(e);
      const cpuSubmitMs=performance.now()-start;
      await device.queue.onSubmittedWorkDone();
      await new Promise(r=>requestAnimationFrame(r));
      return { stats, cpuSubmitMs, counts, coords:[pixel(entries[0].position),pixel(entries[1].position)] };
    },
    free() {
      renderer.free();
      e.dispose();
      GPUDevice.prototype.createBindGroup=createGroup;
      GPUDevice.prototype.createTexture=createTexture;
    },
  };
}

async function sample(page, coords) {
  const png = await page.locator("canvas").screenshot();
  return page.evaluate(async ({png,coords}) => {
    const data=Uint8Array.from(atob(png),c=>c.charCodeAt(0));
    const image=await createImageBitmap(new Blob([data],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");
    ctx.drawImage(image,0,0);
    image.close();
    return coords.map(([x,y])=>[...ctx.getImageData(x,y,1,1).data]);
  },{png:png.toString("base64"),coords});
}
function check(ok,message) { if(!ok)throw Error(message); }
const near = (a,b) => a.every((v,i)=>Math.abs(v-b[i])<=3);

async function main() {
  const server=createServer(async(req,res)=>{
    const pathname=new URL(req.url,"http://localhost").pathname;
    if(pathname==="/")return res.writeHead(200,{"Content-Type":"text/html"})
      .end("<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas width=128 height=128></canvas>");
    const file=resolve(root,"."+pathname);
    if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
    try {
      const content=await readFile(file);
      res.writeHead(200,{"Content-Type":({".js":"text/javascript",".wasm":"application/wasm"})[extname(file)]||"application/octet-stream"}).end(content);
    }catch{res.writeHead(404).end();}
  });
  await new Promise((r,fail)=>{server.once("error",fail);server.listen(0,"127.0.0.1",r)});
  let browser;
  const frames=[];
  try {
    browser=await chromium.launch({
      executablePath:process.env.CHROME_BIN||undefined,
      args:["--enable-unsafe-webgpu","--enable-unsafe-swiftshader","--use-angle=vulkan","--enable-features=Vulkan","--use-vulkan=swiftshader","--disable-vulkan-surface"],
    });
    const page=await browser.newPage({viewport:{width:200,height:200},deviceScaleFactor:1});
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    await page.goto("http://127.0.0.1:"+server.address().port);
    await page.evaluate(setup);
    let expected=100;
    const phases=[
      ["warmup1"],["warmup2"],...Array.from({length:8},()=>["static"]),
      ...Array.from({length:8},(_,i)=>["update-one",i+10]),
      ["resize"],["post-resize"],["remove"],["replace",220],
    ];
    for(const [phase,value] of phases) {
      await page.evaluate(({phase,value})=>workload.apply(phase,value),{phase,value});
      const data=await page.evaluate(()=>workload.draw());
      const rgba=await sample(page,data.coords);
      frames.push({phase,...data,rgba});
      const { stats,counts }=data;
      const residents=phase==="remove"?63:64;
      check(stats?.instances===residents&&stats.triangles===residents&&stats.drawCalls===residents&&stats.residentTextures===residents,"residency/draw mismatch");
      check(stats.residentMeshes===1,"one shared mesh expected");
      const wantGroups=phase==="warmup1"?64:
        phase==="update-one"?(baseline?64:1):
        phase==="remove"?(baseline?63:0):
        phase==="replace"?1:0;
      for(const key of ["BG:Tria 5-slot PBR textures","BG:Tria single texture and sampler"]) {
        check((counts[key]||0)===wantGroups,`${phase}: ${key} expected ${wantGroups}, got ${counts[key]||0}`);
      }
      const wantUploads=phase==="warmup1"?64:phase==="update-one"||phase==="replace"?1:0;
      check((counts["Tex:Tria sRGB texture"]||0)===wantUploads,
        `${phase}: texture uploads expected ${wantUploads}, got ${counts["Tex:Tria sRGB texture"]||0}`);
      if (phase==="update-one"||phase==="replace")expected=value;
      check(near(rgba[0],phase==="remove"?[0,0,0,255]:[expected,120,100,255]),"changed/replaced/retired texture pixel mismatch "+rgba);
      check(near(rgba[1],[101,120,100,255]),"unrelated texture changed "+rgba);
    }
    check(errors.length===0,errors.join("; "));
    await page.evaluate(()=>workload.free());
    console.log(JSON.stringify({browser:browser.version(),baseline,pass:true,frames},null,2));
  }catch(error){
    console.error(JSON.stringify({browser:browser?.version(),baseline,pass:false,error:error.message,frames},null,2));
    process.exitCode=1;
  }finally{await browser?.close();await new Promise(r=>server.close(r));}
}
main().catch(e=>{console.error(e);process.exitCode=1});
