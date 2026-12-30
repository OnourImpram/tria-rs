// Supplemental regression: the R99 authored hierarchy packet must carry
// represented translations consistent with the included parent/local data.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {initTriaSync as initBase,TriaEngine as Base} from "../src/index.ts";
import {initTriaSync as initAsset,TriaEngine as Asset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));

const RAW="node_hierarchy_snapshot", CAP=32, BYTES=65536;
const mark=row=>console.log("R99_HIERARCHY_TRANSLATION "+JSON.stringify(row));
const matrixOffset=(row,axis)=>16+124*row+60+4*(12+axis);
const localOffset=(row,axis)=>16+124*row+20+4*axis;
const copyChange=(packet,...changes)=>{
  const copy=Uint8Array.from(packet),view=new DataView(copy.buffer);
  for(const [offset,value] of changes)view.setFloat32(offset,value,true);
  return copy;
};
function manual(e,under){
  const vis=e.scene.visibilitySnapshot(CAP,under),ids=new Set(vis.map(r=>r.id));
  return vis.map(v=>({id:v.id,parent:v.parent,children:e.scene.children(v.id).filter(id=>ids.has(id)),
    name:e.scene.getName(v.id),transform:e.scene.getTransform(v.id),worldMatrix:e.scene.worldMatrix(v.id),
    visible:v.visible,visibleInHierarchy:v.visibleInHierarchy}));
}
function capture(e,Raw,under){
  const old=Raw.prototype[RAW];let packet,calls=0;
  try{
    Raw.prototype[RAW]=function(...args){
      calls++;const b=old.apply(this,args);packet=Uint8Array.from(b);return b;
    };
    const rows=e.scene.hierarchySnapshot(CAP,BYTES,under);
    assert.equal(calls,1);assert.ok(packet);assert.deepEqual(rows,manual(e,under));
    return {rows,packet};
  }finally{Raw.prototype[RAW]=old;}
}
function stub(e,Raw,packet,under,ok){
  const old=Raw.prototype[RAW];let calls=0;
  try{
    Raw.prototype[RAW]=()=>{calls++;return packet;};
    if(ok)return e.scene.hierarchySnapshot(CAP,BYTES,under);
    assert.throws(()=>e.scene.hierarchySnapshot(CAP,BYTES,under),/invalid authored hierarchy snapshot packet/);
  }finally{Raw.prototype[RAW]=old;assert.equal(calls,1);}
}
const byId=(rows,id)=>rows.find(r=>r.id===id);
const index=(rows,id)=>rows.findIndex(r=>r.id===id);

