// Pure/injected protocol tests. No Tria module, browser, or real timer is used.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, mkdtempSync, copyFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import {
  FIXTURE, POSES, PROTOCOL, runRibbonMeasurement, verifyInstalledBinding, verifyArchiveReceipt,
} from './benchmark-ribbon.mjs';

const fixture = readFileSync(new URL('../crates/tria-assets/fixtures/ribbon.glb', import.meta.url));
const binary = Buffer.from('injected module bytes; not WebAssembly');
const glue = Buffer.from('injected glue; not JavaScript to execute');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const [width, height] = [192, 144];
const solid = () => {
  const bytes = new Uint8Array(width * height * 4);
  for (let i = 3; i < bytes.length; i += 4) bytes[i] = 255;
  return bytes;
};
function setup({fault, grow = false, fixtureBytes = fixture, expectedWasmSha256 = hash(binary)} = {}) {
  const events = [];
  let tick = 0, draws = 0, disposed = 0, fits = 0, pose = 0;
  const memory = new WebAssembly.Memory({initial: 1});
  function frame(time) {
    const bytes = solid();
    const index = POSES.findIndex(p => p.time === time);
    const [x, y] = POSES[index].pixel;
    // Distinct, interior witnesses; deliberately not actual rasterizer output.
    for (let r = y - 1; r <= y + 1; r++) {
      for (let c = x - 1; c <= x + 1; c++) {
        bytes[(r * width + c) * 4] = 20 + index;
      }
    }
    if (fault === 'blank' && time === .5) return solid();
    if (fault === 'clipped' && time === .5) bytes[0] = 1;
    if (fault === 'duplicate') {
      const common = solid();
      for (const p of POSES) common[(p.pixel[1] * width + p.pixel[0]) * 4] = 20;
      return common;
    }
    const firstWarmDraw = 1 + POSES.length + 1;
    const firstTrialDraw = 1 + POSES.length * (1 + PROTOCOL.warmupCycles) + 1;
    if ((fault === 'warm-hash' && draws === firstWarmDraw) ||
        (fault === 'trial-hash' && draws === firstTrialDraw + 1)) {
      bytes[(y * width + x) * 4] ^= 1;
    }
    if (fault === 'picked-background' && time === .5) bytes[(y * width + x) * 4] = 0;
    return bytes;
  }
  const model = {
    root: 7, warnings: [], playing: {name: 'Lift and billow', duration: 1},
    get time() { events.push(['read-pose',pose]); return pose; },
    set time(value) { events.push(['seek', value]); pose = value; },
    play(name, options) {
      assert.equal(name, 'Lift and billow');
      assert.deepEqual(options, {loop: 'once', speed: 0, time: 1});
      pose = options.time;
      events.push(['play', pose]);
    },
    find(name) { return {Lift: 8, Ribbon: 9}[name]; },
  };
  class Engine {
    constructor(w, h) {
      assert.deepEqual([w, h], [width, height]);
      this.width = w; this.height = h; this.loaded = false;
      events.push(['engine']);
      this.camera = {
        lookAt: view => { assert.deepEqual(view, {eye:[0,0,4], target:[0,0,0]}); events.push(['lookAt']); },
        fit: id => { assert.equal(id, 7); assert.equal(pose, 1); fits++; events.push(['fit']); },
      };
      this.models = {loadGlb: bytes => {
        assert.equal(bytes, fixtureBytes); this.loaded = true; events.push(['load']);
        if(grow) memory.grow(1);
        return model;
      }};
      this.scene = {
        worldPosition: id => { events.push(['joint']); assert.equal(id,8); return [0, fault === 'lift' && pose === .5 ? 0 : pose, 0]; },
        worldBounds: id => { events.push(['bounds']); assert.equal(id,7); return {size: fault === 'bounds' && pose === .5 ? [2,1,0] : [2,1+pose,pose]}; },
        getName: id => id === 9 ? 'Ribbon' : 'Wrong',
      };
    }
    renderCpu() {
      draws++; events.push(['draw', this.loaded ? pose : 'empty']);
      if (!this.loaded) return solid();
      if (fault === 'short-frame' && pose === .5) return new Uint8Array(4);
      return frame(pose);
    }
    pickPixel(x, y) {
      events.push(['pick', pose]);
      const index = POSES.findIndex(p => p.time === pose);
      assert.deepEqual([x,y], POSES[index].pixel);
      return { nodeId: fault === 'node' && pose === .5 ? 8 : 9,
        primitive: {kind:'triangle', index: fault === 'triangle' && pose === .5 ? 0 : index} };
    }
    dispose() { disposed++; events.push(['dispose']); }
  }
  const snapshot = {rss:100000,heapTotal:80000,heapUsed:30000,external:2000,arrayBuffers:1000};
  const deps = {
    fixture: fixtureBytes, expectedWasmSha256,
    importSdk: async () => { events.push(['import']); return {TriaEngine:Engine,version:()=> 'injected',
      initTriaSync: bytes => { assert.equal(bytes,binary); events.push(['init']); }}; },
    readWasm: () => { events.push(['read-wasm']); return binary; },
    getMemory: async () => { events.push(['memory']); return memory; },
    sampleMemory: () => { events.push(['sample-memory']); return fault === 'invalid-memory' ? {...snapshot,rss:NaN} : snapshot; },
    clock: () => { events.push(['clock']); return ++tick; },
  };
  return {deps,events,snapshot,stats:()=>({tick,draws,disposed,fits})};
}

