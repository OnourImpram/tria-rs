// Test-only original SFNT fixture, derived from repository-owned native I/O test.
// Both actual accepted WASM entries; independent planar mesh references, no font downloads.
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
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const MAX = 16 * 1024 * 1024;
const mark = row => console.log("R109_WEB_TEXT " + JSON.stringify(row));
function u16(...values) { const b=Buffer.alloc(values.length*2); values.forEach((v,i)=>b.writeUInt16BE(v&65535,i*2));return b; }
function u32(...values) { const b=Buffer.alloc(values.length*4); values.forEach((v,i)=>b.writeUInt32BE(v>>>0,i*4));return b; }
const cat = (...v) => Buffer.concat(v);
const pad = b => cat(b,Buffer.alloc((-b.length)&3));
function glyf(contours) {
  const p=contours.flat(); let n=0;
  const xs=p.map(x=>x[0]),ys=p.map(x=>x[1]);
  const delta=a=>a.map((v,i)=>v-(a[i-1]??0));
  return pad(cat(u16(contours.length,Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)),
    u16(...contours.map(c=>(n+=c.length)-1)),u16(0),Buffer.alloc(p.length,1),u16(...delta(xs)),u16(...delta(ys))));
}
function font() {
  const gi=glyf([[[100,0],[100,700],[300,700],[300,0]]]);
  const go=glyf([[[50,0],[50,700],[650,700],[650,0]],[[200,150],[500,150],[500,550],[200,550]]]);
  const head=Buffer.alloc(54);u32(0x10000).copy(head);u32(0x5F0F3CF5).copy(head,12);u16(1000).copy(head,18);u16(0,0,700,700).copy(head,36);u16(1).copy(head,50);
  const hhea=Buffer.alloc(36);u32(0x10000).copy(hhea);u16(800,-200).copy(hhea,4);u16(3).copy(hhea,34);
  const maxp=Buffer.alloc(32);u32(0x10000).copy(maxp);u16(3,16,4).copy(maxp,4);
  const cmap=cat(u16(0,1,3,1),u32(12),u16(4,40,0,6,4,1,2,0x49,0x4f,0xffff,0,0x49,0x4f,0xffff,1-0x49,2-0x4f,1,0,0,0));
  const table={cmap,glyf:cat(gi,go),head,hhea,hmtx:u16(500,0,400,100,700,50),loca:u32(0,0,gi.length,gi.length+go.length),maxp};
  const entries=Object.entries(table),dir=Buffer.alloc(entries.length*16);
  let off=12+dir.length;const parts=[];
  entries.forEach(([name,bytes],i)=>{
    const p=pad(bytes);let sum=0;for(let j=0;j<p.length;j+=4)sum=(sum+p.readUInt32BE(j))>>>0;
    dir.write(name,i*16,"ascii");u32(sum,off,bytes.length).copy(dir,i*16+4);off+=p.length;parts.push(p);
  });
  return cat(u32(0x10000),u16(7,64,2,48),dir,...parts);
}
const FONT=font();
// Hand-authored independent rectangle: input shape coordinates not read from font parser.
const P=[.1,0,0,.3,0,0,.3,.7,0,.1,.7,0], I=[0,1,2,0,2,3], N=[0,0,1,0,0,1,0,0,1,0,0,1];
const U=[0,0,1,0,1,1,0,1];
function geometry(e) {return e.geometries.create({positions:P,indices:I,normals:N,uvs:U});}
function checkRect(s, depth=0) {
  assert.equal(s.topology,"triangles");
  assert.equal(s.positions.length/3,depth===0?4:24);
  assert.equal(s.indices.length,depth===0?6:36);
  for(let axis=0;axis<3;axis++){
    const a=[...s.positions].filter((_,i)=>i%3===axis);
    const bounds=[[.1,.3],[0,.7],[-depth/2,depth/2]][axis];
    assert.ok(Math.abs(Math.min(...a)-bounds[0])<1e-6);
    assert.ok(Math.abs(Math.max(...a)-bounds[1])<1e-6);
  }
  assert.ok([...s.positions].every(Number.isFinite));
  assert.ok([...s.indices].every(i=>i<s.positions.length/3));
  let capArea=0;
  for(let k=0;k<s.indices.length;k+=3){
    const a=s.indices[k]*3,b=s.indices[k+1]*3,c=s.indices[k+2]*3;
    if([a,b,c].every(i=>Math.abs(s.positions[i+2]-depth/2)<1e-6)){
      const dx=s.positions[b]-s.positions[a],dy=s.positions[b+1]-s.positions[a+1];
      const ex=s.positions[c]-s.positions[a],ey=s.positions[c+1]-s.positions[a+1];
      capArea+=(dx*ey-dy*ex)*.5;
    }
  }
  assert.ok(Math.abs(capArea-.14)<1e-6);
}
function checkRing(s) {
  assert.equal(s.topology,"triangles");
  assert.ok([...s.positions].every(Number.isFinite));
  let area=0;
  for(let k=0;k<s.indices.length;k+=3){
    const a=s.indices[k]*3,b=s.indices[k+1]*3,c=s.indices[k+2]*3;
    const [ax,ay,bx,by,cx,cy]=[s.positions[a],s.positions[a+1],s.positions[b],s.positions[b+1],s.positions[c],s.positions[c+1]];
    const twiceArea=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax);
    const x=(ax+bx+cx)/3,y=(ay+by+cy)/3;
    assert.ok(!(x>.2+1e-6&&x<.5-1e-6&&y>.15+1e-6&&y<.55-1e-6),"cap must not fill the O counter");
    area+=twiceArea*.5;
  }
  assert.ok(Math.abs(area-.3)<1e-6,"outer rectangle area minus independently authored hole");
}
function owner(t,Engine) {
  const e=new Engine(80,80);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[.2,.35,2],target:[.2,.35,0],up:[0,1,0],fovY:.9});
  e.setClearColor([0,0,0,255]);e.postProcess.set({toneMap:"linear"});
  return e;
}
function attach(e,id){
  return e.scene.addMesh("rectangle",id,e.materials.create({unlit:true,baseColor:[1,0,0]}));
}
function render(e,node){
  const rgba=Buffer.from(e.renderCpu());const center=4*(40*80+40);
  assert.deepEqual([...rgba.subarray(center,center+4)],[255,0,0,255]);
  assert.deepEqual([...rgba.subarray(0,4)],[0,0,0,255]);
  assert.equal(e.pickPixel(40,40)?.nodeId,node);
  return hash(rgba);
}
function oldState(e,id) {return {scene:e.exportSceneJson(),rgba:hash(e.renderCpu()),mesh:[...e.geometries.readMesh(id).positions],glb:hash(e.exportGlb({camera:false}))};}
for(const [name,Engine,Raw] of [["base",Base,BaseRaw],["gpu-entry-cpu",Asset,AssetRaw]]){
  test(name+" healthy existing SDK independent rectangle, render, pick, GLB",t=>{
    const e=owner(t,Engine),id=geometry(e);checkRect(e.geometries.readMesh(id));
    const node=attach(e,id),rgba=render(e,node);const glb=e.exportGlb({camera:false});
    assert.equal(new DataView(glb.buffer,glb.byteOffset,glb.byteLength).getUint32(0,true),0x46546c67);
    mark({entry:name,case:"healthy-sdk",fontBytes:FONT.length,fontSha256:hash(FONT),rgba,glb:hash(glb)});
  });
  test(name+" healthy existing raw independent geometry",t=>{
    const raw=new Raw(80,80);t.after(()=>raw.free());
    const id=raw.create_geometry(new Float32Array(P),new Uint32Array(I),new Float32Array(N),new Float32Array(U));
    const packet=raw.geometry_mesh_snapshot(id,MAX);
    assert.ok(packet.byteLength>0);mark({entry:name,case:"healthy-raw",packet:hash(packet)});
  });
  test(name+" missing SDK font geometry, analytic rectangle and independent input ownership",t=>{
    const e=owner(t,Engine),before=geometry(e),node=attach(e,before),state=oldState(e,before);
    // The primary OLD assertion is missing exposure, not a malformed font or unsupported parser.
    assert.equal(typeof e.geometries.fromText,"function","R109 SDK fromText must exist");
    const framed=Buffer.concat([Buffer.alloc(19,255),FONT,Buffer.alloc(11,255)]);
    const id=e.geometries.fromText(framed.subarray(19,19+FONT.length),"I",{size:1,depth:0});
    assert.notEqual(id,before);checkRect(e.geometries.readMesh(id));framed.fill(0);
    checkRect(e.geometries.readMesh(id));assert.equal(hash(e.renderCpu()),state.rgba);render(e,node);
    // Independent holed glyph, checked via analytic area and actual raster/pick hole.
    const ringOwner=owner(t,Engine),ring=ringOwner.geometries.fromText(FONT,"O",{size:1,depth:0});
    checkRing(ringOwner.geometries.readMesh(ring));
    ringOwner.camera.lookAt({eye:[.35,.35,2],target:[.35,.35,0],up:[0,1,0],fovY:.9});
    const ringNode=attach(ringOwner,ring),ringRgba=ringOwner.renderCpu();
    const pixel=(x,y)=>[...ringRgba.subarray(4*(y*80+x),4*(y*80+x)+4)];
    assert.deepEqual(pixel(40,40),[0,0,0,255]);assert.equal(ringOwner.pickPixel(40,40),null);
    assert.deepEqual(pixel(30,40),[255,0,0,255]);assert.equal(ringOwner.pickPixel(30,40)?.nodeId,ringNode);
    assert.notEqual(e.geometries.fromText(FONT,"I",{size:1,depth:0}),id);
    const solid=e.geometries.fromText(FONT,"I",{size:1,depth:.2});checkRect(e.geometries.readMesh(solid),.2);
    const stable=oldState(e,before);
    for(const [bytes,content,options] of [
      [FONT,"I",{bevelSize:.01}], [FONT,"I",{bevelSegments:1}],
      [FONT,"I",{size:NaN}], [FONT,"I",{depth:2}], [FONT,"I",{maxBytes:1}],
      [FONT,"I".repeat(1025),{}], [FONT,"",{}], [Buffer.from([1,2,3]),"I",{}],
      [new Uint8Array(new SharedArrayBuffer(FONT.length)),"I",{}],
    ]) assert.throws(()=>e.geometries.fromText(bytes,content,options));
    assert.deepEqual(oldState(e,before),stable);
  });
  test(name+" missing raw font geometry and bounded admission",t=>{
    const raw=new Raw(80,80);t.after(()=>raw.free());
    const before=raw.create_geometry(new Float32Array(P),new Uint32Array(I));
    const packet=raw.geometry_mesh_snapshot(before,MAX);
    assert.equal(typeof raw.create_text_geometry,"function","R109 raw create_text_geometry must exist");
    const opts=new Float64Array([1,0,0,0]);
    const id=raw.create_text_geometry(FONT,"I",opts,MAX);
    assert.notEqual(id,before);assert.ok(raw.geometry_mesh_snapshot(id,MAX).byteLength>0);
    for(const [bytes,content,o,cap] of [
      [FONT,"I",new Float64Array([1,0,.01,1]),MAX],
      [FONT,"I",new Float64Array([1,0,0,1]),MAX],
      [FONT,"I",new Float64Array([NaN,0,0,0]),MAX],
      [FONT,"I",new Float64Array([1,2,0,0]),MAX],
      [FONT,"I",new Float64Array([1,0,0]),MAX],
      [FONT,"I",opts,1],
      [FONT,"I".repeat(1025),opts,MAX],
      [FONT,"",opts,MAX],
      [Buffer.from([1,2,3]),"I",opts,MAX],
    ]) assert.throws(()=>raw.create_text_geometry(bytes,content,o,cap));
    assert.deepEqual(raw.geometry_mesh_snapshot(before,MAX),packet);
  });
}
