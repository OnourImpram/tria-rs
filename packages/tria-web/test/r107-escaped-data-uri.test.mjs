// R107 exact glTF Base64 URI body, ownership and atomic local adoption.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {Model,TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const raw=readFileSync(new URL("../../../crates/tria/tests/r107-escaped-data-uri.tsv",import.meta.url));
const sha=b=>createHash("sha256").update(b).digest("hex"),hex=b=>Buffer.from(b).toString("hex");
assert.equal(sha(raw),"f08695458233986bacffdac4d2ebb2f0e073f181c304209258b89cea72e99d29");
const [head,...lines]=raw.toString("utf8").trimEnd().split("\n"),cols=head.split("\t");
const cases=lines.map(line=>Object.fromEntries(line.split("\t").map((v,i)=>[cols[i],v]))).filter(c=>c.web==="1");
assert.equal(cases.length,46);
const POS=[0,0,0,1,0,0,0,1,0],PIXELS="0a141efffbff2b00";
const B=Buffer.from("0000000000000000000000000000803f0000000000000000000000000000803f00000000fbffff2b","hex");
const PNG=Buffer.from("89504e470d0a1a0a0000000d4948445200000002000000010806000000f4227f8a0000001149444154789c63e01291fbfffbbf3603000dd30361e0eed0200000000049454e44ae426082","hex");
assert.equal(sha(B),"93d1ab7039b12b2bda2b4b8f39baa924a7632eae618edd1a576830b042b95314");
assert.equal(sha(PNG),"a34c00f333504ed3dae2ce2bf8b7621361fa66ff980c8c146196bff06ef6b2ba");
const BU="data:application/octet-stream;base64,AAAAAAAAAAAAAAAAAACAPwAAAAAAAAAAAAAAAAAAgD8AAAAA+///Kw==";
const PU="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAABCAYAAAD0In+KAAAAEUlEQVR4nGPgEpH7//u/NgMADdMDYeDu0CAAAAAASUVORK5CYII=";
const EB="./shape%20one.bin",EI="./color%2Braw.png";
const healthy=cases.find(c=>c.case==="plain-octet");
const mark=o=>console.log("R107_DATA_URI_WEB "+JSON.stringify(o));
const errors={I:"invalid asset",U:"unsupported asset feature",L:"asset limit exceeded"};
const display=s=>errors[s[0]]+": "+s.slice(2);
function engine(Engine=Asset){
 const e=new Engine(48,40);e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function reference(c){
 assert.equal(c.doc.split(c.buffer_uri).length,2);
 let doc=c.doc.replace(c.buffer_uri,BU);
 if(c.image==="1"){assert.equal(doc.split(c.image_uri).length,2);doc=doc.replace(c.image_uri,PU);}
 return {...c,doc,deps:"-"};
}
async function load(e,c,name="actual"){
 const calls=[],owners=[];
 function resolve(uri){
  calls.push(uri);
  let raw;if(uri===EB)raw=B;else if(uri===EI)raw=PNG;else throw Error("unexpected R107 external URI "+uri);
  const p=new Uint8Array(raw.length+8).fill(0xa5),v=p.subarray(3,3+raw.length);v.set(raw);
  owners.push([p,hex(p)]);return v;
 }
 try{const m=await e.models.loadGltf(c.doc,resolve,{name,lights:false});assert.ok(m instanceof Model);return m;}
 finally{
  assert.deepEqual(calls,c.deps==="-"?[]:c.deps.split("|"));
  for(const [p,before] of owners){assert.equal(hex(p),before);p.fill(0);}
 }
}
function inspect(e,m,c,reopened=false){
 const node=m.find("R107");assert.ok(Number.isInteger(node));
 const attached=e.scene.getMaterials(node);assert.equal(attached.length,1);const material=attached[0];assert.ok(Number.isInteger(material));
 // GLB writer canonicalizes material names; the authored import still
 // must retain the explicitly named material.
 if(!reopened)assert.equal(m.material("Ink"),material);
 const geometry=e.scene.getGeometries(node)[0],mesh=e.geometries.readMesh(geometry),mat=e.materials.get(material);
 assert.deepEqual([...mesh.indices],[0,1,2]);assert.deepEqual([...mesh.positions],POS);assert.deepEqual(mat.baseColor,[1,1,1,1]);
 if(c.image==="1"){
  assert.ok(Number.isInteger(mat.texture));assert.equal(mat.blend,true);
  const tx=e.textures.readPixels(mat.texture,8);
  assert.deepEqual([tx.width,tx.height,tx.colorSpace],[2,1,"srgb"]);assert.equal(hex(tx.data),PIXELS);
  tx.data.fill(0);assert.equal(hex(e.textures.readPixels(mat.texture,8).data),PIXELS);
 }else assert.equal(mat.texture,null);
 return {root:m.root,node,geometry,material,texture:mat.texture};
}
function state(e){
 const frame=Buffer.from(e.renderCpu()),glb=Buffer.from(e.exportGlb({camera:false})),telemetry=e.telemetry();delete telemetry.frame_count;
 assert.equal(frame.length,48*40*4);return {nodes:e.scene.ids(),lights:e.lights.ids(),telemetry,scene:e.exportSceneJson(),frame,glb};
}
function digest(s){return sha(JSON.stringify({nodes:s.nodes,lights:s.lights,telemetry:s.telemetry,scene:s.scene,frame:sha(s.frame),glb:sha(s.glb)}));}
async function seed(e,r){
 const a=await load(e,healthy,"seed"),b=await load(r,healthy,"seed");
 assert.deepEqual(inspect(e,a,healthy),inspect(r,b,healthy));const s=state(e);assert.deepEqual(s,state(r));return s;
}
async function recover(e,r,before){
 const after=state(e);assert.deepEqual(after,before);
 const a=inspect(e,await load(e,healthy,"recovery"),healthy),b=inspect(r,await load(r,healthy,"recovery"),healthy);
 assert.deepEqual(a,b);assert.deepEqual(state(e),state(r));return {before:digest(before),after:digest(after),next:a,atomic:true,recovered:true,owned:true};
}
async function accepted(e,r,m,c){
 const ref=await load(r,reference(c));assert.deepEqual(inspect(e,m,c),inspect(r,ref,c));
 const s=state(e),t=state(r);assert.deepEqual(s,t);assert.ok(s.frame.some((v,i)=>i%4!==3&&v!==0));
 // Fresh, isolated actual/reference model for exact single-model GLB and
 // a clean re-import. The populated scenes above independently check IDs
 // and resource ownership on successful adoption.
 const a=engine(),b=engine(),reopened=engine();
 try{
  const m1=await load(a,c),m2=await load(b,reference(c));
  const ids=inspect(a,m1,c);assert.deepEqual(ids,inspect(b,m2,c));
  const one=state(a);assert.deepEqual(one,state(b));
  const wire=Uint8Array.from(one.glb),frozen=hex(wire);
  const m3=await reopened.models.loadGlb(wire,{name:"roundtrip",lights:false});
  assert.equal(hex(wire),frozen);wire.fill(0);
  inspect(reopened,m3,c,true);assert.deepEqual(Buffer.from(reopened.renderCpu()),one.frame);
  return {ids,frameSha256:sha(one.frame),glbSha256:sha(one.glb),glbBytes:one.glb.length,
          rgba:c.image==="1"?PIXELS:"-",referenceExact:true,roundtripExact:true,owned:true};
 }finally{a.dispose();b.dispose();reopened.dispose();}
}
async function exercise(c){
 const e=engine(),r=engine();try{
  const before=await seed(e,r);let m,err;
  try{m=await load(e,c);}catch(x){err=String(x.message??x);}
  const wire=hex(Buffer.from(c.doc,"utf8"));
  if(err!==undefined){
   const old=err!==display(c.new_error);
   if(old){assert.ok(c.group.startsWith("target-"),c.case);assert.equal(err,display(c.old_error),c.case);}
   else assert.equal(err,display(c.new_error),c.case);
   mark({case:c.case,group:c.group,old,wire,deps:c.deps,error:err,...await recover(e,r,before)});
   return old;
  }
  assert.equal(c.new_error,"OK",c.case);
  const result=await accepted(e,r,m,c);
  mark({case:c.case,group:c.group,old:false,wire,deps:c.deps,...result});return false;
 }finally{e.dispose();r.dispose();}
}
test("R107 escaped data URI base entry remains model-free",()=>{
 const e=engine(Base);try{
  assert.equal(e.models,undefined);const p=Uint8Array.from(Buffer.from(PIXELS,"hex")),id=e.textures.create({width:2,height:1,data:p});
  p.fill(0);assert.equal(hex(e.textures.readPixels(id,8).data),PIXELS);
  mark({case:"base",group:"base",old:false,modelFree:true,owned:true,rgba:PIXELS});
 }finally{e.dispose();}
});
test("R107 escaped data URI retained ordinary and typed controls",async()=>{
 const a=cases.filter(c=>c.group==="healthy"),b=cases.filter(c=>c.group==="retained");assert.equal(a.length,7);assert.equal(b.length,10);
 for(const c of [...a,...b])assert.equal(await exercise(c),false,c.case);
});
test("R107 escaped data URI legal mixed-case percent body and owned resources",async()=>{
 const a=cases.filter(c=>c.group==="target-legal");assert.equal(a.length,15);
 let missing=0;for(const c of a)missing+=Number(await exercise(c));assert.equal(missing,0,"R107_DATA_URI_WEB_REQUIRED valid");
});
test("R107 escaped data URI malformed single-pass body is typed and atomic",async()=>{
 const a=cases.filter(c=>c.group==="target-denial");assert.equal(a.length,14);
 let missing=0;for(const c of a)missing+=Number(await exercise(c));assert.equal(missing,0,"R107_DATA_URI_WEB_REQUIRED denial");
});
