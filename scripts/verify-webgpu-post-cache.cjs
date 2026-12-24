#!/usr/bin/env node
// Counts exact created GPU bind groups, and checks real rendered pixels.
// --baseline expects pre-optimization behavior. --compare FILE additionally
// requires identical raw screenshot pixel hashes to a same-profile prior run.
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile } = require("node:fs/promises");
const { resolve, extname, sep } = require("node:path");

const root = resolve(process.env.TRIA_PACKAGE_DIR || resolve(__dirname, "../packages/tria-web"));
const baseline = process.argv.includes("--baseline");
const compareIndex = process.argv.indexOf("--compare");
const comparison = compareIndex >= 0 ? process.argv[compareIndex + 1] : undefined;

async function setup() {
  const { initTria, TriaEngine, GpuRenderer } = await import("/dist/gpu.js");
  await initTria();
  const e = new TriaEngine(128,128);
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  e.setClearColor([.03,.05,.07,1]);
  const material=e.materials.create({baseColor:[1,.2,.1],unlit:true});
  const node=e.scene.addPrimitive("ball","sphere",material);
  const canvas=document.querySelector("canvas");
  let nextId=0;
  const identities=new WeakMap();
  const id=o=>{
    if(!o)return null;
    if(typeof o!=="object"&&typeof o!=="function")return String(o);
    if(!identities.has(o))identities.set(o,++nextId);
    return identities.get(o);
  };
  let groups=[],textures=0;
  const originalGroup=GPUDevice.prototype.createBindGroup;
  const originalTex=GPUDevice.prototype.createTexture;
  GPUDevice.prototype.createBindGroup=function(desc){
    const entries=Array.from(desc.entries).map(e=>[
      e.binding,id(e.resource?.buffer??e.resource),e.resource?.offset??0,e.resource?.size??0,
    ]);
    groups.push({label:desc.label,key:JSON.stringify([id(desc.layout),...entries])});
    return originalGroup.call(this,desc);
  };
  GPUDevice.prototype.createTexture=function(desc){
    textures++;
    return originalTex.call(this,desc);
  };
  const renderer=await GpuRenderer.create(canvas,{backend:"webgpu",samples:1,autoRestore:false});
  if(renderer.backend!=="webgpu")throw Error("not a real WebGPU renderer");
  const device=canvas.getContext("webgpu").getConfiguration().device;
  globalThis.probe={
    async frame(action,i){
      if(action==="cinematic")e.postProcess.setCinematic(true);
      if(action==="cinematic-move")e.scene.setEuler(node,0,i*.05,0);
      if(action==="advanced"){
        e.postProcess.set({dofEnabled:true,motionBlurEnabled:true,taaEnabled:true,ssrEnabled:true});
        e.scene.setSelected(node,true);
      }
      if(action==="resize")renderer.resize(160,96);
      if(action==="default-again"){
        e.postProcess.setCinematic(false);
        e.postProcess.set({dofEnabled:false,motionBlurEnabled:false,taaEnabled:false,ssrEnabled:false});
        e.scene.setSelected(node,false);
      }
      if(action==="taa-only")e.postProcess.set({taaEnabled:true});
      groups=[];
      textures=0;
      const start=performance.now();
      const stats=renderer.render(e);
      const cpuSubmitMs=performance.now()-start;
      await device.queue.onSubmittedWorkDone();
      await new Promise(r=>requestAnimationFrame(r));
      return {action,i,stats,groups,textures,cpuSubmitMs,viewport:[canvas.width,canvas.height]};
    },
    cleanup(){
      GPUDevice.prototype.createBindGroup=originalGroup;
      GPUDevice.prototype.createTexture=originalTex;
      renderer.free();
      e.dispose();
    },
  };
  return renderer.label;
}

