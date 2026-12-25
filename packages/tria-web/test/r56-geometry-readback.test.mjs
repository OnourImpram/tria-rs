// R56 additive stored-mesh readback, not an existing API regression.
// Real native-backed CPU renders in both WASM entries; no GPU adapter.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const W=80,H=64,EYE=4,FOV=.9;
const P=[-.5,-.5,-0,.5,-.5,0,0,.5,0],I=[1,2,0];
const Q=P.map((v,i)=>i%3===1?v+.7:v);
const RED=[255,0,0,255],BLACK=[0,0,0,255];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R56_READ_MESH "+JSON.stringify(row));
const point=(x,y)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
const state=e=>({scene:e.exportSceneJson(),telemetry:e.telemetry(),nodes:e.scene.ids()});
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  return e;
}
function geometry(t,Engine,positions=P){
  const e=owner(t,Engine),g=e.geometries;
  const id=g.create({positions,indices:I}),mat=e.materials.create({baseColor:RED.map(v=>v/255),unlit:true});
  const nodes=[-.7,.7].map(x=>e.scene.addMesh("shared triangle",id,mat,{position:[x,0,0]}));
  assert.deepEqual(nodes.map(n=>e.scene.getGeometries(n)),[[id],[id]]);
  assert.deepEqual(g.info(id).bounds.min,[Math.min(positions[0],positions[3],positions[6]),Math.fround(positions[1]),0]);
  return {e,g,id,nodes};
}
function draw(f,lift=0){
  const {e,nodes}=f,rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,W*H*4);
  for(const [x,n] of [[-.7,nodes[0]],[.7,nodes[1]]]){
    for(const [y,id,color] of [[lift-.16,n,RED],[lift===0?.54:-.35,null,BLACK]]){
      const [px,py]=point(x,y),offset=4*(py*W+px);
      assert.deepEqual([...rgba.subarray(offset,offset+4)],color);
      const hit=e.pickPixel(px,py);
      if(id===null)assert.equal(hit,null);
      else{assert.equal(hit?.nodeId,id);assert.equal(hit?.primitive.kind,"triangle");}
    }
  }
  assert.deepEqual([...rgba.subarray(0,4)],BLACK);assert.equal(e.pickPixel(0,0),null);
  return rgba;
}
function requireRead(f,Raw,entry,caseName){
  const method=typeof f.g.readMesh,raw=typeof Raw.prototype.geometry_mesh_snapshot;
  if(method==="undefined"){
    const before=state(f.e);
    assert.equal(raw,"undefined","old generated ABI has no readback");
    assert.throws(()=>f.g.readMesh(f.id),/^TypeError: f\.g\.readMesh is not a function$/);
    assert.deepEqual(state(f.e),before);
    mark({entry,case:caseName,method,raw,unchanged:true});
    assert.equal(method,"function","R56_READ_MESH_REQUIRED: additive readMesh method absent");
  }
  assert.equal(method,"function");assert.equal(raw,"function");
}
function exact(snapshot,positions,indices,topology){
  assert.deepEqual(Object.keys(snapshot).sort(),["indices","positions","topology"]);
  assert.ok(snapshot.positions instanceof Float32Array);
  assert.ok(snapshot.indices instanceof Uint32Array);
  assert.notEqual(snapshot.positions.buffer,snapshot.indices.buffer);
  assert.deepEqual(snapshot.positions,Float32Array.from(positions));
  assert.deepEqual(snapshot.indices,Uint32Array.from(indices));
  assert.equal(snapshot.topology,topology);
  assert.equal(snapshot.positions.byteOffset,0);assert.equal(snapshot.indices.byteOffset,0);
  assert.equal(snapshot.positions.buffer.byteLength,snapshot.positions.byteLength);
  assert.equal(snapshot.indices.buffer.byteLength,snapshot.indices.byteLength);
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R56 independent authored/update/shared render control",t=>{
    const f=geometry(t,Engine),initial=draw(f);
    const original=f.g.info(f.id);assert.deepEqual([original.vertices,original.indices],[3,3]);
    f.g.update(f.id,{positions:Q});
    const moved=draw(f,.7),ref=draw(geometry(t,Engine,Q),.7);
    assert.deepEqual(moved,ref);assert.notDeepEqual(initial,moved);
    assert.deepEqual(f.nodes.map(n=>f.e.scene.getGeometries(n)),[[f.id],[f.id]]);
    mark({entry,case:"control",initial:sha(initial),moved:sha(moved),vertices:3,indices:3});
  });
  test(entry+": R56 local exact positions/connectivity, independent mutable arrays and retirement",t=>{
    const f=geometry(t,Engine),initial=draw(f);
    requireRead(f,Raw,entry,"snapshot-absent");
    const before=state(f.e),packetCalls=[],rawRead=Raw.prototype.geometry_mesh_snapshot;
    Raw.prototype.geometry_mesh_snapshot=function(id,max){packetCalls.push([id,max]);return rawRead.call(this,id,max);};
    let first,second;
    try{first=f.g.readMesh(f.id,48);second=f.g.readMesh(f.id,48);}
    finally{Raw.prototype.geometry_mesh_snapshot=rawRead;}
    assert.deepEqual(packetCalls,[[f.id,48],[f.id,48]]);
    assert.deepEqual(state(f.e),before);
    exact(first,P,I,"triangles");exact(second,P,I,"triangles");
    assert.notEqual(first.positions.buffer,second.positions.buffer);
    assert.notEqual(first.indices.buffer,second.indices.buffer);
    first.positions[0]=123;first.indices[0]=0;
    exact(second,P,I,"triangles");exact(f.g.readMesh(f.id),P,I,"triangles");
    assert.deepEqual(draw(f),initial);
    // Detaching a caller-owned position array cannot detach the indices or a later read.
    structuredClone(first.positions.buffer,{transfer:[first.positions.buffer]});
    assert.equal(first.positions.byteLength,0);assert.deepEqual([...first.indices],[0,2,0]);
    f.g.update(f.id,{positions:Q,indices:[0,1,2]});
    const third=f.g.readMesh(f.id);exact(third,Q,[0,1,2],"triangles");exact(second,P,I,"triangles");
    const moved=draw(f,.7);assert.notDeepEqual(moved,initial);
    assert.deepEqual(moved,draw(geometry(t,Engine,Q),.7));
    for(const n of f.nodes)f.e.scene.remove(n);
    f.g.remove(f.id);assert.throws(()=>f.g.readMesh(f.id),/geometryId/);
    f.e.dispose();
    exact(second,P,I,"triangles");exact(third,Q,[0,1,2],"triangles");
    mark({entry,case:"snapshot",initial:sha(initial),moved:sha(moved),bytes:48,rawCalls:packetCalls.length,detached:true,retired:true});
  });
  test(entry+": R56 exact combined budget, native packet, topologies and atomic invalid arguments",t=>{
    const f=geometry(t,Engine),initial=draw(f);
    requireRead(f,Raw,entry,"validation-absent");
    const {e,g,id}=f;
    const line=g.create({positions:P.slice(0,6),topology:"lines"});
    const points=g.create({positions:P,indices:[2,0],topology:"points"});
    const implicit=g.create({positions:P});
    const box=g.primitive("box"),empty=g.edges(box,Math.PI);
    const retired=g.create({positions:P});g.remove(retired);
    const before=state(e);
    exact(g.readMesh(line,32),P.slice(0,6),[0,1],"lines");
    exact(g.readMesh(points,44),P,[2,0],"points");
    exact(g.readMesh(implicit),P,[0,1,2],"triangles");
    exact(g.readMesh(empty,0),[],[],"lines");
    const boxRead=g.readMesh(box),info=g.info(box);
    assert.equal(boxRead.topology,"triangles");
    assert.equal(boxRead.positions.length,info.vertices*3);assert.equal(boxRead.indices.length,info.indices);
    assert.ok(boxRead.indices.every(i=>i<info.vertices));
    assert.deepEqual(Array.from({length:3},(_,axis)=>Math.min(...boxRead.positions.filter((_,i)=>i%3===axis))),info.bounds.min);
    assert.deepEqual(Array.from({length:3},(_,axis)=>Math.max(...boxRead.positions.filter((_,i)=>i%3===axis))),info.bounds.max);
    assert.throws(()=>g.readMesh(id,47),/maxBytes|budget/i);
    assert.throws(()=>g.readMesh(id,0),/maxBytes|budget/i);
    for(const dead of [retired,0xffffffff])assert.throws(()=>g.readMesh(dead),/geometryId/);
    let calls=0;const original=Raw.prototype.geometry_mesh_snapshot;
    Raw.prototype.geometry_mesh_snapshot=function(){calls++;throw Error("R56 intercepted unsafe raw call");};
    const bad=[-1,.5,NaN,Infinity,2**32,"1",null];
    const caps=[-1,.5,NaN,Infinity,64*1024*1024+1,2**32,"48",null];
    try{
      for(const invalid of bad)assert.throws(()=>g.readMesh(invalid),/geometryId/);
      for(const invalid of caps)assert.throws(()=>g.readMesh(id,invalid),/maxBytes/);
      const other=new Engine(8,8),old=other.geometries;other.dispose();
      assert.throws(()=>old.readMesh(0),/disposed/);
      assert.equal(calls,0);
    }finally{Raw.prototype.geometry_mesh_snapshot=original;}
    assert.deepEqual(state(e),before);
    const raw=new Raw(8,8);t.after(()=>raw.free());
    const rid=raw.create_geometry(Float32Array.from(P),Uint32Array.from(I));
    const packed=raw.geometry_mesh_snapshot(rid,48),expected=Buffer.alloc(60);
    expected.writeUInt32LE(0,0);expected.writeUInt32LE(3,4);expected.writeUInt32LE(3,8);
    P.forEach((v,i)=>expected.writeFloatLE(v,12+4*i));I.forEach((v,i)=>expected.writeUInt32LE(v,48+4*i));
    assert.deepEqual(Buffer.from(packed),expected);
    assert.throws(()=>raw.geometry_mesh_snapshot(rid,47),/maxBytes|budget/i);
    assert.throws(()=>raw.geometry_mesh_snapshot(rid,64*1024*1024+1),/maxBytes|budget/i);
    assert.deepEqual(draw(f),initial);
    assert.equal(g.create({positions:P}),retired+1,"reads and rejects consumed no geometry ID");
    mark({entry,case:"validation",initial:sha(initial),packet:sha(packed),topologies:5,invalidIds:bad.length,invalidCaps:caps.length,rawCalls:calls});
  });
}
// A tiny original glTF with real morph or skin animation. No external assets.
// Positions are deliberately authored exactly representable f32 values.
function animatedGltf(skinned){
  const views=[],accessors=[],chunks=[];let offset=0;
  function add(values,type,width,componentType=5126,bounded=false){
    const data=Buffer.alloc(values.length*(componentType===5126?4:1));
    values.forEach((v,i)=>componentType===5126?data.writeFloatLE(v,4*i):data.writeUInt8(v,i));
    views.push({buffer:0,byteOffset:offset,byteLength:data.length});chunks.push(data);
    const pad=(4-data.length%4)%4;if(pad)chunks.push(Buffer.alloc(pad));offset+=data.length+pad;
    const a={bufferView:views.length-1,componentType,count:values.length/width,type};
    if(bounded){a.min=Array.from({length:width},(_,i)=>Math.min(...values.filter((_,j)=>j%width===i)));a.max=Array.from({length:width},(_,i)=>Math.max(...values.filter((_,j)=>j%width===i)));}
    accessors.push(a);return accessors.length-1;
  }
  const position=add(P,"VEC3",3,5126,true),time=add([0,1],"SCALAR",1,5126,true);
  const motion=skinned?add([0,0,0,0,.75,0],"VEC3",3):add([0,1],"SCALAR",1);
  const target=skinned?null:add([0,.75,0,0,.75,0,0,.75,0],"VEC3",3,5126,true);
  const joints=skinned?add(Array(12).fill(0),"VEC4",4,5121):null;
  const weights=skinned?add([1,0,0,0,1,0,0,0,1,0,0,0],"VEC4",4):null;
  const bytes=Buffer.concat(chunks);
  const primitive={attributes:{POSITION:position,...(skinned?{JOINTS_0:joints,WEIGHTS_0:weights}:{})},material:0,...(skinned?{}:{targets:[{POSITION:target}]})};
  return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
    buffers:[{byteLength:bytes.length,uri:"data:application/octet-stream;base64,"+bytes.toString("base64")}],bufferViews:views,accessors,
    materials:[{pbrMetallicRoughness:{baseColorFactor:[1,0,0,1]},extensions:{KHR_materials_unlit:{}}}],
    meshes:[{...(skinned?{}:{weights:[0]}),primitives:[primitive]}],
    nodes:skinned?[{name:"Triangle",mesh:0,skin:0},{name:"Joint"}]:[{name:"Triangle",mesh:0}],
    ...(skinned?{skins:[{joints:[1]}]}:{}),scenes:[{nodes:skinned?[0,1]:[0]}],scene:0,
    animations:[{name:"Lift",samplers:[{input:time,output:motion,interpolation:"LINEAR"}],channels:[{sampler:0,target:{node:skinned?1:0,path:skinned?"translation":"weights"}}]}]});
}
for(const skinned of [false,true]){
  const kind=skinned?"skin":"morph",entry="GPU-capable CPU";
  test(entry+": R56 actual animated "+kind+" remains stored local mesh, not current pose",async t=>{
    const e=owner(t,Asset),model=await e.models.loadGltf(animatedGltf(skinned),uri=>{throw Error("unexpected "+uri);},{lights:false});
    const node=model.find("Triangle"),g=e.geometries,[id]=e.scene.getGeometries(node);
    assert.ok(Number.isInteger(node)&&Number.isInteger(id));assert.deepEqual(e.scene.getGeometries(node),[id]);
    const sample=(lift)=>{
      const rgba=Buffer.from(e.renderCpu());
      for(const [y,target,color] of [[lift-.16,node,RED],[lift===0?.58:-.35,null,BLACK]]){
        const [x,p]=point(0,y);assert.deepEqual([...rgba.subarray(4*(p*W+x),4*(p*W+x+1))],color);
        assert.equal(e.pickPixel(x,p)?.nodeId??null,target);
      }
      return rgba;
    };
    model.play("Lift",{loop:"once",speed:0,time:0});
    const rest=sample(0);model.time=1;const posed=sample(.75);assert.notDeepEqual(rest,posed);
    model.time=0;assert.deepEqual(sample(0),rest);
    mark({entry,case:kind+"-preflight",rest:sha(rest),posed:sha(posed)});
    requireRead({e,g,id},AssetRaw,entry,kind+"-absent");
    const pre=state(e),clock=model.time,first=g.readMesh(id);
    const imported=P.map(v=>v===0?0:v);
    // glTF conversion may canonicalize signed zero; xyz values are identical.
    exact({...first,positions:first.positions.map(v=>v===0?0:v)},imported,[0,1,2],"triangles");
    assert.deepEqual(state(e),pre);assert.equal(model.time,clock);
    model.time=1;assert.deepEqual(sample(.75),posed);
    const during=state(e),second=g.readMesh(id);
    assert.deepEqual(second.positions,first.positions);assert.deepEqual(second.indices,first.indices);
    assert.deepEqual(state(e),during);assert.equal(model.time,1);
    model.remove();assert.throws(()=>g.readMesh(id),/geometryId/);
    assert.deepEqual([...second.positions].map(v=>v===0?0:v),imported);assert.deepEqual([...second.indices],[0,1,2]);
    mark({entry,case:kind,rest:sha(rest),posed:sha(posed),stored:true,clockUnchanged:true,retained:true});
  });
}
