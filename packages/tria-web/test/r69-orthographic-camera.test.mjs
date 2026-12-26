// R69 test-first active symmetric orthographic camera. Real CPU in both WASM entries.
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

const API="setOrthographic",GET="getOrthographic",RAW="set_orthographic_camera",RAW_GET="orthographic_camera_values";
const W=96,H=72,W2=120,X=2,Y=1.5,NEAR=.5,FAR=10,FOV=.9,EYE=4;
const RED=[255,0,0,255],BLUE=[0,0,255,255],BLACK=[0,0,0,255];
const CENTERS=[[-.75,.5,RED],[.75,-.5,BLUE]];
const P=[-.25,-.25,0,.25,-.25,0,.25,.25,0,-.25,.25,0],I=[0,1,2,0,2,3];
const perspective=()=>({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV,near:NEAR,far:FAR});
const ortho=()=>({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],xMag:X,yMag:Y,near:NEAR,far:FAR});
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R69_ORTHOGRAPHIC "+JSON.stringify(row));
const approx=(actual,expected)=>{assert.equal(actual.length,expected.length);for(let i=0;i<actual.length;i++)assert.ok(Math.abs(actual[i]-expected[i])<3e-5,JSON.stringify([i,actual[i],expected[i]]));};
function owner(t,Engine,w=W,h=H){
  const e=new Engine(w,h);t.after(()=>e.dispose());
  e.camera.lookAt(perspective());e.setClearColor(BLACK.map(x=>x/255));e.postProcess.set({toneMap:"linear"});return e;
}
function scene(t,Engine,w=W,h=H,baked=false){
  const e=owner(t,Engine,w,h);
  if(baked)e.camera.lookAt({...perspective(),fovY:Math.PI/2});
  const shared=baked?null:e.geometries.create({positions:P,indices:I});
  const nodes=CENTERS.map(([cx,z,color],i)=>{
    // Independent old perspective scene: place preprojected literal squares
    // at z=0, using view half-extents, not any new camera API.
    const sx=(w/h)*EYE/X,sy=EYE/Y;
    const positions=P.map((v,j)=>j%3===0?(v+cx)*sx:j%3===1?v*sy:0);
    const geo=baked?e.geometries.create({positions,indices:I}):shared;
    const mat=e.materials.create({unlit:true,baseColor:color.map(v=>v/255)});
    return e.scene.addMesh(i?"far":"near",geo,mat,baked?{}:{position:[cx,0,z]});
  });
  return {e,nodes};
}
function literal(w,h){
  const b=Buffer.alloc(w*h*4);for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const wx=((x+.5)*2/w-1)*X,wy=(1-(y+.5)*2/h)*Y;
    const color=Math.abs(wy)<.25&&Math.abs(wx+.75)<.25?RED:Math.abs(wy)<.25&&Math.abs(wx-.75)<.25?BLUE:BLACK;
    b.set(color,4*(y*w+x));
  }return b;
}
const pixel=(b,w,x,y)=>[...b.subarray((y*w+x)*4,(y*w+x)*4+4)];
function count(b,c){let n=0;for(let i=0;i<b.length;i+=4)if(c.every((x,j)=>x===b[i+j]))n++;return n;}
function capture(e){const b=Buffer.from(e.renderCpu());assert.equal(b.length,e.width*e.height*4);return b;}
function reference(t,Engine,w=W,h=H){
  const f=scene(t,Engine,w,h,true),b=capture(f.e);
  assert.deepEqual(b,literal(w,h));
  const probes=CENTERS.map(([x],i)=>{
    const p=[Math.floor(w/2+x*w/(2*X)),Math.floor(h/2)];
    assert.equal(f.e.pickPixel(...p)?.nodeId,f.nodes[i]);
    assert.deepEqual(pixel(b,w,...p),CENTERS[i][2]);return p;
  });
  assert.deepEqual(pixel(b,w,0,0),BLACK);assert.equal(f.e.pickPixel(0,0),null);
  return {b,summary:{sha256:hash(b),counts:[count(b,RED),count(b,BLUE)],probes}};
}
function control(t,Engine){
  const f=scene(t,Engine),{e,nodes}=f,p=e.camera.get(),before=capture(e);
  assert.deepEqual(Object.keys(p).sort(),["eye","far","fovY","near","target"]);assert.deepEqual(e.camera.getUp(),[0,1,0]);
  const counts=[count(before,RED),count(before,BLUE)];assert.ok(counts[0]>counts[1]&&counts[1]>0);
  for(let i=0;i<CENTERS.length;i++){
    const [x,z]=CENTERS[i],s=e.camera.toScreen([x,0,z]),want=[W/2+x*H/(2*(EYE-z)*Math.tan(FOV/2)),H/2];
    approx([s.x,s.y],want);assert.equal(e.pickPixel(Math.floor(s.x),Math.floor(s.y))?.nodeId,nodes[i]);
  }
  assert.equal(e.camera.toScreen([0,0,EYE+.5]),null);
  const r0=e.camera.ray(-.5,.25),r1=e.camera.ray(.5,.25);assert.ok(r0.direction[0]<0&&r1.direction[0]>0);
  const golden=reference(t,Engine),resized=reference(t,Engine,W2,H);
  assert.notDeepEqual(before,golden.b);assert.deepEqual(golden.summary.counts,[144,144]);assert.deepEqual(resized.summary.counts,[180,180]);
  assert.deepEqual(capture(e),before);
  return {...f,before,p,golden,resized,gold:{perspective:{sha256:hash(before),counts},orthographic:golden.summary,resized:resized.summary}};
}
function gltf(e,cam){const b=Buffer.from(e.exportGlb({camera:cam}));
  assert.equal(b.readUInt32LE(0),0x46546c67);assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);
  const l=b.readUInt32LE(12);assert.equal(b.readUInt32LE(16),0x4e4f534a);const j=JSON.parse(b.subarray(20,20+l).toString("utf8"));
  const at=20+l;assert.equal(b.readUInt32LE(at+4),0x004e4942);assert.equal(at+8+b.readUInt32LE(at),b.length);return {b,j};
}
const ids=e=>e.scene.ids().map(id=>[id,e.scene.getGeometries(id),e.scene.getMaterials(id)]);
function legacyState(e){return {camera:e.camera.get(),up:e.camera.getUp(),json:e.exportSceneJson(),glb:gltf(e,false).b,ids:ids(e),telemetry:e.telemetry()};}
function activeState(e){return {camera:e.camera[GET](),up:e.camera.getUp(),glb:gltf(e,true).b,ids:ids(e),telemetry:e.telemetry()};}
function requireApi(f,Raw,entry,kind){
  const {e,before,gold}=f,types=[typeof e.camera[API],typeof e.camera[GET],typeof Raw.prototype[RAW],typeof Raw.prototype[RAW_GET]];
  if(types[0]==="undefined"){
    assert.deepEqual(types,Array(4).fill("undefined"));
    const saved=legacyState(e);
    assert.throws(()=>e.camera[API](ortho()),{name:"TypeError",message:/is not a function/});
    assert.deepEqual(legacyState(e),saved);assert.deepEqual(capture(e),before);
    mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});
    assert.fail("R69_ORTHOGRAPHIC_REQUIRED");
  }
  assert.deepEqual(types,Array(4).fill("function"));
}
class Element extends EventTarget {
  clientWidth=96;clientHeight=72;style={touchAction:"pan-y"};listeners=new Map();
  addEventListener(t,f,o){super.addEventListener(t,f,o);if(!this.listeners.has(t))this.listeners.set(t,new Set());this.listeners.get(t).add(f);}
  removeEventListener(t,f,o){super.removeEventListener(t,f,o);this.listeners.get(t)?.delete(f);}
  get count(){return [...this.listeners.values()].reduce((n,s)=>n+s.size,0);}
  getBoundingClientRect(){return {left:0,top:0,width:this.clientWidth,height:this.clientHeight};}
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R69 existing perspective and independently baked orthographic frame",t=>{
    const f=control(t,Engine);
    assert.equal(gltf(f.e,true).j.cameras[0].type,"perspective");
    const saved=legacyState(f.e),el=new Element();f.e.camera.orbit(el,{smoothing:0});
    assert.ok(el.count>0);assert.equal(el.style.touchAction,"none");f.e.camera.endOrbit();assert.equal(el.count,0);assert.equal(el.style.touchAction,"pan-y");
    assert.deepEqual(legacyState(f.e),saved);
    mark({entry,case:"control",gold:f.gold,perspectiveShape:true,divergentRays:true,bakedFullRgba:true,legacyOrbit:true,perspectiveGlb:true});
  });
  test(entry+": R69 active orthographic snapshot ray pick resize and perspective restore",t=>{
    const f=control(t,Engine),{e,nodes}=f;requireApi(f,Raw,entry,"active");
    const scene=ids(e),staticGlb=gltf(e,false).b;
    assert.equal(e.camera[GET](),null);
    assert.equal(e.camera[API](ortho()),e.camera);
    const held=e.camera[GET]();assert.deepEqual(held,ortho());
    held.eye[0]=99;assert.deepEqual(e.camera[GET](),ortho());
    assert.throws(()=>e.camera.get(),/orthographic/i);
    assert.deepEqual(capture(e),f.golden.b);assert.deepEqual(capture(e),literal(W,H));
    assert.deepEqual(e.camera.getUp(),[0,1,0]);
    for(const [ndc,x] of [[-.5,-1],[.5,1]]){
      const r=e.camera.ray(ndc,.25),at=e.camera.rayAt((ndc+1)*W/2,.375*H);
      approx(r.origin,[x,.375,3.5]);approx(r.direction,[0,0,-1]);approx(at.origin,r.origin);approx(at.direction,r.direction);
    }
    for(let i=0;i<CENTERS.length;i++){
      const [x,z]=CENTERS[i],s=e.camera.toScreen([x,0,z]),px=W/2+x*W/(2*X);
      approx([s.x,s.y,s.depth],[px,H/2,(EYE-z-NEAR)/(FAR-NEAR)]);assert.equal(s.visible,true);
      assert.equal(e.pick(x/X,0)?.nodeId,nodes[i]);assert.equal(e.pickPixel(px,H/2)?.nodeId,nodes[i]);assert.equal(e.pickAt(px,H/2)?.nodeId,nodes[i]);
    }
    assert.equal(e.pickPixel(0,0),null);assert.equal(e.camera.toScreen([0,0,EYE+.5]),null);
    assert.deepEqual(ids(e),scene);assert.deepEqual(gltf(e,false).b,staticGlb);
    const doc=gltf(e,true).j;assert.equal(doc.cameras.length,1);assert.deepEqual(doc.cameras[0],{type:"orthographic",orthographic:{xmag:X,ymag:Y,znear:NEAR,zfar:FAR}});
    assert.equal(doc.nodes.filter(x=>x.camera===0).length,1);
    e.resize(W2,H);assert.deepEqual(e.camera[GET](),ortho());
    assert.deepEqual(capture(e),f.resized.b);assert.deepEqual(capture(e),literal(W2,H));
    e.resize(W,H);assert.deepEqual(capture(e),f.golden.b);
    e.camera.lookAt(perspective());assert.equal(e.camera[GET](),null);assert.deepEqual(e.camera.get(),f.p);
    assert.deepEqual(capture(e),f.before);assert.deepEqual(ids(e),scene);assert.deepEqual(gltf(e,false).b,staticGlb);
    mark({entry,case:"active",gold:f.gold,ownedSnapshot:true,parallelRays:true,projectionPick:true,behindRejected:true,stableIds:true,resizeFixedBounds:true,symmetricGlb:true,fullRgbaExact:true,perspectiveRestored:true});
  });
  test(entry+": R69 invalid projection and unsupported operations preserve active state",t=>{
    const f=control(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    const saved=legacyState(e),oldEl=new Element();e.camera.orbit(oldEl,{smoothing:0});const oldCount=oldEl.count;
    assert.throws(()=>e.camera[API](ortho()),/orbit/i);assert.equal(oldEl.count,oldCount);assert.equal(oldEl.style.touchAction,"none");
    assert.deepEqual(e.camera.get(),f.p);assert.equal(e.camera[GET](),null);
    e.camera.endOrbit();assert.equal(oldEl.count,0);assert.equal(oldEl.style.touchAction,"pan-y");assert.deepEqual(legacyState(e),saved);
    let setterCalls=0;const orig=Raw.prototype[RAW];
    try{
      Raw.prototype[RAW]=function(...args){setterCalls++;return orig.apply(this,args);};
      const invalid=[
        null,{}, {...ortho(),unknown:true}, {...ortho(),xMag:NaN}, {...ortho(),xMag:0}, {...ortho(),xMag:"2"},
        {...ortho(),yMag:-1}, {...ortho(),near:-1}, {...ortho(),far:NEAR}, {...ortho(),target:[0,0,EYE]}, {...ortho(),up:[0,0,1]},
      ];
      // Structural malformed values must be denied atomically; native geometric
      // validation may legitimately receive finite but invalid numeric values.
      for(const options of invalid){
        assert.throws(()=>e.camera[API](options));assert.deepEqual(legacyState(e),saved);
      }
      const callsBefore=e.camera[GET]();assert.equal(callsBefore,null);
      const valid=ortho();let reads=0;Object.defineProperty(valid,"xMag",{enumerable:true,get(){reads++;return X;}});
      assert.equal(e.camera[API](valid),e.camera);assert.equal(reads,1);
      const active=activeState(e),b=capture(e);assert.deepEqual(b,f.golden.b);
      const afterDraw=activeState(e);assert.deepEqual(afterDraw.camera,active.camera);
      const el=new Element();assert.throws(()=>e.camera.orbit(el),/orthographic/i);assert.equal(el.count,0);assert.equal(el.style.touchAction,"pan-y");
      assert.throws(()=>e.camera.fit(),/orthographic/i);assert.throws(()=>e.exportSceneJson(),/orthographic/i);
      assert.throws(()=>e.importSceneJson("{"));
      assert.throws(()=>e.camera.lookAt({...perspective(),target:[0,0,EYE]}));
      assert.deepEqual(activeState(e),afterDraw);assert.deepEqual(capture(e),b);
      const dead=owner(t,Engine),facade=dead.camera;let disposals=0;
      const beforeDead=setterCalls;
      const reentrant=ortho();Object.defineProperty(reentrant,"xMag",{enumerable:true,get(){disposals++;dead.dispose();return X;}});
      assert.throws(()=>facade[API](reentrant),/disposed/i);assert.equal(disposals,1);assert.equal(setterCalls,beforeDead);
      assert.throws(()=>facade[GET](),/disposed/i);
      assert.throws(()=>facade[API](ortho()),/disposed/i);assert.equal(setterCalls,beforeDead);
      const peer=owner(t,Engine);assert.equal(peer.camera[API](ortho()),peer.camera);assert.deepEqual(peer.camera[GET](),ortho());
      e.importSceneJson(saved.json);assert.equal(e.camera[GET](),null);assert.deepEqual(e.camera.get(),f.p);
      assert.equal(e.exportSceneJson(),saved.json);assert.deepEqual(capture(e),f.before);
    }finally{Raw.prototype[RAW]=orig;}
    const raw=new Raw(W,H);t.after(()=>raw.free());
    assert.deepEqual([...raw[RAW_GET]()],[]);
    const a=Float32Array.from([0,0,EYE]),o=Float32Array.from([0,0,0]),u=Float32Array.from([0,1,0]);
    raw[RAW](a,o,u,X,Y,NEAR,FAR);
    const packet=[...raw[RAW_GET]()];assert.deepEqual(packet,[0,0,EYE,0,0,0,0,1,0,X,Y,NEAR,FAR]);
    assert.throws(()=>raw[RAW](a,o,u,0,Y,NEAR,FAR));assert.deepEqual([...raw[RAW_GET]()],packet);
    raw.set_camera_with_up(a,o,u,FOV,NEAR,FAR);assert.deepEqual([...raw[RAW_GET]()],[]);
    mark({entry,case:"denials",gold:f.gold,invalidOptions:11,atomic:true,readOnce:true,reentrantDisposedRawCalls:0,disposedRawCalls:0,unrelatedOwnerHealthy:true,orbitAtomic:true,fitRejected:true,jsonExportRejected:true,malformedImportRetained:true,validJsonRestored:true,rawPacket:true});
  });
}
