// Existing bounded PLY API; both real CPU-capable entries and caller-owned bytes.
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

const TRI=[[0,0,0],[1,0,0],[0,1,0]],QUAD=[...TRI,[1,1,0]],IX=[0,1,2],REV=[0,1,2,0,2,1];
const COUNT="PLY connectivity list count must be an integer of its declared type",INDEX="PLY connectivity vertex index must be an integer of its declared type";
const W=48,H=40,hex=b=>Buffer.from(b).toString("hex"),sha=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R91_PLY_WEB "+JSON.stringify(o));
function header(format,n,element,rows,count,item){
 return `ply\nformat ${format} 1.0\nelement vertex ${n}\nproperty float x\nproperty float y\nproperty float z\nelement ${element} ${rows}\nproperty list ${count} ${item} vertex_indices\nend_header\n`;
}
function ascii(pos=TRI,element="face",rows=1,count="uchar",item="int",data="3 0 1 2\n"){
 return Buffer.from(header("ascii",pos.length,element,rows,count,item)+pos.map(p=>p.join(" ")+"\n").join("")+data);
}
function binary(big=false,floatCount=false,floatIndex=false){
 const h=Buffer.from(header(big?"binary_big_endian":"binary_little_endian",3,"face",1,floatCount?"float":"uchar",floatIndex?"float":"int"));
 const b=Buffer.alloc(36+(floatCount?4:1)+12);let at=0;
 const f=v=>{if(big)b.writeFloatBE(v,at);else b.writeFloatLE(v,at);at+=4;};
 const u=v=>{if(big)b.writeUInt32BE(v,at);else b.writeUInt32LE(v,at);at+=4;};
 TRI.flat().forEach(f);if(floatCount)f(3.5);else b[at++]=3;
 if(floatIndex)[0,1.5,2].forEach(f);else IX.forEach(u);assert.equal(at,b.length);
 return Buffer.concat([h,b]);
}
function packet(pos,ix,top=0){
 const b=Buffer.alloc(12+pos.length*12+ix.length*4);b.writeUInt32LE(top,0);b.writeUInt32LE(pos.length,4);b.writeUInt32LE(ix.length,8);
 pos.flat().forEach((x,i)=>b.writeFloatLE(x,12+4*i));ix.forEach((x,i)=>b.writeUInt32LE(x,12+12*pos.length+4*i));return b;
}
const valid=[
 ["clean-ascii",ascii(),TRI,IX,0],["clean-le",binary(),TRI,IX,0],["clean-be",binary(true),TRI,IX,0],
 ["integral-spelling",ascii(TRI,"face",1,"uchar","int","3.0 -0.0 1e0 2.0\n"),TRI,IX,0],
 ["signed-strip",ascii(TRI,"tristrips",1,"uchar","int","7 0 1 2 -1 0 2 1\n"),TRI,REV,0],
 ["strip-winding",ascii(QUAD,"tristrips",1,"uchar","int","10 0 1 2 3 -1 0 0 1 2 2\n"),QUAD,[0,1,2,1,3,2,0,2,1],0],
 ["convex-quad",ascii(QUAD,"face",1,"uchar","int","4 0 1 3 2\n"),QUAD,[0,1,3,0,3,2],0]
];
const many=Array.from({length:129},(_,i)=>i<2?TRI[i]:TRI[2]);
const bad=[
 ["face-fraction-index",ascii(TRI,"face",1,"uchar","int","3 0 1.5 2\n"),TRI,IX,0,INDEX],
 ["face-fraction-count",ascii(TRI,"face",1,"uchar","int","3.5 0 1 2\n"),TRI,IX,0,COUNT],
 ["face-float-count-declared",ascii(TRI,"face",1,"float","int"),TRI,IX,0,COUNT],
 ["face-float-index-declared",ascii(TRI,"face",1,"uchar","float"),TRI,IX,0,INDEX],
 ["face-le-float-count",binary(false,true,false),TRI,IX,0,COUNT],
 ["face-le-float-index",binary(false,false,true),TRI,IX,0,INDEX],
 ["face-be-float-count",binary(true,true,false),TRI,IX,0,COUNT],
 ["face-be-float-index",binary(true,false,true),TRI,IX,0,INDEX],
 ["face-schar-index-domain",ascii(many,"face",1,"uchar","char","3 0 1 128\n"),many,[0,1,128],0,INDEX],
 ["face-late-fraction-index",ascii(TRI,"face",2,"uchar","int","3 0 1 2\n3 0 2.5 1\n"),TRI,REV,0,INDEX],
 ["strip-uint-restart",ascii(TRI,"tristrips",1,"uchar","uint","7 0 1 2 -1 0 2 1\n"),TRI,REV,0,INDEX],
 ["strip-fraction-index",ascii(TRI,"tristrips",1,"uchar","int","7 0 1.5 2 -1 0 2 1\n"),TRI,REV,0,INDEX],
 ["strip-fraction-count",ascii(TRI,"tristrips",1,"uchar","int","7.5 0 1 2 -1 0 2 1\n"),TRI,REV,0,COUNT],
 ["strip-char-count-domain",ascii(TRI,"tristrips",1,"char","int","128"+" 0".repeat(128)+"\n"),TRI,IX,2,COUNT]
];
const retained=[
 ["range",ascii(TRI,"face",1,"uchar","int","3 0 1 3\n"),"a PLY face uses vertex 3, but the file has 3 before its faces"],
 ["negative-face",ascii(TRI,"face",1,"uchar","int","3 0 -1 2\n"),"a PLY face uses vertex -1, but the file has 3 before its faces"],
 ["negative-count",ascii(TRI,"face",1,"char","int","-1\n"),"a PLY list has -1 entries"],
 ["truncated",ascii(TRI,"face",1,"uchar","int","3 0 1\n"),"the PLY file ends too early"]
];
const subview=b=>{const a=new Uint8Array(b.length+7);a.fill(0xff);a.set(b,3);return a.subarray(3,b.length+3);};
function setup(t,Engine,Raw,isRaw){
 const e=isRaw?new Raw(W,H):new Engine(W,H);t.after(()=>isRaw?e.free():e.dispose());
 if(isRaw){
  e.set_camera_with_up(Float32Array.of(.5,.5,3),Float32Array.of(.5,.5,0),Float32Array.of(0,1,0),.9,.1,20);
  e.set_clear_color(0,0,0,1);e.set_post_process("toneMap",Float64Array.of(5));
 }else{
  e.camera.lookAt({eye:[.5,.5,3],target:[.5,.5,0],up:[0,1,0],fovY:.9,near:.1,far:20});
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
 }
 return e;
}
function adopt(e,raw,b){return raw?e.import_ply(b):e.geometries.fromPly(b);}
function remove(e,raw,id){return raw?e.remove_geometry(id):e.geometries.remove(id);}
function read(e,raw,id){
 if(raw)return Buffer.from(e.geometry_mesh_snapshot(id,1024*1024));
 const m=e.geometries.readMesh(id);const top={triangles:0,lines:1,points:2}[m.topology];
 assert.notEqual(top,undefined);const p=Array.from({length:m.positions.length/3},(_,i)=>[...m.positions.slice(3*i,3*i+3)]);
 return packet(p,[...m.indices],top);
}
function bind(e,raw,id){
 if(raw){const m=e.set_material(undefined,"unlit",Float64Array.of(1));return e.add_node("R91 retained",undefined,id,m,Float32Array.of(0,0,0,0,0,0,1,1,1,1),true);}
 const m=e.materials.create({unlit:true});return e.scene.addMesh("R91 retained",id,m);
}
function frame(e,raw){const b=Buffer.from(raw?e.render_cpu():e.renderCpu());assert.equal(b.length,W*H*4);assert.ok(b.some((x,i)=>i%4!==3&&x>40));return b;}
const glb=(e,raw)=>Buffer.from(raw?e.export_scene_glb(false):e.exportGlb({camera:false}));
function state(e,raw,id){
 return {mesh:hex(read(e,raw,id)),json:raw?e.export_scene_json():e.exportSceneJson(),glb:hex(glb(e,raw)),telemetry:raw?JSON.parse(e.telemetry_json()):e.telemetry()};
}
function seed(t,Engine,Raw,raw){
 const e=setup(t,Engine,Raw,raw),id=adopt(e,raw,ascii());bind(e,raw,id);
 const im=frame(e,raw),s=state(e,raw,id);assert.equal(s.mesh,hex(packet(TRI,IX)));
 return {e,id,im,s};
}
function dataControl(s,im){return {packet:s.mesh,frame:hex(im),glb:s.glb,scene:sha(s.json)};}
for(const [entry,Engine,Raw]of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R91 retained PLY typed connectivity and ordinary geometry",t=>{
  const base=seed(t,Engine,Raw,false),r=seed(t,Engine,Raw,true);
  assert.deepEqual(base.im,r.im);assert.equal(base.s.glb,r.s.glb);assert.equal(base.s.mesh,r.s.mesh);
  for(const [name,wire,positions,indices,top]of valid){
   const b=subview(wire),c=subview(wire),id=adopt(base.e,false,b),rid=adopt(r.e,true,c),want=packet(positions,indices,top);
   assert.deepEqual(read(base.e,false,id),want);assert.deepEqual(read(r.e,true,rid),want);
   b.fill(0);c.fill(0);assert.deepEqual(read(base.e,false,id),want);assert.deepEqual(read(r.e,true,rid),want);
   remove(base.e,false,id);remove(r.e,true,rid);
   mark({entry,case:"healthy",name,wire:hex(wire),packet:hex(want),owned:true,rawEqual:true});
  }
  for(const [name,wire,error]of retained){
   for(const [raw,o]of [[false,base],[true,r]]){const prev=state(o.e,raw,o.id);assert.throws(()=>adopt(o.e,raw,wire),x=>x instanceof Error&&x.message===error);assert.deepEqual(state(o.e,raw,o.id),prev);}
   mark({entry,case:"retained-denial",name,wire:hex(wire),error,atomic:true});
  }
  assert.equal(state(base.e,false,base.id).mesh,base.s.mesh);assert.equal(state(r.e,true,r.id).mesh,r.s.mesh);
  assert.equal(glb(base.e,false).toString("hex"),base.s.glb);assert.equal(glb(r.e,true).toString("hex"),r.s.glb);
  assert.deepEqual(frame(base.e,false),base.im);assert.deepEqual(frame(r.e,true),r.im);
  mark({entry,case:"control",...dataControl(base.s,base.im),rawEqual:true,owned:true});
 });
 for(const raw of [false,true]){
  const route=raw?"raw":"wrapper";
  test(entry+": R91 "+route+" malformed selected connectivity is atomic",t=>{
   const {e,id,im,s}=seed(t,Engine,Raw,raw);let missing=0,latest=id;
   for(const [name,wire,positions,indices,top,error]of bad){
    const before=state(e,raw,id);let result,err;
    const view=subview(wire);try{result=adopt(e,raw,view);}catch(x){err=x;}
    if(err===undefined){
     assert.equal(result,latest+1);latest=result;missing++;
     const actual=read(e,raw,result),want=packet(positions,indices,top);assert.deepEqual(actual,want);
     view.fill(0);assert.deepEqual(read(e,raw,result),actual);remove(e,raw,result);
     mark({entry,case:"desired",route,name,wire:hex(wire),old:true,observed:hex(actual),idConsumed:true});
    }else{
     assert.ok(err instanceof Error);assert.equal(err.message,error);assert.deepEqual(state(e,raw,id),before);
     mark({entry,case:"desired",route,name,wire:hex(wire),old:false,error,atomic:true});
    }
    const after=state(e,raw,id);assert.equal(after.mesh,s.mesh);assert.equal(after.json,s.json);assert.equal(after.glb,s.glb);
   }
   const next=adopt(e,raw,ascii());assert.equal(next,id+missing+1);assert.deepEqual(read(e,raw,next),packet(TRI,IX));remove(e,raw,next);
   assert.equal(state(e,raw,id).mesh,s.mesh);assert.equal(glb(e,raw).toString("hex"),s.glb);assert.deepEqual(frame(e,raw),im);
   mark({entry,case:"terminal",route,missing,total:bad.length,nextDelta:next-id,noIdConsumed:missing===0,seedExact:true,renderExact:true,...dataControl(s,im)});
   if(missing!==0)assert.fail("R91_PLY_CONNECTIVITY_REQUIRED "+route);
  });
 }
}
