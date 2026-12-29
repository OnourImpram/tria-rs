// R94 test-first: explicit bounded static local PLY edge files.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const CAP=8*1024*1024,W=48,H=40,API="exportPlyEdges",RAW="export_geometry_ply_edges";
const P=[[-.875,-.5,.25],[-.375,.5,.25],[.375,-.5,.25],[.875,.5,.25],[9,9,-0]];
const N=[[1,0,0],[0,1,0],[0,0,1],[0,0,-1],[0,0,0]],UV=[[0,.75],[.25,.25],[.5,.75],[.75,.25],[1,.5]];
const C=[[1,0,0,1],[0,1,0,.5],[0,0,1,.25],[1,1,1,1],[1,0,1,0]],I=[1,0,0,1,3,2,3,2,2,2];
const pos=edit=>P.map((p,i)=>edit&&i===3?[1.125,.5,.25]:p);
const sha=b=>createHash("sha256").update(b).digest("hex"),pair=b=>({bytes:b.length,sha256:sha(b)}),hx=b=>Buffer.from(b).toString("hex"),mark=o=>console.log("R94_PLY_EDGES_WEB "+JSON.stringify(o));
function wire(color,edit){
 const h=Buffer.from("ply\nformat binary_little_endian 1.0\ncomment Tria.rs\nelement vertex 5\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float s\nproperty float t\n"+(color?"property float red\nproperty float green\nproperty float blue\nproperty float alpha\n":"")+"element edge 5\nproperty uint vertex1\nproperty uint vertex2\nend_header\n");
 const stride=color?48:32,b=Buffer.alloc(5*stride+40);
 for(let i=0;i<5;i++){
  [...pos(edit)[i],...N[i],UV[i][0],1-UV[i][1]].forEach((x,j)=>b.writeFloatLE(x,stride*i+j*4));
  if(color){C[i].slice(0,3).forEach((x,j)=>b.writeUInt32LE(x?0x3f7fffff:0,stride*i+32+j*4));b.writeFloatLE(C[i][3],stride*i+44);}
 }
 I.forEach((x,j)=>b.writeUInt32LE(x,5*stride+j*4));return Buffer.concat([h,b]);
}
function packet(color,edit){
 const b=Buffer.alloc(20+5*(color?48:32)+40);[1,1,5,10,color?4:0].forEach((x,i)=>b.writeUInt32LE(x,i*4));let j=20;
 for(const x of [...pos(edit).flat(),...N.flat(),...UV.flat()]){b.writeFloatLE(x,j);j+=4;}
 if(color)for(const x of C.flat()){b.writeFloatLE(x,j);j+=4;}
 for(const x of I){b.writeUInt32LE(x,j);j+=4;}
 assert.equal(j,b.length);return b;
}
const plain=wire(false,false),colored=wire(true,false),edited=wire(true,true),gold={plain:pair(plain),colored:pair(colored),edited:pair(edited)};
assert.deepEqual(gold,{
 plain:{bytes:478,sha256:"07a0dd7c7a92df2456873927ef6fcafe85859cf0838f88ba2582190e81869604"},
 colored:{bytes:639,sha256:"8d947df7462549a8cb0e056fc166317e8775f6d79b2bcb8f50eec97c3bbce81c"},
 edited:{bytes:639,sha256:"d4b4f62811424884c35925dcb86bf38755171290a62e8112ef63040bc53fc0f8"}
});
assert.deepEqual([sha(packet(false,false)),sha(packet(true,false)),sha(packet(true,true))],["d00155a15ff8229da1808ab53f711af76d06c997d6b8a073bfe8c7dd286535e7","1515b464c569e51fa544b01a544fa2153c0336470fea263a56d1c19c2daceeae","ebc296c704da7316ba9e187fe4c5f4021b3a6f2e69e1667a9f60cf657ff0ed39"]);
function own(t,Engine){const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;}
function rawOwn(t,Raw){const e=new Raw(W,H);t.after(()=>e.free());e.set_camera_with_up(Float32Array.of(0,0,4),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.25,16);e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;}
const glb=e=>Buffer.from(e.exportGlb({camera:false})),frame=e=>Buffer.from(e.renderCpu()),state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()}),rawState=e=>({json:e.export_scene_json(),glb:Buffer.from(e.export_scene_glb(false)),telemetry:e.telemetry_json()});
function attrs(e,g,color=true,edit=false){
 const a=e.geometries.readAttributes(g);assert.equal(a.topology,"lines");assert.deepEqual([...a.indices],I);assert.deepEqual([...a.positions],pos(edit).flat());assert.deepEqual([...a.normals],N.flat());assert.deepEqual([...a.uvs],UV.flat());
 if(color)assert.deepEqual([...a.colors],C.flat());else assert.equal(a.colors,null);
 for(const k of ["uvs1","sourceUv0","tangents"])assert.equal(a[k],null);return a;
}
const create=(e,o={})=>e.geometries.create({positions:P.flat(),normals:N.flat(),uvs:UV.flat(),colors:C.flat(),indices:I,topology:"lines",...o});
function error(fn,label){assert.throws(fn,e=>{assert.ok(e instanceof Error);assert.equal(e.message,label);return true;});}
const oldPly="PLY export requires nonempty triangles or identity-indexed points", oldObj="OBJ export requires opaque linear RGB in [0, 1]";
const topo="PLY edge export requires nonempty lines",stream="PLY edge export would omit an extra vertex stream",colorErr="PLY edge export requires linear RGBA in [0, 1]";
const capErr=n=>"PLY edge export exceeds maxBytes ("+n+")";
function reference(t,Engine,Raw){
 const e=own(t,Engine),r=rawOwn(t,Raw),g=e.geometries.fromPly(colored),rid=r.import_ply(colored),a=attrs(e,g);
 const p=e.geometries.fromPly(plain),pr=r.import_ply(plain);attrs(e,p,false);assert.deepEqual(Buffer.from(r.geometry_attributes_snapshot(pr,2048)),packet(false,false));e.geometries.remove(p);r.remove_geometry(pr);
 const manual=create(e);assert.deepEqual(attrs(e,manual),a);e.geometries.remove(manual);
 const m=e.materials.create({unlit:true});e.scene.addMesh("PLY edge graph",g,m);
 const rm=r.set_material(undefined,"unlit",Float64Array.of(1));r.add_node("PLY edge graph",undefined,rid,rm,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);
 const rgba=frame(e),bytes=glb(e),pkt=Buffer.from(r.geometry_attributes_snapshot(rid,2048));
 assert.equal(rgba.length,W*H*4);assert.ok(rgba.some((x,i)=>i%4!==3&&x>40));assert.deepEqual(rgba,Buffer.from(r.render_cpu()));assert.deepEqual(bytes,Buffer.from(r.export_scene_glb(false)));assert.deepEqual(pkt,packet(true,false));
 error(()=>e.geometries.exportPly(g),oldPly);error(()=>r.export_geometry_ply(rid,CAP),oldPly);error(()=>e.geometries.exportObj(g),oldObj);error(()=>r.export_geometry_obj(rid,CAP),oldObj);assert.throws(()=>e.geometries.exportStl(g));assert.throws(()=>r.export_geometry_stl(rid,CAP));
 return {e,r,g,rid,a,rgba,bytes,pkt,control:{frame:pair(rgba),glb:pair(bytes),packet:pair(pkt)}};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(f.e),rb=rawState(f.r);
 assert.throws(()=>f.e.geometries[API](f.g,CAP),TypeError);assert.throws(()=>f.r[RAW](f.rid,CAP),TypeError);
 assert.deepEqual(state(f.e),before);assert.deepEqual(rawState(f.r),rb);assert.deepEqual(attrs(f.e,f.g),f.a);
 mark({entry,case:kind+"-absent",gold,control:f.control,types,errorClass:"TypeError",unchanged:true});assert.fail("R94_PLY_EDGES_REQUIRED "+kind);
}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R94 existing PLY edge imports and legacy exports",t=>{
  const f=reference(t,Engine,Raw),clone=f.e.geometries.clone(f.g);
  f.e.geometries.updatePositionsRange(clone,3,[1.125,.5,.25],2048);attrs(f.e,clone,true,true);assert.deepEqual(attrs(f.e,f.g),f.a);f.e.geometries.remove(clone);
  assert.deepEqual(frame(f.e),f.rgba);assert.deepEqual(glb(f.e),f.bytes);
  mark({entry,case:"healthy",gold,control:f.control,wire:{plain:hx(plain),colored:hx(colored)},frame:hx(f.rgba),glb:hx(f.bytes),packet:hx(f.pkt),cloneExact:true,rawEqual:true,oldPlyDenied:true});
 });
 test(entry+": R94 owned bounded PLY edge exact file roundtrip",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"owned");const {e,r,g,rid}=f,before=state(e),rb=rawState(r);
  const one=e.geometries[API](g,639),two=e.geometries[API](g,CAP);assert.equal(Object.getPrototypeOf(one),Uint8Array.prototype);assert.notEqual(one.buffer,two.buffer);assert.deepEqual(Buffer.from(one),colored);assert.deepEqual(Buffer.from(two),colored);assert.deepEqual(Buffer.from(r[RAW](rid,CAP)),colored);
  two.fill(0);assert.deepEqual(Buffer.from(one),colored);assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),colored);assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);assert.deepEqual(attrs(e,g),f.a);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);
  const clone=e.geometries.clone(g);e.geometries.updatePositionsRange(g,3,[1.125,.5,.25],2048);assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),edited);assert.deepEqual(Buffer.from(e.geometries[API](clone,CAP)),colored);assert.deepEqual(attrs(e,clone),f.a);
  const reopened=e.geometries.fromPly(one);assert.deepEqual(attrs(e,reopened),f.a);e.geometries.remove(reopened);e.geometries.remove(clone);e.dispose();assert.deepEqual(Buffer.from(one),colored);assert.ok(two.every(x=>x===0));
  mark({entry,case:"owned",gold,control:f.control,wire:{colored:hx(colored),edited:hx(edited)},owned:true,immutable:true,rawExact:true,clone:true,reopened:true,retiredCopy:true});
 });
 test(entry+": R94 PLY edge exact colored and uncolored caps",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"caps");const {e,r,g,rid}=f;const p=e.geometries.fromPly(plain),pr=r.import_ply(plain);attrs(e,p,false);
  const before=state(e),rb=rawState(r);
  for(const [b,id,raw]of [[plain,p,pr],[colored,g,rid]]){assert.deepEqual(Buffer.from(e.geometries[API](id,b.length)),b);assert.deepEqual(Buffer.from(r[RAW](raw,b.length)),b);error(()=>e.geometries[API](id,b.length-1),capErr(b.length-1));error(()=>r[RAW](raw,b.length-1),capErr(b.length-1));}
  assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
  mark({entry,case:"caps",gold,control:f.control,wire:{plain:hx(plain),colored:hx(colored)},exactCaps:2,oneUnder:2,rawExact:true,unchanged:true});
 });
 test(entry+": R94 PLY edge typed loss and hostile primitive denials",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"denials");const {e,r,g,rid}=f;
  const alpha=C.flat();alpha[3]=1.125;const rgb=C.flat();rgb[0]=-.125;
  const specs=[[{topology:"triangles",indices:[0,1,2]},topo],[{topology:"points",indices:[0,1,2]},topo],[{indices:[]},topo],[{colors:alpha},colorErr],[{colors:rgb},colorErr],[{uvs1:UV.flat()},stream],[{tangents:Array(5).fill([1,0,0,1]).flat()},stream]];
  const cases=specs.map(([o,label])=>[create(e,o),label]);const stale=e.geometries.clone(g);e.geometries.remove(stale);const before=state(e),rb=rawState(r);
  const proto=Raw.prototype,original=proto[RAW];let coercions=0,calls=0;const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const bad=[[-1,CAP],[.5,CAP],[2**32,CAP],[NaN,CAP],["0",CAP],[hostile,CAP],[g,-1],[g,.5],[g,NaN],[g,Infinity],[g,CAP+1],[g,"639"],[g,hostile],[g,undefined]];
  const disposed=own(t,Engine),dead=disposed.geometries.fromPly(colored);disposed.dispose();
  try{proto[RAW]=function(){calls++;throw Error("unexpected raw");};for(const args of bad)assert.throws(()=>e.geometries[API](...args));assert.throws(()=>disposed.geometries[API](dead,CAP));assert.equal(calls,0);assert.equal(coercions,0);}finally{proto[RAW]=original;}
  for(const [id,label]of cases){error(()=>e.geometries[API](id,CAP),label);assert.deepEqual(state(e),before);}
  for(const id of [stale,0xffffffff]){assert.throws(()=>e.geometries[API](id,CAP));assert.deepEqual(state(e),before);}
  error(()=>e.geometries[API](g,0),capErr(0));error(()=>r[RAW](rid,0),capErr(0));error(()=>r[RAW](rid,CAP+1),"PLY edge export maxBytes exceeds 8 MiB");assert.throws(()=>r[RAW](0xffffffff,CAP));
  assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);assert.deepEqual(attrs(e,g),f.a);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);assert.equal(e.geometries.fromPly(plain),stale+1);
  mark({entry,case:"denials",gold,control:f.control,lossy:cases.length,invalidJs:bad.length,coercions,rawCalls:calls,stale:2,rawDenials:3,unchanged:true,noIdConsumed:true});
 });
}
