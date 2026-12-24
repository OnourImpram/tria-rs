// Copy this standalone harness into a clean, locally installed npm consumer.
// Run in a new Node process. No browser/GPU, network or dependency install here.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, realpathSync, statSync } from 'node:fs';
import { availableParallelism, cpus, platform, arch, release } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { performance } from 'node:perf_hooks';
import { fileURLToPath } from 'node:url';

export const FIXTURE = Object.freeze({bytes:2664,sha256:'c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0'});
export const POSES = Object.freeze([
  {time:0,bounds:[2,1,0],pixel:[78,95],triangle:0},
  {time:.5,bounds:[2,1.5,.5],pixel:[78,78],triangle:1},
  {time:1,bounds:[2,2,1],pixel:[108,72],triangle:2},
]);
export const PROTOCOL = Object.freeze({viewport:[192,144],warmupCycles:2,trials:5,cyclesPerTrial:10});
const [WIDTH,HEIGHT] = PROTOCOL.viewport;
const SHA256 = /^[\da-f]{64}$/;
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const MEMORY_FIELDS = ['rss','heapTotal','heapUsed','external','arrayBuffers'];
const assetModule = 'tria_wasm_gpu';
const rawPath = `wasm/${assetModule}.js`;
const binaryPath = `wasm/${assetModule}_bg.wasm`;
const bindingPath = 'wasm/BUILD_BINDING.json';
const runtimeFile = path => ['package.json',bindingPath,rawPath,binaryPath].includes(path) ||
  (path.startsWith('dist/') && path.endsWith('.js'));

export function verifyInstalledBinding(binding, glue) {
  assert.ok(binding?.schema==='tria-build-input-binding-v1' && binding.kind==='web' &&
    binding.mode==='fresh_build','Expected installed fresh Web binding');
  assert.match(binding.inputs?.sha256 ?? '', SHA256, 'Invalid binding input SHA-256');
  const expected = binding.outputs?.[`packages/tria-web/${binaryPath}`];
  assert.match(expected ?? '', SHA256, 'Invalid binding WASM SHA-256');
  const actualGlue = sha256(glue);
  assert.equal(actualGlue,binding.outputs?.[`packages/tria-web/${rawPath}`],'Installed raw glue SHA-256 mismatch');
  return {inputSha256:binding.inputs.sha256,wasmSha256:expected,glueSha256:actualGlue};
}

// The trusted release package receipt comes from scripts/npm_consumer.py. Check
// the actual local tar digest and runtime subset against it, not a version label.
// The binary entry is first checked against the build binding; runRibbonMeasurement
// then verifies the actual bytes read before initialization.
export function verifyArchiveReceipt(receipt, archive, version, runtimeDigests) {
  assert.equal(receipt?.name,'@tria-rs/web','Unexpected receipt package name');
  assert.equal(receipt.version,version,'Unexpected receipt package version');
  assert.equal(archive.byteLength,receipt.archiveBytes,'Unexpected archive byte count');
  const digest=sha256(archive);
  assert.equal(digest,receipt.archiveSha256,'Unexpected archive SHA-256');
  assert.ok(Array.isArray(receipt.files),'Missing package receipt files');
  const seen=new Set(), expected={};
  for(const file of receipt.files) {
    assert.equal(typeof file.path,'string','Invalid receipt file path');
    assert.ok(!seen.has(file.path),'Duplicate receipt file');
    seen.add(file.path);
    if(runtimeFile(file.path)) expected[file.path]=file.sha256;
  }
  assert.deepEqual(Object.keys(runtimeDigests).sort(),Object.keys(expected).sort(),'Unexpected runtime file inventory');
  for(const [path,actual] of Object.entries(runtimeDigests)) {
    assert.match(actual,SHA256,`Invalid runtime digest: ${path}`);
    assert.equal(actual,expected[path],`Unexpected runtime file SHA-256: ${path}`);
  }
  return digest;
}

