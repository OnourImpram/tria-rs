'use strict';
// Frozen deterministic ownership regression of the actual inline Studio code.
// No browser, no GPU, no synthetic production implementation, no real timer.
const test=require('node:test'),assert=require('node:assert/strict');
const {readFileSync,statSync}=require('node:fs');
const {resolve}=require('node:path');
const {createHash}=require('node:crypto');
const vm=require('node:vm');
const root=resolve(process.env.TRIA_R101_SOURCE_ROOT||resolve(__dirname,'../..'));
const file=resolve(root,'apps/studio/index.html');
assert(statSync(file).isFile(),'expected actual Studio template');
const html=readFileSync(file,'utf8');
const begin='function resetGpuCanvas() {',end='let lastTelemetry = null;';
assert.equal(html.split(begin).length,2);assert.equal(html.split(end).length,2);
const block=html.slice(html.indexOf(begin),html.indexOf(end));
assert(block.includes('async function acquireGpu(')&&block.includes('function useCpuOnly('));
const digest=x=>createHash('sha256').update(x).digest('hex');
console.log('R101_ACQUIRE_SOURCE '+JSON.stringify({htmlSha256:digest(html),blockSha256:digest(block)}));
const flush=async()=>{for(let i=0;i<24;i++)await Promise.resolve()};
const view=o=>JSON.stringify(o);
async function finish(p){
  let done=false,value,error;
  p.then(v=>{done=true;value=v},e=>{done=true;error=e});
  await flush();
  assert(done,'bounded acquisition must have settled');
  if(error!==undefined)throw error;
  return value;
}
function harness(){
  let clock=0,nextTimer=0,current,canvasId=0,ownerId=0;
  const attempts=[],notices=[],timers=new Map(),timerTrace=[];
  class Canvas {
    constructor(){this.connected=false;this.id='gpu';this.tag=++canvasId;this.listeners=Object.create(null)}
    cloneNode(){return new Canvas()}
    replaceWith(c){assert.equal(current,this);this.connected=false;current=c;c.connected=true;}
    addEventListener(name,fn){assert(!this.listeners[name]);this.listeners[name]=fn;}
  }
  current=new Canvas();current.connected=true;
  const engine={value:'auto',options:[{disabled:false,textContent:'initial'}]};
  const start=(route,canvas)=>{
    assert(attempts.length<5,'unexpected repeated initialization');
    let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b});
    const owner={id:++ownerId,route,canvas,freeCalls:0,
      free(){this.freeCalls++;assert.equal(this.freeCalls,1,'wrapper freed twice');},
      backend_label(){return route==='gpu'?'WebGPU · 4× MSAA':'WebGL2 · GLES HDR'}};
    attempts.push({route,canvas,owner,resolve,reject,promise,started:clock});return promise;
  };
  const s={gpu:null,gpuLabel:'GPU',gpuState:'Init',gpuGen:0,dirty:false,forcedWebGl2:false,forcedCpu:false,navigator:{gpu:{}},
    wasm_bindgen:{GpuCanvas:{create_webgpu:c=>start('gpu',c),create_webgl2:c=>start('gl',c)}},
    $:id=>id==='gpu'?current:id==='engine'?engine:null,fmtErr:e=>String(e?.message??e),signal:msg=>notices.push(msg),
    setTimeout:(fn,ms)=>{assert(Number.isFinite(ms)&&ms>=0);const id=++nextTimer;
      timers.set(id,{at:clock+ms,fn});timerTrace.push({kind:'scheduled',at:clock,id,ms});return id;},
    clearTimeout:id=>{if(timers.delete(id))timerTrace.push({kind:'cleared',at:clock,id});}};
  vm.createContext(s);vm.runInContext(block,s,{filename:'actual-studio-acquire.js'});
  const advance=async delta=>{
    const end=clock+delta;let count=0;
    for(;;){
      const next=[...timers].filter(([,v])=>v.at<=end).sort((a,b)=>a[1].at-b[1].at||a[0]-b[0])[0];
      if(!next)break;assert(++count<=12,'bounded fake timer schedule exceeded');
      const [id,t]=next;clock=t.at;timers.delete(id);timerTrace.push({kind:'fired',at:clock,id});
      t.fn();await flush();
    }
    clock=end;await flush();
  };
  const complete=i=>attempts[i].resolve(attempts[i].owner);
  const routes=()=>attempts.map(a=>a.route);
  const state=()=>({gen:s.gpuGen,gpuState:s.gpuState,engine:engine.value,autoDisabled:engine.options[0].disabled,
    autoLabel:engine.options[0].textContent,gpuLabel:s.gpuLabel,activeOwner:s.gpu?.id??null,
    activeCanvas:s.gpu?.canvas.tag??null,currentCanvas:current.tag,
    activeConnected:s.gpu?.canvas.connected??null,currentConnected:current.connected,dirty:s.dirty,notices:[...notices]});
  return {s,attempts,notices,timers,timerTrace,routes,advance,complete,state,get current(){return current}};
}
function emit(id,data){
  console.log('R101_ACQUIRE '+JSON.stringify({id,...data}));
  return data;
}
function ready(h,i,route){
  assert.equal(h.s.gpu,h.attempts[i].owner);assert.equal(h.s.gpuState,'Ready');assert.equal(h.s.gpuLabel,route);
  assert.equal(h.state().activeConnected,true);assert.equal(h.state().currentConnected,true);
  assert.equal(h.state().activeCanvas,h.state().currentCanvas);
  assert.equal(h.state().engine,'auto');assert.equal(h.state().autoDisabled,false);assert.equal(h.state().autoLabel,route);
  assert.equal(h.s.dirty,true);assert.deepEqual(h.notices,[]);
}
function cpu(h,notice){
  assert.equal(h.s.gpu,null);assert.equal(h.state().gpuState,'Failed');assert.equal(h.state().engine,'cpu');
  assert.equal(h.state().autoDisabled,true);assert.equal(h.state().dirty,true);
  assert.deepEqual(h.notices,[notice]);
}
const GPU='WebGPU · 4× MSAA',GL='WebGL2 · GLES HDR';
test('R101_REQUIRED late-webgpu-after-gl2',async()=>{
  const h=harness(),p=h.s.acquireGpu();
  assert.deepEqual(h.routes(),['gpu']);await h.advance(7999);assert.deepEqual(h.routes(),['gpu']);
  await h.advance(1);assert.deepEqual(h.routes(),['gpu','gl']);assert.equal(h.attempts[1].started,8000);
  h.complete(1);assert.equal(await finish(p),true);ready(h,1,GL);
  const before=h.state();h.complete(0);await flush();
  const v=emit('late-webgpu-after-gl2',{routes:h.routes(),fallbackAt:h.attempts[1].started,abandonedFree:h.attempts[0].owner.freeCalls,
    activeFree:h.attempts[1].owner.freeCalls,activeConnected:h.state().activeConnected,
    stateStable:view(before)===view(h.state()),pendingTimers:h.timers.size});
  assert.deepEqual(v,{routes:['gpu','gl'],fallbackAt:8000,abandonedFree:1,activeFree:0,activeConnected:true,stateStable:true,pendingTimers:0});
});
test('R101_REQUIRED late-webgl2-after-cpu',async()=>{
  const h=harness(),p=h.s.acquireGpu(true);
  assert.deepEqual(h.routes(),['gl']);await h.advance(7999);assert.equal(h.s.gpuState,'Rebuilding');
  await h.advance(1);assert.equal(await finish(p),false);
  const notice='GPU unavailable; running real Rust/WASM CPU renderer. WebGL2 init timeout';cpu(h,notice);
  const before=h.state();h.complete(0);await flush();cpu(h,notice);
  const v=emit('late-webgl2-after-cpu',{routes:h.routes(),abandonedFree:h.attempts[0].owner.freeCalls,
    stateStable:view(before)===view(h.state()),engine:h.state().engine,autoDisabled:h.state().autoDisabled,
    notices:h.notices,pendingTimers:h.timers.size});
  assert.deepEqual(v,{routes:['gl'],abandonedFree:1,stateStable:true,engine:'cpu',autoDisabled:true,notices:[notice],pendingTimers:0});
});
async function stale(kind){
  const h=harness(),old=h.s.acquireGpu(),fresh=h.s.acquireGpu();
  assert.deepEqual(h.routes(),['gpu','gpu']);
  h.complete(1);assert.equal(await finish(fresh),true);ready(h,1,GPU);
  const before=h.state(),active=h.current;
  if(kind==='reject'){h.attempts[0].reject(Error('stale create failure'));await flush();}
  else{await h.advance(8000);}
  // Historical source wrongly starts a third fallback. Finish only that
  // observed attempt so the old gate terminates; never initiate it ourselves.
  if(h.attempts.length===3)h.complete(2);
  assert.equal(await finish(old),false);
  const v=emit('stale-generation-'+kind,{routes:h.routes(),obsoleteFallbackCalls:h.attempts.filter(a=>a.route==='gl').length,
    activeCanvasStillCurrent:h.current===active,activeCanvasConnected:active.connected,
    obsoleteFree:h.attempts[2]?.owner.freeCalls??0,activeFree:h.attempts[1].owner.freeCalls,
    stateStable:view(before)===view(h.state()),pendingTimers:h.timers.size});
  assert.deepEqual(v,{routes:['gpu','gpu'],obsoleteFallbackCalls:0,activeCanvasStillCurrent:true,
    activeCanvasConnected:true,obsoleteFree:0,activeFree:0,stateStable:true,pendingTimers:0});
}
test('R101_REQUIRED stale-generation-reject',()=>stale('reject'));
test('R101_REQUIRED stale-generation-timeout',()=>stale('timeout'));
test('R101_REQUIRED settled-create-timers-cleared',async()=>{
  const a=harness(),p=a.s.acquireGpu();await a.advance(7999);a.complete(0);
  assert.equal(await finish(p),true);ready(a,0,GPU);const successPending=a.timers.size;
  const b=harness(),q=b.s.acquireGpu();b.attempts[0].reject(Error('early rejection'));await flush();
  assert.deepEqual(b.routes(),['gpu','gl']);b.complete(1);assert.equal(await finish(q),true);ready(b,1,GL);
  const rejectionFallbackPending=b.timers.size;
  const c=harness(),r=c.s.acquireGpu(true);c.attempts[0].reject(Error('forced rejection'));assert.equal(await finish(r),false);
  cpu(c,'GPU unavailable; running real Rust/WASM CPU renderer. forced rejection');
  const v=emit('settled-create-timers-cleared',{successPending,rejectionFallbackPending,terminalRejectionPending:c.timers.size,
    successCleared:a.timerTrace.filter(t=>t.kind==='cleared').length,
    fallbackCleared:b.timerTrace.filter(t=>t.kind==='cleared').length,
    terminalCleared:c.timerTrace.filter(t=>t.kind==='cleared').length});
  assert.deepEqual(v,{successPending:0,rejectionFallbackPending:0,terminalRejectionPending:0,successCleared:1,fallbackCleared:2,terminalCleared:1});
});
test('R101_POSITIVE timely-webgpu-success',async()=>{
  const h=harness(),p=h.s.acquireGpu();h.complete(0);assert.equal(await finish(p),true);ready(h,0,GPU);
  const v=emit('timely-webgpu-success',{routes:h.routes(),activeFree:h.attempts[0].owner.freeCalls,activeConnected:h.state().activeConnected,
    engine:h.state().engine,backend:h.s.gpuLabel});
  assert.deepEqual(v,{routes:['gpu'],activeFree:0,activeConnected:true,engine:'auto',backend:GPU});
});
test('R101_POSITIVE timely-forced-webgl2-success',async()=>{
  const h=harness(),p=h.s.acquireGpu(true);h.complete(0);assert.equal(await finish(p),true);ready(h,0,GL);
  const v=emit('timely-forced-webgl2-success',{routes:h.routes(),activeFree:h.attempts[0].owner.freeCalls,activeConnected:h.state().activeConnected,
    engine:h.state().engine,backend:h.s.gpuLabel});
  assert.deepEqual(v,{routes:['gl'],activeFree:0,activeConnected:true,engine:'auto',backend:GL});
});
test('R101_POSITIVE timely-rejection-falls-back',async()=>{
  const h=harness(),p=h.s.acquireGpu();h.attempts[0].reject(Error('early WebGPU rejection'));await flush();h.complete(1);
  assert.equal(await finish(p),true);ready(h,1,GL);
  const v=emit('timely-rejection-falls-back',{routes:h.routes(),activeFree:h.attempts[1].owner.freeCalls,
    activeConnected:h.state().activeConnected,backend:h.s.gpuLabel,notices:h.notices});
  assert.deepEqual(v,{routes:['gpu','gl'],activeFree:0,activeConnected:true,backend:GL,notices:[]});
});
test('R101_POSITIVE dual-rejection-cpu',async()=>{
  const h=harness(),p=h.s.acquireGpu();h.attempts[0].reject(Error('first rejection'));await flush();
  h.attempts[1].reject(Error('second rejection'));assert.equal(await finish(p),false);
  const notice='GPU unavailable; running real Rust/WASM CPU renderer. first rejection; WebGL2: second rejection';cpu(h,notice);
  const v=emit('dual-rejection-cpu',{routes:h.routes(),engine:h.state().engine,autoDisabled:h.state().autoDisabled,notices:h.notices});
  assert.deepEqual(v,{routes:['gpu','gl'],engine:'cpu',autoDisabled:true,notices:[notice]});
});
test('R101_POSITIVE timely-stale-completion-freed',async()=>{
  const h=harness(),old=h.s.acquireGpu(),fresh=h.s.acquireGpu();h.complete(1);
  assert.equal(await finish(fresh),true);ready(h,1,GPU);const before=h.state();
  h.complete(0);assert.equal(await finish(old),false);ready(h,1,GPU);
  const v=emit('timely-stale-completion-freed',{routes:h.routes(),abandonedFree:h.attempts[0].owner.freeCalls,
    activeFree:h.attempts[1].owner.freeCalls,activeConnected:h.state().activeConnected,stateStable:view(before)===view(h.state())});
  assert.deepEqual(v,{routes:['gpu','gpu'],abandonedFree:1,activeFree:0,activeConnected:true,stateStable:true});
});
test('R101_POSITIVE late-rejection-no-state-and-exact-deadline',async()=>{
  const h=harness(),p=h.s.acquireGpu();
  await h.advance(7999);assert.deepEqual(h.routes(),['gpu']);assert.equal(h.s.gpuState,'Rebuilding');
  await h.advance(1);assert.deepEqual(h.routes(),['gpu','gl']);assert.equal(h.attempts[1].started,8000);
  h.complete(1);assert.equal(await finish(p),true);ready(h,1,GL);
  const before=h.state(),unhandled=[];const onUnhandled=e=>unhandled.push(String(e));
  process.on('unhandledRejection',onUnhandled);
  try{
    h.attempts[0].reject(Error('late rejection after timeout'));await flush();
    // Let Node's actual unhandled rejection delivery run; no time delay or GPU.
    await new Promise(setImmediate);
  }finally{process.off('unhandledRejection',onUnhandled)}
  const v=emit('late-rejection-no-state-and-exact-deadline',{routes:h.routes(),fallbackAt:h.attempts[1].started,stateStable:view(before)===view(h.state()),
    activeFree:h.attempts[1].owner.freeCalls,activeConnected:h.state().activeConnected,unhandled});
  assert.deepEqual(v,{routes:['gpu','gl'],fallbackAt:8000,stateStable:true,activeFree:0,activeConnected:true,unhandled:[]});
});
