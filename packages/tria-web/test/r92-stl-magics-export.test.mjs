// R92 test-first: explicit owned Magics-style colored binary STL; no renderer parity.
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
const CAP=8*1024*1024,W=48,H=40,API="exportStlMagics",RAW="export_geometry_stl_magics",A=[13,97,222,173],WORDS=[31,0x8000,0x7623];
const FACES=[[0,0,0,1,0,0,0,1,0],[1,0,0,1,1,0,0,1,0],[2,0,0,3,0,0,2,1,0]];
const sha=b=>createHash("sha256").update(b).digest("hex"),pair=b=>({bytes:b.length,sha256:sha(b)}),hx=b=>Buffer.from(b).toString("hex"),mark=o=>console.log("R92_STL_MAGICS_WEB "+JSON.stringify(o));
function wire(faces,words,def){
 const b=Buffer.alloc(84+50*faces.length);b.write("Tria.rs binary",0);b.write("COLOR=",14);
 b.set(def,20);b.writeUInt32LE(faces.length,80);
 for(let i=0;i<faces.length;i++){const off=84+50*i;[0,0,1,...faces[i]].forEach((v,j)=>b.writeFloatLE(v,off+4*j));b.writeUInt16LE(words[i],off+48);}
 return b;
}
const edit=FACES.map(x=>x.slice());edit[2][3]=3.25;
const latticeFaces=Array.from({length:32},()=>FACES[0]),latticeWords=Array.from({length:32},(_,i)=>i|((31-i)<<5)|(((i*7)%32)<<10));
const colored=wire(FACES,WORDS,A),transparent=wire(FACES.slice(0,2),[31,0x7623],[0,0,0,0]),repeated=wire([...FACES,FACES[1]],[31,0x8000,0x7623,0x8000],A),edited=wire(edit,WORDS,A),lattice=wire(latticeFaces,latticeWords,[0,0,0,255]);
const gold={colored:pair(colored),transparent:pair(transparent),repeated:pair(repeated),edited:pair(edited),lattice:pair(lattice)};
assert.deepEqual(gold,{
 colored:{bytes:234,sha256:"f4315b61d112ff3cbe604409c34e51e698e2fe22090ea0e04137efc9cb3ee50f"},
 transparent:{bytes:184,sha256:"1335d2fba97a5beb2048be2f2b49426061c08480e06f00f8c568f853a5398136"},
 repeated:{bytes:284,sha256:"2f9eb6828925135c9fcc094bbbb94f772f1defb4bb3e2b1f7ea839862970ccab"},
 edited:{bytes:234,sha256:"bef677eadc6594fec2f7a54a9326b8effc4b76a211b19c6f7c7350b785726f4c"},
 lattice:{bytes:1684,sha256:"ce9fcf4ab8f2060a626a35e5bff7e4378a888442942f11a9a355488a2f1dbef8"}
});
function own(t,Engine){const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;}
function rawOwn(t,Raw){const e=new Raw(W,H);t.after(()=>e.free());e.set_camera_with_up(Float32Array.of(0,0,4),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.25,16);e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;}
const glb=e=>Buffer.from(e.exportGlb({camera:false})),frame=e=>Buffer.from(e.renderCpu()),state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()}),rawState=e=>({json:e.export_scene_json(),glb:Buffer.from(e.export_scene_glb(false)),telemetry:e.telemetry_json()});
function srgb(s){return s<=.04045?s/12.92:Math.pow((s+.055)/1.055,2.4);}
function attrs(e,g,faces=FACES,words=WORDS,def=A){
 const a=e.geometries.readAttributes(g);assert.equal(a.topology,"triangles");assert.equal(a.indices.length,3*faces.length);assert.ok(a.colors);
 for(let j=0;j<faces.length;j++){const w=words[j],rgb=w&0x8000?def.slice(0,3).map(x=>x/255):[w&31,(w>>5)&31,(w>>10)&31].map(x=>x/31);
  // The exact second authored facet (including its repeated occurrence) has
  // a negative-zero Y geometric normal after the existing import.
  const normal=faces[j][6]<faces[j][0]?[0,-0,1]:[0,0,1];
  for(let k=0;k<3;k++){const i=a.indices[3*j+k];assert.deepEqual([...a.positions.slice(3*i,3*i+3)],faces[j].slice(3*k,3*k+3));assert.deepEqual([...a.normals.slice(3*i,3*i+3)],normal);assert.deepEqual([...a.uvs.slice(2*i,2*i+2)],[0,0]);for(let c=0;c<3;c++)assert.ok(Math.abs(a.colors[4*i+c]-srgb(rgb[c]))<1e-6);assert.equal(a.colors[4*i+3],Math.fround(def[3]/255));}
 }
 for(const k of ["uvs1","sourceUv0","tangents"])assert.equal(a[k],null);return a;
}
function reference(t,Engine,Raw){
 const e=own(t,Engine),r=rawOwn(t,Raw),g=e.geometries.fromStl(colored),rid=r.import_stl(colored),a=attrs(e,g);assert.equal(a.positions.length,27);
 const tr=e.geometries.fromStl(transparent);attrs(e,tr,FACES.slice(0,2),[31,0x7623],[0,0,0,0]);e.geometries.remove(tr);
 const m=e.materials.create({unlit:true});e.scene.addMesh("Magics facets",g,m);
 const rm=r.set_material(undefined,"unlit",Float64Array.of(1));r.add_node("Magics facets",undefined,rid,rm,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);
 const rgba=frame(e),bytes=glb(e),packet=Buffer.from(r.geometry_attributes_snapshot(rid,2048)),ply=Buffer.from(e.geometries.exportPly(g));
 assert.equal(rgba.length,W*H*4);assert.ok(rgba.some((x,i)=>i%4!==3&&x>40));assert.deepEqual(rgba,Buffer.from(r.render_cpu()));assert.deepEqual(bytes,Buffer.from(r.export_scene_glb(false)));assert.deepEqual(ply,Buffer.from(r.export_geometry_ply(rid,CAP)));
 assert.throws(()=>e.geometries.exportStl(g));assert.throws(()=>r.export_geometry_stl(rid,CAP));
 return {e,r,g,rid,a,rgba,bytes,packet,ply,control:{frame:pair(rgba),glb:pair(bytes),packet:pair(packet),ply:pair(ply)}};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(f.e),rb=rawState(f.r);
 assert.throws(()=>f.e.geometries[API](f.g,CAP),TypeError);assert.throws(()=>f.r[RAW](f.rid,CAP),TypeError);
 assert.deepEqual(state(f.e),before);assert.deepEqual(rawState(f.r),rb);assert.deepEqual(attrs(f.e,f.g),f.a);assert.deepEqual(glb(f.e),f.bytes);
 mark({entry,case:kind+"-absent",gold,control:f.control,types,errorClass:"TypeError",unchanged:true});assert.fail("R92_STL_MAGICS_REQUIRED "+kind);
}
function error(fn,label){assert.throws(fn,e=>{assert.ok(e instanceof Error);assert.equal(e.message,label);return true;});}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R92 existing STL Magics colored import and legacy export",t=>{
  const f=reference(t,Engine,Raw),clone=f.e.geometries.clone(f.g);
  f.e.geometries.updatePositionsRange(clone,7,[3.25,0,0],2048);attrs(f.e,clone,edit);assert.deepEqual(attrs(f.e,f.g),f.a);f.e.geometries.remove(clone);assert.deepEqual(frame(f.e),f.rgba);assert.deepEqual(glb(f.e),f.bytes);
  mark({entry,case:"healthy",gold,control:f.control,wire:{colored:hx(colored),transparent:hx(transparent)},frame:hx(f.rgba),glb:hx(f.bytes),packet:hx(f.packet),ply:hx(f.ply),cloneExact:true,rawEqual:true,oldStlDenied:true});
 });
 test(entry+": R92 owned STL Magics local facet roundtrip and copy",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"owned");const {e,r,g,rid}=f,before=state(e),rb=rawState(r);
  const one=e.geometries[API](g,234),two=e.geometries[API](g,CAP);assert.equal(Object.getPrototypeOf(one),Uint8Array.prototype);assert.notEqual(one.buffer,two.buffer);assert.deepEqual(Buffer.from(one),colored);assert.deepEqual(Buffer.from(two),colored);assert.deepEqual(Buffer.from(r[RAW](rid,CAP)),colored);
  two.fill(0);assert.deepEqual(Buffer.from(one),colored);assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),colored);assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);assert.deepEqual(attrs(e,g),f.a);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);
  const clone=e.geometries.clone(g);e.geometries.updatePositionsRange(g,7,[3.25,0,0],2048);assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),edited);assert.deepEqual(Buffer.from(e.geometries[API](clone,CAP)),colored);assert.deepEqual(attrs(e,clone),f.a);
  const reopened=e.geometries.fromStl(one);assert.deepEqual(attrs(e,reopened),f.a);e.geometries.remove(reopened);e.geometries.remove(clone);e.dispose();assert.deepEqual(Buffer.from(one),colored);assert.ok(two.every(x=>x===0));
  mark({entry,case:"owned",gold,control:f.control,wire:{colored:hx(colored),edited:hx(edited)},owned:true,immutable:true,rawExact:true,clone:true,reopened:true,retiredCopy:true});
 });
 test(entry+": R92 exact STL Magics alpha default lattice and complete caps",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"caps");const {e,r,g,rid}=f;
  const cases=[[transparent,FACES.slice(0,2),[31,0x7623],[0,0,0,0]],[repeated,[...FACES,FACES[1]],[31,0x8000,0x7623,0x8000],A],[lattice,latticeFaces,latticeWords,[0,0,0,255]]].map(([b,faces,words,def])=>{const id=e.geometries.fromStl(b),raw=r.import_stl(b);attrs(e,id,faces,words,def);return {b,id,raw};});
  const before=state(e),rb=rawState(r);
  for(const {b,id,raw}of cases){assert.deepEqual(Buffer.from(e.geometries[API](id,b.length)),b);assert.deepEqual(Buffer.from(r[RAW](raw,b.length)),b);error(()=>e.geometries[API](id,b.length-1),"STL Magics export exceeds maxBytes ("+(b.length-1)+")");error(()=>r[RAW](raw,b.length-1),"STL Magics export exceeds maxBytes ("+(b.length-1)+")");}
  error(()=>e.geometries[API](g,233),"STL Magics export exceeds maxBytes (233)");error(()=>r[RAW](rid,233),"STL Magics export exceeds maxBytes (233)");assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),colored);assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
  mark({entry,case:"caps",gold,control:f.control,wire:{transparent:hx(transparent),repeated:hx(repeated),lattice:hx(lattice)},latticeEntries:32,exactCaps:4,oneUnder:4,rawExact:true,unchanged:true});
 });
 test(entry+": R92 typed STL Magics loss and hostile primitive denials",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"denials");const {e,r,g,rid}=f;
  const P=FACES[0],N=[0,0,1,0,0,1,0,0,1],U=[0,0,0,0,0,0],I=[0,1,2],a=173/255,red=[1,0,0,a],C=Array(3).fill(red).flat();
  const create=o=>e.geometries.create({positions:P,normals:N,indices:I,topology:"triangles",uvs:U,colors:C,...o});
  const topo="STL Magics export requires nonempty triangles",stream="STL Magics export would omit an extra vertex stream",alpha="STL Magics export requires common exactly representable alpha8",rgb="STL Magics export requires exactly representable sRGB555 or one sRGB8 default";
  const specs=[[{colors:undefined},"STL Magics export requires a color stream"],[{topology:"points",indices:[0]},topo],[{topology:"lines",indices:[0,1]},topo],[{colors:[...red,0,1,0,a,...red]},"STL Magics export requires bit-identical facet colors"],[{colors:Array(3).fill([1,0,0,.5]).flat()},alpha],[{colors:Array(3).fill([.5,0,0,a]).flat()},rgb],[{colors:Array(3).fill([-0,0,1,a]).flat()},rgb],[{uvs1:U},stream],[{tangents:Array(3).fill([1,0,0,1]).flat()},stream]];
  const cases=specs.map(([o,label])=>[create(o),label]);const stale=e.geometries.clone(g);e.geometries.remove(stale);const before=state(e),rb=rawState(r);
  const proto=Raw.prototype,original=proto[RAW];let coercions=0,calls=0;const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const bad=[[-1,CAP],[.5,CAP],[2**32,CAP],[NaN,CAP],["0",CAP],[hostile,CAP],[g,-1],[g,.5],[g,NaN],[g,Infinity],[g,CAP+1],[g,"234"],[g,hostile],[g,undefined]];
  const disposed=own(t,Engine),dead=disposed.geometries.fromStl(colored);disposed.dispose();
  try{proto[RAW]=function(){calls++;throw Error("unexpected raw");};for(const args of bad)assert.throws(()=>e.geometries[API](...args));assert.throws(()=>disposed.geometries[API](dead,CAP));assert.equal(calls,0);assert.equal(coercions,0);}finally{proto[RAW]=original;}
  for(const [id,label]of cases){error(()=>e.geometries[API](id,CAP),label);assert.deepEqual(state(e),before);}
  for(const id of [stale,0xffffffff]){assert.throws(()=>e.geometries[API](id,CAP));assert.deepEqual(state(e),before);}
  error(()=>e.geometries[API](g,0),"STL Magics export exceeds maxBytes (0)");error(()=>r[RAW](rid,0),"STL Magics export exceeds maxBytes (0)");error(()=>r[RAW](rid,CAP+1),"STL Magics export maxBytes exceeds 8 MiB");assert.throws(()=>r[RAW](0xffffffff,CAP));
  assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);assert.deepEqual(attrs(e,g),f.a);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);assert.equal(e.geometries.fromStl(transparent),stale+1);
  mark({entry,case:"denials",gold,control:f.control,lossy:cases.length,invalidJs:bad.length,coercions,rawCalls:calls,stale:2,rawDenials:3,unchanged:true,noIdConsumed:true});
 });
}
