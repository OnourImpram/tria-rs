// R31 Web transport test-first contract; UNEXECUTED/UNCOMPILED.
// Expected red on R30 (extra transport argument ignored; unbounded arrayBuffer/Promise.all).
// Only in-memory Fetch/Response streams and tiny synthetic glTF/GLB bytes;
// no real network, external asset, browser, or GPU renderer.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { initTriaSync, TriaEngine } from "@tria-rs/web/gpu";

// No actual fetch fallback even if an incorrect implementation schedules work
// after rejecting. The test file owns a dispatcher for its entire lifetime.
const originalFetch=globalThis.fetch;
let activeNetwork=null;
before(()=>{
  initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
  globalThis.fetch=(...args)=>{
    if(!activeNetwork)throw Error("unexpected fetch outside in-memory transport fixture");
    return activeNetwork.fetch(...args);
  };
});
after(async()=>{
  await new Promise(resolve=>setImmediate(resolve));
  globalThis.fetch=originalFetch;
});

const floatBytes=values=>{
  const bytes=Buffer.alloc(values.length*4);
  values.forEach((v,i)=>bytes.writeFloatLE(v,i*4));
  return bytes;
};
const position=floatBytes([-.5,-.5,0,.5,-.5,0,0,.5,0]);
const normal=floatBytes([0,0,1,0,0,1,0,0,1]);
const uv=floatBytes([0,0,1,0,.5,1]);
const blue=Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYPj/HwADAgH/5ncLrgAAAABJRU5ErkJggg==","base64");
const dependencies=new Map([["position.bin",position],["normal.bin",normal],["uv.bin",uv],["pixel.png",blue]]);
const byteTotal=[...dependencies.values()].reduce((sum,b)=>sum+b.byteLength,0);
const document={
  asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
  buffers:[...dependencies].slice(0,3).map(([uri,bytes])=>({uri,byteLength:bytes.length})),
  bufferViews:[{buffer:0,byteLength:36,target:34962},{buffer:1,byteLength:36,target:34962},{buffer:2,byteLength:24,target:34962}],
  accessors:[
    {bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-.5,-.5,0],max:[.5,.5,0]},
    {bufferView:1,componentType:5126,count:3,type:"VEC3"},
    {bufferView:2,componentType:5126,count:3,type:"VEC2"},
  ],
  images:[{uri:"pixel.png"}],textures:[{source:0}],
  materials:[{name:"paint",doubleSided:true,pbrMetallicRoughness:{baseColorTexture:{index:0},metallicFactor:0},extensions:{KHR_materials_unlit:{}}}],
  meshes:[{primitives:[{attributes:{POSITION:0,NORMAL:1,TEXCOORD_0:2},material:0}]}],
  nodes:[{name:"triangle",mesh:0}],scenes:[{nodes:[0]}],scene:0,
};
const sourceBytes=Buffer.from(JSON.stringify(document));
const requestedUrl="https://transport.invalid/alias/model.gltf";
const finalUrl="https://transport.invalid/release/model.gltf";
const turn=()=>new Promise(resolve=>setImmediate(resolve));
const outcome=promise=>promise.then(model=>({ok:true,model}),error=>({ok:false,error}));

function chunks(bytes){
  const n=Math.max(1,Math.floor(bytes.length/3));
  return [bytes.subarray(0,n),bytes.subarray(n,2*n),bytes.subarray(2*n)].filter(b=>b.length);
}

// Real standard stream/Response, but all bytes and URLs are local fixtures.
// highWaterMark 0 ensures that body consumption is driven by the reader;
// baseline arrayBuffer() reads them all. Content-Length is only a small hint.
function fakeNetwork({source=sourceBytes,resources=dependencies,start=requestedUrl,final=finalUrl,onChunk}={}){
  const calls=[],records=[];
  let active=0, peak=0;
  const bodies=new Map([...resources].map(([uri,bytes])=>[new URL(uri,final).href,bytes]));
  async function fetch(input,init){
    const url=input instanceof Request?input.url:String(input);
    const signal=init?.signal??(input instanceof Request?input.signal:undefined);
    const isSource=url===start;
    const bytes=isSource?source:bodies.get(url);
    if(!bytes) throw Error("unexpected fixture fetch: "+url);
    const record={url,isSource,signal,chunks:0,bytes:0,cancelled:false,finished:false};
    calls.push(url);records.push(record);
    if(!isSource){active++;peak=Math.max(peak,active);}
    const parts=chunks(bytes);
    let index=0;
    function finish(cancelled){
      if(record.finished)return;
      record.finished=true;record.cancelled=cancelled;
      if(!isSource)active--;
    }
    const body=new ReadableStream({
      async pull(c){
        // Let simultaneous body readers overlap deterministically, without a
        // wall-clock threshold. Every fixture is finite even on old baseline.
        await turn();
        if(record.finished)return;
        const part=parts[index++];
        record.chunks++;record.bytes+=part.byteLength;
        c.enqueue(new Uint8Array(part));
        onChunk?.(record);
        if(index===parts.length&&!record.finished){c.close();finish(false);}
      },
      cancel(){finish(true);},
    },{highWaterMark:0});
    const response=new Response(body,{status:200,headers:{"content-length":"1"}});
    Object.defineProperty(response,"url",{value:isSource?final:url});
    return response;
  }
  return {fetch,calls,records,get peak(){return peak;},get active(){return active;}};
}

