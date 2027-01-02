// R114 standalone MTL dissolve map: literal green channel, no paired-map or GPU claim.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base, initTriaSync as initBase} from "../src/index.ts";
import {Model, TriaEngine as Asset, initTriaSync as initAsset} from "../src/gpu.ts";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const corpus=readFileSync(new URL("../../../crates/tria/tests/r114-mtl-mapd.tsv",import.meta.url),"utf8");
const lines=corpus.trimEnd().split("\n");
assert.equal(lines.shift(),"case\tgroup\told\tnew\topacity\tuv\tbudget\tweb\tmtl\timage");
const rows=lines.map(line=>{
 const [name,group,old,want,opacity,uv,budget,web,mtl,image]=line.split("\t");
 return {name,group,old,want,opacity:Number(opacity),uv:uv.split(",").map(Number),budget,web,mtl,image};
}).filter(c=>c.web==="1");
assert.equal(rows.length,17);
const W=24,H=20,LIB="opacity.mtl",IMG="./mask image.png";
const OBJ="mtllib opacity.mtl\no MaskQuad\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const SOURCE=Uint8Array.of(12,0,231,255,13,64,145,191,245,128,0,127,0,255,8,0);
const MASK=Uint8Array.of(255,255,255,0,255,255,255,64,255,255,255,128,255,255,255,255);
const enc=s=>new TextEncoder().encode(s),hex=b=>Buffer.from(b).toString("hex"),bytes=h=>Uint8Array.from(Buffer.from(h,"hex"));
const mark=o=>console.log("R114_MAPD_WEB "+JSON.stringify(o));
const PLAIN=rows.find(c=>c.name==="plain-opaque");
const expectedError={
 syntax:"Wavefront line 7: expected finite number",
 missing:'asset: missing resource "./mask image.png"',
 encoding:"asset: unsupported asset feature: unrecognized image encoding (expected PNG, JPEG, WebP or TGA)",
};
function engine(Engine=Asset) {
 const e=new Engine(W,H);
 e.camera.lookAt({eye:[0,0,3],target:[0,0,0],up:[0,1,0],fovY:.9,near:.25,far:32});
 e.setClearColor([0,0,0,0]);e.postProcess.set({toneMap:"linear"});return e;
}
function carrier(b) {
 const all=new Uint8Array(b.length+9).fill(0xa5),view=all.subarray(3,3+b.length);view.set(b);
 const before=Buffer.from(all);return {view,end(){assert.deepEqual(Buffer.from(all),before);all.fill(0);}};
}
function load(e,c,name="actual",seed=false) {
 const src=carrier(enc(seed?OBJ.replace("o MaskQuad","o SeedQuad"):OBJ)),mtl=carrier(bytes(c.mtl));
 const image=c.image==="-"?null:carrier(bytes(c.image)),files=new Map([[LIB,mtl.view]]);
 if(image)files.set(IMG,image.view);
 try{
  const m=e.models.loadObj(src.view,files,{name});assert.ok(m instanceof Model);return m;
 }finally{src.end();mtl.end();image?.end();files.clear();}
}
function frame(e) {
 const p=Buffer.from(e.renderCpu());assert.equal(p.length,W*H*4);
 assert.ok(p.some((v,i)=>i%4===3&&v>0));return p;
}
function state(e) {
 const frame=Buffer.from(e.renderCpu());const telemetry=e.telemetry();delete telemetry.frame_count;
 return {ids:e.scene.ids(),lights:e.lights.ids(),telemetry,scene:e.exportSceneJson(),
  frame,glb:Buffer.from(e.exportGlb({camera:false}))};
}
function material(e,m,initial=true) {
 const node=m.find("MaskQuad");assert.ok(Number.isInteger(node));
 const mats=e.scene.getMaterials(node),geos=e.scene.getGeometries(node);
 assert.equal(mats.length,1);assert.equal(geos.length,1);
 if(initial)assert.equal(m.material("Ink"),mats[0]);
 const mesh=e.geometries.readMesh(geos[0]);
 assert.equal(mesh.topology,"triangles");assert.deepEqual([...mesh.indices],[0,1,2,0,2,3]);
 return e.materials.get(mats[0]);
}
function read(e,id) {
 const t=e.textures.readPixels(id,16),data=Buffer.from(t.data);
 assert.deepEqual([t.width,t.height,t.wrapU,t.wrapV,t.filter,t.linearLevelZero],[2,2,"repeat","repeat","linear",false]);
 t.data.fill(0);assert.deepEqual(Buffer.from(e.textures.readPixels(id,16).data),data);
 return {data,space:t.colorSpace};
}
function kind(e,m) {
 const ids=[m.texture,m.emissiveTexture,m.normalTexture].filter(Number.isInteger);
 assert.ok(ids.length<=1);assert.ok(!Number.isInteger(m.metallicRoughnessTexture)&&!Number.isInteger(m.occlusionTexture));
 if(Number.isInteger(m.texture)){
  const a=read(e,m.texture).data;
  if(a.equals(Buffer.from(MASK)))return "mask";
  assert.deepEqual(a,Buffer.from(SOURCE));return "base";
 }
 return Number.isInteger(m.emissiveTexture)?"emissive":Number.isInteger(m.normalTexture)?"normal":"none";
}
function uv(c){return {scale:c.uv.slice(0,2),offset:c.uv.slice(2),rotation:0};}
function check(e,m,c,observed,initial=true) {
 const x=material(e,m,initial);assert.equal(kind(e,x),observed);
 assert.deepEqual(x.baseColor,[1,1,1,c.opacity]);assert.deepEqual(x.emissive,[.25,.125,.0625]);
 assert.equal(x.metallic,0);assert.equal(x.roughness,1);assert.equal(x.blend,observed==="mask"||c.opacity<1);
 assert.equal(x.alphaCutoff,null);
 if(observed==="none")return;
 const [id,actualUv]=observed==="base"||observed==="mask"?[x.texture,x.baseColorUv]:
  observed==="emissive"?[x.emissiveTexture,x.emissiveUv]:[x.normalTexture,x.normalUv];
 const t=read(e,id);assert.equal(t.space,observed==="normal"?"linear":"srgb");
 assert.deepEqual(actualUv,uv(c));assert.deepEqual(t.data,Buffer.from(observed==="mask"?MASK:SOURCE));
}
function plain(c) {
 const mtl=hex(enc("newmtl Ink\nKd 1 1 1\nKe .25 .125 .0625\nPm 0\nPr 1\nd "+c.opacity+"\n"));
 return {...c,mtl,image:"-"};
}
function refModel(e,c,observed) {
 const m=load(e,plain(c));
 if(observed!=="none"){
  const p=(observed==="mask"?MASK:SOURCE).slice(),t=e.textures.create({width:2,height:2,data:p},
    {colorSpace:observed==="normal"?"linear":"srgb",wrapU:"repeat",wrapV:"repeat",filter:"linear"});
  p.fill(0);
  const options=observed==="base"||observed==="mask"?{texture:t,baseColorUv:uv(c),blend:observed==="mask"||c.opacity<1}:
   observed==="emissive"?{emissiveTexture:t,emissiveUv:uv(c)}:{normalTexture:t,normalUv:uv(c)};
  e.materials.update(m.material("Ink"),options);
 }
 return m;
}
function classify(c,x){assert.ok(x===c.want||c.group==="target"&&x===c.old);return x!==c.want;}
function positive(e,m,r,c,before) {
 const observed=kind(e,material(e,m));const old=classify(c,observed);
 if(before!==undefined)assert.notDeepEqual(state(e),before);
 check(e,m,c,observed);const ref=refModel(r,c,observed);check(r,ref,c,observed);
 const p=frame(e),rp=frame(r);assert.deepEqual(p,rp);
 if(observed==="mask")assert.ok(p.some((v,i)=>i%4===3&&v>0&&v<255));
 const glb=Buffer.from(e.exportGlb({camera:false}));assert.equal(glb.toString("ascii",0,4),"glTF");
 const re=engine();
 try{const model=re.models.loadGlb(glb,{name:"roundtrip",lights:false});check(re,model,c,observed,false);assert.deepEqual(frame(re),p);}
 finally{re.dispose();}
 mark({case:c.name,group:c.group,observed,owned:true,frame:hex(p),reference:hex(rp),glb:hex(glb)});
 return old;
}
function one(c) {
 const e=engine(),r=engine();
 try{
  const wantError=Object.hasOwn(expectedError,c.want);
  let before;
  if(wantError){load(e,PLAIN,"seed",true);load(r,PLAIN,"seed",true);before=state(e);assert.deepEqual(state(r),before);}
  let m,error;
  try{m=load(e,c);}catch(ex){error=ex;}
  if(error!==undefined){
   assert.ok(wantError);assert.equal(m,undefined);assert.equal(String(error.message??error),expectedError[c.want]);
   assert.deepEqual(state(e),before);
   const a=load(e,PLAIN,"recovery"),b=load(r,PLAIN,"recovery");
   assert.deepEqual([a.root,a.find("MaskQuad"),a.material("Ink")],[b.root,b.find("MaskQuad"),b.material("Ink")]);
   assert.deepEqual(state(e),state(r));
   mark({case:c.name,group:c.group,observed:c.want,typed:true,atomic:true,recovered:true});return false;
  }
  return positive(e,m,r,c,before);
 }finally{e.dispose();r.dispose();}
}
test("R114 standalone opacity base entry remains model-free",()=>{
 const e=engine(Base);try{assert.equal(e.models,undefined);const p=MASK.slice();
 const id=e.textures.create({width:2,height:2,data:p});p.fill(0);
 assert.equal(hex(e.textures.readPixels(id,16).data),hex(MASK));
 mark({case:"base-entry",group:"healthy",observed:"base-entry",owned:true,rgba:hex(MASK)});
 }finally{e.dispose();}
});
test("R114 standalone opacity retained map controls",()=>{
 const cases=rows.filter(c=>c.group==="healthy");assert.equal(cases.length,6);
 for(const c of cases)assert.equal(one(c),false);
});
test("R114 standalone opacity prior denials",()=>{
 const cases=rows.filter(c=>c.group==="deny");assert.equal(cases.length,3);
 for(const c of cases)assert.equal(one(c),false);
 const e=engine(),r=engine();try{
  load(e,PLAIN,"seed",true);load(r,PLAIN,"seed",true);const before=state(e);
  const files=new Map(Array.from({length:257},(_,i)=>["unused-"+i,new Uint8Array(0)]));
  assert.throws(()=>e.models.loadObj(enc(OBJ),files),{name:"RangeError",message:"OBJ sidecar count limit exceeded"});
  assert.deepEqual(state(e),before);
  const a=load(e,PLAIN,"recovery"),b=load(r,PLAIN,"recovery");assert.equal(a.root,b.root);assert.deepEqual(state(e),state(r));
  mark({case:"sidecar-count",group:"deny",observed:"count",typed:true,atomic:true,recovered:true});
 }finally{e.dispose();r.dispose();}
});
test("R114 standalone opacity required",()=>{
 const cases=rows.filter(c=>c.group==="target");assert.equal(cases.length,8);
 let count=0;for(const c of cases)count+=Number(one(c));
 assert.equal(count,0,"R114_MAPD_REQUIRED");
});
