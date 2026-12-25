// Hosted/local acceptance runner for two explicit, previously obtained tarballs.
// No registry fetch, publish, browser GPU or compiler step is part of this script.
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { basename, join, resolve, sep } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { boundedFile, sha, verifyThreeArchive, verifyThreeInstall } from "./three-glb-bridge/three-pin.mjs";

const recipe=fileURLToPath(new URL("three-glb-bridge/",import.meta.url));
function args(argv) {
  const opts={};
  for(let i=0;i<argv.length;i+=2){
    const [k,v]=argv.slice(i,i+2);
    if(!["--three","--tria","--tria-report","--out"].includes(k)||!v||Object.hasOwn(opts,k)) throw Error("Usage: node scripts/three-glb-bridge.mjs --three three-0.188.0.tgz --tria tria-rs-web-1.0.0.tgz --tria-report web-package-report.json --out evidence-directory");
    opts[k]=resolve(v);
  }
  assert.equal(Object.keys(opts).length,4,"all four arguments required");
  return opts;
}
const opt=args(process.argv.slice(2)),out=opt["--out"];
mkdirSync(out,{recursive:true});assert.equal(readdirSync(out).length,0,"evidence directory must be empty");
const writeJson=(name,data)=>writeFileSync(join(out,name),JSON.stringify(data,null,2)+"\n");
let stage,server,browser;
const blocked=[],pageErrors=[],requests=new Set();
let phase="verify local archives";
try {
  const inputThree=verifyThreeArchive(opt["--three"]);
  const triaReport=JSON.parse(boundedFile(opt["--tria-report"],1024*1024).toString("utf8"));
  const triaBytes=boundedFile(opt["--tria"]);
  assert.equal(triaReport.name,"@tria-rs/web");
  assert.equal(sha(triaBytes),triaReport.archiveSha256,"Tria package is not the proven local tarball");
  assert.equal(triaBytes.length,triaReport.archiveBytes);
  assert.equal(basename(opt["--tria"]),triaReport.archive,"Tria archive name differs from its receipt");
  assert(triaReport.firstCpuWitness && triaReport.ribbonWitness,"missing actual packed consumer witnesses");
  stage=mkdtempSync(join(tmpdir(),"tria-three-bridge-"));
  phase="offline install";
  writeFileSync(join(stage,"package.json"),JSON.stringify({name:"tria-glb-bridge-test",private:true,type:"module"}));
  // Install verified copies, not mutable original paths. Offline and no lifecycle scripts.
  const threeFile=join(stage,"three-0.188.0.tgz"),triaFile=join(stage,triaReport.archive);
  copyFileSync(opt["--three"],threeFile);writeFileSync(triaFile,triaBytes);
  assert.equal(verifyThreeArchive(threeFile).sha256,inputThree.sha256);
  const install=spawnSync("npm",["install","--offline","--ignore-scripts","--no-audit","--no-fund","--no-package-lock",threeFile,triaFile],{
    cwd:stage,encoding:"utf8",timeout:120000,maxBuffer:2*1024*1024,env:{...process.env,npm_config_offline:"true",npm_config_ignore_scripts:"true",npm_config_audit:"false",npm_config_fund:"false",npm_config_update_notifier:"false"},
  });
  writeFileSync(join(out,"offline-install.log"),(install.stdout??"")+(install.stderr??""));
  if(install.error)throw install.error;
  assert.equal(install.status,0,"offline install failed; see log");
  const installedThree=verifyThreeInstall(stage);
  const packageDir=join(stage,"node_modules","@tria-rs","web");
  const meta=JSON.parse(readFileSync(join(packageDir,"package.json"),"utf8"));
  assert.equal(meta.name,triaReport.name);assert.equal(meta.version,triaReport.version);
  const binding=JSON.parse(readFileSync(join(packageDir,"wasm/BUILD_BINDING.json"),"utf8"));
  assert.equal(binding.mode,"fresh_build");
  for(const [kind,file] of [["cpu","tria_wasm_bg.wasm"],["gpu","tria_wasm_gpu_bg.wasm"]]){
    const info=triaReport.wasm[kind];const b=boundedFile(join(packageDir,"wasm",file));
    assert.equal(info.file,file);assert.equal(b.length,info.bytes);assert.equal(sha(b),info.sha256);
    assert.equal(binding.outputs["packages/tria-web/wasm/"+file],info.sha256);
  }
  for(const file of ["bridge-export.html","export-bridge.mjs","bridge-import.mjs"])copyFileSync(join(recipe,file),join(stage,file));
  phase="browser export";
  // A loopback server serves only the original recipe and official Three.js JS files.
  // No Tria package, tarball, other local file or external origin is exposed.
  const canonical=realpathSync(stage);
  server=createServer((req,res)=>{
    try {
      const pathname=decodeURIComponent(new URL(req.url,"http://127.0.0.1").pathname);
      const own=pathname==="/bridge-export.html"||pathname==="/export-bridge.mjs";
      const upstream=pathname.startsWith("/node_modules/three/")&&pathname.endsWith(".js");
      if(req.method!=="GET"||(!own&&!upstream)){res.writeHead(404);res.end();return;}
      const actual=realpathSync(resolve(canonical,pathname.slice(1)));
      const permitted=own?canonical+sep:join(canonical,"node_modules","three")+sep;
      if(!actual.startsWith(permitted)){res.writeHead(403);res.end();return;}
      const body=boundedFile(actual,8*1024*1024);
      res.writeHead(200,{"Content-Type":pathname.endsWith(".html")?"text/html; charset=utf-8":"text/javascript; charset=utf-8",
        "Content-Security-Policy":"default-src 'none'; script-src 'self' 'unsafe-inline'; connect-src 'self' blob:; img-src 'self' blob:; style-src 'unsafe-inline'"});res.end(body);
    } catch {res.writeHead(404);res.end();}
  });
  await new Promise((ok,fail)=>{server.once("error",fail);server.listen(0,"127.0.0.1",ok);});
  const origin=`http://127.0.0.1:${server.address().port}`;
  const {chromium}=await import("playwright"); // preinstalled browser harness; no implicit installation
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BIN||undefined,
    args:["--disable-background-networking","--disable-component-update","--disable-sync","--disable-default-apps","--no-first-run","--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1"]});
  const context=await browser.newContext({serviceWorkers:"block",acceptDownloads:false});
  await context.route("**/*",route=>{
    const target=route.request().url();requests.add(target);
    if(new URL(target).origin!==origin){blocked.push(target);return route.abort();}
    return route.continue();
  });
  const page=await context.newPage();page.on("pageerror",e=>pageErrors.push(e.message));
  await page.goto(origin+"/bridge-export.html",{waitUntil:"load",timeout:15000});
  const result=await page.evaluate(async()=>{
    const {exportBridge}=await import("./export-bridge.mjs");
    const {glb,receipt}=await Promise.race([exportBridge(),new Promise((_,reject)=>setTimeout(()=>reject(new Error("GLB exporter timeout")),15000))]);
    return {bytes:Array.from(new Uint8Array(glb)),receipt};
  });
  assert.deepEqual(blocked,[],"browser attempted a non-loopback URL");
  assert.deepEqual(pageErrors,[],"browser exporter page errors");
  const glb=Buffer.from(result.bytes);
  assert.equal(glb.length,result.receipt.bytes); assert.equal(sha(glb),result.receipt.sha256);
  const glbPath=join(out,"bridge.glb");writeFileSync(glbPath,glb);
  const browserInfo={version:browser.version(),renderer:"none",loopbackRequests:[...requests].map(x=>new URL(x).pathname).sort(),blockedExternalRequests:blocked};
  writeJson("three-export-receipt.json",{...result.receipt,browser:browserInfo});
  phase="installed Tria CPU import";
  const consumer=spawnSync(process.execPath,[join(stage,"bridge-import.mjs"),glbPath,out],{
    cwd:stage,encoding:"utf8",timeout:30000,maxBuffer:2*1024*1024,
  });
  writeFileSync(join(out,"tria-import.log"),(consumer.stdout??"")+(consumer.stderr??""));
  if(consumer.error)throw consumer.error;
  assert.equal(consumer.status,0,"Tria CPU bridge verification failed; see log");
  const witness=JSON.parse(readFileSync(join(out,"witness.json"),"utf8"));
  assert.equal(witness.glbSha256,result.receipt.sha256);assert.equal(witness.wasmSha256,triaReport.wasm.gpu.sha256);
  const png=boundedFile(join(out,"bridge.png"));assert.equal(sha(png),witness.pngSha256);
  writeJson("report.json",{
    status:"PASS",scope:"official Three.js binary export -> actual installed Tria CPU import/render/pick; no renderer comparison",
    three:inputThree,installedThree,tria:{name:meta.name,version:meta.version,archiveSha256:triaReport.archiveSha256,archiveBytes:triaBytes.length},
    scripts:Object.fromEntries(["export-bridge.mjs","bridge-export.html","bridge-import.mjs","three-pin.mjs"].map(file=>[file,sha(readFileSync(join(recipe,file)))])),
    runnerSha256:sha(readFileSync(fileURLToPath(import.meta.url))),
    browser:browserInfo,export:result.receipt,witness,
  });
  console.log("Verified Three.js r188 GLB bridge via actual installed Tria CPU SDK:",result.receipt.sha256,witness.hit,witness.bounds,witness.pngSha256);
} catch(error){
  writeJson("failure.json",{status:"FAIL",phase,message:String(error),blockedExternalRequests:blocked,pageErrors});
  throw error;
} finally {
  try { await browser?.close(); }
  finally {
    if(server?.listening)await new Promise(ok=>server.close(ok));
    if(stage)rmSync(stage,{recursive:true,force:true});
  }
}
