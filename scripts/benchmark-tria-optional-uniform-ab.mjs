#!/usr/bin/env node
/** Separate optional-uniform A/B: accepted R47 main and exact optional-upload-only R48 candidate. */
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {execFileSync} from 'node:child_process';
import {copyFileSync,existsSync,lstatSync,mkdirSync,mkdtempSync,readFileSync,readdirSync,rmSync,writeFileSync} from 'node:fs';
import {dirname,join,resolve} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL,fileURLToPath} from 'node:url';
import os from 'node:os';
import {chromium} from 'playwright';
import {WIDTH,HEIGHT,workload,populate,inspectPicture,checkTelemetry} from '../packages/tria-web/examples/same-scene.mjs';
import {assertCapture,assertComparableDevices,assertStableDevice,checkPicture,assertSamePicture,runGatedWorkload,NotComparable} from './same-scene-gate.mjs';
import {installSameSceneObservers} from './same-scene-observers.mjs';
import {capture,sample} from './same-scene-browser.mjs';
import {balancedSlots,assertExactVariantPictures,assertSampleRow,pairedSummary} from './tria-ab-gate.mjs';
import {assertUnchangedStaticDraws,assertUnchangedStaticStable,assertUnchangedStaticPair,assertOptionalUniformSourceScope,installOptionalUniformTrace,assertOptionalUniformTrace,assertOptionalUniformStable,assertOptionalUniformPair} from './tria-optional-uniform-ab-gate.mjs';
const require=createRequire(import.meta.url),{browserLaunchOptions}=require('./browser-launch.cjs');
const ROOT=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const BASELINE='16ed53518b31250be406da5680cdd9f526a06573';
const BASELINE_TREE='9c1ba5f8693c975ee67ea269545d5cc5356db778';
const BASELINE_ACCEPTED=true; // exact accepted R47 main
const SCOPE_PATH='scripts/tria-optional-uniform-ab-scope.json';
const SCOPE_SHA='395170c7089a58233cf47aa0956f6b00bb6c19b68c855672edd8da065905333a';
const sha=b=>createHash('sha256').update(b).digest('hex');
const variants=['baseline','candidate'],fixtureFiles=['same-scene.html','same-scene.mjs','same-scene-page.mjs'];
const config=Object.freeze({sides:[16,32],warmBlocks:2,warmPasses:1,blocks:2,passes:3});
const pkg='packages/tria-web';
const git=(root,...args)=>execFileSync('git',args,{cwd:root,encoding:'utf8'}).trim();
function argumentsFrom(list){
  const keys=['--baseline-root','--candidate-root','--candidate-sha','--out'],o={};
  for(let i=0;i<list.length;i+=2){const key=list[i],value=list[i+1];if(!keys.includes(key)||!value||key in o)throw Error('invalid/duplicate A/B option '+key);o[key]=value;}
  if(keys.some(key=>!(key in o))||!(/^[0-9a-f]{40}$/).test(o['--candidate-sha'])||o['--candidate-sha']===BASELINE)
    throw Error('usage: node scripts/benchmark-tria-optional-uniform-ab.mjs --baseline-root PATH --candidate-root PATH --candidate-sha EXACT_SHA --out NEW_DIR');
  return {baseline:resolve(o['--baseline-root']),candidate:resolve(o['--candidate-root']),candidateSha:o['--candidate-sha'],out:resolve(o['--out'])};
}
function regular(path){if(!lstatSync(path).isFile())throw Error('non-regular input file '+path.split('/').at(-1));return readFileSync(path);}
function inventory(dir,prefix=''){
  return Object.fromEntries(readdirSync(dir).sort().map(name=>{
    const file=join(dir,name);return [prefix+name,{bytes:lstatSync(file).size,sha256:sha(regular(file))}];
  }));
}
function assertCheckout(root,revision){
  if(git(root,'rev-parse','HEAD')!==revision||git(root,'status','--porcelain','--untracked-files=no')!=='')
    throw Error('A/B checkout not the exact clean tracked revision');
}
function causalScope(o){
  assertCheckout(o.baseline,BASELINE);assertCheckout(o.candidate,o.candidateSha);
  if(git(o.baseline,'rev-parse','HEAD^{tree}')!==BASELINE_TREE||o.candidate!==ROOT)throw Error('exact baseline tree and candidate harness checkout required');
  const scopeRaw=regular(join(ROOT,SCOPE_PATH)),scope=JSON.parse(scopeRaw);
  if(sha(scopeRaw)!==SCOPE_SHA)throw Error('isolated optional-uniform source scope pin changed');
  const delta=execFileSync('git',['diff','--no-renames','--no-ext-diff','--no-textconv','--name-status',BASELINE,o.candidateSha,'--'],{cwd:o.candidate});
  const rows=delta.toString('utf8').trimEnd().split('\n');
  for(const row of rows){
    const [status,path]=row.split('\t');
    if(!path||!git(o.candidate,'ls-tree','HEAD','--',path).startsWith('100644 blob ')||
      (status==='M'&&!git(o.baseline,'ls-tree','HEAD','--',path).startsWith('100644 blob ')))throw Error('unexpected source scope mode/path');
  }
  const verified=assertOptionalUniformSourceScope(rows,scope,(variant,path)=>{
    const p=join(o[variant],path);return existsSync(p)?sha(regular(p)):null;
  });
  return {...verified,scopeSha256:SCOPE_SHA,deltaSha256:sha(delta),rows};
}
function snapshot(root,revision,stage){
  assertCheckout(root,revision);
  const sourceFiles=Object.fromEntries(git(root,'ls-files',pkg+'/src',pkg+'/tsconfig.json',pkg+'/package.json',pkg+'/wasm',pkg+'/examples').split('\n').map(path=>[path,{bytes:lstatSync(join(root,path)).size,sha256:sha(regular(join(root,path)))}]));
  execFileSync(process.execPath,[join(root,pkg,'check-wasm-binding.mjs')],{cwd:root,stdio:'inherit'});
  mkdirSync(join(stage,pkg,'wasm'),{recursive:true});mkdirSync(join(stage,pkg,'examples'));
  const tsc=require.resolve('typescript/bin/tsc');
  if(require('typescript/package.json').version!=='6.0.2'||require('playwright/package.json').version!=='1.62.1')throw Error('A/B requires pinned TypeScript6.0.2 and Playwright1.62.1');
  // Compile only immutable tracked inputs in identical relative private
  // package layouts. An outDir outside the source checkout would otherwise
  // embed different checkout names in every .js.map despite identical SDK.
  const compileInputs=Object.fromEntries(Object.entries(sourceFiles).filter(([path])=>
    path===pkg+'/package.json'||path===pkg+'/tsconfig.json'||path.startsWith(pkg+'/src/')||
    (path.startsWith(pkg+'/wasm/')&&path.endsWith('.d.ts'))));
  const verifyCompileInputs=()=>{
    for(const [path,expected] of Object.entries(compileInputs)){
      const body=regular(join(stage,path));
      if(body.length!==expected.bytes||sha(body)!==expected.sha256)throw Error('staged compiler input mismatch '+path);
    }
  };
  for(const [path,expected] of Object.entries(compileInputs)){
    const body=regular(join(root,path)),dst=join(stage,path);
    if(body.length!==expected.bytes||sha(body)!==expected.sha256)throw Error('tracked compiler input changed '+path);
    mkdirSync(dirname(dst),{recursive:true});
    writeFileSync(dst,body,{flag:'wx'});
  }
  verifyCompileInputs();
  execFileSync(process.execPath,[tsc,'-p',join(stage,pkg,'tsconfig.json')],{cwd:join(stage,pkg),stdio:'inherit'});
  verifyCompileInputs();
  const bodies=new Map();
  for(const [dir,filter] of [['wasm',name=>/\.(?:js|wasm)$/.test(name)],['examples',name=>fixtureFiles.includes(name)]]){
    for(const name of readdirSync(join(root,pkg,dir)).sort().filter(filter))
      copyFileSync(join(root,pkg,dir,name),join(stage,pkg,dir,name));
  }
  for(const [dir,filter] of [['examples',name=>fixtureFiles.includes(name)],['wasm',name=>/\.(?:js|wasm)$/.test(name)],['dist',name=>name.endsWith('.js')]]){
    for(const name of readdirSync(join(stage,pkg,dir)).sort().filter(filter)){
      if(!/^[\w.-]+$/.test(name))throw Error('unexpected browser input filename');
      const key='/'+pkg+'/'+dir+'/'+name,body=regular(join(stage,key));
      if(dir!=='dist'&&sha(body)!==sourceFiles[key.slice(1)]?.sha256)throw Error('copied browser input mismatch');
      bodies.set(key,body);
    }
  }
  const binding=JSON.parse(regular(join(root,pkg,'wasm','BUILD_BINDING.json')));
  assertCheckout(root,revision);
  return {root,stage,revision,sourceFiles,bodies,receipt:{revision,tree:git(root,'rev-parse','HEAD^{tree}'),
    binding:{sha256:sourceFiles[pkg+'/wasm/BUILD_BINDING.json'].sha256,inputCount:Object.keys(binding.inputs.files).length,outputCount:Object.keys(binding.outputs).length,outputs:binding.outputs},
    sourceFiles,compileInputs,emitted:inventory(join(stage,pkg,'dist'),'dist/'),
    served:Object.fromEntries([...bodies.entries()].map(([key,body])=>[key,{bytes:body.length,sha256:sha(body)}]))}};
}
async function host(snapshot){
  const server=createServer((req,res)=>{
    const entry='/'+pkg+'/examples/same-scene.html';
    const path=req.url===entry+'?benchmark=1'?entry:req.url;
    const body=req.method==='GET'&&snapshot.bodies.get(path);
    if(!body){res.writeHead(404);res.end('Not found');return;}
    res.writeHead(200,{'Content-Type':path.endsWith('.wasm')?'application/wasm':path.endsWith('.html')?'text/html; charset=utf-8':'text/javascript; charset=utf-8','Cache-Control':'no-store'});res.end(body);
  });
  await new Promise((done,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',done);});
  return {server,url:'http://127.0.0.1:'+server.address().port};
}
async function cpuReference(snap,fixture,out,variant){
  if(!snap.sdk){
    snap.sdk=await import(pathToFileURL(join(snap.stage,pkg,'dist/index.js')));
    snap.sdk.initTriaSync(regular(join(snap.stage,pkg,'wasm/tria_wasm_bg.wasm')));
  }
  const engine=populate(new snap.sdk.TriaEngine(WIDTH,HEIGHT),fixture);
  try{
    const rgba=Buffer.from(engine.renderCpu()),telemetry=engine.telemetry(),visual=inspectPicture(fixture,rgba);
    checkTelemetry(fixture,telemetry);
    const prefix=variant+'-cpu-'+fixture.side, png=Buffer.from(engine.exportPng()),scene=Buffer.from(engine.exportSceneJson());
    return {rgba,data:{visual,telemetry,rgba:save(out,prefix+'.rgba',rgba),png:save(out,prefix+'.png',png),scene:save(out,prefix+'.json',scene)}};
  }finally{engine.dispose();}
}
function save(out,file,body){writeFileSync(join(out,file),body);return {file,bytes:body.length,sha256:sha(body)};}
function noErrors(route){if(route.errors.length||route.external.length)throw Error('A/B browser error or external request: '+JSON.stringify({errors:route.errors,external:route.external}));}
async function verifyReceived(route){
  noErrors(route);
  const rows=await Promise.all(route.responses);
  const expected=route.snapshot.receipt.served;
  if(rows.some(row=>row.status!==200||row.sha256!==expected[row.path]?.sha256||row.bytes!==expected[row.path]?.bytes))
    throw Error('browser response did not match exact immutable served bytes');
  for(const suffix of ['examples/same-scene.html','examples/same-scene-page.mjs','examples/same-scene.mjs','dist/gpu.js','wasm/tria_wasm_gpu.js','wasm/tria_wasm_gpu_bg.wasm'])
    if(!rows.some(row=>row.path==='/'+pkg+'/'+suffix))throw Error('missing actual browser runtime response '+suffix);
  return rows;
}
async function focus(route){
  await route.page.bringToFront();
  await route.page.waitForFunction(()=>!document.hidden,null,{timeout:10000});
  noErrors(route);
}
function stable(before,row,expected,n,passes){
  assertSampleRow(row,passes);for(const device of row.devices)assertStableDevice(before,device,expected);
  if(!Array.isArray(row.frameStats)||row.frameStats.length!==passes||[row.stats,...row.frameStats].some(stats=>stats.instances!==n||stats.triangles!==12*n||stats.drawCalls!==1||stats.shadowDrawCalls!==0||stats.residentMeshes!==1||stats.residentTextures!==0))
    throw new NotComparable('timed_stats','Measured scene telemetry changed',row.frameStats);
}
async function browserWorkload(browser,snapshots,reportItem,fixture,out,profile){
  const expected={width:WIDTH,height:HEIGHT,samples:1,devicePixelRatio:1,profile},routes={};
  const cpu={};
  try{
    for(const variant of variants){
      cpu[variant]=await cpuReference(snapshots[variant],fixture,out,variant);
      reportItem[variant]={cpu:cpu[variant].data};
    }
    assertExactVariantPictures(Object.fromEntries(variants.map(v=>[v,cpu[v].data.rgba.sha256])));
    assertExactVariantPictures(Object.fromEntries(variants.map(v=>[v,cpu[v].data.scene.sha256])));
    for(const variant of variants){
      const snapshot=snapshots[variant],page=await browser.newPage({viewport:{width:WIDTH,height:HEIGHT},deviceScaleFactor:1});
      const route=routes[variant]={snapshot,page,errors:[],external:[],responses:[]};
      page.on('pageerror',e=>route.errors.push(String(e)));
      page.on('response',response=>{
        const url=new URL(response.url());if(url.origin!==snapshot.url){route.external.push(url.origin);return;}
        route.responses.push(response.body().then(body=>({path:url.pathname,status:response.status(),bytes:body.length,sha256:sha(body)}),()=>({path:url.pathname,status:response.status()})));
      });
      await page.route('**/*',r=>{if(new URL(r.request().url()).origin===snapshot.url)return r.continue();route.external.push(new URL(r.request().url()).origin);return r.abort();});
      await page.addInitScript(installSameSceneObservers);
      await page.goto(snapshot.url+'/'+pkg+'/examples/same-scene.html?benchmark=1');
      await page.waitForFunction(()=>!!globalThis.sameSceneBenchmark);
      await focus(route);
      const prepared=await page.evaluate(side=>sameSceneBenchmark.prepareTria(side),fixture.side);
      await page.evaluate(()=>sameSceneBenchmark.show('gpu'));
      const opened=await page.evaluate(()=>sameSceneBenchmark.openTria());
      reportItem[variant].setup={...prepared,...opened}; // separate cold setup, not steady timing
      const cold=await sample(page,'gpu',1,profile,true);
      assertSampleRow(cold,1);route.cold=cold;
      reportItem[variant].received=await verifyReceived(route);
    }
    async function captures(phase,before){
      const rows={};
      for(const variant of variants){
        const route=routes[variant];await focus(route);
        const stem=variant+'-gpu-'+fixture.side+'-'+phase;
        // Scope native queue instrumentation to this uncoupled untimed capture.
        // The actual configured canvas/queue is required; no extra draw or fence.
        if(!await route.page.evaluate(installOptionalUniformTrace))throw Error('native optional uniform observer unavailable');
        let pic,optionalUniformTrace;
        try{pic=await capture(route.page,'gpu',join(out,stem+'.png'),profile,true,'target-format');}
        finally{optionalUniformTrace=await route.page.evaluate(()=>r48EndOptionalUniformTrace());}
        const evidence={device:pic.device,sampleEvidence:pic.sampleEvidence,stats:pic.stats,screenshotPhysical:pic.screenshotPhysical,optionalUniformTrace,
          png:pic.png?{file:stem+'.png',bytes:pic.png.length,sha256:sha(pic.png)}:null,
          rgba:pic.rgba?save(out,stem+'.rgba',pic.rgba):null};
        reportItem[variant][phase]=evidence;rows[variant]={pic,evidence};
      }
      for(const variant of variants){
        const {pic,evidence}=rows[variant];
        assertCapture(pic,expected);
        evidence.nativeDrawAccounting=assertUnchangedStaticDraws(variant,fixture.instances.length,pic.stats,pic.sampleEvidence,pic.device);
        evidence.optionalUniformAccounting=assertOptionalUniformTrace(variant,evidence.optionalUniformTrace);
        Object.assign(evidence,checkPicture(fixture,cpu[variant].rgba,pic.rgba));
        if(before){assertStableDevice(before[variant].pic.device,pic.device,expected);assertUnchangedStaticStable(before[variant].evidence.nativeDrawAccounting,evidence.nativeDrawAccounting);assertOptionalUniformStable(before[variant].evidence.optionalUniformAccounting,evidence.optionalUniformAccounting);assertSamePicture(before[variant].evidence.rgba.sha256,evidence.rgba.sha256);}
        else stable(pic.device,routes[variant].cold,expected,fixture.instances.length,1);
        const received=await verifyReceived(routes[variant]);
        if(JSON.stringify(received)!==JSON.stringify(reportItem[variant].received))throw Error('runtime response inventory changed after setup');
      }
      assertComparableDevices(rows.baseline.pic.device,rows.candidate.pic.device,expected);
      assertUnchangedStaticPair(rows.baseline.evidence.nativeDrawAccounting,rows.candidate.evidence.nativeDrawAccounting);
      assertOptionalUniformPair(rows.baseline.evidence.optionalUniformAccounting,rows.candidate.evidence.optionalUniformAccounting);
      if(JSON.stringify(rows.baseline.pic.device.features)!==JSON.stringify(rows.candidate.pic.device.features))
        throw new NotComparable('feature_mismatch','A/B configured-device feature sets differ');
      assertExactVariantPictures(Object.fromEntries(variants.map(v=>[v,rows[v].evidence.rgba.sha256])));
      return rows;
    }
    const result=await runGatedWorkload({
      preflight:()=>captures('pre'),
      measure:async before=>{
        const slots=async (blocks,passes)=>{
          const result=[];
          for(const slot of balancedSlots(blocks)){
            const route=routes[slot.variant];await focus(route);
            const row=await sample(route.page,'gpu',passes,profile,true);
            stable(before[slot.variant].pic.device,row,expected,fixture.instances.length,passes);
            noErrors(route);result.push({...slot,row});
          }
          return result;
        };
        for(const variant of variants)if(!await routes[variant].page.evaluate(()=>typeof globalThis.r48EndOptionalUniformTrace==='undefined'))throw new NotComparable('observer_restore','Native queue observer still active before warmup');
        const warm=await slots(config.warmBlocks,config.warmPasses);
        for(const variant of variants)if(!await routes[variant].page.evaluate(()=>sameSceneDisablePipelineObservers()))throw new NotComparable('observer_restore','Could not restore native pipeline creation before measurement');
        for(const variant of variants)if(!await routes[variant].page.evaluate(()=>typeof globalThis.r48EndOptionalUniformTrace==='undefined'))throw new NotComparable('observer_restore','Native queue observer still active before measurement');
        const measured=await slots(config.blocks,config.passes);
        return {warm,measured};
      },
      postflight:before=>captures('post',before),
    });
    if(result.status!=='VERIFIED'){reportItem.status=result.status;reportItem.rejection={code:result.code,reason:result.reason};throw new NotComparable(result.code,result.reason);}
    reportItem.status='VERIFIED';
    return {first:Object.fromEntries(variants.map(v=>[v,routes[v].cold])),...result.timing,summary:pairedSummary(result.timing.measured,config.passes)};
  }finally{
    for(const route of Object.values(routes)){
      try{await route.page.evaluate(()=>{try{sameSceneBenchmark?.release();}finally{globalThis.sameSceneRestoreObservers?.();}}).catch(()=>{});}
      finally{await route.page.close();}
    }
  }
}
async function main(){
  if(!BASELINE_ACCEPTED)throw Error('optional-uniform A/B draft: accepted exact R47 baseline pin required');
  const o=argumentsFrom(process.argv.slice(2));
  if(o.baseline===o.candidate)throw Error('A/B requires separate checkout roots');
  if(process.env.TRIA_CHROMIUM_PROFILE!=='software-vulkan-headful'||process.env.TRIA_EXPECT_BACKEND!=='WebGPU')throw Error('A/B requires explicit headed software Vulkan WebGPU profile');
  mkdirSync(o.out);const temp=mkdtempSync(join(tmpdir(),'tria-optional-uniform-ab-')),snapshots={};let browser;
  const report={schema:1,experiment:'optional-uniform-r48',status:'RUNNING',viewport:{width:WIDTH,height:HEIGHT,samples:1,devicePixelRatio:1},config,
    host:{os:os.platform(),release:os.release(),arch:os.arch(),cpu:os.cpus()[0]?.model,logicalCpus:os.cpus().length,node:process.version,controls:'shared software host; no CPU pinning/frequency or exclusive load guarantees'},
    tools:{typescript:require('typescript/package.json').version,playwright:require('playwright/package.json').version},
    policy:'Exact fixed authored cubes; isolated five optional queue upload gates. Both actual static scene VS/FS, plain post entry, targets, draws and all other native upload metadata/essential payloads must match. Actual configured queue sees baseline five/480B versus candidate zero, untimed only. Current-run exact CPU/scene/GPU images and equal size/sample/adapter/features/format. ABBA then BAAB; native fence completion excludes RAF/focus/compositor and observers. Not GPU execution time, FPS or a general performance claim.',variants:{},workloads:[]};
  try{
    report.sourceScope=causalScope(o);
    for(const variant of variants){
      const snap=snapshots[variant]=snapshot(o[variant],variant==='baseline'?BASELINE:o.candidateSha,join(temp,variant));
      report.variants[variant]=snap.receipt;Object.assign(snap,await host(snap));
    }
    if(snapshots.baseline.receipt.binding.inputCount!==215||snapshots.candidate.receipt.binding.inputCount!==216||
       snapshots.baseline.receipt.binding.outputCount!==11||snapshots.candidate.receipt.binding.outputCount!==11||
       JSON.stringify(snapshots.baseline.receipt.emitted)!==JSON.stringify(snapshots.candidate.receipt.emitted))
      throw Error('Expected one added native test source input, same 11 bound output paths and exact unchanged SDK emission');
    for(const file of fixtureFiles){
      const path=pkg+'/examples/'+file,a=snapshots.baseline.sourceFiles[path].sha256,b=snapshots.candidate.sourceFiles[path].sha256;
      if(a!==b||b!==sha(regular(join(ROOT,path))))throw Error('A/B authored fixture files must remain identical');
    }
    const paths=['scripts/benchmark-tria-optional-uniform-ab.mjs','scripts/tria-optional-uniform-ab-gate.mjs',SCOPE_PATH,'scripts/tria-ab-gate.mjs','scripts/same-scene-browser.mjs','scripts/same-scene-gate.mjs','scripts/same-scene-observers.mjs','scripts/browser-launch.cjs'];
    report.harness=Object.fromEntries(paths.map(path=>[path,sha(regular(join(ROOT,path)))]));
    const launch=browserLaunchOptions('chromium',process.platform,process.env);
    if(launch.profile!=='software-vulkan-headful'||launch.mode!=='headful-x11'||launch.options.headless!==false)throw Error('requested exact headed profile not selected');
    browser=await chromium.launch(launch.options);
    const profile=report.browser={browserVersion:browser.version(),requestedProfile:launch.profile,mode:launch.mode,args:launch.options.args??[]};
    const results=[];
    for(const side of config.sides){
      const fixture=workload(side),item={side,instances:fixture.instances.length,triangles:fixture.submittedTriangles,fixtureSha256:sha(JSON.stringify(fixture)),status:'CHECKING'};
      report.workloads.push(item);
      results.push(await browserWorkload(browser,snapshots,item,fixture,o.out,profile));
    }
    for(const variant of variants){
      const snap=snapshots[variant];assertCheckout(snap.root,snap.revision);
      for(const [path,expected] of Object.entries(snap.sourceFiles))if(sha(regular(join(snap.root,path)))!==expected.sha256)throw Error('source bytes changed after A/B');
      for(const [path,expected] of Object.entries(snap.receipt.compileInputs)){
        const body=regular(join(snap.stage,path));
        if(body.length!==expected.bytes||sha(body)!==expected.sha256)throw Error('staged compiler input changed after A/B');
      }
      for(const [path,expected] of Object.entries(snap.receipt.emitted))if(sha(regular(join(snap.stage,pkg,path)))!==expected.sha256)throw Error('emitted bytes changed after A/B');
    }
    // Publish no raw steady timing if either requested workload failed.
    report.workloads.forEach((item,i)=>Object.assign(item,results[i]));report.status='VERIFIED';
  }catch(error){
    report.status=error instanceof NotComparable?'NOT COMPARABLE':'FAILED';report.error=String(error.message);process.exitCode=1;
  }finally{
    try{await browser?.close();}finally{
      for(const snap of Object.values(snapshots))if(snap.server)await new Promise(done=>snap.server.close(done));
      rmSync(temp,{recursive:true,force:true});
      writeFileSync(join(o.out,'tria-optional-uniform-ab.json'),JSON.stringify(report,null,2)+'\n');console.log('Optional-uniform A/B '+report.status);
    }
  }
}
try{await main();}catch(error){console.error(error.message);process.exitCode=1;}
