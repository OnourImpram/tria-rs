#!/usr/bin/env node
// Ordinary public homogeneous-point concept reference only. No extreme
// residual recovery or invalid/Option equivalence claims for Three.js.
import assert from 'node:assert/strict';
import { Matrix4, Vector3, REVISION } from './package/build/three.module.js';
assert.equal(REVISION, '188');
const w = new DataView(new ArrayBuffer(4));
function f(b) { w.setUint32(0, b); return w.getFloat32(0); }
function bits(x) { w.setFloat32(0, x); return w.getUint32(0); }
const cases = [
  {
    "name": "retained_ordinary_identity",
    "matrix": [
      1065353216,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      0,
      1065353216
    ],
    "point": [
      1048576000,
      3204448256,
      1069547520
    ],
    "expected": [
      1048576000,
      3204448256,
      1069547520
    ]
  },
  {
    "name": "retained_ordinary_affine",
    "matrix": [
      1073741824,
      0,
      0,
      0,
      0,
      3221225472,
      0,
      0,
      0,
      0,
      1056964608,
      0,
      1082130432,
      3212836864,
      1065353216,
      1065353216
    ],
    "point": [
      1065353216,
      1073741824,
      3229614080
    ],
    "expected": [
      1086324736,
      3231711232,
      3212836864
    ]
  },
  {
    "name": "retained_negative_w_signed_zero",
    "matrix": [
      1065353216,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      0,
      1065353216,
      0,
      0,
      0,
      0,
      3212836864
    ],
    "point": [
      0,
      1048576000,
      3204448256
    ],
    "expected": [
      2147483648,
      3196059648,
      1056964608
    ]
  }
];
for (const c of cases) {
  const m = new Matrix4().fromArray(c.matrix.map(f));
  const got = new Vector3(...c.point.map(f)).applyMatrix4(m).toArray().map(bits);
  assert.deepEqual(got, c.expected);
  console.log(JSON.stringify({scope:'ordinary public Matrix4/Vector3 homogeneous apply', revision: REVISION, name:c.name, matrix:c.matrix, point:c.point, result:got}));
}