// Every clock sample brackets exactly the named API operation, never hashing,
// PNG, picking, memory sampling or correctness validation. Async SDK import is
// the sole promise-based phase. Injecting a logical clock exercises the protocol
// without running real timings or generating performance evidence.
function elapsed(clock,start) {
  const end = clock();
  assert.ok(Number.isFinite(start) && start>=0 && Number.isFinite(end) && end>=start && Number.isFinite(end-start),'Invalid measurement clock');
  return end-start;
}
function timed(clock, fn) {
  const start=clock(), value=fn();
  return [value,elapsed(clock,start)];
}
async function timedAsync(clock, fn) {
  const start=clock(), value=await fn();
  return [value,elapsed(clock,start)];
}
function snapshot(stage, sampleMemory, memory) {
  const source=sampleMemory(), processBytes={};
  for(const key of MEMORY_FIELDS) {
    assert.ok(Number.isSafeInteger(source[key]) && source[key]>=0,`Invalid process memory metric ${key}`);
    processBytes[key]=source[key];
  }
  return {stage,processBytes,wasmLinearBytes:memory===null ? null : memory.buffer.byteLength};
}
function checkRgba(bytes) {
  assert.ok(bytes instanceof Uint8Array && bytes.byteLength===WIDTH*HEIGHT*4,'Unexpected RGBA byte count or type');
}
function equalPixel(a,b,i) {
  return a[i]===b[i] && a[i+1]===b[i+1] && a[i+2]===b[i+2] && a[i+3]===b[i+3];
}
function checkEmpty(bytes) {
  checkRgba(bytes);
  for(let i=4;i<bytes.length;i+=4) {
    assert.ok(bytes[i]===bytes[0] && bytes[i+1]===bytes[1] && bytes[i+2]===bytes[2] && bytes[i+3]===bytes[3],
      'Empty framebuffer is not uniform');
  }
  assert.equal(bytes[3],255,'Expected opaque empty framebuffer');
}
function inspectPose(engine,model,lift,ribbon,expected,bytes,empty) {
  checkRgba(bytes);
  assert.equal(model.time,expected.time,`Unexpected pose clock at ${expected.time}`);
  const liftY=engine.scene.worldPosition(lift)[1];
  assert.equal(liftY,expected.time,`Unexpected joint lift at ${expected.time}`);
  const bounds=engine.scene.worldBounds(model.root)?.size;
  assert.deepEqual(bounds,expected.bounds,`Unexpected posed bounds at ${expected.time}`);
  let changedPixels=0;
  const min=[WIDTH,HEIGHT],max=[-1,-1];
  for(let i=0;i<bytes.length;i+=4) {
    if(equalPixel(bytes,empty,i)) continue;
    const x=(i/4)%WIDTH, y=Math.floor(i/4/WIDTH);
    changedPixels++;
    min[0]=Math.min(min[0],x); min[1]=Math.min(min[1],y);
    max[0]=Math.max(max[0],x); max[1]=Math.max(max[1],y);
  }
  assert.ok(changedPixels>0,`Expected nonblank ribbon pose at ${expected.time}`);
  assert.ok(min[0]>0 && min[1]>0 && max[0]<WIDTH-1 && max[1]<HEIGHT-1,`Ribbon touches viewport border at ${expected.time}`);
  const offset=(expected.pixel[1]*WIDTH+expected.pixel[0])*4;
  assert.ok(!equalPixel(bytes,empty,offset),`Ribbon picked pixel is background at ${expected.time}`);
  const hit=engine.pickPixel(...expected.pixel);
  assert.equal(hit?.nodeId,ribbon,`Wrong ribbon node at ${expected.time}`);
  assert.equal(engine.scene.getName(hit.nodeId),'Ribbon',`Wrong ribbon node name at ${expected.time}`);
  assert.deepEqual(hit.primitive,{kind:'triangle',index:expected.triangle},`Wrong triangle pick at ${expected.time}`);
  return {time:model.time,liftY,bounds,changedPixels,pixelBounds:{min,max},pixel:[...expected.pixel],
    hit:{node:'Ribbon',primitive:hit.primitive},rgbaSha256:sha256(bytes)};
}
function median(values) {
  const v=[...values].sort((a,b)=>a-b), middle=Math.floor(v.length/2);
  return v.length%2 ? v[middle] : v[middle-1]+(v[middle]-v[middle-1])/2;
}

