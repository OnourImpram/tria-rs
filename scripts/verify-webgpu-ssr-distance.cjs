#!/usr/bin/env node
// R41 test-only: actual authored SSR maximum-distance admission and reflection reach.
// Real native WebGPU queue/command pass, separate GL2 control, no fallback or product edit.
const assert = require("node:assert/strict");
const {createServer}=require("node:http");
const {readFile,writeFile,mkdir,readdir}=require("node:fs/promises");
const {resolve,extname,sep,relative}=require("node:path");
const {createHash}=require("node:crypto");
const {sdkFeatureLaunchOptions}=require("./browser-launch.cjs");
const {installStudioGpuFence}=require("./studio-gpu-fence.cjs");
// Exact final R40 installed baseline; no report-derived expected pins.
const REFERENCE=Object.freeze({
  "commit": "f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9",
  "tree": "aebc9276aad0ab4cf0e75bda904a1238936015f0",
  "buildSource": "42b72ee86f9f196d18907980d4de66056026e03c",
  "buildHelper": "aed21f77f92d67c2e9e47584dc682fc06a76712a",
  "freshRun": 51714735741,
  "freshJob": 159866950292,
  "artifactId": 17820588441,
  "archiveSha256": "c94cb25ed6bee875bfe6ee76c4e839df98a48c1877785d8dedbe299be990097a",
  "npmSha256": "e743e641a575b38215aba157d3c839aae2cd02f7ff0be4ac03a9d827f9bc7727",
  "npmBytes": 2431698,
  "npmReportSha256": "0cbbeba174c06bb76796952fa8bed9a0204e7ddd70d2b644ca0c3329e4c7b365",
  "npmMembers": 65,
  "unpackedBytes": 7535399,
  "bindingSha256": "a9dd24518d1feab25468dffc14f1019b7d805fb1a970456cdc9a7419aaac3977",
  "bindingInputSha256": "c29567d1746da38da5e914ddbe5d3b65a2e1049768c15f15dfab1077d077fd63",
  "bindingInputs": 208,
  "bindingOutputs": 11,
  "stampSha256": "59eb803f892b894056c0a86e300e0ab9bf324a2b1e6510afd3d56a46831dc390",
  "gpuBlob": "40ffb8dccc9ede33c123fb400dec0a1e4957dfe4",
  "gpuSourceSha256": "8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c",
  "gpuSourceBytes": 17426,
  "typesBlob": "01e2c369a6c9267adb74a445c1d55792b9f05bc3",
  "typesSourceSha256": "b442c1476aed46215c326e4991d06674ae4ea884b36a6743ecb1073f2051d152",
  "typesSourceBytes": 29648,
  "gpuJsSha256": "e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76",
  "cpuWasmSha256": "72881aadce7522c65d67d54b7ba86c5a9be51a5bac2bf4c0863dabc721f251fe",
  "gpuWasmSha256": "d81de271f7b13b721a9d45915c7615b9b5951a823c2a78cefebc4fe80e7934a5",
  "sourceInputs": {
    "crates/tria-wasm/src/gpu.rs": "b73bbcc864f71e9bae86eaf1caf84a3894eea01fba2d784ee146fcc6c047621f",
    "crates/tria-wasm/src/lib.rs": "c97413d6c8b204c666fd3407a30995744c7c73eb62a5db81418bcb1f1931d60f",
    "crates/tria-wgpu/src/presenter.rs": "830ccd286ccf8eca1abf00570bc31d97c2979feb6d6d7eab1027416de8f3d61e",
    "crates/tria-wgpu/src/gpu.rs": "dfe87af49cebf621adc32819d6eac332384c3e9d9b7d9c28e647b568ddcd5d6e",
    "crates/tria-wgpu/src/gpu_types_v6.rs": "b03058692003917bcbafd17ebb4bfda304cabd3925882367466f8d750c1f8223",
    "crates/tria-wgpu/shaders/advanced_v6.wgsl": "909042ecc39afebdea79002ebe076439fc5ac3e84dc054e8823fda5e92200768",
    "crates/tria-wgpu/src/scene.rs": "a7eeb81dd7b444e9230b53812ee804a29b3c054e2f823fe984dfe22664bd9e0f",
    "crates/tria-wgpu/src/pipeline.rs": "5bd319d9461b790084a2c9600489c2c9feebce6446a888ed179d61515acb8752",
    "crates/tria-render/src/frame.rs": "7bc334ca56f72149194bacfaad2a0929d15f093445857ae658fbcc3c6db546b0",
    "crates/tria-wasm/src/post.rs": "59400fcdd88360803164840e2e5b1cdb65a16bdf847b30b64a92926b71d16ee2",
    "crates/tria-wgpu/src/transient.rs": "472b0935d8ad87226f6c347f84167896e8cd6a61647e13d09be8deac2d3d5dd1"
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
  assert.ok(process.env.TRIA_R41_PACKAGE_REPORT,"exact verified npm package report path required");
  const r=REFERENCE,actual=await packageInventory(root),bytes=await readFile(process.env.TRIA_R41_PACKAGE_REPORT);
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

const SIZE=[97,73],ADV="Tria AdvancedPassUniformV6",SSR="Tria Pass 6.5b: Hi-Z SSR";
const ROI=Array.from({length:9},(_,i)=>[47+i%3,35+Math.floor(i/3)]);
const PLANS={
  red:[["off",false,1,.5],["off-short",false,1,.05],["zero",true,0,.5],["short005",true,1,.05],["short010",true,1,.1],["medium025",true,1,.25],["long050",true,1,.5],["long-repeat",true,1,.5]],
  blue:[["blue-zero",true,0,.5],["blue-short",true,1,.1],["blue-long",true,1,.5]]
};
const casesFor=b=>b==="webgpu"?["red","blue"]:["red"];
function rgba(raw,x,y){const i=4*(y*SIZE[0]+x);return Array.from(raw.subarray(i,i+4))}
function pixelContract(raw,color,neutral){
  assert.equal(raw.length,SIZE[0]*SIZE[1]*4);
  for(let i=3;i<raw.length;i+=4)assert.equal(raw[i],255,"actual opaque canvas");
  assert.deepEqual(rgba(raw,10,36),[0,0,0,255],"actual clear control");
  const channel=color==="red"?0:2;
  for(let y=34;y<=38;y++)for(let x=69;x<=73;x++){
    const t=rgba(raw,x,y);assert.ok(t[channel]>=200&&t.slice(0,3).every((v,i)=>i===channel||v<=15),"actual visible primary target interior");
  }
  if(neutral)for(const [x,y]of ROI){
    const q=rgba(raw,x,y);assert.ok(Math.min(...q.slice(0,3))>=20&&Math.max(...q.slice(0,3))<=200&&Math.max(...q.slice(0,3))-Math.min(...q.slice(0,3))<=2,"actual neutral receiver interior");
  }
  return {bytes:raw.length,sha256:D(raw),center:rgba(raw,48,36),target:rgba(raw,71,36),clear:rgba(raw,10,36),roi:ROI.map(([x,y])=>rgba(raw,x,y))};
}
function roiDifference(a,b,color){
  const ch=color==="red"?0:2;let positive=0,maximum=0,wrong=0,maxAbs=0,total=0,center=0;
  for(const [x,y]of ROI){
    const p=rgba(a,x,y),q=rgba(b,x,y),delta=q[ch]-p[ch];
    for(let i=0;i<4;i++)maxAbs=Math.max(maxAbs,Math.abs(q[i]-p[i]));
    if(delta>=8){positive++;maximum=Math.max(maximum,delta);total+=delta}
    if(delta< -2||q.some((v,i)=>i!==ch&&v-p[i]>2))wrong++;
    if(x===48&&y===36)center=delta;
  }
  return {positive,maximum,total,wrong,maxAbs,center};
}
function classify(raws,backend){
  const eq=(a,b)=>raws[a].equals(raws[b]),g=(a,b,c)=>roiDifference(raws[a],raws[b],c);
  assert.ok(eq("off","off-short")&&eq("long050","long-repeat"),"stable disabled and repeated long whole image");
  assert.ok(g("off","zero","red").maxAbs<=2,"actual disabled/zero receiver control");
  if(backend==="webgl2"){
    assert.ok(PLANS.red.every(([n])=>eq("off",n)),"actual GL2 unsupported effect invariance");
    return {classification:"healthy_control",redLong:null,blueLong:null,short005:null,short010:null,medium025:null,blueShort:null};
  }
  const redLong=g("zero","long050","red"),blueLong=g("blue-zero","blue-long","blue");
  const sensitive=q=>q.positive>=3&&q.center>=8&&q.maximum>=8&&q.wrong===0;
  assert.ok(sensitive(redLong)&&sensitive(blueLong),"GENUINE_REFLECTED_PRIMARY_COLOR_SENSITIVITY_NOT_OBSERVED");
  const short005=g("zero","short005","red"),short010=g("zero","short010","red"),medium025=g("zero","medium025","red"),blueShort=g("blue-zero","blue-short","blue");
  const red=["short005","short010","medium025"].every(n=>eq(n,"long050"))&&eq("blue-short","blue-long");
  const green=short005.maxAbs<=2&&short010.maxAbs<=2&&blueShort.maxAbs<=2;
  assert.ok(red!==green&&(red||green),"MIXED_OR_UNEXPLAINED_SSR_DISTANCE_OUTCOME");
  return {classification:red?"confirmed_guarded_red":"no_gap_observed",redLong,blueLong,short005,short010,medium025,blueShort};
}
async function setup({backend,color}){
  const {initTria,TriaEngine,GpuRenderer}=await import("/dist/gpu.js");
  const check=(x,m)=>{if(!x)throw Error(m)},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const canvas=document.querySelector("#gpu"),extent=[97,73],raf=()=>new Promise(r=>requestAnimationFrame(r));
  const isGpu=backend==="webgpu",label=isGpu?"WebGPU":"WebGL2",diag=()=>globalThis.__triaStudioGpuDiagnostics();
  const effects={toneMap:"linear",exposure:1,taaEnabled:false,bloomEnabled:false,ssaoEnabled:false,fxaaEnabled:false,ssrEnabled:false,ssrIntensity:1,ssrMaxDistance:.5,volumetricFogEnabled:false,dofEnabled:false,motionBlurEnabled:false,filmGrain:0,vignette:0,chromaticAberration:0};
  const patches=[],encoders=new WeakSet(),commands=new WeakMap(),passLists=new WeakMap(),observed=new WeakMap();
  let gpu,device,gl,e,active=null,traceIndex=0;
  function hook(proto,key,before,after){
    const descriptor=Object.getOwnPropertyDescriptor(proto,key);
    check(typeof descriptor?.value==="function","native entry unavailable:"+key);
    const original=descriptor.value;
    const wrapper=function(...args){
      let observation;try{observation=before?.(this,args)}catch(x){if(active)active.errors.push(String(x.message??x))}
      const result=Reflect.apply(original,this,args);
      try{after?.(this,args,result,observation)}catch(x){if(active)active.errors.push(String(x.message??x))}
      return result;
    };
    Object.defineProperty(proto,key,{...descriptor,value:wrapper});patches.push({proto,key,descriptor,wrapper});
  }
  function contextDevice(){
    const context=canvas.getContext("webgpu");check(context instanceof GPUCanvasContext,"actual WebGPU context");
    const d=context.getConfiguration?.()?.device??observed.get(context);
    check(d instanceof GPUDevice&&d.queue instanceof GPUQueue,"actual configured native device/queue");return d;
  }
  function ready(){
    const d=diag(),rect=canvas.getBoundingClientRect();
    check(gpu.state==="ready"&&gpu.error===null&&gpu.fallbackReason===null&&gpu.backend===backend&&gpu.canvas===canvas,"forced actual backend ready");
    check(isGpu?gpu.label==="WebGPU · 1×":gpu.label.startsWith("WebGL2 · GLES"),"actual WebGPU1x or GL2");
    check(same([gpu.width,gpu.height],extent)&&same([canvas.width,canvas.height],extent)&&same([rect.width,rect.height],extent)&&devicePixelRatio===1&&!document.hidden,"physical/CSS exact extent visible DPR1");
    if(isGpu)check(contextDevice()===device,"native device replaced");
    else check(canvas.getContext("webgl2")===gl&&!gl.isContextLost()&&gl.getError()===gl.NO_ERROR,"same healthy native GL2");
    check(d.dropped===0&&!d.firstError&&!d.firstLoss&&d.deviceCount===(isGpu?1:0)&&!d.events.some(x=>["observer-unavailable","loss-observation-rejected","uncaptured-error","device-lost","device-destroy-call"].includes(x.kind)),"unexpected native diagnostics");
    return {backend:gpu.backend,label:gpu.label,state:gpu.state,error:gpu.error,fallback:gpu.fallbackReason,desired:[gpu.width,gpu.height],physical:[canvas.width,canvas.height],css:[rect.width,rect.height],dpr:devicePixelRatio,diagnostic:d};
  }
  function state(){return {size:[e.width,e.height],camera:e.camera.get(),up:e.camera.getUp(),scene:e.exportSceneJson(),nodes:e.telemetry().nodes,frame:e.telemetry().frame_count,post:e.postProcess.get()}}
  function effectCheck(want){const q=e.postProcess.get();for(const [k,v]of Object.entries(want))check(typeof v==="number"?q[k]===Math.fround(v):q[k]===v,"actual authored post "+k)}
  function sameScene(a,b){
    const squash=s=>{const x=JSON.parse(s.scene),p={...s.post};for(const n of ["ssrEnabled","ssrIntensity","ssrMaxDistance"])delete p[n];for(const n of ["ssr_enabled","ssr_intensity","ssr_max_distance"])delete x.post_process[n];return {...s,frame:0,post:p,scene:JSON.stringify(x)}};
    return same(squash(a),squash(b));
  }
  await initTria();
  try{
    if(isGpu&&typeof GPUCanvasContext.prototype.getConfiguration!=="function")hook(GPUCanvasContext.prototype,"configure",null,(ctx,args)=>observed.set(ctx,args[0].device));
    gpu=await GpuRenderer.create(canvas,{backend,samples:1,shadowMapSize:0,autoRestore:false});
    if(isGpu){
      device=contextDevice();
      hook(GPUDevice.prototype,"createCommandEncoder",null,(d,args,result)=>{if(active&&d===device){encoders.add(result);passLists.set(result,[]);active.encoders++}});
      hook(GPUCommandEncoder.prototype,"beginRenderPass",null,(enc,args)=>{if(active&&encoders.has(enc)){const n=args[0]?.label??null;passLists.get(enc).push(n);if(n==="Tria Pass 6.5b: Hi-Z SSR")active.ssrPasses++}});
      hook(GPUCommandEncoder.prototype,"finish",null,(enc,args,result)=>{if(active&&encoders.has(enc)){commands.set(result,{trace:traceIndex,passes:passLists.get(enc).slice()});active.finished++}});
      hook(GPUQueue.prototype,"writeBuffer",(queue,args)=>{
        if(!active||queue!==device.queue||args[0]?.label!=="Tria AdvancedPassUniformV6")return null;
        const [buffer,offset,source,dataOffset=0,size]=args,view=ArrayBuffer.isView(source),step=view?(source.BYTES_PER_ELEMENT||1):1,base=view?source.buffer:source,start=(view?source.byteOffset:0)+dataOffset*step,n=size===undefined?source.byteLength-dataOffset*step:size*step;
        check(buffer instanceof GPUBuffer&&buffer.size===448&&offset===0&&n===448,"actual advanced uniform layout");
        return {label:buffer.label,offset,bufferSize:Number(buffer.size),data:Array.from(new Uint8Array(base,start,n))};
      },(queue,args,result,observation)=>{if(active&&observation){active.writes.push(observation);active.order.push("advanced-write")}});
      hook(GPUQueue.prototype,"submit",null,(queue,args)=>{if(active&&queue===device.queue){check(Array.isArray(args[0]),"native command sequence");const links=args[0].map(cb=>commands.get(cb));check(links.length===1&&links[0]?.trace===traceIndex,"actual same-device current encoder submission");active.submissions.push(links[0].passes);active.order.push("submit")}});
    }else{gl=canvas.getContext("webgl2");check(gl instanceof WebGL2RenderingContext,"actual native GL2 context")}
    e=new TriaEngine(...extent);
    e.camera.lookAt({eye:[0,0,0],target:[0,0,-1],up:[0,1,0],fovY:.8,near:.1,far:20});
    e.setClearColor([0,0,0,1]);e.lights.clearFog();e.postProcess.set(effects);effectCheck(effects);
    const index=[0,1,2,0,2,3];
    const receiver=e.scene.addMesh("SSR receiver",e.geometries.create({positions:[-.06,-.12,-.92,.06,-.12,-1.08,.06,.12,-1.08,-.06,.12,-.92],indices:index}),e.materials.create({baseColor:[.1,.1,.1,1],unlit:true,doubleSided:true}));
    const target=e.scene.addMesh("SSR primary target",e.geometries.create({positions:[.20,-.12,-1.05,.34,-.12,-1.05,.34,.12,-1.05,.20,.12,-1.05],indices:index}),e.materials.create({baseColor:color==="red"?[1,0,0,1]:[0,0,1,1],unlit:true,doubleSided:true}));
    check(receiver!==target,"independent authored mesh nodes");
    const probes=[];for(const [x,y]of [...Array.from({length:9},(_,i)=>[47+i%3,35+Math.floor(i/3)]),[71,36],[10,36]]){
      const ndc=[2*(x+.5)/extent[0]-1,1-2*(y+.5)/extent[1]];
      probes.push({pixel:[x,y],ndc,ray:e.camera.ray(...ndc),pick:e.pick(...ndc)});
    }
    check(probes.slice(0,9).every(p=>p.pick?.nodeId===receiver)&&probes[9].pick?.nodeId===target&&probes[10].pick===null,"actual native geometric receiver/target/clear ray witnesses");
    const initial=state();check(initial.frame===0&&initial.nodes===2,"actual pristine two-mesh scene");
    globalThis.r41={ready,
      invalid(){
        ready();const out=[];
        for(const [name,value]of [["zero",0],["negative",-.125],["nan",NaN],["infinite",Infinity]]){
          const before=state();let error=null;
          try{e.postProcess.set({ssrIntensity:.25,ssrMaxDistance:value})}catch(x){error={name:String(x?.name),code:x?.code??null,message:String(x?.message??x)}}
          const after=state();check(error&&same(before,after),"invalid distance must reject atomically");out.push({name,error,before,after});
        }
        return out;
      },
      async draw({enabled,intensity,distance}){
        ready();const old=state();e.postProcess.set({ssrEnabled:enabled,ssrIntensity:intensity,ssrMaxDistance:distance});effectCheck({...effects,ssrEnabled:enabled,ssrIntensity:intensity,ssrMaxDistance:distance});
        const before=state();check(sameScene(old,before)&&old.frame===before.frame,"only authored SSR options changed");
        active={encoders:0,finished:0,ssrPasses:0,writes:[],submissions:[],order:[],errors:[]};traceIndex++;
        let stats,trace;try{stats=gpu.render(e)}finally{trace=active;active=null}
        const after=state();check(stats&&stats.instances===2&&stats.triangles===4&&stats.drawCalls===2&&stats.shadowDrawCalls===0,"actual submitted two meshes/four triangles");
        check(same({...before,frame:old.frame+1},after),"exact camera/scene/frame accounting after actual render");
        check(trace.errors.length===0,"native observation failure:"+trace.errors.join(";"));
        const fence=await globalThis.__triaCaptureFence(canvas,label);check(fence.kind===backend,"actual native fence");
        await raf();await raf();return {enabled,intensity,distance,before,after,stats,trace,fence:fence.kind,ready:ready()};
      },
      cleanup(){try{gpu.free();e.dispose()}finally{for(const p of patches.reverse()){check(Object.getOwnPropertyDescriptor(p.proto,p.key).value===p.wrapper,"test hook overwritten");Object.defineProperty(p.proto,p.key,p.descriptor)}}return true;}
    };
    return {native:ready(),initial,effects,nodeIds:{receiver,target},probes};
  }catch(x){for(const p of patches.reverse())if(Object.getOwnPropertyDescriptor(p.proto,p.key).value===p.wrapper)Object.defineProperty(p.proto,p.key,p.descriptor);gpu?.free();e?.dispose();throw x;}
}
function verifyTrace(trace,backend,frame){
  assert.deepEqual(trace.errors,[]);
  if(backend==="webgl2"){
    assert.deepEqual(trace,{encoders:0,finished:0,ssrPasses:0,writes:[],submissions:[],order:[],errors:[]});return {flags:null,packed:null,uniformWithoutSsrSha256:null};
  }
  assert.equal(trace.encoders,1);assert.equal(trace.finished,1);assert.equal(trace.writes.length,1);assert.equal(trace.submissions.length,1);assert.deepEqual(trace.order,["advanced-write","submit"]);
  assert.equal(trace.ssrPasses,+frame.enabled);assert.equal(trace.submissions[0].filter(n=>n===SSR).length,+frame.enabled);
  assert.equal(trace.submissions[0].filter(n=>n==="Tria Pass 6.5a: Hi-Z mip 0").length,+frame.enabled);
  assert.equal(trace.submissions[0].filter(n=>n==="Tria Pass 6.5a: Hi-Z downsample").length,frame.enabled?3:0);
  assert.ok(!trace.submissions[0].some(n=>typeof n==="string"&&/TAA Resolve|Froxel/.test(n)),"unrelated temporal passes disabled");
  const w=trace.writes[0];assert.equal(w.label,ADV);assert.equal(w.offset,0);assert.equal(w.bufferSize,448);
  const raw=Buffer.from(w.data);assert.equal(raw.length,448);
  assert.equal(raw.readFloatLE(384),97);assert.equal(raw.readFloatLE(388),73);assert.equal(raw.readFloatLE(392),Math.fround(1/97));assert.equal(raw.readFloatLE(396),Math.fround(1/73));
  const packed=[raw.readFloatLE(404),raw.readFloatLE(408)],flags=[0,1,2,3].map(i=>raw.readUInt32LE(432+4*i));assert.deepEqual(packed,[Math.fround(frame.intensity),Math.fround(frame.distance)]);assert.deepEqual(flags,[0,0,0,0]);assert.equal(raw.readUInt32LE(428),frame.enabled?4:1);
  return {packed,flags,uniformWithoutSsrSha256:D(Buffer.concat([raw.subarray(0,404),raw.subarray(412)])),raw};
}
async function capture(page,dir,frame,backend,color){
  const {raw:uniform,...summary}=verifyTrace(frame.trace,backend,frame);
  if(uniform){await writeFile(resolve(dir,frame.name+".uniform.bin"),uniform);frame.trace.writes[0]={label:ADV,offset:0,bufferSize:448,bytes:448,sha256:D(uniform)}}
  Object.assign(frame.trace,summary);
  const png=await page.locator("#gpu").screenshot({path:resolve(dir,frame.name+".png")});
  const decoded=await bounded(page.evaluate(async b64=>{
    const image=await createImageBitmap(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type:"image/png"}));
    const ctx=new OffscreenCanvas(image.width,image.height).getContext("2d");ctx.drawImage(image,0,0);image.close();return {size:[ctx.canvas.width,ctx.canvas.height],rgba:Array.from(ctx.getImageData(0,0,ctx.canvas.width,ctx.canvas.height).data)};
  },png.toString("base64")),30000,"actual PNG decode");
  assert.deepEqual(decoded.size,SIZE);const raw=Buffer.from(decoded.rgba);
  await writeFile(resolve(dir,frame.name+".rgba"),raw);
  await writeFile(resolve(dir,frame.name+".scene.json"),frame.before.scene);
  frame.image={...pixelContract(raw,color,!frame.enabled||frame.intensity===0||backend==="webgl2"),pngSha256:D(png),sceneSha256:D(Buffer.from(frame.before.scene))};
  frame.afterCapture=await bounded(page.evaluate(()=>r41.ready()),5000,"postcapture ready");return raw;
}
function synthetic(){
  function base(color){const b=Buffer.alloc(SIZE[0]*SIZE[1]*4);for(let i=3;i<b.length;i+=4)b[i]=255;for(const [x,y]of ROI)b.fill(89,4*(y*SIZE[0]+x),4*(y*SIZE[0]+x)+3);for(let y=34;y<=38;y++)for(let x=69;x<=73;x++)b[4*(y*SIZE[0]+x)+(color==="red"?0:2)]=255;return b}
  function reflected(b,color){const q=Buffer.from(b),ch=color==="red"?0:2;for(const [x,y]of ROI)q[4*(y*SIZE[0]+x)+ch]+=24;return q}
  const r=base("red"),b=base("blue"),rr=reflected(r,"red"),bb=reflected(b,"blue");
  const make=()=>Object.fromEntries(Object.entries(PLANS).flatMap(([c,plan])=>plan.map(([n])=>[n,c==="red"?r:b])));
  const red=make();for(const n of ["short005","short010","medium025","long050","long-repeat"])red[n]=rr;red["blue-short"]=red["blue-long"]=bb;
  pixelContract(r,"red",true);pixelContract(b,"blue",true);
  assert.equal(classify(red,"webgpu").classification,"confirmed_guarded_red");const green={...red,short005:r,short010:r,"blue-short":b};assert.equal(classify(green,"webgpu").classification,"no_gap_observed");assert.equal(classify(make(),"webgl2").classification,"healthy_control");
  for(const bad of [{...red,long050:r,"long-repeat":r},{...red,"blue-long":b},{...red,"short010":r},{...red,"long-repeat":r},{...red,"off-short":rr},{...green,"blue-short":bb}])assert.throws(()=>classify(bad,"webgpu"));
  const blank=Buffer.alloc(r.length,0);assert.throws(()=>pixelContract(blank,"red",true));
  console.log(JSON.stringify({pureClassifier:true,positive:3,negative:7,scope:"synthetic arrays only, no actual renderer/browser"}));
}
async function main(){
  const root=resolve(process.env.TRIA_PACKAGE_DIR??"");assert.ok(process.env.TRIA_PACKAGE_DIR,"exact installed package required");
  const backend=process.env.TRIA_R41_SSR_BACKEND;assert.ok(["webgpu","webgl2"].includes(backend));assert.equal(process.env.TRIA_SDK_FEATURE_BACKEND,backend);
  const evidence=resolve(process.env.TRIA_R41_SSR_EVIDENCE_DIR??"");assert.ok(process.env.TRIA_R41_SSR_EVIDENCE_DIR);await mkdir(evidence,{recursive:false});
  const launch=sdkFeatureLaunchOptions(backend,process.platform,process.env),report={schema:1,scope:"Actual software native SSR maximum-distance contract, separate GL2 control, no hardware or broad parity claim.",backend,status:"INCOMPLETE_OR_GATE_FAILURE",pass:false,cases:[],requests:[]};
  const raws={};let browser,server;
  try{
    report.package=await verifyPackage(root);
    if(backend==="webgpu"){assert.equal(launch.profile,"software-vulkan-headful");assert.equal(launch.mode,"headful-x11");assert.equal(launch.options.headless,false);assert.ok(launch.options.args.includes("--ozone-platform=x11")&&!launch.options.args.includes("--disable-vulkan-surface"))}
    else{assert.equal(launch.profile,"default");assert.equal(launch.mode,"headless");assert.equal(launch.options.headless,true);assert.ok(launch.options.args.includes("--use-angle=swiftshader"))}
    report.launch={profile:launch.profile,mode:launch.mode,headless:launch.options.headless,flags:launch.options.args};
    server=createServer(async(req,res)=>{
      const path=new URL(req.url,"http://127.0.0.1").pathname;report.requests.push({method:req.method,path});
      if(path==="/")return res.writeHead(200,{"Content-Type":"text/html"}).end('<!doctype html><style>body{margin:0}canvas{display:block;width:97px;height:73px}</style><canvas id="gpu" width="97" height="73"></canvas>');
      if(path==="/favicon.ico")return res.writeHead(204).end();const file=resolve(root,"."+path);
      if(!["dist","wasm"].some(dir=>file.startsWith(resolve(root,dir)+sep)))return res.writeHead(404).end();
      try{res.writeHead(200,{"Content-Type":({".wasm":"application/wasm",".js":"text/javascript"})[extname(file)]||"application/octet-stream"}).end(await readFile(file))}catch{res.destroy()}
    });await new Promise((r,j)=>{server.once("error",j);server.listen(0,"127.0.0.1",r)});
    const {chromium}=require("playwright");browser=await chromium.launch(launch.options);report.browser=browser.version();report.node=process.version;
    const origin="http://127.0.0.1:"+server.address().port;
    for(const color of casesFor(backend)){
      const directory=resolve(evidence,color);await mkdir(directory);const page=await browser.newPage({viewport:{width:256,height:128},deviceScaleFactor:1});
      const errors=[],external=[];page.on("pageerror",e=>errors.push(e.message));page.on("request",r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(origin+"/"))external.push(r.url())});
      const row={color,frames:[],invalid:[],errors,external,reached:"setup",pass:false,requestStart:report.requests.length};report.cases.push(row);
      try{
        await installStudioGpuFence(page);await page.goto(origin);
        row.initial=await bounded(page.evaluate(setup,{backend,color}),90000,"actual renderer setup");
        for(const [name,enabled,intensity,distance]of PLANS[color]){
          row.reached=name;
          if(name==="long-repeat")row.invalid=await bounded(page.evaluate(()=>r41.invalid()),10000,"actual invalid option controls");
          const frame=await bounded(page.evaluate(args=>r41.draw(args),{enabled,intensity,distance}),65000,name);frame.name=name;
          raws[name]=await capture(page,directory,frame,backend,color);row.frames.push(frame);
          console.log("R41_SSR_FRAME "+JSON.stringify({color,name,enabled,intensity,distance,packed:frame.trace.packed,ssrPasses:frame.trace.ssrPasses,image:frame.image}));
        }
        assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
        row.final=await bounded(page.evaluate(()=>r41.ready()),5000,"precleanup final diagnostics");
        row.cleanup=await bounded(page.evaluate(()=>r41.cleanup()),5000,"restore native observer hooks");assert.equal(row.cleanup,true);row.reached="finished";row.pass=true;
      }catch(x){row.error=err(x);throw x}
      finally{await page.close();row.requestEnd=report.requests.length;await writeFile(resolve(directory,"case-report.json"),JSON.stringify(row,null,2)+"\n")}
    }
    report.result=classify(raws,backend);report.packageAfter=await verifyPackage(root);assert.deepEqual(report.packageAfter,report.package);
    report.status=backend==="webgl2"?"GL2_SSR_UNSUPPORTED_CONTROL":report.result.classification==="confirmed_guarded_red"?"OBSERVED_SSR_MAX_DISTANCE_FLOOR":"SSR_DISTANCE_RESPECTED";
    report.pass=report.status!=="OBSERVED_SSR_MAX_DISTANCE_FLOOR";process.exitCode=report.pass?0:1;
  }catch(x){report.error=err(x);process.exitCode=2}
  finally{await browser?.close();if(server)await new Promise(r=>server.close(r));await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n");console.log(JSON.stringify({status:report.status,pass:report.pass,cases:report.cases.length,result:report.result??null}))}
}
if(process.argv[2]==="--self-test")synthetic();else main().catch(x=>{console.error(x);process.exitCode=2});
