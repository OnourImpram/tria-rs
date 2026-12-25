// R49 public structural MaterialOptions: genuine WASM and independent literal references.
// Both routes render through CPU; no native GPU claim. Test-only before the repair.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAssets, TriaEngine as Assets } from "../src/gpu.ts";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAssets(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const W=97,H=65,EYE=4,FOV=.9;
const BLACK=[0,0,0,255],RED=[255,0,0,255],BLUE=[0,0,255,255];
const hash=b=>createHash("sha256").update(b).digest("hex");
const pixel=(b,x,y)=>[...b.subarray((y*W+x)*4,(y*W+x+1)*4)];
const sample=x=>[Math.floor(W/2+x/(EYE*Math.tan(FOV/2))*H/2),Math.floor(H/2)];
const marker=(label,kind,row)=>console.log("R49_MATERIAL "+JSON.stringify({entry:label,kind,...row}));
const error=fn=>{try{fn();return null;}catch(e){return String(e?.message??e);}};
function make(t,Engine,options){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  const tex=e.textures.create({width:1,height:1,data:Uint8Array.of(...RED)},{filter:"nearest"});
  const g=e.geometries.create({positions:[-.6,-.5,0,.6,-.5,0,0,.6,0],indices:[0,1,2],uvs:[0,0,1,0,.5,1]});
  const mat=e.materials.create(options(tex));
  const nodes=[-.85,.85].map((x,i)=>e.scene.addMesh("Triangle"+i,g,mat,{position:[x,0,0]}));
  return {e,tex,g,mat,nodes};
}
const redOptions=tex=>({baseColor:[1,1,1,1],unlit:true,texture:tex,roughness:.375});
function shot(f,expected){
  const bytes=Buffer.from(f.e.renderCpu());
  assert.equal(bytes.length,W*H*4);assert.deepEqual(pixel(bytes,0,0),BLACK);
  assert.equal(f.e.pickPixel(0,0),null);
  const probes=[-.85,.85].map((x,i)=>{
    const xy=sample(x),hit=f.e.pickPixel(...xy);
    assert.equal(hit?.nodeId,f.nodes[i]);
    assert.deepEqual(f.e.scene.getMaterials(f.nodes[i]),[f.mat]);
    assert.deepEqual(f.e.scene.getGeometries(f.nodes[i]),[f.g]);
    return pixel(bytes,...xy);
  });
  if(expected)assert.deepEqual(probes,[expected,expected]);
  return {image:hash(bytes),probes,values:JSON.parse(JSON.stringify(f.e.materials.get(f.mat)))};
}
function noChange(f,before,scene){
  assert.deepEqual(shot(f),before);
  assert.equal(f.e.exportSceneJson(),scene);
}
function same(a,b){return JSON.stringify(a)===JSON.stringify(b);}
function actualOptions(fields,hidden=[]){
  const reads=Object.fromEntries(Object.keys(fields).map(k=>[k,0]));
  const proto={};
  for(const [key,value] of Object.entries(fields)){
    const owner=hidden.includes(key)?null:proto;
    if(owner)Object.defineProperty(owner,key,{get(){reads[key]++;return value;},enumerable:false});
  }
  const options=Object.create(proto);
  for(const key of hidden)Object.defineProperty(options,key,{get(){reads[key]++;return fields[key];},enumerable:false});
  assert.deepEqual(Object.keys(options),[]);
  return {options,reads};
}
const once=fields=>Object.fromEntries(Object.keys(fields).map(k=>[k,1]));
function rejectTexture(f){return error(()=>f.e.textures.remove(f.tex));}

