// Pure transport helper controls. No Tria SDK/WASM import, browser or network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { AssetTransfer, sourceFileBytes, sourceUtf8Bytes } from "../src/asset-transport.ts";

const turn=()=>new Promise(resolve=>setImmediate(resolve));
const settled=promise=>promise.then(value=>({ok:true,value}),error=>({ok:false,error}));

test("actual UTF-8 limits and strict optional transport values",()=>{
  for(const text of ["abc","é","💧","a\ud800b","\udc00","\u0000"]){
    const count=Buffer.byteLength(text);
    assert.equal(sourceUtf8Bytes(text,count),count);
    assert.throws(()=>sourceUtf8Bytes(text,count-1),/source.*byte/i);
  }
  for(const options of [{concurrency:0},{concurrency:"2"},{maxSourceBytes:64*1024*1024+1},
    {maxDependencyBytes:Infinity},{maxResourceBytes:.5},{maxResources:500001},{signal:{}},{onProgress:2}]){
    assert.throws(()=>new AssetTransfer(options),Error);
  }
});
test("bounded source body checks actual bytes, cancels before reading remaining chunk",async()=>{
  let pulls=0,cancelled=false;
  const response=new Response(new ReadableStream({
    pull(c){pulls++;c.enqueue(new Uint8Array(4));if(pulls===3)c.close();},
    cancel(){cancelled=true;},
  },{highWaterMark:0}),{headers:{"content-length":"1"}});
  const tx=new AssetTransfer({maxSourceBytes:6});
  await assert.rejects(tx.run(()=>tx.readSource(response)),/source.*byte/i);
  assert.equal(pulls,2);assert.equal(cancelled,true);
});
test("bounded custom resolver workers enforce aggregate actual bytes and stop new starts",async()=>{
  const calls=[],gates=new Map();
  const tx=new AssetTransfer({concurrency:2,maxDependencyBytes:7,maxResourceBytes:5});
  const run=tx.run(()=>tx.dependencies(["a","b","c"],uri=>tx.resolveDependency(uri,()=>{
    calls.push(uri);return new Promise(resolve=>gates.set(uri,resolve));
  })));
  const result=settled(run);
  await turn();assert.deepEqual(calls,["a","b"]);
  gates.get("a")(new Uint8Array(4));gates.get("b")(new Uint8Array(4));
  const rejected=await result;
  assert.equal(rejected.ok,false);assert.match(String(rejected.error),/dependency.*byte/i);
  // The second charge fails before any additional worker can commit.
  for(const release of gates.values())release(new Uint8Array(0));
  await turn();
  assert.deepEqual(calls,["a","b"]);
});
test("abort does not wait for an uncooperative caller resolver or start another",async()=>{
  const ctl=new AbortController(),calls=[];
  let release,entered;
  const pending=new Promise(r=>{release=r;});
  const started=new Promise(r=>{entered=r;});
  const tx=new AssetTransfer({signal:ctl.signal,concurrency:1});
  const result=settled(tx.run(()=>tx.dependencies(["a","b"],uri=>tx.resolveDependency(uri,()=>{
    calls.push(uri);entered();return pending;
  }))));
  await started;ctl.abort();
  let done=false;result.then(()=>{done=true;});
  await turn();const before=done;release(new Uint8Array(1));
  const res=await result;
  assert.equal(before,true);assert.equal(res.ok,false);assert.equal(res.error.name,"AbortError");
  assert.deepEqual(calls,["a"]);
});
test("progress callbacks are precommit, exact actual bytes, and recheck owner",async()=>{
  const rows=[];
  let live=true;
  const tx=new AssetTransfer({onProgress:r=>{rows.push(r);if(r.phase==="import")live=false;}},()=>{
    if(!live)throw Error("owner disposed");
  });
  await assert.rejects(tx.run(async()=>{
    tx.sourceText("é");await tx.dependencies(["a"],uri=>tx.resolveDependency(uri,()=>new Uint8Array(3)));
    tx.beforeImport();throw Error("must never reach commit");
  }),/owner disposed/);
  const last=rows.at(-1);
  assert.equal(last.phase,"import");assert.equal(last.sourceBytes,2);
  assert.equal(last.dependencyBytes,3);assert.equal(last.resourcesCompleted,1);assert.equal(last.resourcesTotal,1);
  const sentinel=Error("callback refused");
  const fail=new AssetTransfer({onProgress:()=>{throw sentinel;}});
  const r=await settled(fail.run(async()=>{fail.sourceText("a");}));
  assert.equal(r.error,sentinel);
});

