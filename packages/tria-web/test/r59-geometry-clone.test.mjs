// R59 test-first: distinct editable static geometry IDs, actual native CPU routes.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { deflateSync } from "node:zlib";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const W=100,H=80,EYE=4,FOV=.9;
const METHOD="clone",RAW="clone_geometry";
const P=[-.32,-.27,0,.32,-.27,0,.32,.27,0,-.32,.27,0],I=[0,1,2,0,2,3];
const N=Array(4).fill([0,0,1]).flat(),U=Array(4).fill([.75,.5]).flat();
const U1=Array(4).fill([.25,.5]).flat(),T=Array(4).fill([1,0,0,1]).flat();
const MAGENTA=[1,0,1,1],GREEN=[0,1,0,1],WHITE=[1,1,1,1];
const BLUE_P=[0,0,255,255],GREEN_P=[0,255,0,255],CYAN_P=[0,255,255,255],RED_P=[255,0,0,255],BLACK=[0,0,0,255];
const TEXTURE=Uint8Array.from([...RED_P,...CYAN_P]);
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R59_GEOMETRY_CLONE "+JSON.stringify(row));
const colors=c=>Array(4).fill(c).flat();
function geometry(e,color=MAGENTA){
  return e.geometries.create({positions:P,indices:I,normals:N,uvs:U,uvs1:U1,colors:colors(color),tangents:T});
}
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function paint(e){
  const texture=e.textures.create({width:2,height:1,data:TEXTURE},{filter:"nearest",wrapU:"clamp",wrapV:"clamp"});
  return {texture,mat:e.materials.create({texture,unlit:true})};
}
const xy=(x,y=0)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
function draw(e,probes){
  const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,W*H*4);
  for(const [x,node,color,uv] of probes){
    const [px,py]=xy(x),at=4*(py*W+px);
    assert.deepEqual([...rgba.subarray(at,at+4)],color);
    const hit=e.pickPixel(px,py);
    if(node===null)assert.equal(hit,null);
    else{
      assert.equal(hit?.nodeId,node);assert.equal(hit?.primitive.kind,"triangle");
      if(uv!==undefined)assert.ok(Math.abs(hit.uv[0]-uv)<1e-6&&Math.abs(hit.uv[1]-.5)<1e-6,JSON.stringify(hit.uv));
    }
  }
  assert.deepEqual([...rgba.subarray(0,4)],BLACK);assert.equal(e.pickPixel(0,0),null);
  return rgba;
}
function pair(t,Engine,left=MAGENTA,right=MAGENTA,shared=false){
  const e=owner(t,Engine),mat=paint(e),a=geometry(e,left),b=shared?a:geometry(e,right);
  const l=e.scene.addMesh("left",a,mat.mat,{position:[-.75,0,0]});
  const r=e.scene.addMesh("right",b,mat.mat,{position:[.75,0,0]});
  return {e,mat,a,b,l,r};
}
function pairReference(t,Engine,lc,rc,lp,rp){
  const f=pair(t,Engine,lc,rc);return draw(f.e,[[-.75,f.l,lp,.75],[.75,f.r,rp,.75]]);
}
function state(e,ids){
  return {scene:e.exportSceneJson(),telemetry:e.telemetry(),nodes:e.scene.ids(),
    meshes:ids.map(id=>{const m=e.geometries.readMesh(id);return [id,e.geometries.info(id),[...m.positions],[...m.indices],m.topology];})};
}
function absent(entry,kind,e,Raw,id,prior,ids=[id]){
  const g=e.geometries;
  if(typeof g[METHOD]==="undefined"){
    assert.equal(typeof Raw.prototype[RAW],"undefined");
    const before=state(e,ids);
    assert.throws(()=>g[METHOD](id),/is not a function/);
    assert.deepEqual(state(e,ids),before);
    mark({entry,case:kind+"-absent",prior,publicType:typeof g[METHOD],rawType:typeof Raw.prototype[RAW],unchanged:true});
    assert.equal(typeof g[METHOD],"function","R59_CLONE_REQUIRED: missing additive static geometry clone");
  }
  assert.equal(typeof g[METHOD],"function");assert.equal(typeof Raw.prototype[RAW],"function");
}
function bytesOf(e,id){const m=e.geometries.readMesh(id);return {p:[...m.positions],i:[...m.indices],topology:m.topology};}
function sameMesh(e,a,b){assert.deepEqual(bytesOf(e,a),bytesOf(e,b));assert.deepEqual(e.geometries.info(a),e.geometries.info(b));}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R59 existing shared edit and independently distinct partial readback control",t=>{
    const f=pair(t,Engine,MAGENTA,MAGENTA,true);
    assert.equal(f.a,f.b);assert.deepEqual(f.e.scene.getGeometries(f.l),[f.a]);assert.deepEqual(f.e.scene.getGeometries(f.r),[f.a]);
    const original=draw(f.e,[[-.75,f.l,BLUE_P,.75],[.75,f.r,BLUE_P,.75]]);
    assert.deepEqual(original,pairReference(t,Engine,MAGENTA,MAGENTA,BLUE_P,BLUE_P));
    const snapshot=f.e.geometries.readMesh(f.a),partial=f.e.geometries.create(snapshot);
    sameMesh(f.e,f.a,partial);
    f.e.scene.setMesh(f.r,partial,f.mat.mat);
    const lossy=draw(f.e,[[-.75,f.l,BLUE_P,.75],[.75,f.r,RED_P]]);
    assert.notDeepEqual(lossy,original);
    f.e.scene.setMesh(f.r,f.a,f.mat.mat);f.e.geometries.remove(partial);
    assert.deepEqual(draw(f.e,[[-.75,f.l,BLUE_P,.75],[.75,f.r,BLUE_P,.75]]),original);
    f.e.geometries.update(f.a,{colors:colors(GREEN)});
    const changed=draw(f.e,[[-.75,f.l,GREEN_P,.75],[.75,f.r,GREEN_P,.75]]);
    assert.deepEqual(changed,pairReference(t,Engine,GREEN,GREEN,GREEN_P,GREEN_P));
    assert.notDeepEqual(changed,original);
    mark({entry,case:"legacy-control",original:hash(original),lossy:hash(lossy),sharedEdit:hash(changed),sharedBefore:true,partialReadbackLosesStreams:true});
  });
  test(entry+": R59 clone preserves full visible streams and independent edit/removal identity",t=>{
    const f=pair(t,Engine,MAGENTA,MAGENTA,true),{e}=f,g=e.geometries;
    const original=draw(e,[[-.75,f.l,BLUE_P,.75],[.75,f.r,BLUE_P,.75]]);
    assert.deepEqual(original,pairReference(t,Engine,MAGENTA,MAGENTA,BLUE_P,BLUE_P));
    const prior=hash(original);
    absent(entry,"editable",e,Raw,f.a,prior);
    const beforeNodes=e.scene.ids(),clone=g[METHOD](f.a);assert.ok(Number.isInteger(clone));assert.notEqual(clone,f.a);
    assert.deepEqual(e.scene.ids(),beforeNodes);sameMesh(e,f.a,clone);
    e.scene.setMesh(f.r,clone,f.mat.mat);assert.deepEqual(e.scene.getGeometries(f.l),[f.a]);assert.deepEqual(e.scene.getGeometries(f.r),[clone]);
    assert.deepEqual(draw(e,[[-.75,f.l,BLUE_P,.75],[.75,f.r,BLUE_P,.75]]),original);
    g.update(clone,{colors:colors(GREEN)});
    const cloneEdit=draw(e,[[-.75,f.l,BLUE_P,.75],[.75,f.r,GREEN_P,.75]]);
    assert.deepEqual(cloneEdit,pairReference(t,Engine,MAGENTA,GREEN,BLUE_P,GREEN_P));
    g.update(f.a,{colors:colors(WHITE)});
    const sourceEdit=draw(e,[[-.75,f.l,CYAN_P,.75],[.75,f.r,GREEN_P,.75]]);
    assert.deepEqual(sourceEdit,pairReference(t,Engine,WHITE,GREEN,CYAN_P,GREEN_P));
    assert.notDeepEqual(cloneEdit,original);assert.notDeepEqual(sourceEdit,cloneEdit);
    assert.throws(()=>g.remove(f.a),/still used/);assert.throws(()=>g.remove(clone),/still used/);
    const saved=bytesOf(e,clone);
    assert.equal(e.scene.remove(f.l),1);g.remove(f.a);assert.throws(()=>g.info(f.a),/geometryId/);
    const retired=draw(e,[[-.75,null,BLACK],[.75,f.r,GREEN_P,.75]]);
    const ref=owner(t,Engine),rp=paint(ref),rg=geometry(ref,GREEN);
    const rr=ref.scene.addMesh("right",rg,rp.mat,{position:[.75,0,0]});
    assert.deepEqual(retired,draw(ref,[[-.75,null,BLACK],[.75,rr,GREEN_P,.75]]));
    assert.deepEqual(bytesOf(e,clone),saved);
    assert.equal(e.scene.remove(f.r),1);g.remove(clone);assert.throws(()=>g.info(clone),/geometryId/);
    e.materials.remove(f.mat.mat);e.textures.remove(f.mat.texture);
    assert.equal(e.scene.ids().length,0);
    mark({entry,case:"editable",prior,cloneEdited:hash(cloneEdit),sourceEdited:hash(sourceEdit),retiredSource:hash(retired),independentIds:true,sourceRemovedCloneAlive:true,bothReferenceProtected:true,wholeReferenceExact:true});
  });
  test(entry+": R59 raw and public clone IDs, cache, topologies and owner guards",t=>{
    const e=owner(t,Engine),g=e.geometries,box=g.primitive("box"),b0=bytesOf(e,box);
    assert.ok(b0.p.length>0&&b0.i.length>0);assert.deepEqual(g.info(box).bounds.size,[1,1,1]);
    const line=g.create({positions:[0,0,0,1,0,0],topology:"lines"});
    const points=g.create({positions:[0,0,0,1,0,0],indices:[1,0],topology:"points"});
    const empty=g.edges(box,Math.PI);assert.deepEqual(bytesOf(e,empty),{p:[],i:[],topology:"lines"});
    const raw=new Raw(8,8);t.after(()=>raw.free());
    const rawId=raw.create_geometry(Float32Array.from(P),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(U),Float32Array.from(U1),Float32Array.from(colors(MAGENTA)),Float32Array.from(T),undefined);
    const rawOld=raw.geometry_mesh_snapshot(rawId,256);assert.ok(rawOld.byteLength>12);
    absent(entry,"raw",e,Raw,box,hash(rawOld),[box,line,points,empty]);
    const copy=g[METHOD](box);sameMesh(e,box,copy);
    g.update(copy,{positions:g.readMesh(copy).positions.map((x,i)=>i%3===0?x*2:x)});
    assert.deepEqual(bytesOf(e,box),b0);assert.equal(g.primitive("box"),box);
    assert.deepEqual(g.info(copy).bounds.size,[2,1,1]);g.remove(copy);assert.equal(g.primitive("box"),box);
    const kinds=[];
    for(const id of [line,points,empty]){
      const next=g[METHOD](id);assert.notEqual(next,id);sameMesh(e,id,next);kinds.push(bytesOf(e,next).topology);
      g.remove(id);assert.throws(()=>g.info(id),/geometryId/);g.remove(next);
    }
    const rawCopy=raw[RAW](rawId);assert.notEqual(rawCopy,rawId);assert.deepEqual(raw.geometry_mesh_snapshot(rawCopy,256),rawOld);
    raw.remove_geometry(rawId);assert.throws(()=>raw[RAW](rawId),/geometryId/);assert.deepEqual(raw.geometry_mesh_snapshot(rawCopy,256),rawOld);
    raw.remove_geometry(rawCopy);
    let deniedCalls=0;const original=Raw.prototype[RAW];
    Raw.prototype[RAW]=function(...args){deniedCalls++;return original.apply(this,args);};
    try{
      const invalid=[-1,.5,0x1_0000_0000,NaN,Infinity,"0",null,undefined,true,0n];
      const before=state(e,[box]);
      for(const id of invalid){assert.throws(()=>g[METHOD](id),/geometryId/i);assert.deepEqual(state(e,[box]),before);}
      assert.equal(deniedCalls,0);
      assert.throws(()=>g[METHOD](copy),/geometryId/);assert.equal(deniedCalls,1);assert.deepEqual(state(e,[box]),before);
      const healthy=g[METHOD](box);assert.equal(deniedCalls,2);g.remove(healthy);
      const disposed=owner(t,Engine),dead=disposed.geometries;disposed.dispose();
      assert.throws(()=>dead[METHOD](0),/disposed/i);assert.equal(deniedCalls,2);
      mark({entry,case:"raw",prior:hash(rawOld),topologies:kinds,invalidLists:invalid.length,invalidJsRawCalls:0,staleNativeCalls:1,healthyRawCalls:1,rawCloneAfterSourceRemoval:true,cachedPrimitiveUnchanged:true});
    }finally{Raw.prototype[RAW]=original;}
  });
}
// Artificial, repository-owned GLTF only. TEXCOORD_1 selected by material, UV0 retained.
function crc32(bytes){
  let crc=0xffffffff;
  for(const value of bytes){crc^=value;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}
  return (crc^0xffffffff)>>>0;
}
function chunk(name,body){
  const size=Buffer.alloc(4),type=Buffer.from(name),crc=Buffer.alloc(4);
  size.writeUInt32BE(body.length);crc.writeUInt32BE(crc32(Buffer.concat([type,body])));
  return Buffer.concat([size,type,body,crc]);
}
function png(){
  const hdr=Buffer.alloc(13);hdr.writeUInt32BE(2,0);hdr.writeUInt32BE(1,4);hdr[8]=8;
  hdr[9]=6;
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",hdr),
    chunk("IDAT",deflateSync(Buffer.from([0,...TEXTURE]))),chunk("IEND",Buffer.alloc(0))]);
}
function modelText(morph=false){
  const parts=[],views=[],accessors=[];let offset=0;
  function add(values,type,width,componentType=5126,bounded=false){
    const size=componentType===5126?4:2,data=Buffer.alloc(values.length*size);
    values.forEach((v,i)=>componentType===5126?data.writeFloatLE(v,4*i):data.writeUInt16LE(v,2*i));
    views.push({buffer:0,byteOffset:offset,byteLength:data.length});parts.push(data);offset+=data.length;
    const a={bufferView:views.length-1,componentType,count:values.length/width,type};
    if(bounded){
      a.min=Array.from({length:width},(_,i)=>Math.min(...values.filter((_,j)=>j%width===i)));
      a.max=Array.from({length:width},(_,i)=>Math.max(...values.filter((_,j)=>j%width===i)));
    }
    accessors.push(a);return accessors.length-1;
  }
  const position=add(P,"VEC3",3,5126,true),normal=add(N,"VEC3",3),uv0=add(U1,"VEC2",2),uv1=add(U,"VEC2",2);
  const color=add(colors(MAGENTA),"VEC4",4),tangent=add(T,"VEC4",4);
  const delta=morph?add(Array(4).fill([.1,0,0]).flat(),"VEC3",3,5126,true):null;
  const index=add(I,"SCALAR",1,5123),binary=Buffer.concat(parts);
  const doc={asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],buffers:[{byteLength:binary.length,
    uri:"data:application/octet-stream;base64,"+binary.toString("base64")}],bufferViews:views,accessors,
    images:[{uri:"data:image/png;base64,"+png().toString("base64")}],samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],
    textures:[{source:0,sampler:0}],materials:[{name:"Imported blue",pbrMetallicRoughness:{baseColorTexture:{index:0,texCoord:1}},
      extensions:{KHR_materials_unlit:{}}}],meshes:[{primitives:[{attributes:{POSITION:position,NORMAL:normal,TEXCOORD_0:uv0,TEXCOORD_1:uv1,COLOR_0:color,TANGENT:tangent},
      indices:index,material:0,...(morph?{targets:[{POSITION:delta}]}:{})}],...(morph?{weights:[0]}:{})}],
    nodes:[{name:"Panel",mesh:0,translation:[-.75,0,0]}],scenes:[{nodes:[0]}],scene:0};
  return JSON.stringify(doc);
}
async function imported(t,morph=false){
  const e=owner(t,Asset),m=await e.models.loadGltf(modelText(morph),()=>null,{lights:false});
  const node=m.find("Panel"),ids=e.scene.getGeometries(node),mats=e.scene.getMaterials(node);
  assert.equal(ids.length,1);assert.equal(mats.length,1);
  const prior=draw(e,[[-.75,node,BLUE_P,.75],[.75,null,BLACK]]);
  const ref=owner(t,Asset),rp=paint(ref),rg=geometry(ref);
  const r=ref.scene.addMesh("reference",rg,rp.mat,{position:[-.75,0,0]});
  assert.deepEqual(prior,draw(ref,[[-.75,r,BLUE_P,.75],[.75,null,BLACK]]));
  return {e,m,node,geometry:ids[0],material:mats[0],prior};
}
test("GPU-capable CPU: R59 cloned imported static resources outlive original model",async t=>{
  const f=await imported(t),{e}=f,g=e.geometries,prior=hash(f.prior);
  absent("GPU-capable CPU","imported-static",e,AssetRaw,f.geometry,prior);
  const clone=g[METHOD](f.geometry);sameMesh(e,f.geometry,clone);
  const texture=e.materials.get(f.material).texture;assert.ok(Number.isInteger(texture));
  const alias=e.scene.addMesh("separate clone",clone,f.material,{position:[.75,0,0]});
  assert.deepEqual(draw(e,[[-.75,f.node,BLUE_P,.75],[.75,alias,BLUE_P,.75]]),pairReference(t,Asset,MAGENTA,MAGENTA,BLUE_P,BLUE_P));
  f.m.remove();assert.throws(()=>g.info(f.geometry),/geometryId/);
  const remaining=draw(e,[[-.75,null,BLACK],[.75,alias,BLUE_P,.75]]);
  const ref=owner(t,Asset),rp=paint(ref),rg=geometry(ref);
  const r=ref.scene.addMesh("reference",rg,rp.mat,{position:[.75,0,0]});
  assert.deepEqual(remaining,draw(ref,[[-.75,null,BLACK],[.75,r,BLUE_P,.75]]));
  g.update(clone,{colors:colors(GREEN)});
  const edited=draw(e,[[-.75,null,BLACK],[.75,alias,GREEN_P,.75]]);
  ref.geometries.update(rg,{colors:colors(GREEN)});assert.deepEqual(edited,draw(ref,[[-.75,null,BLACK],[.75,r,GREEN_P,.75]]));
  e.scene.remove(alias);g.remove(clone);e.materials.remove(f.material);e.textures.remove(texture);
  mark({entry:"GPU-capable CPU",case:"imported-static",prior,afterModelRemoval:hash(remaining),edited:hash(edited),sourceRetired:true,materialRetainedWhileUsed:true,referenceExact:true});
});
test("GPU-capable CPU: R59 morph source rejection is atomic and original remains healthy",async t=>{
  const f=await imported(t,true),{e}=f,g=e.geometries,prior=hash(f.prior);
  absent("GPU-capable CPU","deformation",e,AssetRaw,f.geometry,prior);
  const before=state(e,[f.geometry]);assert.throws(()=>g[METHOD](f.geometry),/skin|morph|deform/i);assert.deepEqual(state(e,[f.geometry]),before);
  assert.deepEqual(draw(e,[[-.75,f.node,BLUE_P,.75],[.75,null,BLACK]]),f.prior);
  const next=geometry(e),copy=g[METHOD](next);assert.equal(copy,next+1);g.remove(copy);g.remove(next);
  mark({entry:"GPU-capable CPU",case:"deformation",prior,declined:true,unchanged:true,healthyClone:true});
});