async function readback(page) {
  const png=await page.locator("canvas").screenshot();
  return page.evaluate(async base64=>{
    const bytes=Uint8Array.from(atob(base64),c=>c.charCodeAt(0));
    const image=await createImageBitmap(new Blob([bytes],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");
    ctx.drawImage(image,0,0);
    image.close();
    const {width,height}=ctx.canvas;
    const rgba=ctx.getImageData(0,0,width,height).data;
    const digest=await crypto.subtle.digest("SHA-256",rgba);
    return {width,height,center:[...ctx.getImageData(width>>1,height>>1,1,1).data],
      sha256:Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("")};
  },png.toString("base64"));
}
function check(ok,message){if(!ok)throw Error(message)}
const wanted={
  default:[1,0],
  cinematic:[9,0], // eight distinct post input groups + one SSAO depth group
  "cinematic-move":[0,0],
  advanced:[10,0],
  resize:[10,0],
  "default-again":[1,0],
  "taa-only":[1,1,0],
};
async function main(){
  const server=createServer(async(req,res)=>{
    const pathname=new URL(req.url,"http://localhost").pathname;
    if(pathname==="/")return res.writeHead(200,{"Content-Type":"text/html"})
      .end("<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas width=128 height=128></canvas>");
    const file=resolve(root,"."+pathname);
    if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
    try{
      const data=await readFile(file);
      res.writeHead(200,{"Content-Type":({".js":"text/javascript",".wasm":"application/wasm"})[extname(file)]||"application/octet-stream"}).end(data);
    }catch{res.writeHead(404).end()}
  });
  await new Promise((r,fail)=>{server.once("error",fail);server.listen(0,"127.0.0.1",r)});
  let browser;
  const frames=[];
  const phases=[["default",6],["cinematic",6],["cinematic-move",6],["advanced",8],["resize",6],["default-again",6],["taa-only",6]];
  const targetLabels=new Set(["Tria post pass inputs","Tria SSAO depth bind group"]);
  const reference=comparison?JSON.parse(await readFile(comparison,"utf8")):null;
  try{
    browser=await chromium.launch({
      executablePath:process.env.CHROME_BIN||undefined,
      args:["--enable-unsafe-webgpu","--enable-unsafe-swiftshader","--use-angle=vulkan","--enable-features=Vulkan","--use-vulkan=swiftshader","--disable-vulkan-surface"],
    });
    const page=await browser.newPage({viewport:{width:220,height:180},deviceScaleFactor:1});
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    await page.goto("http://127.0.0.1:"+server.address().port);
    const label=await page.evaluate(setup);
    for(const [phase,n] of phases){
      const created=new Set();
      for(let i=0;i<n;i++){
        const action=i&&phase!=="cinematic-move"?"steady-"+phase:phase;
        const data=await page.evaluate(({action,i})=>probe.frame(action,i),{action,i});
        const post=data.groups.filter(g=>targetLabels.has(g.label));
        const postKeys=post.map(g=>g.label+" "+g.key);
        const distinctNew=new Set(postKeys.filter(key=>!created.has(key)));
        const expected=baseline?(["default","default-again","taa-only"].includes(phase)?1:12):
          wanted[phase][Math.min(i,wanted[phase].length-1)];
        const image=i===n-1?await readback(page):undefined;
        frames.push({phase,...data,targetGroups:post.length,uniqueTargetKeys:new Set(postKeys).size,newTargetKeys:distinctNew.size,image});
        check(data.stats?.triangles===528&&data.stats.instances===1,"wrong submitted scene");
        check(post.length===expected,`${phase} frame ${i}: expected ${expected} post/SSAO group creations, got ${post.length}`);
        if(!baseline)check(distinctNew.size===post.length,"duplicate creation within graph phase");
        if(i>1)check(data.textures===0,"unexpected steady frame texture allocation");
        for(const key of postKeys)created.add(key);
        if(image){
          check(image.center[0]>100&&image.center[3]===255,"render looks blank");
          if(reference){
            const prior=reference.frames.find(frame=>frame.phase===phase&&frame.image);
            check(prior?.image.sha256===image.sha256,"same-profile full-image mismatch in "+phase);
          }
        }
      }
    }
    check(errors.length===0,errors.join("; "));
    await page.evaluate(()=>probe.cleanup());
    console.log(JSON.stringify({pass:true,baseline,browser:browser.version(),label,frames},null,2));
  }catch(e){
    console.error(JSON.stringify({pass:false,baseline,browser:browser?.version(),error:e.message,frames},null,2));
    process.exitCode=1;
  }finally{await browser?.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=1});
