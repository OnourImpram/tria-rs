#!/usr/bin/env node
'use strict';
// Test-only R87 Mac WebKit diagnostic. Never run as ordinary product/CI gate.
// No retry, forced WebGPU support, replacement renderer, error suppression or remote traffic.
// One explicitly selected mode per fresh browser process; browser work only on authorized host.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const crypto = require('node:crypto');
const {gunzipSync} = require('node:zlib');
const {spawnSync} = require('node:child_process');

const PIN = Object.freeze({
  commit:'e5ab42d05b891e39f356ba754d6b190f7b034cad',
  tree:'692c4c20b5714f2a889e74ec76c55338cfce6603',
  original:{bytes:9064155,sha256:'cc9bcd60ee385f2c6a302961011f1125248814184a75853058181e340ff1eea8',members:21,artifact:18074053425},
  html:{bytes:3502292,sha256:'a290fa9a103fd5bf109c6f43c6b0e7cc667004465d334556cc622d08f2feec4d'},
  glue:{offset:194910,bytes:189773,sha256:'17ac5dc863aa6aadda0456912d2e766ee3e28d389738f88ce1f3f8ac758f60d4'},
  init:{bytes:3022767,sha256:'07ae9e83a2e0c4daaa362426d761325db390245c85236fde22608141e0ce0c37'},
  gzip:{bytes:2266874,sha256:'998158aa8761b2864263db9d753e6ab3b7d9ba6d31053e2c812a430c22173ab6'},
  wasm:{bytes:6494025,sha256:'d6d12ca6af4516bfc3c161b1f35c9d41db67d7553b87473d2147ca6e062a8587'},
  playwright:'1.62.1',webkitRevision:'2336',webkitBuildVersion:'26.5',runnerImage:'macos-26-arm64',runnerImageVersion:'20261215.0569'
});
const hash = b => ({bytes:b.length,sha256:crypto.createHash('sha256').update(b).digest('hex')});
const verify = (b,p,label) => assert.deepEqual(hash(b),{bytes:p.bytes,sha256:p.sha256},label);
const MODES = new Set(['auto-baseline','gl2-baseline','auto-trace','direct-baseline','direct-trace']);
const READY_LIMIT_MS = 120000, AFTER_READY_MS = 12000;
function cli(argv) {
  assert.equal(argv.length,6,'usage: --original-zip PATH --mode MODE --output UNIQUE_NAME');
  const pairs = new Map();
  for (let i=0;i<argv.length;i+=2) {
    assert(['--original-zip','--mode','--output'].includes(argv[i]) && !pairs.has(argv[i]),'unknown or repeated option');
    pairs.set(argv[i],argv[i+1]);
  }
  assert(MODES.has(pairs.get('--mode')),'explicit mode required');
  assert(/^[a-z0-9][a-z0-9_-]{0,79}$/.test(pairs.get('--output')),'simple new evidence directory name required');
  return {zip:path.resolve(pairs.get('--original-zip')),mode:pairs.get('--mode'),name:pairs.get('--output')};
}
function one(buf, marker) {
  const i=buf.indexOf(marker);
  assert(i>=0&&buf.indexOf(marker,i+marker.length)===-1,'exact single marker '+marker.slice(0,80));
  return i;
}
function readOriginal(zip) {
  const outer=fs.readFileSync(zip);verify(outer,PIN.original,'original ZIP exact');
  // Standard library reads byte-exact member, CRC-tests full archive and rejects unsafe names.
  const code=`
import sys,zipfile,pathlib,stat,hashlib
p=sys.argv[1]
with open(p,'rb') as f:
 data=f.read()
 assert len(data)==9064155 and hashlib.sha256(data).hexdigest()=='cc9bcd60ee385f2c6a302961011f1125248814184a75853058181e340ff1eea8'
with zipfile.ZipFile(p) as z:
 names=z.namelist()
 assert len(names)==21 and len(set(names))==21 and len(set(n.casefold() for n in names))==21 and z.testzip() is None
 for item in z.infolist():
  p=pathlib.PurePosixPath(item.filename)
  assert not p.is_absolute() and '..' not in p.parts and p.as_posix()==item.filename and not item.is_dir() and not stat.S_ISLNK(item.external_attr>>16) and not item.flag_bits&1
 sys.stdout.buffer.write(z.read('Tria-Studio.html'))
`;
  const r=spawnSync('python3',['-B','-c',code,zip],{maxBuffer:8*1024*1024,encoding:null});
  assert(r.status===0&&!r.error,'exact original ZIP member extraction failed: '+String(r.error||r.stderr));
  const html=r.stdout;verify(html,PIN.html,'immutable Studio HTML exact');
  const start=one(html,Buffer.from('<script>let wasm_bindgen;'));
  assert.equal(start,PIN.glue.offset);
  const glue=html.subarray(start,start+PIN.glue.bytes);verify(glue,PIN.glue,'literal full glue script exact');
  assert(glue.subarray(-11).toString()==='\n</script>'||glue.subarray(-9).toString()==='</script>');
  const initStart=one(html,Buffer.from("  const wasmGz = Uint8Array.from(atob('"));
  const init=html.subarray(initStart,initStart+PIN.init.bytes);verify(init,PIN.init,'literal complete original boot init exact');
  const prefix=Buffer.from("  const wasmGz = Uint8Array.from(atob('");
  const suffix=Buffer.from("'), c => c.charCodeAt(0));\n");
  assert(init.subarray(0,prefix.length).equals(prefix));
  const end=one(init,suffix);
  const base64=init.subarray(prefix.length,end).toString('ascii');
  assert(/^[A-Za-z0-9+/=]+$/.test(base64),'base64 only');
  const gz=Buffer.from(base64,'base64');assert.equal(gz.toString('base64'),base64,'canonical embedded base64');
  verify(gz,PIN.gzip,'original embedded gzip exact');
  const wasm=gunzipSync(gz,{maxOutputLength:PIN.wasm.bytes});verify(wasm,PIN.wasm,'exact original WASM');
  assert(wasm.subarray(0,8).equals(Buffer.from([0,97,115,109,1,0,0,0])));
  return {html,glue,init,initStart,hashes:{original:hash(outer),html:hash(html),glue:hash(glue),init:hash(init),gzip:hash(gz),wasm:hash(wasm)}};
}
function directShell(source) {
  // Only a test-only document shell; generated glue and exact original wasm-init
  // lines are copied byte-for-byte, including original gzip. No source rewrites.
  const pre=Buffer.from('<!doctype html><html><head><meta charset="utf-8"><title>R87 direct WebGPU diagnostic</title></head><body><canvas id="gpu" width="800" height="600"></canvas>\n');
  const boot=Buffer.from('\n<script>\n(async () => {\n  const record = state => { window.__r87Direct = state; };\n  const label = value => { if (value === null) return {kind:"null"}; if (typeof value === "string") return {kind:"string",message:value}; if (value instanceof Error) return {kind:"Error",name:value.name,message:value.message,stack:value.stack}; return {kind:typeof value}; };\n  record({phase:"wasm-init",terminal:false});\n  try {\n');
  const body=Buffer.from(`    record({phase:"studio-constructor",terminal:false});
    const studio = new wasm_bindgen.Studio(0);
    const canvas = document.getElementById("gpu");
    record({phase:"create-webgpu",terminal:false,width:canvas.width,height:canvas.height});
    const gpu = await wasm_bindgen.GpuCanvas.create_webgpu(canvas);
    // Hold both owners until browser cleanup; do not free or replace the canvas.
    window.__r87DirectOwners = {studio,gpu};
    const tier=gpu.tier(), backend=gpu.backend_label();
    record({phase:"direct-created",terminal:false,tier,backend});
    if (tier !== "webgpu" || !backend.includes("WebGPU")) throw new Error("unexpected non-WebGPU direct route "+tier+" "+backend);
    // Same authored scene and initial camera, but independent direct diagnostic
    // extent fixed to the pristine initial 800x600, not ordinary DOM resize.
    studio.update(800,600,0,0.65,0.28,1.0,-16*Math.PI/180);
    const completed=gpu.draw(studio,800,600);
    record({phase:"direct-frame",terminal:true,status:completed?"completed":"skipped",tier,backend,completed,instances:studio.instances(),draws:studio.draws(),triangles:studio.triangles(),width:canvas.width,height:canvas.height});
  } catch (e) {
    record({phase:"direct-rejected",terminal:true,previous:window.__r87Direct,error:label(e)});
    throw e; // preserve/rethrow genuine original exception; do not silence it
  }
})();
</script></body></html>
`);
  const out=Buffer.concat([pre,source.glue,boot,source.init,body]);
  assert.equal(one(out,source.glue),pre.length,'literal generated glue appears exactly once');
  assert.equal(one(out,source.init),pre.length+source.glue.length+boot.length,'literal original wasm init exactly once');
  return out;
}

