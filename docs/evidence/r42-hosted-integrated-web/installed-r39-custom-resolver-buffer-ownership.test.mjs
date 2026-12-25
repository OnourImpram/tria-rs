// R39 test-first: define the lifetime of independently returned custom
// FileResolver sidecar bytes. Actual asset-capable WASM, CPU drawing only.
// No network, browser, shared/detached memory, or stale native pointer.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { initTriaSync, TriaEngine } from "@tria-rs/web/gpu";
import { TriaEngine as RawAsset } from "@tria-rs/web/wasm/tria_wasm_gpu.js";

const originalFetch = globalThis.fetch;
before(() => {
  initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))));
  globalThis.fetch = () => { throw Error("unexpected network in R39 custom resolver fixture"); };
});
after(() => { globalThis.fetch = originalFetch; });

const WIDTH = 96, HEIGHT = 64;
const NAMES = ["left.bin", "right.bin"];
const COLORS = { red: [255, 0, 0, 255], black: [0, 0, 0, 255] };
const SAMPLE = [[35,34],[60,34]];
const LEFT = [-1.25,-.5,0, -.25,-.5,0, -.75,.5,0];
const RIGHT = [.25,-.5,0, 1.25,-.5,0, .75,.5,0];
const BYTES = [LEFT, RIGHT].map(values => {
  const bytes = new Uint8Array(36), view = new DataView(bytes.buffer);
  values.forEach((v,i) => view.setFloat32(i*4,v,true));
  return bytes;
});
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const HASHES = BYTES.map(hash);
const BOXES = [
  {min:[-1.25,-.5,0],max:[-.25,.5,0],center:[-.75,0,0],size:[1,1,0]},
  {min:[.25,-.5,0],max:[1.25,.5,0],center:[.75,0,0],size:[1,1,0]},
];
const DOCUMENT = {
  asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
  buffers:NAMES.map(uri=>({uri,byteLength:36})),
  bufferViews:NAMES.map((_,buffer)=>({buffer,byteLength:36,target:34962})),
  accessors:BOXES.map((b,bufferView)=>({bufferView,componentType:5126,count:3,type:"VEC3",min:b.min,max:b.max})),
  materials:[{name:"red",doubleSided:true,pbrMetallicRoughness:{baseColorFactor:[1,0,0,1],metallicFactor:0},extensions:{KHR_materials_unlit:{}}}],
  meshes:[0,1].map(i=>({primitives:[{attributes:{POSITION:i},material:0}]})),
  nodes:[{mesh:0,name:"Left"},{mesh:1,name:"Right"}],
  scenes:[{nodes:[0,1]}],scene:0,
};
const TEXT = JSON.stringify(DOCUMENT);
const SOURCE_BYTES = Buffer.byteLength(TEXT);
const PROGRESS = [
  {phase:"source",sourceBytes:SOURCE_BYTES,dependencyBytes:0,resourcesCompleted:0,resourcesTotal:0},
  {phase:"dependencies",sourceBytes:SOURCE_BYTES,dependencyBytes:0,resourcesCompleted:0,resourcesTotal:2},
  {phase:"dependencies",sourceBytes:SOURCE_BYTES,dependencyBytes:36,resourcesCompleted:0,resourcesTotal:2,uri:NAMES[0]},
  {phase:"dependencies",sourceBytes:SOURCE_BYTES,dependencyBytes:36,resourcesCompleted:1,resourcesTotal:2,uri:NAMES[0]},
  {phase:"dependencies",sourceBytes:SOURCE_BYTES,dependencyBytes:72,resourcesCompleted:1,resourcesTotal:2,uri:NAMES[1]},
  {phase:"dependencies",sourceBytes:SOURCE_BYTES,dependencyBytes:72,resourcesCompleted:2,resourcesTotal:2,uri:NAMES[1]},
  {phase:"import",sourceBytes:SOURCE_BYTES,dependencyBytes:72,resourcesCompleted:2,resourcesTotal:2},
];

