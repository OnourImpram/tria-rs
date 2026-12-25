#!/usr/bin/env node
// R40 test-only real WebCodecs texture interop, exact installed package.
// Baseline classification is specific: 4 real independent lanes, 8 target
// create/update errors, and all existing/closed-frame controls green.
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const {createServer}=require("node:http");
const {readFile,mkdir,writeFile,readdir}=require("node:fs/promises");
const {resolve,sep,extname}=require("node:path");
const {REFERENCE,digest,verifyPackage}=require("./r40-videoframe-package.cjs");
const ENTRIES=["cpu","asset-module"],SCOPES=["window","worker"];
const FIXTURE=resolve(__dirname,"r40-videoframe-texture-fixture.mjs");
const INFO=e=>({name:String(e?.name),message:String(e?.message??e)});
function bounded(p,ms,label){
  let id;return Promise.race([p,new Promise((_,rej)=>id=setTimeout(()=>rej(Error(label+" timed out")),ms))]).finally(()=>clearTimeout(id));
}
function bytes(v) {
  assert.ok(Array.isArray(v)&&v.length>0&&v.every(x=>Number.isInteger(x)&&x>=0&&x<=255),"actual byte array");
  return Buffer.from(v);
}
async function archive(value,prefix,dir,seen) {
  if(Array.isArray(value))return Promise.all(value.map((x,i)=>archive(x,prefix+"-"+i,dir,seen)));
  if(value===null||typeof value!=="object")return value;
  const out={};
  for(const [k,v]of Object.entries(value)) {
    const name=prefix+"-"+k;
    assert.ok(/^[a-zA-Z0-9_-]+$/.test(name),"safe evidence name");
    if((k==="rgba"||k==="data")&&Array.isArray(v)){
      const file=name+".rgba",b=bytes(v);assert.ok(!seen.has(file));seen.add(file);
      await writeFile(resolve(dir,file),b,{flag:"wx"});
      out[k]={file,bytes:b.length,sha256:digest(b)};
    }else if(k==="scene"&&typeof v==="string"){
      const file=name+".scene.json",b=Buffer.from(v);assert.ok(!seen.has(file));seen.add(file);
      JSON.parse(v);await writeFile(resolve(dir,file),b,{flag:"wx"});
      out[k]={file,bytes:b.length,sha256:digest(b)};
    }else out[k]=await archive(v,name,dir,seen);
  }
  return out;
}
async function main() {
  const root=resolve(process.env.TRIA_PACKAGE_DIR||"");
  const reportPath=resolve(process.env.TRIA_R40_PACKAGE_REPORT||"");
  const output=resolve(process.env.TRIA_R40_VIDEOFRAME_EVIDENCE_DIR||"");
  assert.ok(process.env.TRIA_PACKAGE_DIR&&process.env.TRIA_R40_PACKAGE_REPORT&&process.env.TRIA_R40_VIDEOFRAME_EVIDENCE_DIR,"exact package/report/evidence env required");
  await mkdir(output,{recursive:false});
  const report={schema:1,qualification:"Actual Chromium window and dedicated worker CPU rendering from direct VideoFrame; no codec, GPU renderer, transfer, physical hardware or timing claim.",package:null,packageAfter:null,cases:[],errors:[],requests:[]};
  let browser,server;
  try{
    report.package=verifyPackage(root,reportPath);
    const files=report.package.files;
    const fixture=await readFile(FIXTURE);report.fixtureSha256=digest(fixture);
    const routes=new Set(["/","/favicon.ico","/r40-videoframe-texture-fixture.mjs"]);
    server=createServer(async(req,res)=>{
      let row={method:req.method,path:"",search:"",status:500};
      try{
        const u=new URL(req.url,"http://127.0.0.1");
        row.path=u.pathname;row.search=u.search;
        if(req.method!=="GET"){row.status=405;res.writeHead(405).end();return;}
        if(u.pathname==="/"){row.status=200;res.writeHead(200,{"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store"}).end("<!doctype html><title>R40 genuine VideoFrame</title><body></body>");return;}
        if(u.pathname==="/favicon.ico"){row.status=204;res.writeHead(204).end();return;}
        if(u.pathname==="/r40-videoframe-texture-fixture.mjs"){
          row.status=200;res.writeHead(200,{"Content-Type":"text/javascript; charset=utf-8","Cache-Control":"no-store"}).end(fixture);return;}
        const n=u.pathname.slice(1);const f=resolve(root,n);
        if(!f.startsWith(root+sep)||!Object.hasOwn(files,n)||!/^dist\/.*\.js$|^wasm\/.*\.(js|wasm)$/.test(n)){
          row.status=404;res.writeHead(404).end();return;
        }
        const b=await readFile(f);assert.equal(digest(b),files[n].sha256);assert.equal(b.length,files[n].bytes);
        row.status=200;row.sha256=digest(b);row.bytes=b.length;
        res.writeHead(200,{"Content-Type":extname(f)===".wasm"?"application/wasm":"text/javascript; charset=utf-8","Cache-Control":"no-store"}).end(b);
      }catch(e){row.error=INFO(e);if(!res.headersSent)res.writeHead(500);res.end();}
      finally{report.requests.push(row);}
    });
    await new Promise((ok,err)=>{server.once("error",err);server.listen(0,"127.0.0.1",ok);});
    const origin="http://127.0.0.1:"+server.address().port;
    browser=await chromium.launch({headless:true});
    report.browser=browser.version();report.node=process.version;report.launch={engine:"chromium",headless:true,localLoopback:true};
    for(const scope of SCOPES)for(const entry of ENTRIES) {
      const name=scope+"-"+entry,dir=resolve(output,name);await mkdir(dir);
      const start=report.requests.length,ctx=await browser.newContext(),page=await ctx.newPage();
      const pageErrors=[];
      page.on("pageerror",e=>pageErrors.push(INFO(e)));
      let actual=null;
      try{
        await page.goto(origin+"/",{waitUntil:"load"});
        actual=await bounded(page.evaluate(async({scope,entry})=>{
          if(scope==="window"){
            const mod=await import("/r40-videoframe-texture-fixture.mjs");
            return mod.runVideoFrame(entry,"window");
          }
          return new Promise((resolve,reject)=>{
            const worker=new Worker("/r40-videoframe-texture-fixture.mjs?entry="+encodeURIComponent(entry),{type:"module"});
            worker.onmessage=e=>{worker.terminate();resolve(e.data);};
            worker.onerror=e=>{worker.terminate();reject(Error(e.message));};
          });
        },{scope,entry}),40000,name+" actual browser lane");
      }catch(e){pageErrors.push(INFO(e));}
      finally{await ctx.close();}
      const end=report.requests.length;
      const seen=new Set(),clean=actual?await archive(actual,"actual",dir,seen):null;
      const row={name,scope,entry,requestStart:start,requestEnd:end,pageErrors,actual:clean,rawFiles:[...seen].sort()};
      await writeFile(resolve(dir,"case-report.json"),JSON.stringify(row,null,2)+"\n",{flag:"wx"});
      report.cases.push(row);
      console.log("R40_VIDEOFRAME_CASE "+JSON.stringify({name,classification:actual?.classification??"inconclusive",complete:actual?.ok===true&&pageErrors.length===0,rawFiles:seen.size}));
    }
    report.packageAfter=verifyPackage(root,reportPath);
    assert.deepEqual(report.packageAfter,report.package,"same exact 65 package members after all four lanes");
    assert.equal(report.cases.length,4);
    const next=requests=>requests.filter(q=>q.status===200).map(q=>q.path);
    for(const q of report.cases){
      assert.ok(q.actual?.ok===true&&q.actual.phase==="finished"&&q.actual.errors.length===0&&q.pageErrors.length===0,"all actual controls completed");
      const requests=report.requests.slice(q.requestStart,q.requestEnd),paths=next(requests);
      assert.ok(requests.length>0&&requests.every(r=>r.method==="GET"&&(r.status===200||r.path==="/favicon.ico"&&r.status===204)&&!r.error),"no unexpected routes");
      assert.equal(paths.filter(p=>p==="/").length,1);assert.equal(paths.filter(p=>p==="/r40-videoframe-texture-fixture.mjs").length,1);
      const module=q.entry==="cpu"?"/dist/index.js":"/dist/gpu.js";
      const wasm=q.entry==="cpu"?"/wasm/tria_wasm_bg.wasm":"/wasm/tria_wasm_gpu_bg.wasm";
      const other=q.entry==="cpu"?"/wasm/tria_wasm_gpu_bg.wasm":"/wasm/tria_wasm_bg.wasm";
      assert.ok(paths.includes(module)&&paths.filter(p=>p===wasm).length===1&&!paths.includes(other),"actual correct installed module/wasm routes");
    }
    const states=report.cases.map(r=>r.actual.classification);
    if(states.every(v=>v==="confirmed_guarded_red"))report.status="OBSERVED_DIRECT_VIDEOFRAME_UNSUPPORTED";
    else if(states.every(v=>v==="no_gap_observed"))report.status="DIRECT_VIDEOFRAME_TEXTURES_SUPPORTED";
    else throw Error("mixed behavior: inconclusive");
    report.classification=states[0];report.pass=report.classification==="no_gap_observed";report.complete=true;
  }catch(e){report.errors.push(INFO(e));report.status="INCONCLUSIVE";report.complete=false;report.pass=false;report.classification="inconclusive";}
  finally{
    if(browser)await browser.close().catch(e=>report.errors.push(INFO(e)));
    if(server)await new Promise(ok=>server.close(ok));
    if(report.errors.length){report.status="INCONCLUSIVE";report.complete=false;report.pass=false;report.classification="inconclusive";}
    await writeFile(resolve(output,"report.json"),JSON.stringify(report,null,2)+"\n",{flag:"wx"});
    console.log(JSON.stringify({status:report.status,classification:report.classification,pass:report.pass,complete:report.complete,cases:report.cases.length}));
    process.exitCode=report.classification==="no_gap_observed"?0:report.classification==="confirmed_guarded_red"?1:2;
  }
}
main().catch(e=>{console.error(e);process.exitCode=2;});
