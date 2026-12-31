// Actual bound Studio browser, real WebAudio and WASM, controlled browser API faults only.
'use strict';
const A=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process'),{gunzipSync}=require('node:zlib');
const H=b=>createHash('sha256').update(b).digest('hex'),M=b=>({bytes:b.length,sha256:H(b)});
const DIR='scripts/r103-studio-audio-activation/',PFX='/tria-rs/',CASES=['healthy','rejected-module','held-module','no-worklet'],VIEWS=[['desktop',1440,900],['mobile',390,844]];
const PRODUCT=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/scenes.rs','crates/tria-audio/src/lib.rs'];
const TEST=[DIR+'browser.cjs',DIR+'verify.py',DIR+'old-baseline.json',DIR+'README.md',DIR+'run-old.sh'];
const read=p=>{A(fs.statSync(p).isFile()&&fs.realpathSync(p)===p,p);return fs.readFileSync(p)};
const git=(r,...args)=>execFileSync('git',['-C',r,...args],{maxBuffer:32*1024*1024});
function ct(r){const [commit,tree]=git(r,'rev-parse','HEAD','HEAD^{tree}').toString().trim().split('\n');A([commit,tree].every(x=>/^[a-f0-9]{40}$/.test(x)));A.equal(git(r,'status','--porcelain','--untracked-files=no').length,0);return {commit,tree}}
function provenance(T,B,P,bp,op){
 const host=ct(T),source=ct(B),runId=Number(process.env.GITHUB_RUN_ID),attempt=Number(process.env.GITHUB_RUN_ATTEMPT),job=process.env.GITHUB_JOB;
 A.equal(host.commit,process.env.GITHUB_SHA);A(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attempt)&&attempt>0&&/^[A-Za-z0-9_-]+$/.test(job));
 A(host.commit===source.commit||git(T,'rev-list','--parents','-n','1','HEAD').toString().trim().split(' ').slice(1).join(' ')===source.commit);
 const files={};for(const n of [...PRODUCT,...TEST]){const r=PRODUCT.includes(n)?B:T,b=read(path.join(r,n));A.deepEqual(b,git(r,'show','HEAD:'+n));files[n]=M(b)}
 const oldBytes=read(path.join(T,DIR+'old-baseline.json')),old=JSON.parse(oldBytes);A.equal(H(oldBytes),'e42d95de6add98d3d64775a661c42b63844a79b95af6744e41c102602d16f3d0');
 const html=read(path.join(P,'studio/index.html')),bb=read(bp),binding=JSON.parse(bb);A(html.length<=8*1024*1024&&!html.includes(Buffer.from('__WASM__')));
 A.deepEqual([binding.schema,binding.kind,binding.mode],['tria-build-input-binding-v1','studio','fresh_build']);
 const inputs=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));A.equal(H(Buffer.from(JSON.stringify(inputs))),binding.inputs.sha256);
 for(const [n,h]of Object.entries(inputs)){const b=read(path.join(B,n));A.equal(H(b),h,n);A.deepEqual(b,git(B,'show','HEAD:'+n),n)}
 A.deepEqual(binding.outputs,{'dist/Tria-Studio.html':H(html)});
 const m=html.toString('utf8').match(/const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)/);A(m);
 const wasm=gunzipSync(Buffer.from(m[1],'base64'),{maxOutputLength:64*1024*1024});A.equal(wasm.subarray(0,8).toString('hex'),'0061736d01000000');A.equal(H(wasm),binding.embedded_wasm_sha256);
 const built={...M(html),bindingSha256:H(bb),bindingBytes:bb.length,embeddedWasmSha256:H(wasm),inputCount:Object.keys(inputs).length,inputSha256:binding.inputs.sha256};
 const ob=read(op),origin=JSON.parse(ob),isOld=source.commit===old.source.commit;A.deepEqual(origin.source,source);A.deepEqual(origin.studio,built);
 if(isOld){A.deepEqual(ob,oldBytes);A.deepEqual(source,old.source);A.deepEqual(built,old.studio);A.notEqual(runId,origin.compileOrigin.runId);A.deepEqual(Object.fromEntries(PRODUCT.map(n=>[n,files[n]])),old.sourceFiles)}
 else{A.equal(origin.schema,'tria-r103-studio-audio-current-origin-v1');A.deepEqual(origin.compileOrigin,{runId,attempt,job})}
 return {host,source,runId,attempt,job,files,built,origin:M(ob),compileOrigin:origin.compileOrigin,isOld};
}
function installObservation(kind){
 const q={kind,events:[],totalPosts:0,nonzeroPosts:0,pcm:[],holdRelease:null,contextCount:0,portCount:0};
 Object.defineProperty(window,'__r103',{value:q});
 const Native=window.AudioContext||window.webkitAudioContext;
 if(typeof Native!=='function'||typeof window.AudioWorklet!=='function'||typeof window.AudioWorkletNode!=='function')throw Error('real native WebAudio unavailable in test environment');
 const ids=new WeakMap(),ports=new WeakMap();
 const event=(type,details={})=>q.events.push({type,...details});
 const contextId=c=>{if(!ids.has(c)){ids.set(c,++q.contextCount);event('context-observed',{context:ids.get(c),state:c.state,sampleRate:c.sampleRate})}return ids.get(c)};
 // Record genuine audio-context methods while always forwarding the real implementation.
 for(const name of ['resume','suspend','close']){
  const base=Native.prototype[name];if(typeof base!=='function')throw Error('missing native '+name);
  Object.defineProperty(Native.prototype,name,{configurable:true,writable:true,value:function(...args){
   const context=contextId(this);event(name+'-call',{context,state:this.state});
   return base.apply(this,args).then(v=>{event(name+'-resolved',{context,state:this.state});return v},err=>{event(name+'-rejected',{context,name:String(err?.name)});throw err});
  }});
 }
 const add=AudioWorklet.prototype.addModule;if(typeof add!=='function')throw Error('native addModule absent');
 let calls=0;
 Object.defineProperty(AudioWorklet.prototype,'addModule',{configurable:true,writable:true,value:function(...args){
  const call=++calls;event('add-start',{call,blob:typeof args[0]==='string'&&args[0].startsWith('blob:')});
  if(kind==='rejected-module'&&call===1){event('add-injected-rejection',{call});return Promise.reject(new DOMException('R103 controlled module rejection','AbortError'))}
  const actual=()=>add.apply(this,args).then(v=>{event('add-native-resolved',{call});return v},err=>{event('add-native-rejected',{call,name:String(err?.name)});throw err});
  if(kind==='held-module'&&call===1)return new Promise((resolve,reject)=>{q.holdRelease=()=>{q.holdRelease=null;event('add-released',{call});actual().then(resolve,reject)}});
  return actual();
 }});
 if(kind==='no-worklet'){
  if(!('audioWorklet'in Native.prototype))throw Error('native audioWorklet property absent before capability fault');
  Object.defineProperty(Native.prototype,'audioWorklet',{configurable:true,get(){const context=contextId(this);event('worklet-capability-absent',{context});return undefined}});
 }
 const connect=AudioWorkletNode.prototype.connect;
 if(typeof connect!=='function')throw Error('native worklet connect absent');
 Object.defineProperty(AudioWorkletNode.prototype,'connect',{configurable:true,writable:true,value:function(...args){
  const result=connect.apply(this,args),context=contextId(this.context);
  if(ports.has(this.port))event('connect-repeat',{context,port:ports.get(this.port)});
  else{const port=++q.portCount;ports.set(this.port,port);event('worklet-connected',{context,port,real:this instanceof AudioWorkletNode,destination:args[0]===this.context.destination})}
  return result;
 }});
 const post=MessagePort.prototype.postMessage;if(typeof post!=='function')throw Error('native MessagePort absent');
 Object.defineProperty(MessagePort.prototype,'postMessage',{configurable:true,writable:true,value:function(...args){
  const port=ports.get(this);
  if(port===undefined)return post.apply(this,args);
  const a=args[0],f32=a instanceof Float32Array,bytes=f32?new Uint8Array(a.buffer,a.byteOffset,a.byteLength).slice():null;
  const finite=f32&&a.every(Number.isFinite),nonzero=f32?a.filter(x=>x!==0).length:0;
  const result=post.apply(this,args); // count only a genuine successful native send
  if(!f32||!finite||bytes?.length!==8192)event('pcm-invalid',{port,f32,finite,bytes:bytes?.length??null});
  const seq=++q.totalPosts;if(nonzero)q.nonzeroPosts++;
  if(q.pcm.length<8){let s='';for(let i=0;i<bytes.length;i+=4096)s+=String.fromCharCode(...bytes.subarray(i,i+4096));q.pcm.push({seq,port,finite,nonzero,base64:btoa(s)})}
  return result;
 }});
 document.addEventListener('click',e=>{const b=e.target instanceof Element&&e.target.closest('button');if(!b)return;let id=b.id;if(!id&&b.parentElement?.id==='choices')id='scene-'+[...b.parentElement.children].indexOf(b);if(id==='audio-btn'||id.startsWith('scene-'))event('click',{id,trusted:e.isTrusted,detail:e.detail,active:document.activeElement?.id??null})},true);
}
async function waitFrame(p,scene,prev=0){await p.waitForFunction(({scene,prev})=>typeof studio!=='undefined'&&studio&&mode===scene&&!dirty&&!playing&&document.getElementById('backend').textContent==='CPU · Rust/WASM'&&document.getElementById('cpu').dataset.renderedScene===String(scene)&&Number(document.getElementById('cpu').dataset.renderSerial)>prev,{scene,prev})}
async function row(p){return p.evaluate(()=>{
 const q=window.__r103,b=document.getElementById('audio-btn'),n=document.getElementById('notice'),c=document.getElementById('cpu');
 return {scene:mode,backend:document.getElementById('backend').textContent,serial:Number(c.dataset.renderSerial),time:t,playing,hasAudio:studio.has_audio(),history:studio.edit_history_preview_json(),tree:studio.scene_tree_json(),camera:{yaw,pitch,zoom},button:{pressed:b.getAttribute('aria-pressed'),label:document.getElementById('audio-lbl').textContent,disabled:b.disabled,tabIndex:b.tabIndex,ariaDisabled:b.getAttribute('aria-disabled'),busy:b.getAttribute('aria-busy'),active:document.activeElement===b},notice:{text:n.textContent,hidden:n.hidden},trace:{events:q.events.slice(),totalPosts:q.totalPosts,nonzeroPosts:q.nonzeroPosts,pcmCount:q.pcm.length,contextCount:q.contextCount,portCount:q.portCount,held:q.holdRelease!==null}};
})}
function events(r,type){return r.trace.events.filter(e=>e.type===type)}
function on(r){return r.button.pressed==='true'&&r.button.label==='Audio On'}
function off(r){return r.button.pressed==='false'&&r.button.label==='Audio Off'}
function connected(r){return events(r,'worklet-connected').length===1&&r.trace.portCount===1&&events(r,'worklet-connected').every(e=>e.real&&e.destination)}
function stable(a,b){for(const k of ['scene','backend','serial','time','playing','hasAudio','history','tree','camera'])A.deepEqual(a[k],b[k],k)}
async function settle(p,ms=260){await p.waitForTimeout(ms);await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))}
async function activate(p,view,id='audio-btn'){
 const l=id==='audio-btn'?p.locator('#audio-btn'):p.locator('#choices > button').nth(Number(id.slice(6)));
 await l.scrollIntoViewIfNeeded();const before=await p.evaluate(()=>window.__r103.events.length),b=await l.boundingBox();A(b&&b.width>0&&b.height>0);
 if(view==='desktop'){await l.focus();await p.keyboard.press('Enter')}
 else await p.touchscreen.tap(b.x+b.width/2,b.y+b.height/2);
 const x=await p.evaluate(n=>window.__r103.events.slice(n).filter(e=>e.type==='click'),before);
 A.equal(x.length,1,'real input click');A(x[0].trusted&&x[0].id===id&&((x[0].detail===0)===(view==='desktop')));return x[0]
}
async function realStreaming(p,minPosts=2){await p.waitForFunction(n=>document.getElementById('audio-btn').getAttribute('aria-pressed')==='true'&&window.__r103.totalPosts>=n&&window.__r103.nonzeroPosts>0,minPosts)}
function rawWrite(dir,name,b){const p=path.join(dir,name);fs.writeFileSync(p,b,{flag:'wx'});return {file:name,...M(b)}}
async function one(browser,origin,view,w,h,kind,dir,signals){
 const c=await browser.newContext({viewport:{width:w,height:h},reducedMotion:'reduce',...(view==='mobile'?{hasTouch:true,isMobile:true}:{})});
 await c.route('**/*',r=>/^https?:/.test(r.request().url())&&new URL(r.request().url()).origin!==origin?r.abort():r.continue());
 const p=await c.newPage();p.setDefaultTimeout(90000);await p.addInitScript(installObservation,kind);
 p.on('pageerror',e=>signals.errors.push({view,kind,type:'pageerror',message:e.message}));p.on('console',m=>{if(m.type()==='error')signals.errors.push({view,kind,type:'console',message:m.text()})});
 p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)signals.external.push({view,kind,url:r.url()})});p.on('response',r=>{if(r.status()>=400)signals.http.push({view,kind,url:r.url(),status:r.status()})});
 const rows={},actions=[];const get=async n=>{const r=await row(p);A(!Object.hasOwn(rows,n));rows[n]=r;return r};
 try{
  const start=kind==='healthy'?0:4,url=origin+PFX+'studio/?scene='+(start===0?'gltf-pbr-gallery':'gpu-skin-morph-ik')+'#cpu';
  await p.goto(url,{waitUntil:'load'});await waitFrame(p,start);const a=await get('initial');A(off(a)&&a.trace.totalPosts===0&&a.trace.events.length===0&&a.hasAudio===(start===4)&&a.button.tabIndex===0);
  let status;
  if(kind==='healthy'){
   actions.push(await activate(p,view));await p.waitForFunction(()=>document.getElementById('audio-btn').getAttribute('aria-pressed')==='true');await settle(p);const b=await get('armed');stable(a,b);A(on(b)&&connected(b)&&!b.hasAudio&&b.trace.totalPosts===0&&events(b,'add-native-resolved').length===1&&b.notice.text.includes('armed'));
   actions.push(await activate(p,view,'scene-4'));await waitFrame(p,4,b.serial);await realStreaming(p);const d=await get('streaming');A(on(d)&&d.hasAudio&&connected(d)&&d.trace.nonzeroPosts>0);
   actions.push(await activate(p,view));await p.waitForFunction(()=>document.getElementById('audio-btn').getAttribute('aria-pressed')==='false'&&window.__r103.events.some(e=>e.type==='suspend-resolved'));const e=await get('off');stable(d,e);A(off(e)&&events(e,'suspend-resolved').length===1);
   await settle(p);const f=await get('off-settled');stable(e,f);A.equal(f.trace.totalPosts,e.trace.totalPosts);
   actions.push(await activate(p,view));await realStreaming(p,f.trace.totalPosts+2);const g=await get('resumed');stable(f,g);A(on(g)&&connected(g)&&events(g,'add-start').length===1&&events(g,'resume-resolved').length===2);
   status='healthy';
  }else if(kind==='rejected-module'){
   actions.push(await activate(p,view));await p.waitForFunction(()=>document.getElementById('notice').textContent.includes('R103 controlled module rejection'));const b=await get('initial-failure');stable(a,b);A(off(b)&&events(b,'add-start').length===1&&events(b,'add-injected-rejection').length===1&&b.trace.portCount===0&&b.trace.totalPosts===0);
   actions.push(await activate(p,view));await p.waitForFunction(()=>document.getElementById('audio-btn').getAttribute('aria-pressed')==='true');
   // Same physical steps in both versions. A corrected version must actually send PCM.
   await p.waitForFunction(()=>window.__r103.events.filter(e=>e.type==='add-start').length===1||window.__r103.totalPosts>=2);await settle(p);const d=await get('retry');stable(b,d);A(on(d)&&d.button.active===b.button.active);
   if(events(d,'add-start').length===1&&d.trace.portCount===0&&d.trace.totalPosts===0&&d.notice.text.includes('streaming live 3D PCM'))status='old_false_on_after_module_rejection';
   else{A(events(d,'add-start').length===2&&events(d,'add-native-resolved').length===1&&connected(d)&&d.trace.nonzeroPosts>0);status='fixed_retry_connected'}
  }else if(kind==='held-module'){
   actions.push(await activate(p,view));await p.waitForFunction(()=>window.__r103.holdRelease!==null);const b=await get('held');stable(a,b);A(!on(b)&&b.trace.held&&events(b,'add-start').length===1&&b.trace.portCount===0&&b.trace.totalPosts===0);
   // Actual second activation while the first browser-native module call is held.
   actions.push(await activate(p,view));await settle(p,350);const d=await get('held-second-click');stable(b,d);A(d.trace.held&&events(d,'add-start').length===1&&d.trace.portCount===0&&d.trace.totalPosts===0);
   if(on(d)&&events(d,'resume-resolved').length===1&&d.notice.text.includes('streaming live 3D PCM'))status='old_false_on_while_module_held';
   else{A(d.button.pressed==='false'&&!on(d)&&d.button.tabIndex===0&&!d.button.disabled);status='fixed_pending_no_false_on'}
   await p.evaluate(()=>{const f=window.__r103.holdRelease;if(typeof f!=='function')throw Error('missing exact held module');f()});
   await realStreaming(p);const e=await get('released');stable(d,e);A(on(e)&&connected(e)&&events(e,'add-start').length===1&&events(e,'add-native-resolved').length===1&&events(e,'add-released').length===1&&e.trace.nonzeroPosts>0);
  }else{
   A.equal(kind,'no-worklet');actions.push(await activate(p,view));
   await p.waitForFunction(()=>document.getElementById('notice').textContent.length>0);await settle(p);const b=await get('unavailable');stable(a,b);A(events(b,'worklet-capability-absent').length>=1&&events(b,'add-start').length===0&&b.trace.portCount===0&&b.trace.totalPosts===0);
   if(on(b)&&b.notice.text.includes('streaming live 3D PCM'))status='old_false_on_without_worklet';
   else{A(off(b)&&!b.notice.hidden&&/audio/i.test(b.notice.text)&&/worklet|unsupported|unavailable/i.test(b.notice.text)&&!b.notice.text.includes('streaming live 3D PCM'));status='fixed_unavailable_off'}
  }
  const last=Object.values(rows).at(-1),pcm=await p.evaluate(n=>window.__r103.pcm.slice(0,n),last.trace.pcmCount);A.equal(events(last,'pcm-invalid').length,0);
  const raw=pcm.map(x=>{const {base64,...fields}=x,b=Buffer.from(base64,'base64');A.equal(b.length,8192);A(fields.finite&&fields.nonzero>=0&&fields.nonzero<=2048);return {...fields,...rawWrite(dir,view+'-'+kind+'-pcm-'+String(x.seq).padStart(2,'0')+'.f32le',b)}});
  // The observation records real sent native bytes, not auditory perception or physical output.
  A(raw.length===Math.min(last.trace.totalPosts,8)&&raw.every((x,i)=>x.seq===i+1&&x.port===1));
  const trace=rawWrite(dir,view+'-'+kind+'.json',Buffer.from(JSON.stringify({view,kind,rows,actions,status,pcm:raw},null,2)+'\n'));
  return {view,kind,status,trace,pcm:raw.length,finalPosts:last.trace.totalPosts,nonzeroPosts:last.trace.nonzeroPosts};
 }finally{await c.close()}
}
async function main(){
 A.equal(process.argv.length,8);const [T,B,P,bp,op]=process.argv.slice(2,7).map(x=>fs.realpathSync(x)),dir=path.resolve(process.argv[7]);A(!fs.existsSync(dir));fs.mkdirSync(dir);
 const source=provenance(T,B,P,bp,op),signals={errors:[],external:[],http:[]};
 const server=http.createServer((req,res)=>{try{const u=new URL(req.url,'http://127.0.0.1');if(['/favicon.ico',PFX+'favicon.ico',PFX+'studio/favicon.ico'].includes(u.pathname)){res.writeHead(204).end();return}A.equal(u.pathname,PFX+'studio/');res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'}).end(read(path.join(P,'studio/index.html')))}catch{res.writeHead(404).end('Not found')}});
 await new Promise((ok,err)=>{server.once('error',err);server.listen(0,'127.0.0.1',ok)});const origin='http://127.0.0.1:'+server.address().port;
 const {chromium}=require('playwright');let browser;
 try{
  browser=await chromium.launch({headless:true,args:['--no-sandbox']});A.equal(browser.version(),'151.0.7922.34');A.equal(require('playwright/package.json').version,'1.62.1');
  const observations=[];for(const [v,w,h]of VIEWS)for(const c of CASES)observations.push(await one(browser,origin,v,w,h,c,dir,signals));
  A.deepEqual(signals,{errors:[],external:[],http:[]});
  const old=observations.filter(x=>x.status.startsWith('old_')),fixed=observations.filter(x=>x.status.startsWith('fixed_')),healthy=observations.filter(x=>x.status==='healthy');
  A.equal(healthy.length,2);A((old.length===6&&fixed.length===0)||(old.length===0&&fixed.length===6),'mixed outcome is not admission');
  const targetPassed=fixed.length===6;
  console.log(JSON.stringify({schema:'tria-r103-studio-audio-activation-v1',source,playwright:'1.62.1',browser:browser.version(),observations,oldRedCount:old.length,fixedCount:fixed.length,healthyCount:healthy.length,targetPassed,signals},null,2));
  if(!targetPassed)process.exitCode=1;
 }finally{if(browser)await browser.close();await new Promise(r=>server.close(r))}
}
main().catch(e=>{console.error('R103_AUDIO_OBSERVATION_SETUP_FAILURE',e);process.exitCode=2});
