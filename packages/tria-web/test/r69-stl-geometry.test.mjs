// Original tiny STL adoption test. Both actual modules use deterministic CPU rendering.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const CAP = 8 * 1024 * 1024, API = "fromStl", RAW = "import_stl";
const W = 112, H = 88, EYE = 3, FOV = .9, ALPHA = Math.fround(127 / 255);
const A = [-.75, -.75, 0], B = [0, -.75, 0], C = [0, .75, 0];
const D = [-.75, .75, 0], E = [.75, -.75, 0], F = [.75, .75, .5];
const P = [A, B, C, D, B, E, C, E, F, C].flat();
const I = [0, 1, 2, 0, 2, 3, 4, 5, 6, 7, 8, 9];
const PP = [A, B, C, D, E, E, F, C].flat();
const IP = [0, 1, 2, 0, 2, 3, 1, 4, 2, 5, 6, 7];
const tilted = [-2, -1, 3].map(n => n / Math.sqrt(14));
const N = [...Array.from({length: 7}, () => [0, 0, 1]), ...Array.from({length: 3}, () => tilted)].flat();
const COLORS = [...Array.from({length:4}, () => [1,0,0,ALPHA]), ...Array.from({length:6}, () => [0,1,0,ALPHA])].flat();
const ASCII = Buffer.from("SOLID original\r\nFACET NORMAL 0 0 -1\r\nOUTER LOOP\r\nVERTEX -0.75 -0.75 0\r\nVERTEX 0 -0.75 0\r\nVERTEX 0 0.75 0\r\nENDLOOP\r\nENDFACET\r\nENDSOLID original\r\n");
function binary(marker = "complete") {
  const out = Buffer.alloc(284);
  out.write("solid", 0, "ascii");
  if (marker === "complete") {
    out.write("COLOR=", 12, "ascii");
    out.set([255, 0, 0, 127], 18);
  } else if (marker === "partial") {
    out.write("COLOR=", 74, "ascii");
  } else assert.equal(marker, "none");
  out.writeUInt32LE(4, 80);
  [[A,B,C],[A,C,D],[B,E,C],[E,F,C]].forEach((face, i) => {
    const at = 84 + i * 50;
    [0, 0, -1, ...face.flat()].forEach((v, k) => out.writeFloatLE(v, at + k * 4));
    out.writeUInt16LE(i < 2 ? 0x8000 : 31 << 5, at + 48);
  });
  return out;
}
function malformed() {
  const bytes = binary(), count = Buffer.from(bytes), nan = Buffer.from(bytes);
  count.writeUInt32LE(0xffffffff, 80);
  nan.writeFloatLE(NaN, 96);
  return [bytes.subarray(0, 283), count, nan, Buffer.from("solid a\nvertex 0 0 0\nendfacet\n"), Buffer.from("not a mesh\n")];
}
const hash = b => createHash("sha256").update(b).digest("hex");
const mark = row => console.log("R69_WEB_STL " + JSON.stringify(row));
function owner(t, Engine) {
  const e = new Engine(W,H);
  t.after(() => e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor([0,0,0,255]);
  e.postProcess.set({toneMap:"linear"});
  return e;
}
function literalGeometry(e) {
  // Independent authored vertices, no parser and no geometry readback of tested output.
  return e.geometries.create({positions:P,indices:I,normals:N,colors:COLORS});
}
function bind(e,id) {
  const material=e.materials.create({unlit:true});
  const node=e.scene.addMesh("original STL mesh",id,material);
  return {e,id,material,node};
}
function geometry(e,id,positions=P,indices=I) {
  const s=e.geometries.readMesh(id);
  assert.deepEqual([...s.positions],positions);
  assert.deepEqual([...s.indices],indices);
  assert.equal(s.topology,"triangles");
  return {vertices:positions.length/3,indices:indices.length};
}
function capture(f) {
  const rgba=Buffer.from(f.e.renderCpu());
  assert.equal(rgba.length,W*H*4);
  const k=H/(2*EYE*Math.tan(FOV/2));
  const probes=[[-.4,0,[255,0,0]],[.35,-.45,[0,255,0]]].map(([x,y,rgb])=>{
    const px=Math.floor(W/2+x*k), py=Math.floor(H/2-y*k), at=4*(py*W+px);
    assert.deepEqual([...rgba.subarray(at,at+3)],rgb);
    const hit=f.e.pickPixel(px,py);
    assert.equal(hit?.nodeId,f.node);
    assert.equal(hit?.primitive.kind,"triangle");
    return [...rgba.subarray(at,at+4)];
  });
  assert.deepEqual([...rgba.subarray(0,4)],[0,0,0,255]);
  assert.equal(f.e.pickPixel(0,0),null);
  return {rgba,probes,sha256:hash(rgba)};
}
function snapshot(e,id) {
  const s=e.geometries.readMesh(id);
  return {scene:e.exportSceneJson(),ids:e.scene.ids(),telemetry:e.telemetry(),mesh:{positions:[...s.positions],indices:[...s.indices],topology:s.topology}};
}
function primitive(e) {
  // Independent ordinary GLB accessor reader rather than round-trip importer alone.
  const bytes=Buffer.from(e.exportGlb({camera:false}));
  assert.equal(bytes.readUInt32LE(0),0x46546c67);
  assert.equal(bytes.readUInt32LE(4),2);
  assert.equal(bytes.readUInt32LE(8),bytes.length);
  const jl=bytes.readUInt32LE(12);
  assert.equal(bytes.readUInt32LE(16),0x4e4f534a);
  const doc=JSON.parse(bytes.subarray(20,20+jl).toString("utf8"));
  const at=20+jl,bl=bytes.readUInt32LE(at);
  assert.equal(bytes.readUInt32LE(at+4),0x004e4942);
  assert.equal(at+8+bl,bytes.length);
  const bank=bytes.subarray(at+8);
  assert.equal(doc.meshes.length,1);
  assert.equal(doc.meshes[0].primitives.length,1);
  const p=doc.meshes[0].primitives[0],attrs=p.attributes;
  assert.equal(p.mode??4,4);
  const read=(i,width,kind,count)=>{
    const a=doc.accessors[i],v=doc.bufferViews[a.bufferView];
    assert.equal(a.type,kind);assert.equal(a.count,count);assert.equal(v.buffer,0);
    const size=a.componentType===5123?2:4;
    const start=(v.byteOffset??0)+(a.byteOffset??0),stride=v.byteStride??width*size;
    assert.ok(start+(count-1)*stride+width*size<=(v.byteOffset??0)+v.byteLength);
    return Array.from({length:count},(_,k)=>Array.from({length:width},(_,j)=>{
      const offset=start+k*stride+j*size;
      if(a.componentType===5126)return bank.readFloatLE(offset);
      if(a.componentType===5123)return bank.readUInt16LE(offset);
      assert.equal(a.componentType,5125);return bank.readUInt32LE(offset);
    })).flat();
  };
  const pos=read(attrs.POSITION,3,"VEC3",10),normal=read(attrs.NORMAL,3,"VEC3",10);
  const color=read(attrs.COLOR_0,4,"VEC4",10),indices=read(p.indices,1,"SCALAR",12);
  assert.deepEqual(pos,P);assert.deepEqual(color,COLORS);assert.deepEqual(indices,I);
  for(let i=0;i<normal.length;i++)assert.ok(Math.abs(normal[i]-N[i])<2e-6);
  const material=doc.materials[p.material];
  assert.notEqual(material.alphaMode,"BLEND");
  return {bytes,streams:{positions:pos,indices,color,normal},colorAlpha:color[3]};
}
function absence(e,Raw,entry,reference) {
  const g=e.geometries,publicType=typeof g[API],rawType=typeof Raw.prototype[RAW];
  if(publicType==="undefined"){
    assert.equal(rawType,"undefined");
    const before=snapshot(e,reference.id);
    assert.throws(()=>g[API](binary()),{name:"TypeError",message:/is not a function/});
    assert.deepEqual(snapshot(e,reference.id),before);
    mark({entry,case:"absent",publicType,rawType,unchanged:true,reference:reference.capture.sha256});
    assert.fail("R69_WEB_STL_REQUIRED");
  }
  assert.equal(publicType,"function");assert.equal(rawType,"function");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]) {
  test(entry+": R69 legacy independent authored STL geometry controls",t=>{
    const e=owner(t,Engine),id=literalGeometry(e),f=bind(e,id);
    geometry(e,id);const image=capture(f),glb=primitive(e);
    const clone=e.geometries.clone(id);
    geometry(e,clone);e.geometries.remove(clone);
    assert.throws(()=>e.geometries.remove(id),/still used/);
    mark({entry,case:"prior",reference:image.sha256,probes:image.probes,geometry:true,glbAlpha:glb.colorAlpha,legacyClone:true,inUse:true});
  });
  test(entry+": R69 explicit native STL geometry adoption",async t=>{
    const oracle=owner(t,Engine),ref=bind(oracle,literalGeometry(oracle));
    ref.capture=capture(ref);primitive(oracle);
    absence(oracle,Raw,entry,ref);
    const e=owner(t,Engine),g=e.geometries,source=binary();
    const initialScene=e.exportSceneJson(),initialIds=e.scene.ids();
    const wrapped=new Uint8Array(source.length+17).fill(199);
    wrapped.set(source,9);
    const view=wrapped.subarray(9,9+source.length);
    Object.defineProperty(view,"byteLength",{get(){throw Error("caller byteLength must not execute");}});
    Object.defineProperty(view,"byteOffset",{get(){throw Error("caller byteOffset must not execute");}});
    const id=g[API](view);
    assert.equal(e.exportSceneJson(),initialScene);assert.deepEqual(e.scene.ids(),initialIds);
    geometry(e,id);
    const asBuffer=source.buffer.slice(source.byteOffset,source.byteOffset+source.byteLength);
    const other=g[API](asBuffer);assert.notEqual(other,id);geometry(e,other);
    const cross=runInNewContext("Uint8Array.from(values)",{values:[...source]});
    Object.defineProperty(cross,"length",{get(){throw Error("caller length must not execute");}});
    const crossId=g[API](cross);geometry(e,crossId);g.remove(crossId);
    for(const [data,pos,ind] of [[binary("none"),PP,IP],[binary("partial"),PP,IP],[ASCII,[...A,...B,...C],[0,1,2]]]){
      const tmp=g[API](data);geometry(e,tmp,pos,ind);g.remove(tmp);
    }
    const f=bind(e,id),image=capture(f),glb=primitive(e);
    assert.deepEqual(image.rgba,ref.capture.rgba);
    if(Engine===Asset){
      const reopened=owner(t,Asset);
      const model=reopened.models.loadGlb(glb.bytes,{lights:false});
      assert.ok(model.find("original STL mesh")!==undefined);
      assert.deepEqual(Buffer.from(reopened.renderCpu()),image.rgba);
    }
    const clone=g.clone(other);
    const changed=P.map((v,i)=>i%3===0?v+.125:v);
    g.update(clone,{positions:changed});
    geometry(e,clone,changed,I);geometry(e,other);
    assert.deepEqual(capture(f).rgba,image.rgba);
    g.remove(clone);g.remove(other);
    assert.throws(()=>g.remove(id),/still used/);

    const original=Raw.prototype[RAW];let calls=0;
    Raw.prototype[RAW]=function(...args){calls++;return original.apply(this,args);};
    try {
      const before=snapshot(e,id);
      const invalidViews=[null,"STL",new Float32Array(8),new DataView(new ArrayBuffer(8)),{},new Uint8Array(CAP+1)];
      for(const value of invalidViews){assert.throws(()=>g[API](value));assert.deepEqual(snapshot(e,id),before);}
      assert.equal(calls,0);
      for(const bad of malformed()){assert.throws(()=>g[API](bad));assert.deepEqual(snapshot(e,id),before);}
      assert.equal(calls,5);
      const padded=new Uint8Array(CAP);padded.set(source);
      const good=g[API](padded);geometry(e,good);
      // The last accepted identifier was clone; malformed files/views consumed no ID.
      assert.equal(good,clone+1);g.remove(good);
      const doomed=owner(t,Engine),dead=doomed.geometries;doomed.dispose();
      const at=calls;assert.throws(()=>dead[API](source));assert.equal(calls,at);
      const raw=new Raw(8,8);t.after(()=>raw.free());
      const first=raw[RAW](source),packet=Buffer.from(raw.geometry_mesh_snapshot(first,65536));
      assert.equal(packet.length,12+P.length*4+I.length*4);
      assert.deepEqual([packet.readUInt32LE(0),packet.readUInt32LE(4),packet.readUInt32LE(8)],[0,10,12]);
      assert.deepEqual(Array.from({length:P.length},(_,i)=>packet.readFloatLE(12+i*4)),P);
      assert.deepEqual(Array.from({length:I.length},(_,i)=>packet.readUInt32LE(12+P.length*4+i*4)),I);
      for(const bad of malformed()){assert.throws(()=>raw[RAW](bad));assert.deepEqual(Buffer.from(raw.geometry_mesh_snapshot(first,65536)),packet);}
      assert.throws(()=>raw[RAW](new Uint8Array(CAP+1)),/STL source byte limit/);
      const exact=raw[RAW](padded);assert.equal(exact,first+1);
      assert.deepEqual(Buffer.from(raw.geometry_mesh_snapshot(exact,65536)),packet);
      raw.remove_geometry(exact);raw.remove_geometry(first);
      mark({entry,case:"adopted",reference:image.sha256,probes:image.probes,sourceViewExact:true,crossRealm:true,forms:4,independentIds:true,alphaExact:true,ordinaryGlbExact:true,reimport:Engine===Asset,invalidViews:6,invalidViewRawCalls:0,malformed:5,sourceCap:CAP,oneOver:true,staleOwnerNoRaw:true,noIdConsumed:true,fullCpuExact:true});
    } finally { Raw.prototype[RAW]=original; }
    e.scene.remove(f.node);g.remove(id);
  });
}
