// Prospective R104: actual public GPU-capable WASM OBJ/MTL DDS sidecars,
// using CPU render, exact decoded texture ownership and GLB; not hardware GPU.
import assert from "node:assert/strict";
import {test} from "node:test";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {Model,TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const VALID=[
 ["ascending-alpha-low-first",4,4,"444453207c0000000710080004000000040000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4","0000ff00ff0000115500aa22aa0055330000ff44ff0000555500aa66aa0055770000ff88ff0000995500aaaaaa0055bb0000ffccff0000dd5500aaeeaa0055ff"],
 ["descending-alpha-high-first",4,4,"444453207c000000071008000400000004000000100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000040000004458543300000000000000000000000000000000000000000010000000000000000000000000000000000000efcdab896745230100f81f00e41b6c93","ff0000ff0000ffeeaa0055dd5500aacc5500aabbaa0055aa0000ff99ff000088ff0000775500aa66aa0055550000ff445500aa33ff0000220000ff11aa005500"],
 ["equal-rgb-endpoints",4,4,"444453207c0000000710080004000000040000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000000ff01ee12dd23cc3e007e007e41b6c93","00ff00ff00ff000000ff000000ff00ff00ff00ee00ff001100ff001100ff00ee00ff00dd00ff002200ff002200ff00dd00ff00cc00ff003300ff003300ff00cc"],
 ["crop5x7",5,7,"444453207c0000000710080007000000050000004000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4efcdab896745230100f81f00e41b6c930ff01ee12dd23cc3e007e007e41b6c9300123456789abcde3ba5302203e41b93","0000ff00ff0000115500aa22aa005533ff0000ff0000ff44ff0000555500aa66aa0055775500aabb0000ff88ff0000995500aaaaaa0055bbff0000770000ffccff0000dd5500aaeeaa0055ff5500aa3300ff00ff00ff000000ff000000ff00ff4d65a20000ff00ee00ff001100ff001100ff00eea5a6de4400ff00dd00ff002200ff002200ff00dd4d65a288"],
 ["tiny-alpha-zero-selector3",1,1,"444453207c00000007100800010000000100000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854330000000000000000000000000000000000000000001000000000000000000000000000000000000000123456789abcde3ba5302203e41b93","4d65a200"],
 ["mip-one",4,4,"444453207c00000007100a0004000000040000001000000000000000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4","0000ff00ff0000115500aa22aa0055330000ff44ff0000555500aa66aa0055770000ff88ff0000995500aaaaaa0055bb0000ffccff0000dd5500aaeeaa0055ff"],
 ["r79-r90-former-dxt3-denial",5,3,"444453207c000000071008000300000005000000200000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000040000004458543300000000000000000000000000000000000000000010000000000000000000000000000000000000d20088c6fa88c6fa00f8e007e4e4e4e400fa37a2b137a2b11f0000f81b1b1b1b","ff00002200ff00ddaa55000055aa0000aa005500ff00008800ff0088aa55006655aa00ccaa005577ff0000aa00ff00ffaa55008855aa0088aa005511"],
];
const OLD="asset: unsupported asset feature: DDS supports only the legacy DXT5/BC3 FourCC";
const OBJ="mtllib dxt3.mtl\no dxt3\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL="newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./color map.dds\n";
const enc=s=>new TextEncoder().encode(s),hash=b=>createHash("sha256").update(b).digest("hex"),hex=b=>Buffer.from(b).toString("hex");
const mark=o=>console.log("R104_BC2_WEB "+JSON.stringify(o));
const bytes=s=>Uint8Array.from(Buffer.from(s,"hex"));
function tga(w,h,rgba){
 const b=Buffer.alloc(18);b[2]=2;b.writeUInt16LE(w,12);b.writeUInt16LE(h,14);b[16]=32;b[17]=0x28;
 const p=Buffer.alloc(rgba.length);
 for(let i=0;i<rgba.length;i+=4){p[i]=rgba[i+2];p[i+1]=rgba[i+1];p[i+2]=rgba[i];p[i+3]=rgba[i+3];}
 return Uint8Array.from(Buffer.concat([b,p]));
}
function engine(t,Engine=Asset){
 const e=new Engine(65,49);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function load(e,wire,name="BC2 sheet"){
 const src=enc(OBJ),mtl=enc(MTL),pixels=Uint8Array.from(wire);
 const files=new Map([["dxt3.mtl",mtl],["./color map.dds",pixels]]);
 const saved={obj:hex(src),mtl:hex(mtl),wire:hex(pixels)};
 let model;
 try{model=e.models.loadObj(src,files,{name});}
 finally{
  assert.deepEqual({obj:hex(src),mtl:hex(mtl),wire:hex(pixels)},saved);
  src.fill(0xa5);mtl.fill(0xa5);pixels.fill(0xa5);files.clear();
 }
 assert.ok(model instanceof Model);return model;
}
function read(e,model,w,h,want){
 const node=model.find("dxt3"),material=model.material("Ink");
 assert.ok(Number.isInteger(node));assert.ok(Number.isInteger(material));
 assert.equal(e.scene.getMaterials(node)[0],material);
 const geometry=e.scene.getGeometries(node)[0],mesh=e.geometries.readMesh(geometry),m=e.materials.get(material);
 assert.deepEqual([...mesh.indices],[0,1,2,0,2,3]);
 assert.deepEqual(m.baseColor,[1,1,1,.75]);assert.equal(m.blend,true);
 const texture=m.texture;assert.ok(Number.isInteger(texture));
 const tx=e.textures.readPixels(texture,w*h*4);
 assert.deepEqual([tx.width,tx.height,tx.colorSpace,tx.wrapU,tx.wrapV,tx.filter,tx.linearLevelZero],[w,h,"srgb","repeat","repeat","linear",false]);
 assert.equal(hex(tx.data),hex(want));tx.data.fill(0);
 assert.equal(hex(e.textures.readPixels(texture,w*h*4).data),hex(want));
 return {root:model.root,node,geometry,material,texture};
}
function state(e){
 const frame=Buffer.from(e.renderCpu()),glb=Buffer.from(e.exportGlb({camera:false})),telemetry=e.telemetry();
 assert.equal(frame.length,65*49*4);delete telemetry.frame_count;
 return {nodes:e.scene.ids(),lights:e.lights.ids(),telemetry,scene:e.exportSceneJson(),frame,glb};
}
const identity=s=>hash(JSON.stringify({nodes:s.nodes,lights:s.lights,telemetry:s.telemetry,scene:s.scene,frame:hash(s.frame),glb:hash(s.glb)}));
function renderReport(s,want){const visible=want.some((v,i)=>i%4===3&&v>0);assert.equal(s.frame.some((v,i)=>i%4!==3&&v>0),visible);return {frame:hash(s.frame),glb:hex(s.glb),state:identity(s),visible};}
const deniedMessage=e=>String(e.message??e);
test("R104 DDS BC2 base entry remains model-free and existing owned textures work",t=>{
 const e=engine(t,Base);assert.equal(e.models,undefined);
 const p=bytes(VALID[0][4]),id=e.textures.create({width:4,height:4,data:p});p.fill(0);
 const tx=e.textures.readPixels(id,64);assert.equal(hex(tx.data),VALID[0][4]);
 mark({case:"base",modelFree:true,rgba:hex(tx.data),owned:true});
});
test("R104 DDS BC2 retained TGA sidecar controls preserve exact RGBA and GLB",t=>{
 for(const [name,w,h,,rgba] of VALID){
  const e=engine(t);const want=bytes(rgba),wire=tga(w,h,want);
  const model=load(e,wire),ids=read(e,model,w,h,want);
  mark({case:"healthy-"+name,wire:hex(wire),width:w,height:h,rgba,ids,...renderReport(state(e),want),owned:true});
 }
});
test("R104 DDS BC2 actual GPU-capable OBJ sidecar import",t=>{
 let missing=0;
 for(const [name,w,h,wire,rgba]of VALID){
  const e=engine(t),ref=engine(t),want=bytes(rgba),control=tga(w,h,want);
  const before=state(e),expectedModel=load(ref,control),expected=read(ref,expectedModel,w,h,want),expectedState=state(ref);
  let model,error=null;
  try{model=load(e,bytes(wire));}catch(err){error=deniedMessage(err);}
  if(error!==null){
   assert.equal(error,OLD);const after=state(e);assert.deepEqual(after,before);
   const next=read(e,load(e,control),w,h,want);assert.deepEqual(next,expected);assert.deepEqual(state(e),expectedState);
   mark({case:"target-"+name,wire,width:w,height:h,old:true,error,before:identity(before),after:identity(after),next,expected,atomic:true,recovered:true});missing++;
  }else{
   const ids=read(e,model,w,h,want);assert.deepEqual(ids,expected);
   const actual=state(e);assert.deepEqual(actual,expectedState);assert.notDeepEqual(actual.scene,before.scene);if(want.some((v,i)=>i%4===3&&v>0))assert.notDeepEqual(actual.frame,before.frame);else assert.deepEqual(actual.frame,before.frame);
   mark({case:"target-"+name,wire,width:w,height:h,old:false,rgba,ids,...renderReport(actual,want),owned:true,referenceExact:true});
  }
 }
 assert.equal(missing,0,"R104_BC2_WEB_REQUIRED valid");
});
function patch(wire,at,value){const b=Buffer.from(wire,"hex");b.writeUInt32LE(value,at);return hex(b);}
test("R104 DDS BC2 malformed sidecars deny atomically with exact diagnostics",t=>{
 const source=VALID[0][3],want=bytes(VALID[0][4]),control=tga(4,4,want);
 const cases=[
  ["short-header",source.slice(0,254),"asset: decoding failed: invalid or truncated DDS header",false],
  ["dxt2",patch(source,84,0x32545844),OLD,false],
  ["truncated-block",source.slice(0,-2),"asset: decoding failed: DDS block payload length mismatch",true],
  ["wrong-linear-size",patch(source,20,8),"asset: decoding failed: DDS block payload length mismatch",true],
  ["zero-width",patch(source,16,0),"asset: decoding failed: zero-sized DDS image",true],
  ["huge-width",patch(source,16,0xffffffff),"asset: asset limit exceeded: DDS image dimensions",true],
 ];
 let missing=0;
 for(const [name,wire,expected,priority]of cases){
  const e=engine(t),ref=engine(t);
  const seed=read(e,load(e,control,"seed"),4,4,want),seedRef=read(ref,load(ref,control,"seed"),4,4,want);assert.deepEqual(seed,seedRef);
  const before=state(e);assert.deepEqual(before,state(ref));
  let error=null;try{load(e,bytes(wire),"invalid");}catch(err){error=deniedMessage(err);}
  assert.notEqual(error,null);
  const old=error!==expected;if(old){assert.equal(priority,true);assert.equal(error,OLD);missing++;}
  const after=state(e);assert.deepEqual(after,before);
  const next=read(e,load(e,control,"next"),4,4,want),expectedNext=read(ref,load(ref,control,"next"),4,4,want);
  assert.deepEqual(next,expectedNext);assert.deepEqual(state(e),state(ref));
  mark({case:"deny-"+name,wire,error,old,before:identity(before),after:identity(after),seed,next,expectedNext,atomic:true,recovered:true});
 }
 assert.equal(missing,0,"R104_BC2_WEB_REQUIRED typed-negative");
});