test('predeclared fixture and camera pose constants are exact', () => {
  assert.equal(fixture.length, 2664);
  assert.equal(hash(fixture), 'c142cc4b0112792ed5278516504d102ffe0d2b42089a681681bca1824c127cc0');
  assert.deepEqual(FIXTURE,{bytes:2664,sha256:hash(fixture)});
  assert.deepEqual(POSES.map(p=>[p.time,p.bounds,p.pixel,p.triangle]), [
    [0,[2,1,0],[78,95],0],[.5,[2,1.5,.5],[78,78],1],[1,[2,2,1],[108,72],2],
  ]);
  assert.deepEqual(PROTOCOL,{viewport:[192,144],warmupCycles:2,trials:5,cyclesPerTrial:10});
});

test('deterministic injected protocol times separate phases and only approved cycles', async () => {
  const f = setup();
  const report = await runRibbonMeasurement(f.deps);
  assert.equal(report.backend, 'cpu');
  assert.equal(report.wasm.sha256, hash(binary));
  assert.equal(report.preflight.length, 3);
  assert.equal(new Set(report.preflight.map(p=>p.rgbaSha256)).size,3);
  assert.deepEqual(report.preflight.map(p=>[p.time,p.liftY,p.bounds,p.hit]), POSES.map(p=>[
    p.time,p.time,p.bounds,{node:'Ribbon',primitive:{kind:'triangle',index:p.triangle}},
  ]));
  assert.deepEqual(Object.keys(report.phasesMs), ['sdkImport','wasmRead','wasmInit','engineCreate','initialCamera',
    'emptyRender','glbLoad','clipAndFixedCamera','firstPoseSeek','firstAssetRender']);
  assert.ok(Object.values(report.phasesMs).every(ms=>ms===1));
  const n = PROTOCOL.cyclesPerTrial * POSES.length;
  assert.equal(report.trials.length, PROTOCOL.trials);
  for (const trial of report.trials) {
    assert.equal(trial.poseSeekMs.length,n); assert.equal(trial.renderCpuMs.length,n);
    assert.ok(trial.poseSeekMs.every(ms=>ms===1)); assert.ok(trial.renderCpuMs.every(ms=>ms===1));
    assert.equal(trial.hashesVerified,n);
    assert.equal(trial.terminalRgbaSha256,report.preflight.at(-1).rgbaSha256);
  }
  assert.equal(report.steady.poseSeekMedianMs,1); assert.equal(report.steady.renderCpuMedianMs,1);
  assert.deepEqual(f.stats(), {tick: 2*10+4*n*PROTOCOL.trials,
    draws:1+POSES.length*(1+PROTOCOL.warmupCycles+PROTOCOL.trials*PROTOCOL.cyclesPerTrial),disposed:1,fits:1});
  const measuredClockIndex = f.events.findIndex(e=>e[0]==='clock' &&
    f.events.slice(0,f.events.indexOf(e)).filter(a=>a[0]==='clock').length===20);
  assert.equal(f.events.slice(0,measuredClockIndex).filter(e=>e[0]==='draw').length,1+POSES.length*(1+PROTOCOL.warmupCycles));
  const brackets=[]; let open=null;
  for(const [event] of f.events) {
    if(event==='clock') {
      if(open===null) open=[];
      else {brackets.push(open); open=null;}
    } else if(open!==null) open.push(event);
  }
  assert.equal(open,null);
  assert.deepEqual(brackets.slice(0,10),[['import'],['read-wasm'],['init'],['engine'],['lookAt'],['draw'],
    ['load'],['play','fit'],['seek'],['draw']]);
  assert.deepEqual(brackets.slice(10),Array.from({length:n*PROTOCOL.trials},()=>[['seek'],['draw']]).flat());
  const stages=['before-sdk-import','after-sdk-import','after-wasm-init','after-engine-create','after-glb-load',
    'after-first-asset-render','after-preflight','after-warmup',...Array.from({length:5},(_,i)=>`after-trial-${i+1}`),'after-dispose'];
  assert.deepEqual(report.memory.map(s=>s.stage),stages);
  report.memory.forEach((m,i)=>{
    assert.deepEqual(m.processBytes,f.snapshot);
    assert.equal(m.wasmLinearBytes,i<2 ? null : 65536);
  });
});

