// R89 test-only: bounded authored hierarchy visibility, not culling or transforms.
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

const API="visibilitySnapshot",RAW="node_visibility_snapshot",CAP=16384,W=96,H=72;
const BASE=[[0,0,0,1,1],[2,1,0,1,1],[9,1,2,1,1],[4,1,0,0,0],[6,1,4,1,0],[7,1,0,1,1],[1,0,0,0,0],[3,1,1,1,0],[5,1,3,1,0],[10,1,3,0,0],[8,0,0,1,1]];
const HIDDEN=[[0,0,0,0,0],[2,1,0,1,0],[9,1,2,1,0],[4,1,0,0,0],[6,1,4,1,0],[7,1,0,1,0],[1,0,0,0,0],[3,1,1,1,0],[5,1,3,1,0],[10,1,3,0,0],[8,0,0,1,1]];
const MOVED=[[0,0,0,1,1],[2,1,0,1,1],[9,1,2,1,1],[4,1,0,0,0],[6,1,4,1,0],[7,1,0,1,1],[3,1,0,1,1],[5,1,3,1,1],[10,1,3,0,0],[1,0,0,0,0],[8,0,0,1,1]];
const PROMOTED=[[0,0,0,1,1],[2,1,0,1,1],[9,1,2,1,1],[4,1,0,0,0],[6,1,4,1,0],[7,1,0,1,1],[1,0,0,0,0],[8,0,0,1,1],[3,0,0,1,1],[5,1,3,1,1],[10,1,3,0,0]];
const RETIRED=BASE.map(r=>r[0]===10?[11,...r.slice(1)]:r);
const FULL=[["base",11,undefined,BASE],["root0",6,0,BASE.slice(0,6)],["child2",3,2,BASE.slice(1,3)],["branch3",4,3,BASE.slice(7,10)],["leaf5",3,5,BASE.slice(8,9)],["offscreen8",1,8,BASE.slice(10)]];
const expectedFrame=Buffer.alloc(W*H*4);for(let i=3;i<expectedFrame.length;i+=4)expectedFrame[i]=255;
for(let y=30;y<42;y++)for(let x=42;x<54;x++)expectedFrame.set([255,0,0,255],4*(y*W+x));
const wordBytes=rows=>{const b=Buffer.alloc(rows.length*20);rows.flat().forEach((x,i)=>b.writeUInt32LE(x,4*i));return b;};
const meta=b=>({bytes:b.length,sha256:createHash("sha256").update(b).digest("hex")});
const gold={rgba:meta(expectedFrame),baseWire:meta(wordBytes(BASE))};
const asObjects=rows=>rows.map(([id,h,p,l,e])=>({id,parent:h?p:null,visible:!!l,visibleInHierarchy:!!e}));
const rowMarker=(name,rows)=>({name,words:rows.flat()});
const mark=o=>console.log("R89_VISIBILITY_WEB "+JSON.stringify(o));

function setup(t,Engine){
 const e=new Engine(W,H);t.after(()=>e.dispose());
 e.camera.lookAt({eye:[0,0,8],target:[0,0,0],up:[0,1,0],fovY:Math.PI/2,near:.25,far:32});
 e.setClearColor([0,0,0,1]);e.postProcess.set({toneMap:"linear"});
 const g=e.geometries.create({positions:[-1.25,-1.25,0,1.25,-1.25,0,1.25,1.25,0,-1.25,1.25,0],indices:[0,1,2,0,2,3]});
 const red=e.materials.create({unlit:true,baseColor:[1,0,0,1]}),blue=e.materials.create({unlit:true,baseColor:[0,0,1,1]}),green=e.materials.create({unlit:true,baseColor:[0,1,0,1]});
 const s=e.scene;
 assert.equal(s.addGroup("duplicate"),0);assert.equal(s.addGroup("duplicate",{visible:false}),1);
 assert.equal(s.addMesh("red",g,red,{parent:0}),2);assert.equal(s.addGroup("branch",{parent:1}),3);
 assert.equal(s.addGroup("local hidden",{parent:0,visible:false}),4);assert.equal(s.addMesh("blue ancestor hidden",g,blue,{parent:3}),5);
 assert.equal(s.addGroup("descendant",{parent:4}),6);assert.equal(s.addMesh("masked authored visible",g,green,{parent:0}),7);
 assert.equal(s.addMesh("offscreen authored visible",g,blue,{position:[32,0,0]}),8);assert.equal(s.addGroup("annotation",{parent:2}),9);
 assert.equal(s.addGroup("both hidden",{parent:3,visible:false}),10);
 s.setDrawLayerMask(7,0).setActiveDrawLayerMask(1);
 frame(e);return e;
}
const frame=e=>{assert.equal(e.pickPixel(48,36)?.nodeId,2);const rgba=Buffer.from(e.renderCpu());assert.deepEqual(rgba,expectedFrame);return rgba;};
const state=e=>({ids:e.scene.ids(),nodes:e.scene.ids().map(id=>e.scene.get(id)),json:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),
 png:Buffer.from(e.exportPng()),telemetry:e.telemetry(),camera:e.camera.get(),up:e.camera.getUp(),layer:e.scene.getActiveDrawLayerMask()});
