// Additional exact JavaScript source unit checks; controlled stubs, not browser or real PCM.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto');
const src=fs.readFileSync(process.argv[2],'utf8'),start=src.indexOf('// A session owns one real context and worklet.'),end=src.indexOf('// Wave C.1 Web EXT_texture_avif',start);
assert(start>=0&&end>start);
const block=src.slice(start,end),hash=crypto.createHash('sha256').update(block).digest('hex');
const results=[];
function env(initial={}){
 const faults={...initial},counts={ctx:0,add:0,node:0,connect:0,resume:0,suspend:0,close:0,disconnect:0,portClose:0,install:0,clear:0,post:0,revoke:0,removeListener:0},contexts=[],nodes=[],intervals=new Map(),attrs=new Map([['aria-pressed','false']]),notices=[];
 let releaseAdd,releaseResume,releaseSuspend,seq=0,hasAudio=true,label='Audio Off';
 const fail=(n)=>{if(faults[n]>0){faults[n]--;throw Error('controlled '+n+' failure')}};
 class AC{
  constructor(){counts.ctx++;contexts.push(this);this.state='suspended';this.sampleRate=48000;
   if(!faults.unavailable)this.audioWorklet={addModule:async()=>{counts.add++;fail('add');if(faults.holdAdd){faults.holdAdd=false;await new Promise(r=>releaseAdd=r)}}};
  }
  async resume(){counts.resume++;fail('resume');if(faults.holdResume){faults.holdResume=false;await new Promise(r=>releaseResume=r)}if(!faults.resumeNotRunning)this.state='running'}
  async suspend(){counts.suspend++;fail('suspend');if(faults.holdSuspend){faults.holdSuspend=false;await new Promise(r=>releaseSuspend=r)}if(!faults.suspendNotSuspended)this.state='suspended'}
  async close(){counts.close++;this.state='closed';fail('close')}
  get destination(){return this}
 }
 class AW{
  constructor(c){counts.node++;fail('construct');this.context=c;this.listener=null;nodes.push(this);this.port={postMessage(b,l){assert(b instanceof Float32Array&&b.length===2048&&l[0]===b.buffer);fail('post');counts.post++},close(){counts.portClose++}}}
  addEventListener(t,f){assert.equal(t,'processorerror');this.listener=f}
  removeEventListener(t,f){assert.equal(t,'processorerror');assert.equal(this.listener,f);counts.removeListener++;this.listener=null}
  connect(d){assert.equal(d,this.context);counts.connect++;fail('connect')}
  disconnect(){counts.disconnect++}
 }
 const buttons={'audio-btn':{setAttribute:(k,v)=>attrs.set(k,v),removeAttribute:k=>attrs.delete(k)},'audio-lbl':{set textContent(v){label=v}}};
 const context=vm.createContext({window:faults.noContext?{}:{AudioContext:AC},...(faults.noNode?{}:{AudioWorkletNode:AW}),Blob,Float32Array,
  URL:{createObjectURL:()=> 'blob:controlled',revokeObjectURL:()=>counts.revoke++},$:id=>buttons[id],signal:s=>notices.push(s),fmtErr:e=>String(e.message??e),
  studio:{has_audio:()=>hasAudio,mix_audio_stereo:(n,sr)=>{assert.equal(n,1024);assert.equal(sr,48000);fail('mix');return new Float32Array(faults.badPcm?7:2048)}},
  setInterval(fn,ms){assert.equal(ms,20);counts.install++;fail('interval');intervals.set(++seq,fn);return seq},clearInterval(i){counts.clear++;assert(intervals.delete(i))}});
 vm.runInContext(block,context);
 return {faults,counts,contexts,nodes,intervals,attrs,notices,click:()=>buttons['audio-btn'].onclick(),releaseAdd:()=>releaseAdd(),releaseResume:()=>releaseResume(),releaseSuspend:()=>releaseSuspend(),
  state:()=>({on:attrs.get('aria-pressed')==='true',label,pending:attrs.get('aria-busy')==='true',disabled:attrs.get('aria-disabled')==='true',session:vm.runInContext('!!audioSession',context),pump:intervals.size,notice:notices.at(-1)??''}),
  tick(){for(const f of [...intervals.values()])f()},setAudio(v){hasAudio=v}};
}
const quiet=()=>new Promise(r=>setImmediate(r));
function good(q){const s=q.state();assert(s.on&&s.label==='Audio On'&&!s.pending&&!s.disabled&&s.session&&s.pump===1)}
function off(q,retained=false){const s=q.state();assert(!s.on&&s.label==='Audio Off'&&!s.pending&&!s.disabled&&s.session===retained&&s.pump===0)}
function pending(q){const s=q.state();assert(!s.on&&s.label==='Audio Off'&&s.pending&&s.disabled&&s.pump===0)}
async function test(name,f){await f();results.push(name)}
(async()=>{
 await test('healthy arm, emitter, suspend, same-session resume',async()=>{const q=env();q.setAudio(false);await q.click();good(q);assert(q.state().notice.includes('armed'));q.tick();assert.equal(q.counts.post,0);q.setAudio(true);q.tick();assert.equal(q.counts.post,1);await q.click();off(q,true);q.tick();assert.equal(q.counts.post,1);await q.click();good(q);assert.deepEqual([q.counts.ctx,q.counts.add,q.counts.connect,q.counts.resume,q.counts.suspend,q.counts.close],[1,1,1,2,1,0]);q.tick();assert.equal(q.counts.post,2)});
 await test('first module reject, cleanup, genuine retry',async()=>{const q=env({add:1});await q.click();off(q);assert.deepEqual([q.counts.ctx,q.counts.add,q.counts.close,q.counts.revoke,q.counts.connect],[1,1,1,1,0]);assert(q.state().notice.includes('controlled add'));await q.click();good(q);assert.deepEqual([q.counts.ctx,q.counts.add,q.counts.connect],[2,2,1]);q.tick();assert.equal(q.counts.post,1)});
 await test('held module duplicate activation no false On',async()=>{const q=env({holdAdd:true});const first=q.click();pending(q);await q.click();pending(q);assert.deepEqual([q.counts.ctx,q.counts.add,q.counts.resume],[1,1,0]);q.releaseAdd();await first;good(q);assert.equal(q.counts.connect,1)});
 await test('missing AudioWorklet leaves no owner or pump',async()=>{const q=env({unavailable:true});await q.click();off(q);assert.deepEqual([q.counts.ctx,q.counts.add,q.counts.close,q.counts.install],[1,0,1,0]);assert(q.state().notice.includes('AudioWorklet unavailable'))});
 await test('missing AudioContext truthful Off',async()=>{const q=env({noContext:true});await q.click();off(q);assert.equal(q.counts.ctx,0);assert(q.state().notice.includes('AudioContext unavailable'))});
 await test('missing AudioWorkletNode closes candidate without module',async()=>{const q=env({noNode:true});await q.click();off(q);assert.deepEqual([q.counts.add,q.counts.close],[0,1])});
 await test('node constructor rejection releases context and URL',async()=>{const q=env({construct:1});await q.click();off(q);assert.deepEqual([q.counts.node,q.counts.close,q.counts.revoke,q.counts.install],[1,1,1,0]);await q.click();good(q)});
 await test('connect rejection disconnects and closes candidate',async()=>{const q=env({connect:1});await q.click();off(q);assert.deepEqual([q.counts.disconnect,q.counts.portClose,q.counts.removeListener,q.counts.close],[1,1,1,1]);await q.click();good(q)});
 await test('resume rejection cleans up before retry',async()=>{const q=env({resume:1});await q.click();off(q);assert.deepEqual([q.counts.resume,q.counts.disconnect,q.counts.close,q.counts.install],[1,1,1,0]);await q.click();good(q)});
 await test('resume resolves without actual running state fails closed',async()=>{const q=env({resumeNotRunning:true});await q.click();off(q);assert.equal(q.counts.close,1);assert(q.state().notice.includes('did not resume'))});
 await test('held resume duplicate activation no early publication',async()=>{const q=env({holdResume:true});const first=q.click();await quiet();pending(q);await q.click();pending(q);assert.equal(q.counts.resume,1);q.releaseResume();await first;good(q)});
 await test('held suspend duplicate activation no duplicate context',async()=>{const q=env({holdSuspend:true});await q.click();good(q);const stop=q.click();pending(q);await q.click();pending(q);assert.equal(q.counts.ctx,1);q.releaseSuspend();await stop;off(q,true);await q.click();good(q);assert.equal(q.counts.ctx,1)});
 await test('suspend rejection retires active owner and retries',async()=>{const q=env({suspend:1});await q.click();good(q);await q.click();off(q);assert.deepEqual([q.counts.clear,q.counts.disconnect,q.counts.close],[1,1,1]);assert(q.state().notice.includes('stop failed'));await q.click();good(q);assert.equal(q.counts.ctx,2)});
 await test('suspend resolves without suspended state retires',async()=>{const q=env({suspendNotSuspended:true});await q.click();await q.click();off(q);assert.equal(q.counts.close,1);assert(q.state().notice.includes('did not suspend'))});
 await test('pump setup failure retires before publishing On',async()=>{const q=env({interval:1});await q.click();off(q);assert.equal(q.counts.close,1);assert(q.state().notice.includes('interval'));await q.click();good(q)});
 for(const failure of ['mix','post','badPcm'])await test('runtime '+failure+' stops and retires',async()=>{const q=env({[failure]:failure==='badPcm'?true:1});await q.click();good(q);q.tick();await quiet();off(q);assert.deepEqual([q.counts.clear,q.counts.disconnect,q.counts.close],[1,1,1]);assert(q.state().notice.includes('stopped'));q.faults.badPcm=false;await q.click();good(q)});
 await test('processorerror retires and old event cannot touch replacement',async()=>{const q=env();await q.click();const stale=q.nodes[0].listener;stale();await quiet();off(q);assert.equal(q.counts.close,1);await q.click();good(q);stale();await quiet();good(q);assert.equal(q.counts.close,1)});
 await test('processorerror while preparing aborts before publication',async()=>{const q=env({holdResume:true});const first=q.click();await quiet();pending(q);q.nodes[0].listener();q.releaseResume();await first;off(q);assert.equal(q.counts.close,1);assert(q.state().notice.includes('processor error'));await q.click();good(q)});
 await test('processorerror in suspended session retires without future reuse',async()=>{const q=env();await q.click();await q.click();off(q,true);q.nodes[0].listener();await quiet();off(q);await q.click();good(q);assert.equal(q.counts.ctx,2)});
 await test('lost context in active pump reports Off and permits replacement',async()=>{const q=env();await q.click();q.contexts[0].state='closed';q.tick();await quiet();off(q);await q.click();good(q);assert.equal(q.counts.ctx,2)});
 await test('closed context while Off gets fresh candidate',async()=>{const q=env();await q.click();await q.click();off(q,true);q.contexts[0].state='closed';await q.click();good(q);assert.equal(q.counts.ctx,2)});
 await test('cleanup close rejection still clears stale owner and pending',async()=>{const q=env({add:1,close:1});await q.click();off(q);assert.equal(q.counts.close,1);await q.click();good(q);assert.equal(q.counts.ctx,2)});
 console.log(JSON.stringify({scope:'exact corrected source handler with controlled stubs; no browser/audio output claim',sourceSha256:crypto.createHash('sha256').update(src).digest('hex'),blockSha256:hash,total:results.length,passes:results},null,2));
})().catch(e=>{console.error(e);process.exitCode=1});
