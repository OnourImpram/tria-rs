// R65 test only: actual built Studio notice geometry and terminal acquisition failure.
// No mock DOM, no fake GPU success, no production source or WASM rewriting.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const http=require('node:http');
const crypto=require('node:crypto');
const zlib=require('node:zlib');
const {execFileSync}=require('node:child_process');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const PREFIX='GPU unavailable; running real Rust/WASM CPU renderer.';
const SHORT='R65 controlled WebGL2 rejection';
const LONG='R65 controlled long reason '+('0123456789ABCDEFGHIJ'.repeat(20));
const LOADING='Initializing Tria.rs v1.0.0 WebAssembly engine…';
const SIZES=[['reported',1280,937],['wide',1440,900],['medium',1020,768],['breakpoint-above',961,768],['breakpoint',960,768],['tablet',768,1024],['mobile',390,844],['narrow',320,568]];
const SELECTORS={viewport:'#viewport',notice:'#notice',footer:'#viewport footer',hint:'.hint',transport:'.transport',hud:'#hud-top',play:'#play',scrub:'#scrub',timeval:'#timeval',out:'#out',in:'#in',reset:'#reset'};

function sourceInventory(source,html,binding,wasm){
  const git=(...args)=>execFileSync('git',['-C',source,...args],{encoding:'utf8'}).trim();
  const commit=git('rev-parse','HEAD'),tree=git('rev-parse','HEAD^{tree}');
  assert.equal(git('status','--porcelain','--untracked-files=no'),'');
  const r=JSON.parse(binding);
  assert(r.schema==='tria-build-input-binding-v1'&&r.kind==='studio'&&r.mode==='fresh_build');
  assert.equal(r.outputs['dist/Tria-Studio.html'],sha(html));
  assert.equal(r.embedded_wasm_sha256,sha(wasm));
  for(const [name,digest]of Object.entries(r.inputs.files)){
    const file=path.resolve(source,name);assert(file.startsWith(source+path.sep)&&fs.statSync(file).isFile()&&fs.realpathSync(file)===file);
    assert.equal(sha(fs.readFileSync(file)),digest,name);
  }
  return {commit,tree,templateSha256:sha(fs.readFileSync(path.join(source,'apps/studio/index.html'))),
    htmlSha256:sha(html),htmlBytes:html.length,bindingSha256:sha(binding),inputSha256:r.inputs.sha256,inputCount:Object.keys(r.inputs.files).length,
    wasmSha256:sha(wasm),wasmBytes:wasm.length};
}
function observe(page,origin,label,signals){
  page.on('pageerror',e=>signals.errors.push({label,kind:'pageerror',message:e.message}));
  page.on('console',m=>{if(m.type()==='error')signals.errors.push({label,kind:'console',message:m.text()});});
  page.on('request',q=>{if(/^https?:/.test(q.url())&&new URL(q.url()).origin!==origin)signals.external.push({label,url:q.url()});});
  page.on('response',r=>{if(r.status()>=400)signals.http.push({label,url:r.url(),status:r.status()});});
  page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')signals.http.push({label,url:r.url(),error:r.failure()?.errorText});});
}
async function traceStart(page){
  await page.evaluate(()=>{
    const el=document.getElementById('notice');
    const rows=[];
    const snap=()=>{rows.push({at:performance.now(),text:el.textContent,hidden:el.hidden,display:getComputedStyle(el).display,
      gen:gpuGen,state:gpuState,engine:document.getElementById('engine').value,autoDisabled:document.getElementById('engine').options[0].disabled,
      backend:document.getElementById('backend').textContent,serial:Number(document.getElementById('cpu').dataset.renderSerial||0)});};
    const ob=new MutationObserver(snap);ob.observe(el,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['hidden']});
    snap();window.__r65NoticeTrace={rows,ob};
  });
}
async function traceStop(page){
  return page.evaluate(()=>{const q=window.__r65NoticeTrace;q.ob.disconnect();const rows=q.rows;delete window.__r65NoticeTrace;return rows;});
}
async function nativeState(page){
  return page.evaluate(()=>({state:gpuState,gen:gpuGen,hasGpu:gpu!==null,engine:document.getElementById('engine').value,
    autoDisabled:document.getElementById('engine').options[0].disabled,backend:document.getElementById('backend').textContent,
    hash:location.hash,sceneParam:new URLSearchParams(location.search).get('scene'),scene:mode,share:document.getElementById('preset-share-startup').value,
    serial:Number(document.getElementById('cpu').dataset.renderSerial||0),playing,yaw,pitch,zoom,t,
    playLabel:document.getElementById('play').getAttribute('aria-label'),timeText:document.getElementById('timeval').textContent,
    notice:document.getElementById('notice').textContent,noticeHidden:document.getElementById('notice').hidden}));
}
async function waitCpu(page,previous=0){
  await page.waitForFunction(pr=>{
    const c=document.getElementById('cpu'),b=document.getElementById('backend');
    return c&&!c.hidden&&c.width>0&&c.height>0&&c.dataset.renderedScene==='0'&&Number(c.dataset.renderSerial)>pr&&
      b.textContent==='CPU · Rust/WASM'&&document.getElementById('name').textContent==='glTF PBR Gallery';
  },previous,{timeout:60000});
}
async function nativeFrame(page,dir,label,previous=0){
  await waitCpu(page,previous);
  const data=await page.evaluate(()=>{
    const c=document.getElementById('cpu'),p=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
    let binary='';for(let i=0;i<p.length;i+=32768)binary+=String.fromCharCode(...p.subarray(i,i+32768));
    return {width:c.width,height:c.height,serial:Number(c.dataset.renderSerial),scene:Number(c.dataset.renderedScene),backend:document.getElementById('backend').textContent,
      name:document.getElementById('name').textContent,base64:btoa(binary)};
  });
  const raw=Buffer.from(data.base64,'base64');delete data.base64;assert.equal(raw.length,data.width*data.height*4);
  const colors=new Set();for(let i=0;i<raw.length;i+=4)colors.add(raw.readUInt32LE(i));assert(colors.size>32);
  const name='native-'+label+'.rgba';fs.writeFileSync(path.join(dir,name),raw);
  return {...data,uniqueColors:colors.size,file:name,bytes:raw.length,sha256:sha(raw)};
}
async function installBootGate(page){
  await page.addInitScript(()=>{
    const proto=Response.prototype,descriptor=Object.getOwnPropertyDescriptor(proto,'arrayBuffer'),original=descriptor.value;
    const gate={used:0,complete:false,digest:null,bytes:0,restored:false,released:false};
    let release;const hold=new Promise(ok=>{release=ok});
    gate.release=()=>{gate.released=true;release()};
    Object.defineProperty(proto,'arrayBuffer',{...descriptor,value:function(...args){
      const intercept=gate.used===0&&this.url===''&&this.body!==null;
      const pending=original.apply(this,args);
      if(!intercept)return pending;
      gate.used++;
      Object.defineProperty(proto,'arrayBuffer',descriptor);
      gate.restored=Object.getOwnPropertyDescriptor(proto,'arrayBuffer').value===original;
      return pending.then(async buffer=>{
        gate.bytes=buffer.byteLength;
        const sum=await crypto.subtle.digest('SHA-256',buffer);
        gate.digest=[...new Uint8Array(sum)].map(x=>x.toString(16).padStart(2,'0')).join('');
        gate.complete=true;await hold;return buffer;
      });
    }});
    window.__r65BootGate=gate;
  });
}
async function resize(page,w,h){
  await page.setViewportSize({width:w,height:h});
  await page.evaluate(async()=>{
    document.getElementById('viewport').scrollIntoView({block:'center',inline:'nearest'});
    await new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)));
  });
}
function area(a,b){return Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top))}
function inside(a,b,eps=1){return a.left>=b.left-eps&&a.right<=b.right+eps&&a.top>=b.top-eps&&a.bottom<=b.bottom+eps}
function layoutTarget(o){
  const b=o.nodes,notice=b.notice.rect,viewport=b.viewport.rect;
  const overlap=['hint','transport','play','scrub','timeval','out','in','reset'].some(k=>b[k].visible&&area(notice,b[k].rect)>.5);
  const clipped=!inside(notice,viewport)||b.notice.scrollWidth>b.notice.clientWidth+1||b.notice.scrollHeight>b.notice.clientHeight+1||
    o.textRects.some(t=>!inside(t,notice));
  const hits=o.hits.every(h=>h.ok);
  return {overlap,clipped,hitsPassed:hits,targetPassed:!overlap&&!clipped&&hits};
}
async function geometry(page,dir,phase,label,w,h,expected){
  const o=await page.evaluate(({selectors})=>{
    const rect=x=>{const a=x.getBoundingClientRect();return {left:a.left,top:a.top,right:a.right,bottom:a.bottom,width:a.width,height:a.height}};
    const nodes={};for(const [key,selector]of Object.entries(selectors)){
      const e=document.querySelector(selector);if(!e)throw Error('missing '+selector);const css=getComputedStyle(e),b=rect(e);
      nodes[key]={rect:b,visible:!e.hidden&&css.display!=='none'&&css.visibility==='visible'&&b.width>0&&b.height>0,
        display:css.display,visibility:css.visibility,pointerEvents:css.pointerEvents,hidden:e.hidden,scrollWidth:e.scrollWidth,scrollHeight:e.scrollHeight,
        clientWidth:e.clientWidth,clientHeight:e.clientHeight,text:e.textContent,
        ...(key==='notice'?{role:e.getAttribute('role')}: {})};
    }
    const notice=document.getElementById('notice'),range=document.createRange();range.selectNodeContents(notice);
    const textRects=Array.from(range.getClientRects(),a=>({left:a.left,top:a.top,right:a.right,bottom:a.bottom,width:a.width,height:a.height}));
    const hits=[];for(const key of ['play','scrub','out','in','reset']){
      const el=document.querySelector(selectors[key]),b=nodes[key].rect;
      for(const [u,v]of [[.5,.5],[.25,.5],[.75,.5]]){
        const x=b.left+b.width*u,y=b.top+b.height*v,hit=document.elementFromPoint(x,y);
        hits.push({key,u,v,x,y,ok:!!hit&&el.contains(hit),hitTag:hit?.tagName||null,hitId:hit?.id||null});
      }
    }
    return {nodes,textRects,hits,innerWidth,innerHeight,documentWidth:document.documentElement.scrollWidth,scrollX,scrollY};
  },{selectors:SELECTORS});
  assert.equal(o.innerWidth,w);assert.equal(o.innerHeight,h);assert(o.documentWidth<=w+1);
  assert(o.nodes.notice.visible&&o.nodes.notice.text===expected&&o.nodes.notice.role==='status');
  assert(o.nodes.viewport.visible&&o.nodes.footer.visible&&o.nodes.transport.visible);
  for(const k of ['play','scrub','timeval','out','in','reset'])assert(o.nodes[k].visible&&inside(o.nodes[k].rect,o.nodes.viewport.rect),k);
  assert(o.textRects.length>0);
  const target=layoutTarget(o);
  const screenshot='geometry-'+phase+'-'+label+'.png';
  const png=await page.locator('#viewport').screenshot({path:path.join(dir,screenshot)});
  // The fixture preserves actual geometry; never hides/rewrites the notice for this screenshot.
  assert.equal(await page.locator('#notice').textContent(),expected);
  return {phase,label,w,h,...o,...target,screenshot:{file:screenshot,bytes:png.length,sha256:sha(png)}};
}
async function interaction(page,dir,label){
  // Actual transport events on the still-visible persistent notice.
  const before=await nativeState(page);assert(before.notice===PREFIX+' '+LONG.slice(0,320)&&!before.noticeHidden&&!before.playing);
  await page.locator('#play').click();
  await page.waitForFunction(s=>playing&&Number(document.getElementById('cpu').dataset.renderSerial)>s,before.serial);
  const play=await nativeState(page);assert(play.playing&&play.playLabel==='Pause');
  await page.locator('#play').click();const paused=await nativeState(page);assert(!paused.playing&&paused.playLabel==='Play');
  await page.locator('#scrub').focus();await page.keyboard.press('Home');await page.keyboard.press('ArrowRight');
  await page.waitForFunction(s=>Number(document.getElementById('cpu').dataset.renderSerial)>s,paused.serial);
  const scrub=await nativeState(page);assert.equal(scrub.t,.02);assert.equal(scrub.timeText,'0.02s');
  await page.locator('#in').click();await waitCpu(page,scrub.serial);
  const zoomed=await nativeState(page);assert(zoomed.zoom<scrub.zoom);
  await page.locator('#reset').click();const frame=await nativeFrame(page,dir,'interact-'+label,zoomed.serial);
  const reset=await nativeState(page);assert(reset.zoom===1&&reset.yaw===.65&&reset.pitch===.28&&reset.t===0&&reset.timeText==='0.00s');
  assert(!reset.noticeHidden&&reset.notice===before.notice&&reset.hash==='#cpu'&&reset.scene===0);
  return {label,before,play,paused,scrub,zoomed,reset,frame};
}
async function cpuPage(browser,origin,signals,label,delay=false){
  const page=await browser.newPage({viewport:{width:1280,height:937},deviceScaleFactor:1,reducedMotion:'reduce'});
  observe(page,origin,label,signals);if(delay)await installBootGate(page);
  await page.goto(origin+'/tria-rs/studio/?scene=gltf-pbr-gallery#cpu',{waitUntil:'load',timeout:90000});
  return page;
}
function forcedControl(s){
  assert(s.gen===0&&s.state==='Init'&&!s.hasGpu&&s.engine==='cpu'&&!s.autoDisabled&&
    s.backend==='CPU · Rust/WASM'&&s.hash==='#cpu'&&s.sceneParam==='gltf-pbr-gallery'&&s.scene===0&&s.share==='cpu'&&!s.playing&&s.noticeHidden&&s.notice==='');
}
async function geometryLane(browser,origin,dir,signals,source){
  const page=await cpuPage(browser,origin,signals,'geometry',true);
  try{
    await page.waitForFunction(()=>window.__r65BootGate?.complete,{},{timeout:90000});
    const boot=await page.evaluate(()=>{const g=window.__r65BootGate;return {used:g.used,bytes:g.bytes,digest:g.digest,restored:g.restored,complete:g.complete,released:g.released,studioNull:studio===null};});
    assert.equal(boot.used,1);assert.equal(boot.bytes,source.wasmBytes);assert.equal(boot.digest,source.wasmSha256);assert(boot.restored&&boot.complete&&!boot.released&&boot.studioNull);
    const loading=[];for(const [label,w,h]of SIZES){await resize(page,w,h);loading.push(await geometry(page,dir,'loading',label,w,h,LOADING));}
    await resize(page,1280,937);await traceStart(page);await page.evaluate(()=>window.__r65BootGate.release());
    const forcedFrame=await nativeFrame(page,dir,'forced-boot');const forced=await nativeState(page);forcedControl(forced);
    const bootTrace=await traceStop(page);assert(!bootTrace.some(x=>!x.hidden&&x.text.startsWith(PREFIX)));
    const long=[];const interactions=[];const otherFrames=[];
    await page.evaluate(msg=>signal(msg,true),PREFIX+' '+LONG.slice(0,320));
    for(const [label,w,h]of SIZES){
      const previous=(await nativeState(page)).serial;await resize(page,w,h);
      await page.evaluate(()=>{dirty=true});await waitCpu(page,previous);
      long.push(await geometry(page,dir,'long',label,w,h,PREFIX+' '+LONG.slice(0,320)));
      if(['reported','mobile','narrow'].includes(label))interactions.push(await interaction(page,dir,label));
      else otherFrames.push({label,frame:await nativeFrame(page,dir,'layout-'+label)});
    }
    await page.evaluate(()=>signal(''));const cleared=await nativeState(page);assert(cleared.noticeHidden&&cleared.notice==='');
    return {boot,loading,forcedFrame,forced,bootTrace,long,interactions,otherFrames,cleared};
  }finally{await page.close();}
}
async function installReject(page,scenario){
  return page.evaluate(({scenario,short,long})=>{
    const cls=wasm_bindgen.GpuCanvas,gl=Object.getOwnPropertyDescriptor(cls,'create_webgl2'),gpuDesc=Object.getOwnPropertyDescriptor(cls,'create_webgpu');
    if(!gl||!gpuDesc||typeof gl.value!=='function'||typeof gpuDesc.value!=='function')throw Error('native generated constructor descriptors absent');
    const nav=Object.getOwnPropertyDescriptor(navigator,'gpu'),calls=[];
    Object.defineProperty(navigator,'gpu',{configurable:true,value:undefined});
    Object.defineProperty(cls,'create_webgpu',{...gpuDesc,value:function(canvas){calls.push({kind:'webgpu',id:canvas?.id||null});return Promise.reject(Error('unexpected test WebGPU call'));}});
    Object.defineProperty(cls,'create_webgl2',{...gl,value:function(canvas){
      calls.push({kind:'webgl2',id:canvas?.id||null,connected:!!canvas?.isConnected,current:canvas===document.getElementById('gpu')});
      return Promise.reject(scenario==='empty-error'?new Error(''):scenario==='empty-string'?'':new Error(scenario==='long'?long:short));
    }});
    window.__r65Reject={calls,restore:()=>{
      Object.defineProperty(cls,'create_webgl2',gl);Object.defineProperty(cls,'create_webgpu',gpuDesc);
      if(nav)Object.defineProperty(navigator,'gpu',nav);else delete navigator.gpu;
      return Object.getOwnPropertyDescriptor(cls,'create_webgl2').value===gl.value&&Object.getOwnPropertyDescriptor(cls,'create_webgpu').value===gpuDesc.value&&
        (nav?Object.getOwnPropertyDescriptor(navigator,'gpu')?.value===nav.value:!Object.hasOwn(navigator,'gpu'));
    }};
    return {noWebGpu:navigator.gpu===undefined};
  },{scenario,short:SHORT,long:LONG});
}
function visibleEvents(trace,gen){return trace.filter(e=>!e.hidden&&e.display!=='none'&&e.gen===gen&&e.text.startsWith(PREFIX));}
async function rejectedLane(browser,origin,dir,signals,scenario){
  const page=await cpuPage(browser,origin,signals,'reject-'+scenario);
  try{
    const first=await nativeFrame(page,dir,'before-'+scenario),before=await nativeState(page);forcedControl(before);
    const prep=await installReject(page,scenario);assert(prep.noWebGpu);await traceStart(page);
    await page.locator('#engine').selectOption('auto');
    await page.waitForFunction(g=>gpuGen===g+1&&gpuState==='Failed'&&document.getElementById('engine').value==='cpu'&&document.getElementById('engine').options[0].disabled,before.gen,{timeout:20000});
    const terminal=await nativeState(page);
    assert(terminal.gen===before.gen+1&&terminal.state==='Failed'&&!terminal.hasGpu&&terminal.engine==='cpu'&&terminal.autoDisabled);
    const restored=await page.evaluate(()=>{const r=window.__r65Reject;const calls=r.calls.slice();const restored=r.restore();delete window.__r65Reject;return {calls,restored};});
    assert(restored.restored&&restored.calls.length===1&&restored.calls[0].kind==='webgl2'&&restored.calls[0].id==='gpu'&&restored.calls[0].connected&&restored.calls[0].current);
    const finalFrame=await nativeFrame(page,dir,'after-'+scenario,first.serial);
    if(scenario==='short')await page.waitForFunction(()=>document.getElementById('notice').hidden,undefined,{timeout:20000});
    const trace=await traceStop(page),after=await nativeState(page);
    const events=visibleEvents(trace,terminal.gen);
    let expected=null;
    if(scenario==='short')expected=PREFIX+' '+SHORT;
    if(scenario==='long')expected=PREFIX+' '+LONG.slice(0,320);
    if(expected){assert(events.length>0&&events.every(e=>e.text===expected),'nonempty current terminal reason missing/changed');}
    const generic=events.length>0&&events.every(e=>e.text===PREFIX);
    if(!expected&&!generic)assert(events.length===0&&terminal.noticeHidden&&terminal.notice==='');
    let expiry=null;if(scenario==='short'){
      const firstEvent=events[0],end=trace.find(e=>e.at>=firstEvent.at&&e.hidden&&e.text===expected);
      assert(end);expiry=end.at-firstEvent.at;assert(expiry>=4300&&expiry<=20000&&after.noticeHidden&&after.notice===expected);
    }
    assert(after.engine==='cpu'&&after.state==='Failed'&&after.gen===terminal.gen&&after.autoDisabled&&after.backend==='CPU · Rust/WASM');
    return {scenario,first,before,prep,terminal,restored,finalFrame,trace,after,expected,expirationMs:expiry,targetPassed:expected!==null||generic};
  }finally{await page.close();}
}
async function staleAndTimers(browser,origin,dir,signals){
  const page=await cpuPage(browser,origin,signals,'stale-timers');
  try{
    const first=await nativeFrame(page,dir,'stale-before'),before=await nativeState(page);forcedControl(before);await traceStart(page);
    const stale=await page.evaluate(async()=>{
      const cls=wasm_bindgen.GpuCanvas,desc=Object.getOwnPropertyDescriptor(cls,'create_webgl2'),calls=[];let rejectOld;
      Object.defineProperty(cls,'create_webgl2',{...desc,value:function(canvas){
        calls.push({index:calls.length,id:canvas.id,current:canvas===document.getElementById('gpu')});
        if(calls.length===1)return new Promise((_,reject)=>{rejectOld=reject});
        return Promise.reject(Error('R65 current-generation rejection'));
      }});
      const one=acquireGpu(true),two=acquireGpu(true),current=await two;
      const n=document.getElementById('notice');
      const take=()=>({gen:gpuGen,state:gpuState,text:n.textContent,hidden:n.hidden,autoDisabled:document.getElementById('engine').options[0].disabled});
      const currentState=take();rejectOld(Error('R65 stale rejection must not be shown'));const old=await one,after=take();
      Object.defineProperty(cls,'create_webgl2',desc);
      return {current,old,calls,currentState,after,restored:Object.getOwnPropertyDescriptor(cls,'create_webgl2').value===desc.value};
    });
    assert(stale.current===false&&stale.old===false&&stale.restored&&stale.calls.length===2&&stale.calls.every(x=>x.id==='gpu'&&x.current));
    assert.deepEqual(stale.currentState,stale.after);assert(stale.after.gen===before.gen+2&&stale.after.state==='Failed'&&stale.after.autoDisabled&&!stale.after.hidden&&stale.after.text===PREFIX+' R65 current-generation rejection');
    const staleTrace=await traceStop(page);assert(!staleTrace.some(x=>x.text.includes('R65 stale rejection')));
    const finalFrame=await nativeFrame(page,dir,'stale-after',first.serial);
    // Signal replacement/expiry uses real browser timer; no clock stubbing.
    await traceStart(page);
    await page.evaluate(()=>signal('R65 timer A'));
    await page.evaluate(async()=>{await new Promise(ok=>setTimeout(ok,1000));signal('R65 timer B');});
    await page.waitForFunction(()=>document.getElementById('notice').hidden,undefined,{timeout:20000});
    const replacementTrace=await traceStop(page),a=replacementTrace.find(x=>x.text==='R65 timer A'&&!x.hidden),b=replacementTrace.find(x=>x.text==='R65 timer B'&&!x.hidden),end=replacementTrace.find(x=>x.text==='R65 timer B'&&x.hidden);
    assert(a&&b&&end&&b.at>a.at&&end.at-b.at>=4300&&end.at-b.at<=20000);
    await traceStart(page);
    const sticky=await page.evaluate(async()=>{
      signal('R65 persistent notice',true);const start=performance.now();
      await new Promise(ok=>setTimeout(ok,4700));
      const n=document.getElementById('notice'),elapsed=performance.now()-start,visible=!n.hidden&&getComputedStyle(n).display!=='none',text=n.textContent;
      signal('');return {elapsed,visible,text,cleared:n.hidden&&n.textContent===''};
    });
    await page.waitForFunction(()=>document.getElementById('notice').hidden);
    const stickyTrace=await traceStop(page);
    assert(sticky.elapsed>=4500&&sticky.visible&&sticky.text==='R65 persistent notice'&&sticky.cleared);
    return {first,before,stale,staleTrace,finalFrame,replacementTrace,replacementExpiryMs:end.at-b.at,sticky,stickyTrace};
  }finally{await page.close();}
}
async function genuineWebgl(chromium,source,origin,dir,signals){
  const {nativeFenceLaunchOptions}=require(path.join(source,'scripts/browser-launch.cjs'));
  const {installStudioGpuFence}=require(path.join(source,'scripts/studio-gpu-fence.cjs'));
  const {inspectStudioCanvas}=require(path.join(source,'scripts/browser-evidence.cjs'));
  const launch=nativeFenceLaunchOptions('webgl2',process.platform,process.env);
  const browser=await chromium.launch(launch.options);
  try{
    const page=await browser.newPage({viewport:{width:1280,height:937},deviceScaleFactor:1,reducedMotion:'reduce'});
    observe(page,origin,'genuine-webgl2',signals);await installStudioGpuFence(page);
    await page.goto(origin+'/tria-rs/studio/?scene=gltf-pbr-gallery#webgl2',{waitUntil:'load',timeout:90000});
    await page.waitForFunction(()=>gpuState==='Ready'&&gpu!==null&&document.getElementById('backend').textContent.startsWith('WebGL2')&&
      !document.getElementById('gpu').hidden&&document.getElementById('gpu').dataset.renderedScene==='0'&&Number(document.getElementById('gpu').dataset.renderSerial)>0,undefined,{timeout:60000});
    const state=await nativeState(page),backend=state.backend;assert(state.engine==='auto'&&state.state==='Ready'&&state.hasGpu&&!state.autoDisabled&&state.hash==='#webgl2'&&state.share==='webgl2'&&state.noticeHidden&&state.notice==='');
    const file='genuine-webgl2.png',pixels=await inspectStudioCanvas(page,page.locator('#gpu'),path.join(dir,file),0,backend,[]);
    assert(pixels.gpuFence.kind==='webgl2'&&pixels.renderSerial>0);
    const png=fs.readFileSync(path.join(dir,file));assert.equal(sha(png),pixels.sha256);
    const rejectedFiles=[];
    for(let i=1;i<pixels.captureAttempts;i++){
      const name='genuine-webgl2-attempt'+i+'.png',p=path.join(dir,name);
      if(fs.existsSync(p)){const b=fs.readFileSync(p);rejectedFiles.push({attempt:i,file:name,bytes:b.length,sha256:sha(b)});}
    }
    return {browser:browser.version(),profile:launch.profile,mode:launch.mode,headless:launch.options.headless,args:launch.options.args,state,pixels,file,bytes:png.length,rejectedFiles};
  }finally{await browser.close();}
}
async function main(){
  assert.equal(process.argv.length,6,'Usage: node notice-browser.cjs SOURCE STUDIO_HTML BINDING EVIDENCE_DIR');
  const source=fs.realpathSync(process.argv[2]),htmlPath=fs.realpathSync(process.argv[3]),bindingPath=fs.realpathSync(process.argv[4]),dir=path.resolve(process.argv[5]);fs.mkdirSync(dir,{recursive:true});
  const html=fs.readFileSync(htmlPath),binding=fs.readFileSync(bindingPath);const m=html.toString().match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);assert(m);
  const wasm=zlib.gunzipSync(Buffer.from(m[1],'base64'));assert(wasm.subarray(0,8).equals(Buffer.from([0,97,115,109,1,0,0,0])));
  const pin=sourceInventory(source,html,binding,wasm),pwPath=require.resolve('playwright',{paths:[source,__dirname]});
  const {chromium}=require(pwPath),version=require(require.resolve('playwright/package.json',{paths:[source,__dirname]})).version;assert.equal(version,'1.62.1');
  const server=http.createServer((req,res)=>{
    const u=new URL(req.url,'http://127.0.0.1');
    if(['/tria-rs/studio/','/tria-rs/studio/index.html'].includes(u.pathname)){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}).end(html);return;}
    if(['/favicon.ico','/tria-rs/favicon.ico','/tria-rs/studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return;}
    res.writeHead(404).end();
  });
  await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});
  const origin='http://127.0.0.1:'+server.address().port,signals={errors:[],external:[],http:[]};let browser;
  try{
    browser=await chromium.launch({headless:true});
    const out={schema:'tria-r65-studio-notice-browser-v1',scope:'Actual built Studio notice geometry, deliberate CPU and controlled GPU acquisition rejection; genuine software WebGL2 positive',
      source:pin,playwright:version,browser:browser.version(),signals};
    out.geometry=await geometryLane(browser,origin,dir,signals,pin);
    out.rejections=[];for(const name of ['empty-error','empty-string','short','long'])out.rejections.push(await rejectedLane(browser,origin,dir,signals,name));
    out.timers=await staleAndTimers(browser,origin,dir,signals);
    out.webgl=await genuineWebgl(chromium,source,origin,dir,signals);
    assert.deepEqual(signals,{errors:[],external:[],http:[]});
    out.layoutPassed=[...out.geometry.loading,...out.geometry.long].every(x=>x.targetPassed);
    out.targetPassed=out.layoutPassed&&out.rejections.every(x=>x.targetPassed);
    process.stdout.write(JSON.stringify(out,null,2)+'\n');process.exitCode=out.targetPassed?0:1;
  }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok));}
}
if(require.main===module)main().catch(e=>{console.error('R65_NOTICE_SETUP_OR_CONTROL_FAILURE',e);process.exitCode=2});