export async function runRibbonMeasurement({fixture,expectedWasmSha256,importSdk,readWasm,getMemory,sampleMemory,clock}) {
  assert.equal(fixture.byteLength,FIXTURE.bytes,'Unexpected fixture byte count');
  assert.equal(sha256(fixture),FIXTURE.sha256,'Unexpected fixture SHA-256');
  assert.match(expectedWasmSha256,SHA256,'Invalid expected WASM SHA-256');
  const phasesMs={}, memory=[], snap=(stage,wasm=null)=>memory.push(snapshot(stage,sampleMemory,wasm));
  snap('before-sdk-import');
  const [sdk,importMs]=await timedAsync(clock,importSdk); phasesMs.sdkImport=importMs;
  snap('after-sdk-import');
  const [binary,readMs]=timed(clock,readWasm); phasesMs.wasmRead=readMs;
  assert.ok(binary instanceof Uint8Array && binary.byteLength>0 && binary.byteLength<=64*1024*1024,'Invalid loaded WASM bytes');
  const wasmSha256=sha256(binary);
  assert.equal(wasmSha256,expectedWasmSha256,'Actual WASM SHA-256 differs from installed binding');
  [,phasesMs.wasmInit]=timed(clock,()=>sdk.initTriaSync(binary));
  const wasm=await getMemory();
  assert.ok(wasm instanceof WebAssembly.Memory,'Expected actual WebAssembly.Memory');
  snap('after-wasm-init',wasm);
  const version=sdk.version();
  let engine;
  const preflight=[],trials=[];
  let clip;
  try {
    // Assign inside the callback so even an invalid end-clock still disposes it.
    [,phasesMs.engineCreate]=timed(clock,()=>{engine=new sdk.TriaEngine(WIDTH,HEIGHT);});
    assert.deepEqual([engine.width,engine.height],[WIDTH,HEIGHT],'Unexpected engine viewport');
    snap('after-engine-create',wasm);
    [,phasesMs.initialCamera]=timed(clock,()=>engine.camera.lookAt({eye:[0,0,4],target:[0,0,0]}));
    const [initial,emptyMs]=timed(clock,()=>engine.renderCpu()); phasesMs.emptyRender=emptyMs;
    checkEmpty(initial);
    const empty=initial.slice();
    const [model,loadMs]=timed(clock,()=>engine.models.loadGlb(fixture)); phasesMs.glbLoad=loadMs;
    assert.deepEqual(model.warnings,[],'Unexpected canonical ribbon import warnings');
    snap('after-glb-load',wasm);
    [,phasesMs.clipAndFixedCamera]=timed(clock,()=>{
      model.play('Lift and billow',{loop:'once',speed:0,time:1});
      engine.camera.fit(model.root);
    });
    clip=model.playing;
    assert.deepEqual(clip,{name:'Lift and billow',duration:1},'Unexpected ribbon clip');
    const lift=model.find('Lift'),ribbon=model.find('Ribbon');
    assert.ok(lift!==undefined && ribbon!==undefined,'Missing ribbon fixture nodes');
    // All three distinct, non-clipped poses must pass before any warm-up or
    // steady timing. Cold phase samples stay private until all later checks pass.
    for(const [i,p] of POSES.entries()) {
      let rgba;
      if(i===0) {
        [,phasesMs.firstPoseSeek]=timed(clock,()=>{model.time=p.time;});
        [rgba,phasesMs.firstAssetRender]=timed(clock,()=>engine.renderCpu());
        snap('after-first-asset-render',wasm);
      } else { model.time=p.time; rgba=engine.renderCpu(); }
      preflight.push(inspectPose(engine,model,lift,ribbon,p,rgba,empty));
    }
    assert.equal(new Set(preflight.map(p=>p.rgbaSha256)).size,POSES.length,'Expected distinct pose hashes');
    snap('after-preflight',wasm);
    function verifyFrame(p,rgba,label,i) {
      checkRgba(rgba);
      assert.equal(model.time,p.time,`${label}: pose clock mismatch`);
      assert.equal(sha256(rgba),preflight[i].rgbaSha256,`${label}: pose ${p.time} hash mismatch`);
    }
    for(let cycle=0;cycle<PROTOCOL.warmupCycles;cycle++) {
      for(const [i,p] of POSES.entries()) {
        model.time=p.time;
        verifyFrame(p,engine.renderCpu(),`warm-up ${cycle+1}`,i);
      }
    }
    snap('after-warmup',wasm);
    for(let trial=1;trial<=PROTOCOL.trials;trial++) {
      const poseSeekMs=[],renderCpuMs=[];
      let terminal;
      for(let cycle=0;cycle<PROTOCOL.cyclesPerTrial;cycle++) {
        for(const [i,p] of POSES.entries()) {
          const [,seekMs]=timed(clock,()=>{model.time=p.time;});
          const [rgba,renderMs]=timed(clock,()=>engine.renderCpu());
          // Immediately hash actual returned bytes, outside each measured call.
          // This includes intermediate, not only terminal, frames in each trial.
          verifyFrame(p,rgba,`trial ${trial} cycle ${cycle+1}`,i);
          poseSeekMs.push(seekMs); renderCpuMs.push(renderMs); terminal=rgba;
        }
      }
      const end=inspectPose(engine,model,lift,ribbon,POSES.at(-1),terminal,empty);
      assert.equal(end.rgbaSha256,preflight.at(-1).rgbaSha256,`trial ${trial} terminal hash mismatch`);
      trials.push({trial,poseSeekMs,renderCpuMs,hashesVerified:renderCpuMs.length,terminalRgbaSha256:end.rgbaSha256});
      snap(`after-trial-${trial}`,wasm);
    }
  } finally { engine?.dispose(); }
  snap('after-dispose',wasm);
  return {status:'VERIFIED',backend:'cpu',version,protocol:PROTOCOL,asset:{...FIXTURE,warnings:[]},clip,
    wasm:{bytes:binary.byteLength,sha256:wasmSha256},phasesMs,preflight,trials,
    steady:{poseSeekMedianMs:median(trials.flatMap(t=>t.poseSeekMs)),renderCpuMedianMs:median(trials.flatMap(t=>t.renderCpuMs))},memory};
}

