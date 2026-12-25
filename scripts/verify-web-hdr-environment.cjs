#!/usr/bin/env node
// R54 actual composited HDR environment evidence from one exact installed package.
// Explicit backend; no fallback, package build, reference image download or hardware claim.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { readFile, writeFile } = require("node:fs/promises");
const { createHash } = require("node:crypto");
const { createServer } = require("node:http");
const { resolve, join, extname } = require("node:path");
const { sdkFeatureLaunchOptions } = require("./browser-launch.cjs");
const { installStudioGpuFence } = require("./studio-gpu-fence.cjs");

const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const SIZE=65, coords=[[22,32],[43,32],[32,18],[32,32]];
const stages=["dark","studio","a-encoded","a-pixels","invalid-preserve-a","b-encoded","a-again","zero","clear","studio-again"];
const required = name => {
  assert.ok(process.env[name], "missing "+name);
  return process.env[name];
};
const hash = name => {
  const value=required(name);
  assert.match(value,/^[0-9a-f]{64}$/);
  return value;
};
function inventory(root) {
  assert.ok(fs.lstatSync(root).isDirectory());
  const rows=[];
  function visit(dir,prefix="") {
    for(const name of fs.readdirSync(dir).sort()){
      const path=join(dir,name), rel=prefix+name, stat=fs.lstatSync(path);
      if(stat.isDirectory())visit(path,rel+"/");
      else{
        assert.ok(stat.isFile()&&!stat.isSymbolicLink(), "nonregular package path "+rel);
        const bytes=fs.readFileSync(path);
        rows.push({path:rel,bytes:bytes.length,sha256:sha(bytes)});
      }
    }
  }
  visit(root);
  return rows.sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
}
function verify(root, reportBytes, archiveBytes, pins) {
  assert.equal(sha(reportBytes),pins.report);
  assert.equal(sha(archiveBytes),pins.archive);
  const report=JSON.parse(reportBytes);
  assert.equal(report.name,"@tria-rs/web");
  assert.equal(report.version,"1.0.0");
  assert.equal(report.archiveSha256,pins.archive);
  assert.equal(report.archiveBytes,archiveBytes.length);
  assert.equal(report.files.length,70);
  assert.deepEqual(inventory(root),[...report.files].sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0));
  const byPath=new Map(report.files.map(x=>[x.path,x]));
  assert.equal(byPath.size,70);
  assert.equal(report.files.reduce((n,r)=>n+r.bytes,0),report.unpackedBytes);
  const bound=fs.readFileSync(join(root,"wasm/BUILD_BINDING.json"));
  assert.equal(sha(bound),pins.binding);
  const binding=JSON.parse(bound);
  assert.equal(Object.keys(binding.outputs).length,11);
  for(const [path,digest] of Object.entries(binding.outputs)){
    assert.ok(path.startsWith("packages/tria-web/"));
    assert.equal(byPath.get(path.slice("packages/tria-web/".length))?.sha256,digest);
  }
  assert.match(binding.inputs.sha256,/^[0-9a-f]{64}$/);
  assert.ok(binding.inputs.files["crates/tria-wasm/src/lights.rs"]);
  for(const target of ["cpu","gpu"]){
    const block=report.wasm[target], member=byPath.get("wasm/"+block.file);
    assert.equal(member.sha256,block.sha256);assert.equal(member.bytes,block.bytes);
  }
  assert.equal(report.hdrEnvironmentWitness.tests,8);
  assert.equal(report.hdrEnvironmentWitness.exactHdrReference,true);
  assert.equal(report.hdrEnvironmentWitness.staleRawCalls,0);
  assert.deepEqual(report.hdrEnvironmentWitness.types.resolutions,["Bundler","NodeNext"]);
  return {report,binding,byPath};
}

