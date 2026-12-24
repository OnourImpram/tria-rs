#!/usr/bin/env node
// Real WebGPU material-storage upload gate. The baseline has one row per draw;
// the optimized path must upload exact packed records only once per texture binding.
const { chromium } = require("playwright");
const { createServer } = require("node:http");
const { readFile } = require("node:fs/promises");
const { resolve, extname, sep } = require("node:path");
const root=resolve(process.env.TRIA_PACKAGE_DIR||resolve(__dirname,"../packages/tria-web"));
const baseline=process.argv.includes("--baseline");
const compare=process.argv.indexOf("--compare");
const comparison=compare>=0?process.argv[compare+1]:undefined;

async function setup(){
  const {initTria,TriaEngine,GpuRenderer}=await import("/dist/gpu.js");
  await initTria();
  const e=new TriaEngine(128,128);
  e.camera.lookAt({eye:[0,0,10],target:[0,0,0]});
  e.setClearColor([0,0,0,1]);
  const canvas=document.querySelector("canvas");
  const geometry=e.geometries.create({positions:[-1,-1,0,1,-1,0,0,1,0],uvs:[0,0,1,0,.5,1]});
  const mat=e.materials.create({baseColor:[1,.1,.1,1],unlit:true});
  const other=e.materials.create({baseColor:[.1,1,.1,1],unlit:true});
  const ids=[],positions=[];
  for(let i=0;i<4096;i++){
    const position=[(i%64-31.5)*.10,(Math.floor(i/64)-31.5)*.10,0];
    positions.push(position);
    ids.push(e.scene.addMesh("instance"+i,geometry,mat,{position,scale:.048}));
  }
  const renderer=await GpuRenderer.create(canvas,{backend:"webgpu",samples:1,autoRestore:false});
  if(renderer.backend!=="webgpu")throw Error("not WebGPU");
  const device=canvas.getContext("webgpu").getConfiguration().device;
  let uploads=[],created=[];
  const write=GPUQueue.prototype.writeBuffer,create=GPUDevice.prototype.createBuffer;
  GPUDevice.prototype.createBuffer=function(desc){
    created.push({label:desc.label,size:desc.size});
    return create.call(this,desc);
  };
  GPUQueue.prototype.writeBuffer=function(buffer,offset,source,dataOffset=0,size){
    // wgpu's browser binding passes an ArrayBuffer with byte offset and byte count.
    const bytes=size??source.byteLength-dataOffset;
    const record={label:buffer.label,offset,bytes,capacity:buffer.size};
    if(buffer.label==="Tria materials"){
      const base=ArrayBuffer.isView(source)?source.buffer:source;
      const start=(ArrayBuffer.isView(source)?source.byteOffset:0)+dataOffset;
      const stride=240;
      if(bytes%stride)throw Error("misaligned material storage record");
      const keys=new Set();
      for(let i=0;i<bytes;i+=stride)keys.add(Array.from(new Uint32Array(base,start+i,stride/4)).join(","));
      record.records=bytes/stride;
      record.uniqueRecords=keys.size;
    }
    uploads.push(record);
    return write.apply(this,arguments);
  };
  const image=rgba=>({width:1,height:1,data:new Uint8Array(rgba)});
  globalThis.audit={
    async frame(phase,i){
      if(phase==="move"){
        const selected=new Uint32Array(ids.slice(0,64)),packed=new Float32Array(64*10);
        for(let k=0;k<64;k++)packed.set([positions[k][0],positions[k][1]+.001*(i+1),0,0,0,0,1,.048,.048,.048],k*10);
        e.scene.updateTransformsBatch(selected,packed);
      }
      if(phase==="edit")e.materials.update(mat,{baseColor:[.1,.1,1,1]});
      if(phase==="distinct")e.scene.setMesh(ids[2080],geometry,other);
      if(phase==="receive-flag")e.scene.setShadows(ids[2081],{cast:true,receive:false});
      if(phase==="shrink")for(let k=0;k<2048;k++)e.scene.setVisible(ids[k],false);
      if(phase==="grow")for(let k=0;k<2048;k++)e.scene.setVisible(ids[k],true);
      if(phase==="texture-bindings"){
        // Packed numerical rows match each other, but their actual texture
        // binding identities differ and must not be conflated.
        const red=e.textures.create(image([255,0,0,255]));
        const green=e.textures.create(image([0,255,0,255]));
        for(const [id,tex] of [[ids[2082],red],[ids[2083],green]]){
          const material=e.materials.create({unlit:true,texture:tex});
          e.scene.setMesh(id,geometry,material);
        }
      }
      if(phase==="cutout"){
        const texture=e.textures.create(image([255,255,0,0]));
        const material=e.materials.create({unlit:true,texture,alphaCutoff:.5});
        e.scene.setMesh(ids[2084],geometry,material);
      }
      if(phase==="empty")for(const id of ids)e.scene.setVisible(id,false);
      if(phase==="restore")for(const id of ids)e.scene.setVisible(id,true);
      uploads=[];created=[];
      const start=performance.now();
      const stats=renderer.render(e);
      const cpuSubmitMs=performance.now()-start;
      await device.queue.onSubmittedWorkDone();
      await new Promise(r=>requestAnimationFrame(r));
      return {stats,cpuSubmitMs,uploads,created};
    },
    cleanup(){
      GPUQueue.prototype.writeBuffer=write;
      GPUDevice.prototype.createBuffer=create;
      renderer.free();e.dispose();
    },
  };
  return renderer.label;
}

