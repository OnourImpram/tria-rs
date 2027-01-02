// R115: authored hierarchy visibility only; not world-transform validity parity.
import assert from "node:assert/strict";
import { Object3D } from "./three.core.js";
const nodes = Array.from({length: 7}, () => new Object3D());
const [a, ac, b, bc, bg, c, cc] = nodes;
a.add(ac); b.add(bc); bc.add(bg); c.add(cc);
b.visible = false;
const sidecar = nodes.map(() => ({ visible: true, layer: 1, tag: true }));
const query = (mask, tag) => {
  const result = [];
  for (const root of [a,b,c]) root.traverseVisible(node => {
    const ordinal = nodes.indexOf(node), meta = sidecar[ordinal];
    if (meta.visible && (meta.layer & mask) && (!tag || meta.tag)) result.push(ordinal);
  });
  return result;
};
const observe = (label, mask, tag, expected) => {
  const actual = query(mask,tag);
  assert.deepEqual(actual,expected);
  console.log(JSON.stringify({label,actual,expected}));
};
observe("healthy-baseline",1,true,[0,1,5,6]);
sidecar[0].visible=false; sidecar[5].layer=4; sidecar[6].tag=false;
observe("healthy-local-filters",1,true,[1]);
observe("healthy-all-layers",0xffffffff,false,[1,5,6]);
observe("healthy-no-layer",0,false,[]);
a.add(bg);
observe("healthy-reparent",1,true,[1,4]);
bc.add(bg);
observe("healthy-restored",1,true,[1]);
sidecar[0].visible=true; sidecar[5].layer=1; sidecar[6].tag=true;
b.quaternion.set(0,0,0,0);
observe("hidden-root",1,true,[0,1,5,6]);
b.visible=true;
observe("visible-root",1,true,[0,1,2,3,4,5,6]);
b.quaternion.identity(); b.visible=false;
b.scale.x=2**100; bc.scale.x=2**100;
// This is not an overflow assertion on JavaScript's wider Number; the
// reference operation is solely structural and never evaluates matrices.
observe("hidden-overflow",1,true,[0,1,5,6]);
b.scale.x=1; bc.scale.x=1;
observe("repaired",1,true,[0,1,5,6]);
