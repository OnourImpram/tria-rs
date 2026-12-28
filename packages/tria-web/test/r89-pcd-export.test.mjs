// R89 test-first: bounded local binary PCD output, never scene or sensor pose.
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
const CAP=8*1024*1024,W=96,H=80,API="exportPcd",RAW="export_geometry_pcd";
const POS=[-0,0,.25,.75,-.5,.25,-0,0,.25,-.5,.75,.25],N=[-0,2,-1,1,0,-0,0,0,0,.25,.5,.75],RGB=[0x0080ff,0xff7f01,0x1140f0,0x010203],I=[0,1,2,3],U=Array(8).fill(0);
const sha=b=>createHash("sha256").update(b).digest("hex"),pair=b=>({bytes:b.length,sha256:sha(b)}),mark=o=>console.log("R89_PCD_EXPORT_WEB "+JSON.stringify(o));
function header(n,colored,mode="binary"){
 const tail=colored?[" rgb"," 4"," U"," 1"]:["","","",""];
 return Buffer.from("# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z"+tail[0]+"\nSIZE 4 4 4 4 4 4"+tail[1]+"\nTYPE F F F F F F"+tail[2]+"\nCOUNT 1 1 1 1 1 1"+tail[3]+"\nWIDTH "+n+"\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS "+n+"\nDATA "+mode+"\n");
}
function wire(p=POS,n=N,rgb=RGB){
 const count=p.length/3,colored=rgb!==null,stride=colored?28:24,b=Buffer.alloc(stride*count);
 for(let i=0;i<count;i++){
  for(let k=0;k<3;k++){b.writeFloatLE(p[3*i+k],i*stride+4*k);b.writeFloatLE(n[3*i+k],i*stride+12+4*k);}
  if(colored)b.writeUInt32LE(rgb[i],i*stride+24);
 }
 return Buffer.concat([header(count,colored),b]);
}
const edited=POS.slice();edited[3]=.5;
const lattice=wire(Array.from({length:256},(_,i)=>[i,0,.25]).flat(),Array.from({length:256},()=>[0,0,1]).flat(),Array.from({length:256},(_,i)=>(i<<16)|((255-i)<<8)|((53*i)%256)));
const colored=wire(),plain=wire(POS,N,null),editedWire=wire(edited);
function compressed(){
 const body=colored.subarray(header(4,true).length),field=Buffer.concat(Array.from({length:7},(_,f)=>Buffer.concat(Array.from({length:4},(_,r)=>body.subarray(28*r+4*f,28*r+4*f+4)))));
 const parts=[];for(let i=0;i<field.length;i+=32){const c=field.subarray(i,i+32);parts.push(Buffer.from([c.length-1]),c);}
 const lzf=Buffer.concat(parts),sizes=Buffer.alloc(8);sizes.writeUInt32LE(lzf.length,0);sizes.writeUInt32LE(field.length,4);
 assert.equal(lzf.length,116);return Buffer.concat([header(4,true,"binary_compressed"),sizes,lzf]);
}
const comp=compressed();
const gold={colored:pair(colored),plain:pair(plain),edited:pair(editedWire),lattice:pair(lattice),compressedInput:pair(comp)};
assert.deepEqual(gold,{
 colored:{bytes:297,sha256:"c3023ddd23f641b3aa8c3eb3f5bc9efd7d5f94976ff4a4576262f87c577a13e8"},
 plain:{bytes:271,sha256:"50c2da6011ab48bd95ecc66e081045c158053fbb53e253d40c4a7595e81af1d0"},
 edited:{bytes:297,sha256:"3f0629b32401337d70ad66bb2aab6545eb693659cac3bc08cefe79ba492d0fa0"},
 lattice:{bytes:7357,sha256:"db3e886c2beb1f7fb717fd407668670dd14228d3fffdf3754558793fbb02558b"},
 compressedInput:{bytes:320,sha256:"402d02d07ab54b8e3b741d1f9a619216aed79444193defd65644e0caea08a851"}
});
function own(t,Engine){const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt({eye:[0,0,4],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:16});e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;}
function rawOwn(t,Raw){const e=new Raw(W,H);t.after(()=>e.free());e.set_camera_with_up(Float32Array.of(0,0,4),Float32Array.of(0,0,0),Float32Array.of(0,1,0),.9,.25,16);e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));return e;}
const glb=e=>Buffer.from(e.exportGlb({camera:false})),frame=e=>Buffer.from(e.renderCpu());
const state=e=>({ids:e.scene.ids(),json:e.exportSceneJson(),glb:glb(e),telemetry:e.telemetry()});
const rawState=e=>({json:e.export_scene_json(),glb:Buffer.from(e.export_scene_glb(false)),telemetry:e.telemetry_json()});
function attrs(e,g,col=true,p=POS){
 const a=e.geometries.readAttributes(g);assert.equal(a.topology,"points");assert.deepEqual([...a.positions],p);assert.deepEqual([...a.normals],N);assert.deepEqual([...a.indices],I);assert.deepEqual([...a.uvs],U);
 for(const k of ["uvs1","sourceUv0","tangents"])assert.equal(a[k],null);
 if(!col){assert.equal(a.colors,null);return a;}
 assert.equal(a.colors.length,16);
 for(let i=0;i<4;i++){
  for(let j=0;j<3;j++){const s=((RGB[i]>>[16,8,0][j])&255)/255,expected=s<=.04045?s/12.92:Math.pow((s+.055)/1.055,2.4);assert.ok(Math.abs(a.colors[i*4+j]-expected)<1e-6);}
  assert.equal(a.colors[4*i+3],1);
 }
 return a;
}
function reference(t,Engine,Raw){
 const e=own(t,Engine),r=rawOwn(t,Raw),g=e.geometries.fromPcd(colored),rid=r.import_pcd(colored);
 const a=attrs(e,g);const plainId=e.geometries.fromPcd(plain);attrs(e,plainId,false);e.geometries.remove(plainId);
 const compressedId=e.geometries.fromPcd(comp);assert.deepEqual(attrs(e,compressedId),a);e.geometries.remove(compressedId);
 const material=e.materials.create({unlit:true});e.scene.addMesh("ordinary PCD",g,material);
 const m=r.set_material(undefined,"unlit",Float64Array.of(1));r.add_node("ordinary PCD",undefined,rid,m,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);
 const rgba=frame(e),bytes=glb(e);assert.equal(rgba.length,W*H*4);assert.ok(rgba.some((v,i)=>i%4!==3&&v>40));assert.deepEqual(rgba,Buffer.from(r.render_cpu()));assert.deepEqual(bytes,Buffer.from(r.export_scene_glb(false)));
 const ply=Buffer.from(e.geometries.exportPly(g)),obj=Buffer.from(e.geometries.exportObj(g));assert.deepEqual(ply,Buffer.from(r.export_geometry_ply(rid,CAP)));assert.deepEqual(obj,Buffer.from(r.export_geometry_obj(rid,CAP)));
 assert.throws(()=>e.geometries.exportStl(g));assert.throws(()=>r.export_geometry_stl(rid,CAP));
 const packet=Buffer.from(r.geometry_attributes_snapshot(rid,1024));
 return {e,r,g,rid,a,rgba,bytes,packet,ply,obj,control:{frame:pair(rgba),glb:pair(bytes),packet:pair(packet),ply:pair(ply),obj:pair(obj)}};
}
function requireApi(f,Raw,entry,kind){
 const types=[typeof f.e.geometries[API],typeof Raw.prototype[RAW]];if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);const before=state(f.e),rb=rawState(f.r);
 assert.throws(()=>f.e.geometries[API](f.g,CAP),TypeError);assert.throws(()=>f.r[RAW](f.rid,CAP),TypeError);
 assert.deepEqual(state(f.e),before);assert.deepEqual(rawState(f.r),rb);assert.deepEqual(attrs(f.e,f.g),f.a);assert.deepEqual(glb(f.e),f.bytes);
 mark({entry,case:kind+"-absent",gold,control:f.control,types,errorClass:"TypeError",unchanged:true});
 assert.fail("R89_PCD_EXPORT_REQUIRED "+kind);
}
function error(fn,label){return assert.throws(fn,e=>{assert.ok(e instanceof Error);assert.equal(e.message,label);return true;});}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R89 existing PCD and ordinary mesh export controls",t=>{
  const f=reference(t,Engine,Raw),clone=f.e.geometries.clone(f.g);
  f.e.geometries.updatePositionsRange(clone,1,[.5,-.5,.25],1024);attrs(f.e,clone,true,edited);assert.deepEqual(attrs(f.e,f.g),f.a);f.e.geometries.remove(clone);
  assert.deepEqual(frame(f.e),f.rgba);assert.deepEqual(glb(f.e),f.bytes);
  mark({entry,case:"healthy",gold,control:f.control,rawEqual:true,cloneExact:true,stlDenied:true,wire:{colored:colored.toString("hex"),plain:plain.toString("hex"),compressed:comp.toString("hex")},packet:f.packet.toString("hex"),ply:f.ply.toString("hex"),obj:f.obj.toString("hex"),frame:f.rgba.toString("hex"),glb:f.bytes.toString("hex")});
 });
 test(entry+": R89 owned local binary PCD and clone range",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"owned");const {e,r,g,rid}=f,before=state(e),rb=rawState(r);
  const first=e.geometries[API](g,297),second=e.geometries[API](g,CAP);
  assert.equal(Object.getPrototypeOf(first),Uint8Array.prototype);assert.notEqual(first.buffer,second.buffer);
  assert.deepEqual(Buffer.from(first),colored);assert.deepEqual(Buffer.from(second),colored);assert.deepEqual(Buffer.from(r[RAW](rid,CAP)),colored);
  second.fill(0);assert.deepEqual(Buffer.from(first),colored);assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),colored);
  assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);assert.deepEqual(attrs(e,g),f.a);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);
  const clone=e.geometries.clone(g);e.geometries.updatePositionsRange(g,1,[.5,-.5,.25],1024);
  assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),editedWire);assert.deepEqual(Buffer.from(e.geometries[API](clone,CAP)),colored);assert.deepEqual(attrs(e,clone),f.a);
  const reopened=e.geometries.fromPcd(first);assert.deepEqual(attrs(e,reopened),f.a);e.geometries.remove(reopened);e.geometries.remove(clone);e.dispose();
  assert.deepEqual(Buffer.from(first),colored);assert.ok(second.every(x=>x===0));
  mark({entry,case:"owned",gold,control:f.control,wire:{colored:colored.toString("hex"),edited:editedWire.toString("hex")},owned:true,immutable:true,rawExact:true,clone:true,reopened:true,retiredCopy:true});
 });
 test(entry+": R89 exact complete color lattice and byte caps",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"caps");const {e,r,g,rid}=f;
  const a=e.geometries.fromPcd(plain),b=r.import_pcd(plain),l=e.geometries.fromPcd(lattice),rl=r.import_pcd(lattice);
  const before=state(e),rb=rawState(r);
  assert.deepEqual(Buffer.from(e.geometries[API](a,plain.length)),plain);assert.deepEqual(Buffer.from(r[RAW](b,plain.length)),plain);
  assert.deepEqual(Buffer.from(e.geometries[API](l,lattice.length)),lattice);assert.deepEqual(Buffer.from(r[RAW](rl,lattice.length)),lattice);
  error(()=>e.geometries[API](g,296),"PCD export exceeds maxBytes (296)");error(()=>r[RAW](rid,296),"PCD export exceeds maxBytes (296)");
  error(()=>e.geometries[API](a,270),"PCD export exceeds maxBytes (270)");error(()=>e.geometries[API](l,7356),"PCD export exceeds maxBytes (7356)");
  assert.deepEqual(Buffer.from(e.geometries[API](g,CAP)),colored);assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
  mark({entry,case:"caps",gold,control:f.control,plain:plain.toString("hex"),lattice:lattice.toString("hex"),latticeEntries:256,exactCaps:3,oneUnder:3,rawExact:true,unchanged:true});
 });
 test(entry+": R89 typed lossy inputs and hostile primitive denials",t=>{
  const f=reference(t,Engine,Raw);requireApi(f,Raw,entry,"denials");const {e,r,g,rid}=f;
  const create=o=>e.geometries.create({positions:POS,normals:N,indices:I,topology:"points",uvs:U,...o});
  const topology="PCD export requires identity-indexed nonempty points",uv="PCD export requires bitwise zero primary UVs",color="PCD export requires opaque exactly representable sRGB8 colors",stream="PCD export would omit an extra vertex stream";
  const c=x=>Array.from({length:4},()=>x).flat(),u=U.slice(),neg=U.slice();u[0]=.125;neg[0]=-0;
  const cases=[[{indices:[1,0,2,3]},topology],[{indices:[0,0,2,3]},topology],[{topology:"lines",indices:[0,1]},topology],[{topology:"triangles",indices:[0,1,2]},topology],[{uvs:u},uv],[{uvs:neg},uv],[{colors:c([.5,0,1,1])},color],[{colors:c([1,0,1,.5])},color],[{colors:c([-0,0,1,1])},color],[{uvs1:U},stream],[{tangents:c([1,0,0,1])},stream]].map(([o,label])=>[create(o),label]);
  const stale=e.geometries.clone(g);e.geometries.remove(stale);const prior=state(e),rb=rawState(r);
  const proto=Raw.prototype,original=proto[RAW];let coercions=0,calls=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");}};
  const bad=[[-1,CAP],[.5,CAP],[2**32,CAP],[NaN,CAP],["0",CAP],[hostile,CAP],[g,-1],[g,.5],[g,NaN],[g,Infinity],[g,CAP+1],[g,"297"],[g,hostile],[g,undefined]];
  const disposed=own(t,Engine),dead=disposed.geometries.fromPcd(colored);disposed.dispose();
  try{proto[RAW]=function(){calls++;throw Error("unexpected raw");};
   for(const args of bad)assert.throws(()=>e.geometries[API](...args));
   assert.throws(()=>disposed.geometries[API](dead,CAP));assert.equal(calls,0);assert.equal(coercions,0);
  }finally{proto[RAW]=original;}
  for(const [id,label]of cases){error(()=>e.geometries[API](id,CAP),label);assert.deepEqual(state(e),prior);}
  for(const id of [stale,0xffffffff]){assert.throws(()=>e.geometries[API](id,CAP));assert.deepEqual(state(e),prior);}
  error(()=>e.geometries[API](g,0),"PCD export exceeds maxBytes (0)");error(()=>r[RAW](rid,0),"PCD export exceeds maxBytes (0)");error(()=>r[RAW](rid,CAP+1),"PCD export maxBytes exceeds 8 MiB");assert.throws(()=>r[RAW](0xffffffff,CAP));
  assert.deepEqual(state(e),prior);assert.deepEqual(rawState(r),rb);assert.deepEqual(attrs(e,g),f.a);assert.deepEqual(frame(e),f.rgba);assert.deepEqual(glb(e),f.bytes);assert.equal(e.geometries.fromPcd(plain),stale+1);
  mark({entry,case:"denials",gold,control:f.control,lossy:cases.length,invalidJs:bad.length,coercions,rawCalls:calls,stale:2,rawDenials:3,unchanged:true,noIdConsumed:true});
 });
}
