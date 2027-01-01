// R106 exact authored opaque RGB555 TGA import and transactional local model proof.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {Model,TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const data=readFileSync(new URL("../../../crates/tria/tests/r106-tga-rgb555.tsv",import.meta.url));
const sha=b=>createHash("sha256").update(b).digest("hex"),hex=b=>Buffer.from(b).toString("hex"),bytes=s=>Uint8Array.from(Buffer.from(s,"hex"));
assert.equal(sha(data),"53abe913bb805cc28ff319dd20e0218b3844055135781846baca2c831d18c037");
const [header,...lines]=data.toString("utf8").trimEnd().split("\n"),cols=header.split("\t");
const cases=lines.map(line=>Object.fromEntries(line.split("\t").map((v,i)=>[cols[i],v]))).filter(c=>c.web==="1");
assert.equal(cases.length,43);
const OBJ="mtllib rgb555.mtl\no R106\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL="newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./color map.tga\n";
const enc=s=>new TextEncoder().encode(s);
const mark=o=>console.log("R106_TGA_WEB "+JSON.stringify(o));
const errors={U:"unsupported asset feature",D:"decoding failed",L:"asset limit exceeded"};
const display=s=>"asset: "+errors[s[0]]+": "+s.slice(2);
const healthy=cases.find(c=>c.case==="healthy-rgb24");
function control(c){
 const header=Buffer.alloc(18);header[2]=2;header.writeUInt16LE(+c.w,12);header.writeUInt16LE(+c.h,14);header[16]=32;header[17]=0x28;
 const want=Buffer.from(c.rgba,"hex"),p=Buffer.alloc(want.length);
 for(let i=0;i<p.length;i+=4){p[i]=want[i+2];p[i+1]=want[i+1];p[i+2]=want[i];p[i+3]=want[i+3];}
 return Uint8Array.from(Buffer.concat([header,p]));
}
function engine(Engine=Asset){
 const e=new Engine(48,40);e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function load(e,wire,name="actual"){
 const src=enc(OBJ),mtl=enc(MTL),p=new Uint8Array(wire.length+8).fill(0xa5),v=p.subarray(3,3+wire.length);v.set(wire);
 const files=new Map([["rgb555.mtl",mtl],["./color map.tga",v]]),before=[hex(src),hex(mtl),hex(p)];
 try{const m=e.models.loadObj(src,files,{name});assert.ok(m instanceof Model);return m;}
 finally{assert.deepEqual([hex(src),hex(mtl),hex(p)],before);src.fill(0);mtl.fill(0);p.fill(0);files.clear();}
}
function inspect(e,m,c){
 const node=m.find("R106"),material=m.material("Ink");assert.ok(Number.isInteger(node));assert.ok(Number.isInteger(material));assert.equal(e.scene.getMaterials(node)[0],material);
 const geometry=e.scene.getGeometries(node)[0],mesh=e.geometries.readMesh(geometry),mat=e.materials.get(material);
 assert.deepEqual([...mesh.indices],[0,1,2,0,2,3]);assert.deepEqual(mat.baseColor,[1,1,1,.75]);assert.equal(mat.blend,true);
 const texture=mat.texture,cap=(+c.w)*(+c.h)*4;assert.ok(Number.isInteger(texture));
 const tx=e.textures.readPixels(texture,cap);
 assert.deepEqual([tx.width,tx.height,tx.colorSpace,tx.wrapU,tx.wrapV,tx.filter,tx.linearLevelZero],[+c.w,+c.h,"srgb","repeat","repeat","linear",false]);
 assert.equal(hex(tx.data),c.rgba);tx.data.fill(0);assert.equal(hex(e.textures.readPixels(texture,cap).data),c.rgba);
 return {root:m.root,node,geometry,material,texture};
}
function state(e){
 const frame=Buffer.from(e.renderCpu()),glb=Buffer.from(e.exportGlb({camera:false})),telemetry=e.telemetry();delete telemetry.frame_count;
 assert.equal(frame.length,48*40*4);
 return {nodes:e.scene.ids(),lights:e.lights.ids(),telemetry,scene:e.exportSceneJson(),frame,glb};
}
function digest(s){return sha(JSON.stringify({nodes:s.nodes,lights:s.lights,telemetry:s.telemetry,scene:s.scene,frame:sha(s.frame),glb:sha(s.glb)}));}
function compare(e,r,m,ref,c){
 const ids=inspect(e,m,c),rid=inspect(r,ref,c);assert.deepEqual(ids,rid);
 const s=state(e),t=state(r);assert.deepEqual(s,t);assert.ok(s.frame.some((v,i)=>i%4!==3&&v!==0));
 return {ids,frameSha256:sha(s.frame),glbSha256:sha(s.glb),glbBytes:s.glb.length,rgba:c.rgba,referenceExact:true,owned:true};
}
function seed(e,r){
 const a=load(e,bytes(healthy.wire),"seed"),b=load(r,bytes(healthy.wire),"seed");assert.deepEqual(inspect(e,a,healthy),inspect(r,b,healthy));
 const s=state(e);assert.deepEqual(s,state(r));return s;
}
function recover(e,r,before){
 const after=state(e);assert.deepEqual(after,before);
 const a=inspect(e,load(e,bytes(healthy.wire),"recovery"),healthy),b=inspect(r,load(r,bytes(healthy.wire),"recovery"),healthy);
 assert.deepEqual(a,b);assert.deepEqual(state(e),state(r));
 return {before:digest(before),after:digest(after),next:a,atomic:true,recovered:true,owned:true};
}
function positive(c){
 const e=engine(),r=engine();
 try{
  const before=seed(e,r);let m,error;
  try{m=load(e,bytes(c.wire));}catch(ex){error=String(ex.message??ex);}
  if(error!==undefined){
   assert.equal(c.group,"target-legal");assert.equal(error,display(c.oldDetected));
   mark({case:c.case,group:c.group,old:true,wire:c.wire,error,...recover(e,r,before)});return true;
  }
  const ref=load(r,control(c));const result=compare(e,r,m,ref,c);
  mark({case:c.case,group:c.group,old:false,wire:c.wire,...result});return false;
 }finally{e.dispose();r.dispose();}
}
function invalid(c){
 const e=engine(),r=engine();
 try{
  const before=seed(e,r);let error;try{load(e,bytes(c.wire));}catch(ex){error=String(ex.message??ex);}
  assert.notEqual(error,undefined,c.case);
  const old=error!==display(c.newDetected);
  if(old){assert.equal(c.group,"target-denial");assert.equal(error,display(c.oldDetected));}
  else assert.equal(error,display(c.newDetected));
  mark({case:c.case,group:c.group,old,wire:c.wire,error,...recover(e,r,before)});
  return old;
 }finally{e.dispose();r.dispose();}
}
test("R106 opaque RGB555 base entry remains model-free",()=>{
 const e=engine(Base);
 try{assert.equal(e.models,undefined);const p=bytes(healthy.rgba),id=e.textures.create({width:4,height:2,data:p});p.fill(0);
 assert.equal(hex(e.textures.readPixels(id,32).data),healthy.rgba);mark({case:"base",group:"base",old:false,modelFree:true,owned:true,rgba:healthy.rgba});}
 finally{e.dispose();}
});
test("R106 opaque RGB555 retained legacy and unselected sidecar controls",()=>{
 const a=cases.filter(c=>c.group==="legacy"),b=cases.filter(c=>c.group==="retained-denial");assert.equal(a.length,5);assert.equal(b.length,10);
 for(const c of a)assert.equal(positive(c),false);for(const c of b)assert.equal(invalid(c),false);
});
test("R106 opaque RGB555 actual legal sidecar colors, origins and ownership",()=>{
 const a=cases.filter(c=>c.group==="target-legal");assert.equal(a.length,15);
 let missing=0;for(const c of a)missing+=Number(positive(c));assert.equal(missing,0,"R106_TGA_RGB555_WEB_REQUIRED valid");
});
test("R106 opaque RGB555 malformed sidecars are typed and atomic",()=>{
 const a=cases.filter(c=>c.group==="target-denial");assert.equal(a.length,13);
 let missing=0;for(const c of a)missing+=Number(invalid(c));assert.equal(missing,0,"R106_TGA_RGB555_WEB_REQUIRED denial");
});
