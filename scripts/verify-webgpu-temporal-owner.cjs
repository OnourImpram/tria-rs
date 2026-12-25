#!/usr/bin/env node
// R40 test-only: actual renderer temporal history ownership across independent engines.
// No product edit, mock native commands, fallback, external assets, or synthetic temporal history.
const assert = require("node:assert/strict");
const {createServer}=require("node:http");
const {readFile,writeFile,mkdir,readdir,realpath}=require("node:fs/promises");
const {resolve,extname,sep,relative}=require("node:path");
const {createHash}=require("node:crypto");
const {sdkFeatureLaunchOptions}=require("./browser-launch.cjs");
const {installStudioGpuFence}=require("./studio-gpu-fence.cjs");
// Exact final R39 installed baseline; no report-derived expected pins.
const REFERENCE=Object.freeze({
  "commit": "1f5a977e8ba2483683a30eb0477fcaf36140da16",
  "tree": "66008101d278b87d60c81bd4cd431864d75f2cb4",
  "buildSource": "04ffe8631f285cbea4fd8d1aba6966dad6e6412f",
  "buildHelper": "d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723",
  "freshRun": 51703811442,
  "freshJob": 159831301524,
  "artifactId": 17816762699,
  "archiveSha256": "59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d",
  "npmSha256": "9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7",
  "npmBytes": 2426951,
  "npmReportSha256": "b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655",
  "npmMembers": 65,
  "unpackedBytes": 7522214,
  "bindingSha256": "33b2e64ab255a4f1cfddc446cc244ddb567593a18fa52658729fbf1cda78c092",
  "bindingInputSha256": "acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "f6807eceb8d997250f321e62255912bf668a025d7ee7d009394688734a7bbf1f",
  "gpuBlob": "40ffb8dccc9ede33c123fb400dec0a1e4957dfe4",
  "gpuSourceSha256": "8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c",
  "gpuSourceBytes": 17426,
  "typesBlob": "bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c",
  "typesSourceSha256": "156194b27f7561f554c2adfe45afcf4d8ff39e1cde2b16c56ee7014d967e6e13",
  "typesSourceBytes": 29543,
  "gpuJsSha256": "e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76",
  "cpuWasmSha256": "53558547f5fa7703bd9942abb3492cd430c6f990449b13bf9817e9187556185c",
  "gpuWasmSha256": "b8ddec1339a747f54088311d371a25c4be2164aa0336ed753f850efa398fa5ee",
  "sourceInputs": {
    "crates/tria-wasm/src/gpu.rs": "a47c024f2ebe24e69d2d2b57a67e2377c136e43be4e6c1d1589278d7bed4aa2e",
    "crates/tria-wasm/src/lib.rs": "80daaba175cf8c5b51ab63031e428115aa4cef35bb8de85ac6b261bd50a3cb12",
    "crates/tria-wgpu/src/presenter.rs": "ff6de6c15d4f614d6a7d3c7bc9b9b07562a65a2c00cfb04524a77967a9f708bd",
    "crates/tria-wgpu/src/gpu.rs": "0ddfa178b301a237cbce210af3b3c727cfcb21101820ac4e467571e06eb38977",
    "crates/tria-wgpu/src/gpu_types_v6.rs": "b03058692003917bcbafd17ebb4bfda304cabd3925882367466f8d750c1f8223",
    "crates/tria-wgpu/shaders/advanced_v6.wgsl": "909042ecc39afebdea79002ebe076439fc5ac3e84dc054e8823fda5e92200768",
    "crates/tria-wgpu/src/scene.rs": "ab39b78db3f9878cf3dd2c4c2ec594226b75614289af1b0499ef331e8a4542ee",
    "crates/tria-wgpu/src/pipeline.rs": "5bd319d9461b790084a2c9600489c2c9feebce6446a888ed179d61515acb8752",
    "crates/tria-render/src/frame.rs": "65dae1919eb2e65a631807dcd00e77f4586afe568932e8b4684b81b948c39e0a"
  }
});
const D=b=>createHash("sha256").update(b).digest("hex");
const err=e=>({name:String(e?.name??typeof e),code:e?.code??null,message:String(e?.message??e).slice(0,2048)});
const equal=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
const bounded=async(p,ms,label)=>{let t;try{return await Promise.race([p,new Promise((_,reject)=>{t=setTimeout(()=>reject(Error(label+" timed out")),ms);})]);}finally{clearTimeout(t);}};
async function packageInventory(root){
  const found={};
  async function visit(dir){
    for(const item of await readdir(dir,{withFileTypes:true})){
      const p=resolve(dir,item.name);assert.ok(!item.isSymbolicLink(),"package symlink");
      if(item.isDirectory())await visit(p);
      else{assert.ok(item.isFile(),"nonregular package member");const n=relative(root,p).split(sep).join("/"),b=await readFile(p);found[n]={bytes:b.length,sha256:D(b)};}
    }
  }
  await visit(root);return found;
}
async function verifyPackage(root){
  assert.ok(process.env.TRIA_R40_PACKAGE_REPORT,"exact verified npm package report path required");
  const r=REFERENCE,actual=await packageInventory(root),bytes=await readFile(process.env.TRIA_R40_PACKAGE_REPORT);
  assert.equal(D(bytes),r.npmReportSha256);const report=JSON.parse(bytes);
  assert.equal(report.name,"@tria-rs/web");assert.equal(report.version,"1.0.0");
  assert.equal(report.archiveSha256,r.npmSha256);assert.equal(report.archiveBytes,r.npmBytes);assert.equal(report.unpackedBytes,r.unpackedBytes);
  const expected={};
  for(const {path,bytes,sha256} of report.files){assert.ok(!Object.hasOwn(expected,path)&&!path.startsWith("/")&&!path.split("/").includes(".."));expected[path]={bytes,sha256};}
  assert.equal(report.files.length,r.npmMembers);assert.equal(Object.keys(actual).length,r.npmMembers);assert.deepEqual(actual,expected);
  const gitBlob=b=>createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex");
  for(const [name,blob,sha,size] of [["src/gpu.ts",r.gpuBlob,r.gpuSourceSha256,r.gpuSourceBytes],["src/types.ts",r.typesBlob,r.typesSourceSha256,r.typesSourceBytes]]){
    const b=await readFile(resolve(root,name));assert.equal(gitBlob(b),blob);assert.deepEqual(actual[name],{bytes:size,sha256:sha});
  }
  for(const [name,hash] of [["dist/gpu.js",r.gpuJsSha256],["wasm/BUILD_BINDING.json",r.bindingSha256],["wasm/SOURCES.sha256",r.stampSha256],["wasm/tria_wasm_bg.wasm",r.cpuWasmSha256],["wasm/tria_wasm_gpu_bg.wasm",r.gpuWasmSha256]])
    assert.equal(actual[name].sha256,hash);
  const binding=JSON.parse(await readFile(resolve(root,"wasm/BUILD_BINDING.json")));
  assert.equal(binding.schema,"tria-build-input-binding-v1");assert.equal(binding.kind,"web");assert.equal(binding.mode,"fresh_build");
  assert.equal(binding.inputs.sha256,r.bindingInputSha256);assert.equal(Object.keys(binding.inputs.files).length,r.bindingInputs);assert.equal(Object.keys(binding.outputs).length,r.bindingOutputs);
  const canonical=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
  assert.equal(D(Buffer.from(JSON.stringify(canonical))),r.bindingInputSha256);
  for(const [path,hash] of Object.entries(binding.outputs)){assert.ok(path.startsWith("packages/tria-web/"));assert.equal(actual[path.slice("packages/tria-web/".length)].sha256,hash);}
  for(const [path,hash] of Object.entries(r.sourceInputs))assert.equal(binding.inputs.files[path],hash);
  const pkg=JSON.parse(await readFile(resolve(root,"package.json")));
  assert.equal(pkg.name,"@tria-rs/web");assert.equal(pkg.version,"1.0.0");assert.equal(pkg.exports["./gpu"].import,"./dist/gpu.js");
  return {reference:r,members:r.npmMembers,exactAllBytes:true};
}