function makeEngine() {
  const e = new TriaEngine(WIDTH,HEIGHT);
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.1,far:100});
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  return e;
}
function pixel(rgba,x,y) { return [...rgba.subarray(4*(y*WIDTH+x),4*(y*WIDTH+x+1))]; }
function observe(e) {
  const rgba=Uint8Array.from(e.renderCpu());
  assert.equal(rgba.length,WIDTH*HEIGHT*4);
  assert.deepEqual(pixel(rgba,0,0),COLORS.black);
  let nonblank=0;
  for(let i=0;i<rgba.length;i+=4){
    assert.equal(rgba[i+3],255);
    if(rgba[i]||rgba[i+1]||rgba[i+2])nonblank++;
  }
  return {
    rgba:hash(rgba),scene:hash(e.exportSceneJson()),frame:e.telemetry().frame_count,
    nodes:e.scene.ids(),picks:SAMPLE.map(([x,y])=>e.pickPixel(x,y)?.nodeId??null),
    pixels:SAMPLE.map(([x,y])=>pixel(rgba,x,y)),centerPixel:pixel(rgba,WIDTH/2,HEIGHT/2),
    corner:pixel(rgba,0,0),rgbaBytes:rgba.length,nonblank,
  };
}

function resolver(mode) {
  // Reserve four guard bytes before, between (when applicable), and after
  // returned subviews. No buffer is detached or mutated after the second call.
  const storage = new Uint8Array(mode==="disjoint"?84:44).fill(165);
  const scratch = storage.subarray(4,40);
  const disjoint = [scratch, storage.subarray(44,80)];
  const calls=[], progress=[], returned=[];
  function read(...args) {
    const i=calls.length;
    assert.equal(args.length,1,"exact one-argument FileResolver contract");
    assert.equal(args[0],NAMES[i],"same unique literal URI order");
    if(i===1)assert.deepEqual(progress.at(-1),PROGRESS[3],"first dependency completed before second callback");
    calls.push(args[0]);
    const bytes=mode==="independent"?new Uint8Array(36):mode==="disjoint"?disjoint[i]:scratch;
    bytes.set(BYTES[i]);
    returned.push({uri:args[0],bytes:bytes.byteLength,sha256:hash(bytes),offset:bytes.byteOffset});
    return bytes;
  }
  function intact() {
    assert.deepEqual([...storage.subarray(0,4)],[165,165,165,165]);
    assert.deepEqual([...storage.subarray(40,44)],[165,165,165,165]);
    if(mode==="disjoint")assert.deepEqual([...storage.subarray(80,84)],[165,165,165,165]);
  }
  return {read,calls,progress,returned,intact,report:p=>progress.push({...p})};
}

// The spy only reads the actual plain Map at the synchronous, LIVE raw
// adoption seam. It forwards normally to the real native importer for all
// admitted models; the budget-rejected route must not enter at all.
function spyRaw() {
  const proto=RawAsset.prototype, d=Object.getOwnPropertyDescriptor(proto,"load_gltf");
  assert.equal(typeof d?.value,"function");
  const admissions=[];
  Object.defineProperty(proto,"load_gltf",{...d,value:function(...args){
    assert.equal(args.length,4);
    assert.equal(args[0],TEXT);assert.equal(args[2],"two sidecars");assert.equal(args[3],false);
    const files=args[1];assert.ok(files instanceof Map);
    assert.deepEqual([...files.keys()],NAMES);
    const views=NAMES.map(n=>files.get(n));
    assert.ok(views.every(v=>v instanceof Uint8Array&&v.byteLength===36));
    admissions.push({hashes:views.map(hash),lengths:views.map(v=>v.byteLength),
      offsets:views.map(v=>v.byteOffset),sameBacking:views[0].buffer===views[1].buffer});
    return Reflect.apply(d.value,this,args);
  }});
  return {admissions,restore:()=>Object.defineProperty(proto,"load_gltf",d)};
}
function requireInput(r, mode, budget) {
  assert.deepEqual(r.calls,NAMES);
  assert.deepEqual(r.returned.map(x=>[x.uri,x.bytes,x.sha256,x.offset]),NAMES.map((uri,i)=>[uri,36,HASHES[i],mode==="independent"?0:mode==="disjoint"?4+40*i:4]));
  assert.notEqual(HASHES[0],HASHES[1]);
  assert.deepEqual(r.progress,budget?PROGRESS.slice(0,4):PROGRESS);
  r.intact();
}

