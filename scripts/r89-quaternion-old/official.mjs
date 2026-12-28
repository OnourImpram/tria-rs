#!/usr/bin/env node
// Genuine ordinary public Quaternion/Vector3 references. The two additional
// ordinary anchors are independent official positives, not native extreme parity.
import assert from 'node:assert/strict';
import { Quaternion, Vector3, REVISION } from './package/build/three.module.js';
assert.equal(REVISION, '188');
const v = new DataView(new ArrayBuffer(8));
function words64(x) {
  v.setFloat64(0,x,false);
  return v.getBigUint64(0,false).toString(16).padStart(16,'0');
}
function words32(x) {
  v.setFloat32(0,x,false);
  return v.getUint32(0,false).toString(16).padStart(8,'0');
}
const cases = [
  {name:'ordinary_cycle', q:[0.5,0.5,0.5,0.5], v:[1,2,3], expected:[3,1,2], sharedNative:true},
  {name:'ordinary_z_half', q:[0,0,0,1], v:[1,2,3], expected:[-1,-2,3], sharedNative:false},
  {name:'ordinary_negative_cycle', q:[-0.5,-0.5,-0.5,-0.5], v:[2,3,5], expected:[5,2,3], sharedNative:false},
];
for (const c of cases) {
  const [w,x,y,z] = c.q;
  const got = new Vector3(...c.v).applyQuaternion(new Quaternion(x,y,z,w)).toArray();
  assert.deepEqual(got,c.expected);
  console.log(JSON.stringify({scope:'ordinary public Quaternion/Vector3 apply',revision:REVISION,name:c.name,
    quaternionScalarFirst:c.q,vector:c.v,result:got,resultF64:got.map(words64),resultF32:got.map(words32),sharedNative:c.sharedNative}));
}
