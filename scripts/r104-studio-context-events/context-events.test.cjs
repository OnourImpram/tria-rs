'use strict';
// Frozen R104 Studio context-event ownership regression. Reads the literal
// current inline handler block; EventTarget is real Node DOM-style dispatch,
// while canvas ownership, asynchronous constructors, and timers are controlled.
// These observations are not a browser, trusted hardware event, or GPU claim.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const vm=require('node:vm');
const source=path.resolve(process.env.TRIA_R104_STUDIO_SOURCE||path.join(__dirname,'../../apps/studio/index.html'));
const html=fs.readFileSync(source,'utf8');
const begin='function resetGpuCanvas() {',end='let lastTelemetry = null;';
assert.equal(html.split(begin).length,2);assert.equal(html.split(end).length,2);
const block=html.slice(html.indexOf(begin),html.indexOf(end));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
console.log('R104_CONTEXT_SOURCE '+JSON.stringify({htmlSha256:sha(html),blockSha256:sha(block)}));
const GL='WebGL2 · GLES';
const GPU='WebGPU · 4× MSAA';
const LOST='WebGL2 context lost; temporarily rendering on CPU/WASM while waiting for restore.';
const flush=async()=>{for(let i=0;i<24;i++)await Promise.resolve()};
const exact=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
async function settled(p){
  let done=false,result,error;
  p.then(v=>{done=true;result=v},e=>{done=true;error=e});
  await flush();
  assert(done,'controlled constructor promise did not settle');
  if(error!==undefined)throw error;
  return result;
}
function make(){
  let serial=0,current,timerId=0;
  const attempts=[],timers=new Map(),notices=[];
  class Canvas extends EventTarget {
    constructor(){super();this.id='gpu';this.isConnected=false;this.serial=++serial;}
    cloneNode(){return new Canvas();}
    replaceWith(next){assert.equal(this,current);this.isConnected=false;current=next;next.isConnected=true;}
  }
  current=new Canvas();current.isConnected=true;
  const engine={value:'auto',options:[{textContent:'initial',disabled:false}]};
  const create=(route,canvas)=>{
    assert.equal(canvas,current);assert(canvas.isConnected);assert(attempts.length<5,'unexpected acquisition loop');
    let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b});
    const owner={id:attempts.length+1,canvas,route,freeCalls:0,
      free(){assert.equal(++this.freeCalls,1,'wrapper freed twice');},
      backend_label(){return route==='webgl2'?GL:GPU;}};
    attempts.push({route,owner,resolve,reject});return promise;
  };
  const s={gpu:null,gpuState:'Init',gpuGen:0,gpuLabel:'GPU',dirty:false,
    forcedCpu:false,forcedWebGl2:false,navigator:{gpu:{}},
    $:id=>id==='gpu'?current:id==='engine'?engine:null,
    wasm_bindgen:{GpuCanvas:{create_webgpu:c=>create('webgpu',c),create_webgl2:c=>create('webgl2',c)}},
    fmtErr:e=>String(e?.message??e),signal:x=>notices.push(x),
    setTimeout:(f,ms)=>{assert.equal(ms,8000);const id=++timerId;timers.set(id,f);return id;},
    clearTimeout:id=>{timers.delete(id);}};
  vm.createContext(s);vm.runInContext(block,s,{filename:'actual-studio-context-event-handlers.js'});
  const state=()=>({gen:s.gpuGen,state:s.gpuState,active:s.gpu?.id??null,
    activeCanvas:s.gpu?.canvas.serial??null,currentCanvas:current.serial,
    activeConnected:s.gpu?.canvas.isConnected??null,engine:engine.value,
    autoDisabled:engine.options[0].disabled,label:s.gpuLabel,dirty:s.dirty,
    notices:[...notices],routes:attempts.map(a=>a.route),frees:attempts.map(a=>a.owner.freeCalls)});
  const deliver=(canvas,type)=>{
    const event=new Event(type,{cancelable:type==='webglcontextlost'});
    assert.equal(event.isTrusted,false);
    const connectedBefore=canvas.isConnected,currentBefore=canvas===current;
    const dispatch=canvas.dispatchEvent(event);
    return {type,target:canvas.serial,connectedBefore,currentBefore,
      connectedAfter:canvas.isConnected,currentAfter:canvas===current,
      trusted:event.isTrusted,cancelable:event.cancelable,prevented:event.defaultPrevented,dispatch};
  };
  const complete=i=>attempts[i].resolve(attempts[i].owner);
  const ready=async(forceGL=true)=>{
    const i=attempts.length,p=s.acquireGpu(forceGL);assert.equal(attempts.length,i+1);
    complete(i);assert.equal(await settled(p),true);
    assert.equal(s.gpu,attempts[i].owner);assert.equal(s.gpu.canvas,current);assert(current.isConnected);
    return current;
  };
  return {s,attempts,timers,state,deliver,complete,ready,get current(){return current;}};
}
function emit(id,row){console.log('R104_CONTEXT '+JSON.stringify({id,...row}));return row;}
function same(h,before,event){
  assert(!event.connectedBefore&&!event.currentBefore&&!event.connectedAfter&&!event.currentAfter,'controlled event must originate on a detached canvas');
  assert(!event.trusted);
  return {event,stateStable:exact(h.state(),before),before,after:h.state(),pendingTimers:h.timers.size};
}
test('R104_REQUIRED detached loss cannot retire current owner',async()=>{
  const h=make(),old=await h.ready(),active=await h.ready(false);
  h.s.dirty=false;const before=h.state();
  assert(!old.isConnected&&active.isConnected&&old!==active);
  const e=h.deliver(old,'webglcontextlost');await flush();
  const row=emit('detached-loss-ready',same(h,before,e));
  assert.equal(row.stateStable,true);assert.equal(row.event.prevented,false);
  assert.equal(row.pendingTimers,0);
});
test('R104_REQUIRED detached restore cannot replace current owner',async()=>{
  const h=make(),old=await h.ready(),active=await h.ready(false);
  h.s.dirty=false;const before=h.state();
  assert(!old.isConnected&&active.isConnected&&old!==active);
  const event=h.deliver(old,'webglcontextrestored');
  const immediate=h.state();
  // Finish only a real extra invocation made by the historical handler; no
  // extra constructor is initiated by the fixture. Preserve its immediate and
  // terminal observations separately.
  if(h.attempts.length===3)h.complete(2);
  await flush();
  const row=emit('detached-restore-ready',{...same(h,before,event),immediate,
    immediateStable:exact(immediate,before)});
  assert.equal(row.immediateStable,true);assert.equal(row.stateStable,true);
  assert.equal(row.pendingTimers,0);
});
test('R104_REQUIRED detached loss cannot supersede pending current acquisition',async()=>{
  const h=make(),old=await h.ready();
  const pending=h.s.acquireGpu(false),active=h.current;
  assert(!old.isConnected&&active.isConnected&&old!==active);
  const before=h.state(),event=h.deliver(old,'webglcontextlost'),immediate=h.state();
  h.complete(1);const resolved=await settled(pending),after=h.state();
  const row=emit('detached-loss-pending',{event,before,immediate,after,resolved,
    immediateStable:exact(before,immediate),pendingTimers:h.timers.size});
  assert(!event.connectedBefore&&!event.currentBefore&&!event.connectedAfter&&!event.currentAfter);
  assert.equal(row.immediateStable,true);assert.equal(event.prevented,false);
  assert.equal(resolved,true);assert.equal(after.gen,before.gen);assert.equal(after.state,'Ready');
  assert.equal(after.active,2);assert.equal(after.activeCanvas,after.currentCanvas);
  assert.equal(after.activeConnected,true);assert.deepEqual(after.frees,[1,0]);
  assert.deepEqual(after.routes,['webgl2','webgpu']);assert.equal(row.pendingTimers,0);
});
test('R104_POSITIVE current loss and restore retain recovery',async()=>{
  const h=make(),canvas=await h.ready();h.s.dirty=false;const before=h.state();
  const loss=h.deliver(canvas,'webglcontextlost'),lost=h.state();
  assert(loss.connectedBefore&&loss.currentBefore&&loss.connectedAfter&&loss.currentAfter&&loss.prevented&&!loss.dispatch&&loss.cancelable);
  assert.equal(lost.gen,before.gen+1);assert.equal(lost.active,null);assert.equal(lost.state,'Lost');
  assert.equal(lost.engine,'cpu');assert(lost.dirty);assert.deepEqual(lost.frees,[1]);assert.deepEqual(lost.notices,[LOST]);
  const restore=h.deliver(canvas,'webglcontextrestored'),rebuilding=h.state();
  assert(restore.connectedBefore&&restore.currentBefore&&!restore.connectedAfter&&!restore.currentAfter);assert(!restore.prevented&&restore.dispatch);
  assert.equal(rebuilding.gen,lost.gen+1);assert.equal(rebuilding.state,'Rebuilding');assert.deepEqual(rebuilding.routes,['webgl2','webgl2']);
  h.complete(1);await flush();const after=h.state();
  const row=emit('current-loss-restore',{before,loss,lost,restore,rebuilding,after,pendingTimers:h.timers.size});
  assert.equal(after.state,'Ready');assert.equal(after.active,2);assert.equal(after.activeCanvas,after.currentCanvas);
  assert(after.activeConnected);assert.equal(after.engine,'auto');assert.deepEqual(after.frees,[1,0]);assert.equal(row.pendingTimers,0);
});
test('R104_POSITIVE current loss during acquisition retires only its eventual wrapper',async()=>{
  const h=make(),pending=h.s.acquireGpu(true),canvas=h.current,before=h.state();
  const loss=h.deliver(canvas,'webglcontextlost'),lost=h.state();
  h.complete(0);const resolved=await settled(pending),after=h.state();
  const row=emit('current-loss-pending',{before,loss,lost,after,resolved,pendingTimers:h.timers.size});
  assert(loss.connectedBefore&&loss.currentBefore&&loss.connectedAfter&&loss.currentAfter&&loss.prevented&&!loss.dispatch);
  assert.equal(lost.gen,before.gen+1);assert.equal(lost.state,'Lost');assert.equal(lost.active,null);
  assert.equal(resolved,false);assert.equal(after.state,'Lost');assert.equal(after.gen,lost.gen);
  assert.deepEqual(after.frees,[1]);assert.deepEqual(after.routes,['webgl2']);assert.deepEqual(after.notices,[LOST]);
  assert.equal(row.pendingTimers,0);
});
test('R104_POSITIVE forced CPU current restore remains ignored',async()=>{
  const h=make();h.s.forcedCpu=true;const canvas=h.s.resetGpuCanvas(),before=h.state();
  const event=h.deliver(canvas,'webglcontextrestored');await flush();
  const row=emit('forced-cpu-restore',{event,before,after:h.state(),
    stateStable:exact(before,h.state()),pendingTimers:h.timers.size});
  assert(event.connectedBefore&&event.currentBefore&&event.connectedAfter&&event.currentAfter&&!event.prevented&&event.dispatch);assert(row.stateStable);
  assert.deepEqual(h.state().routes,[]);assert.equal(row.pendingTimers,0);
});
