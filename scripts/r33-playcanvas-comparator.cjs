#!/usr/bin/env node
// One isolated headed software-WebGPU browser, actual compositor screenshots.
// PLY is prepared from exactly pinned earlier artifact. No external page requests.
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const http=require("node:http");
const crypto=require("node:crypto");
const {browserLaunchOptions}=require("./browser-launch.cjs");
const {chromium}=require(path.resolve(process.env.R33_PLAYWRIGHT_ROOT,"node_modules/playwright"));
const packageInfo=require(path.resolve(process.env.R33_PLAYWRIGHT_ROOT,"node_modules/playwright/package.json"));
const coreInfo=require(path.resolve(process.env.R33_PLAYWRIGHT_ROOT,"node_modules/playwright-core/package.json"));
assert.equal(packageInfo.version,"1.62.1");
assert.equal(coreInfo.version,"1.62.1");
const site=path.resolve(process.env.R33_PLAYCANVAS_SITE);
const evidence=path.resolve(process.env.R33_PLAYCANVAS_EVIDENCE);
const SIZE=65;
const expectedPly="4b09c439070339a711329d307ec15d2130389ad576e0121def67b1962de35972";
const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
const ply=fs.readFileSync(path.join(site,"external-classic.ply"));
assert.equal(ply.length,1774);assert.equal(sha(ply),expectedPly);
const browserModule=fs.readFileSync(path.join(__dirname,"r33-playcanvas-comparator-browser.mjs"));
const html=Buffer.from('<!doctype html><html><head><meta charset="utf-8"><link rel="icon" href="data:,"><style>html,body{margin:0;padding:0;background:#000}canvas{display:block;width:65px;height:65px}</style></head><body><canvas id="application-canvas" width="65" height="65"></canvas><script type="module" src="/witness.mjs"></script></body></html>');
const errors=[],nonLoopbackRequests=[],consoleMessages=[],httpFailures=[],frames=[],requestCounts={};
let played=null;
const server=http.createServer((req,res)=>{
  try {
    const u=new URL(req.url,"http://127.0.0.1");
    const pathname=decodeURIComponent(u.pathname);
    requestCounts[pathname]=(requestCounts[pathname]||0)+1;
    let data,type;
    if(pathname==="/" || pathname==="/index.html"){data=html;type="text/html; charset=utf-8";}
    else if(pathname==="/witness.mjs"){data=browserModule;type="text/javascript; charset=utf-8";}
    else if(pathname==="/external-classic.ply"){data=ply;type="application/octet-stream";}
    else if(pathname==="/expected.json"){data=fs.readFileSync(path.join(site,"expected.json"));type="application/json";}
    else if(pathname==="/modules/fflate/esm/browser.js"){data=fs.readFileSync(path.join(site,"modules/fflate/esm/browser.js"));type="text/javascript; charset=utf-8";}
    else if(pathname==="/favicon.ico"){res.writeHead(204);res.end();return;}
    else if(pathname.startsWith("/playcanvas/")){
      const root=path.join(site,"playcanvas");
      const f=path.resolve(root,pathname.slice("/playcanvas/".length));
      assert(f.startsWith(root+path.sep),"bad path");
      if(!fs.statSync(f).isFile())throw Error("not file");
      data=fs.readFileSync(f);
      type=f.endsWith(".js")||f.endsWith(".mjs")?"text/javascript; charset=utf-8":f.endsWith(".wasm")?"application/wasm":"application/octet-stream";
    }else throw Error("unapproved server path");
    assert(req.method==="GET"||req.method==="HEAD","unexpected method");
    res.writeHead(200,{"content-type":type,"content-length":data.length,"cache-control":"no-store","x-content-type-options":"nosniff"});
    res.end(req.method==="HEAD"?undefined:data);
  }catch(e){
    httpFailures.push({url:req.url,error:String(e)});
    res.writeHead(404);res.end("not found");
  }
});
function writeReceipt(value){fs.writeFileSync(path.join(evidence,"browser-receipt.json"),JSON.stringify(value,null,2)+"\n");}
async function main(){
  let browser,context,page,initialized=false;
  let failure=null,allThreeActualFencedFrames=false, receipt={};
  try{
    await new Promise((resolve,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",resolve);});
    const origin="http://127.0.0.1:"+server.address().port;
    const launch=browserLaunchOptions("chromium",process.platform,process.env);
    assert.equal(launch.profile,"software-vulkan-headful");
    assert.equal(launch.mode,"headful-x11");
    assert.equal(launch.options.headless,false);
    launch.options.args.push("--disable-background-networking");
    browser=await chromium.launch(launch.options);
    context=await browser.newContext({viewport:{width:128,height:128},deviceScaleFactor:1,serviceWorkers:"block"});
    await context.route("**/*",async route=>{
      const url=route.request().url();
      if(url.startsWith(origin+"/"))await route.continue();
      else {nonLoopbackRequests.push(url);await route.abort("blockedbyclient");}
    });
    page=await context.newPage();
    page.on("console",m=>{
      const row={type:m.type(),text:m.text()};
      consoleMessages.push(row);
      if(m.type()==="error")errors.push("console: "+m.text());
    });
    page.on("pageerror",e=>errors.push("page: "+String(e)));
    page.on("crash",()=>errors.push("page crash"));
    page.on("requestfailed",r=>httpFailures.push({url:r.url(),error:r.failure()?.errorText||"request failed"}));
    page.on("response",r=>{if(r.status()>=400)httpFailures.push({url:r.url(),status:r.status()});});
    const loaded=await page.goto(origin+"/",{waitUntil:"load",timeout:45000});
    assert.equal(loaded?.status(),200);
    await page.waitForFunction(()=>typeof window.__r33PlayCanvas?.initialize==="function",null,{timeout:45000});
    receipt=await page.evaluate(()=>window.__r33PlayCanvas.initialize());
    initialized=true;
    assert.equal(receipt.renderer,"WebGPU-raster-CPU-sort");
    assert.equal(receipt.actualIsWebGPU,true);
    assert.equal(receipt.numSplats,1);assert.equal(receipt.shBands,3);
    assert.equal(receipt.plySha256,expectedPly);
    assert.equal(receipt.resolvedRenderer,receipt.requestedRenderer);
    assert.deepEqual(receipt.viewport,[SIZE,SIZE]);
    for(const [name,eye] of [["front",[0,0,3]],["back",[0,0,-3]],["side",[3,0,0]]]){
      const frame=await page.evaluate(p=>window.__r33PlayCanvas.capture(p),eye);
      assert.equal(frame.queueCompleted,true);
      assert(frame.afterSubmit>frame.beforeSubmit && frame.readyEvents>0);
      assert.deepEqual(frame.viewport,[SIZE,SIZE]);assert.deepEqual(frame.eye,eye);
      assert.equal(frame.resolvedRenderer,receipt.requestedRenderer);
      const png=await page.locator("canvas").screenshot({path:path.join(evidence,name+".png"),animations:"disabled",timeout:15000});
      const live=await page.evaluate(()=>window.__r33PlayCanvas.check());
      assert.equal(live.errors.length,0);
      assert(live.submitVersion>=frame.afterSubmit);
      frames.push({name,...frame,pngBytes:png.length,pngSha256:sha(png),submitAfterScreenshot:live.submitVersion});
      console.log("Actual independent frame:",JSON.stringify(frames.at(-1)));
    }
    assert.equal(frames.length,3);
    assert.equal(requestCounts["/external-classic.ply"],1,"expected one successful ordinary asset fetch");
    assert.equal(errors.length,0,errors.join("\n"));
    assert.equal(nonLoopbackRequests.length,0,nonLoopbackRequests.join("\n"));
    assert.equal(httpFailures.length,0,JSON.stringify(httpFailures));
    allThreeActualFencedFrames=true;
    played={version:browser.version(),profile:launch.profile,mode:launch.mode,flags:launch.options.args,
      playwright:packageInfo.version,playwrightCore:coreInfo.version,display:process.env.DISPLAY,
      vulkanIcd:process.env.TRIA_VULKAN_ICD};
  }catch(e){failure=String(e?.stack||e);console.error(failure);throw e;}
  finally{
    if(initialized&&page&&!page.isClosed()){
      try {const cleanupErrors=await page.evaluate(()=>window.__r33PlayCanvas.dispose()); errors.push(...cleanupErrors);}
      catch(e){errors.push("cleanup: "+String(e));}
    }
    if(context)await context.close();
    if(browser)await browser.close();
    await new Promise(resolve=>server.close(resolve));
    writeReceipt({...receipt, scope:"Actual independent PlayCanvas engine only; software adapter, raster CPU sorting, WebGPU drawing; no editor, Tria rerun or speed comparison",
      allThreeActualFencedFrames:allThreeActualFencedFrames&&errors.length===0,
      frames,errors,nonLoopbackRequests,httpFailures,consoleMessages,requestCounts,browser:played,failure});
    if(!failure&&errors.length)throw Error(errors.join("; "));
  }
}
main().catch(e=>{console.error(String(e?.stack||e));process.exitCode=1;});
