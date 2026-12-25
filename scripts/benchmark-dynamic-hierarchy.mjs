#!/usr/bin/env node
/** Separate actual dynamic parent hierarchy comparison, draft until accepted R44. */
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {execFileSync} from 'node:child_process';
import {copyFileSync,lstatSync,mkdirSync,mkdtempSync,readFileSync,readdirSync,rmSync,writeFileSync} from 'node:fs';
import {dirname,join,resolve} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL,fileURLToPath} from 'node:url';
import os from 'node:os';
import {chromium} from 'playwright';
import {WIDTH,HEIGHT,comparePictures} from '../packages/tria-web/examples/same-scene.mjs';
import {hierarchyWorkload,analyticHierarchy,inspectHierarchyPicture,oracleRgba} from '../packages/tria-web/examples/dynamic-hierarchy.mjs';
import {assertHierarchyState,assertHierarchyCounters,assertHierarchyDraws,assertFrameTiming,dynamicCycle} from '../packages/tria-web/examples/dynamic-hierarchy-state.mjs';
import {buildTriaHierarchy,updateTriaHierarchy,readTriaHierarchy,checkTriaFrame} from '../packages/tria-web/examples/dynamic-hierarchy-tria.mjs';
import {assertCapture,assertComparableDevices,assertStableDevice,assertSamePicture} from './same-scene-gate.mjs';
import {installDynamicHierarchyObservers} from './dynamic-hierarchy-observers.mjs';
import {loadOfficialRelease,identifyOfficialBody,verifyOfficialImport} from './same-scene-reference-release.mjs';
const require=createRequire(import.meta.url),{browserLaunchOptions}=require('./browser-launch.cjs');
const ROOT=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const ACCEPTED_BASE='a64fd6cbff30736834f962eb561f031b357f71bb';
const BASE_ACCEPTED=true; // exact R44 main accepted
const sha=b=>createHash('sha256').update(b).digest('hex');
const pkg='packages/tria-web',routes=['gpu','three'],examples=['dynamic-hierarchy.html','dynamic-hierarchy-page.mjs','dynamic-hierarchy.mjs','dynamic-hierarchy-state.mjs','dynamic-hierarchy-tria.mjs','same-scene.mjs'];
const config={sides:[16,32],cycle:[1,2,3,0],warmBlocks:2,measuredBlocks:2,routeOrder:[['gpu','three','three','gpu'],['three','gpu','gpu','three']]};
const git=(...args)=>execFileSync('git',args,{cwd:ROOT,encoding:'utf8'}).trim();
function regular(path){if(!lstatSync(path).isFile())throw Error('invalid regular input');return readFileSync(path);}
function bytesRow(b){return {bytes:b.length,sha256:sha(b)};}
function save(out,file,b){writeFileSync(join(out,file),b);return {file,...bytesRow(b)};}
function saveJSON(out,file,obj){return save(out,file,Buffer.from(JSON.stringify(obj)+'\n'));}
function args(list){
  const keys=['--candidate-sha','--three-release-archive','--out'],o={};
  for(let i=0;i<list.length;i+=2){if(!keys.includes(list[i])||!list[i+1]||list[i] in o)throw Error('invalid option');o[list[i]]=list[i+1];}
  if(keys.some(k=>!(k in o))||!(/^[0-9a-f]{40}$/).test(o['--candidate-sha']))throw Error('required exact candidate, pinned official archive and new out directory');
  return {candidate:o['--candidate-sha'],archive:resolve(o['--three-release-archive']),out:resolve(o['--out'])};
}
function clean(revision){if(git('rev-parse','HEAD')!==revision||git('status','--porcelain','--untracked-files=no')!=='')throw Error('candidate must be exact clean tracked revision');}
function snapshot(revision,temp){
  clean(revision);execFileSync(process.execPath,[join(ROOT,pkg,'check-wasm-binding.mjs')],{cwd:ROOT,stdio:'inherit'});
  const source=Object.fromEntries(git('ls-files',pkg+'/src',pkg+'/tsconfig.json',pkg+'/package.json',pkg+'/wasm',pkg+'/examples').split('\n').map(p=>[p,bytesRow(regular(join(ROOT,p)))]));
  const stage=join(temp,pkg),bodies=new Map();
  mkdirSync(join(stage,'wasm'),{recursive:true});mkdirSync(join(stage,'examples'));writeFileSync(join(stage,'package.json'),'{"type":"module"}\n');
  execFileSync(process.execPath,[require.resolve('typescript/bin/tsc'),'-p',join(ROOT,pkg,'tsconfig.json'),'--outDir',join(stage,'dist')],{cwd:ROOT,stdio:'inherit'});
  for(const name of readdirSync(join(ROOT,pkg,'wasm')).filter(n=>/\.(?:js|wasm)$/.test(n)))copyFileSync(join(ROOT,pkg,'wasm',name),join(stage,'wasm',name));
  for(const name of examples)copyFileSync(join(ROOT,pkg,'examples',name),join(stage,'examples',name));
  for(const [dir,filter] of [['examples',n=>examples.includes(n)],['wasm',n=>/\.(?:js|wasm)$/.test(n)],['dist',n=>n.endsWith('.js')]]){
    for(const name of readdirSync(join(stage,dir)).sort().filter(filter)){
      if(!/^[\w.-]+$/.test(name))throw Error('invalid browser input name');
      const p='/'+pkg+'/'+dir+'/'+name,b=regular(join(stage,dir,name));
      if(dir!=='dist'&&source[p.slice(1)]?.sha256!==sha(b))throw Error('source snapshot mismatch');
      bodies.set(p,b);
    }
  }
  const emitted=Object.fromEntries(readdirSync(join(stage,'dist')).sort().map(n=>['dist/'+n,bytesRow(regular(join(stage,'dist',n)))]));
  const binding=JSON.parse(regular(join(ROOT,pkg,'wasm/BUILD_BINDING.json')));
  return {stage,bodies,receipt:{revision,tree:git('rev-parse','HEAD^{tree}'),source,emitted,served:Object.fromEntries([...bodies].map(([p,b])=>[p,bytesRow(b)])),
    binding:{sha256:source[pkg+'/wasm/BUILD_BINDING.json'].sha256,inputCount:Object.keys(binding.inputs.files).length,outputCount:Object.keys(binding.outputs).length,outputs:binding.outputs}}};
}
async function host(snap,official){
  const server=createServer((req,res)=>{
    let body;
    try{
      if(req.method!=='GET')throw Error('unexpected request');
      if(req.url.startsWith('/reference-release/')){const x=identifyOfficialBody(official,req.url);body=x.body;official.served.push(x.actual);}
      else body=snap.bodies.get(req.url);
      if(!body)throw Error('unknown route');
      res.writeHead(200,{'Content-Type':req.url.endsWith('.wasm')?'application/wasm':req.url.endsWith('.html')?'text/html; charset=utf-8':'text/javascript; charset=utf-8','Cache-Control':'no-store'});
      res.end(body);
    }catch{res.writeHead(404);res.end('Not found');}
  });
  await new Promise((done,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',done);});return {server,url:'http://127.0.0.1:'+server.address().port};
}
async function cpuReferences(snap,spec,out,oracles,item){
  if(!snap.sdk){snap.sdk=await import(pathToFileURL(join(snap.stage,'dist/index.js')));snap.sdk.initTriaSync(regular(join(snap.stage,'wasm/tria_wasm_bg.wasm')));}
  const ctx=buildTriaHierarchy(new snap.sdk.TriaEngine(WIDTH,HEIGHT),spec,'cpu'),images={};item.cpu={};
  try{
    for(const phase of dynamicCycle()){
      const old=ctx.engine.telemetry().frame_count,count=updateTriaHierarchy(ctx,phase);
      const rgba=Buffer.from(ctx.engine.renderCpu()),state=readTriaHierarchy(ctx),telemetry=checkTriaFrame(ctx,old);
      const stem='cpu-'+spec.side+'-p'+phase,visual=inspectHierarchyPicture(spec,phase,rgba,oracles[phase]);
      images[phase]=rgba;
      item.cpu[phase]={count,frameBefore:old,telemetry,visual,state:saveJSON(out,stem+'.state.json',state),png:save(out,stem+'.png',Buffer.from(ctx.engine.exportPng())),
        rgba:save(out,stem+'.rgba',rgba),scene:save(out,stem+'.scene.json',Buffer.from(ctx.engine.exportSceneJson()))};
    }
  }finally{ctx.engine.dispose();}
  if(new Set(Object.values(item.cpu).map(r=>r.rgba.sha256)).size!==4)throw Error('CPU actual phase controls not distinct');
  return images;
}
async function executeFrame(page,route,phase,observe,cap,profile){
  const row=await page.evaluate(async({route,phase,observe,cap})=>{
    const raf=async()=>{let timer;try{await Promise.race([new Promise(requestAnimationFrame),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('actual presentation turnover timeout')),30000);})]);}finally{clearTimeout(timer);}};
    await raf();
    const canvas=document.getElementById(route),physicalBefore=[canvas.width,canvas.height],dprBefore=devicePixelRatio;
    const tokenBefore=dynamicBenchmark.frameToken(route);if(observe)sameSceneBeginSamples(route,true,false,cap);
    let stats,fenced,timing,updated,sampleEvidence;
    try{
      const start=performance.now();updated=dynamicBenchmark.update(route,phase);const updateEnd=performance.now();
      stats=dynamicBenchmark.render(route);const submitted=performance.now();fenced=await sameSceneFence(route);
      timing={updateMs:updateEnd-start,submitMs:submitted-updateEnd,nativeFenceWaitMs:fenced.completedAt-fenced.fenceStartedAt,
        submitToFenceMs:fenced.completedAt-updateEnd,updateToFenceMs:fenced.completedAt-start};
    }finally{if(observe)sampleEvidence=sameSceneEndSamples();}
    const tokenAfter=dynamicBenchmark.checkFrame(route,tokenBefore,stats).token,state=dynamicBenchmark.state(route);
    return {route,phase,updated,stats,tokenBefore,tokenAfter,state,timing,device:{...fenced.device,physicalBefore,dprBefore},...(observe?{sampleEvidence}:{})};
  },{route,phase,observe,cap});
  return {...row,device:{...row.device,profile}};
}
// This reads the just-fenced canvas. It NEVER invokes render or update.
async function captureCurrent(page,row,out,stem){
  await page.evaluate(async({route,token})=>{
    for(let i=0;i<2;i++){let timer;try{await Promise.race([new Promise(requestAnimationFrame),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('actual post-fence RAF timeout')),30000);})]);}finally{clearTimeout(timer);}}
    if(dynamicBenchmark.frameToken(route)!==token)throw Error('frame token changed while waiting for compositor');
  },{route:row.route,token:row.tokenAfter});
  const loc=page.locator('#'+row.route),box=await loc.boundingBox();
  if(!box||box.width!==WIDTH||box.height!==HEIGHT)throw Error('actual canvas CSS size changed before capture');
  const png=await loc.screenshot({scale:'css',timeout:30000}),pngRow=save(out,stem+'.png',png);
  const result=await page.evaluate(async({b64,route,token})=>{
    if(dynamicBenchmark.frameToken(route)!==token)throw Error('frame token changed during composited capture');
    const image=new Image();image.src='data:image/png;base64,'+b64;await image.decode();
    const canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;
    const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);const data=ctx.getImageData(0,0,canvas.width,canvas.height).data;
    let s='';for(let i=0;i<data.length;i+=8192)s+=String.fromCharCode(...data.subarray(i,i+8192));
    return {size:[image.width,image.height],rgba:btoa(s)};
  },{b64:png.toString('base64'),route:row.route,token:row.tokenAfter});
  const rgba=Buffer.from(result.rgba,'base64');
  if(result.size[0]!==WIDTH||result.size[1]!==HEIGHT)throw Error('wrong actual screenshot dimensions');
  return {rgba,pic:{screenshotPhysical:result.size,png:pngRow,rgba:save(out,stem+'.rgba',rgba)}};
}
const timingKeys=['updateMs','submitMs','nativeFenceWaitMs','submitToFenceMs','updateToFenceMs'];
function describe(values){
  const sorted=[...values].sort((a,b)=>a-b),median=a=>a.length%2?a[(a.length-1)/2]:(a[a.length/2-1]+a[a.length/2])/2,m=median(sorted);
  return {samples:sorted.length,medianMs:m,p95Ms:sorted[Math.ceil(.95*sorted.length)-1],minMs:sorted[0],maxMs:sorted.at(-1),madMs:median(sorted.map(v=>Math.abs(v-m)).sort((a,b)=>a-b))};
}
function summaries(rows){
  const by=Object.fromEntries(routes.map(route=>[route,Object.fromEntries(timingKeys.map(k=>[k,describe(rows.filter(r=>r.route===route).map(r=>r.timing[k]))]))]));
  return {...by,triaOverThreeUpdateToFence:by.gpu.updateToFenceMs.medianMs/by.three.updateToFenceMs.medianMs};
}
async function workload(browser,hosted,snap,official,spec,out,profile,item){
  const oracles=Object.fromEntries(dynamicCycle().map(p=>[p,analyticHierarchy(spec,p)]));
  item.analytic=Object.fromEntries(dynamicCycle().map(p=>[p,{idealRgbaSha256:sha(oracleRgba(oracles[p])),foreground:oracles[p].foreground,edgePixels:oracles[p].edgePixels}]));
  const cpu=await cpuReferences(snap,spec,out,oracles,item),page=await browser.newPage({viewport:{width:WIDTH,height:HEIGHT},deviceScaleFactor:1});
  const errors=[],external=[],responses=[],refResponses=[],start=official.served.length,expected={width:WIDTH,height:HEIGHT,samples:1,devicePixelRatio:1,profile};
  const noErrors=()=>{if(errors.length||external.length)throw Error('dynamic browser errors/external requests: '+JSON.stringify({errors,external}));};
  item.routes={gpu:{},three:{}};item.pre=[];item.warm=[];item.measured=[];item.post=[];
  const pre={},devices={},tokens={},records=[],warmTimings=[],preTimings=[],postTimings=[];
  const show=route=>page.evaluate(route=>dynamicBenchmark.show(route),route);
  try{
    page.on('pageerror',e=>errors.push(String(e)));
    page.on('response',response=>{
      const u=new URL(response.url());if(u.origin!==hosted.url){external.push(u.origin);return;}
      const list=u.pathname.startsWith('/reference-release/')?refResponses:responses;
      list.push(response.body().then(b=>({path:u.pathname,status:response.status(),...bytesRow(b)}),()=>({path:u.pathname,status:response.status()})));
    });
    await page.route('**/*',r=>{if(new URL(r.request().url()).origin===hosted.url)return r.continue();external.push(new URL(r.request().url()).origin);return r.abort();});
    await page.addInitScript(installDynamicHierarchyObservers);
    await page.goto(hosted.url+'/'+pkg+'/examples/dynamic-hierarchy.html');await page.waitForFunction(()=>!!globalThis.dynamicBenchmark);
    await show('gpu');item.routes.gpu.setup={...await page.evaluate(side=>dynamicBenchmark.prepareTria(side),spec.side),...await page.evaluate(()=>dynamicBenchmark.openTria())};
    await show('three');const imported=await page.evaluate(()=>dynamicBenchmark.importThree());
    const verifyOfficial=async()=>{noErrors();const served=official.served.slice(start),received=await Promise.all(refResponses);
      const verifiedModules=verifyOfficialImport(official.catalog,served,received,imported.revision);
      if(JSON.stringify(Object.keys(verifiedModules))!==JSON.stringify(['three.core.js','three.nodes.js','three.webgpu.js']))throw Error('unexpected official exact module inventory');
      return {revision:imported.revision,served,received,verifiedModules,external:external.slice()};};
    item.officialImport=await verifyOfficial();item.routes.three.setup={...imported,...await page.evaluate(()=>dynamicBenchmark.prepareThree())};
    const verifyRuntime=async()=>{noErrors();const rows=await Promise.all(responses);
      for(const r of rows){const pin=snap.receipt.served[r.path];if(r.status!==200||r.sha256!==pin?.sha256||r.bytes!==pin?.bytes)throw Error('dynamic actual runtime response mismatch');}
      for(const path of [...examples.map(x=>'examples/'+x),'dist/gpu.js','wasm/tria_wasm_gpu.js','wasm/tria_wasm_gpu_bg.wasm'])
        if(!rows.some(r=>r.path==='/'+pkg+'/'+path))throw Error('missing actual dynamic runtime response '+path);
      return rows;
    };
    item.runtimeImport=await verifyRuntime();
    async function frame(route,phase,stage,block=null,position=null){
      noErrors();const observe=stage==='pre'||stage==='post',capture=stage!=='warm';
      const row=await executeFrame(page,route,phase,observe,route==='gpu'?2:spec.groups.length+1,profile);
      assertFrameTiming(row.timing);assertHierarchyState(spec,phase,row.state);assertHierarchyCounters(spec,route,row.stats);
      if(row.updated!==spec.groups.length||row.tokenAfter!==row.tokenBefore+(route==='gpu'?1:2)||
        (tokens[route]!==undefined&&row.tokenBefore!==tokens[route]))throw Error('actual native frame/update continuity failed');
      tokens[route]=row.tokenAfter;
      if(route==='three'&&row.device.format!==item.routes.three.setup.canvasFormat)throw Error('actual configured reference canvas format changed');
      if(devices[route])assertStableDevice(devices[route],row.device,expected);else devices[route]=row.device;
      const stateBytes=Buffer.from(JSON.stringify(row.state)+'\n'),stateSha256=sha(stateBytes);
      const rec={route,phase,block,position,updated:row.updated,stats:row.stats,tokenBefore:row.tokenBefore,tokenAfter:row.tokenAfter,device:row.device,stateSha256};
      item[stage].push(rec); // keep diagnostics even if subsequent checks fail
      const key=route+'-'+phase;
      if(stage==='pre')rec.state=save(out,route+'-'+spec.side+'-p'+phase+'.state.json',stateBytes);
      else assertSamePicture(pre[key].stateSha256,stateSha256);
      if(capture){
        const stem=route+'-'+spec.side+'-'+stage+(block===null?'':'-b'+block+'s'+position)+'-p'+phase;
        const current=await captureCurrent(page,row,out,stem);Object.assign(rec,current.pic);
        rec.visual=inspectHierarchyPicture(spec,phase,current.rgba,oracles[phase]);rec.pairedCpu=comparePictures(cpu[phase],current.rgba);
        if(observe){
          rec.sampleEvidence=row.sampleEvidence;assertCapture({device:row.device,sampleEvidence:row.sampleEvidence,screenshotPhysical:rec.screenshotPhysical},expected);
          rec.nativeDrawAccounting=assertHierarchyDraws(spec,route,row.stats,row.sampleEvidence,row.device.deviceId);
        }
        if(stage==='pre')pre[key]={stateSha256,rgba:current.rgba,rgbaSha256:rec.rgba.sha256};
        else assertSamePicture(pre[key].rgbaSha256,rec.rgba.sha256);
      }
      const time={route,phase,block,position,timing:row.timing};
      if(stage==='measured')records.push(time);else if(stage==='warm')warmTimings.push(time);else if(stage==='pre')preTimings.push(time);else postTimings.push(time);
      noErrors();
    }
    async function cycle(route,stage,block=null,position=null){await show(route);for(const phase of dynamicCycle())await frame(route,phase,stage,block,position);}
    for(const route of routes)await cycle(route,'pre');
    assertComparableDevices(devices.gpu,devices.three,expected);
    for(const route of routes)if(new Set(dynamicCycle().map(p=>pre[route+'-'+p].rgbaSha256)).size!==4)throw Error('actual preflight phase images not distinct');
    item.prePair=dynamicCycle().map(phase=>({phase,...comparePictures(pre['gpu-'+phase].rgba,pre['three-'+phase].rgba)}));
    for(const stage of ['warm','measured']){
      if(stage==='measured'&&!await page.evaluate(()=>sameSceneDisablePipelineObservers()))throw Error('could not restore native pipeline hooks before steady measurement');
      for(let b=0;b<2;b++)for(let p=0;p<4;p++)await cycle(config.routeOrder[b][p],stage,b,p);
    }
    for(const route of routes)await cycle(route,'post');
    assertComparableDevices(devices.gpu,devices.three,expected);
    if(JSON.stringify(await verifyOfficial())!==JSON.stringify(item.officialImport)||JSON.stringify(await verifyRuntime())!==JSON.stringify(item.runtimeImport))throw Error('dynamic runtime response inventory changed');
    if(records.length!==32||warmTimings.length!==32||item.pre.length!==8||item.post.length!==8)throw Error('incomplete dynamic frame inventory');
    item.status='VERIFIED';return {preTimings,warmTimings,measuredTimings:records,postTimings,summary:{...summaries(records),
      blocks:[0,1].map(block=>({block,...summaries(records.filter(r=>r.block===block))}))}};
  }finally{try{await page.evaluate(()=>{try{globalThis.dynamicBenchmark?.release();}finally{globalThis.sameSceneRestoreObservers?.();}}).catch(()=>{});}finally{await page.close();}}
}
async function main(){
  if(!BASE_ACCEPTED)throw Error('dynamic draft: accepted exact R44 baseline required');
  const o=args(process.argv.slice(2));clean(o.candidate);
  if(process.env.TRIA_CHROMIUM_PROFILE!=='software-vulkan-headful'||process.env.TRIA_EXPECT_BACKEND!=='WebGPU')throw Error('explicit headed software Vulkan WebGPU required');
  if(require('typescript/package.json').version!=='6.0.2'||require('playwright/package.json').version!=='1.62.1')throw Error('pinned compiler/browser required');
  mkdirSync(o.out);const temp=mkdtempSync(join(tmpdir(),'tria-dynamic-'));let browser,server;
  const report={schema:1,experiment:'dynamic-hierarchy-r188',status:'RUNNING',acceptedBase:ACCEPTED_BASE,viewport:{width:WIDTH,height:HEIGHT,samples:1,devicePixelRatio:1},config,
    host:{os:os.platform(),release:os.release(),arch:os.arch(),cpu:os.cpus()[0]?.model,logicalCpus:os.cpus().length,node:process.version,controls:'shared software host; not CPU/power/load isolated'},
    tools:{typescript:'6.0.2',playwright:'1.62.1'},policy:'Equivalent authored moving parent hierarchy with natural different draw grouping. Actual update/submit/native queue fence and current-frame captures. Not GPU execution time, FPS, hardware or general ranking.',workloads:[]};
  try{
    const official=loadOfficialRelease(ROOT,o.archive);report.official=official.report;
    const snap=snapshot(o.candidate,temp);report.candidate=snap.receipt;
    const hosted=await host(snap,official);server=hosted.server;
    const paths=['scripts/benchmark-dynamic-hierarchy.mjs','scripts/dynamic-hierarchy-observers.mjs','scripts/same-scene-gate.mjs','scripts/same-scene-reference-release.mjs','scripts/three_release_renderer_input.py','scripts/browser-launch.cjs','scripts/dynamic_hierarchy_oracle.py','docs/evidence/r45-dynamic-hierarchy-plan/analytic-oracle.json'];
    report.harness=Object.fromEntries(paths.map(p=>[p,sha(regular(join(ROOT,p)))]));
    const launch=browserLaunchOptions('chromium',process.platform,process.env);if(launch.profile!=='software-vulkan-headful'||launch.mode!=='headful-x11'||launch.options.headless!==false)throw Error('actual headed profile required');
    browser=await chromium.launch(launch.options);
    const profile=report.browser={browserVersion:browser.version(),requestedProfile:launch.profile,mode:launch.mode,args:launch.options.args??[]},results=[];
    for(const side of config.sides){
      const fixture=hierarchyWorkload(side),item={side,instances:side**2,groups:fixture.groups.length,triangles:fixture.submittedTriangles,fixtureSha256:sha(JSON.stringify(fixture)),status:'CHECKING'};
      report.workloads.push(item);results.push(await workload(browser,hosted,snap,official,fixture,o.out,profile,item));
    }
    clean(o.candidate);
    for(const [p,row] of Object.entries(snap.receipt.source))if(sha(regular(join(ROOT,p)))!==row.sha256)throw Error('source bytes changed');
    for(const [p,row] of Object.entries(snap.receipt.emitted))if(sha(regular(join(snap.stage,p)))!==row.sha256)throw Error('emitted bytes changed');
    report.workloads.forEach((item,i)=>Object.assign(item,results[i]));report.official.status='VERIFIED';report.status='VERIFIED';
  }catch(error){report.status='NOT COMPARABLE';report.error=String(error.message);process.exitCode=1;}
  finally{try{await browser?.close();}finally{if(server)await new Promise(done=>server.close(done));rmSync(temp,{recursive:true,force:true});writeFileSync(join(o.out,'dynamic-hierarchy.json'),JSON.stringify(report,null,2)+'\n');console.log('Dynamic hierarchy '+report.status);}}
}
try{await main();}catch(error){console.error(error.message);process.exitCode=1;}
