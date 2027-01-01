// Prospective R109 parity and strict transport tests; frozen OLD fixtures unchanged.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import {test} from "node:test";
import {initTriaSync as initBase, TriaEngine as Base} from "../src/index.ts";
import {initTriaSync as initGpu, TriaEngine as Gpu} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as GpuRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initGpu(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const FONT=Buffer.from("AAEAAAAHAEAAAgAwY21hcABnAIAAAAB8AAAANGdseWYLdQiBAAAAsAAAAFxoZWFkYcxDmgAAAQwAAAA2aGhlYQMh/zsAAAFEAAAAJGhtdHgGQACWAAABaAAAAAxsb2NhAAAAgAAAAXQAAAAQbWF4cAAIABAAAAGEAAAAIAAAAAEAAwABAAAADAAEACgAAAAGAAQAAQACAEkAT///AAAASQBP////uP+zAAEAAAAAAAAAAQBkAAABLAK8AAMAAAEBAQEAZAAAAMgAAAAAArwAAP1EAAAAAgAyAAACigK8AAMABwAAAQEBAQEBAQEAMgAAAlgAAP4+ASwAAP7UAAACvAAA/UQAlgAAAZAAAAABAAAAAAAAAAAAAF8PPPUAAAPoAAAAAAAAAAAAAAAAAAAAAAAAAAACvAK8AAAAAAAAAAEAAAAAAAEAAAMg/zgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADAfQAAAGQAGQCvAAyAAAAAAAAAAAAAAAkAAAAXAABAAAAAwAQAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAA","base64");
const sha=b=>createHash("sha256").update(b).digest("hex");
assert.equal(sha(FONT),"2d5e56d3456f7d81758a7c10816728edc173d9b1f7b0c13634c984000e88b26a");
const MAX=16*1024*1024;
function independentPacket(s) {
  assert.equal(s.topology,"triangles");
  for(const k of ["uvs1","sourceUv0","colors","tangents"])assert.equal(s[k],null);
  const b=Buffer.alloc(20+s.positions.byteLength+s.normals.byteLength+s.uvs.byteLength+s.indices.byteLength);
  [1,0,s.positions.length/3,s.indices.length,0].forEach((n,i)=>b.writeUInt32LE(n,i*4));
  let at=20;
  for(const a of [s.positions,s.normals,s.uvs])for(const n of a){assert.ok(Number.isFinite(n));b.writeFloatLE(n,at);at+=4;}
  for(const n of s.indices){b.writeUInt32LE(n,at);at+=4;}
  assert.equal(at,b.length);return b;
}
test("R109 exact independent source/SDK/raw text packets on both CPU-capable entries",t=>{
  const owners=[[new Base(48,48),new BaseRaw(48,48)],[new Gpu(48,48),new GpuRaw(48,48)]];
  t.after(()=>owners.forEach(([e,r])=>{e.dispose();r.free();}));
  for(const text of ["I","O"])for(const depth of [0,.2]){
    const packets=[];
    for(const [e,r] of owners){
      const id=e.geometries.fromText(FONT,text,{size:1,depth});
      const raw=r.create_text_geometry(FONT,text,new Float64Array([1,depth,0,0]),MAX);
      const projected=independentPacket(e.geometries.readAttributes(id));
      const native=Buffer.from(r.geometry_attributes_snapshot(raw,MAX));
      assert.deepEqual(projected,native);packets.push(native);
    }
    assert.deepEqual(packets[0],packets[1]);
    console.log("R109_TEXT_PARITY "+JSON.stringify({text,depth,bytes:packets[0].length,sha256:sha(packets[0])}));
  }
});
for(const [name,Engine] of [["base",Base],["gpu-entry-cpu",Gpu]])test(name+" exact ordinary text input and owner fence",t=>{
  const e=new Engine(48,48);t.after(()=>e.dispose());
  const foreign=runInNewContext("Uint8Array.from(values)",{values:[...FONT]});
  const padded=runInNewContext("new Uint8Array(445)");
  padded.set(FONT,7);
  const view=padded.subarray(7,427);
  const good=e.geometries.fromText(foreign,"I",{depth:0});
  const packet=independentPacket(e.geometries.readAttributes(good));
  assert.deepEqual(independentPacket(e.geometries.readAttributes(e.geometries.fromText(view,"I",{depth:0}))),packet);
  assert.deepEqual(independentPacket(e.geometries.readAttributes(e.geometries.fromText(foreign.buffer,"I",{depth:0}))),packet);
  const detached=new Uint8Array(FONT);structuredClone(detached.buffer,{transfer:[detached.buffer]});
  const resizable=new ArrayBuffer(FONT.length,{maxByteLength:FONT.length+1});
  new Uint8Array(resizable).set(FONT);
  for(const [font,text,opts] of [[detached,"I",{}],[resizable,"I",{}],[new Uint8Array(resizable),"I",{}],
    [{...FONT,length:FONT.length},"I",{}],[FONT,"I",{size:null}],[FONT,"I",{depth:null}],[FONT,"I",{maxBytes:null}],
    [FONT,"I",{curveSegments:8}],[FONT,"\ud800",{}],[FONT,"\udc00",{}]]) {
    assert.throws(()=>e.geometries.fromText(font,text,opts),error=>error instanceof Error&&!(error instanceof WebAssembly.RuntimeError));
  }
  const fence=new Engine(48,48);
  let reads=0;
  assert.throws(()=>fence.geometries.fromText(FONT,"I",{get size(){reads++;fence.dispose();return 1;}}),/disposed/);
  assert.equal(reads,1);
});
