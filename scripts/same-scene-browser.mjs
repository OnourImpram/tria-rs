import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {mkdtempSync,readFileSync,rmSync,statSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {chromium} from 'playwright';
import {WIDTH,HEIGHT,workload,inspectPicture,inspectOfficialReferenceDraws} from '../packages/tria-web/examples/same-scene.mjs';
import {NotComparable,assertCapture,assertComparableDevices,assertStableDevice,checkPicture,assertSamePicture,runGatedWorkload,
  nvidiaHardwareLaunchOptions,parseNvidiaSmiInventory,isNvidiaHardwareProfile} from './same-scene-gate.mjs';
import {installSameSceneObservers} from './same-scene-observers.mjs';
import {identifyOfficialBody,verifyOfficialImport} from './same-scene-reference-release.mjs';
const require=createRequire(import.meta.url),{browserLaunchOptions}=require('./browser-launch.cjs');
function extractReference(path,dir,pin){
 // Read one open descriptor, verify it before extraction (no TOCTOU), and
 // extract only flat build JS modules, no arbitrary paths or symlinks.
 execFileSync('python3',['-c',String.raw`
import hashlib,pathlib,re,sys,zipfile
path,out,pin=sys.argv[1:]; seen=set();total=0
with open(path,'rb') as f:
 h=hashlib.sha256()
 for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 if h.hexdigest()!=pin:raise ValueError('reference hash changed')
 f.seek(0)
 with zipfile.ZipFile(f) as z:
  for entry in z.infolist():
   match=re.fullmatch(r'(?:[^/]+/)?build/([\w.-]+\.js)',entry.filename)
   if not match:continue
   name=match.group(1);total+=entry.file_size
   if name in seen or total>128*1024*1024:raise ValueError('ambiguous/oversized reference build')
   seen.add(name);pathlib.Path(out,name).write_bytes(z.read(entry))
if 'three.webgpu.js' not in seen:raise ValueError('Pinned archive has no built WebGPU module; comparator NOT RUN')
`,path,dir,pin]);
}
async function serve(root,reference,officialReference){const server=createServer((req,res)=>{let officialPath;
 try{const path=new URL(req.url,'http://localhost').pathname;let local;
 if(officialReference&&path.startsWith('/reference-release/')){
   officialPath=path;
   if(req.url!==path||req.method!=='GET')throw Error('unexpected official renderer request');
   const {body,actual}=identifyOfficialBody(officialReference,path);
   res.writeHead(200,{'Content-Type':'text/javascript; charset=utf-8','Cache-Control':'no-store'});
   officialReference.served.push(actual);res.end(body);return;
 }if(/^\/packages\/tria-web\/examples\/same-scene(?:-page)?\.(?:html|mjs)$/.test(path)||/^\/packages\/tria-web\/dist\/[\w.-]+\.js$/.test(path)||/^\/packages\/tria-web\/wasm\/[\w.-]+\.(?:js|wasm)$/.test(path))local=join(root,path);else if(reference&&/^\/reference\/[\w.-]+\.js$/.test(path))local=join(reference,path.slice(11));if(!local||!statSync(local).isFile())throw Error('route unavailable');res.writeHead(200,{'Content-Type':local.endsWith('.wasm')?'application/wasm':local.endsWith('.html')?'text/html; charset=utf-8':'text/javascript; charset=utf-8','Cache-Control':'no-store'});res.end(readFileSync(local));}catch{if(officialPath)officialReference.served.push({path:officialPath,status:404});res.writeHead(404);res.end('Not found');}});await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});return {server,url:`http://127.0.0.1:${server.address().port}`};}
