// Current WASM kernel benchmark; intentionally not a Three.js renderer benchmark.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import * as bench from '../packages/tria-web/bench_runner.mjs';

const ROOT=fileURLToPath(new URL('../',import.meta.url));
const wasmFile='packages/tria-web/wasm/tria_wasm_bg.wasm';
const HASHED=['scripts/benchmark-web.mjs','packages/tria-web/bench_runner.mjs',
  'packages/tria-web/wasm/tria_wasm.js',wasmFile];
const hash=(file)=>createHash('sha256').update(readFileSync(path.join(ROOT,file))).digest('hex');
function git(...args){
  try{return execFileSync('git',args,{cwd:ROOT,encoding:'utf8',stdio:['ignore','pipe','ignore']}).trim();}
  catch{return null;}
}
function parseArgs(argv){
  const opts={passes:100,warmup:20,trials:5,out:'dist/benchmark-web.json'};
  for(let i=0;i<argv.length;i+=2){
    const [flag,value]=argv.slice(i,i+2);
    if(value===undefined || !['--passes','--warmup','--trials','--out'].includes(flag))
      throw new Error('Use --passes N --warmup N --trials N --out path');
    const key=flag.slice(2);
    opts[key]=key==='out' ? value : Number(value);
  }
  for (const key of ['passes','trials','warmup']){
    assert(Number.isInteger(opts[key])&&opts[key]>0&&opts[key]<=10000,'invalid '+key);
  }
  assert(opts.trials<=50,'too many trials');
  return opts;
}
function approximately(actual,expected,tolerance,reason){
  assert(Number.isFinite(actual)&&Math.abs(actual-expected)<=tolerance,
    reason+': '+actual+' versus '+expected);
}
function median(values){
  const sorted=[...values].sort((a,b)=>a-b),i=Math.floor(sorted.length/2);
  return sorted.length%2 ? sorted[i] : (sorted[i-1]+sorted[i])/2;
}
// Deterministic, varied, preallocated inputs; calls include the SDK adapter's copies.
const N=600;
const curves=new Float64Array(N*5),beziers=new Float64Array(N*13);
const matrices=new Float32Array(10000*16);
for(let i=0;i<N;i++){
  const t=i/(N-1), a=0.1+(i%5)*0.1,b=0.9-(i%7)*0.05;
  // x(t) == y(t): inverting the curve must recover the input t for all 600 cases.
  curves.set([t,a,a,b,b],i*5);
  // Varied 3D curves with independent analytic reference below.
  beziers.set([t, 0,-1,2, 1+(i%11),2,-3, -2,3,1, 3,-4,2],i*13);
}
function sum(values){let v=0;for(const x of values)v+=x;return v;}
function sumX(values){let v=0;for(let i=12;i<values.length;i+=16)v+=values[i];return v;}
function verify(){
  const curve=bench.sampleCurvesBatch(curves);
  assert.equal(curve.length,N);
  for(let i=0;i<N;i++)approximately(curve[i],curves[i*5],2e-11,'identity curve '+i);
  const cubic=bench.bezier3dBatch(beziers);
  assert.equal(cubic.length,N*3);
  for(let i=0;i<N;i++){
    const j=i*13,t=beziers[j],s=1-t;
    for(let axis=0;axis<3;axis++){
      const reference=(s**3)*beziers[j+1+axis]+3*s*s*t*beziers[j+4+axis]
        +3*s*t*t*beziers[j+7+axis]+(t**3)*beziers[j+10+axis];
      approximately(cubic[i*3+axis],reference,2e-11,'3D cubic '+i+':'+axis);
    }
  }
  approximately(bench.traverseFlat10k(),-5000,1e-7,'flat traversal');
  // Repeated deterministic resident hierarchy, under a fixed seed.
  const hierarchical=bench.traverseHier10k();
  approximately(hierarchical,-1264.0436653979123,0.01,'seeded hierarchy fixture');
  approximately(bench.traverseHier10k(),hierarchical,1e-7,'repeat hierarchy');
  const instances=bench.updateInstances10k(matrices,0);
  approximately(sumX(matrices),instances,1e-7,'instance readback');
  assert(matrices.every(Number.isFinite));
  const snapshot=matrices[0];
  const instanceNext=bench.updateInstances10k(matrices,1);
  approximately(sumX(matrices),instanceNext,1e-7,'instance updated readback');
  assert.notEqual(matrices[0],snapshot);
  const particles=bench.stepParticles100k(1/60);
  assert(Number.isFinite(particles)&&particles>0,'particle checksum');
  return {curveSum:sum(curve),cubicSum:sum(cubic),flat:-5000,hierarchical,instances,
    instanceNext,particleAfterOneStep:particles};
}
const workloads=[
  {id:'curve_1d_600',items:N,scope:'CSS curve inversion; packed Float64 input and borrowed output',call:()=>bench.sampleCurvesBatch(curves)[N-2]},
  {id:'cubic_bezier3d_600',items:N,scope:'3D cubic math; packed Float64 input and borrowed output',call:()=>bench.bezier3dBatch(beziers)[3*(N-2)]},
  {id:'scene_traversal_10k_flat',items:10000,scope:'persistent flat Scene::visit_world; checksum, not drawing',call:()=>bench.traverseFlat10k()},
  {id:'scene_traversal_10k_hier',items:10000,scope:'persistent seeded hierarchy Scene::visit_world; checksum, not drawing',call:()=>bench.traverseHier10k()},
  {id:'instance_updates_10k',items:10000,scope:'matrix generation and 160,000-float WASM→JS copy, not scene/GPU upload',
    call:i=>bench.updateInstances10k(matrices,(i%1000)/60)+matrices[0]},
  {id:'particle_step_100k',items:100000,scope:'resident SoA gravity/drag/ground-bounce kernel, not full ParticleSystem or GPU',call:()=>bench.stepParticles100k(1/60)},
];
function measure(workload,opts){
  const invoke=i=>{
    const n=workload.call(i);
    if(!Number.isFinite(n))throw new Error('nonfinite checksum: '+workload.id);
    return n;
  };
  for(let i=0;i<opts.warmup;i++)invoke(i);
  let iteration=opts.warmup;
  const trials=[];
  for(let trial=0;trial<opts.trials;trial++){
    let checksum=0,last=null;
    const started=process.hrtime.bigint();
    for(let i=0;i<opts.passes;i++){last=invoke(iteration++);checksum+=last;}
    const durationNs=Number(process.hrtime.bigint()-started);
    assert(durationNs>0&&Number.isFinite(checksum));
    trials.push({trial,passes:opts.passes,durationNs,nsPerPass:durationNs/opts.passes,
      checksum,lastChecksum:last});
  }
  const middle=median(trials.map(t=>t.nsPerPass));
  return {id:workload.id,itemsPerPass:workload.items,scope:workload.scope,trials,
    medianNsPerPass:middle,medianNsPerItem:middle/workload.items,
    minNsPerPass:Math.min(...trials.map(t=>t.nsPerPass)),
    maxNsPerPass:Math.max(...trials.map(t=>t.nsPerPass))};
}
const options=parseArgs(process.argv.slice(2));
const start=new Date().toISOString();
const preflight=verify();
const trackedStatus=git('status','--porcelain','--untracked-files=no');
const report={schema:'tria-wasm-current-kernels-v1',started:start,
  sourceRevision:git('rev-parse','HEAD'),trackedStatus,
  sha256:Object.fromEntries(HASHED.map(file=>[file,hash(file)])),
  wasmBytes:readFileSync(path.join(ROOT,wasmFile)).length,
  toolchain:{node:process.version,v8:process.versions.v8},
  host:{platform:os.platform(),release:os.release(),arch:os.arch(),cpu:os.cpus()[0]?.model,
    logicalCpus:os.cpus().length,availableParallelism:os.availableParallelism()},
  comparison:null,
  qualification:'Single engine only. No speedup claims. The shared host is uncontrolled; timings are not regression thresholds.',
  method:{passesPerTrial:options.passes,warmupPassesPerWorkload:options.warmup,trials:options.trials,
    notes:'One Node process; fixed passes; inputs preallocated; return checksums consumed; particle state advances continuously. Timing excludes initial WASM setup and preflight. No rendering or GPU work.'},
  preflight,workloads:workloads.map(w=>measure(w,options))};
const output=path.resolve(options.out);
mkdirSync(path.dirname(output),{recursive:true});
writeFileSync(output,JSON.stringify(report,null,2)+'\n');
for(const row of report.workloads)console.log(row.id, (row.medianNsPerPass/1e6).toFixed(4)+' ms/pass',row.trials.length+' trials');
console.log('Written',output);