async function withNetwork(net,run){
  assert.equal(activeNetwork,null,"test transport fixtures must not overlap");
  activeNetwork=net;
  try { return await run(); }
  finally {
    // Drain finite fixture callbacks before detaching this fixture. A late
    // request cannot fall through to Node's real network implementation.
    await turn();await turn();
    activeNetwork=null;
  }
}
function make(withPrior=false){
  const e=new TriaEngine(64,64);
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  if(withPrior)e.scene.addPrimitive("prior","sphere",e.materials.create({baseColor:[.8,.2,.1,1],unlit:true}));
  return e;
}
function snapshot(e){
  const rgba=Buffer.from(e.renderCpu());
  return {rgba,json:e.exportSceneJson(),nodes:e.telemetry().nodes};
}
function unchanged(e,before){
  assert.deepEqual(snapshot(e),before,"failed transport must not adopt a model or alter prior scene/pixels");
}
function reject(result,reason){
  assert.equal(result.ok,false,"expected transport rejection before native adoption");
  assert.match(String(result.error?.message??result.error),reason);
}
function aborted(result){
  assert.equal(result.ok,false,"aborted operation must not adopt");
  assert.equal(result.error?.name,"AbortError");
}
function requireBlue(e,model,name){
  assert.equal(e.scene.getName(model.root),name);
  assert.equal(e.scene.worldBounds(model.root).size[0],1);
  const center=(32*64+32)*4;
  assert.deepEqual([...e.renderCpu().subarray(center,center+4)],[0,0,255,255]);
}
async function failedNetwork(net,transport,reason,check){
  const e=make(true);
  try {
    const before=snapshot(e);
    const result=await withNetwork(net,()=>outcome(e.models.load(requestedUrl,{},transport)));
    reject(result,reason);unchanged(e,before);
    await turn();await turn();
    unchanged(e,before);check(net);
  } finally { e.dispose(); }
}
const budgetError=/byte|size|budget|limit|resource/i;

test("legacy URL overload still loads the valid fixture relative to the final response",async()=>{
  const e=make(),net=fakeNetwork();
  try {
    const model=await withNetwork(net,()=>e.models.load(new URL(requestedUrl)));
    requireBlue(e,model,"model.gltf");
    assert.equal(net.calls[0],requestedUrl);
    assert.deepEqual(net.calls.slice(1).sort(),[...dependencies.keys()].map(uri=>new URL(uri,finalUrl).href).sort());
    model.remove();
  } finally { e.dispose(); }
});

test("invalid transport limits and a pre-aborted signal reject before fetch",async()=>{
  const e=make(true);
  try {
    const before=snapshot(e),net=fakeNetwork();
    await withNetwork(net,async()=>{
      for(const options of [{maxSourceBytes:-1},{maxSourceBytes:64*1024*1024+1},
        {maxDependencyBytes:128*1024*1024+1},{maxResourceBytes:.5},{maxResources:500_001},
        {concurrency:0},{concurrency:33},{concurrency:NaN},{concurrency:"2"}]){
        const r=await outcome(e.models.load(requestedUrl,{},options));
        assert.equal(r.ok,false,"invalid transport options must reject");
        assert.ok(r.error instanceof RangeError||r.error instanceof TypeError);
        assert.deepEqual(net.calls,[]);
        unchanged(e,before);
      }
      const controller=new AbortController();
      controller.abort();
      aborted(await outcome(e.models.load(requestedUrl,{}, {signal:controller.signal})));
      assert.deepEqual(net.calls,[]);
      unchanged(e,before);
    });
  } finally { e.dispose(); }
});