const SIZE=[80,64], ADV="Tria AdvancedPassUniformV6", TAA="Tria Pass 6.5d: TAA Resolve";
const PLANS={
  cold:[["cold-b1","B","black"],["cold-b2","B","black"]],
  "same-owner":[["same-a1","S","white"],["same-a2","S","white"],["same-black1","S","black"],["same-black2","S","black"]],
  "cross-owner":[["switch-a1","A","white"],["switch-a2","A","white"],["switch-b1","B","black"],["switch-b2","B","black"],["switch-a3","A","white"]],
  disabled:[["disabled-cold","C","black"],["disabled-a1","A","white"],["disabled-a2","A","white"],["disabled-b1","B","black"]],
  "zero-blend":[["zero-cold","C","black"],["zero-a1","A","white"],["zero-a2","A","white"],["zero-b1","B","black"]],
  "gl2-control":[["gl2-cold","C","black"],["gl2-a1","A","white"],["gl2-a2","A","white"],["gl2-b1","B","black"]]
};
const casesFor=backend=>backend==="webgpu"?["cold","same-owner","cross-owner","disabled","zero-blend"]:["gl2-control"];
const near=(a,b)=>Math.abs(a-b)<1e-6;
function pixelContract(raw,clear){
  assert.equal(raw.length,80*64*4);
  let white=0,black=0;
  for(let y=0;y<64;y++)for(let x=0;x<80;x++){
    const i=(y*80+x)*4,r=raw[i],g=raw[i+1],b=raw[i+2];
    assert.equal(raw[i+3],255,"nonopaque output");assert.ok(Math.max(r,g,b)-Math.min(r,g,b)<=2,"unexpected non-neutral pixel");
    if(r>=248)white++;if(r<=7)black++;
    if(clear==="white"||x<36)assert.ok(r>=248&&g>=248&&b>=248,"missing white mesh/interior");
    else if(x>=44)assert.ok(r<=7&&g<=7&&b<=7,"missing black clear interior");
  }
  return {bytes:raw.length,sha256:D(raw),white,black};
}
function localizedGain(cold,other){
  assert.equal(cold.length,80*64*4);assert.equal(other.length,cold.length);
  let pixels=0,maxGain=0,totalGain=0,wrong=0;
  for(let y=0;y<64;y++)for(let x=0;x<80;x++){
    const i=(y*80+x)*4,delta=other[i]-cold[i];
    if(Math.abs(delta)>2){
      if(x<36||x>=44||delta<0)wrong++;
      else{pixels++;maxGain=Math.max(maxGain,delta);totalGain+=delta;}
    }
  }
  return {pixels,maxGain,totalGain,wrong};
}
function classify(rows,raws,backend){
  const get=n=>rows[n],raw=n=>raws[n],flag=n=>get(n).trace.flags?.[0],eq=(a,b)=>raw(a).equals(raw(b));
  if(backend==="webgl2"){
    assert.ok(eq("gl2-cold","gl2-b1")&&eq("gl2-a1","gl2-a2"),"actual GL2 owner-switch equality");
    return {classification:"healthy_control",sensitivity:null,target:null};
  }
  assert.equal(flag("cold-b1"),0);assert.equal(flag("cold-b2"),1);
  assert.equal(flag("same-a1"),0);assert.equal(flag("same-a2"),1);assert.equal(flag("same-black1"),1);assert.equal(flag("same-black2"),1);
  assert.equal(flag("switch-a1"),0);assert.equal(flag("switch-a2"),1);assert.equal(flag("switch-b2"),1);
  assert.ok(eq("same-a1","same-a2")&&eq("same-a1","switch-a1")&&eq("same-a1","switch-a2")&&eq("same-a1","switch-a3"),"healthy white controls");
  for(const kind of ["disabled","zero"]){
    assert.ok(eq(kind+"-cold",kind+"-b1")&&eq(kind+"-a1",kind+"-a2"),"actual disabled/zero-blend switch equality");
  }
  for(const n of PLANS.disabled.map(p=>p[0]))assert.equal(flag(n),0);
  for(const n of ["same-black1","switch-b1","switch-b2"])assert.equal(get(n).trace.uniformWithoutHistorySha256,get("cold-b1").trace.uniformWithoutHistorySha256,"same native camera/effect uniform input ignoring only history flags");
  assert.equal(flag("zero-cold"),0);assert.equal(flag("zero-a2"),1);
  // The actual same-owner control must be sensitive to temporal history, not
  // simply execute a native TAA pass that produces no visible history effect.
  const sensitivity=localizedGain(raw("cold-b1"),raw("same-black1"));
  assert.ok(sensitivity.pixels>=32&&sensitivity.maxGain>=16&&sensitivity.wrong===0,"TAA_SENSITIVITY_NOT_OBSERVED");
  const target=localizedGain(raw("cold-b1"),raw("switch-b1"));
  const red=flag("switch-b1")===1&&flag("switch-a3")===1&&eq("switch-b1","same-black1")&&target.pixels>=32&&target.maxGain>=16&&target.wrong===0;
  const green=flag("switch-b1")===0&&flag("switch-a3")===0&&eq("switch-b1","cold-b1");
  assert.ok(red!==green&&(red||green),"MIXED_OR_UNEXPLAINED_TEMPORAL_OUTCOME");
  // Zero blend still visits the actual native TAA pass (per-frame guard).
  assert.equal(flag("zero-a1"),red?1:0);assert.equal(flag("zero-b1"),red?1:0);
  return {classification:red?"confirmed_guarded_red":"no_gap_observed",sensitivity,target};
}
async function setup({backend,caseName}){
  const {initTria,TriaEngine,GpuRenderer}=await import("/dist/gpu.js");
  const check=(x,m)=>{if(!x)throw Error(m)},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const canvas=document.querySelector("#gpu"),extent=[80,64],raf=()=>new Promise(r=>requestAnimationFrame(r));
  const isGpu=backend==="webgpu",label=isGpu?"WebGPU":"WebGL2";
  const effects={toneMap:"linear",exposure:1,taaEnabled:caseName!=="disabled",taaBlend:caseName==="zero-blend"?0:.85,bloomEnabled:false,ssaoEnabled:false,fxaaEnabled:false,ssrEnabled:false,volumetricFogEnabled:false,dofEnabled:false,motionBlurEnabled:false,filmGrain:0,vignette:0,chromaticAberration:0};
  const names=caseName==="cold"?["B"]:caseName==="same-owner"?["S"]:caseName==="cross-owner"?["A","B"]:["C","A","B"];
  const owners={},colors={},patches=[],encoders=new WeakSet(),commands=new WeakMap(),passLists=new WeakMap(),observed=new WeakMap();
  let gpu,device,gl,active=null,traceIndex=0;
  const diag=()=>globalThis.__triaStudioGpuDiagnostics();
  // Observers do not change any arguments, returned native object or native
  // exception. Diagnostic exceptions become fail-closed trace errors only.
  function hook(proto,key,before,after){
    const descriptor=Object.getOwnPropertyDescriptor(proto,key);
    check(typeof descriptor?.value==="function","native entry unavailable:"+key);
    const original=descriptor.value;
    const wrapper=function(...args){
      let observation;
      try{observation=before?.(this,args)}catch(e){if(active)active.errors.push(String(e.message??e));}
      const result=Reflect.apply(original,this,args);
      try{after?.(this,args,result,observation)}catch(e){if(active)active.errors.push(String(e.message??e));}
      return result;
    };
    Object.defineProperty(proto,key,{...descriptor,value:wrapper});
    patches.push({proto,key,descriptor,wrapper});
  }
  function contextDevice(){
    const context=canvas.getContext("webgpu");
    check(context instanceof GPUCanvasContext,"actual native WebGPU canvas");
    const d=context.getConfiguration?.()?.device??observed.get(context);
    check(d instanceof GPUDevice&&d.queue instanceof GPUQueue,"actual configured native device/queue");
    return {context,device:d};
  }
  function ready(){
    const d=diag(),rect=canvas.getBoundingClientRect();
    check(gpu.state==="ready"&&gpu.error===null&&gpu.fallbackReason===null&&gpu.backend===backend&&gpu.label.includes(label)&&gpu.canvas===canvas,"actual forced ready renderer");
    check(isGpu?gpu.label==="WebGPU · 1×":gpu.label.startsWith("WebGL2 · GLES"),"actual one-sample or GL2 path");
    check(same([gpu.width,gpu.height],extent)&&same([canvas.width,canvas.height],extent)&&same([rect.width,rect.height],extent)&&devicePixelRatio===1&&!document.hidden,"exact physical/CSS canvas and visible DPR1");
    if(isGpu)check(contextDevice().device===device,"actual device replaced");
    else check(canvas.getContext("webgl2")===gl&&!gl.isContextLost()&&gl.getError()===gl.NO_ERROR,"same live native GL2");
    check(d.dropped===0&&!d.firstError&&!d.firstLoss&&d.deviceCount===(isGpu?1:0)&&!d.events.some(e=>["observer-unavailable","loss-observation-rejected","uncaptured-error","device-lost","device-destroy-call"].includes(e.kind)),"unexpected actual native diagnostics");
    return {backend:gpu.backend,label:gpu.label,state:gpu.state,error:gpu.error,fallback:gpu.fallbackReason,desired:[gpu.width,gpu.height],physical:[canvas.width,canvas.height],css:[rect.width,rect.height],dpr:devicePixelRatio,diagnostic:d};
  }
  function state(e){
    return {size:[e.width,e.height],ray:e.camera.ray(.625,-.25),scene:e.exportSceneJson(),nodes:e.telemetry().nodes,frame:e.telemetry().frame_count,post:e.postProcess.get()};
  }
  function all(){return Object.fromEntries(Object.entries(owners).map(([key,e])=>[key,state(e)]))}
  function effectCheck(e){const actual=e.postProcess.get();for(const [k,v] of Object.entries(effects)){
    check(typeof v==="number"?Math.abs(actual[k]-v)<1e-6:actual[k]===v,"actual post option "+k);
  }}
  await initTria();
  try{
    if(isGpu&&typeof GPUCanvasContext.prototype.getConfiguration!=="function"){
      hook(GPUCanvasContext.prototype,"configure",null,(ctx,args)=>observed.set(ctx,args[0].device));
    }
    gpu=await GpuRenderer.create(canvas,{backend,samples:1,shadowMapSize:0,autoRestore:false});
    if(isGpu){
      device=contextDevice().device;
      hook(GPUDevice.prototype,"createCommandEncoder",null,(d,args,result)=>{
        if(active&&d===device){encoders.add(result);passLists.set(result,[]);active.encoders++}
      });
      hook(GPUCommandEncoder.prototype,"beginRenderPass",null,(encoder,args)=>{
        if(active&&encoders.has(encoder)){
          const name=args[0]?.label??null;passLists.get(encoder).push(name);
          if(name==="Tria Pass 6.5d: TAA Resolve")active.taaPasses++;
        }
      });
      hook(GPUCommandEncoder.prototype,"finish",null,(encoder,args,result)=>{
        if(active&&encoders.has(encoder)){commands.set(result,{trace:traceIndex,passes:passLists.get(encoder).slice()});active.finished++}
      });
      hook(GPUQueue.prototype,"writeBuffer",(queue,args)=>{
        if(!active||queue!==device.queue||args[0]?.label!=="Tria AdvancedPassUniformV6")return null;
        const [buffer,offset,source,dataOffset=0,size]=args,view=ArrayBuffer.isView(source);
        const step=view?(source.BYTES_PER_ELEMENT||1):1,base=view?source.buffer:source;
        const start=(view?source.byteOffset:0)+dataOffset*step,n=size===undefined?source.byteLength-dataOffset*step:size*step;
        check(buffer instanceof GPUBuffer&&buffer.size===448&&offset===0&&n===448,"actual advanced uniform buffer layout");
        return {label:buffer.label,offset,bufferSize:Number(buffer.size),data:Array.from(new Uint8Array(base,start,n))};
      },(queue,args,result,observation)=>{if(active&&observation){active.writes.push(observation);active.order.push("advanced-write")}});
      hook(GPUQueue.prototype,"submit",null,(queue,args)=>{
        if(active&&queue===device.queue){
          check(Array.isArray(args[0]),"unexpected native command-buffer sequence");
          const links=args[0].map(cb=>commands.get(cb));
          check(links.length===1&&links[0]?.trace===traceIndex,"actual same-device current-frame command encoder submission");
          active.submissions.push(links[0].passes);active.order.push("submit");
        }
      });
    }else{
      gl=canvas.getContext("webgl2");check(gl instanceof WebGL2RenderingContext,"actual native GL2 canvas");
    }
    for(const key of names){
      const e=new TriaEngine(...extent);
      owners[key]=e;colors[key]=null;
      e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.8,near:.1,far:20});
      e.postProcess.set(effects);effectCheck(e);
      const geometry=e.geometries.create({positions:[-3,-3,0,0,-3,0,0,3,0,-3,3,0],indices:[0,1,2,0,2,3]});
      const material=e.materials.create({baseColor:[1,1,1,1],unlit:true,doubleSided:true});
      e.scene.addMesh("same white left quad",geometry,material);
      const s=state(e);check(s.nodes===1&&s.frame===0&&same(s.size,extent),"actual independent pristine engine");
    }
    check(new Set(Object.values(owners)).size===names.length,"distinct real WASM owners");
    globalThis.r40={ready,initial:all,
      async draw({owner,clear}){
        const engine=owners[owner];check(engine&&["black","white"].includes(clear),"fixture draw inputs");ready();
        if(colors[owner]!==clear){engine.setClearColor(clear==="white"?[1,1,1,1]:[0,0,0,1]);colors[owner]=clear}
        effectCheck(engine);
        const before=all();active={encoders:0,finished:0,taaPasses:0,writes:[],submissions:[],order:[],errors:[]};traceIndex++;
        let stats,trace;
        try{stats=gpu.render(engine)}finally{trace=active;active=null}
        const after=all();check(stats&&stats.instances===1&&stats.triangles===2&&stats.drawCalls===1&&stats.shadowDrawCalls===0,"actual submitted one-mesh frame");
        for(const k of names)check(same({...before[k],frame:before[k].frame+(k===owner?1:0)},after[k]),"independent engine state/frame accounting "+k);
        check(trace.errors.length===0,"native observation failure:"+trace.errors.join(";"));
        const fence=await globalThis.__triaCaptureFence(canvas,label);check(fence.kind===backend,"real native fence");
        await raf();await raf();const afterFence=ready();
        return {owner,clear,before,after,stats,trace,fence:fence.kind,ready:afterFence};
      },
      cleanup(){
        try{gpu.free();for(const e of Object.values(owners))e.dispose()}
        finally{for(const p of patches.reverse()){check(Object.getOwnPropertyDescriptor(p.proto,p.key).value===p.wrapper,"test observer overwritten");Object.defineProperty(p.proto,p.key,p.descriptor)}}
        return true;
      }
    };
    return {native:ready(),owners:names,initial:all(),effects};
  }catch(e){
    for(const p of patches.reverse())if(Object.getOwnPropertyDescriptor(p.proto,p.key).value===p.wrapper)Object.defineProperty(p.proto,p.key,p.descriptor);
    gpu?.free();for(const e of Object.values(owners))e.dispose();throw e;
  }
}
function verifyTrace(trace,backend,caseName){
  assert.deepEqual(trace.errors,[]);
  if(backend==="webgl2"){
    assert.deepEqual(trace,{encoders:0,finished:0,taaPasses:0,writes:[],submissions:[],order:[],errors:[]});
    return {flags:null,blend:null,uniformWithoutHistorySha256:null};
  }
  assert.equal(trace.encoders,1);assert.equal(trace.finished,1);assert.equal(trace.writes.length,1);assert.equal(trace.submissions.length,1);
  assert.deepEqual(trace.order,["advanced-write","submit"]);
  const pass=caseName==="disabled"?0:1;assert.equal(trace.taaPasses,pass);
  assert.equal(trace.submissions[0].filter(n=>n===TAA).length,pass,"actual submitted TAA pass label");
  const w=trace.writes[0];assert.equal(w.label,ADV);assert.equal(w.offset,0);assert.equal(w.bufferSize,448);
  const raw=Buffer.from(w.data);assert.equal(raw.length,448);
  assert.equal(raw.readFloatLE(384),80);assert.equal(raw.readFloatLE(388),64);
  const blend=raw.readFloatLE(400),flags=[0,1,2,3].map(i=>raw.readUInt32LE(432+4*i));
  assert.ok(near(blend,caseName==="zero-blend"?0:.85));assert.ok([0,1].includes(flags[0]));assert.deepEqual(flags.slice(1),[0,0,0]);
  return {flags,blend,uniformWithoutHistorySha256:D(raw.subarray(0,432)),raw};
}
async function capture(page,dir,frame,backend,caseName){
  const native=verifyTrace(frame.trace,backend,caseName);
  const {raw:uniform,...summary}=native;
  if(uniform){
    await writeFile(resolve(dir,frame.name+".uniform.bin"),uniform);
    frame.trace.writes[0]={label:ADV,offset:0,bufferSize:448,bytes:uniform.length,sha256:D(uniform)};
  }
  Object.assign(frame.trace,summary);
  const png=await page.locator("#gpu").screenshot({path:resolve(dir,frame.name+".png")});
  const decoded=await bounded(page.evaluate(async b64=>{
    const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");ctx.drawImage(image,0,0);image.close();
    return {size:[ctx.canvas.width,ctx.canvas.height],rgba:Array.from(ctx.getImageData(0,0,ctx.canvas.width,ctx.canvas.height).data)};
  },png.toString("base64")),30000,"actual PNG decode");
  assert.deepEqual(decoded.size,SIZE);const raw=Buffer.from(decoded.rgba);
  await writeFile(resolve(dir,frame.name+".rgba"),raw);
  frame.image={...pixelContract(raw,frame.clear),pngSha256:D(png)};
  frame.afterCapture=await bounded(page.evaluate(()=>r40.ready()),5000,"postcapture exact ready");
  return raw;
}
function synthetic(){
  const black=Buffer.alloc(80*64*4),white=Buffer.alloc(black.length,255);
  for(let y=0;y<64;y++)for(let x=0;x<80;x++){const i=(y*80+x)*4;black.fill(x<40?255:0,i,i+3);black[i+3]=255;}
  const bleed=Buffer.from(black);for(let y=0;y<64;y++){let i=(y*80+40)*4;bleed.fill(180,i,i+3)}
  pixelContract(black,"black");pixelContract(white,"white");pixelContract(bleed,"black");
  const rows={},raws={};for(const [k,plan] of Object.entries(PLANS))for(const [name,owner,clear] of plan){rows[name]={trace:{flags:[0,0,0,0],uniformWithoutHistorySha256:"synthetic-input"}};raws[name]=clear==="white"?white:black;}
  for(const n of ["cold-b2","same-a2","same-black1","same-black2","switch-a2","switch-b1","switch-b2","switch-a3","zero-a1","zero-a2","zero-b1"])rows[n].trace.flags[0]=1;
  raws["same-black1"]=bleed;raws["switch-b1"]=bleed;
  assert.equal(classify(rows,raws,"webgpu").classification,"confirmed_guarded_red");
  assert.equal(classify(rows,raws,"webgl2").classification,"healthy_control");
  for(const n of ["switch-b1","switch-a3","zero-a1","zero-b1"])rows[n].trace.flags[0]=0;raws["switch-b1"]=black;
  assert.equal(classify(rows,raws,"webgpu").classification,"no_gap_observed");
  for(const [name,value] of [["same-black1",black],["switch-b1",bleed],["zero-b1",bleed]]){
    const original=raws[name];raws[name]=value;assert.throws(()=>classify(rows,raws,"webgpu"));raws[name]=original;
  }
  const far=Buffer.from(black);far[4*(63*80+65)]=200;assert.throws(()=>pixelContract(far,"black"));
  rows["switch-b1"].trace.uniformWithoutHistorySha256="different-camera";assert.throws(()=>classify(rows,raws,"webgpu"));rows["switch-b1"].trace.uniformWithoutHistorySha256="synthetic-input";
  rows["switch-b2"].trace.flags[0]=0;assert.throws(()=>classify(rows,raws,"webgpu"));
  console.log(JSON.stringify({pureClassifier:true,positive:3,negative:6,scope:"synthetic arrays only; no product/native/browser runtime"}));
}
async function main(){
  const root=resolve(process.env.TRIA_PACKAGE_DIR??"");assert.ok(process.env.TRIA_PACKAGE_DIR,"exact installed package required");
  const backend=process.env.TRIA_R40_TEMPORAL_BACKEND;assert.ok(["webgpu","webgl2"].includes(backend));assert.equal(process.env.TRIA_SDK_FEATURE_BACKEND,backend);
  const evidence=resolve(process.env.TRIA_R40_TEMPORAL_EVIDENCE_DIR??"");assert.ok(process.env.TRIA_R40_TEMPORAL_EVIDENCE_DIR,"new evidence directory required");await mkdir(evidence,{recursive:false});
  const launch=sdkFeatureLaunchOptions(backend,process.platform,process.env),report={schema:1,scope:"Actual software native renderer cross-engine TAA history; no hardware or cross-backend parity claim.",backend,status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,cases:[],requests:[]};
  const rows={},raws={};let browser,server;
  try{
    report.package=await verifyPackage(root);
    if(backend==="webgpu"){assert.equal(launch.profile,"software-vulkan-headful");assert.equal(launch.mode,"headful-x11");assert.equal(launch.options.headless,false);assert.ok(launch.options.args.includes("--ozone-platform=x11")&&!launch.options.args.includes("--disable-vulkan-surface"))}
    else{assert.equal(launch.profile,"default");assert.equal(launch.mode,"headless");assert.equal(launch.options.headless,true);assert.ok(launch.options.args.includes("--use-angle=swiftshader"))}
    report.launch={profile:launch.profile,mode:launch.mode,headless:launch.options.headless,flags:launch.options.args};
    server=createServer(async(req,res)=>{
      const path=new URL(req.url,"http://127.0.0.1").pathname;report.requests.push({method:req.method,path});
      if(path==="/")return res.writeHead(200,{"Content-Type":"text/html"}).end('<!doctype html><style>body{margin:0}canvas{display:block;width:80px;height:64px}</style><canvas id="gpu" width="80" height="64"></canvas>');
      if(path==="/favicon.ico")return res.writeHead(204).end();const file=resolve(root,"."+path);
      if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
      try{res.writeHead(200,{"Content-Type":({".wasm":"application/wasm",".js":"text/javascript"})[extname(file)]||"application/octet-stream"}).end(await readFile(file))}catch{res.destroy()}
    });await new Promise((r,j)=>{server.once("error",j);server.listen(0,"127.0.0.1",r)});
    const {chromium}=require("playwright");browser=await chromium.launch(launch.options);report.browser=browser.version();report.node=process.version;
    for(const caseName of casesFor(backend)){
      const directory=resolve(evidence,caseName);await mkdir(directory);const page=await browser.newPage({viewport:{width:256,height:128},deviceScaleFactor:1});
      const errors=[];page.on("pageerror",e=>errors.push(e.message));
      const row={case:caseName,frames:[],errors,reached:"setup",pass:false,requestStart:report.requests.length};report.cases.push(row);
      try{
        await installStudioGpuFence(page);await page.goto("http://127.0.0.1:"+server.address().port);
        row.initial=await bounded(page.evaluate(setup,{backend,caseName}),90000,"actual renderer setup");
        for(const [name,owner,clear] of PLANS[caseName]){
          row.reached=name;const frame=await bounded(page.evaluate(args=>r40.draw(args),{owner,clear}),65000,name);frame.name=name;
          raws[name]=await capture(page,directory,frame,backend,caseName);rows[name]=frame;row.frames.push(frame);
          console.log("R40_TEMPORAL_FRAME "+JSON.stringify({case:caseName,name,owner,clear,flags:frame.trace.flags,blend:frame.trace.blend,image:frame.image}));
        }
        assert.deepEqual(errors,[]);
        row.final=await bounded(page.evaluate(()=>r40.ready()),5000,"precleanup final native diagnostics");
        row.cleanup=await bounded(page.evaluate(()=>r40.cleanup()),5000,"restore test hooks");assert.equal(row.cleanup,true);row.reached="finished";row.pass=true;
      }catch(e){row.error=err(e);throw e}
      finally{await page.close();row.requestEnd=report.requests.length;await writeFile(resolve(directory,"case-report.json"),JSON.stringify(row,null,2)+"\n")}
    }
    report.result=classify(rows,raws,backend);
    report.packageAfter=await verifyPackage(root);assert.deepEqual(report.packageAfter,report.package);
    report.status=backend==="webgl2"?"GL2_TEMPORAL_OWNER_CONTROL":report.result.classification==="confirmed_guarded_red"?"OBSERVED_CROSS_ENGINE_TAA_HISTORY":"TEMPORAL_OWNER_ISOLATED";
    report.pass=report.status!=="OBSERVED_CROSS_ENGINE_TAA_HISTORY";process.exitCode=report.pass?0:1;
  }catch(e){report.error=err(e);process.exitCode=2}
  finally{await browser?.close();if(server)await new Promise(r=>server.close(r));await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n");console.log(JSON.stringify({status:report.status,pass:report.pass,cases:report.cases.length,result:report.result??null}));}
}
if(process.argv[2]==="--self-test")synthetic();else main().catch(e=>{console.error(e);process.exitCode=2});