for(const [label,Engine] of [["CPU",Base],["GPU-capable CPU",Assets]]){
  test(label+": R49 ordinary literal shared material, unknown key and null/undefined controls",t=>{
    const f=make(t,Engine,redOptions);
    const before=shot(f,RED),scene=f.e.exportSceneJson();
    assert.equal(before.values.texture,f.tex);assert.equal(before.values.roughness,.375);
    const inUse=rejectTexture(f);assert.match(inUse,/in use|show|used|referenc/i);
    const unknown=error(()=>f.e.materials.update(f.mat,{metalness:.5}));
    assert.match(unknown,/unknown material option `metalness`, did you mean `metallic`/);
    const invalid=error(()=>f.e.materials.update(f.mat,{baseColor:[0,0,1,1],roughness:-.25}));
    assert.match(invalid,/roughness/i);noChange(f,before,scene);
    assert.equal(f.e.materials.update(f.mat,{baseColor:[0,0,1,1],roughness:undefined,texture:null}),f.e.materials);
    const after=shot(f,BLUE);
    assert.equal(after.values.roughness,.375);assert.equal(after.values.texture,null);
    assert.notEqual(before.image,after.image);
    assert.equal(rejectTexture(f),null);assert.throws(()=>f.e.textures.size(f.tex),/textureId/);
    assert.deepEqual(shot(f,BLUE),after);
    marker(label,"literal",{before:before.image,after:after.image,unknown,invalid,inUse});
  });

  test(label+": R49 structural create consumes declared public getters and texture identity",t=>{
    const ref=make(t,Engine,redOptions),old=make(t,Engine,()=>({}));
    const desired=shot(ref,RED),dropped=shot(old);
    assert.notEqual(desired.image,dropped.image);
    let structural,fields;
    const f=make(t,Engine,tex=>{
      fields={baseColor:[1,1,1,1],unlit:true,texture:tex,roughness:.375};
      structural=actualOptions(fields,["roughness"]);
      return structural.options;
    });
    const actual=shot(f);
    assert.equal(f.mat,ref.mat);assert.equal(f.tex,ref.tex);
    const retention=rejectTexture(f);
    if(retention!==null)assert.match(retention,/in use|show|used|referenc/i);
    const row={desired:same(actual,desired),old:same(actual,dropped),reads:structural.reads,retained:retention!==null,image:actual.image,desiredImage:desired.image,oldImage:dropped.image};
    marker(label,"create",row);
    assert.deepEqual({desired:row.desired,old:row.old,reads:row.reads,retained:row.retained},
      {desired:true,old:false,reads:once(fields),retained:true},"R49 structural create must match literal fields and retain texture");
  });

  test(label+": R49 structural shared update distinguishes explicit null from undefined",t=>{
    const f=make(t,Engine,redOptions),ref=make(t,Engine,redOptions);
    const before=shot(f,RED);
    assert.equal(ref.e.materials.update(ref.mat,{baseColor:[0,0,1,1],texture:null,roughness:undefined}),ref.e.materials);
    const desired=shot(ref,BLUE);
    assert.notEqual(desired.image,before.image);assert.equal(desired.values.roughness,.375);
    const fields={baseColor:[0,0,1,1],texture:null,roughness:undefined};
    const structural=actualOptions(fields,["roughness"]);
    assert.equal(f.e.materials.update(f.mat,structural.options),f.e.materials);
    const actual=shot(f);
    const retention=rejectTexture(f);
    if(retention!==null)assert.match(retention,/in use|show|used|referenc/i);
    if(retention===null)assert.throws(()=>f.e.textures.size(f.tex),/textureId/);
    const row={desired:same(actual,desired),old:same(actual,before),reads:structural.reads,released:retention===null,image:actual.image,desiredImage:desired.image,oldImage:before.image};
    marker(label,"update",row);
    assert.deepEqual({desired:row.desired,old:row.old,reads:row.reads,released:row.released},
      {desired:true,old:false,reads:once(fields),released:true},"R49 structural update must change both users, detach null texture and retain undefined roughness");
    assert.deepEqual(shot(f,BLUE),desired);
  });

  test(label+": R49 implicit physical creation keeps structural layered fields exactly once",t=>{
    const fields={baseColor:[1,0,0,1],metallic:.25,roughness:.375,clearcoat:.5,iridescence:.25,shadingModel:undefined};
    const ref=make(t,Engine,()=>({...fields})),old=make(t,Engine,()=>({shadingModel:"physical"}));
    const desired=shot(ref),dropped=shot(old);
    assert.equal(desired.values.shadingModel,"physical");assert.equal(desired.values.clearcoat,.5);assert.equal(desired.values.iridescence,.25);
    assert.notEqual(desired.image,dropped.image);
    const structural=actualOptions(fields,["roughness"]);
    const f=make(t,Engine,()=>structural.options);
    const actual=shot(f);
    const row={desired:same(actual,desired),old:same(actual,dropped),reads:structural.reads,model:actual.values.shadingModel,clearcoat:actual.values.clearcoat,iridescence:actual.values.iridescence,image:actual.image,desiredImage:desired.image,oldImage:dropped.image};
    marker(label,"layered",row);
    assert.deepEqual({desired:row.desired,old:row.old,reads:row.reads,model:row.model,clearcoat:row.clearcoat,iridescence:row.iridescence},
      {desired:true,old:false,reads:once(fields),model:"physical",clearcoat:.5,iridescence:.25},"R49 implicit physical selection must not discard structural material fields");
  });

  test(label+": R49 structural invalid create/update reject atomically without extra material ID",t=>{
    const f=make(t,Engine,redOptions);
    const before=shot(f,RED),scene=f.e.exportSceneJson();
    const fields={baseColor:[0,0,1,1],roughness:-.25};
    const expectedCreate=error(()=>f.e.materials.create(fields));
    const expectedUpdate=error(()=>f.e.materials.update(f.mat,fields));
    assert.match(expectedCreate,/roughness/i);assert.equal(expectedUpdate,expectedCreate);
    noChange(f,before,scene);
    const create=actualOptions(fields,["roughness"]);
    const update=actualOptions(fields,["roughness"]);
    const createError=error(()=>f.e.materials.create(create.options));
    const updateError=error(()=>f.e.materials.update(f.mat,update.options));
    assert.deepEqual(shot(f),before);
    const sceneExact=f.e.exportSceneJson()===scene;
    const next=f.e.materials.create({unlit:true});
    const row={createRejected:createError===expectedCreate,updateRejected:updateError===expectedUpdate,createError,updateError,expectedError:expectedCreate,createReads:create.reads,updateReads:update.reads,sceneExact,nextDelta:next-f.mat,image:before.image};
    marker(label,"invalid",row);
    assert.deepEqual({createRejected:row.createRejected,updateRejected:row.updateRejected,createReads:row.createReads,updateReads:row.updateReads,sceneExact:row.sceneExact,nextDelta:row.nextDelta},
      {createRejected:true,updateRejected:true,createReads:once(fields),updateReads:once(fields),sceneExact:true,nextDelta:1},"R49 known structural invalid fields must reject without editing or allocating");
  });
}