test('wrong fixture and wrong bound module bytes reject before use', async () => {
  const wrong=Buffer.from(fixture); wrong[20]^=1;
  const f=setup({fixtureBytes:wrong});
  await assert.rejects(runRibbonMeasurement(f.deps),/fixture SHA-256/);
  assert.deepEqual(f.events,[]);
  const b=setup({expectedWasmSha256:'a'.repeat(64)});
  await assert.rejects(runRibbonMeasurement(b.deps),/WASM.*SHA-256/);
  assert.equal(b.events.some(e=>e[0]==='init'),false);
  assert.equal(b.stats().disposed,0);
});

for (const [fault,reason] of [
  ['blank',/nonblank/],['clipped',/viewport border/],['duplicate',/distinct pose hashes/],
  ['bounds',/posed bounds/],['lift',/joint lift/],['triangle',/triangle pick/],['node',/ribbon node/],
  ['short-frame',/RGBA byte count/],['picked-background',/picked pixel.*background/],
]) test(`preflight rejects ${fault} before warm-up or measured frames`,async()=>{
  const f=setup({fault});
  await assert.rejects(runRibbonMeasurement(f.deps),reason);
  assert.equal(f.stats().disposed,1);
  assert.ok(f.stats().draws<=1+POSES.length);
});

test('failed warm-up prevents any steady clock readings; failed timed frame prevents a report',async()=>{
  const w=setup({fault:'warm-hash'});
  await assert.rejects(runRibbonMeasurement(w.deps),/warm-up.*hash mismatch/);
  assert.equal(w.stats().tick,20);
  assert.equal(w.stats().disposed,1);
  const t=setup({fault:'trial-hash'});
  await assert.rejects(runRibbonMeasurement(t.deps),/trial 1.*hash mismatch/);
  assert.equal(t.stats().tick,28);
  assert.equal(t.stats().disposed,1);
});

test('invalid process metric cannot become a report', async () => {
  const f=setup({fault:'invalid-memory'});
  await assert.rejects(runRibbonMeasurement(f.deps),/memory.*rss/);
  assert.deepEqual(f.events,[['sample-memory']]);
});