// RAF turnover is not in the timed interval. Queue completion timestamp is
// taken immediately after the native promise, before metadata/diagnostic reads.
export async function sample(page,route,passes,profile,collectStats=false){
  const state=await page.evaluate(async({route,passes,collectStats})=>{
    const render=route==='gpu'?sameSceneBenchmark.renderTria:sameSceneBenchmark.renderThree;
    const submission=[],fenceWait=[],completion=[],devices=[],referenceDeltas=[],frameStats=[];let stats;
    for(let i=0;i<passes;i++){
      let timer;try{
        await Promise.race([new Promise(requestAnimationFrame),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('presentation turnover timed out')),30000);})]);
      }finally{clearTimeout(timer);}
      const canvas=document.getElementById(route),physicalBefore=[canvas.width,canvas.height],dprBefore=devicePixelRatio;
      const start=performance.now();stats=render();const submitted=performance.now();
      const fenced=await sameSceneFence(route);
      submission.push(submitted-start);
      fenceWait.push(fenced.completedAt-fenced.fenceStartedAt);
      completion.push(fenced.completedAt-start);
      devices.push({...fenced.device,physicalBefore,dprBefore});
      if(stats.referenceCounters)referenceDeltas.push(stats.referenceCounters.delta);
      if(collectStats)frameStats.push(stats);
    }
    return {submission,fenceWait,completion,stats,devices,referenceDeltas,...(collectStats?{frameStats}:{})};
  },{route,passes,collectStats});
  return {...state,devices:state.devices.map(device=>({...device,profile}))};
}
// Actual fresh, fenced, composited image. Untimed; pipeline-use hook is removed
// in finally, even if rendering/fencing fails. No alternate GPU readback oracle.
export async function capture(page,route,outPath,profile,officialDraws=false,observeEntries=false){
  const state=await page.evaluate(async ({route,officialDraws,observeEntries})=>{
    const render=route==='gpu'?sameSceneBenchmark.renderTria:sameSceneBenchmark.renderThree;
    const turnover=async()=>{let timer;try{
      await Promise.race([new Promise(requestAnimationFrame),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('presentation turnover timed out')),30000);})]);
    }finally{clearTimeout(timer);}};
    sameSceneBeginSamples(route,officialDraws,observeEntries);
    let fenced,stats,sampleEvidence;
    try{
      await turnover();stats=render();fenced=await sameSceneFence(route);
      await turnover();await turnover();
    }finally{sampleEvidence=sameSceneEndSamples();}
    return {stats,device:fenced.device,sampleEvidence};
  },{route,officialDraws,observeEntries});
  const canvas=page.locator('#'+route),box=await canvas.boundingBox();
  if(!box||box.width!==WIDTH||box.height!==HEIGHT)return {png:null,rgba:null,screenshotPhysical:null,stats:state.stats,
    sampleEvidence:state.sampleEvidence,device:{...state.device,profile},screenshotNotCaptured:'canvas CSS bounding box is not the fixed viewport'};
  const png=await canvas.screenshot({path:outPath,scale:'css',timeout:30000});
  const decoded=await page.evaluate(async base64=>{
    const image=new Image();image.src='data:image/png;base64,'+base64;await image.decode();
    const c=document.createElement('canvas');c.width=image.width;c.height=image.height;
    const ctx=c.getContext('2d');ctx.drawImage(image,0,0);const p=ctx.getImageData(0,0,c.width,c.height).data;
    let s='';for(let i=0;i<p.length;i+=8192)s+=String.fromCharCode(...p.subarray(i,i+8192));
    return {rgba:btoa(s),size:[image.width,image.height]};
  },png.toString('base64'));
  return {png,rgba:Buffer.from(decoded.rgba,'base64'),screenshotPhysical:decoded.size,stats:state.stats,
    sampleEvidence:state.sampleEvidence,device:{...state.device,profile}};
}
function verifyDevices(before,row,expected){
  for(const device of row.devices)assertStableDevice(before,device,expected);
}
function rejected(error){return {code:error.code,reason:error.message,diagnostic:error.diagnostic};}
function privateFirst(row){
  return {submitMs:row.submission[0],nativeFenceWaitMs:row.fenceWait[0],submitToFenceCompletionMs:row.completion[0],
    note:'Cold diagnostic; includes possible lazy pipeline creation with setup observer. Not a steady-state comparison.'};
}
export async function runBrowser({root,out,options,config,report,summarize,sha,notRun,officialReference=null}){
  let reference,server,browser,nonComparable=0;
  try{
    if(!officialReference&&report.comparator.status==='verified-input'){
      reference=mkdtempSync(join(tmpdir(),'tria-reference-'));
      try{extractReference(options.threeArchive,reference,report.comparator.sha256);}
      catch(error){report.comparator={...report.comparator,...notRun(error.stderr?.toString().trim()||error.message)};throw error;}
    }
    const hosted=await serve(root,reference,officialReference);server=hosted.server;
    const launch=nvidiaHardwareLaunchOptions('chromium',process.platform,process.env)||
      browserLaunchOptions('chromium',process.platform,process.env);
    const hardwareMode=isNvidiaHardwareProfile(launch.profile);
    if(hardwareMode&&!officialReference)throw Error('NVIDIA hardware comparison requires the verified official release');
    const inventory=()=>{
      const raw=execFileSync('nvidia-smi.exe',
        ['--query-gpu=name,pci.device_id,driver_version','--format=csv,noheader,nounits'],
        {encoding:'utf8',timeout:10000,maxBuffer:4096,windowsHide:true});
      return {raw,identity:parseNvidiaSmiInventory(raw)};
    };
    const initialInventory=hardwareMode?inventory():null,hardware=initialInventory?.identity??null;
    browser=await chromium.launch(launch.options);
    const profile={browserVersion:browser.version(),requestedProfile:launch.profile,mode:launch.mode,args:launch.options.args??[],
      ...(hardware?{hardware}:{})};
    report.browser={version:profile.browserVersion,requestedProfile:profile.requestedProfile,mode:profile.mode,args:profile.args,
      ...(hardware?{hardware,hardwareInventory:initialInventory}:{}),
      environment:hardware?'Acceptance requires one local NVIDIA-SMI device model and PCI ID matching both actual configured GPUAdapterInfo records; no serial or GPU execution-time claim.':
        'Actual configured-device adapter metadata per route; matching surfaced identities do not prove physical hardware identity.'};
    const expected={width:WIDTH,height:HEIGHT,samples:1,devicePixelRatio:1,profile};
    for(const item of report.workloads){
      const page=await browser.newPage({viewport:{width:WIDTH,height:HEIGHT},deviceScaleFactor:1}),errors=[];
      page.on('pageerror',e=>{if(errors.length<16)errors.push(String(e));});
      let active='webgpu',released=false;
      const servedStart=officialReference?.served.length??0,referenceResponses=[],external=[];
      if(officialReference)page.on('response',response=>{
        const url=new URL(response.url());
        if(url.origin!==hosted.url||!url.pathname.startsWith('/reference-release/'))return;
        referenceResponses.push(response.body().then(body=>({path:url.pathname,status:response.status(),bytes:body.length,sha256:sha(body)}),()=>({path:url.pathname,status:response.status()})));
      });
      const verifyOfficial=async revision=>{
        const served=officialReference.served.slice(servedStart),responses=await Promise.all(referenceResponses);
        item.officialReferenceImport={revision,served,responses,external:external.slice()};
        if(external.length||errors.length)throw Error('Official reference requested external content or page errors: '+JSON.stringify({external,errors}));
        item.officialReferenceImport.verifiedModules=verifyOfficialImport(officialReference.catalog,served,responses,revision);
        return served.length;
      };
      const paths=[];
      const show=route=>page.evaluate(route=>sameSceneBenchmark.show(route),route);
      const clean=()=>page.evaluate(()=>{
        try{globalThis.sameSceneBenchmark?.release();}
        finally{globalThis.sameSceneRestoreObservers?.();}
      });
      try{
        await page.addInitScript(installSameSceneObservers);
        await page.route('**/*',route=>{const url=route.request().url();if(url.startsWith(hosted.url+'/'))return route.continue();if(officialReference)external.push(url);return route.abort();});
        await page.goto(hosted.url+'/packages/tria-web/examples/same-scene.html?benchmark=1');
        await page.waitForFunction(()=>!!globalThis.sameSceneBenchmark);
        const prepare=await page.evaluate(side=>sameSceneBenchmark.prepareTria(side),item.side);
        await show('gpu');const open=await page.evaluate(()=>sameSceneBenchmark.openTria());
        const cpu=readFileSync(join(out,item.cpu.rgba.file)),fixture=workload(item.side);
        if(sha(cpu)!==item.cpu.rgba.sha256)throw Error('CPU evidence hash changed');
        inspectPicture(fixture,cpu);
        paths.push({key:'webgpu',route:'gpu',init:{...prepare,...open}});
        let officialRevision,officialRequestCount;
        if(reference||officialReference){
          active='three';await show('three');
          let init;
          if(officialReference){
            const imported=await page.evaluate(()=>sameSceneBenchmark.importThree('official-release-r188'));
            officialRevision=imported.revision;
            await verifyOfficial(officialRevision); // before reference scene or renderer setup
            const prepared=await page.evaluate(side=>sameSceneBenchmark.prepareThree(side,'official-release-r188'),item.side);
            init={...prepared,...imported};
            officialRequestCount=await verifyOfficial(officialRevision);
          }else init=await page.evaluate(side=>sameSceneBenchmark.prepareThree(side),item.side);
          paths.push({key:'three',route:'three',init});
        }
        // Separate cold first render diagnostic, retained privately until strict
        // pre- and post-checks pass. No steady samples before all prechecks.
        for(const path of paths){
          active=path.key;await show(path.route);path.first=await sample(page,path.route,1,profile);
        }
        function rejectChecks(failures){
          if(failures.length)throw new NotComparable(failures[0].code,failures[0].reason,{violations:failures});
        }
        async function captureRoutes(phase,before){
          const captured={};
          for(const path of paths){
            active=path.key;await show(path.route);
            const stem=path.key+'-'+item.side+(phase==='pre'?'-pre':'');
            const pngPath=stem+'.png',rgbaPath=stem+'.rgba';
            const pic=await capture(page,path.route,join(out,pngPath),profile,!!officialReference&&path.key==='three');
            if(pic.rgba)writeFileSync(join(out,rgbaPath),pic.rgba);
            const evidence={actualDevice:pic.device,sampleEvidence:pic.sampleEvidence,screenshotPhysical:pic.screenshotPhysical,
              stats:pic.stats,png:pic.png?{file:pngPath,sha256:sha(pic.png)}:null,rgba:pic.rgba?{file:rgbaPath,sha256:sha(pic.rgba)}:null,
              ...(pic.screenshotNotCaptured?{screenshotNotCaptured:pic.screenshotNotCaptured}:{})};
            item[path.key]={...item[path.key],status:'CHECKING',[phase+'check']:evidence};
            captured[path.key]={...pic,evidence};
          }
          const failures=[];
          // Collect strict visual and device failures without losing the other
          // route's actual screenshot/metadata. Do not time a failed pair.
          for(const path of paths){
            const pic=captured[path.key];
            const checks=[
              ()=>assertCapture(pic,expected),
              ()=>{if(officialReference&&path.key==='three')try{pic.evidence.referenceDrawAccounting=inspectOfficialReferenceDraws(fixture,pic.stats,pic.sampleEvidence,pic.device.deviceId);}
                catch(error){throw new NotComparable('reference_draw_accounting',error.message);}},
              ()=>{if(pic.rgba)Object.assign(pic.evidence,checkPicture(fixture,cpu,pic.rgba,path.key==='three'?captured.webgpu.rgba:null));},
              ()=>phase==='post'?assertStableDevice(before[path.key].device,pic.device,expected):verifyDevices(pic.device,path.first,expected),
              ()=>{if(phase==='post')assertSamePicture(before[path.key].evidence.rgba?.sha256,pic.evidence.rgba?.sha256);},
            ];
            for(const check of checks)try{check();}catch(e){
              if(!(e instanceof NotComparable))throw e;
              const failure={route:path.key,...rejected(e)};failures.push(failure);
              (pic.evidence.failures??=[]).push(failure);
            }
          }
          if(hardware){
            // Untimed pre/post checks only: a changed/ambiguous OS inventory
            // prevents this workload from publishing timing.
            try{
              const current=inventory();
              item.hardwareInventory??={};item.hardwareInventory[phase]=current;
              if(JSON.stringify(current.identity)!==JSON.stringify(hardware))throw Error('NVIDIA inventory changed');
            }catch(e){failures.push({route:'browser-pair',code:'adapter_unverified',reason:String(e.message||e)});}
          }
          if(captured.three){
            try{assertComparableDevices(captured.webgpu.device,captured.three.device,expected);}
            catch(e){if(!(e instanceof NotComparable))throw e;failures.push({route:'browser-pair',...rejected(e)});}
          }
          if(officialReference&&await verifyOfficial(officialRevision)!==officialRequestCount)
            failures.push({route:'three',code:'reference_import_changed',reason:'Unexpected reference requests after verified setup'});
          if(errors.length)throw Error('browser page errors: '+JSON.stringify(errors));
          rejectChecks(failures);
          return captured;
        }
        const result=await runGatedWorkload({
          preflight:()=>captureRoutes('pre'),
          measure:async before=>{
            for(const path of paths){
              active=path.key;await show(path.route);
              const warm=await sample(page,path.route,config.warmup,profile);
              verifyDevices(before[path.key].device,warm,expected);
            }
            // Setup pipeline observers affect cold/warmup only. Steady
            // measurements run with native pipeline creation and setPipeline.
            if(!await page.evaluate(()=>sameSceneDisablePipelineObservers()))
              throw new NotComparable('sample_count','Could not restore native pipeline methods before steady trials');
            const timing=Object.fromEntries(paths.map(path=>[path.key,{submit:[],fenceWait:[],completion:[],referenceDeltas:[]}]));
            for(let trial=0;trial<config.trials;trial++){
              for(const path of trial%2?[...paths].reverse():paths){
                active=path.key;await show(path.route);
                const row=await sample(page,path.route,config.passes,profile);
                verifyDevices(before[path.key].device,row,expected);
                if(errors.length)throw Error('browser page errors: '+JSON.stringify(errors));
                const t=timing[path.key];t.submit.push(row.submission);t.fenceWait.push(row.fenceWait);t.completion.push(row.completion);if(row.referenceDeltas.length)t.referenceDeltas.push(row.referenceDeltas);
              }
            }
            return timing;
          },
          postflight:before=>captureRoutes('post',before),
        });
        if(errors.length)throw Error('browser page errors: '+JSON.stringify(errors));
        await clean();released=true;
        if(result.status==='NOT COMPARABLE'){
          nonComparable++;
          item.browserComparison=result;
          for(const path of paths){
            item[path.key]={...item[path.key],status:'NOT COMPARABLE',reason:result.reason,code:result.code};
          }
          console.log('NOT COMPARABLE '+item.instances+' cubes: '+result.reason);
          continue;
        }
        // Build all publication records first, so a failure summarizing one
        // paired route cannot leak partial peer timing into the report.
        const verified={};
        for(const path of paths){
          const t=result.timing[path.key],pic=result.after[path.key].evidence;
          verified[path.key]={...item[path.key],status:'VERIFIED',...path.init,actualDevice:pic.actualDevice,stats:pic.stats,
            firstPass:privateFirst(path.first),rawSubmitMs:t.submit,rawNativeFenceWaitMs:t.fenceWait,rawCompletionMs:t.completion,...(t.referenceDeltas.length?{rawReferenceCounterDeltas:t.referenceDeltas}:{}),
            submitSummary:summarize(t.submit),nativeFenceWaitSummary:summarize(t.fenceWait),completionSummary:summarize(t.completion),
            timing:'Synchronous JS render, native GPUQueue promise await, and separate submit-to-fence-completion latency; metadata checks, RAF turnover, screenshot/compositor excluded. Not GPU execution time or interactive FPS.',
            png:pic.png,rgba:pic.rgba,visual:pic.visual,pairedCpu:pic.pairedCpu,pairedTriaWebGpu:pic.pairedTriaWebGpu};
        }
        for(const path of paths){
          const {visual,pairedCpu:paired}=verified[path.key];
          console.log(path.key+' '+item.instances+' cubes: coverage '+(visual.coverage*100).toFixed(2)+'%, CPU IoU='+paired.maskIou.toFixed(5)+', RGB MAE='+paired.unionRgbMae.toFixed(3));
        }
        item.browserComparison={status:'VERIFIED',scope:(reference||officialReference)?'Matching surfaced adapter/configuration and strict paired visuals':'Tria GPU independently verified against CPU; no reference timing'};
        Object.assign(item,verified);
      }catch(error){
        // No steady timing was published by this workload before acceptance.
        for(const path of paths)item[path.key]={...item[path.key],status:'FAILED',error:error.message};
        item[active]={...item[active],status:'FAILED',error:error.message};
        throw error;
      }finally{
        try{if(!released)await clean().catch(()=>{});}finally{await page.close();}
      }
    }
    if(reference||officialReference){
      if(nonComparable)report.comparator={...report.comparator,status:'NOT COMPARABLE',reason:'One or more requested paired browser workloads failed strict pre/post acceptance'};
      else report.comparator={...report.comparator,status:'VERIFIED'};
    }
    return {status:nonComparable?'NOT COMPARABLE':'VERIFIED'};
  }catch(error){
    if(report.browser===undefined)report.browser=notRun(error.message);
    if(report.comparator.status==='verified-input')report.comparator={...report.comparator,...notRun('Requested reference did not complete all controls')};
    throw error;
  }finally{
    await browser?.close();
    if(server)await new Promise(resolve=>server.close(resolve));
    if(reference)rmSync(reference,{recursive:true,force:true});
  }
}