for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R99 represented hierarchy translation ordinary and certified recovery",t=>{
    const e=new Engine(8,8);t.after(()=>e.dispose());
    const f32=Math.fround,scale=f32(1+2**-23),x=f32(1+2**-22);
    const roundRoot=e.scene.addGroup("ordinary",{position:[-1,0,-0],scale:[scale,1,1]});
    const rounded=e.scene.addGroup("rounded",{parent:roundRoot,position:[x,0,0]});
    const ordinary=f32(f32(scale*x)-1),naive=f32(scale*x-1);
    assert.equal(ordinary,3*2**-23);assert.equal(naive,ordinary+2**-45);
    assert.notEqual(ordinary,naive);

    const shearRoot=e.scene.addGroup("shear-root",{scale:[2,3,1],position:[.25,-.5,1]});
    const shear=e.scene.addGroup("shear",{parent:shearRoot,rotation:[0,0,Math.sin(Math.PI/8),Math.cos(Math.PI/8)]});
    const shearChild=e.scene.addGroup("shear-child",{parent:shear,position:[1,2,.5]});
    const sw=e.scene.worldMatrix(shear);
    assert.ok(Math.abs(sw[0]*sw[4]+sw[1]*sw[5]+sw[2]*sw[6])>1);

    const singularRoot=e.scene.addGroup("singular-root",{scale:[2e20,0,1],position:[3.5,-.75,0]});
    const singular=e.scene.addGroup("singular",{parent:singularRoot,rotation:[0,0,Math.sin(Math.PI/8),Math.cos(Math.PI/8)]});
    const pw=e.scene.worldMatrix(singular),a=pw[0],b=pw[4];
    assert.ok(Number.isFinite(a)&&Number.isFinite(b)&&a!==0&&b!==0);
    assert.ok([pw[1],pw[5],pw[9]].every(v=>v===0)); // singular row
    assert.ok(!Number.isFinite(f32(a*b))&&!Number.isFinite(f32(b*(-a))));
    assert.equal(a*b+b*(-a),0); // exact widened opposite represented products
    const recovered=e.scene.addGroup("recovered",{parent:singular,position:[b,-a,0]});
    const {rows,packet}=capture(e,Raw);
    assert.equal(rows.length,8);
    assert.equal(byId(rows,rounded).worldMatrix[12],ordinary);
    assert.ok(Object.is(byId(rows,roundRoot).transform.position[2],-0));
    assert.ok(Object.is(byId(rows,roundRoot).worldMatrix[14],-0));
    assert.deepEqual([...byId(rows,recovered).worldMatrix.slice(12,15)],[3.5,-.75,0]);
    assert.deepEqual(byId(rows,shearChild).worldMatrix,e.scene.worldMatrix(shearChild));
    const ri=index(rows,rounded),ci=index(rows,recovered);
    stub(e,Raw,copyChange(packet,[matrixOffset(ri,0),naive]),undefined,false);
    stub(e,Raw,copyChange(packet,[matrixOffset(ci,0),4.5]),undefined,false);
    // One uncancelled overflowing product cannot certify a finite result.
    stub(e,Raw,copyChange(packet,[localOffset(ci,1),0]),undefined,false);
    // Forged finite affine packets isolate the widened certificate policy.
    // These are malformed inputs, not purported reachable native states.
    const sr=index(rows,singularRoot),si=index(rows,singular);
    const basis=(row,column,axis)=>16+124*row+60+4*(4*column+axis);
    const H=2**127,u=2**-149;
    // Two infinite ordinary products cancel exactly, but 1 + u has a
    // nonzero final TwoSum residual; a finite claimed rounded result is invalid.
    stub(e,Raw,copyChange(packet,
      [localOffset(sr,0),1],[matrixOffset(sr,0),1],[matrixOffset(si,0),1],
      [basis(si,0,0),H],[basis(si,1,0),H],[basis(si,2,0),1],
      [localOffset(ci,0),2],[localOffset(ci,1),-2],[localOffset(ci,2),u],
      [matrixOffset(ci,0),1],[matrixOffset(ci,2),u]),undefined,false);
    // Exact widened overflow midpoint 2^128 - 2^103 narrows to infinity;
    // a clamped finite MAX value is not the represented native translation.
    const d=-(2**103),MAX=2**128-2**104;
    stub(e,Raw,copyChange(packet,
      [localOffset(sr,0),d],[matrixOffset(sr,0),d],[matrixOffset(si,0),d],
      [basis(si,0,0),H],[basis(si,1,0),0],
      [localOffset(ci,0),2],[localOffset(ci,1),0],[localOffset(ci,2),0],
      [matrixOffset(ci,0),MAX],[matrixOffset(ci,2),0]),undefined,false);
    assert.deepEqual(e.scene.hierarchySnapshot(CAP,BYTES),rows);
    mark({entry,case:"represented",rows:8,ordinary,naive,certified:[3.5,-.75,0],
      bothProductsOverflow:true,noncertifiableDenied:true,overflowMidpointDenied:true,
      shear:true,singular:true,rootZeroBits:true,denied:5,ownedNoMutation:true});
  });

  test(entry+": R99 represented hierarchy translation malformed and external ancestry",t=>{
    const e=new Engine(8,8);t.after(()=>e.dispose());
    const root=e.scene.addGroup("root",{position:[1,2,-0]});
    const child=e.scene.addGroup("child",{parent:root,position:[3,4,0]});
    const leaf=e.scene.addGroup("leaf",{parent:child,position:[5,6,0]});
    const {rows,packet}=capture(e,Raw);
    assert.deepEqual(rows.map(r=>r.id),[root,child,leaf]);
    assert.deepEqual(rows.map(r=>r.worldMatrix[12]),[1,4,9]);
    // Even signed zero differences compare numerically, and no bits get rewritten.
    const zero=stub(e,Raw,copyChange(packet,[matrixOffset(0,2),+0]),undefined,true);
    assert.ok(Object.is(zero[0].transform.position[2],-0));
    assert.ok(Object.is(zero[0].worldMatrix[14],+0));
    // Authored root, local child and claimed world child inconsistencies.
    stub(e,Raw,copyChange(packet,[matrixOffset(0,0),2]),undefined,false);
    stub(e,Raw,copyChange(packet,[localOffset(1,0),4]),undefined,false);
    stub(e,Raw,copyChange(packet,[matrixOffset(1,0),5]),undefined,false);
    // The selected root's parent is deliberately not transported. Its world is
    // opaque here, but every returned descendant still has a checked edge.
    const scoped=capture(e,Raw,child);
    assert.deepEqual(scoped.rows.map(r=>[r.id,r.parent]),[[child,root],[leaf,child]]);
    const matching=stub(e,Raw,copyChange(scoped.packet,[matrixOffset(0,0),14],[matrixOffset(1,0),19]),child,true);
    assert.deepEqual(matching.map(r=>r.worldMatrix[12]),[14,19]);
    stub(e,Raw,copyChange(scoped.packet,[matrixOffset(0,0),14]),child,false);
    assert.deepEqual(e.scene.hierarchySnapshot(CAP,BYTES),rows);
    assert.deepEqual(e.scene.hierarchySnapshot(CAP,BYTES,child),scoped.rows);
    mark({entry,case:"integrity",whole:3,selected:2,denied:4,
      numericZeroEquivalent:true,returnedZeroUnchanged:true,externalRootOpaque:true,internalEdgeChecked:true,ownedNoMutation:true});
  });
}