async function setup({backend,size}) {
  const sdk=await import("/dist/gpu.js");
  await sdk.initTria();
  const e=new sdk.TriaEngine(size,size),canvas=document.getElementById("gpu");
  const gpu=await sdk.GpuRenderer.create(canvas,{backend,samples:1,autoRestore:false});
  const expectedLabel=backend==="webgpu"?"WebGPU":"WebGL2";
  const require=(ok,msg)=>{if(!ok)throw Error(msg);};
  require(typeof e.lights.setHdrEnvironment==="function","missing HDR API");
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],fovY:.9,near:.1,far:100});
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  e.lights.clearSun().clearHemisphere().setAmbient([0,0,0]).clearIbl();
  const geo=e.geometries.create({positions:[-.36,-.36,0,.36,-.36,0,.36,.36,0,-.36,.36,0],indices:[0,1,2,0,2,3]});
  const make=(name,mat,position,scale=1)=>e.scene.addMesh(name,geo,e.materials.create(mat),{position,scale});
  const left=make("dielectric",{baseColor:[1,1,1],metallic:0,roughness:.8},[-.65,0,0]);
  const right=make("metal",{baseColor:[1,1,1],metallic:1,roughness:.2},[.65,0,0]);
  const green=make("independent unlit",{baseColor:[0,1,0],unlit:true},[0,.9,0],.55);
  const scene=e.exportSceneJson(),W=16,H=8,A=[96,32,16,129],B=[16,96,32,129];
  // SceneDocument serializes the procedural sky (but not the HDR image).
  // Require the exact canonical insertion observed from the native studio
  // constants; all other authored fields and every non-studio byte stay exact.
  require(!Object.hasOwn(JSON.parse(scene),"sky")&&scene.split(',"fog":').length===2,"unexpected baseline scene");
  const studioSky={zenith:[.18,.24,.34],horizon:[.34,.36,.4],ground:[.08,.075,.07],intensity:.25,
    sh9:{sh_coefficients:[.24,.25,.27,.08,.09,.11,.03,.03,.03,.05,.04,.03,.01,.01,.01,0,0,0,.02,.02,.02,0,0,0,.01,.01,.01],intensity:.25}};
  const studioScene=scene.replace(',"fog":',',"sky":'+JSON.stringify(studioSky)+',"fog":');
  require(studioScene!==scene,"studio scene must contain the expected sky");
  // Subunit radiance avoids claiming filterable-HDR texture support on all GPUs.
  // The installed CPU witness independently checks actual >1.0 radiance.
  const flat=color=>{
    const header=new TextEncoder().encode("#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 8 +X 16\n"), result=new Uint8Array(header.length+W*H*4);
    result.set(header);for(let i=0;i<W*H;i++)result.set(color,header.length+i*4);return result;
  };
  const direct=color=>({width:W,height:H,data:Float32Array.from(Array.from({length:W*H},()=>color.slice(0,3).map(v=>v*2**(color[3]-136))).flat())});
  function checkLive(){
    require(gpu.backend===backend&&gpu.state==="ready"&&gpu.label.includes(expectedLabel),"backend not ready: "+gpu.label);
    require(!document.hidden&&canvas.width===size&&canvas.height===size,"invisible or resized canvas");
    const d=globalThis.__triaStudioGpuDiagnostics();
    require(!d.firstError&&!d.firstLoss,"native GPU error/loss");
  }
  async function bounded(promise,message){
    let timer;try{return await Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error(message)),30000);})]);}
    finally{clearTimeout(timer);}
  }
  function apply(stage){
    checkLive();const before=e.telemetry();
    switch(stage){
      case "dark": case "clear": e.lights.clearIbl();break;
      case "studio": case "studio-again": e.lights.enableStudioIbl(.25);break;
      case "a-encoded": e.lights.setHdrEnvironment(flat(A),{intensity:.25});break;
      case "a-pixels":case "a-again":e.lights.setHdrEnvironment(direct(A),{intensity:.25});break;
      case "invalid-preserve-a":{
        let rejects=0;
        for(const run of [()=>e.lights.setHdrEnvironment(flat(A).subarray(0,-1)),()=>e.lights.setHdrEnvironment({width:1,height:1,data:Float32Array.of(NaN,0,0)})]){
          try{run();}catch{rejects++;}
        }
        require(rejects===2,"HDR malformed source accepted");break;
      }
      case "b-encoded":e.lights.setHdrEnvironment(flat(B),{intensity:.25});break;
      case "zero":e.lights.setHdrEnvironment(flat(A),{intensity:0});break;
      default:throw Error("unknown stage "+stage);
    }
    const sceneJson=e.exportSceneJson(), expectedScene=stage==="studio"||stage==="studio-again"?studioScene:scene;
    require(sceneJson===expectedScene,"HDR adoption changed scene outside the exact expected studio sky");
    require(JSON.stringify(e.telemetry())===JSON.stringify(before)&&before.nodes===3,"HDR adoption changed frame/node state");
    return {before,sceneJson};
  }
  async function draw(){
    checkLive();const before=e.telemetry().frame_count;
    const cpu=Array.from(e.renderCpu());
    require(cpu.length===size*size*4&&e.telemetry().frame_count===before+1,"CPU frame skipped");
    require(e.pickPixel(22,32)?.nodeId===left&&e.pickPixel(43,32)?.nodeId===right&&
      e.pickPixel(32,18)?.nodeId===green&&e.pickPixel(32,32)===null,"independent picks changed");
    const stats=gpu.render(e);
    require(stats&&stats.instances===3&&stats.drawCalls>=1&&stats.triangles===6&&e.telemetry().frame_count===before+2,"GPU draw not executed");
    const fence=await bounded(globalThis.__triaCaptureFence(canvas,expectedLabel),"native fence timed out");
    require(fence.kind===backend,"wrong native fence");
    await bounded(new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))),"compositor timed out");
    if(backend==="webgl2"){const gl=canvas.getContext("webgl2");require(gl&&gl.getError()===gl.NO_ERROR,"native WebGL2 error");}
    checkLive();return {cpu,stats,before,after:e.telemetry().frame_count,backend:gpu.backend,label:gpu.label,fence};
  }
  checkLive();
  globalThis.hdrFixture={apply,draw,checkLive,free(){gpu.free();e.dispose();}};
}
function image(bytes) {
  assert.equal(bytes.length,SIZE*SIZE*4);
  const pixels=coords.map(([x,y])=>[...bytes.subarray(4*(y*SIZE+x),4*(y*SIZE+x)+4)]);
  assert.deepEqual(pixels[2],[0,255,0,255]);
  assert.deepEqual(pixels[3],[0,0,0,255]);
  assert.ok(pixels.every(p=>p[3]===255));
  return {rgbaSha256:sha(bytes),pixels};
}
function relations(rows,kind) {
  assert.deepEqual(rows.map(x=>x.stage),stages);
  const at=name=>rows.find(x=>x.stage===name)[kind], eq=(a,b)=>assert.equal(at(a).rgbaSha256,at(b).rgbaSha256,kind+" "+a+" vs "+b);
  for(const stage of ["zero","clear"])eq(stage,"dark");
  for(const stage of ["a-pixels","invalid-preserve-a","a-again"])eq(stage,"a-encoded");
  eq("studio-again","studio");
  const d=at("dark"),a=at("a-encoded"),b=at("b-encoded");
  assert.deepEqual(d.pixels.slice(0,2),[[0,0,0,255],[0,0,0,255]]);
  for(const p of a.pixels.slice(0,2))assert.ok(p[0]>p[1]&&p[1]>p[2],kind+" A color "+p);
  for(const p of b.pixels.slice(0,2))assert.ok(p[1]>p[2]&&p[2]>p[0],kind+" B color "+p);
  assert.equal(new Set([d.rgbaSha256,at("studio").rgbaSha256,a.rgbaSha256,b.rgbaSha256]).size,4);
  return true;
}
async function bounded(promise,ms,message){
  let timer;try{return await Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error(message)),ms);})]);}
  finally{clearTimeout(timer);}
}
async function main(){
  const root=resolve(required("TRIA_PACKAGE_DIR")), evidence=resolve(required("TRIA_R54_HDR_EVIDENCE_DIR"));
  const backend=required("TRIA_SDK_FEATURE_BACKEND");
  assert.ok(["webgpu","webgl2"].includes(backend));
  const pins={report:hash("TRIA_R54_HDR_REPORT_SHA256"),archive:hash("TRIA_R54_HDR_ARCHIVE_SHA256"),binding:hash("TRIA_R54_HDR_BINDING_SHA256")};
  const reportPath=resolve(required("TRIA_R54_HDR_PACKAGE_REPORT")),archivePath=resolve(required("TRIA_R54_HDR_TARBALL"));
  const {report,binding,byPath}=verify(root,await readFile(reportPath),await readFile(archivePath),pins);
  const launch=sdkFeatureLaunchOptions(backend,process.platform,process.env);
  // Require a new evidence directory, not prior artifacts mixed with this run.
  fs.mkdirSync(evidence,{recursive:false});
  const served=[];
  const server=createServer(async(req,res)=>{
    const path=new URL(req.url,"http://localhost").pathname;
    if(path==="/")return res.writeHead(200,{"Content-Type":"text/html"}).end('<!doctype html><style>body{margin:0}canvas{display:block}</style><canvas id="gpu" width="65" height="65"></canvas>');
    const name=path.slice(1), row=byPath.get(name),type={".js":"text/javascript",".wasm":"application/wasm"}[extname(name)];
    if(!row||!type||!["dist/","wasm/"].some(p=>name.startsWith(p)))return res.writeHead(404).end();
    try{
      const bytes=await readFile(join(root,name)),digest=sha(bytes);
      assert.equal(digest,row.sha256);assert.equal(bytes.length,row.bytes);
      served.push({path:name,bytes:bytes.length,sha256:digest});
      res.writeHead(200,{"Content-Type":type,"Cache-Control":"no-store"}).end(bytes);
    }catch(error){res.destroy(error);}
  });
  await new Promise((r,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",r);});
  const result={schema:1,backend,pins,packageMembers:report.files.length,sourceInputs:Object.keys(binding.inputs.files).length,
    boundOutputs:Object.keys(binding.outputs).length,sourceDigest:binding.inputs.sha256,profile:launch.profile,mode:launch.mode,
    flags:launch.options.args,stages:[],pass:false};
  let browser,page;
  try{
    const {chromium}=require("playwright");
    browser=await chromium.launch(launch.options);
    result.browser=browser.version();
    page=await browser.newPage({viewport:{width:100,height:100},deviceScaleFactor:1});
    const errors=[];page.on("pageerror",error=>errors.push(error.message));
    await installStudioGpuFence(page);
    await page.goto("http://127.0.0.1:"+server.address().port);
    await bounded(page.evaluate(setup,{backend,size:SIZE}),60000,"initialization timeout");
    for(const stage of stages){
      const {before:applied,sceneJson}=await bounded(page.evaluate(s=>hdrFixture.apply(s),stage),30000,"application timeout");
      const draw=await bounded(page.evaluate(()=>hdrFixture.draw()),65000,"draw timeout");
      assert.equal(draw.before,applied.frame_count);assert.equal(draw.after,draw.before+2);assert.equal(draw.backend,backend);
      const png=await page.locator("canvas").screenshot({timeout:30000});
      const decoded=await page.evaluate(async png64=>{
        const bitmap=await createImageBitmap(new Blob([Uint8Array.from(atob(png64),c=>c.charCodeAt(0))],{type:"image/png"}));
        try{const width=bitmap.width,height=bitmap.height,ctx=new OffscreenCanvas(width,height).getContext("2d");
          ctx.drawImage(bitmap,0,0);return {width,height,rgba:Array.from(ctx.getImageData(0,0,width,height).data)};}
        finally{bitmap.close();}
      },png.toString("base64"));
      assert.deepEqual([decoded.width,decoded.height],[SIZE,SIZE]);
      await page.evaluate(()=>hdrFixture.checkLive());
      const cpu=Buffer.from(draw.cpu),gpu=Buffer.from(decoded.rgba);
      const stem=join(evidence,backend+"-"+stage);
      await writeFile(stem+".png",png);await writeFile(stem+"-cpu.rgba",cpu);await writeFile(stem+"-gpu.rgba",gpu);
      const row={stage,applied,sceneJson,backend:draw.backend,label:draw.label,before:draw.before,after:draw.after,stats:draw.stats,fence:draw.fence,
        cpu:image(cpu),gpu:{...image(gpu),pngSha256:sha(png)}};
      result.stages.push(row);console.log("HDR_ENVIRONMENT_FRAME "+JSON.stringify(row));
    }
    result.cpuExact=relations(result.stages,"cpu");result.gpuExact=relations(result.stages,"gpu");
    assert.deepEqual(errors,[]);
    result.diagnostics=await page.evaluate(()=>globalThis.__triaStudioGpuDiagnostics());
    assert.ok(!result.diagnostics.firstError&&!result.diagnostics.firstLoss);
    for(const path of ["dist/gpu.js","dist/engine.js","wasm/tria_wasm_gpu.js","wasm/tria_wasm_gpu_bg.wasm"])
      assert.ok(served.some(r=>r.path===path),"package module not served: "+path);
    await page.evaluate(()=>hdrFixture.free());
    verify(root,await readFile(reportPath),await readFile(archivePath),pins);
    result.packagePostExact=true;result.pass=true;
  }catch(error){
    result.error=error.message;process.exitCode=1;
    if(page)result.diagnostics=await bounded(page.evaluate(()=>globalThis.__triaStudioGpuDiagnostics?.()),2500,"diagnostic timeout").catch(()=>null);
  }finally{
    result.served=served;
    await writeFile(join(evidence,backend+"-report.json"),JSON.stringify(result,null,2)+"\n");
    console.log(JSON.stringify(result));
    if(browser)await browser.close();
    await new Promise(r=>server.close(r));
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
