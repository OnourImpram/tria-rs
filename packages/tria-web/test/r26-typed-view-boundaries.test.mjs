import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import { runInNewContext } from "node:vm";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const wasm = suffix => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`,import.meta.url));
before(()=>{cpu.initTriaSync(wasm(""));gpu.initTriaSync(wasm("_gpu"));});
const shape=[-1,0,0,1,0,0,0,1,0];
const updated=[-2,0,0,2,0,0,0,2,0];
const quad={
  positions:[-1,-1,0,1,-1,0,1,1,0,-1,1,0],
  indices:[0,1,2,0,2,3],uvs:[0,0,1,0,1,1,0,1],
};
const localView=(Ctor,values)=>new Ctor([7,8,9,10,...values,11,12]).subarray(4,4+values.length);
const foreignView=(type,values)=>runInNewContext(
  `new ${type}([7,8,9,10,...values,11,12]).subarray(4,4+values.length)`,
  {values},
);
// Only overreport metadata in these tests, never underallocate a
// wasm-bindgen transfer. The real view remains the supported input.
function overreport(view,field,extra){
  const real=view[field];
  Object.defineProperty(view,field,{value:real+extra});
  return view;
}
function imageNode(e,texture){
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
  const material=e.materials.create({unlit:true,texture});
  e.scene.addMesh("image",e.geometries.create(quad),material);
  return material;
}

for(const [module,sdk] of [["CPU",cpu],["GPU module",gpu]]){
  test(`${module}: geometry positions use the actual typed subarray on create`,()=>{
    const e=new sdk.TriaEngine(16,16);
    try{
      const reference=e.geometries.create({positions:shape,topology:"points"});
      const data=overreport(localView(Float32Array,shape),"length",3);
      const id=e.geometries.create({positions:data,topology:"points"});
      assert.equal(e.geometries.info(id).vertices,3);
      assert.deepEqual(e.geometries.info(id),e.geometries.info(reference));
      // Signed coordinates and genuine foreign views remain supported.
      const foreign=e.geometries.create({positions:foreignView("Float32Array",shape),topology:"points"});
      assert.deepEqual(e.geometries.info(foreign),e.geometries.info(reference));
    }finally{e.dispose();}
  });

  test(`${module}: editing geometry uses the actual typed subarray without adding vertices`,()=>{
    const e=new sdk.TriaEngine(16,16);
    try{
      const id=e.geometries.create({positions:shape,topology:"points"});
      const reference=e.geometries.create({positions:updated,topology:"points"});
      e.geometries.update(id,{positions:overreport(localView(Float32Array,updated),"length",3)});
      assert.equal(e.geometries.info(id).vertices,3);
      assert.deepEqual(e.geometries.info(id),e.geometries.info(reference));
      const before=e.geometries.info(id);
      assert.throws(()=>e.geometries.update(id,{positions:new Float32Array([NaN,0,0,1,0,0,0,1,0])}));
      assert.deepEqual(e.geometries.info(id),before);
    }finally{e.dispose();}
  });

  test(`${module}: indices use intrinsic length; legitimate Uint16 and integral Float32 remain supported`,()=>{
    const e=new sdk.TriaEngine(16,16);
    try{
      const id=e.geometries.create({positions:shape,indices:overreport(localView(Uint32Array,[0,1,2]),"length",1)});
      const before=e.geometries.info(id);
      assert.equal(before.indices,3);
      e.geometries.update(id,{indices:overreport(foreignView("Uint16Array",[0,1,2]),"length",1)});
      assert.deepEqual(e.geometries.info(id),before);
      e.geometries.update(id,{indices:localView(Float32Array,[0,1,2])});
      assert.deepEqual(e.geometries.info(id),before);
      assert.throws(()=>e.geometries.update(id,{indices:Float32Array.of(-1,1,2)}),/expected the number of a vertex/);
      assert.deepEqual(e.geometries.info(id),before);
    }finally{e.dispose();}
  });

  test(`${module}: texture create and update use actual unsigned byte-view layout`,()=>{
    const e=new sdk.TriaEngine(32,32);
    try{
      const pixel=data=>({width:1,height:1,data});
      const red=[255,0,0,255],green=[0,255,0,255];
      const reference=e.textures.create(pixel(Uint8Array.from(red)),{filter:"nearest"});
      const material=imageNode(e,reference);
      const redFrame=e.renderCpu();
      const center=(16*32+16)*4;
      assert.deepEqual([...redFrame.subarray(center,center+4)],red);
      const actual=e.textures.create(pixel(overreport(localView(Uint8Array,red),"byteLength",4)),{filter:"nearest"});
      assert.deepEqual(e.textures.size(actual),[1,1]);
      e.materials.update(material,{texture:actual});
      assert.deepEqual(e.renderCpu(),redFrame);
      e.textures.update(actual,pixel(overreport(foreignView("Uint8ClampedArray",green),"byteLength",4)));
      const greenFrame=e.renderCpu();
      assert.deepEqual([...greenFrame.subarray(center,center+4)],green);
      e.textures.update(reference,pixel(Uint8Array.from(green)));
      e.materials.update(material,{texture:reference});
      assert.deepEqual(e.renderCpu(),greenFrame);
      const bad=pixel(new Uint8Array(8));
      assert.throws(()=>e.textures.create(bad),/has 8 bytes, expected 4/);
      assert.throws(()=>e.textures.update(reference,bad),/has 8 bytes, expected 4/);
      assert.throws(()=>e.textures.update(reference,pixel(new Int8Array(4))),TypeError);
      assert.equal(e.textures.create(pixel(Uint8Array.from(red))),actual+1);
      assert.deepEqual(e.renderCpu(),greenFrame);
    }finally{e.dispose();}
  });

  test(`${module}: splat streams use true record count even for overreported views`,()=>{
    const e=new sdk.TriaEngine(8,8);
    try{
      const packed=localView(Float32Array,[0,0,0,1,1,1,0,0,0,1,1,0,0,1]);
      assert.equal(e.splats.loadPacked(overreport(packed,"length",1)),1);
      assert.equal(e.telemetry().splats,1);
      assert.throws(()=>e.splats.loadPacked(new Float32Array(13)),/multiple of 14/);
      assert.equal(e.telemetry().splats,1);
      assert.equal(e.splats.loadPacked(new Float32Array(0)),0);
      assert.equal(e.telemetry().splats,0);
    }finally{e.dispose();}
  });

  test(`${module}: shader parameters respect the real view including signed and zero values`,()=>{
    const e=new sdk.TriaEngine(8,8);
    try{
      const params=overreport(localView(Float32Array,[-.5,0,.25]),"length",14);
      const id=e.shaderGraph.compilePreset("hologram",params);
      assert.equal(id,0);
      assert.ok(e.shaderGraph.getWgsl(id));
      assert.throws(()=>e.shaderGraph.compilePreset("hologram",new Float32Array(17)),/at most 16/);
      assert.equal(e.shaderGraph.compilePreset("hologram",new Float32Array(0)),1);
    }finally{e.dispose();}
  });
}

const ribbon=readFileSync(new URL("../../../crates/tria-assets/fixtures/ribbon.glb",import.meta.url));
const pose=e=>{
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
};
function modelSnapshot(e,model){
  return {clips:model.clips,warnings:model.warnings,
    nodes:e.scene.ids(model.root).length,bounds:e.scene.worldBounds(model.root),frame:e.renderCpu()};
}
function foreignBuffer(values){
  return runInNewContext("new Uint8Array(values).buffer",{values});
}
for(const kind of ["Uint8Array","ArrayBuffer"]){
  test(`asset module: actual GLB bytes from another realm import exactly as local ${kind}`,()=>{
    const e=new gpu.TriaEngine(32,32);
    try{
      pose(e);
      const local=e.models.loadGlb(ribbon);
      const reference=modelSnapshot(e,local);
      local.remove();
      const data=kind==="ArrayBuffer"?foreignBuffer([...ribbon]):foreignView("Uint8Array",[...ribbon]);
      assert.equal(data instanceof globalThis[kind],false,"genuine foreign realm");
      const imported=e.models.loadGlb(data);
      assert.deepEqual(modelSnapshot(e,imported),reference);
      assert.ok(imported.find("Ribbon")!==undefined);
      imported.remove();
      assert.deepEqual(e.scene.ids(),[]);
      // The local nonzero subarray path also honors intrinsic length.
      const padded=overreport(localView(Uint8Array,[...ribbon]),"length",4);
      const repeated=e.models.loadGlb(padded);
      assert.deepEqual(modelSnapshot(e,repeated),reference);
      repeated.remove();
      assert.throws(()=>e.models.loadGlb(new Int8Array(ribbon.length)),TypeError);
      assert.deepEqual(e.scene.ids(),[]);
    }finally{e.dispose();}
  });

  test(`asset module: external glTF resolver accepts genuine foreign ${kind}`,async()=>{
    const e=new gpu.TriaEngine(32,32);
    try{
      pose(e);
      const length=ribbon.readUInt32LE(12);
      const json=JSON.parse(ribbon.subarray(20,20+length).toString());
      const binary=[...ribbon.subarray(20+length+8)];
      json.buffers[0].uri="ribbon.bin";
      const local=await e.models.loadGltf(json,()=>Uint8Array.from(binary));
      const reference=modelSnapshot(e,local);
      local.remove();
      const data=kind==="ArrayBuffer"?foreignBuffer(binary):foreignView("Uint8Array",binary);
      const requested=[];
      const imported=await e.models.loadGltf(json,async uri=>{requested.push(uri);return data;});
      assert.deepEqual(requested,["ribbon.bin"]);
      assert.deepEqual(modelSnapshot(e,imported),reference);
      imported.remove();
      await assert.rejects(e.models.loadGltf(json,()=>new DataView(new ArrayBuffer(8))),TypeError);
      assert.deepEqual(e.scene.ids(),[]);
    }finally{e.dispose();}
  });
}
