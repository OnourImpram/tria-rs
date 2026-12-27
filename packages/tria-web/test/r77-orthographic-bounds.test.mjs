// R77 test-first fixed-eye asymmetric orthographic camera. Both entries render CPU.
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

const API="setOrthographicBounds",GET="getOrthographicBounds",RAW="set_orthographic_camera_bounds",RAW_GET="orthographic_camera_bounds_values";
const W=96,H=72,W2=128,NEAR=.5,FAR=16.5;
const RED=[255,0,0,255],BLUE=[0,0,255,255],GREEN=[0,255,0,255],BLACK=[0,0,0,255];
const COLORS=[RED,BLUE,GREEN],CENTERS=[[0,0],[2,1.5],[-1.5,1.5]];
const P=[-.25,-.25,0,.25,-.25,0,.25,.25,0,-.25,.25,0],I=[0,1,2,0,2,3];
const SPLAT=Float32Array.from([0,0,0,.1,.1,.1,0,0,0,1,1,0,0,1]);
const perspective=()=>({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:.9,near:NEAR,far:FAR});
const symmetric=(shifted=false)=>({eye:[shifted?1:0,shifted?1:0,8],target:[shifted?1:0,shifted?1:0,0],up:[0,1,0],xMag:2,yMag:1.5,near:NEAR,far:FAR});
const bounds=(sym=false)=>({eye:[0,0,8],target:[0,0,0],up:[0,1,0],left:sym?-2:-1,right:sym?2:3,bottom:sym?-1.5:-.5,top:sym?1.5:2.5,near:NEAR,far:FAR});
const hash=b=>createHash("sha256").update(b).digest("hex");
const mark=o=>console.log("R77_ORTHO_BOUNDS "+JSON.stringify(o));
const packet=o=>[...o.eye,...o.target,...o.up,o.left,o.right,o.bottom,o.top,o.near,o.far];
const approx=(a,b)=>{assert.equal(a.length,b.length);for(let i=0;i<a.length;i++)assert.ok(Math.abs(a[i]-b[i])<3e-5,JSON.stringify([i,a[i],b[i]]));};
const pixel=(b,w,x,y)=>[...b.subarray((y*w+x)*4,(y*w+x)*4+4)];
const capture=e=>{const b=Buffer.from(e.renderCpu());assert.equal(b.length,e.width*e.height*4);return b;};
function count(b,c){let n=0;for(let i=0;i<b.length;i+=4)if(c.every((v,k)=>v===b[i+k]))n++;return n;}
function literal(w,h,o){
  const b=Buffer.alloc(w*h*4);
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const wx=o.left+(x+.5)*(o.right-o.left)/w,wy=o.top-(y+.5)*(o.top-o.bottom)/h;
    let c=BLACK;for(let i=0;i<3;i++)if(Math.abs(wx-CENTERS[i][0])<.25&&Math.abs(wy-CENTERS[i][1])<.25)c=COLORS[i];
    b.set(c,4*(y*w+x));
  }return b;
}
function owner(t,Engine){
  const e=new Engine(W,H);t.after(()=>e.dispose());e.camera.lookAt(perspective());
  e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});return e;
}
function scene(t,Engine){
  const e=owner(t,Engine),geo=e.geometries.create({positions:P,indices:I});
  const nodes=CENTERS.map(([x,y],i)=>{
    const mat=e.materials.create({unlit:true,baseColor:COLORS[i].map(v=>v/255)});
    return e.scene.addMesh(["red","blue","green"][i],geo,mat,{position:[x,y,0]});
  });
  return {e,nodes};
}
const ids=e=>e.scene.ids().map(id=>[id,e.scene.getGeometries(id),e.scene.getMaterials(id)]);
const glb=e=>Buffer.from(e.exportGlb({camera:false}));
function cameraGlb(e){
  const b=Buffer.from(e.exportGlb({camera:true}));assert.equal(b.readUInt32LE(0),0x46546c67);assert.equal(b.readUInt32LE(8),b.length);
  return JSON.parse(b.subarray(20,20+b.readUInt32LE(12)).toString("utf8")).cameras[0];
}
const legacyState=e=>({camera:e.camera.get(),up:e.camera.getUp(),json:e.exportSceneJson(),glb:glb(e),ids:ids(e),telemetry:e.telemetry()});
const activeState=e=>({camera:e.camera[GET](),up:e.camera.getUp(),glb:glb(e),ids:ids(e),telemetry:e.telemetry()});
function controls(t,Engine){
  const f=scene(t,Engine),{e,nodes}=f,p=e.camera.get(),before=capture(e),plain=glb(e);
  assert.equal(cameraGlb(e).type,"perspective");
  const sym=literal(W,H,bounds(true)),asym=literal(W,H,bounds()),asym2=literal(W2,H,bounds());
  e.camera.setOrthographic(symmetric());assert.deepEqual(e.camera.getOrthographic(),symmetric());
  assert.deepEqual(capture(e),sym);assert.deepEqual(COLORS.map(c=>count(sym,c)),[144,36,72]);
  assert.deepEqual(cameraGlb(e),{type:"orthographic",orthographic:{xmag:2,ymag:1.5,znear:NEAR,zfar:FAR}});
  e.camera.setOrthographic(symmetric(true));assert.deepEqual(e.camera.getOrthographic(),symmetric(true));
  assert.deepEqual(capture(e),asym);assert.deepEqual(COLORS.map(c=>count(asym,c)),[144,144,0]);
  for(let i=0;i<2;i++){
    const [x,y]=CENTERS[i],s=e.camera.toScreen([x,y,0]),want=[[24,60],[72,24]][i];
    approx([s.x,s.y,s.depth],[...want,7.5/16]);assert.equal(e.pickPixel(...want)?.nodeId,nodes[i]);
    assert.deepEqual(pixel(asym,W,...want),COLORS[i]);
  }
  const off=e.camera.toScreen([-1.5,1.5,0]);approx([off.x,off.y],[-12,24]);assert.equal(off.visible,false);
  e.resize(W2,H);assert.deepEqual(capture(e),asym2);assert.deepEqual(COLORS.map(c=>count(asym2,c)),[192,192,0]);e.resize(W,H);
  e.camera.lookAt(perspective());assert.deepEqual(e.camera.get(),p);assert.equal(e.camera.getOrthographic(),null);
  assert.deepEqual(capture(e),before);assert.deepEqual(glb(e),plain);
  return {...f,p,before,plain,asym,asym2,gold:{symmetric:{bytes:sym.length,sha256:hash(sym),counts:[144,36,72]},asymmetric:{bytes:asym.length,sha256:hash(asym),counts:[144,144,0]},resized:{bytes:asym2.length,sha256:hash(asym2),counts:[192,192,0]}}};
}
function requireApi(f,Raw,entry,kind){
  const {e,before,gold}=f,types=[typeof e.camera[API],typeof e.camera[GET],typeof Raw.prototype[RAW],typeof Raw.prototype[RAW_GET]];
  if(types[0]==="undefined"){
    assert.deepEqual(types,Array(4).fill("undefined"));
    const old=legacyState(e);
    assert.throws(()=>e.camera[API](bounds()),{name:"TypeError",message:/is not a function/});
    assert.deepEqual(legacyState(e),old);assert.deepEqual(capture(e),before);
    mark({entry,case:kind+"-absent",gold,types,unchanged:true,errorClass:"TypeError"});assert.fail("R77_ORTHO_BOUNDS_REQUIRED");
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
  test(entry+": R77 existing symmetric and shifted-eye full reference",t=>{
    const f=controls(t,Engine);
    mark({entry,case:"control",gold:f.gold,oldSymmetric:true,shiftedPoseDistinct:true,analyticFullRgba:true,legacyGlb:true,perspectiveRestored:true});
  });
  test(entry+": R77 fixed-eye asymmetry exact snapshot ray pick and resize",t=>{
    const f=controls(t,Engine),{e,nodes}=f;requireApi(f,Raw,entry,"active");
    assert.equal(e.camera[GET](),null);
    const sceneIds=ids(e),tele=e.telemetry();
    const o=bounds();assert.equal(e.camera[API](o),e.camera);
    assert.deepEqual(e.telemetry(),tele);assert.deepEqual(e.camera[GET](),o);
    const held=e.camera[GET]();held.eye[0]=99;held.left=999;assert.deepEqual(e.camera[GET](),o);
    assert.throws(()=>e.camera.getOrthographic(),/bounds|asymmetr/i);assert.throws(()=>e.camera.get(),/orthographic/i);
    assert.deepEqual(capture(e),f.asym);
    for(const [ndc,x] of [[-.5,0],[.5,2]]){
      const ray=e.camera.ray(ndc,0),at=e.camera.rayAt((ndc+1)*W/2,H/2);
      approx(ray.origin,[x,1,7.5]);approx(ray.direction,[0,0,-1]);approx(at.origin,ray.origin);approx(at.direction,ray.direction);
    }
    for(let i=0;i<2;i++){
      const [x,y]=CENTERS[i],s=e.camera.toScreen([x,y,0]),p=[[24,60],[72,24]][i];
      approx([s.x,s.y,s.depth],[...p,7.5/16]);assert.equal(s.visible,true);
      assert.equal(e.pickPixel(...p)?.nodeId,nodes[i]);assert.equal(e.pickAt(...p)?.nodeId,nodes[i]);
      assert.equal(e.pick((x+1)/2-1,2*(y+.5)/3-1)?.nodeId,nodes[i]);
    }
    assert.equal(e.pickPixel(0,0),null);assert.equal(e.camera.toScreen([0,0,8.5]),null);
    const off=e.camera.toScreen([-1.5,1.5,0]);approx([off.x,off.y],[-12,24]);assert.equal(off.visible,false);
    assert.deepEqual(ids(e),sceneIds);assert.deepEqual(glb(e),f.plain);assert.throws(()=>cameraGlb(e),/asymmetr|symmetric|center/i);
    const beforeNoop=e.telemetry();assert.equal(e.camera[API](o),e.camera);assert.deepEqual(e.telemetry(),beforeNoop);
    e.resize(W2,H);assert.deepEqual(e.camera[GET](),o);assert.deepEqual(capture(e),f.asym2);
    e.resize(W,H);assert.deepEqual(capture(e),f.asym);
    e.camera.setOrthographic(symmetric());assert.deepEqual(e.camera.getOrthographic(),symmetric());assert.deepEqual(e.camera[GET](),bounds(true));
    assert.equal(cameraGlb(e).type,"orthographic");e.camera.lookAt(perspective());
    assert.equal(e.camera[GET](),null);assert.deepEqual(capture(e),f.before);assert.deepEqual(e.camera.get(),f.p);assert.deepEqual(glb(e),f.plain);
    mark({entry,case:"active",gold:f.gold,fixedEye:true,ownedSnapshot:true,parallelRays:true,projectPick:true,resizeFixed:true,oldGetterDenied:true,cameraFalseExact:true,cameraTrueDenied:true,symmetricRestored:true,perspectiveRestored:true,noRender:true});
  });
  test(entry+": R77 strict admission atomic denials and read-once disposal",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"denials");
    const saved=legacyState(e),el=new Element();e.camera.orbit(el,{smoothing:0});const listeners=el.count;
    assert.throws(()=>e.camera[API](bounds()),/orbit/i);assert.equal(el.count,listeners);e.camera.endOrbit();
    assert.equal(el.count,0);assert.deepEqual(legacyState(e),saved);
    let calls=0;const orig=Raw.prototype[RAW];
    try{
      Raw.prototype[RAW]=function(...args){calls++;return orig.apply(this,args);};
      const malformed=[null,{}, {...bounds(),unknown:true},{...bounds(),left:"-1"},{...bounds(),right:NaN},{...bounds(),top:Infinity},{...bounds(),bottom:1e-50},{...bounds(),eye:[0,8]},{...bounds(),up:[0,1,Infinity]}];
      for(const bad of malformed){assert.throws(()=>e.camera[API](bad));assert.deepEqual(legacyState(e),saved);}
      assert.equal(calls,0);
      const x=bounds(),reads=Object.create(null),withGetters={};
      for(const k of Object.keys(x))Object.defineProperty(withGetters,k,{enumerable:true,get(){reads[k]=(reads[k]??0)+1;return x[k];}});
      const components=[0,0,0];Object.defineProperties(components,{0:{get(){reads.eye0=(reads.eye0??0)+1;return 0;}},1:{get(){reads.eye1=(reads.eye1??0)+1;return 0;}},2:{get(){reads.eye2=(reads.eye2??0)+1;return 8;}}});
      x.eye=components;assert.equal(e.camera[API](withGetters),e.camera);
      assert.equal(Object.keys(reads).length,12);assert.ok(Object.values(reads).every(v=>v===1));
      assert.equal(calls,1);assert.deepEqual(e.camera[GET](),bounds());
      const image=capture(e),active=activeState(e);
      for(const bad of [{...bounds(),left:3},{...bounds(),bottom:3},{...bounds(),near:-1},{...bounds(),far:NEAR},{...bounds(),target:[0,0,8]},{...bounds(),up:[0,0,1]}]){
        assert.throws(()=>e.camera[API](bad));assert.deepEqual(activeState(e),active);
      }
      assert.throws(()=>e.camera.fit(),/orthographic/i);assert.throws(()=>e.camera.orbit(new Element()),/orthographic/i);
      assert.throws(()=>e.exportSceneJson(),/orthographic/i);assert.throws(()=>e.importSceneJson("{"));
      assert.throws(()=>cameraGlb(e));assert.deepEqual(activeState(e),active);assert.deepEqual(capture(e),image);
      const dead=owner(t,Engine),facade=dead.camera,reentrant=bounds(),previous=calls;let disposed=0;
      Object.defineProperty(reentrant,"left",{enumerable:true,get(){disposed++;dead.dispose();return -1;}});
      assert.throws(()=>facade[API](reentrant),/disposed/i);assert.equal(disposed,1);assert.equal(calls,previous);
      assert.throws(()=>facade[GET](),/disposed/i);assert.throws(()=>facade[API](bounds()),/disposed/i);assert.equal(calls,previous);
      const peer=owner(t,Engine);assert.equal(peer.camera[API](bounds()),peer.camera);assert.deepEqual(peer.camera[GET](),bounds());
      e.importSceneJson(saved.json);assert.equal(e.camera[GET](),null);assert.deepEqual(e.camera.get(),f.p);assert.deepEqual(e.exportSceneJson(),saved.json);assert.deepEqual(capture(e),f.before);
    }finally{Raw.prototype[RAW]=orig;}
    const raw=new Raw(W,H);t.after(()=>raw.free());
    assert.deepEqual([...raw[RAW_GET]()],[]);
    const o=bounds(),p=[Float32Array.from(o.eye),Float32Array.from(o.target),Float32Array.from(o.up)];
    raw[RAW](...p,o.left,o.right,o.bottom,o.top,o.near,o.far);
    assert.deepEqual([...raw[RAW_GET]()],packet(o));
    assert.deepEqual([...raw.orthographic_camera_values()],[0,0,8,0,0,0,0,1,0,2,1.5,.5,16.5]);
    assert.throws(()=>raw[RAW](...p,2,2,o.bottom,o.top,o.near,o.far));assert.deepEqual([...raw[RAW_GET]()],packet(o));
    raw.set_camera_with_up(...p,.9,NEAR,FAR);assert.deepEqual([...raw[RAW_GET]()],[]);
    mark({entry,case:"denials",gold:f.gold,malformed:9,invalidJsRawCalls:0,invalidGeometry:6,readOnce:12,reentrantDisposedRawCalls:0,disposedRawCalls:0,atomic:true,orbitAtomic:true,fitDenied:true,jsonDenied:true,cameraTrueDenied:true,rawPacket:true,sceneRestore:true});
  });
  test(entry+": R77 perspective splat projection boundary remains atomic",t=>{
    const f=controls(t,Engine),{e}=f;requireApi(f,Raw,entry,"splat");
    const j=e.exportSceneJson();
    assert.equal(e.splats.loadPacked(SPLAT),1);assert.equal(e.splats.project(),1);
    const img=capture(e),saved=legacyState(e);
    assert.throws(()=>e.camera[API](bounds()),/splat|perspective/i);assert.deepEqual(legacyState(e),saved);
    assert.equal(e.camera[GET](),null);assert.deepEqual(capture(e),img);
    e.importSceneJson(j);assert.equal(e.camera[API](bounds()),e.camera);
    assert.equal(e.splats.project(),0);assert.equal(e.splats.loadPacked(SPLAT),1);
    const state=activeState(e);assert.throws(()=>e.splats.project(),/perspective/i);assert.deepEqual(activeState(e),state);
    e.camera.lookAt(perspective());assert.equal(e.camera[GET](),null);assert.equal(e.splats.project(),1);
    mark({entry,case:"splat",gold:f.gold,projectedAdoptionDenied:true,emptyControl:true,loadedProjectionDenied:true,atomic:true,perspectiveRestored:true});
  });
}
