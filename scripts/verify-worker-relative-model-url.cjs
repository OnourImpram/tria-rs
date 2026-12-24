#!/usr/bin/env node
// R33 test-only: real same-origin nested module worker URL base contract.
// It renders CPU pixels from the installed asset-enabled module. No GPU
// renderer, OffscreenCanvas claim, fake worker, global fetch override or external asset.
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const {createServer}=require("node:http");
const {readFile,writeFile}=require("node:fs/promises");
const {mkdirSync}=require("node:fs");
const {resolve,extname,sep}=require("node:path");
const {createHash}=require("node:crypto");

const root=resolve(process.env.TRIA_PACKAGE_DIR||resolve(__dirname,"../packages/tria-web"));
const evidence=process.env.TRIA_WORKER_URL_EVIDENCE_DIR;
assert.ok(evidence,"Set TRIA_WORKER_URL_EVIDENCE_DIR to retain pass/fail evidence");
mkdirSync(evidence,{recursive:true});
const hash=bytes=>createHash("sha256").update(bytes).digest("hex");
async function bounded(promise,ms,label){
  let timer;
  try{return await Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error(label+" timed out")),ms);})]);}
  finally{clearTimeout(timer);}
}
// Known self-authored blue unlit triangle, same geometry/material oracle
// as R27/R31 tested redirect/transport fixture. New exact URL paths/queries.
const blue=Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYPj/HwADAgH/5ncLrgAAAABJRU5ErkJggg==","base64");
const mesh=Buffer.alloc(96);
[-.5,-.5,0,.5,-.5,0,0,.5,0,0,0,1,0,0,1,0,0,1,0,0,1,0,.5,1].forEach((v,i)=>mesh.writeFloatLE(v,i*4));
const document={
  asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
  buffers:[{uri:"./mesh%20data.bin?rev=1",byteLength:mesh.length}],
  bufferViews:[{buffer:0,byteOffset:0,byteLength:36,target:34962},
    {buffer:0,byteOffset:36,byteLength:36,target:34962},{buffer:0,byteOffset:72,byteLength:24,target:34962}],
  accessors:[
    {bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-.5,-.5,0],max:[.5,.5,0]},
    {bufferView:1,componentType:5126,count:3,type:"VEC3"},
    {bufferView:2,componentType:5126,count:3,type:"VEC2"}],
  images:[{uri:"pixel.png?rev=1"}],textures:[{source:0}],
  materials:[{name:"paint",doubleSided:true,pbrMetallicRoughness:{baseColorTexture:{index:0},metallicFactor:0},extensions:{KHR_materials_unlit:{}}}],
  meshes:[{primitives:[{attributes:{POSITION:0,NORMAL:1,TEXCOORD_0:2},material:0}]}],
  nodes:[{name:"triangle",mesh:0}],scenes:[{nodes:[0]}],scene:0,
  extras:{baseURI:"/wrong-document-base/",responseUrl:"/wrong-redirect-base/"}
};
const gltf=Buffer.from(JSON.stringify(document));
const cases=["native-dot","native-root","native-absolute","absolute-object","absolute-string","worker-dot","worker-root","window-base","pre-abort"];
const sourcePath=(name,windowPage=false)=>(windowPage?"/page-base/assets/entry.gltf":"/worker/nested/assets/entry.gltf")+"?case="+name;
const finalPath=name=>"/resolved/"+name+"/model.gltf";
const sidecars=name=>["/resolved/"+name+"/mesh%20data.bin?rev=1","/resolved/"+name+"/pixel.png?rev=1"];
function expectedRequests(name,kind) {
  const src=sourcePath(name,name==="window-base"),final=finalPath(name);
  return kind==="native"?[src,final]:[src,final,...sidecars(name).sort()];
}
function requestCheck(rows,name,kind) {
  const urls=rows.map(x=>x.url);
  const expected=expectedRequests(name,kind);
  assert.deepEqual(urls.slice(0,2),expected.slice(0,2),name+" original and final source route");
  assert.deepEqual(urls.slice(2).sort(),expected.slice(2).sort(),name+" final sidecar requests");
  assert.ok(rows.every(x=>x.method==="GET"),name+" unexpected method");
}
const modelPath=url=>/(?:\.gltf|\.glb|\.bin|\.png)(?:\?|$)/.test(url)||url.startsWith("/resolved/")||url.includes("/assets/");
function describe(bytes) {
  const b=Buffer.from(bytes);assert.equal(b.length,64*64*4);
  const center=4*(32*64+32);let nonBlank=0;
  for(let i=0;i<b.length;i+=4)if(b[i]||b[i+1]||b[i+2]||b[i+3]!==255)nonBlank++;
  return {sha256:hash(b),center:[...b.subarray(center,center+4)],nonBlank};
}
async function saveSnapshot(name,snapshot) {
  const raw=Buffer.from(snapshot.rgba);
  await writeFile(resolve(evidence,name+".rgba"),raw);
  await writeFile(resolve(evidence,name+".scene.json"),snapshot.json);
  return {pixels:describe(raw),sceneSha256:hash(Buffer.from(snapshot.json)),nodes:snapshot.nodes,
    frameCount:snapshot.frameCount,prior:snapshot.prior};
}
function unchanged(row) {
  return row.before.pixels.sha256===row.after.pixels.sha256 &&
    row.before.sceneSha256===row.after.sceneSha256 && row.before.nodes===row.after.nodes &&
    row.before.prior===row.after.prior && row.before.frameCount+1===row.after.frameCount;
}
function requireBlue(row) {
  assert.equal(row.ok,true,row.name+" SDK import failed: "+JSON.stringify(row.rejection));
  assert.deepEqual(row.model,{name:"entry.gltf",width:1,childName:"triangle"});
  assert.deepEqual(row.after.pixels.center,[0,0,255,255],row.name+" exact imported blue center");
  assert.ok(row.after.nodes>row.before.nodes && row.after.pixels.sha256!==row.before.pixels.sha256);
  assert.ok(row.before.pixels.nonBlank>0 && row.before.prior==="prior" && row.after.prior==="prior");
  assert.equal(row.after.frameCount,row.before.frameCount+1);
  assert.ok(row.progress.some(p=>p.phase==="import"),"actual successful import progress");
  requestCheck(row.requests,row.name,"model");
}
function requireRelativeRejection(row) {
  return row.ok===false && row.rejection?.name==="TypeError" &&
    /URL|Invalid URL/i.test(row.rejection.message) &&
    row.requests.length===0 && row.progress.length===0 && unchanged(row);
}
async function main(){
  const workerModule=await readFile(resolve(__dirname,"worker-relative-model-fixture.mjs"));
  const requests=[];
  const server=createServer(async(req,res)=>{
    const url=new URL(req.url,"http://localhost");
    const path=url.pathname;
    // Note actual server request paths, not client mock or inferred URL.
    if(modelPath(req.url))requests.push({method:req.method,url:req.url});
    const send=(status,type,body,headers={})=>res.writeHead(status,{"Content-Type":type,"Cache-Control":"no-store",...headers}).end(body);
    if(path==="/main/index.html")
      return send(200,"text/html",'<html><head><base href="/page-base/"></head><body>Worker relative model URL probe</body></html>');
    if(path==="/worker/nested/engine-worker.mjs")return send(200,"text/javascript",workerModule);
    if(path==="/worker/nested/assets/entry.gltf"||path==="/page-base/assets/entry.gltf"){
      const c=url.searchParams.get("case");
      // Page-base and worker paths have distinct allowlists, so a wrong base
      // cannot accidentally return the same successful fixture.
      if(cases.includes(c) && (path.startsWith("/page-base/")?c==="window-base":c!=="window-base"))
        return send(302,"text/plain","redirect",{"Location":finalPath(c)});
      return send(404,"text/plain","wrong relative base");
    }
    const side=path.match(/^\/resolved\/([a-z-]+)\/(model\.gltf|mesh%20data\.bin|pixel\.png)$/);
    if(side&&cases.includes(side[1])){
      if(side[2]==="model.gltf" && url.search==="")return send(200,"model/gltf+json",gltf);
      if(side[2]==="mesh%20data.bin" && url.search==="?rev=1")return send(200,"application/octet-stream",mesh);
      if(side[2]==="pixel.png" && url.search==="?rev=1")return send(200,"image/png",blue);
      return send(404,"text/plain","wrong sidecar query");
    }
    const file=resolve(root,"."+path);
    if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return send(404,"text/plain","not a fixture");
    try{send(200,({".wasm":"application/wasm",".js":"text/javascript"})[extname(file)]||"application/octet-stream",await readFile(file));}
    catch{send(404,"text/plain","missing installed SDK file");}
  });
  await new Promise((r,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",r);});
  const origin="http://127.0.0.1:"+server.address().port;
  const report={schema:1,status:"INCOMPLETE_OR_UNEXPECTED",pass:false,scope:"Actual dedicated module worker CPU rendering of asset-enabled installed SDK; no GPU renderer or external network fixture.",
    fixture:{sourceSha256:hash(gltf),sourceBytes:gltf.length,meshSha256:hash(mesh),meshBytes:mesh.length,pngSha256:hash(blue),pngBytes:blue.length},
    origin,native:[],models:[],pageErrors:[],workerErrors:[],requests:[]};
  let browser,page;
  try{
    browser=await chromium.launch({headless:true});
    report.browser=browser.version();
    page=await browser.newPage();
    page.on("pageerror",error=>report.pageErrors.push(String(error.message).slice(0,2048)));
    await page.goto(origin+"/main/index.html");
    report.reached="create-real-worker";
    await bounded(page.evaluate(()=>{
      const worker=new Worker("/worker/nested/engine-worker.mjs",{type:"module"});
      let serial=0;const pending=new Map(),errors=[];
      worker.addEventListener("error",e=>{
        errors.push(String(e.message));for(const x of pending.values())x.reject(Error(e.message));pending.clear();
      });
      worker.addEventListener("messageerror",()=>{errors.push("worker messageerror");for(const x of pending.values())x.reject(Error("worker messageerror"));pending.clear();});
      worker.addEventListener("message",event=>{
        const {serial,ok,value,error}=event.data??{},p=pending.get(serial);
        if(!p){errors.push("unexpected worker serial "+serial);return;}
        pending.delete(serial);if(ok)p.resolve(value);else p.reject(Object.assign(Error(error.message),{code:error.code,name:error.name}));
      });
      globalThis.workerProbe={errors,call(kind,spec){
        const id=++serial;
        return new Promise((resolve,reject)=>{pending.set(id,{resolve,reject});worker.postMessage({serial:id,kind,spec});});
      },close(){if(pending.size)throw Error("worker requests not drained");worker.terminate();}};
    }),5000,"real worker construction");
    const workerCall=(kind,spec)=>bounded(page.evaluate(({kind,spec})=>workerProbe.call(kind,spec),{kind,spec}),45000,"worker "+kind);
    report.reached="worker-scope";report.worker=await workerCall("scope");
    assert.equal(report.worker.workerScope,true);assert.equal(report.worker.documentType,"undefined");
    assert.equal(report.worker.windowType,"undefined");assert.equal(report.worker.baseURI,null);
    assert.equal(report.worker.href,origin+"/worker/nested/engine-worker.mjs");
    assert.equal(report.worker.moduleVersion,"1.0.0");assert.equal(report.worker.secureContext,true);
    for(const [name,url] of [["native-dot","./assets/entry.gltf?case=native-dot"],["native-root",sourcePath("native-root")],["native-absolute",origin+sourcePath("native-absolute")]]){
      report.reached=name;const offset=requests.length,value=await workerCall("native",{url});
      const bytes=Buffer.from(value.bytes);await writeFile(resolve(evidence,name+"-source.json"),bytes);
      const {bytes:unused,...meta}=value,row={name,...meta,sourceSha256:hash(bytes),sourceBytes:bytes.length,requests:requests.slice(offset)};
      report.native.push(row);
      assert.equal(value.ok,true);assert.equal(value.status,200);assert.equal(value.redirected,true);
      assert.equal(value.requestUrl,origin+sourcePath(name));assert.equal(value.responseUrl,origin+finalPath(name));
      assert.equal(row.sourceSha256,report.fixture.sourceSha256);requestCheck(row.requests,name,"native");
    }
    const model=async(name,valueCall)=>{
      report.reached=name;const offset=requests.length;
      const value=await valueCall();
      const {before,after,...meta}=value;
      const row={name,...meta,before:await saveSnapshot(name+"-before",before),after:await saveSnapshot(name+"-after",after),requests:requests.slice(offset)};
      report.models.push(row);console.log("WORKER_MODEL_URL_CASE "+JSON.stringify(row));return row;
    };
    // Absolute SDK positive controls precede relative cases so a worker/module
    // or importer failure cannot be mislabeled as the URL-base defect.
    const absObject=await model("absolute-object",()=>workerCall("model",{url:origin+sourcePath("absolute-object"),form:"url-object"}));
    requireBlue(absObject);
    const absString=await model("absolute-string",()=>workerCall("model",{url:origin+sourcePath("absolute-string"),form:"string"}));
    requireBlue(absString);assert.equal(absString.after.pixels.sha256,absObject.after.pixels.sha256);
    // Browser document base retains priority over its own location path.
    report.reached="window-base-scope";
    report.window=await bounded(page.evaluate(async()=>{
      const m=await import("/worker/nested/engine-worker.mjs");return m.scopeInfo();
    }),45000,"window SDK module");
    assert.equal(report.window.workerScope,false);assert.equal(report.window.baseURI,origin+"/page-base/");
    assert.equal(report.window.href,origin+"/main/index.html");
    const windowBase=await model("window-base",()=>bounded(page.evaluate(async()=>{
      const m=await import("/worker/nested/engine-worker.mjs");return m.modelCase({url:"./assets/entry.gltf?case=window-base",form:"string"});
    }),45000,"window relative SDK control"));
    requireBlue(windowBase);assert.equal(windowBase.after.pixels.sha256,absObject.after.pixels.sha256);

    const relative=[];
    relative.push(await model("worker-dot",()=>workerCall("model",{url:"./assets/entry.gltf?case=worker-dot",form:"string"})));
    relative.push(await model("worker-root",()=>workerCall("model",{url:sourcePath("worker-root"),form:"string"})));
    const preAbort=await model("pre-abort",()=>workerCall("model",{url:"./assets/entry.gltf?case=pre-abort",form:"string",abort:true}));
    assert.equal(preAbort.ok,false);assert.equal(preAbort.rejection?.name,"AbortError");
    assert.deepEqual(preAbort.requests,[]);assert.deepEqual(preAbort.progress,[]);assert.ok(unchanged(preAbort),"pre-abort mutated prior scene");
    report.reached="verify-worker-cleanup";
    report.workerErrors=await bounded(page.evaluate(()=>{const errors=workerProbe.errors.slice();workerProbe.close();return errors;}),3000,"worker cleanup");
    assert.deepEqual(report.workerErrors,[]);assert.deepEqual(report.pageErrors,[]);
    // Every independent engine must actually draw the same visible prior
    // sentinel, including rejection cases. Do not accept a blank baseline.
    for(const row of report.models){
      assert.ok(row.before.pixels.nonBlank>0 && row.before.prior==="prior",row.name+" visible prior control");
      assert.deepEqual(row.before.pixels.center,[0,0,0,255],row.name+" prior leaves center clear");
      assert.equal(row.before.pixels.sha256,absObject.before.pixels.sha256);
      assert.equal(row.before.nodes,absObject.before.nodes);
    }
    if(relative.every(row=>row.ok)){
      for(const row of relative){requireBlue(row);assert.equal(row.after.pixels.sha256,absObject.after.pixels.sha256);}
      report.status="RELATIVE_WORKER_GREEN";report.pass=true;
    }else if(relative.every(requireRelativeRejection)){
      // This is intentionally a red TARGET, proof from controlled actual
      // browser behavior (not any process failure). Healthy controls retained.
      report.status="OBSERVED_RELATIVE_WORKER_PREFETCH_REJECTION";report.pass=false;process.exitCode=1;
    }else{
      report.status="UNEXPECTED_RELATIVE_RESULT";report.pass=false;process.exitCode=1;
    }
  }catch(error){
    report.error=String(error?.message??error);report.pass=false;report.status="INCOMPLETE_OR_UNEXPECTED";process.exitCode=1;
    if(page)report.workerErrors=await bounded(page.evaluate(()=>globalThis.workerProbe?.errors??[]),3000,"failure worker errors").catch(()=>[]);
  }finally{
    report.requests=requests.slice();
    await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n");
    console.log(JSON.stringify(report));
    await browser?.close();await new Promise(r=>server.close(r));
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