function oldReference(e,under,want){
 const s=e.scene,ids=s.ids(under);assert.deepEqual(ids,want.map(r=>r[0]));
 const rows=ids.map(id=>{const parent=s.getParent(id),local=s.isVisible(id);let effective=local;
  for(let a=parent;a!==null;a=s.getParent(a))effective=s.isVisible(a)&&effective;
  const current=s.get(id);assert.equal(current.parent,parent);assert.equal(current.visible,local);assert.equal(current.visibleInHierarchy,effective);
  return [id,Number(parent!==null),parent??0,Number(local),Number(effective)];});
 assert.deepEqual(rows,want);return rows;
}
function rawSetup(t,Raw){
 const r=new Raw(W,H);t.after(()=>r.free());
 const parents=[undefined,undefined,0,1,0,3,4,0,undefined,2,3],visible=[true,false,true,true,false,true,true,true,true,true,false];
 const trs=Float32Array.of(0,0,0,0,0,0,1,1,1,1);
 for(let i=0;i<parents.length;i++)assert.equal(r.add_node("raw "+i,parents[i],undefined,undefined,trs,visible[i]),i);
 assert.deepEqual([...r.find_nodes(undefined,undefined)],BASE.map(x=>x[0]));
 for(const [id,h,p,l] of BASE){assert.equal(r.node_parent(id)??null,h?p:null);assert.equal(r.node_visible(id),!!l);}
 return r;
}
function oldControls(e){
 const s=e.scene;assert.deepEqual(s.children(),[0,1,8]);assert.deepEqual(s.children(0),[2,4,7]);assert.deepEqual(s.children(2),[9]);assert.deepEqual(s.children(3),[5,10]);
 assert.deepEqual(s.findAll("duplicate"),[0,1]);assert.equal(s.find("duplicate"),0);assert.deepEqual(s.getDrawLayerMasks(7),[0]);
 const before=state(e),rows=FULL.map(([n,_,under,w])=>rowMarker(n,oldReference(e,under,w)));
 assert.deepEqual(state(e),before);
 return rows;
}
function requireApi(e,r,Raw,entry,k){
 const types=[typeof e.scene[API],typeof Raw.prototype[RAW]];
 if(types.every(x=>x==="function"))return;
 assert.deepEqual(types,["undefined","undefined"]);
 const before=state(e);
 assert.throws(()=>e.scene[API](11),TypeError);assert.throws(()=>r[RAW](11,undefined),TypeError);
 assert.deepEqual(state(e),before);assert.deepEqual([...r.find_nodes(undefined,undefined)],BASE.map(x=>x[0]));
 frame(e);mark({entry,case:k+"-absent",gold,types,oldRows:rowMarker("base",oldReference(e,undefined,BASE)),unchanged:true,errorClass:"TypeError"});
 assert.fail("R89_VISIBILITY_SNAPSHOT_REQUIRED");
}
function exact(e,r,name,cap,under,want){
 const v=e.scene[API](cap,under);
 assert.ok(Array.isArray(v));assert.deepEqual(v,asObjects(want));
 for(const row of v)assert.equal(Object.getPrototypeOf(row),Object.prototype);
 assert.deepEqual(oldReference(e,under,want),want);
 const p=r[RAW](cap,under);assert.ok(p instanceof Uint32Array);assert.deepEqual([...p],want.flat());
 return {row:rowMarker(name,want),v,p};
}
function edits(e,r,fn){
 const out=[],observe=(name,rows)=>out.push(fn(name,rows));
 e.scene.setVisible(0,false);r.set_node_visible(0,false);observe("hidden",HIDDEN);
 e.scene.setVisible(0,true);r.set_node_visible(0,true);
 e.scene.setParent(3,0);r.set_node_parent(3,0,false);observe("moved",MOVED);
 e.scene.setParent(3,0);r.set_node_parent(3,0,false);
 e.scene.setParent(3,null);r.set_node_parent(3,undefined,false);observe("promoted",PROMOTED);
 e.scene.setParent(3,1);r.set_node_parent(3,1,false);observe("restored",BASE);
 assert.equal(e.scene.remove(10),1);assert.equal(r.remove_node(10),1);
 assert.throws(()=>e.scene.isVisible(10));assert.throws(()=>r.node_visible(10));
 assert.equal(e.scene.addGroup("fresh",{parent:3,visible:false}),11);
 assert.equal(r.add_node("fresh",3,undefined,undefined,Float32Array.of(0,0,0,0,0,0,1,1,1,1),false),11);
 observe("retired",RETIRED);return out;
}
function owner(t,Engine){const e=new Engine(W,H);t.after(()=>e.dispose());return e;}

