#!/usr/bin/env node
// Exact GPU-backed draw-record stream gate. Reconstruct actual written bytes
// from native GPUQueue.writeBuffer calls, then compare with a fully written baseline.
const {chromium}=require("playwright");
const {createServer}=require("node:http");
const {readFile}=require("node:fs/promises");
const {resolve,extname,sep}=require("node:path");
const root=resolve(process.env.TRIA_PACKAGE_DIR||resolve(__dirname,"../packages/tria-web"));
const baseline=process.argv.includes("--baseline");
const compareIndex=process.argv.indexOf("--compare");
const comparison=compareIndex>=0?process.argv[compareIndex+1]:undefined;

async function setup(){
  const {initTria,TriaEngine,GpuRenderer}=await import("/dist/gpu.js");
  await initTria();
  const e=new TriaEngine(128,128);
  e.camera.lookAt({eye:[0,0,10],target:[0,0,0]});e.setClearColor([0,0,0,1]);
  const canvas=document.querySelector("canvas");
  const geometry=e.geometries.create({positions:[-1,-1,0,1,-1,0,0,1,0]});
  const material=e.materials.create({baseColor:[1,.1,.1,1],unlit:true});
  const ids=[],base=[];
  const grow=count=>{
    for(let i=ids.length;i<count;i++){
      const position=[(i%64-31.5)*.10,(Math.floor(i/64)%64-31.5)*.10,i>=4096?.02:0];
      base.push(position);
      ids.push(e.scene.addMesh("node-"+i,geometry,material,{position,scale:.048}));
    }
  };
  grow(4096);
  const renderer=await GpuRenderer.create(canvas,{backend:"webgpu",samples:1,autoRestore:false});
  if(renderer.backend!=="webgpu")throw Error("not WebGPU");
  const getDevice=()=>canvas.getContext("webgpu").getConfiguration().device;
  const targets={"Tria draw_ids":4,"Tria draw_records":160};
  const state=new Map();let writes=[],allocations=[];
  const write=GPUQueue.prototype.writeBuffer,create=GPUDevice.prototype.createBuffer;
  GPUDevice.prototype.createBuffer=function(desc){
    const buffer=create.call(this,desc);
    if(desc.label in targets){
      state.set(desc.label,{buffer,capacity:desc.size,data:new Uint8Array(desc.size),previous:null,highWater:0});
      allocations.push({label:desc.label,capacity:desc.size});
    }
    return buffer;
  };
  GPUQueue.prototype.writeBuffer=function(buffer,offset,source,dataOffset=0,size){
    const label=buffer.label;
    if(label in targets){
      // wgpu uses an ArrayBuffer with byte offset/count.
      const bytes=size??source.byteLength-dataOffset;
      const base=ArrayBuffer.isView(source)?source.buffer:source;
      const from=(ArrayBuffer.isView(source)?source.byteOffset:0)+dataOffset;
      let entry=state.get(label);
      // Initial renderer allocation occurred before instrumentation.
      if(!entry||entry.buffer!==buffer){
        entry={buffer,capacity:buffer.size,data:new Uint8Array(buffer.size),previous:null,highWater:0};
        state.set(label,entry);
      }
      entry.data.set(new Uint8Array(base,from,bytes),offset);
      writes.push({label,offset,bytes,capacity:buffer.size});
    }
    return write.apply(this,arguments);
  };
  const hash=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),b=>b.toString(16).padStart(2,"0")).join("");
  const span=(prev,next,stride)=>{
    if(!prev)return next.length?{offset:0,bytes:next.length}:null;
    const shared=Math.min(prev.length,next.length);let prefix=0;
    for(;prefix<shared;prefix+=stride){
      let equal=true;for(let j=0;j<stride;j++)if(prev[prefix+j]!==next[prefix+j]){equal=false;break}
      if(!equal)break;
    }
    if(prefix===next.length)return null;
    let end=next.length;
    if(prev.length>=next.length){
      while(end>prefix){
        let equal=true;for(let j=1;j<=stride;j++)if(prev[end-j]!==next[end-j]){equal=false;break}
        if(!equal)break;
        end-=stride;
      }
    }
    return {offset:prefix,bytes:end-prefix};
  };
  const move=(which,delta)=>{
    const packed=new Float32Array(which.length*10);
    for(let k=0;k<which.length;k++){
      const v=base[which[k]];
      packed.set([v[0],v[1]+delta,v[2],0,0,0,1,.048,.048,.048],k*10);
    }
    e.scene.updateTransformsBatch(new Uint32Array(which.map(i=>ids[i])),packed);
  };
  globalThis.audit={
    async frame(phase,i){
      if(phase==="camera")e.camera.lookAt({eye:[.06*(i+1),0,10],target:[.06*(i+1),0,0]});
      if(phase==="contiguous")move(Array.from({length:32},(_,j)=>j),.013*(i+1));
      if(phase==="scattered")move(Array.from({length:32},(_,j)=>j*127),-.011*(i+1));
      if(phase==="material")e.materials.update(material,{baseColor:[.1,1,.1,1]});
      if(phase==="shrink")for(let j=2048;j<4096;j++)e.scene.setVisible(ids[j],false);
      if(phase==="grow")for(let j=2048;j<4096;j++)e.scene.setVisible(ids[j],true);
      if(phase==="append-5000")grow(5000);
      if(phase==="append-5200")grow(5200);
      if(phase==="append-6600")grow(6600);
      if(phase==="empty")for(const id of ids)e.scene.setVisible(id,false);
      if(phase==="restore")for(const id of ids)e.scene.setVisible(id,true);
      if(phase==="device-renew"){
        const old=getDevice();old.destroy();await old.lost;
        await new Promise(r=>requestAnimationFrame(r));let code;
        try{renderer.render(e)}catch(error){code=error.code}
        if(code!=="device_lost")throw Error("real device loss not reported");
        await renderer.restore();
        if(getDevice()===old)throw Error("device not renewed");
      }
      writes=[];allocations=[];
      const t=performance.now();
      const stats=renderer.render(e);
      const cpuSubmitMs=performance.now()-t;
      await getDevice().queue.onSubmittedWorkDone();
      await new Promise(r=>requestAnimationFrame(r));
      const count=Math.max(stats.instances,1);
      const results={};
      for(const [label,stride] of Object.entries(targets)){
        const entry=state.get(label);if(!entry)throw Error("missing observed allocation "+label);
        const active=entry.data.slice(0,count*stride);
        const prior=entry.previous;
        const plan=label==="Tria draw_ids"
          ? count>entry.highWater?{offset:entry.highWater*stride,bytes:(count-entry.highWater)*stride}:null
          : span(prior,active,stride);
        if(label==="Tria draw_ids"){
          const values=new Uint32Array(active.buffer);
          for(let j=0;j<count;j++)if(values[j]!==j)throw Error("wrong sequential draw ID "+j);
          entry.highWater=Math.max(entry.highWater,count);
        }
        entry.previous=active;
        results[label]={activeBytes:active.length,activeHash:await hash(active),capacity:entry.capacity,plan,
          writes:writes.filter(w=>w.label===label)};
      }
      return {stats,cpuSubmitMs,results,allocations};
    },
    cleanup(){
      GPUQueue.prototype.writeBuffer=write;
      GPUDevice.prototype.createBuffer=create;
      renderer.free();e.dispose();
    }
  };
  return renderer.label;
}
async function image(page){
  const png=await page.locator("canvas").screenshot();
  return page.evaluate(async b64=>{
    const im=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
    const ctx=new OffscreenCanvas(im.width,im.height).getContext("2d");ctx.drawImage(im,0,0);im.close();
    const {width,height}=ctx.canvas;const rgba=ctx.getImageData(0,0,width,height).data;
    let nonblack=0;for(let i=0;i<rgba.length;i+=4)if(rgba[i]||rgba[i+1]||rgba[i+2])nonblack++;
    const digest=await crypto.subtle.digest("SHA-256",rgba);
    return {width,height,nonblack,sha256:Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("")};
  },png.toString("base64"));
}
function check(ok,message){if(!ok)throw Error(message)}
async function main(){
  const server=createServer(async(req,res)=>{
    const name=new URL(req.url,"http://localhost").pathname;
    if(name==="/")return res.writeHead(200,{"Content-Type":"text/html"})
      .end("<!doctype html><style>body{margin:0}</style><canvas width=128 height=128></canvas>");
    const file=resolve(root,"."+name);
    if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
    try{const bytes=await readFile(file);res.writeHead(200,{"Content-Type":({".js":"text/javascript",".wasm":"application/wasm"})[extname(file)]||"application/octet-stream"}).end(bytes)}
    catch{res.writeHead(404).end()}
  });
  await new Promise((r,fail)=>{server.once("error",fail);server.listen(0,"127.0.0.1",r)});
  const reference=comparison?JSON.parse(await readFile(comparison,"utf8")):null;
  const phases=[["warm",2,4096],["static",3,4096],["camera",3,4096],["contiguous",3,4096],["scattered",3,4096],
    ["material",1,4096],["shrink",1,2048],["grow",1,4096],["append-5000",1,5000],["append-5200",1,5200],
    ["append-6600",1,6600],["empty",1,0],["restore",1,6600],["device-renew",1,6600]];
  let browser;const frames=[];
  try{
    browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:["--enable-unsafe-webgpu","--enable-unsafe-swiftshader","--use-angle=vulkan","--enable-features=Vulkan","--use-vulkan=swiftshader","--disable-vulkan-surface"]});
    const page=await browser.newPage({viewport:{width:160,height:160},deviceScaleFactor:1});
    const errors=[];page.on("pageerror",e=>errors.push(e.message));
    await page.goto("http://127.0.0.1:"+server.address().port);
    const label=await page.evaluate(setup);
    for(const [phase,n,count] of phases)for(let i=0;i<n;i++){
      const data=await page.evaluate(({phase,i})=>audit.frame(phase,i),{phase,i});
      const picture=i===n-1?await image(page):undefined;
      frames.push({phase,i,...data,image:picture});
      check(data.stats?.instances===count&&data.stats.triangles===count&&data.stats.drawCalls===(count?1:0),
        "draw instance mismatch in "+phase);
      for(const [name,record] of Object.entries(data.results)){
        const want=baseline?{offset:0,bytes:record.activeBytes}:record.plan;
        const actual=record.writes.map(({offset,bytes})=>({offset,bytes}));
        check(JSON.stringify(actual)===JSON.stringify(want?[want]:[]),
          phase+" "+i+" "+name+" expected "+JSON.stringify(want)+", got "+JSON.stringify(actual));
      }
      if(picture)check(count?picture.nonblack>100:picture.nonblack===0,"wrong canvas coverage");
      if(reference){
        const prior=reference.frames.find(f=>f.phase===phase&&f.i===i);
        check(prior?.stats.instances===data.stats.instances&&prior.stats.triangles===data.stats.triangles&&prior.stats.drawCalls===data.stats.drawCalls,"reference draw statistics mismatch");
        for(const [name,result] of Object.entries(data.results))
          check(prior.results[name].activeHash===result.activeHash,phase+" "+name+" actual reconstructed GPU bytes differ");
        if(picture)check(picture.sha256===prior.image.sha256,phase+" full screenshot mismatch");
      }
    }
    check(!errors.length,errors.join("; "));
    await page.evaluate(()=>audit.cleanup());
    console.log(JSON.stringify({pass:true,baseline,browser:browser.version(),label,frames},null,2));
  }catch(error){console.error(JSON.stringify({pass:false,baseline,browser:browser?.version(),error:error.message,frames},null,2));process.exitCode=1}
  finally{await browser?.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error(e);process.exitCode=1});