test("source stream uses actual bytes rather than Content-Length and cancels before full read",async()=>{
  const net=fakeNetwork();
  await failedNetwork(net,{maxSourceBytes:chunks(sourceBytes)[0].length+1},budgetError,n=>{
    assert.deepEqual(n.calls,[requestedUrl]);
    assert.equal(n.records[0].cancelled,true);
    assert.ok(n.records[0].bytes<sourceBytes.byteLength,"must stop before the final source chunk");
  });
});

test("per-resource and cumulative dependency caps stop scheduling and cancel offending streams",async()=>{
  const firstCap=chunks(position)[0].length+1;
  for(const [options,uris] of [
    [{concurrency:1,maxResourceBytes:firstCap},["position.bin"]],
    [{concurrency:1,maxDependencyBytes:position.length+chunks(normal)[0].length+1},["position.bin","normal.bin"]],
  ]){
    const net=fakeNetwork();
    await failedNetwork(net,options,budgetError,n=>{
      assert.deepEqual(n.calls,[requestedUrl,...uris.map(uri=>new URL(uri,finalUrl).href)]);
      assert.equal(n.records.at(-1).cancelled,true);
      assert.ok(n.records.at(-1).bytes<dependencies.get(uris.at(-1)).byteLength);
      assert.equal(n.active,0);
    });
  }
});

test("bounded dependency-body concurrency preserves redirect semantics, exact pixels and pre-adoption progress",async()=>{
  const e=make(),net=fakeNetwork(),progress=[];
  try {
    const before=e.telemetry().nodes;
    const model=await withNetwork(net,()=>e.models.load(requestedUrl,{},{
      concurrency:2,maxSourceBytes:sourceBytes.length,maxDependencyBytes:byteTotal,
      maxResourceBytes:Math.max(...[...dependencies.values()].map(b=>b.length)),maxResources:dependencies.size,
      onProgress(value){
        assert.equal(e.telemetry().nodes,before,"progress cannot occur after model adoption");
        progress.push({...value});
      },
    }));
    requireBlue(e,model,"model.gltf"); // requested name, final response URI for relative sidecars
    assert.equal(net.calls[0],requestedUrl);
    assert.deepEqual(net.calls.slice(1).sort(),[...dependencies.keys()].map(uri=>new URL(uri,finalUrl).href).sort());
    assert.ok(net.peak>0&&net.peak<=2,"limit covers pending bodies, not just response headers");
    assert.equal(net.active,0);
    assert.ok(progress.length>0);
    for(let i=1;i<progress.length;i++){
      for(const field of ["sourceBytes","dependencyBytes","resourcesCompleted"]){
        assert.ok(Number.isInteger(progress[i][field])&&progress[i][field]>=progress[i-1][field],field);
      }
    }
    const last=progress.at(-1);
    assert.equal(last.phase,"import");
    assert.equal(last.sourceBytes,sourceBytes.length);
    assert.equal(last.dependencyBytes,byteTotal);
    assert.equal(last.resourcesCompleted,dependencies.size);
    assert.equal(last.resourcesTotal,dependencies.size);
    model.remove();
  } finally { e.dispose(); }
});

test("manifest resource-count limit and unsupported required extension prevent sidecar fetch",async()=>{
  await failedNetwork(fakeNetwork(),{maxResources:dependencies.size-1},/resource|count|limit/i,n=>{
    assert.deepEqual(n.calls,[requestedUrl]);
  });
  const required=structuredClone(document);
  required.extensionsUsed.push("VENDOR_not_supported");
  required.extensionsRequired=["VENDOR_not_supported"];
  await failedNetwork(fakeNetwork({source:Buffer.from(JSON.stringify(required))}),{},/extension|required|unsupported/i,n=>{
    assert.deepEqual(n.calls,[requestedUrl],"native shared manifest preflight must precede sidecars");
  });
});

test("abort during source or dependency body consumption cancels unfinished readers and preserves scene",async()=>{
  for(const phase of ["source","dependencies"]){
    const controller=new AbortController();
    const net=fakeNetwork({onChunk(rec){
      if((phase==="source")===rec.isSource&&rec.chunks===1&&!controller.signal.aborted)controller.abort();
    }});
    const e=make(true);
    try {
      const before=snapshot(e);
      const r=await withNetwork(net,()=>outcome(e.models.load(requestedUrl,{}, {signal:controller.signal,concurrency:2})));
      aborted(r);unchanged(e,before);
      await turn();await turn();
      const relevant=net.records.filter(rec=>(phase==="source")===rec.isSource);
      assert.ok(relevant.length>0&&relevant.some(rec=>rec.cancelled),"unfinished readers must be cancelled");
      assert.ok(relevant.every(rec=>rec.signal?.aborted===true),"fetch signal must propagate abort");
      assert.ok(net.calls.length<=(phase==="source"?1:3),"no new dependencies after cancellation");
      assert.equal(net.active,0);
    } finally { e.dispose(); }
  }
});