test('installed binding demands fresh manifest and actual raw glue/WASM digests',()=>{
  const binding={schema:'tria-build-input-binding-v1',kind:'web',mode:'fresh_build',
    inputs:{sha256:'b'.repeat(64)},outputs:{'packages/tria-web/wasm/tria_wasm_gpu_bg.wasm':hash(binary),
      'packages/tria-web/wasm/tria_wasm_gpu.js':hash(glue)}};
  assert.deepEqual(verifyInstalledBinding(binding,glue),{inputSha256:'b'.repeat(64),wasmSha256:hash(binary),glueSha256:hash(glue)});
  assert.throws(()=>verifyInstalledBinding({...binding,mode:'manual_unverified'},glue),/fresh Web binding/);
  assert.throws(()=>verifyInstalledBinding(binding,Buffer.from('different')),/raw glue SHA-256/);
  assert.throws(()=>verifyInstalledBinding({...binding,inputs:{sha256:'wrong'}},glue),/input SHA-256/);
  assert.throws(()=>verifyInstalledBinding({...binding,outputs:{}},glue),/WASM SHA-256/);
});


test('WASM linear memory growth is observed, not inferred from process metrics or disposal',async()=>{
  const f=setup({grow:true});
  const report=await runRibbonMeasurement(f.deps);
  assert.deepEqual(report.memory.map(m=>m.wasmLinearBytes),[null,null,65536,65536,...Array(10).fill(131072)]);
  assert.ok(report.memory.every(m=>m.processBytes.rss===100000));
});

test('invalid clock ending engine creation still disposes the created engine',async()=>{
  const f=setup(); let called=0;
  f.deps.clock=()=> ++called===8 ? Infinity : called;
  await assert.rejects(runRibbonMeasurement(f.deps),/measurement clock/);
  assert.equal(f.stats().disposed,1);
  assert.equal(f.stats().draws,0);
});

test('archive receipt matches exact local archive, package identity, and all used JS/WASM bytes',()=>{
  const archive=Buffer.from('test-only archive stand-in; not a tarball');
  const files={
    'package.json':hash(Buffer.from('pkg')),
    'dist/gpu.js':hash(Buffer.from('gpu')),
    'dist/engine.js':hash(Buffer.from('engine')),
    'wasm/BUILD_BINDING.json':hash(Buffer.from('binding')),
    'wasm/tria_wasm_gpu_bg.wasm':hash(binary),
    'wasm/tria_wasm_gpu.js':hash(glue),
  };
  const receipt={name:'@tria-rs/web',version:'1.0.0',archiveBytes:archive.length,archiveSha256:hash(archive),
    files:[...Object.entries(files).map(([path,sha256])=>({path,sha256})),{path:'README.md',sha256:'d'.repeat(64)}]};
  assert.equal(verifyArchiveReceipt(receipt,archive,'1.0.0',files),hash(archive));
  assert.throws(()=>verifyArchiveReceipt(receipt,Buffer.from('wrong'),'1.0.0',files),/archive byte count/);
  const changed=Buffer.from(archive); changed[0]^=1;
  assert.throws(()=>verifyArchiveReceipt(receipt,changed,'1.0.0',files),/archive SHA-256/);
  assert.throws(()=>verifyArchiveReceipt(receipt,archive,'2.0.0',files),/package version/);
  assert.throws(()=>verifyArchiveReceipt({...receipt,files:receipt.files.slice(1)},archive,'1.0.0',files),/runtime file inventory/);
  assert.throws(()=>verifyArchiveReceipt({...receipt,files:[...receipt.files,receipt.files[0]]},archive,'1.0.0',files),/Duplicate receipt file/);
  assert.throws(()=>verifyArchiveReceipt(receipt,archive,'1.0.0',{...files,'dist/engine.js':'a'.repeat(64)}),/runtime file SHA-256/);
  assert.throws(()=>verifyArchiveReceipt(receipt,archive,'1.0.0',{...files,'dist/extra.js':'a'.repeat(64)}),/runtime file inventory/);
});

test('CLI without a real local installation fails without producing a timing report',t=>{
  const dir=mkdtempSync(join(tmpdir(),'tria-ribbon-protocol-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const script=join(dir,'benchmark-ribbon.mjs'), asset=join(dir,'ribbon.glb');
  copyFileSync(new URL('./benchmark-ribbon.mjs',import.meta.url),script);
  writeFileSync(asset,fixture);
  const result=spawnSync(process.execPath,[script,asset,join(dir,'test.tgz'),join(dir,'receipt.json')],{encoding:'utf8'});
  assert.notEqual(result.status,0);
  assert.match(result.stderr,/node_modules/);
  assert.equal(result.stdout,'');
});
