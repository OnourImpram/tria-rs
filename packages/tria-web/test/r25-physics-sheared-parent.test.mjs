import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, test } from "node:test";
import * as cpu from "../src/index.ts";
import * as gpu from "../src/gpu.ts";

const bytes = (suffix) => readFileSync(new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url));
before(() => { cpu.initTriaSync(bytes("")); gpu.initTriaSync(bytes("_gpu")); });
const radius = 0.1;
const close = (a,b) => {
  assert.equal(a.length,b.length);
  for (let i=0;i<a.length;i++) assert.ok(Math.abs(a[i]-b[i])<1e-5,`${a} != ${b}`);
};
function hierarchy(e, scale) {
  const scaled=e.scene.addGroup("scaled",{scale});
  const rotated=e.scene.addGroup("rotated",{parent:scaled});
  e.scene.setEuler(rotated,0,0,Math.PI/4);
  const m=e.scene.worldMatrix(rotated);
  const dot=m[0]*m[4]+m[1]*m[5]+m[2]*m[6];
  const determinant=m[0]*(m[5]*m[10]-m[6]*m[9])-m[4]*(m[1]*m[10]-m[2]*m[9])+m[8]*(m[1]*m[6]-m[2]*m[5]);
  return {rotated, dot, determinant};
}
function visibleBody(e,parent) {
  const geometry=e.geometries.primitive("sphere");
  const material=e.materials.create({unlit:true});
  const node=e.scene.addMesh("visible ball",geometry,material,{parent,position:[0,2,0],scale:radius});
  e.scene.setEuler(node,.2,.1,.3);
  return node;
}
function query(e, start, body) {
  const hit=e.physics.raycast([start[0],start[1]+5,start[2]],[0,-1,0],10);
  assert.ok(hit);
  assert.equal(hit.bodyId,body);
  return [hit.point[0],hit.point[1]-radius,hit.point[2]];
}

for (const [module,sdk] of [["CPU",cpu],["GPU module",gpu]]) {
  test(`${module}: a visible body's center follows physics through a nonsingular sheared ancestor`,()=>{
    const e=new sdk.TriaEngine(16,16);
    try {
      const {rotated,dot,determinant}=hierarchy(e,[2,1,1]);
      assert.ok(Math.abs(dot)>1,"parent world basis is genuinely sheared");
      assert.ok(determinant>1,"the sheared affine parent is invertible");
      const node=visibleBody(e,rotated);
      const original=e.scene.getTransform(node);
      const start=e.scene.worldPosition(node);
      const body=e.physics.addSphere(node,radius,1);
      const initial=query(e,start,body);
      close(initial,start);
      assert.equal(e.physics.step(.1),1);
      const collider=query(e,start,body);
      assert.ok(collider[1]<start[1]-.01,"physics actually moved the body");
      close(e.scene.worldPosition(node),collider);
      assert.deepEqual(e.scene.getTransform(node).rotation,original.rotation,"sheared parent cannot supply a decomposed rotation");
      assert.deepEqual(e.scene.getTransform(node).scale,original.scale);
    } finally { e.dispose(); }
  });

  test(`${module}: a live body reparented into shear resynchronizes its center, without inventing local rotation`,()=>{
    const e=new sdk.TriaEngine(16,16);
    try {
      const node=visibleBody(e,undefined);
      const start=e.scene.worldPosition(node);
      const original=e.scene.getTransform(node);
      const body=e.physics.addSphere(node,radius,1);
      const {rotated,dot,determinant}=hierarchy(e,[2,1,1]);
      assert.ok(Math.abs(dot)>1&&determinant>1);
      e.scene.setParent(node,rotated);
      assert.notDeepEqual(e.scene.worldPosition(node),start,"reparent changed visible world position");
      assert.equal(e.physics.step(.1),1);
      const collider=query(e,start,body);
      assert.ok(collider[1]<start[1]-.01);
      close(e.scene.worldPosition(node),collider);
      assert.deepEqual(e.scene.getTransform(node).rotation,original.rotation);
      assert.deepEqual(e.scene.getTransform(node).scale,original.scale);
      // Reparent to the top; normal synchronization resumes.
      e.scene.setParent(node,null);
      assert.equal(e.physics.step(.1),1);
      close(e.scene.worldPosition(node),query(e,start,body));
    } finally { e.dispose(); }
  });

  test(`${module}: pure-TRS and singular parent synchronization controls retain their prior semantics`,()=>{
    for (const scale of [[2,2,2],[0,1,1]]) {
      const e=new sdk.TriaEngine(16,16);
      try {
        const singular=scale[0]===0;
        const {rotated,dot,determinant}=hierarchy(e,scale);
        if (singular) assert.equal(determinant,0);
        else { assert.ok(Math.abs(dot)<1e-5); assert.ok(determinant>1); }
        const node=visibleBody(e,rotated);
        const original=e.scene.getTransform(node);
        const start=e.scene.worldPosition(node);
        const body=e.physics.addSphere(node,radius,1);
        close(query(e,start,body),start);
        assert.equal(e.physics.step(.1),1);
        const collider=query(e,start,body);
        assert.ok(collider[1]<start[1]-.01);
        if (singular) {
          assert.deepEqual(e.scene.getTransform(node),original,"no affine inverse means no local pose update");
          assert.deepEqual(e.scene.worldPosition(node),start);
        } else {
          close(e.scene.worldPosition(node),collider);
          const actual=e.scene.getTransform(node);
          close(actual.rotation,original.rotation);
          close(actual.scale,original.scale);
        }
      } finally { e.dispose(); }
    }
  });
}
