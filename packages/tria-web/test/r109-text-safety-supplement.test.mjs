// R109 SAFETY SUPPLEMENT, test-only proposed Web policy. The first frozen
// r109-text-geometry fixture remains unchanged. OLD proves only missing API.
// The prospective contract here separates source, output and text-length limits.
// It does not assert a measured/native preallocation work budget.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initGpu, TriaEngine as Gpu } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as GpuRaw } from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initGpu(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const sha=b=>createHash("sha256").update(b).digest("hex");
const FONT=Buffer.from("AAEAAAAHAEAAAgAwY21hcABnAIAAAAB8AAAANGdseWYLdQiBAAAAsAAAAFxoZWFkYcxDmgAAAQwAAAA2aGhlYQMh/zsAAAFEAAAAJGhtdHgGQACWAAABaAAAAAxsb2NhAAAAgAAAAXQAAAAQbWF4cAAIABAAAAGEAAAAIAAAAAEAAwABAAAADAAEACgAAAAGAAQAAQACAEkAT///AAAASQBP////uP+zAAEAAAAAAAAAAQBkAAABLAK8AAMAAAEBAQEAZAAAAMgAAAAAArwAAP1EAAAAAgAyAAACigK8AAMABwAAAQEBAQEBAQEAMgAAAlgAAP4+ASwAAP7UAAACvAAA/UQAlgAAAZAAAAABAAAAAAAAAAAAAF8PPPUAAAPoAAAAAAAAAAAAAAAAAAAAAAAAAAACvAK8AAAAAAAAAAEAAAAAAAEAAAMg/zgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADAfQAAAGQAGQCvAAyAAAAAAAAAAAAAAAkAAAAXAABAAAAAwAQAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "base64");
assert.equal(FONT.length,420);
assert.equal(sha(FONT),"2d5e56d3456f7d81758a7c10816728edc173d9b1f7b0c13634c984000e88b26a");
// Existing Web geometry imports use 8 MiB source. Here use that as a
// prospective separate source ceiling; ratify before treating as product gate.
const SOURCE_CAP=8*1024*1024;
const MAX_OUTPUT=16*1024*1024; // prospective Web text output policy, not a native cap
const MAX_SCALARS=1024;
// Native static immutable payload: repr(C) Vertex = 3+3+2 F32 =32B,
// u32 indices =4B. I depth .2: 24 verts, 36 indices, no extra streams.
const SOLID_I_BYTES=24*32+36*4;
assert.equal(SOLID_I_BYTES,912);
assert.ok(SOLID_I_BYTES-1>FONT.length,"output cap failure cannot be font-source size");
const P=[.1,0,0,.3,0,0,.3,.7,0,.1,.7,0], I=[0,1,2,0,2,3];
const N=[0,0,1,0,0,1,0,0,1,0,0,1], U=[0,0,1,0,1,1,0,1];
const rawOpts=(size=1,depth=.2,bevel=0,segments=0)=>new Float64Array([size,depth,bevel,segments]);
const sdkGeometry=e=>e.geometries.create({positions:P,indices:I,normals:N,uvs:U});
const rawGeometry=r=>r.create_geometry(new Float32Array(P),new Uint32Array(I),new Float32Array(N),new Float32Array(U));
const missingId=id=>error=>error instanceof Error && new RegExp("geometryId.*"+id+".*no such object").test(error.message);
const errInfo=e=>({name:e.name,message:e.message});
const mark=row=>console.log("R109_TEXT_SAFETY "+JSON.stringify(row));
function expectError(fn,kind,patterns) {
  let seen;
  assert.throws(fn,e=>{
    seen=e;
    const klass=kind==="input"?e instanceof TypeError:kind==="range"?(e instanceof RangeError||e instanceof TypeError):
      e instanceof Error && !(e instanceof WebAssembly.RuntimeError);
    return klass&&patterns.every(p=>p.test(e.message));
  },"wrong rejection path/class/message; a generic throw is not a correct negative");
  return errInfo(seen);
}
const outputReason=[/(?:output|payload|mesh|geometry)/i,/(?:max.?bytes|budget|limit)/i];
const sourceReason=[/(?:source|font)/i,/(?:byte|limit|size)/i];
const textReason=[/text/i,/(?:length|limit|scalar|character|code.?point)/i];
const sizeReason=[/size/i], depthReason=[/depth/i], bevelReason=[/bevel/i];
const bytesTypeReason=[/(?:font|file|ordinary|shared|buffer|Uint8Array)/i];
function healthySdk(t,Engine) {
  const e=new Engine(80,80);t.after(()=>e.dispose());
  const initial=sdkGeometry(e);assert.equal(initial,0);
  const attrs=e.geometries.readAttributes(initial);
  assert.equal(attrs.positions.byteLength+attrs.normals.byteLength+attrs.uvs.byteLength+attrs.indices.byteLength,152);
  assert.equal(attrs.uvs1,null);assert.equal(attrs.sourceUv0,null);assert.equal(attrs.colors,null);assert.equal(attrs.tangents,null);
  assert.throws(()=>e.geometries.readMesh(1),missingId(1));
  assert.equal(sdkGeometry(e),1);e.geometries.remove(1);
  assert.throws(()=>e.geometries.readMesh(1),missingId(1));
  assert.equal(sdkGeometry(e),2,"removed geometry IDs may not be recycled");
  return e;
}
function healthyRaw(t,Raw) {
  const r=new Raw(80,80);t.after(()=>r.free());
  assert.equal(rawGeometry(r),0);
  let packet=r.geometry_attributes_snapshot(0,MAX_OUTPUT);
  const p=new DataView(packet.buffer,packet.byteOffset,packet.byteLength);
  assert.deepEqual([p.getUint32(0,true),p.getUint32(4,true),p.getUint32(8,true),p.getUint32(12,true),p.getUint32(16,true)],[1,0,4,6,0]);
  assert.equal(packet.length,20+152);
  assert.throws(()=>r.geometry_mesh_snapshot(1,MAX_OUTPUT),missingId(1));
  assert.equal(rawGeometry(r),1);r.remove_geometry(1);
  assert.throws(()=>r.geometry_mesh_snapshot(1,MAX_OUTPUT),missingId(1));
  assert.equal(rawGeometry(r),2);
  return r;
}
function sdkBoundary(e,id,count,indices,bytes) {
  const a=e.geometries.readAttributes(id,bytes);
  assert.equal(a.topology,"triangles");
  assert.equal(a.positions.length,count*3);assert.equal(a.normals.length,count*3);
  assert.equal(a.uvs.length,count*2);assert.equal(a.indices.length,indices);
  for(const key of ["uvs1","sourceUv0","colors","tangents"])assert.equal(a[key],null);
  assert.ok([a.positions,a.normals,a.uvs].every(v=>v.every(Number.isFinite)));
  assert.ok(a.indices.every(i=>i<count));
  assert.equal(a.positions.byteLength+a.normals.byteLength+a.uvs.byteLength+a.indices.byteLength,bytes);
}
function rawBoundary(r,id,count,indices,bytes) {
  const p=r.geometry_attributes_snapshot(id,bytes),v=new DataView(p.buffer,p.byteOffset,p.byteLength);
  assert.deepEqual([v.getUint32(0,true),v.getUint32(4,true),v.getUint32(8,true),v.getUint32(12,true),v.getUint32(16,true)],[1,0,count,indices,0]);
  assert.equal(p.byteLength,20+bytes);
  for(let at=20;at<20+count*32;at+=4) assert.ok(Number.isFinite(v.getFloat32(at,true)));
  for(let at=20+count*32;at<p.byteLength;at+=4)assert.ok(v.getUint32(at,true)<count);
}
for(const [entry,Engine,Raw] of [["base",Base,BaseRaw],["gpu-entry-cpu",Gpu,GpuRaw]]){
  test(entry+" R109 safety healthy SDK allocator/payload control",t=>{
    const e=healthySdk(t,Engine);
    mark({entry,case:"healthy-sdk-id-payload",knownId:2,payload:152,telemetry:e.telemetry()});
  });
  test(entry+" R109 safety healthy raw allocator/payload control",t=>{
    const r=healthyRaw(t,Raw);
    mark({entry,case:"healthy-raw-id-payload",knownId:2,payload:152,telemetry:JSON.parse(r.telemetry_json())});
  });
  test(entry+" R109 safety SDK output/source/text boundary and atomic ID rejection",t=>{
    const e=healthySdk(t,Engine);
    assert.equal(typeof e.geometries.fromText,"function","R109 SDK fromText must exist before safety controls execute");
    // Deliberately oversized backing store, but exact 420B admitted subview.
    // Source limits concern the view itself, not unrelated backing bytes.
    const huge=new Uint8Array(SOURCE_CAP+1);huge.set(FONT,17);
    const view=huge.subarray(17,17+FONT.length);
    const good=e.geometries.fromText(view,"I",{size:1,depth:.2,maxBytes:SOLID_I_BYTES});
    assert.equal(good,3);sdkBoundary(e,good,24,36,SOLID_I_BYTES);
    const long=e.geometries.fromText(FONT,"I".repeat(MAX_SCALARS),{size:1,depth:0,maxBytes:MAX_OUTPUT});
    assert.equal(long,4);
    sdkBoundary(e,long,MAX_SCALARS*4,MAX_SCALARS*6,MAX_SCALARS*152);
    let next=5;
    const state=()=>({telemetry:e.telemetry(),scene:e.exportSceneJson(),anchor:e.geometries.readAttributes(good)});
    const stable=state();
    const cases=[
      ["output-one-byte-under",()=>e.geometries.fromText(FONT,"I",{size:1,depth:.2,maxBytes:SOLID_I_BYTES-1}),"native",outputReason],
      ["source-one-byte-over",()=>e.geometries.fromText(huge,"I",{size:1,depth:0,maxBytes:MAX_OUTPUT}),"range",sourceReason],
      ["text-one-scalar-over",()=>e.geometries.fromText(FONT,"I".repeat(MAX_SCALARS+1),{size:1,depth:0,maxBytes:MAX_OUTPUT}),"range",textReason],
      ["size-infinite",()=>e.geometries.fromText(FONT,"I",{size:Infinity,depth:0}),"range",sizeReason],
      ["size-zero",()=>e.geometries.fromText(FONT,"I",{size:0,depth:0}),"range",sizeReason],
      ["depth-negative",()=>e.geometries.fromText(FONT,"I",{size:1,depth:-.01}),"range",depthReason],
      ["bevel-admission",()=>e.geometries.fromText(FONT,"I",{size:1,depth:.2,bevelSize:.01}),"range",bevelReason],
      ["shared-backing",()=>e.geometries.fromText(new Uint8Array(new SharedArrayBuffer(FONT.length)),"I",{size:1,depth:0}),"input",bytesTypeReason],
      ["bad-font",()=>e.geometries.fromText(Uint8Array.of(1,2,3),"I",{size:1,depth:0}),"native",[/font/i,/(?:invalid|parse|malformed)/i]],
    ];
    for(const [name,reject,kind,reason] of cases){
      assert.throws(()=>e.geometries.readMesh(next),missingId(next));
      const error=expectError(reject,kind,reason);
      assert.deepEqual(state(),stable,"existing geometry and public scene/telemetry must remain unchanged");
      assert.throws(()=>e.geometries.readMesh(next),missingId(next),"no orphan at next geometry ID");
      const sentinel=sdkGeometry(e);assert.equal(sentinel,next,"failure must not consume next geometry ID");
      e.geometries.remove(sentinel);assert.throws(()=>e.geometries.readMesh(sentinel),missingId(sentinel));
      mark({entry,case:name,error,expectedNext:next,actualNext:sentinel,existingUnchanged:true});
      next++;
    }
  });
  test(entry+" R109 safety raw output/source/text boundary and atomic ID rejection",t=>{
    const r=healthyRaw(t,Raw);
    assert.equal(typeof r.create_text_geometry,"function","R109 raw create_text_geometry must exist before safety controls execute");
    const good=r.create_text_geometry(FONT,"I",rawOpts(),SOLID_I_BYTES);
    assert.equal(good,3);rawBoundary(r,good,24,36,SOLID_I_BYTES);
    const long=r.create_text_geometry(FONT,"I".repeat(MAX_SCALARS),rawOpts(1,0),MAX_OUTPUT);
    assert.equal(long,4);rawBoundary(r,long,MAX_SCALARS*4,MAX_SCALARS*6,MAX_SCALARS*152);
    const huge=new Uint8Array(SOURCE_CAP+1);huge.set(FONT);
    const state=()=>({telemetry:r.telemetry_json(),anchor:r.geometry_attributes_snapshot(good,SOLID_I_BYTES)});
    const stable=state();let next=5;
    const cases=[
      ["raw-output-one-byte-under",()=>r.create_text_geometry(FONT,"I",rawOpts(),SOLID_I_BYTES-1),outputReason],
      ["raw-source-one-byte-over",()=>r.create_text_geometry(huge,"I",rawOpts(1,0),MAX_OUTPUT),sourceReason],
      ["raw-text-one-scalar-over",()=>r.create_text_geometry(FONT,"I".repeat(MAX_SCALARS+1),rawOpts(1,0),MAX_OUTPUT),textReason],
      ["raw-size-infinite",()=>r.create_text_geometry(FONT,"I",rawOpts(Infinity,0),MAX_OUTPUT),sizeReason],
      ["raw-size-zero",()=>r.create_text_geometry(FONT,"I",rawOpts(0,0),MAX_OUTPUT),sizeReason],
      ["raw-depth-negative",()=>r.create_text_geometry(FONT,"I",rawOpts(1,-.01),MAX_OUTPUT),depthReason],
      ["raw-bevel",()=>r.create_text_geometry(FONT,"I",rawOpts(1,.2,.01,1),MAX_OUTPUT),bevelReason],
      ["raw-bad-font",()=>r.create_text_geometry(Uint8Array.of(1,2,3),"I",rawOpts(1,0),MAX_OUTPUT),[/font/i,/(?:invalid|parse|malformed)/i]],
    ];
    for(const [name,reject,reason] of cases){
      assert.throws(()=>r.geometry_mesh_snapshot(next,MAX_OUTPUT),missingId(next));
      const error=expectError(reject,"native",reason);
      assert.deepEqual(state(),stable);
      assert.throws(()=>r.geometry_mesh_snapshot(next,MAX_OUTPUT),missingId(next));
      const sentinel=rawGeometry(r);assert.equal(sentinel,next,"raw rejection must not consume next geometry ID");
      r.remove_geometry(sentinel);assert.throws(()=>r.geometry_mesh_snapshot(sentinel,MAX_OUTPUT),missingId(sentinel));
      mark({entry,case:name,error,expectedNext:next,actualNext:sentinel,existingUnchanged:true});
      next++;
    }
  });
}