async function readback(page){
  const png=await page.locator("canvas").screenshot();
  return page.evaluate(async base64=>{
    const bytes=Uint8Array.from(atob(base64),c=>c.charCodeAt(0));
    const image=await createImageBitmap(new Blob([bytes],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");
    ctx.drawImage(image,0,0);image.close();
    const {width,height}=ctx.canvas;
    const rgba=ctx.getImageData(0,0,width,height).data;
    let nonblack=0;
    for(let i=0;i<rgba.length;i+=4)if(rgba[i]||rgba[i+1]||rgba[i+2])nonblack++;
    const hash=await crypto.subtle.digest("SHA-256",rgba);
    return {width,height,nonblack,sha256:Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,"0")).join("")};
  },png.toString("base64"));
}
const check=(ok,message)=>{if(!ok)throw Error(message)};
async function main(){
  const server=createServer(async(req,res)=>{
    const pathname=new URL(req.url,"http://localhost").pathname;
    if(pathname==="/")return res.writeHead(200,{"Content-Type":"text/html"})
      .end("<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas width=128 height=128></canvas>");
    const file=resolve(root,"."+pathname);
    if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
    try{
      const body=await readFile(file);
      res.writeHead(200,{"Content-Type":({".js":"text/javascript",".wasm":"application/wasm"})[extname(file)]||"application/octet-stream"}).end(body);
    }catch{res.writeHead(404).end()}
  });
  await new Promise((r,fail)=>{server.once("error",fail);server.listen(0,"127.0.0.1",r)});
  const reference=comparison?JSON.parse(await readFile(comparison,"utf8")):null;
  let browser;
  const frames=[];
  // phase, frame count, drawn instances, color draws, exact record count, unique byte patterns
  const phases=[
    ["warm",2,4096,1,1,1],["static",3,4096,1,1,1],["move",3,4096,1,1,1],
    ["edit",1,4096,1,1,1],["distinct",1,4096,1,2,2],["receive-flag",1,4096,1,3,3],
    ["shrink",1,2048,1,3,3],["grow",1,4096,1,3,3],
    ["texture-bindings",1,4096,3,5,4],["cutout",1,4096,4,6,5],
    ["empty",1,0,0,1,1],["restore",1,4096,4,6,5],
  ];
  try{
    browser=await chromium.launch({
      executablePath:process.env.CHROME_BIN||undefined,
      args:["--enable-unsafe-webgpu","--enable-unsafe-swiftshader","--use-angle=vulkan","--enable-features=Vulkan","--use-vulkan=swiftshader","--disable-vulkan-surface"],
    });
    const page=await browser.newPage({viewport:{width:160,height:160},deviceScaleFactor:1});
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    await page.goto("http://127.0.0.1:"+server.address().port);
    const label=await page.evaluate(setup);
    for(const [phase,n,instances,drawCalls,uniqueKeyCount,uniquePackedBytes] of phases){
      for(let i=0;i<n;i++){
        const data=await page.evaluate(({phase,i})=>audit.frame(phase,i),{phase,i});
        const material=data.uploads.find(b=>b.label==="Tria materials");
        const draws=data.uploads.find(b=>b.label==="Tria draw_records");
        const wantedRows=baseline?Math.max(instances,1):uniqueKeyCount;
        const image=i===n-1?await readback(page):undefined;
        frames.push({phase,i,...data,image});
        check(data.stats?.instances===instances&&data.stats.triangles===instances&&data.stats.drawCalls===drawCalls,"draw/storage scene mismatch in "+phase);
        check(material?.offset===0&&material.records===wantedRows&&material.bytes===240*wantedRows,
          `${phase}: expected ${wantedRows} material rows; got ${JSON.stringify(material)}`);
        check(material.uniqueRecords===uniquePackedBytes,"incorrect exact material byte variants in "+phase);
        check(draws?.bytes===160*Math.max(instances,1),"draw record upload changed");
        if(image){
          check(instances?image.nonblack>100:image.nonblack===0,"wrong rendered coverage in "+phase);
          if(reference){
            const previous=reference.frames.find(f=>f.phase===phase&&f.i===i);
            check(previous?.image.sha256===image.sha256,"full screen pixel mismatch in "+phase);
          }
        }
      }
    }
    check(errors.length===0,errors.join("; "));
    await page.evaluate(()=>audit.cleanup());
    console.log(JSON.stringify({pass:true,baseline,browser:browser.version(),label,frames},null,2));
  }catch(error){
    console.error(JSON.stringify({pass:false,baseline,browser:browser?.version(),error:error.message,frames},null,2));
    process.exitCode=1;
  }finally{await browser?.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=1});