// Playwright serializes this function into its init script. No external capture.
function installTrace() {
  'use strict';
  const CAP=12000, O=Object, apply=Reflect.apply, now=performance.now.bind(performance);
  const events=[], counts=Object.create(null), hooks=Object.create(null), problems=[];
  const ids=new WeakMap();let next=0, seq=0,dropped=0,truncatedStrings=0;
  function problem(place, e) {
    // No accessor or String() on external/driver objects.
    if(problems.length<128)problems.push({place,kind:e===null?'null':typeof e});
  }
  function id(object) {
    if((typeof object!=='object' || object===null)&&typeof object!=='function')return null;
    if(!ids.has(object))ids.set(object,++next);
    return ids.get(object);
  }
  function atom(x) {
    if(typeof x==='string'){if(x.length>4096){truncatedStrings++;return x.slice(0,4096);}return x;}
    return x===null||typeof x==='boolean'||(typeof x==='number'&&Number.isFinite(x))?x:undefined;
  }
  function data(obj,key) {
    // Known API dictionaries are normally own data properties. Never invoke
    // a descriptor accessor/toString/iterator to obtain observation metadata.
    if(obj===null||(typeof obj!=='object'&&typeof obj!=='function'))return undefined;
    const d=O.getOwnPropertyDescriptor(obj,key);
    return d&&O.hasOwn(d,'value')?d.value:undefined;
  }
  function primitiveFields(obj,keys) {
    const out={};
    for(const k of keys){const v=atom(data(obj,k));if(v!==undefined)out[k]=v;}
    return out;
  }
  function describe(value) {
    const p=atom(value);
    return p===undefined?{objectId:id(value),kind:typeof value}:{kind:typeof value,value:p};
  }
  function event(kind,detail={}) {
    try {
      counts[kind]=(counts[kind]||0)+1;
      const entry={seq:++seq,ms:now(),kind,...detail};
      if(events.length<CAP)events.push(entry);else dropped++;
    } catch(e){problem('event:'+kind,e);}
  }
  const textureDescriptors=new WeakMap();
  const byteLengthGetters=[];
  for(const proto of [ArrayBuffer.prototype,DataView.prototype,O.getPrototypeOf(Uint8Array.prototype)]){
    const d=O.getOwnPropertyDescriptor(proto,'byteLength');
    if(d&&typeof d.get==='function')byteLengthGetters.push(d.get);
  }
  function nativeByteLength(value) {
    for(const get of byteLengthGetters){
      try {const size=apply(get,value,[]);if(Number.isFinite(size))return size;}catch{}
    }
    return null;
  }
  const nativeThen=Promise.prototype.then;
  function observePromise(p,kind,receiverId,onFulfilled) {
    // Side reaction only. The original native promise is returned unchanged.
    // A side rejection handler affects observation/unhandled-rejection bookkeeping:
    // this trace lane is never the normative no-hook baseline.
    try {
      apply(nativeThen,p,[
        v=>{try{event(kind+':fulfilled',{receiverId,result:describe(v)});if(onFulfilled)onFulfilled(v,receiverId);}catch(e){problem(kind+':fulfilled-observer',e);}},
        e=>{try{event(kind+':rejected',{receiverId,result:describe(e)});}catch(x){problem(kind+':rejected-observer',x);}}
      ]);
    }catch(e){problem(kind+':promise-observer',e);}
  }
  function observeAdapter(adapter) {
    try {
      if(!adapter){event('adapter-info:unavailable',{reason:'null-adapter'});return;}
      const receiverId=id(adapter);
      // Read only actual documented WebIDL properties after genuine resolution.
      // No extra requestAdapterInfo()/requestDevice() or fabricated adapter labels.
      const info=adapter.info;
      const observed={};
      if(info)for(const k of ['vendor','architecture','device','description','isFallbackAdapter']){
        const v=atom(info[k]);if(v!==undefined)observed[k]=v;
      }
      const fallback=atom(adapter.isFallbackAdapter);
      if(fallback!==undefined)observed.isFallbackAdapter=fallback;
      event('adapter-info:observed',{receiverId,available:Boolean(info),details:observed});
    }catch(e){problem('adapter-info:observer',e);}
  }
  function observeGpuError(kind,receiverId,value) {
    try{
      if(value===null||value===undefined){event(kind+':detail',{receiverId,errorKind:'none'});return;}
      const message=atom(value.message);
      event(kind+':detail',{receiverId,errorId:id(value),message});
    }catch(e){problem(kind+':gpu-error-observer',e);}
  }
  function observeDevice(device) {
    try {
      if(!device)return;
      const receiverId=id(device);
      event('device-lost:observe',{receiverId});
      const lost=device.lost; // documented native WebGPU getter, separately observed after acquisition
      observePromise(lost,'device-lost',receiverId,info=>{
        try{event('device-lost:detail',{receiverId,reason:atom(info?.reason),message:atom(info?.message)});}
        catch(e){problem('device-lost:detail-observer',e);}
      });
      // A separate observational listener after acquisition: no preventDefault,
      // no replacement of wgpu's onuncapturederror, no swallowed actual errors.
      device.addEventListener('uncapturederror',e=>{
        try{observeGpuError('device-uncaptured-error',receiverId,e.error);}
        catch(x){problem('device-uncaptured-error:observer',x);}
      });
    }catch(e){problem('device-lost:install',e);}
  }
  function metadata(kind,args,value) {
    const first=args[0];
    if(kind==='GPUDevice.createTexture'){
      const detail=primitiveFields(first,['label','format','dimension','mipLevelCount','sampleCount','usage']);
      const extent=primitiveFields(data(first,'size'),['width','height','depthOrArrayLayers','0','1','2']);
      if(value&&(typeof value==='object'||typeof value==='function'))textureDescriptors.set(value,{...detail,extent});
      return {descriptor:detail,extent};
    }
    if(kind==='GPUQueue.writeTexture'){
      const texture=data(first,'texture');
      return {textureId:id(texture),texture:((texture&&(typeof texture==='object'||typeof texture==='function'))?textureDescriptors.get(texture):undefined)||null,
        target:primitiveFields(first,['mipLevel','aspect']),
        extent:primitiveFields(args[3],['width','height','depthOrArrayLayers','0','1','2']),
        layout:primitiveFields(args[2],['offset','bytesPerRow','rowsPerImage']),
        dataBytes:nativeByteLength(args[1])};
    }
    if(kind==='HTMLCanvasElement.getContext')return {contextType:atom(first)};
    if(kind==='GPUCanvasContext.configure')return {descriptor:primitiveFields(first,['format','usage','alphaMode']),deviceId:id(data(first,'device'))};
    if(kind==='GPUDevice.pushErrorScope')return {scope:atom(first)};
    if(kind==='GPUDevice.createRenderPipeline'||kind==='GPUDevice.createComputePipeline'||kind==='GPUDevice.createSampler')return {descriptor:primitiveFields(first,['label'])};
    if(kind==='GPU.requestAdapter'||kind==='GPUAdapter.requestDevice')return {descriptor:primitiveFields(first,['label','powerPreference','forceFallbackAdapter'])};
    return {};
  }
  function wrap(ctor,key,isPromise=false,onFulfilled=null) {
    const kind=ctor+'.'+key;
    try {
      const C=globalThis[ctor], proto=C&&C.prototype;
      if(!proto){hooks[kind]='constructor-unavailable';return;}
      const d=O.getOwnPropertyDescriptor(proto,key);
      if(!d||typeof d.value!=='function'){hooks[kind]='own-method-unavailable';return;}
      const original=d.value;
      function wrapped(...args) {
        // Native receiver, original argument values, exact return value and exact
        // thrown object. Before the call only a bounded identity/time marker; no
        // descriptor/argument observations until the original operation returns.
        try{event(kind+':enter',{receiverId:id(this)});}catch(e){problem(kind+':entry-observer',e);}
        let value;
        try {value=apply(original,this,args);}
        catch(e){
          try{event(kind+':throw',{receiverId:id(this),error:describe(e)});}catch(x){problem(kind+':throw-observer',x);}
          throw e;
        }
        try{
          const receiverId=id(this);
          event(kind+':returned',{receiverId,result:describe(value),metadata:metadata(kind,args,value)});
          if(isPromise)observePromise(value,kind,receiverId,onFulfilled);
        }catch(e){problem(kind+':return-observer',e);}
        return value;
      }
      O.defineProperty(proto,key,{...d,value:wrapped});
      hooks[kind]=O.getOwnPropertyDescriptor(proto,key).value===wrapped?'installed':'verification-failed';
    }catch(e){hooks[kind]='install-failed';problem(kind+':install',e);}
  }
  // Do not read navigator.gpu during installation (can start an early probe).
  wrap('GPU','requestAdapter',true,observeAdapter);
  wrap('GPUAdapter','requestDevice',true,observeDevice);
  wrap('GPUDevice','pushErrorScope');
  wrap('GPUDevice','popErrorScope',true,(v,receiverId)=>observeGpuError('GPUDevice.popErrorScope',receiverId,v));
  wrap('GPUDevice','createRenderPipeline');
  wrap('GPUDevice','createComputePipeline');
  wrap('GPUDevice','createSampler');
  wrap('GPUDevice','createTexture');
  wrap('GPUDevice','destroy');
  wrap('GPUQueue','writeTexture');
  wrap('HTMLCanvasElement','getContext');
  wrap('GPUCanvasContext','configure');
  wrap('GPUCanvasContext','unconfigure');
  globalThis.addEventListener('error',e=>{
    // Do not call preventDefault or stop propagation. Playwright retains full stack.
    try{event('window:error',{message:atom(e.message)});}catch(x){problem('window-error-observer',x);}
  });
  globalThis.addEventListener('unhandledrejection',e=>{
    try{event('window:unhandledrejection',{reason:describe(e.reason)});}catch(x){problem('window-unhandled-observer',x);}
  });
  O.defineProperty(globalThis,'__r87TraceSnapshot',{value:()=>({hooks:{...hooks},counts:{...counts},events:events.slice(),dropped,truncatedStrings,problems:problems.slice(),scope:'side reactions can perturb scheduling and unhandled-rejection bookkeeping; not normative baseline'}),configurable:false,writable:false});
}
function serve(bytes,route) {
  const requests=[];let dropped=0,urlTruncated=0;
  return new Promise((res,rej)=>{
    const server=http.createServer((req,reply)=>{
      if(requests.length<1000){if((req.url??'').length>8192)urlTruncated++;requests.push({method:req.method,url:req.url?.slice(0,8192)});}else dropped++;
      if(req.method==='GET'&&req.url===route) {
        reply.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Content-Length':bytes.length,'Cache-Control':'no-store'});
        reply.end(bytes);
      } else if(req.method==='GET'&&req.url==='/favicon.ico'){reply.writeHead(204);reply.end();}
      else {reply.writeHead(404);reply.end();}
    });
    server.once('error',rej);server.listen(0,'127.0.0.1',()=>res({server,requests,dropped:()=>dropped,urlTruncated:()=>urlTruncated,url:'http://127.0.0.1:'+server.address().port+route}));
  });
}
function boundedText(x,limit=65536) {
  return typeof x==='string'?{text:x.slice(0,limit),fullChars:x.length,truncated:x.length>limit}:null;
}
function errInfo(e) {
  return e instanceof Error?{kind:'Error',name:boundedText(e.name),message:boundedText(e.message),stack:boundedText(e.stack)}:{kind:typeof e,message:boundedText(e)};
}
function json(p,v){fs.writeFileSync(p,JSON.stringify(v,null,2)+'\n',{flag:'wx'});}
function archive(out) {
  const members=fs.readdirSync(out).sort();
  assert(members.every(n=>/^[a-zA-Z0-9_.-]+$/.test(n)&&fs.lstatSync(path.join(out,n)).isFile()));
  const sums=members.map(n=>hash(fs.readFileSync(path.join(out,n))).sha256+'  ./'+n+'\n').join('');
  fs.writeFileSync(path.join(out,'SHA256SUMS'),sums,{flag:'wx'});
  const target=out+'.zip';assert(!fs.existsSync(target));
  const code=`
import pathlib,sys,zipfile,hashlib
p=pathlib.Path(sys.argv[1]);q=pathlib.Path(sys.argv[2]);entries=sorted(p.iterdir(),key=lambda v:v.name)
assert all(e.is_file() and not e.is_symlink() for e in entries)
with zipfile.ZipFile(q,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for e in entries:z.write(e,e.name)
with zipfile.ZipFile(q) as z:
 assert z.testzip() is None and z.namelist()==[e.name for e in entries]
 for e in entries:assert z.read(e.name)==e.read_bytes()
`;
  const r=spawnSync('python3',['-B','-c',code,out,target],{encoding:'utf8'});
  assert(r.status===0&&!r.error,'diagnostic archive failed: '+String(r.error||r.stderr));
  return {archive:target,...hash(fs.readFileSync(target)),members:members.length+1};
}
async function main() {
  const args=cli(process.argv.slice(2));
  // Fail before any browser work on a different host class/tool/browser.
  assert(process.platform==='darwin'&&process.arch==='arm64','requires actual macOS arm64 WebKit host');
  const packageVersion=require('playwright/package.json').version;
  const coreDir=path.dirname(require.resolve('playwright-core/package.json'));
  const build=JSON.parse(fs.readFileSync(path.join(coreDir,'browsers.json'),'utf8')).browsers.find(b=>b.name==='webkit');
  assert(packageVersion===PIN.playwright&&String(build.revision)===PIN.webkitRevision&&build.browserVersion===PIN.webkitBuildVersion,'exact Playwright/WebKit manifest');
  const {webkit}=require('playwright');
  const executable=webkit.executablePath();assert(executable.includes('webkit-'+PIN.webkitRevision),'exact matching WebKit executable revision path');
  const source=readOriginal(args.zip);
  const direct=args.mode.startsWith('direct-'),trace=args.mode.endsWith('-trace');
  const bytes=direct?directShell(source):source.html;
  const parent=path.join(__dirname,'evidence');fs.mkdirSync(parent,{recursive:true});
  const out=path.join(parent,args.name);fs.mkdirSync(out,{recursive:false}); // never overwrite
  if(direct)fs.writeFileSync(path.join(out,'direct.html'),bytes,{flag:'wx'});
  const scriptHash=hash(fs.readFileSync(__filename));
  json(path.join(out,'source.json'),{pin:PIN,diagnosticScript:scriptHash,observed:source.hashes,initOffset:source.initStart,served:hash(bytes),mode:args.mode,directShell:direct,
    exactFullHtml:!direct,literalOriginalGlueAndInit:direct,scope:'diagnostic only; ordinary full smoke separate; no source edit'});
  const report={schema:'tria-r87-macos-webkit-diagnostic-v1',mode:args.mode,trace,diagnosticScript:scriptHash,host:{platform:process.platform,arch:process.arch,release:os.release(),cpus:os.cpus()[0]?.model,node:process.version,ImageOS:process.env.ImageOS??null,ImageVersion:process.env.ImageVersion??null,playwright:packageVersion,webkitManifest:build,executable},
    hostImageMatch:process.env.ImageVersion===PIN.runnerImageVersion&&['macos26','macos-26','macos-26-arm64'].includes(process.env.ImageOS)?'MATCH':'UNVERIFIED_OR_DIFFERENT',
    launch:{headless:true,args:[],viewport:{width:1360,height:840},reducedMotion:'reduce'},firstReadinessLimitMs:READY_LIMIT_MS,postReadyObservationMs:AFTER_READY_MS,
    errors:[],errorRecordsDropped:0,console:[],consoleRecordsDropped:0,consoleTextTruncated:0,networkBlocked:[],networkBlockRecordsDropped:0,failure:null,observation:null,snapshot:null,traceSnapshot:null,scope:'One genuine mode, fresh browser process. All modes have the same local-only network intercept and Playwright listeners; baseline means no page-side phase hooks. Intercept may affect timing; observational time only, no hardware ranking or resolution claim.'};
  let browser,context,page,local;const networkCap=1000,consoleCap=500,errorCap=256;
  const recordError=value=>{if(report.errors.length<errorCap)report.errors.push(value);else report.errorRecordsDropped++;};
  try {
    const route=direct?'/direct.html':'/Tria-Studio.html';
    local=await serve(bytes,route);
    browser=await webkit.launch({headless:true,args:[]});
    report.host.webkitVersion=browser.version();
    report.host.webkitRuntimeVersionLabel=report.host.webkitVersion===PIN.webkitBuildVersion?'MATCH':'DIFFERENT_LABEL';
    context=await browser.newContext({viewport:{width:1360,height:840},reducedMotion:'reduce'});
    // Artifact contains no external dependencies; avoid all network other than local exact source.
    await context.route('**/*',async r=>{
      const url=r.request().url(), target=local.url;
      if(r.request().method()==='GET'&&(url===target||url===new URL('/favicon.ico',target).href||/^(?:about:|data:|blob:)/.test(url))){await r.continue();return;}
      if(report.networkBlocked.length<networkCap)report.networkBlocked.push({url:boundedText(url,8192),method:r.request().method()});else report.networkBlockRecordsDropped++;
      await r.abort();
    });
    page=await context.newPage();
    page.on('pageerror',e=>{recordError(errInfo(e));});
    page.on('console',m=>{
      if(m.type()==='error')recordError({kind:'console-error',message:boundedText(m.text())});
      if(report.console.length<consoleCap){const text=boundedText(m.text(),2000);if(text.truncated)report.consoleTextTruncated++;report.console.push({type:m.type(),...text});}else report.consoleRecordsDropped++;
    });
    if(trace)await page.addInitScript(installTrace);
    await page.goto(local.url+(args.mode==='gl2-baseline'?'#webgl2':''),{waitUntil:'domcontentloaded',timeout:READY_LIMIT_MS});
    if(direct){
      await page.waitForFunction(()=>globalThis.__r87Direct?.terminal===true,{},{timeout:READY_LIMIT_MS});
      report.observation=await page.evaluate(()=>globalThis.__r87Direct);
    }else{
      // Do not replace ordinary boot or force successful GPU labels. A genuine
      // completed scene is observed independently from any recorded pageerror.
      await page.waitForFunction(()=>{
        const label=document.getElementById('backend')?.textContent?.trim()||'';
        const canvas=document.getElementById(label.startsWith('CPU')?'cpu':'gpu');
        return /^(WebGPU|WebGL2|CPU)/.test(label)&&document.getElementById('instances')?.textContent?.trim()==='16'&&canvas&&!canvas.hidden&&canvas.dataset.renderedScene==='0'&&Number(canvas.dataset.renderSerial)>0;
      },{},{timeout:READY_LIMIT_MS});
      report.observation=await page.evaluate(()=>{
        const text=Object.fromEntries(['backend','instances','draw','tri','name','notice'].map(k=>[k,document.getElementById(k)?.textContent?.trim()??null]));
        const canvas=document.getElementById(text.backend?.startsWith('CPU')?'cpu':'gpu');
        return {...text,canvas:canvas?{id:canvas.id,width:canvas.width,height:canvas.height,hidden:canvas.hidden,renderedScene:canvas.dataset.renderedScene??null,renderSerial:canvas.dataset.renderSerial??null,visible:canvas.getBoundingClientRect().width>0&&canvas.getBoundingClientRect().height>0}:null};
      });
    }
    // Capture late callback failures, including timeout-loser work. This waiting
    // window is evidence collection only and cannot make an error successful.
    await page.waitForTimeout(AFTER_READY_MS);
  }catch(e){report.failure=errInfo(e);}
  finally {
    if(page){
      try{
        report.snapshot=await page.evaluate(()=>({
          url:location.href,navigatorGpuPresent:'gpu' in navigator,visibility:document.visibilityState,physical:{width:devicePixelRatio*innerWidth,height:devicePixelRatio*innerHeight},
          direct:globalThis.__r87Direct??null,
          ordinary:document.getElementById('backend')?Object.fromEntries(['backend','instances','draw','tri','name','notice','engine'].map(k=>{const x=document.getElementById(k);return[k,x?.value??x?.textContent?.trim()??null]})):null,
          canvas:[...document.querySelectorAll('canvas')].map(c=>({id:c.id,width:c.width,height:c.height,hidden:c.hidden,renderedScene:c.dataset.renderedScene??null,renderSerial:c.dataset.renderSerial??null}))
        }));
      }catch(e){report.snapshotError=errInfo(e);}
      try{await page.screenshot({path:path.join(out,'observed.png'),timeout:15000,fullPage:true});}catch(e){report.screenshotError=errInfo(e);}
      if(trace){
        try{report.traceSnapshot=await page.evaluate(()=>typeof globalThis.__r87TraceSnapshot==='function'?globalThis.__r87TraceSnapshot():null);}
        catch(e){report.traceSnapshotError=errInfo(e);}
      }
    }
    if(local){report.servedRequests=local.requests;report.servedRequestRecordsDropped=local.dropped();report.servedRequestUrlTruncated=local.urlTruncated();}
    // Snapshot before cleanup is normative; teardown errors kept separately
    // rather than conflated with initialization errors.
    const beforeCleanup=report.errors.length+report.errorRecordsDropped;
    try{if(context)await context.close();}catch(e){report.contextCloseError=errInfo(e);}
    try{if(browser)await browser.close();}catch(e){report.browserCloseError=errInfo(e);}
    if(local)await new Promise(res=>local.server.close(res));
    report.beforeCleanupErrorCount=beforeCleanup;
    report.teardownErrorCount=report.errors.length+report.errorRecordsDropped-beforeCleanup;
    const o=report.observation;
    if(direct){
      report.observedRoute=o?.tier??null;report.observedCompleted=o?.status==='completed'&&o?.tier==='webgpu'&&o?.completed===true&&o?.instances>0&&o?.draws>0;
    }else{
      report.observedRoute=o?.backend??null;
      const expected=args.mode==='gl2-baseline'?/^WebGL2/:/^(WebGPU|WebGL2)/;
      report.observedCompleted=Boolean(o&&expected.test(o.backend)&&o.name==='glTF PBR Gallery'&&o.instances==='16'&&o.draw==='16'&&Number(o.tri?.replaceAll(',',''))===36552&&o.canvas?.id==='gpu'&&o.canvas.visible===true&&!o.canvas.hidden&&o.canvas.renderedScene==='0'&&Number(o.canvas.renderSerial)>0);
    }
    report.cleanObservation=Boolean(report.observedCompleted&&!report.failure&&!report.errors.length&&!report.errorRecordsDropped&&!report.networkBlocked.length&&!report.networkBlockRecordsDropped&&!report.servedRequestRecordsDropped&&!report.servedRequestUrlTruncated&&!report.snapshotError&&!report.screenshotError&&!report.contextCloseError&&!report.browserCloseError);
    // A trace missing important methods or truncated observations is not a
    // complete causal witness; preserve its output but classify separately.
    if(trace){
      const t=report.traceSnapshot;
      const required=['GPU.requestAdapter','GPUAdapter.requestDevice','GPUDevice.pushErrorScope','GPUDevice.popErrorScope','GPUDevice.createRenderPipeline','GPUDevice.createComputePipeline','GPUDevice.createSampler','GPUDevice.createTexture','GPUDevice.destroy','GPUQueue.writeTexture','HTMLCanvasElement.getContext','GPUCanvasContext.configure','GPUCanvasContext.unconfigure'];
      report.traceComplete=Boolean(t&&required.every(k=>t.hooks[k]==='installed')&&t.dropped===0&&t.truncatedStrings===0&&t.problems.length===0&&!report.traceSnapshotError);
    }else report.traceComplete=null;
    report.disposition=report.cleanObservation?trace?'CLEAN_TRACED_DIAGNOSTIC':'CLEAN_BASELINE_DIAGNOSTIC':'NONCLEAN_OR_INCONCLUSIVE_DIAGNOSTIC';
    if(trace&&!report.traceComplete)report.disposition+=':TRACE_INCOMPLETE';
    if(report.hostImageMatch!=='MATCH')report.disposition+=':RUNNER_IMAGE_UNVERIFIED_OR_DIFFERENT';
    if(report.host.webkitRuntimeVersionLabel!=='MATCH')report.disposition+=':WEBKIT_RUNTIME_VERSION_LABEL_DIFFERENT_OR_UNAVAILABLE';
    json(path.join(out,'diagnostic.json'),report);
    const receipt=archive(out);
    console.log(JSON.stringify({mode:args.mode,disposition:report.disposition,observedRoute:report.observedRoute,observedCompleted:report.observedCompleted,pageErrors:report.errors.length,traceComplete:report.traceComplete,...receipt}));
    if(!report.cleanObservation||(trace&&!report.traceComplete)||report.hostImageMatch!=='MATCH'||report.host.webkitRuntimeVersionLabel!=='MATCH')process.exitCode=2;
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
