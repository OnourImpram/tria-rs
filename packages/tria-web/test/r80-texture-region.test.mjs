// R80 test-only: exact top-first owned RGBA8 region editing. Both entries render on CPU.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";
import {initTriaSync as initBase,TriaEngine as Base} from "../src/index.ts";
import {initTriaSync as initAsset,TriaEngine as Asset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const UP="updateRegion",RAW="update_texture_region",CAP=64*1024*1024,W=96,H=80,FOV=.9,EYE=4;
const OLD=Buffer.from("101112ff202122ff303132ff404142ff505152ff606162ff707172ff808182ff909192ffa0a1a2ffb0b1b2ffc0c1c2ff","hex");
const EDIT=Buffer.from("01020380040506ff070809000a0b0cff","hex");
const NEW=Buffer.from("101112ff202122ff303132ff404142ff505152ff01020380040506ff808182ff909192ff070809000a0b0cffc0c1c2ff","hex");
const RESTORE=Buffer.from("606162ff707172ffa0a1a2ffb0b1b2ff","hex");
const EDGE=Buffer.from("101112ff202122ff303132ffff0000ff505152ff606162ff707172ff808182ff909192ffa0a1a2ffb0b1b2ffc0c1c2ff","hex");
const OPTIONS={colorSpace:"srgb",wrapU:"mirror",wrapV:"clamp",filter:"nearest"};
const P=[-.28,-.28,0,.28,-.28,0,.28,.28,0,-.28,.28,0],I=[0,1,2,0,2,3];
const view=[{x:-.8,y:.55,uv:[.375,.5],slot:0},{x:0,y:.55,uv:[.625,5/6],slot:1},
 {x:.8,y:.55,uv:[.125,1/6],slot:0},{x:-.8,y:-.55,uv:[.375,5/6],slot:0},
 {x:0,y:-.55,uv:[.375,.5],slot:2},{x:.8,y:-.55,uv:[.875,1/6],slot:1}];
const sha=b=>createHash("sha256").update(b).digest("hex");
const packet=b=>{const h=Buffer.alloc(28);[4,3,0,1,2,1,0].forEach((x,i)=>h.writeUInt32LE(x,4*i));return Buffer.concat([h,b])};
const gold=Object.fromEntries(Object.entries({old:OLD,patch:EDIT,new:NEW,restore:RESTORE,edge:EDGE,oldPacket:packet(OLD),newPacket:packet(NEW)}).map(([k,b])=>[k,{bytes:b.length,sha256:sha(b)}]));
const mark=x=>console.log("R80_TEXTURE_REGION "+JSON.stringify(x));
const pixel=(x,y)=>[Math.floor(W/2+x*H/(2*EYE*Math.tan(FOV/2))),Math.floor(H/2-y*H/(2*EYE*Math.tan(FOV/2)))];
function fixture(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
 e.setClearColor([0,0,0,255]);e.postProcess.set({toneMap:"linear"});
 const input=Uint8Array.from(OLD),id=e.textures.create({width:4,height:3,data:input},OPTIONS);
 const peer=e.textures.clone(id);assert.notEqual(id,peer);
 const mats=[id,id,peer].map(texture=>e.materials.create({texture,unlit:true}));
 const nodes=view.map(({x,y,uv,slot},i)=>{
  const g=e.geometries.create({positions:P,indices:I,uvs:Array(4).fill(uv).flat()});
  return e.scene.addMesh("region-tile-"+i,g,mats[slot],{position:[x,y,0]});
 });
 return {e,id,peer,mats,nodes,input};
}
function snap(f,id=f.id){
 const a=f.e.textures.readPixels(id,48);assert.equal(a.width,4);assert.equal(a.height,3);
 assert.ok(a.data instanceof Uint8Array);
 for(const [k,v] of Object.entries(OPTIONS))assert.equal(a[k],v,k);
 assert.equal(a.linearLevelZero,false);return a;
}
function state(f){
 return {scene:f.e.exportSceneJson(),telemetry:f.e.telemetry(),mats:f.mats.map(m=>f.e.materials.get(m)),
  ids:f.e.scene.ids(),image:Buffer.from(snap(f).data).toString("hex"),peer:Buffer.from(snap(f,f.peer).data).toString("hex")};
}
function draw(f){
 const rgba=Buffer.from(f.e.renderCpu());assert.equal(rgba.length,W*H*4);
 assert.deepEqual([...rgba.subarray(0,4)],[0,0,0,255]);assert.equal(f.e.pickPixel(0,0),null);
 const vals=view.map(({x,y,uv},i)=>{
  const [px,py]=pixel(x,y),at=4*(py*W+px),hit=f.e.pickPixel(px,py);
  assert.equal(hit?.nodeId,f.nodes[i]);assert.equal(hit?.primitive.kind,"triangle");
  assert.ok(hit.uv.every((v,k)=>Math.abs(v-uv[k])<1e-5));
  return [...rgba.subarray(at,at+4)];
 });
 return {rgba,vals};
}
function whole(f,b){f.e.textures.update(f.id,{width:4,height:3,data:Uint8Array.from(b)});}
function reference(t,Engine,b){const f=fixture(t,Engine);whole(f,b);return draw(f);}
function compare(f,now,want,peer=OLD){
 assert.deepEqual(Buffer.from(snap(f).data),want);
 assert.deepEqual(Buffer.from(snap(f,f.peer).data),peer);
 assert.deepEqual(f.mats.map(m=>f.e.materials.get(m).texture),[f.id,f.id,f.peer]);
 assert.deepEqual(f.e.textures.size(f.id),[4,3]);
 if(now)assert.deepEqual(draw(f),now);
}
function healthy(t,Engine,f){
 const before=draw(f);assert.deepEqual(before,reference(t,Engine,OLD));f.input.fill(0);
 compare(f,null,OLD);assert.throws(()=>f.e.textures.remove(f.id),/used|material/i);return before;
}
const update=(f,x,y,w,h,data,cap=48)=>f.e.textures[UP](f.id,x,y,{width:w,height:h,data},cap);
function requireApi(label,caseName,f,Raw){
 const g=f.e.textures;
 if(typeof g[UP]==="undefined"){
  assert.equal(typeof Raw.prototype[RAW],"undefined");
  const before=state(f);
  assert.throws(()=>update(f,1,1,2,2,Uint8Array.from(EDIT)),/is not a function/);
  assert.deepEqual(state(f),before);
  mark({entry:label,case:caseName+"-absent",gold,types:[typeof g[UP],typeof Raw.prototype[RAW]],unchanged:true,errorClass:"TypeError"});
  assert.equal(typeof g[UP],"function","R80_TEXTURE_REGION_REQUIRED");
 }
 assert.equal(typeof g[UP],"function");assert.equal(typeof Raw.prototype[RAW],"function");
}
function exactRawPacket(Raw,pixels){
 // Raw ownership proof uses the actual binding in a separate raw engine, not a fabricated packet.
 const q=new Raw(16,16);
 try{
  const id=q.create_texture_with_filter(4,3,Uint8Array.from(OLD),"srgb","mirror","clamp","nearest");
  if(pixels===NEW)q[RAW](id,1,1,2,2,Uint8Array.from(EDIT),48);
  assert.deepEqual(Buffer.from(q.texture_pixel_snapshot(id,48)),packet(pixels));
 }finally{q.free();}
}
for(const [label,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(label+": R80 existing whole-image update and shared texture controls",t=>{
  const f=fixture(t,Engine),before=healthy(t,Engine,f);
  exactRawPacket(Raw,OLD);
  const held=snap(f),telemetry=f.e.telemetry();whole(f,NEW);
  assert.deepEqual(f.e.telemetry(),telemetry);compare(f,null,NEW);
  const after=draw(f);assert.deepEqual(after,reference(t,Engine,NEW));
  assert.notDeepEqual(after.rgba,before.rgba);
  for(const i of [2,4,5])assert.deepEqual(after.vals[i],before.vals[i]);
  assert.notDeepEqual(after.vals[0],before.vals[0]);
  assert.deepEqual(Buffer.from(held.data),OLD);whole(f,OLD);assert.deepEqual(draw(f),before);
  const edge=reference(t,Engine,EDGE);assert.notDeepEqual(edge.rgba,before.rgba);
  mark({entry:label,case:"control",gold,oldRaw:true,wholeEdit:true,controlBefore:sha(before.rgba),controlAfter:sha(after.rgba),controlEdge:sha(edge.rgba),cloneUnchanged:true,metadataExact:true,heldOwned:true,fullReference:true,noRender:true});
 });
 test(label+": R80 exact rectangular edit and owned shared bindings",t=>{
  const f=fixture(t,Engine),before=healthy(t,Engine,f);requireApi(label,"rectangle",f,Raw);
  const held=snap(f),pre=f.e.telemetry(),input=Uint8Array.from(EDIT);
  assert.equal(update(f,1,1,2,2,input),f.e.textures);input.fill(0);
  assert.deepEqual(f.e.telemetry(),pre);compare(f,null,NEW);
  exactRawPacket(Raw,NEW);
  const after=draw(f);assert.deepEqual(after,reference(t,Engine,NEW));assert.notDeepEqual(after.rgba,before.rgba);
  for(const i of [2,4,5])assert.deepEqual(after.vals[i],before.vals[i]);
  assert.notDeepEqual(after.vals[0],before.vals[0]);
  assert.deepEqual(Buffer.from(held.data),OLD);const first=snap(f);first.data.fill(7);compare(f,null,NEW);
  mark({entry:label,case:"rectangle",gold,before:sha(before.rgba),after:sha(after.rgba),allOwned:true,rawExact:true,cloneUnchanged:true,metadataExact:true,fullReference:true,noRender:true,unchangedOutside:true});
 });
 test(label+": R80 exact edge, restore, no-op and read-once byte views",t=>{
  const f=fixture(t,Engine),before=healthy(t,Engine,f);requireApi(label,"edge",f,Raw);
  const raw=Uint8Array.from([99,98,...EDIT,97]),offset=raw.subarray(2,18);
  let reads=0;Object.defineProperty(offset,"length",{get(){reads++;throw Error("poison length")}});
  Object.defineProperty(offset,"byteOffset",{get(){reads++;throw Error("poison offset")}});
  Object.defineProperty(offset,"buffer",{get(){reads++;throw Error("poison buffer")}});
  const count={width:0,height:0,data:0};
  const source={get width(){count.width++;return 2},get height(){count.height++;return 2},get data(){count.data++;return offset}};
  assert.equal(f.e.textures[UP](f.id,1,1,source,48),f.e.textures);
  assert.deepEqual(count,{width:1,height:1,data:1});assert.equal(reads,0);raw.fill(0);compare(f,null,NEW);
  const unchanged=state(f);update(f,1,1,2,2,Uint8ClampedArray.from(EDIT));assert.deepEqual(state(f),unchanged);
  assert.throws(()=>update(f,1,1,2,2,Uint8Array.from(EDIT),47));assert.deepEqual(state(f),unchanged);
  update(f,1,1,2,2,runInNewContext("new Uint8ClampedArray("+JSON.stringify([...RESTORE])+")"));
  compare(f,null,OLD);assert.deepEqual(draw(f),before);
  update(f,3,0,1,1,new Uint8Array([255,0,0,255]));compare(f,null,EDGE);
  const edge=draw(f);assert.deepEqual(edge,reference(t,Engine,EDGE));assert.notDeepEqual(edge.rgba,before.rgba);
  const final=state(f);update(f,0,0,4,3,Uint8Array.from(EDGE));assert.deepEqual(state(f),final);
  mark({entry:label,case:"edge",gold,before:sha(before.rgba),edge:sha(edge.rgba),metadataReads:0,sourceReads:3,offsetView:true,foreignClamped:true,restoreExact:true,capBeforeNoop:true,fullNoop:true,fullReference:true});
 });
 test(label+": R80 malformed region inputs, atomic raw denials and disposed owner",t=>{
  const f=fixture(t,Engine),before=healthy(t,Engine,f);requireApi(label,"denials",f,Raw);
  const baseline=state(f);let calls=0,coercions=0;
  const poison={valueOf(){coercions++;throw Error("poison coerce")},toString(){coercions++;throw Error("poison coerce")}};
  const source={width:2,height:2,data:Uint8Array.from(EDIT)};
  const fn=Raw.prototype[RAW];const invalid=[];
  for(const n of [-1,.5,NaN,Infinity,0x100000000,"1",poison]){
   invalid.push([f.id,n,1,source,48],[f.id,1,n,source,48]);
  }
  for(const n of [0,-1,.5,NaN,Infinity,0x100000000,"2",poison])
   invalid.push([f.id,1,1,{...source,width:n},48],[f.id,1,1,{...source,height:n},48]);
  for(const n of [-1,.5,NaN,Infinity,CAP+1,"48",poison,15])invalid.push([f.id,1,1,source,n]);
  for(const n of [-1,.5,NaN,Infinity,0x100000000,"0",poison])invalid.push([n,1,1,source,48]);
  const detached=new Uint8Array(16);structuredClone(detached.buffer,{transfer:[detached.buffer]});
  for(const data of [[],new Uint16Array(8),new Uint8Array(15),new Uint8Array(17),new DataView(new ArrayBuffer(16)),new Uint8Array(new SharedArrayBuffer(16)),detached,new Proxy(new Uint8Array(16),{}),{length:16,buffer:new ArrayBuffer(16)}])
   invalid.push([f.id,1,1,{...source,data},48]);
  invalid.push([f.id,1,1,null,48],[f.id,1,1,{},48]);
  try{
   Raw.prototype[RAW]=function(){calls++;throw Error("fixture stopped invalid native call")};
   for(const args of invalid)assert.throws(()=>f.e.textures[UP](...args));
  }finally{Raw.prototype[RAW]=fn;}
  assert.equal(invalid.length,56);assert.equal(calls,0);assert.equal(coercions,0);assert.deepEqual(state(f),baseline);
  for(const [x,y,w,h] of [[4,0,1,1],[0,3,1,1],[3,2,2,1],[0,2,1,2],[0xffffffff,0,2,1],[0,0xffffffff,1,2]])
   assert.throws(()=>update(f,x,y,w,h,new Uint8Array(w*h*4)));
  assert.throws(()=>update(f,1,1,2,2,Uint8Array.from(EDIT),47));assert.deepEqual(state(f),baseline);
  const stale=f.e.textures.create({width:1,height:1,data:new Uint8Array([255,255,255,255])});
  f.e.textures.remove(stale);assert.throws(()=>f.e.textures[UP](stale,0,0,{width:1,height:1,data:new Uint8Array(4)},4));
  const next=f.e.textures.create({width:1,height:1,data:new Uint8Array([255,255,255,255])});assert.equal(next,stale+1);f.e.textures.remove(next);
  compare(f,before,OLD);
  const dying=fixture(t,Engine),dead={get width(){dying.e.dispose();return 2},height:2,data:Uint8Array.from(EDIT)};
  try{
   Raw.prototype[RAW]=function(){calls++;throw Error("fixture stopped dead native call")};
   assert.throws(()=>dying.e.textures[UP](dying.id,1,1,dead,48),/disposed/i);
   assert.throws(()=>dying.e.textures[UP](dying.id,1,1,source,48),/disposed/i);
  }finally{Raw.prototype[RAW]=fn;}
  assert.equal(calls,0);
  mark({entry:label,case:"denials",gold,invalidJs:56,invalidJsRawCalls:0,coercions:0,nativeDenials:8,stale:true,disposedReentrant:true,unchangedFrame:true,noIdConsumed:true});
 });
}
