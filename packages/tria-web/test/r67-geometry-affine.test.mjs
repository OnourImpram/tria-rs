// R67 test-first affine static geometry bake. CPU renderer in both actual modules.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";
import { deflateSync } from "node:zlib";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const API="transformed",RAW="transformed_geometry",CAP=64*1024*1024, PAYLOAD=228;
const W=112,H=88,EYE=5,FOV=.9,CX=.75;
const SOURCE=[-.5,-.5,0,.5,-.5,0,-.5,.5,.5],BAKED=[2,-.25,-.25,0,-.25,-.25,2,.25,.75];
const I=[0,1,2],IB=[0,2,1],REFLECT=[-2,0,0,0,0,.5,0,0,0,0,2,0,1,0,-.25,1];
const TRANSLATE=[1,0,0,0,0,1,0,0,0,0,1,0,.5,.25,-.5,1];
const N=Array(3).fill([0,-1/Math.sqrt(5),2/Math.sqrt(5)]).flat();
const NB=Array(3).fill([0,-2/Math.sqrt(5),1/Math.sqrt(5)]).flat();
const T=Array(3).fill([1,0,0,1]).flat(),TB=Array(3).fill([-1,0,0,-1]).flat();
const UV=[.25,.75,.75,.25,.5,.5],UV1=[0,1,1,1,0,0];
const RED=[255,0,0,255],GREEN=[0,255,0,255],WHITE=[255,255,255,255],BLACK=[0,0,0,255],CYAN=[0,255,255,255];
const colors=c=>Array(3).fill(c.map(v=>v/255)).flat();
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R67_GEOMETRY_AFFINE "+JSON.stringify(row));
const f32=a=>[...Float32Array.from(a)];
function options(baked=false,color=RED){return {positions:baked?BAKED:SOURCE,indices:baked?IB:I,normals:baked?NB:N,uvs:UV,uvs1:UV1,colors:colors(color),tangents:baked?TB:T};}
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[CX,0,EYE],target:[CX,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});return e;
}
function frame(t,Engine,baked=false,color=RED){
  const e=owner(t,Engine),g=e.geometries,id=g.create(options(baked,color));
  const material=e.materials.create({unlit:true,doubleSided:false});
  const node=e.scene.addMesh("panel",id,material);return {e,g,id,material,node};
}
function capture(f,baked,color){
  const [x,y,z]=baked?[4/3,-1/12,1/12]:[-1/6,-1/6,1/6];
  const k=H/(2*(EYE-z)*Math.tan(FOV/2)),px=Math.floor(W/2+(x-CX)*k),py=Math.floor(H/2-y*k);
  const b=Buffer.from(f.e.renderCpu()),offset=4*(py*W+px);
  assert.equal(b.length,W*H*4);assert.deepEqual([...b.subarray(offset,offset+4)],color);
  const hit=f.e.pickPixel(px,py);assert.equal(hit?.nodeId,f.node);assert.equal(hit?.primitive.kind,"triangle");
  assert.deepEqual([...b.subarray(0,4)],BLACK);assert.equal(f.e.pickPixel(0,0),null);
  return {b,summary:{sha256:hash(b),probe:color,pixel:[px,py]}};
}
function read(e,id){const s=e.geometries.readMesh(id);return {positions:[...s.positions],indices:[...s.indices],topology:s.topology,info:e.geometries.info(id)};}
function state(f){return {scene:f.e.exportSceneJson(),nodes:f.e.scene.ids(),telemetry:f.e.telemetry(),mesh:read(f.e,f.id),parts:f.e.scene.getGeometries(f.node)};}
// Independent binary reader, not the importer or native transform implementation.
function primitive(e){
  const b=Buffer.from(e.exportGlb({camera:false}));assert.equal(b.readUInt32LE(0),0x46546c67);
  assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);
  const jl=b.readUInt32LE(12);assert.equal(b.readUInt32LE(16),0x4e4f534a);
  const j=JSON.parse(b.subarray(20,20+jl).toString("utf8"));const start=20+jl,bl=b.readUInt32LE(start);
  assert.equal(b.readUInt32LE(start+4),0x004e4942);assert.equal(start+8+bl,b.length);
  const bin=b.subarray(start+8),part=j.meshes[0].primitives[0];
  assert.equal(j.meshes.length,1);assert.equal(j.meshes[0].primitives.length,1);
  const decode=i=>{
    const a=j.accessors[i],v=j.bufferViews[a.bufferView];assert.equal(v.buffer,0);assert.ok(!a.sparse&&!a.normalized);
    const width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4}[a.type],bytes={5121:1,5123:2,5125:4,5126:4}[a.componentType];
    assert.ok(width&&bytes);const at=(a.byteOffset??0)+(v.byteOffset??0),stride=v.byteStride??width*bytes;
    assert.ok(at+(a.count-1)*stride+width*bytes<=bin.length);
    const values=[];
    for(let k=0;k<a.count;k++)for(let l=0;l<width;l++){
      const o=at+k*stride+l*bytes;
      values.push(a.componentType===5126?bin.readFloatLE(o):a.componentType===5125?bin.readUInt32LE(o):a.componentType===5123?bin.readUInt16LE(o):bin.readUInt8(o));
    }
    return {type:a.type,values};
  };
  const attributes=Object.fromEntries(Object.entries(part.attributes).sort().map(([n,i])=>[n,decode(i)]));
  const selector=j.materials[part.material]?.pbrMetallicRoughness?.baseColorTexture?.texCoord??0;
  return {mode:part.mode??4,indices:decode(part.indices),attributes,selector};
}
function approx(a,b){assert.equal(a.length,b.length);for(let i=0;i<a.length;i++)assert.ok(Math.abs(a[i]-b[i])<2e-6,JSON.stringify([i,a[i],b[i]]));}
function literal(p,baked,color=RED,uv0=UV,uv1=UV1,selector=0){
  assert.equal(p.mode,4);assert.equal(p.selector,selector);
  assert.deepEqual(p.indices,{type:"SCALAR",values:baked?IB:I});
  const want={POSITION:["VEC3",baked?BAKED:SOURCE],NORMAL:["VEC3",baked?NB:N],TANGENT:["VEC4",baked?TB:T],TEXCOORD_0:["VEC2",uv0],TEXCOORD_1:["VEC2",uv1],COLOR_0:["VEC4",colors(color)]};
  assert.deepEqual(Object.keys(p.attributes),Object.keys(want).sort());
  for(const [name,[type,values]] of Object.entries(want)){
    const actual=p.attributes[name];assert.equal(actual.type,type);
    if(name==="NORMAL")approx(actual.values,values);
    else assert.deepEqual(actual.values.map(v=>v===0?0:v),f32(values).map(v=>v===0?0:v));
  }
  return p;
}
function gold(t,Engine,f){
  const before=capture(f,false,RED),r=frame(t,Engine,true),after=capture(r,true,RED);
  const edited=frame(t,Engine,true,GREEN),green=capture(edited,true,GREEN);
  assert.notDeepEqual(before.b,after.b);assert.notDeepEqual(after.b,green.b);
  const source=literal(primitive(f.e),false),baked=literal(primitive(r.e),true);
  const expected=read(r.e,r.id);
  assert.deepEqual(expected.positions,BAKED);assert.deepEqual(expected.indices,IB);
  assert.deepEqual(expected.info.bounds.min,[0,-.25,-.25]);assert.deepEqual(expected.info.bounds.max,[2,.25,.75]);
  return {before,after,green,expected,source,baked,summary:{original:before.summary,baked:after.summary,edited:green.summary,
    originalPrimitiveSha256:hash(Buffer.from(JSON.stringify(source))),bakedPrimitiveSha256:hash(Buffer.from(JSON.stringify(baked)))}};
}
function absent(f,Raw,entry,kind,summary){
  const publicType=typeof f.g[API],rawType=typeof Raw.prototype[RAW];
  if(publicType==="undefined"){
    const before=state(f);assert.equal(rawType,"undefined");
    assert.throws(()=>f.g[API](f.id,REFLECT),{name:"TypeError",message:/is not a function/});
    assert.deepEqual(state(f),before);
    mark({entry,case:kind+"-absent",gold:summary,publicType,rawType,unchanged:true,errorClass:"TypeError"});
    assert.fail("R67_GEOMETRY_AFFINE_REQUIRED");
  }
  assert.equal(publicType,"function");assert.equal(rawType,"function");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R67 existing authored stored transform controls",t=>{
    const f=frame(t,Engine),p=gold(t,Engine,f),old=read(f.e,f.id);
    f.e.scene.setTransform(f.node,[.25,0,0]);assert.deepEqual(read(f.e,f.id),old);
    f.e.scene.setTransform(f.node,[0,0,0]);assert.deepEqual(capture(f,false,RED).b,p.before.b);
    const copy=f.g.clone(f.id),merged=f.g.mergeCompatible([f.id],3,3);
    assert.deepEqual(read(f.e,copy),old);assert.deepEqual(read(f.e,merged),old);
    f.g.remove(copy);f.g.remove(merged);
    const thin=f.g.create(f.g.readMesh(f.id));assert.deepEqual(read(f.e,thin),old);
    f.e.scene.setMesh(f.node,thin,f.material);const lossy=capture(f,false,WHITE);
    assert.notDeepEqual(lossy.b,p.before.b);
    f.e.scene.setMesh(f.node,f.id,f.material);f.g.remove(thin);
    assert.deepEqual(capture(f,false,RED).b,p.before.b);
    mark({entry,case:"control",gold:p.summary,lossy:lossy.summary,storedLocalUnchanged:true,cloneMergeHealthy:true,partialReadbackLosesColor:true});
  });
  test(entry+": R67 static affine resource full-stream and independent edit",t=>{
    const f=frame(t,Engine),p=gold(t,Engine,f);absent(f,Raw,entry,"independent",p.summary);
    const before=state(f),id=f.g[API](f.id,Float32Array.from(REFLECT),PAYLOAD);
    assert.notEqual(id,f.id);assert.deepEqual(state(f),before);assert.deepEqual(read(f.e,id),p.expected);
    f.e.scene.setMesh(f.node,id,f.material);
    assert.deepEqual(capture(f,true,RED).b,p.after.b);
    const actual=literal(primitive(f.e),true);
    // Normalizing a f32 normal twice can round by a few ULP; compare all other represented values exactly.
    approx(actual.attributes.NORMAL.values,p.baked.attributes.NORMAL.values);
    assert.deepEqual({...actual,attributes:{...actual.attributes,NORMAL:null}},{...p.baked,attributes:{...p.baked.attributes,NORMAL:null}});
    assert.throws(()=>f.g.remove(id),/node/);
    f.g.update(id,{colors:colors(GREEN)});assert.deepEqual(capture(f,true,GREEN).b,p.green.b);
    f.g.update(f.id,{colors:colors(WHITE)});assert.deepEqual(capture(f,true,GREEN).b,p.green.b);
    f.g.remove(f.id);assert.deepEqual(capture(f,true,GREEN).b,p.green.b);
    f.e.scene.remove(f.node);f.g.remove(id);assert.throws(()=>f.g.info(id),/geometryId/);
    mark({entry,case:"independent",gold:p.summary,distinctId:true,sourceBeforeBindingExact:true,reflectedWindingAndNormals:true,allGlbStreams:true,independentEditRemove:true,boundRemovalDenied:true});
  });
  test(entry+": R67 malformed affine boundaries raw packet and ownership",t=>{
    const f=frame(t,Engine),p=gold(t,Engine,f);absent(f,Raw,entry,"denials",p.summary);
    const e=f.e,g=f.g;
    const stale=g.clone(f.id);g.remove(stale);
    const before=state(f),original=Raw.prototype[RAW];let calls=0;
    Raw.prototype[RAW]=function(...args){calls++;return original.apply(this,args);};
    try{
      const sparse=[...REFLECT];delete sparse[0];
      const bad=(at,value)=>REFLECT.map((x,i)=>i===at?value:x);
      const malformed=[[f.id,REFLECT.slice(0,15)],[f.id,new Int32Array(16)],[f.id,null],[f.id,sparse],
        [f.id,bad(0,NaN)],[f.id,bad(0,Infinity)],[f.id,bad(0,1e40)],[f.id,bad(0,"-2")],
        [f.id,bad(3,Number.MIN_VALUE)],[f.id,bad(15,1+Number.EPSILON)],
        [f.id,REFLECT,-1],[f.id,REFLECT,.5],[f.id,REFLECT,NaN],[f.id,REFLECT,CAP+1],
        [-1,REFLECT]];
      for(const args of malformed){assert.throws(()=>g[API](...args));assert.deepEqual(state(f),before);}
      assert.equal(calls,0);
      const under=[...REFLECT];under[0]=-1e-20;under[5]=1e-20;under[10]=1e-20;
      const over=[...REFLECT];over[0]=-1e20;over[5]=1e20;over[10]=1e20;
      const nativeBad=[[f.id,bad(0,0),CAP],[f.id,under,CAP],[f.id,over,CAP],[f.id,REFLECT,PAYLOAD-1],[stale,REFLECT,CAP]];
      for(const args of nativeBad){assert.throws(()=>g[API](...args));assert.deepEqual(state(f),before);}
      assert.equal(calls,nativeBad.length);
      const reads=Array(16).fill(0),matrix=[...REFLECT];
      for(let i=0;i<16;i++)Object.defineProperty(matrix,i,{get(){reads[i]++;return REFLECT[i];}});
      matrix[Symbol.iterator]=()=>{throw Error("unsafe iterator");};
      const id=g[API](f.id,matrix,PAYLOAD);assert.equal(id,stale+1);
      assert.deepEqual(reads,Array(16).fill(1));assert.deepEqual(read(e,id),p.expected);g.remove(id);
      const realm=runInNewContext("new Float32Array(values)",{values:REFLECT});
      Object.defineProperty(realm,"length",{get(){throw Error("caller length must not execute");}});
      const cross=g[API](f.id,realm,PAYLOAD);assert.deepEqual(read(e,cross),p.expected);g.remove(cross);
      const raw=new Raw(8,8);t.after(()=>raw.free());
      const src=raw.create_geometry(Float32Array.from(SOURCE),Uint32Array.from(I),Float32Array.from(N),Float32Array.from(UV),Float32Array.from(UV1),Float32Array.from(colors(RED)),Float32Array.from(T),undefined);
      const originalPacket=Buffer.from(raw.geometry_mesh_snapshot(src,1024));
      for(const args of [[src,new Float32Array(15),CAP],[src,Float32Array.from(bad(3,.5)),CAP],[src,Float32Array.from(bad(0,NaN)),CAP],[src,Float32Array.from(REFLECT),PAYLOAD-1],[src,Float32Array.from(REFLECT),CAP+1]]){
        assert.throws(()=>raw[RAW](...args));assert.deepEqual(Buffer.from(raw.geometry_mesh_snapshot(src,1024)),originalPacket);
      }
      const fresh=raw[RAW](src,Float32Array.from(REFLECT),PAYLOAD),packet=Buffer.from(raw.geometry_mesh_snapshot(fresh,1024));
      assert.equal(fresh,src+1);assert.equal(packet.length,60);
      assert.deepEqual([packet.readUInt32LE(0),packet.readUInt32LE(4),packet.readUInt32LE(8)],[0,3,3]);
      assert.deepEqual(Array.from({length:9},(_,i)=>packet.readFloatLE(12+i*4)),BAKED);
      assert.deepEqual(Array.from({length:3},(_,i)=>packet.readUInt32LE(48+i*4)),IB);
      raw.remove_geometry(src);assert.throws(()=>raw[RAW](src,Float32Array.from(REFLECT),CAP),/geometryId/);
      assert.deepEqual(Buffer.from(raw.geometry_mesh_snapshot(fresh,1024)),packet);raw.remove_geometry(fresh);
      const d=owner(t,Engine),dead=d.geometries,deadId=dead.create(options()),reentrant=[...REFLECT];let later=0;
      Object.defineProperty(reentrant,0,{get(){d.dispose();return REFLECT[0];}});
      Object.defineProperty(reentrant,1,{get(){later++;return REFLECT[1];}});
      const beforeCalls=calls;
      assert.throws(()=>dead[API](deadId,reentrant));
      assert.throws(()=>dead[API](deadId,REFLECT));assert.equal(calls,beforeCalls);assert.equal(later,0);
      assert.deepEqual(capture(f,false,RED).b,p.before.b);
      mark({entry,case:"denials",gold:p.summary,invalidJs:15,invalidJsRawCalls:0,invalidNative:5,rawDirectDenials:6,
        readOnce:reads,uncheckedIterator:false,intrinsicCrossRealm:true,rawPacketExact:true,disposedRawCalls:0,laterGetterReads:0,noIdConsumption:true,unrelatedOwnerHealthy:true});
    }finally{Raw.prototype[RAW]=original;}
  });
}
// Self-authored glTF with distinct original UV0 and primary UV1. No external asset.
function crc32(bytes){let crc=0xffffffff;for(const value of bytes){crc^=value;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}return (crc^0xffffffff)>>>0;}
function chunk(name,body){const size=Buffer.alloc(4),type=Buffer.from(name),crc=Buffer.alloc(4);size.writeUInt32BE(body.length);crc.writeUInt32BE(crc32(Buffer.concat([type,body])));return Buffer.concat([size,type,body,crc]);}
function png(){const h=Buffer.alloc(13);h.writeUInt32BE(2,0);h.writeUInt32BE(1,4);h[8]=8;h[9]=6;
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",h),chunk("IDAT",deflateSync(Buffer.from([0,...RED,...CYAN]))),chunk("IEND",Buffer.alloc(0))]);}
const U0=Array(3).fill([.25,.5]).flat(),U1=Array(3).fill([.75,.5]).flat();
function modelText(baked){
  const chunks=[],views=[],accessors=[];let offset=0;
  function add(values,type,width,componentType=5126,bounds=false){
    const size=componentType===5126?4:2,data=Buffer.alloc(values.length*size);
    values.forEach((v,i)=>componentType===5126?data.writeFloatLE(v,4*i):data.writeUInt16LE(v,2*i));
    views.push({buffer:0,byteOffset:offset,byteLength:data.length});chunks.push(data);offset+=data.length;
    const a={bufferView:views.length-1,componentType,count:values.length/width,type};
    if(bounds){a.min=Array.from({length:width},(_,i)=>Math.min(...values.filter((_,j)=>j%width===i)));a.max=Array.from({length:width},(_,i)=>Math.max(...values.filter((_,j)=>j%width===i)));}
    accessors.push(a);return accessors.length-1;
  }
  const o=options(baked,WHITE);
  const attributes={POSITION:add(o.positions,"VEC3",3,5126,true),NORMAL:add(o.normals,"VEC3",3),TANGENT:add(o.tangents,"VEC4",4),TEXCOORD_0:add(U0,"VEC2",2),TEXCOORD_1:add(U1,"VEC2",2),COLOR_0:add(o.colors,"VEC4",4)};
  const indices=add(o.indices,"SCALAR",1,5123),binary=Buffer.concat(chunks);
  return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],buffers:[{byteLength:binary.length,uri:"data:application/octet-stream;base64,"+binary.toString("base64")}],bufferViews:views,accessors,
    images:[{uri:"data:image/png;base64,"+png().toString("base64")}],samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],textures:[{source:0,sampler:0}],
    materials:[{name:"panelMaterial",pbrMetallicRoughness:{baseColorTexture:{index:0,texCoord:1}},extensions:{KHR_materials_unlit:{}}}],
    meshes:[{primitives:[{attributes,indices,material:0}]}],nodes:[{name:"Panel",mesh:0}],scenes:[{nodes:[0]}],scene:0});
}
async function imported(t,baked){
  const e=owner(t,Asset),m=await e.models.loadGltf(modelText(baked),()=>null,{lights:false});
  const node=m.find("Panel"),ids=e.scene.getGeometries(node),mats=e.scene.getMaterials(node);
  assert.equal(ids.length,1);assert.equal(mats.length,1);
  return {e,g:e.geometries,id:ids[0],m,node,material:mats[0]};
}
async function importedGold(t,f){
  const r=await imported(t,true),a=capture(f,false,CYAN),b=capture(r,true,CYAN);
  assert.notDeepEqual(a.b,b.b);
  const s=literal(primitive(f.e),false,WHITE,U0,U1,1),q=literal(primitive(r.e),true,WHITE,U0,U1,1);
  return {original:a,baked:b,reference:r,summary:{original:a.summary,baked:b.summary,
    originalPrimitiveSha256:hash(Buffer.from(JSON.stringify(s))),bakedPrimitiveSha256:hash(Buffer.from(JSON.stringify(q)))}};
}
test("GPU-capable CPU: R67 existing imported UV selector and literal bake controls",async t=>{
  const f=await imported(t,false),p=await importedGold(t,f);const id=f.g.clone(f.id);
  f.e.scene.setMesh(f.node,id,f.material);assert.deepEqual(capture(f,false,CYAN).b,p.original.b);
  literal(primitive(f.e),false,WHITE,U0,U1,1);
  f.e.scene.setMesh(f.node,f.id,f.material);f.g.remove(id);
  mark({entry:"GPU-capable CPU",case:"imported-control",gold:p.summary,originalUV0AndUV1Exact:true,selectedUV1:true,legacyCloneHealthy:true});
});
test("GPU-capable CPU: R67 transformed imported hidden UV outlives original model",async t=>{
  const f=await imported(t,false),p=await importedGold(t,f);absent(f,AssetRaw,"GPU-capable CPU","imported",p.summary);
  const before=state(f),id=f.g[API](f.id,REFLECT);assert.notEqual(id,f.id);assert.deepEqual(state(f),before);
  const node=f.e.scene.addMesh("independent baked",id,f.material),material=f.material;
  f.m.remove();assert.throws(()=>f.g.info(f.id),/geometryId/);
  const out={...f,node,id};assert.deepEqual(capture(out,true,CYAN).b,p.baked.b);
  literal(primitive(f.e),true,WHITE,U0,U1,1);assert.deepEqual(read(f.e,id),read(p.reference.e,p.reference.id));
  const texture=f.e.materials.get(material).texture;assert.ok(Number.isInteger(texture));
  f.e.scene.remove(node);f.g.remove(id);f.e.materials.remove(material);f.e.textures.remove(texture);
  mark({entry:"GPU-capable CPU",case:"imported",gold:p.summary,hiddenUV0Preserved:true,selectedUV1:true,sourceRetired:true,independentResourceLive:true,fullReferenceExact:true});
});