async function admitted(mode) {
  const e=makeEngine(),r=resolver(mode),spy=spyRaw();
  try {
    const model=await e.models.loadGltf(TEXT,r.read,{name:"two sidecars",lights:false},
      {concurrency:1,maxDependencyBytes:72,maxResourceBytes:36,onProgress:r.report});
    requireInput(r,mode,false);
    assert.equal(spy.admissions.length,1,"one actual native import");
    const ids=[model.find("Left"),model.find("Right")];
    assert.ok(ids.every(Number.isInteger)&&ids[0]!==ids[1]);
    assert.deepEqual(e.scene.getGeometries(ids[0]).length,1);
    assert.deepEqual(e.scene.getGeometries(ids[1]).length,1);
    const bounds=ids.map(id=>e.scene.worldBounds(id));
    const observed=observe(e);
    assert.equal(observed.nodes.length,3);assert.equal(observed.frame,1);
    // Every triangle vertex is in front of the camera and the two sample
    // centers were chosen analytically from this fixed perspective setup.
    return {mode,sourceBytes:SOURCE_BYTES,returnedHashes:HASHES,returned:r.returned,calls:r.calls,
      progress:r.progress,raw:spy.admissions[0],ids,bounds,observed,guardBytesIntact:true};
  } finally {spy.restore();e.dispose();}
}
function requireDistinct(v) {
  assert.deepEqual(v.raw.hashes,HASHES);
  assert.deepEqual(v.bounds,BOXES);
  assert.deepEqual(v.observed.picks,v.ids);
  assert.deepEqual(v.observed.pixels,[COLORS.red,COLORS.red]);
  assert.deepEqual(v.observed.centerPixel,COLORS.black);
  assert.ok(v.observed.nonblank>0,"real visible triangles");
}
function witness(v) {console.log("R39_RESOLVER_OWNERSHIP_WITNESS "+JSON.stringify(v));}

test("R39 independently returned sidecars keep two actual triangle geometries",async()=>{
  const reference=await admitted("independent");
  requireDistinct(reference);
  witness({case:"independent",value:reference});
});

test("R39 one recycled resolver scratch retains the first completed resource",async()=>{
  const reference=await admitted("independent");requireDistinct(reference);
  const target=await admitted("scratch");
  // Preserve actual raw map bytes, bounds, CPU pixels and picks before
  // asserting the proposed ownership semantics. The baseline may alias.
  witness({case:"scratch",reference,target});
  assert.deepEqual(target.raw.hashes,HASHES,"R39_RESOLVER_SNAPSHOT_REQUIRED: first completed resource");
  requireDistinct(target);
  assert.deepEqual(target.observed,reference.observed,"entire actual CPU render/scene/pick equality");
});

test("R39 ordinary disjoint subviews of one buffer retain both distinct geometries",async()=>{
  const reference=await admitted("independent");requireDistinct(reference);
  const target=await admitted("disjoint");requireDistinct(target);
  assert.deepEqual(target.observed,reference.observed);
  witness({case:"disjoint",reference,target});
});

test("R39 recycled scratch aggregate budget rejects before adoption and preserves scene",async()=>{
  const e=makeEngine(),r=resolver("scratch");
  const id=e.scene.addPrimitive("prior","sphere",e.materials.create({unlit:true,baseColor:[0,1,0,1]}),[0,0,0],.6);
  const old=observe(e),center=e.pickPixel(WIDTH/2,HEIGHT/2)?.nodeId;
  assert.equal(center,id);assert.deepEqual(old.centerPixel,[0,255,0,255]);
  const spy=spyRaw();
  try{
    let failure;
    try{
      await e.models.loadGltf(TEXT,r.read,{name:"two sidecars",lights:false},
        {concurrency:1,maxDependencyBytes:71,maxResourceBytes:36,onProgress:r.report});
    }catch(error){failure=error;}
    assert.ok(failure instanceof RangeError);assert.equal(failure.message,"asset dependency byte limit exceeded");
    requireInput(r,"scratch",true);assert.equal(spy.admissions.length,0);
    const after=observe(e);
    assert.deepEqual({...after,frame:old.frame},old,"failed load preserves real prior scene, pixels and picks");
    assert.equal(after.frame,old.frame+1);assert.equal(e.pickPixel(WIDTH/2,HEIGHT/2)?.nodeId,center);
    witness({case:"budget",calls:r.calls,returned:r.returned,progress:r.progress,rawAttempts:spy.admissions.length,
      error:{name:failure.name,message:failure.message},before:old,after,center:[center,e.pickPixel(WIDTH/2,HEIGHT/2)?.nodeId],guardBytesIntact:true});
  }finally{spy.restore();e.dispose();}
});