test("custom resolver keeps literal deduplication, one argument and actual byte views",async()=>{
  const doc=structuredClone(document),combined=Buffer.concat([position,normal,uv]);
  // Both logical buffer references use the exact same URI; resolve once.
  const literal="../payload.bin?tag=1",imageUri="./textures/pixel.png";
  doc.buffers=[{uri:literal,byteLength:combined.length},{uri:literal,byteLength:combined.length}];
  doc.bufferViews=[{buffer:0,byteOffset:0,byteLength:36,target:34962},
    {buffer:1,byteOffset:36,byteLength:36,target:34962},{buffer:1,byteOffset:72,byteLength:24,target:34962}];
  doc.images=[{uri:imageUri}];
  const calls=[],e=make();
  const pad=bytes=>Buffer.concat([Buffer.alloc(3),bytes,Buffer.alloc(5)]).subarray(3,3+bytes.length);
  try {
    const model=await e.models.loadGltf(doc,(...args)=>{
      calls.push(args);
      return args[0]===literal?pad(combined):args[0]===imageUri?pad(blue):null;
    },{name:"custom"},{maxResources:2,maxDependencyBytes:combined.length+blue.length,concurrency:1});
    requireBlue(e,model,"custom");
    assert.deepEqual(calls,[[literal],[imageUri]],"literal URI, deduplication, original resolver arity");
    model.remove();
  } finally { e.dispose(); }
});

test("custom glTF source uses actual UTF-8 bytes; returned byte budget rejects before adopt",async()=>{
  const e=make(true),doc=structuredClone(document);
  doc.extras={label:"💧"};
  const text=JSON.stringify(doc);
  assert.ok(Buffer.byteLength(text)>text.length);
  try {
    const before=snapshot(e),calls=[];
    const resolve=uri=>{calls.push(uri);return dependencies.get(uri)??null;};
    reject(await outcome(e.models.loadGltf(text,resolve,{}, {maxSourceBytes:text.length})),budgetError);
    assert.deepEqual(calls,[]);unchanged(e,before);
    reject(await outcome(e.models.loadGltf(document,resolve,{}, {maxDependencyBytes:position.length-1,concurrency:1})),budgetError);
    assert.deepEqual(calls,["position.bin"]);unchanged(e,before);
  } finally { e.dispose(); }
});

test("aborted custom resolver is cooperative: ignore late bytes without waiting forever or adopting",async()=>{
  const e=make(true),controller=new AbortController(),calls=[];
  let delivered,started;
  const first=new Promise(resolve=>{delivered=resolve;});
  const entered=new Promise(resolve=>{started=resolve;});
  try {
    const before=snapshot(e);
    const pending=outcome(e.models.loadGltf(document,uri=>{
      calls.push(uri);
      if(uri==="position.bin"){started();return first;}
      return dependencies.get(uri)??null;
    },{}, {signal:controller.signal,concurrency:1}));
    let settled=false;
    pending.then(()=>{settled=true;});
    await Promise.race([entered,pending.then(()=>{throw Error("fixture resolver was not entered");})]);
    controller.abort();
    await turn();await turn();
    const rejectedBeforeLateBytes=settled;
    // Always settle the supplied promise, including on the old baseline.
    delivered(position);
    const r=await pending;
    await turn();
    assert.equal(rejectedBeforeLateBytes,true,"abort must not wait on caller's uncooperative resolver");
    aborted(r);assert.deepEqual(calls,["position.bin"]);
    unchanged(e,before);
  } finally { e.dispose(); }
});

test("progress callback throw at import phase preserves prior scene and original error",async()=>{
  const e=make(true),net=fakeNetwork(),sentinel=new Error("application stopped before adoption");
  try {
    const before=snapshot(e);
    const r=await withNetwork(net,()=>outcome(e.models.load(requestedUrl,{},{
      concurrency:2,onProgress(p){if(p.phase==="import")throw sentinel;},
    })));
    assert.equal(r.ok,false);
    assert.equal(r.error,sentinel,"callback error must survive transport cleanup");
    unchanged(e,before);
  } finally { e.dispose(); }
});