test("late response from a fetch that ignored abort has its body cancelled",async()=>{
  const original=globalThis.fetch,ctl=new AbortController();
  let release,started,cancelled=false;
  const work=new Promise(r=>{release=r;}),entered=new Promise(r=>{started=r;});
  globalThis.fetch=()=>{started();return work;};
  try {
    const tx=new AssetTransfer({signal:ctl.signal});
    const pending=settled(tx.run(()=>tx.fetchSource("https://transport.invalid/late")));
    await entered;ctl.abort();
    const result=await pending;
    assert.equal(result.ok,false);assert.equal(result.error.name,"AbortError");
    release(new Response(new ReadableStream({cancel(){cancelled=true;}},{highWaterMark:0})));
    await turn();await turn();
    assert.equal(cancelled,true,"late aborted response body must not remain open");
  } finally {globalThis.fetch=original;}
});

test("concurrent fetched bodies share one cumulative byte budget and cancel active readers",async()=>{
  const original=globalThis.fetch, calls=[],records=[];
  let active=0,peak=0;
  globalThis.fetch=async(url)=>{
    calls.push(String(url));active++;peak=Math.max(peak,active);
    const rec={pulls:0,cancelled:false,finished:false};records.push(rec);
    const finish=()=>{if(!rec.finished){rec.finished=true;active--;}};
    return new Response(new ReadableStream({
      async pull(c){await turn();if(rec.finished)return;rec.pulls++;c.enqueue(new Uint8Array(4));
        if(rec.pulls===3){c.close();finish();}},
      cancel(){rec.cancelled=true;finish();},
    },{highWaterMark:0}),{headers:{"content-length":"1"}});
  };
  try {
    const tx=new AssetTransfer({concurrency:2,maxDependencyBytes:10,maxResourceBytes:12});
    await assert.rejects(tx.run(()=>tx.dependencies(["a","b","c"],uri=>
      tx.fetchDependency("https://transport.invalid/"+uri,uri))),/dependency.*byte/i);
    await turn();await turn();
    assert.deepEqual(calls,["https://transport.invalid/a","https://transport.invalid/b"]);
    assert.equal(peak,2);assert.equal(active,0);
    assert.ok(records.every(rec=>rec.cancelled&&rec.pulls<3));
  } finally {globalThis.fetch=original;}
});

test("exact admitted custom subview bytes do not charge the backing allocation",async()=>{
  const padded=new Uint8Array(10);padded.set([4,5,6],3);
  const tx=new AssetTransfer({maxDependencyBytes:3,maxResourceBytes:3,maxResources:1});
  const files=await tx.run(()=>tx.dependencies(["literal"],uri=>tx.resolveDependency(uri,()=>padded.subarray(3,6))));
  assert.deepEqual([...files.get("literal")],[4,5,6]);
  assert.equal(files.get("literal").byteLength,3);
});


test("decoded JSON is bounded before re-encoding; BOM does not alter transport progress",async()=>{
  const invalid=new Uint8Array([0x22,0xff,0x22]);
  const tx=new AssetTransfer({maxSourceBytes:invalid.length});
  await assert.rejects(tx.run(async()=>{
    const bytes=await tx.readSource(new Response(invalid));
    tx.decodeSourceJson(bytes);
  }),/source.*byte/i);
  const bom=new Uint8Array([0xef,0xbb,0xbf,0x7b,0x7d]),progress=[];
  const valid=new AssetTransfer({maxSourceBytes:bom.length,onProgress:p=>progress.push(p)});
  assert.equal(await valid.run(async()=>{
    const bytes=await valid.readSource(new Response(bom));
    const text=valid.decodeSourceJson(bytes);
    valid.beforeImport();return text;
  }),"{}");
  assert.equal(progress.at(-1).sourceBytes,bom.length);
});


test("direct GLB source helper checks actual normalized bytes before a raw call",()=>{
  const padded=new Uint8Array([0,0,4,5,6,0]),view=padded.subarray(2,5);
  assert.deepEqual([...sourceFileBytes(view,3)],[4,5,6]);
  assert.throws(()=>sourceFileBytes(view,2),/source.*byte/i);
  assert.throws(()=>sourceFileBytes(new Int8Array(1),3),TypeError);
});

test("custom null results count completed resolutions without bytes or retained map entries",async()=>{
  const progress=[],tx=new AssetTransfer({maxDependencyBytes:1,concurrency:1,onProgress:p=>progress.push(p)});
  const files=await tx.run(async()=>{
    const result=await tx.dependencies(["unused","used"],uri=>tx.resolveDependency(uri,
      key=>key==="unused"?null:new Uint8Array([7])));
    tx.beforeImport();return result;
  });
  assert.deepEqual([...files.keys()],["used"]);
  assert.equal(progress.at(-1).resourcesCompleted,2);
  assert.equal(progress.at(-1).dependencyBytes,1);
});