function boundedFile(path,maxBytes) {
  const info=statSync(path);
  assert.ok(info.isFile() && info.size>0 && info.size<=maxBytes,'Input file exceeds measurement budget or is not regular');
  const bytes=readFileSync(path);
  assert.equal(bytes.byteLength,info.size,'Input file size changed while reading');
  return bytes;
}
function installed() {
  const packageRoot=join(dirname(fileURLToPath(import.meta.url)),'node_modules','@tria-rs','web');
  assert.equal(realpathSync(packageRoot),packageRoot,'Use a real local installation, not a workspace symlink');
  for(const [specifier,path] of [['@tria-rs/web/gpu','dist/gpu.js'],[`@tria-rs/web/${rawPath}`,rawPath],
    [`@tria-rs/web/${binaryPath}`,binaryPath]]) {
    assert.equal(fileURLToPath(import.meta.resolve(specifier)),join(packageRoot,path),`Unexpected installed resolution for ${specifier}`);
  }
  const regular=path=>{
    const file=join(packageRoot,path);
    assert.equal(realpathSync(file),file,`Unexpected installed file symlink: ${path}`);
    return boundedFile(file,64*1024*1024);
  };
  const binaryFile=join(packageRoot,binaryPath), binaryInfo=statSync(binaryFile);
  assert.ok(binaryInfo.isFile() && binaryInfo.size>0 && binaryInfo.size<=64*1024*1024,'Invalid installed WASM file size');
  const meta=regular('package.json');
  const pkg=JSON.parse(meta);
  assert.equal(pkg.name,'@tria-rs/web','Unexpected installed package');
  const bindingBytes=regular(bindingPath);
  const bound=verifyInstalledBinding(JSON.parse(bindingBytes),regular(rawPath));
  const entries=readdirSync(join(packageRoot,'dist'),{withFileTypes:true});
  assert.ok(entries.every(e=>e.isFile()),'Expected regular, flat emitted dist directory');
  const emittedJs=Object.fromEntries(entries.map(e=>e.name).filter(p=>p.endsWith('.js')).sort()
    .map(p=>[`dist/${p}`,sha256(regular(`dist/${p}`))]));
  assert.ok('dist/gpu.js' in emittedJs,'Missing emitted GPU entry point');
  const runtimeDigests={'package.json':sha256(meta),[bindingPath]:sha256(bindingBytes),
    [rawPath]:bound.glueSha256,[binaryPath]:bound.wasmSha256,...emittedJs};
  return {binaryFile,pkg,bound,runtimeDigests};
}
async function main() {
  const [fixturePath,archivePath,receiptPath,...extra]=process.argv.slice(2);
  assert.ok(fixturePath && archivePath && receiptPath && !extra.length,
    'Usage: node benchmark-ribbon.mjs /path/to/canonical/ribbon.glb /path/to/tria.tgz /path/to/web-package-report.json');
  // Inventory/manifest/receipt and glue/JS reads precede the timed import;
  // this is cold module evaluation in a fresh process, NOT a cold disk cache.
  const fixture=boundedFile(fixturePath,FIXTURE.bytes);
  assert.equal(fixture.byteLength,FIXTURE.bytes,'Unexpected fixture byte count');
  assert.equal(sha256(fixture),FIXTURE.sha256,'Unexpected fixture SHA-256');
  const {binaryFile,pkg,bound,runtimeDigests}=installed();
  const receiptBytes=boundedFile(receiptPath,4*1024*1024);
  const archiveSha256=verifyArchiveReceipt(JSON.parse(receiptBytes),boundedFile(archivePath,64*1024*1024),pkg.version,runtimeDigests);
  const report=await runRibbonMeasurement({fixture,expectedWasmSha256:bound.wasmSha256,
    importSdk:()=>import('@tria-rs/web/gpu'),readWasm:()=>readFileSync(binaryFile),
    getMemory:async()=> (await import('@tria-rs/web/wasm/tria_wasm_gpu.js')).wasm_memory(),
    sampleMemory:()=>process.memoryUsage(),clock:()=>performance.now()});
  const envelope={schema:'tria-installed-ribbon-cpu-v1',
    scope:'Fresh Node process, asset-enabled WASM CPU only. OS caches and host load uncontrolled. No GPU, Three.js, FPS, or memory attribution claim.',
    host:{node:process.version,platform:platform(),arch:arch(),release:release(),cpuModel:cpus()[0]?.model??null,
      logicalCpus:cpus().length,availableParallelism:availableParallelism()},
    provenance:{harnessSha256:sha256(readFileSync(fileURLToPath(import.meta.url))),packageVersion:pkg.version,
      archiveSha256,packageReceiptSha256:sha256(receiptBytes),bindingInputSha256:bound.inputSha256,runtimeDigests},...report};
  process.stdout.write(JSON.stringify(envelope,null,2)+'\n');
}
if(process.argv[1] && resolve(process.argv[1])===fileURLToPath(import.meta.url)) {
  main().catch(error=>{console.error(error?.message??String(error)); process.exitCode=1;});
}