function standaloneGlb(){
  const doc=structuredClone(document),bin=Buffer.concat([position,normal,uv,blue]);
  doc.buffers=[{byteLength:bin.length}];
  doc.bufferViews=[{buffer:0,byteOffset:0,byteLength:36,target:34962},
    {buffer:0,byteOffset:36,byteLength:36,target:34962},{buffer:0,byteOffset:72,byteLength:24,target:34962},
    {buffer:0,byteOffset:96,byteLength:blue.length}];
  doc.images=[{bufferView:3,mimeType:"image/png"}];
  const pad=(b,fill)=>Buffer.concat([b,Buffer.alloc((4-b.length%4)%4,fill)]);
  const json=pad(Buffer.from(JSON.stringify(doc)),32),body=pad(bin,0);
  const out=Buffer.alloc(28+json.length+body.length);
  out.write("glTF",0);out.writeUInt32LE(2,4);out.writeUInt32LE(out.length,8);
  out.writeUInt32LE(json.length,12);out.write("JSON",16);json.copy(out,20);
  out.writeUInt32LE(body.length,20+json.length);out.write("BIN\0",24+json.length);body.copy(out,28+json.length);
  return out;
}

test("embedded GLB remains embedded under exact source cap and zero dependency budgets",async()=>{
  const bytes=standaloneGlb(),e=make();
  const start="https://transport.invalid/alias/standalone.glb",final="https://transport.invalid/release/asset.glb";
  const net=fakeNetwork({source:bytes,resources:new Map(),start,final});
  try {
    const model=await withNetwork(net,()=>e.models.load(new URL(start),{},{
      maxSourceBytes:bytes.length,maxDependencyBytes:0,maxResources:0,
    }));
    requireBlue(e,model,"standalone.glb");
    assert.deepEqual(net.calls,[start]);
    model.remove();
  } finally { e.dispose(); }
});


test("native preflight budget/unsupported/invalid failures do not fall back to JS JSON parsing",async()=>{
  const e=make(true),parse=JSON.parse,calls=[],resolves=[];
  const required=structuredClone(document);
  required.extensionsUsed.push("VENDOR_not_supported");
  required.extensionsRequired=["VENDOR_not_supported"];
  const invalid=structuredClone(document);
  invalid.buffers[0].byteLength=0;
  const deep='{"asset":{"version":"2.0"},"extras":'+"[".repeat(65)+"0"+"]".repeat(65)+"}";
  const malformed='{"asset":';
  const candidates=[JSON.stringify(required),JSON.stringify(invalid),deep,malformed];
  try {
    const before=snapshot(e);
    JSON.parse=function(text,...args){
      if(candidates.includes(text))calls.push(text);
      return parse.call(this,text,...args);
    };
    const read=uri=>{resolves.push(uri);return dependencies.get(uri)??null;};
    reject(await outcome(e.models.loadGltf(candidates[0],read)),/unsupported.*feature|required|extension/i);
    reject(await outcome(e.models.loadGltf(candidates[1],read)),/invalid.*asset|buffer/i);
    reject(await outcome(e.models.loadGltf(deep,read)),/asset limit exceeded: JSON depth/i);
    assert.deepEqual(calls,[],"native admission failures must not allocate a second JS metadata tree");
    const syntax=await outcome(e.models.loadGltf(malformed,read));
    assert.equal(syntax.ok,false);
    assert.ok(syntax.error instanceof SyntaxError,"preserve previous malformed JSON error class");
    assert.deepEqual(calls,[malformed]);
    assert.deepEqual(resolves,[]);
    JSON.parse=parse;
    unchanged(e,before);
  } finally {JSON.parse=parse;e.dispose();}
});


test("null custom resolver entries preserve native unused-image versus required-buffer semantics",async()=>{
  const e=make(true),doc=structuredClone(document),calls=[],rows=[];
  doc.images.push({uri:"unused.png"}); // no texture references this image
  const read=uri=>{calls.push(uri);return dependencies.get(uri)??null;};
  try {
    const before=snapshot(e);
    const model=await e.models.loadGltf(doc,read,{name:"optional-image"},{
      maxResources:dependencies.size+1,maxDependencyBytes:byteTotal,concurrency:1,
      onProgress:p=>rows.push(p),
    });
    assert.equal(e.scene.getName(model.root),"optional-image");
    assert.deepEqual(calls,[...dependencies.keys(),"unused.png"]);
    assert.equal(rows.at(-1).resourcesCompleted,dependencies.size+1);
    assert.equal(rows.at(-1).dependencyBytes,byteTotal);
    model.remove();
    unchanged(e,before);
    const required=await outcome(e.models.loadGltf(document,uri=>uri==="position.bin"?null:read(uri)));
    reject(required,/missing resource.*position\.bin/i);
    unchanged(e,before);
  } finally {e.dispose();}
});
