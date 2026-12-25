// R50 decoded standalone texture commit boundary: actual CPU/WASM, finite
// in-memory Response and synthetic bitmap, no external fetch/browser/GPU.
// A stale-owner attempt is intercepted before any native invocation.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const url="https://r50-texture-boundary.invalid/pixel.png";
const bytes=Uint8Array.of(1,2,3,4,5,6,7);
const RED=[255,0,0,255],BLUE=[0,0,255,255];
const sha=b=>createHash("sha256").update(b).digest("hex");
const sentinel="R50_TEST_INTERCEPT_STALE_UPLOAD",disposed="TriaEngine has been disposed";
function fixture(t,Engine){
  const engine=new Engine(65,65);t.after(()=>engine.dispose());
  engine.camera.lookAt({eye:[0,0,4],target:[0,0,0],fovY:.9});
  engine.setClearColor([0,0,0,1]);engine.postProcess.set({toneMap:"linear"});
  const prior=engine.textures.create({width:1,height:1,data:Uint8Array.of(...RED)},{filter:"nearest"});
  const material=engine.materials.create({unlit:true,texture:prior});
  const geom=engine.geometries.create({positions:[-.6,-.5,0,.6,-.5,0,0,.6,0],uvs:[0,0,1,0,.5,1]});
  const node=engine.scene.addMesh("triangle",geom,material);
  const snapshot=(expected=RED)=>{
    const rgba=Buffer.from(engine.renderCpu());
    assert.deepEqual([...rgba.subarray((32*65+32)*4,(32*65+33)*4)],expected);
    assert.equal(engine.pickPixel(32,32)?.nodeId,node);
    assert.equal(engine.pickPixel(0,0),null);
    assert.deepEqual(engine.scene.getMaterials(node),[material]);
    assert.deepEqual(engine.textures.size(prior),[1,1]);
    return {rgba:sha(rgba),scene:engine.exportSceneJson(),nodes:engine.scene.ids(),material:engine.materials.get(material)};
  };
  const before=snapshot();
  return {engine,prior,material,before,snapshot,unchanged(){assert.deepEqual(snapshot(),before);},blue(id){
    assert.deepEqual(engine.textures.size(id),[1,1]);
    engine.materials.update(material,{texture:id});
    const blue=snapshot(BLUE).rgba;
    assert.notEqual(blue,before.rgba);
    engine.materials.update(material,{texture:prior});
    engine.textures.remove(id);
    this.unchanged();
    return blue;
  }};
}
function replaceGlobal(t,name,value){
  const prior=Object.getOwnPropertyDescriptor(globalThis,name);
  Object.defineProperty(globalThis,name,{value,configurable:true,writable:true});
  t.after(()=>prior?Object.defineProperty(globalThis,name,prior):delete globalThis[name]);
}
function setup(t,Raw,{stale=()=>false}={}){
  const events=[],fetches=[],bitmaps=[];
  let rawAttempts=0,actualUploads=0;
  const original=Raw.prototype.create_texture_with_filter;
  assert.equal(typeof original,"function");
  t.mock.method(Raw.prototype,"create_texture_with_filter",function(...args){
    rawAttempts++;events.push("raw-upload");
    if(stale())throw Error(sentinel);
    actualUploads++;return Reflect.apply(original,this,args);
  });
  replaceGlobal(t,"fetch",async(input,init)=>{
    assert.equal(String(input),url);events.push("fetch");fetches.push(init);
    return new Response(Uint8Array.from(bytes),{status:200,headers:{"content-length":"7"}});
  });
  replaceGlobal(t,"createImageBitmap",async(blob,options)=>{
    events.push("decode");
    assert.equal(blob.size,bytes.length);
    assert.deepEqual(new Uint8Array(await blob.arrayBuffer()),bytes);
    assert.deepEqual(options,{premultiplyAlpha:"none",colorSpaceConversion:"none"});
    const record={closed:0,image:{width:1,height:1,data:Uint8ClampedArray.of(...BLUE),
      close(){record.closed++;events.push("bitmap-close");assert.equal(record.closed,1);}}};
    bitmaps.push(record);return record.image;
  });
  return {events,fetches,bitmaps,get rawAttempts(){return rawAttempts;},get actualUploads(){return actualUploads;}};
}
const settle=work=>work.then(id=>({ok:true,id}),error=>({ok:false,name:error?.name,message:String(error?.message??error)}));
const marker=(entry,kind,row)=>console.log("R50_TEXTURE_COMMIT "+JSON.stringify({entry,kind,...row}));
function options(ctl,h,{abort=false,owner}={}){
  let colorReads=0,filterReads=0;
  return {input:{get filter(){filterReads++;return "nearest";},get colorSpace(){
    colorReads++;h.events.push("color-get");
    if(abort){h.events.push("caller-abort");ctl.abort();}
    if(owner){h.events.push("owner-dispose");owner();}
    return "linear";
  }},get colorReads(){return colorReads;},get filterReads(){return filterReads;}};
}
function readFetch(h,opted){
  assert.equal(h.fetches.length,1);
  if(opted){assert.ok(h.fetches[0]?.signal instanceof AbortSignal);}
  else assert.equal(h.fetches[0],undefined);
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R50 legacy decoded getter retains two-argument actual upload",async t=>{
    const f=fixture(t,Engine),ctl=new AbortController(),h=setup(t,Raw),o=options(ctl,h,{abort:true});
    const r=await settle(f.engine.textures.load(url,o.input));
    readFetch(h,false);
    assert.equal(ctl.signal.aborted,true);assert.equal(r.ok,true);
    assert.equal(h.rawAttempts,1);assert.equal(h.actualUploads,1);assert.equal(h.bitmaps[0].closed,1);
    assert.deepEqual(h.events,["fetch","decode","color-get","caller-abort","raw-upload","bitmap-close"]);
    assert.equal(o.colorReads,1);assert.equal(o.filterReads,2);
    marker(entry,"legacy",{events:h.events.slice(),readCount:o.colorReads,filterReads:o.filterReads,closed:h.bitmaps[0].closed,uploads:h.actualUploads,red:f.before.rgba,blue:f.blue(r.id)});
  });

  test(entry+": R50 opt-in live upload and already-aborted admission remain controls",async t=>{
    const f=fixture(t,Engine),ctl=new AbortController(),h=setup(t,Raw),o=options(ctl,h);
    const r=await settle(f.engine.textures.load(url,o.input,{signal:ctl.signal,maxSourceBytes:bytes.length}));
    readFetch(h,true);
    assert.equal(r.ok,true);assert.equal(ctl.signal.aborted,false);
    assert.equal(h.rawAttempts,1);assert.equal(h.actualUploads,1);assert.equal(h.bitmaps[0].closed,1);
    assert.deepEqual(h.events,["fetch","decode","color-get","raw-upload","bitmap-close"]);
    assert.equal(o.colorReads,1);assert.equal(o.filterReads,2);
    const blue=f.blue(r.id);
    const already=new AbortController();already.abort();
    const blocked=options(already,h);
    const before=h.events.slice();
    const result=await settle(f.engine.textures.load(url,blocked.input,{signal:already.signal,maxSourceBytes:bytes.length}));
    assert.equal(result.ok,false);assert.equal(result.name,"AbortError");
    assert.equal(blocked.colorReads,0);assert.equal(blocked.filterReads,1);
    assert.deepEqual(h.events,before);assert.equal(h.rawAttempts,1);assert.equal(h.actualUploads,1);assert.equal(h.bitmaps.length,1);
    f.unchanged();
    marker(entry,"positive",{events:before,readCount:o.colorReads,filterReads:o.filterReads,closed:h.bitmaps[0].closed,uploads:h.actualUploads,preAborted:{name:result.name,colorReads:blocked.colorReads,filterReads:blocked.filterReads},red:f.before.rgba,blue});
  });

  test(entry+": R50 opt-in abort inside decoded option getter precedes raw upload",async t=>{
    const f=fixture(t,Engine),ctl=new AbortController(),h=setup(t,Raw),o=options(ctl,h,{abort:true});
    const r=await settle(f.engine.textures.load(url,o.input,{signal:ctl.signal,maxSourceBytes:bytes.length}));
    readFetch(h,true);
    assert.equal(ctl.signal.aborted,true);assert.equal(h.fetches[0].signal.aborted,true);
    assert.equal(h.bitmaps.length,1);assert.equal(h.bitmaps[0].closed,1);
    const events=h.events.slice(),rawAttempts=h.rawAttempts,uploads=h.actualUploads;
    const blue=r.ok?f.blue(r.id):null;
    f.unchanged();
    // Independent ID oracle: the rejected upload must not allocate a texture.
    const next=f.engine.textures.create({width:1,height:1,data:Uint8Array.of(...BLUE)});
    f.engine.textures.remove(next);
    f.unchanged();
    const row={events,colorReads:o.colorReads,filterReads:o.filterReads,closed:h.bitmaps[0].closed,rawAttempts,uploads,ok:r.ok,error:r.ok?null:r.name,nextDelta:next-f.prior,red:f.before.rgba,unexpectedBlue:blue};
    marker(entry,"abort",row);
    assert.deepEqual({events,colorReads:row.colorReads,filterReads:row.filterReads,closed:row.closed,rawAttempts,uploads,ok:row.ok,error:row.error,nextDelta:row.nextDelta,unexpectedBlue:blue},
      {events:["fetch","decode","color-get","caller-abort","bitmap-close"],colorReads:1,filterReads:2,closed:1,rawAttempts:0,uploads:0,ok:false,error:"AbortError",nextDelta:1,unexpectedBlue:null},
      "R50 caller cancellation during decoded option materialization must reject before upload");
  });

  test(entry+": R50 disposal inside decoded getter cannot reach stale raw in either transport",async t=>{
    const healthy=fixture(t,Engine),owners=[fixture(t,Engine),fixture(t,Engine)];
    let stale=false;
    const h=setup(t,Raw,{stale:()=>stale}),rows=[];
    for(const [i,f] of owners.entries()){
      const ctl=new AbortController(),start=h.events.length,rawStart=h.rawAttempts,uploadStart=h.actualUploads;
      const o=options(ctl,h,{owner:()=>{f.engine.dispose();stale=true;}});
      const mode=i===0?"legacy":"opt-in";
      const r=await settle(i===0?f.engine.textures.load(url,o.input):f.engine.textures.load(url,o.input,{signal:ctl.signal,maxSourceBytes:bytes.length}));
      stale=false;
      assert.equal(h.bitmaps.length,i+1);assert.equal(h.bitmaps[i].closed,1);
      if(i===0)assert.equal(h.fetches[i],undefined);else assert.ok(h.fetches[i]?.signal instanceof AbortSignal);
      assert.equal(ctl.signal.aborted,false);
      rows.push({mode,events:h.events.slice(start),colorReads:o.colorReads,filterReads:o.filterReads,closed:h.bitmaps[i].closed,rawAttempts:h.rawAttempts-rawStart,uploads:h.actualUploads-uploadStart,ok:r.ok,message:r.ok?null:r.message});
    }
    healthy.unchanged();
    marker(entry,"owner",{rows,healthy:healthy.before.rgba});
    const expected=["legacy","opt-in"].map(mode=>({mode,events:["fetch","decode","color-get","owner-dispose","bitmap-close"],colorReads:1,filterReads:2,closed:1,rawAttempts:0,uploads:0,ok:false,message:disposed}));
    assert.deepEqual(rows,expected,"R50 decoded materialization must recheck the owner before raw upload");
  });
}