for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R89 existing ordered hierarchy local effective visibility and complete frame",t=>{
  const e=setup(t,Engine),r=rawSetup(t,Raw),rows=oldControls(e);
  rows.push(...edits(e,r,(n,w)=>rowMarker(n,oldReference(e,undefined,w))));
  frame(e);
  mark({entry,case:"control",gold,rows,oldGetters:true,duplicateNames:true,localEffective:true,hiddenDescendants:true,maskedOffscreen:true,reparentPromote:true,retiredFresh:true,fullRgba:true,noRender:true});
 });
 test(entry+": R89 bounded full and subtree raw visibility including outside ancestors",t=>{
  const e=setup(t,Engine),r=rawSetup(t,Raw);requireApi(e,r,Raw,entry,"bridge");
  const before=state(e),rows=[],proto=Raw.prototype,original=proto[RAW];let calls=0,legacyCalls=0;
  const other=["find_nodes","node_parent","node_visible","node_children","node_values","node_world"],saved=other.map(k=>proto[k]);
  try{
   proto[RAW]=function(...args){calls++;return original.apply(this,args);};
   for(const k of other)proto[k]=function(){legacyCalls++;throw Error("unexpected legacy raw query");};
   for(const [n,cap,under,w]of FULL){const p=e.scene[API](cap,under);assert.deepEqual(p,asObjects(w));rows.push(rowMarker(n,w));}
   assert.equal(calls,FULL.length);assert.equal(legacyCalls,0);
  }finally{proto[RAW]=original;other.forEach((k,i)=>{proto[k]=saved[i];});}
  for(const [n,cap,under,w]of FULL)exact(e,r,n,cap,under,w);
  const a=exact(e,r,"base",11,undefined,BASE);a.p[0]=0xffffffff;a.p[4]=0;
  assert.deepEqual(a.v,asObjects(BASE));const b=e.scene[API](CAP);
  assert.notStrictEqual(a.v,b);assert.notStrictEqual(a.v[0],b[0]);
  try{a.v[0].id=999;a.v[0].visible=false;}catch(error){assert(error instanceof TypeError);}
  assert.deepEqual(b,asObjects(BASE));assert.deepEqual(e.scene[API](11),asObjects(BASE));
  assert.deepEqual(state(e),before);frame(e);
  mark({entry,case:"bridge",gold,rows,rawExact:true,oneRawPerQuery:calls,legacyRawCalls:0,externalAncestorBudget:true,parentZero:true,owned:true,fullRgba:true,noRender:true});
 });
 test(entry+": R89 current toggles reparent order owned snapshots retirement and bounded width",t=>{
  const e=setup(t,Engine),r=rawSetup(t,Raw);requireApi(e,r,Raw,entry,"edits");
  const owned=e.scene[API](11),rawOwned=r[RAW](11,undefined);
  const rows=edits(e,r,(n,w)=>{const before=state(e),out=exact(e,r,n,11,undefined,w);
   if(n==="moved"){assert.deepEqual(e.scene[API](4,3),asObjects(MOVED.slice(6,9)));assert.deepEqual([...r[RAW](4,3)],MOVED.slice(6,9).flat());}
   if(n==="promoted"){assert.deepEqual(e.scene[API](3,3),asObjects(PROMOTED.slice(8)));assert.deepEqual([...r[RAW](3,3)],PROMOTED.slice(8).flat());}
   assert.deepEqual(state(e),before);return out.row;});
  assert.throws(()=>e.scene[API](CAP,10));assert.throws(()=>r[RAW](CAP,10));
  assert.deepEqual(owned,asObjects(BASE));assert.deepEqual([...rawOwned],BASE.flat());frame(e);
  const wide=owner(t,Engine),s=wide.scene;for(let i=0;i<=CAP;i++)assert.equal(s.addGroup("wide"),i);
  assert.throws(()=>s[API](CAP));assert.deepEqual(s[API](1,CAP),asObjects([[CAP,0,0,1,1]]));assert.equal(s.remove(CAP),1);
  const v=s[API](CAP);assert.equal(v.length,CAP);
  for(let i=0;i<CAP;i++)assert.deepEqual(v[i],{id:i,parent:null,visible:true,visibleInHierarchy:true});
  assert.equal(s.addGroup("fresh"),CAP+1);
  const deep=owner(t,Engine),ds=deep.scene;assert.equal(ds.addGroup("hidden",{visible:false}),0);
  for(let i=1;i<128;i++)assert.equal(ds.addGroup("chain",{parent:i-1}),i);
  assert.throws(()=>ds[API](127,127));assert.deepEqual(ds[API](128,127),asObjects([[127,1,126,1,0]]));
  mark({entry,case:"edits",gold,rows,ownedEarlier:true,retiredDenied:true,nextIdExact:true,wideCount:CAP,wideFirst:v[0],wideLast:v.at(-1),deep:rowMarker("deep",[[127,1,126,1,0]]),fullRgba:true,noRender:true});
 });
 test(entry+": R89 strict primitive limits malformed native packets and disposal",t=>{
  const e=setup(t,Engine),r=rawSetup(t,Raw);requireApi(e,r,Raw,entry,"denials");
  const proto=Raw.prototype,original=proto[RAW],before=state(e);let coercions=0,invalidCalls=0;
  const hostile={valueOf(){coercions++;throw Error("coercion");},toString(){coercions++;throw Error("coercion");},[Symbol.toPrimitive](){coercions++;throw Error("coercion");}};
  const badCap=[0,-1,.5,CAP+1,NaN,Infinity,"1",true,null,undefined,1n,Symbol(),hostile];
  const badUnder=[-1,.5,2**32,NaN,Infinity,"0",true,null,1n,Symbol(),hostile];
  try{
   proto[RAW]=function(){invalidCalls++;throw Error("unwanted raw");};
   for(const cap of badCap)assert.throws(()=>e.scene[API](cap),TypeError);
   for(const under of badUnder)assert.throws(()=>e.scene[API](CAP,under),TypeError);
   assert.equal(invalidCalls,0);assert.equal(coercions,0);
  }finally{proto[RAW]=original;}
  for(const [cap,under]of [[10,undefined],[5,0],[2,2],[3,3],[2,5],[CAP,0xffffffff]]){
   assert.throws(()=>e.scene[API](cap,under));assert.throws(()=>r[RAW](cap,under));assert.deepEqual(state(e),before);
  }
  assert.throws(()=>r[RAW](0,undefined));assert.throws(()=>r[RAW](CAP+1,undefined));
  const empty=owner(t,Engine);assert.deepEqual(empty.scene[API](1),[]);assert.throws(()=>empty.scene[API](CAP,0));
  const U=rows=>Uint32Array.from(rows.flat()),R0=[0,0,0,1,1],C1=[1,1,0,1,1],C2=[2,1,0,1,1];
  const detached=U([R0]);structuredClone(detached,{transfer:[detached.buffer]});
  const shared=new Uint32Array(new SharedArrayBuffer(20));shared.set(R0);
  const malformed=[
   [null,3],[R0,3],[Float64Array.from(R0),3],[Uint16Array.from(R0),3],[Object.create(Uint32Array.prototype),3],[new Proxy(U([R0]),{}),3],
   [shared,3],[detached,3],[Uint32Array.of(0),3],[U([R0,C1]),1],
   [U([[0,2,0,1,1]]),3],[U([[0,0,9,1,1]]),3],[U([[0,0,0,2,1]]),3],[U([[0,0,0,1,2]]),3],
   [U([R0,R0]),3],[U([[0,1,0,1,1]]),3],[U([[0,1,1,1,1],[1,0,0,1,1]]),3],
   [U([R0,C1,C2,[3,1,1,1,1]]),4],[U([[0,1,99,1,1]]),3],[U([R0,[1,1,99,1,1]]),3],
   [U([[0,0,0,1,0]]),3],[U([[0,0,0,0,0],C1]),3],[U([R0,[1,1,0,0,1]]),3],
   [U([R0]),3,1],[U([R0,[1,0,0,1,1]]),3,0],
   [U([[5,1,6,1,1],[6,1,5,1,1]]),3,5],
   [U([[5,1,0,1,0]]),1,5],[U([]),3,5]
  ];
  const extreme=[[0,0,0,1,1],[0xffffffff,1,0,1,1],[42,1,0xffffffff,0,0]],
        subtree=[[0xffffffff,1,0,1,0],[42,1,0xffffffff,0,0]];
  let metadataReads=0,packetCalls=0;
  try{
   for(const [packet,cap,under]of malformed){proto[RAW]=function(){packetCalls++;return packet;};assert.throws(()=>e.scene[API](cap,under));}
   assert.equal(packetCalls,malformed.length);
   const storage=Uint32Array.of(77,...extreme.flat(),88),view=storage.subarray(1,-1);
   for(const prop of ["length","buffer","byteOffset"])Object.defineProperty(view,prop,{get(){metadataReads++;throw Error("hostile metadata");}});
   proto[RAW]=function(cap,under){assert.equal(cap,3);assert.equal(under,undefined);return view;};
   const got=e.scene[API](3);assert.deepEqual(got,asObjects(extreme));
   storage.fill(0);assert.deepEqual(got,asObjects(extreme));assert.equal(metadataReads,0);
   proto[RAW]=function(cap,under){assert.equal(cap,3);assert.equal(under,0xffffffff);return U(subtree);};
   assert.deepEqual(e.scene[API](3,0xffffffff),asObjects(subtree));
  }finally{proto[RAW]=original;}
  const doomed=owner(t,Engine);doomed.dispose();let disposedCalls=0;
  try{proto[RAW]=function(){disposedCalls++;throw Error("disposed raw");};assert.throws(()=>doomed.scene[API](1),/disposed/i);assert.equal(disposedCalls,0);}
  finally{proto[RAW]=original;}
  const late=owner(t,Engine);let lateCalls=0;
  try{proto[RAW]=function(){lateCalls++;late.dispose();return U([R0]);};assert.throws(()=>late.scene[API](1),/disposed/i);assert.equal(lateCalls,1);}
  finally{proto[RAW]=original;}
  assert.deepEqual(state(e),before);frame(e);
  mark({entry,case:"denials",gold,invalidJs:badCap.length+badUnder.length,invalidJsRawCalls:0,coercions:0,nativeDenials:6,rawExtraCapDenials:2,
   empty:true,malformedPackets:malformed.length,metadataReads:0,offsetOwned:true,fullUint32Ids:true,externalFirstParent:true,disposedRawCalls:0,postRawDisposal:true,unchanged:true,fullRgba:true});
 });
}
